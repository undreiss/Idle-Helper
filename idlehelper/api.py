"""Cliente do backend de licença — porte do extension/background.js.

Mantém as mesmas regras do service worker:

  - X-Device-Id em toda requisição (id aleatório, não carrega nada pessoal);
  - renovação automática do access token quando o servidor devolve
    401 + code=token_expired, com um único retry;
  - sessão limpa quando o refresh também é recusado.

As respostas seguem o formato que o popup esperava ({"ok": bool, ...}), então a
UI continua lendo os mesmos campos.
"""

import threading
import uuid

import requests

from . import config
from .storage import JsonStore

# Mensagens do loader.js, reaproveitadas: são elas que explicam pro usuário por
# que o bot não subiu.
REASON_MESSAGES = {
    "not_logged_in": "Entre na sua conta para ativar o Poke Helper.",
    "session_expired": "Sua sessão expirou. Entre de novo.",
    "sem_acesso": "Você ainda não tem acesso liberado. Use a aba Apoiar.",
    "acesso_expirado": "Seu acesso venceu. Renove na aba Apoiar.",
    "acesso_inativo": "Seu acesso está inativo. Regularize na aba Apoiar.",
    "rate_limited": "Muitas tentativas em pouco tempo. Aguarde alguns minutos.",
    "sem_versao_publicada": "Nenhuma versão do helper está publicada no momento.",
    "network_error": "Não foi possível falar com o servidor.",
}


class LicenseApi:
    def __init__(self, session_store: JsonStore | None = None):
        self.store = session_store or JsonStore(config.SESSION_FILE, private=True)
        self._http = requests.Session()
        self._refresh_lock = threading.Lock()

    # ------------------------------------------------------------------ base

    def _device_id(self) -> str:
        device_id = self.store.get("deviceId")
        if not device_id:
            device_id = str(uuid.uuid4())
            self.store.set(deviceId=device_id)
        return device_id

    def _request(self, path, method="GET", body=None, auth=False, retry=True):
        headers = {
            "X-Device-Id": self._device_id(),
            "Cache-Control": "no-store",
        }

        if auth:
            token = self.store.get("accessToken")
            if not token:
                return False, 401, {"code": "no_token"}
            headers["Authorization"] = f"Bearer {token}"

        try:
            res = self._http.request(
                method,
                f"{config.API_BASE}{path}",
                headers=headers,
                json=body,
                timeout=config.HTTP_TIMEOUT,
            )
        except requests.RequestException:
            return False, 0, {"error": "Sem conexão com o servidor."}

        try:
            data = res.json()
        except ValueError:
            data = {}
        if not isinstance(data, dict):
            data = {"data": data}

        if res.status_code == 401 and auth and retry and data.get("code") == "token_expired":
            if self.refresh_session():
                return self._request(path, method, body, auth, retry=False)

        return res.ok, res.status_code, data

    def refresh_session(self) -> bool:
        with self._refresh_lock:
            refresh_token = self.store.get("refreshToken")
            if not refresh_token:
                return False

            ok, status, data = self._request(
                "/auth/refresh", "POST", {"refreshToken": refresh_token}
            )

            if not ok or not data.get("accessToken"):
                if status == 401:
                    self.clear_session()
                return False

            self.store.set(
                accessToken=data["accessToken"],
                refreshToken=data.get("refreshToken", refresh_token),
            )
            return True

    def clear_session(self):
        self.store.remove("accessToken", "refreshToken", "username", "lastStatus")

    @property
    def logged_in(self) -> bool:
        return bool(self.store.get("accessToken"))

    def _forward(self, path, method="GET", body=None, auth=False):
        ok, _status, data = self._request(path, method, body, auth)
        if ok:
            return {"ok": True, **data}
        return {"ok": False, "error": data.get("error") or "Não foi possível completar a operação."}

    # ------------------------------------------------------------ auth

    def _save_session(self, data: dict):
        user = data.get("user") or {}
        self.store.set(
            accessToken=data.get("accessToken"),
            refreshToken=data.get("refreshToken"),
            username=user.get("username"),
        )

    def _handle_auth(self, path, body):
        ok, _status, data = self._request(path, "POST", body)

        if not ok:
            return {"ok": False, "error": data.get("error") or "Não foi possível completar a operação."}

        self._save_session(data)
        return {
            "ok": True,
            "access": data.get("access"),
            "bundle": data.get("bundle"),
            "recoveryCode": data.get("recoveryCode"),
            "hasEmail": data.get("hasEmail"),
        }

    def login(self, username, password):
        return self._handle_auth("/auth/login", {"username": username, "password": password})

    def register(self, username, password, email=None):
        body = {"username": username, "password": password}
        if email:
            body["email"] = email
        return self._handle_auth("/auth/register", body)

    def logout(self):
        refresh_token = self.store.get("refreshToken")
        if refresh_token:
            self._request("/auth/logout", "POST", {"refreshToken": refresh_token})
        self.clear_session()
        return {"ok": True}

    def status(self):
        """Estado da conta + licença. Mesma forma do STATUS do background.js."""
        if not self.store.get("accessToken"):
            return {"loggedIn": False, "reason": "not_logged_in"}

        ok, status, data = self._request("/auth/status", auth=True)

        if not ok:
            if status in (401, 403):
                self.clear_session()
                return {"loggedIn": False, "reason": "session_expired"}
            return {"loggedIn": True, "error": data.get("error") or "Falha ao consultar o servidor."}

        self.store.set(lastStatus=data)
        return {"loggedIn": True, **data}

    def access_check(self):
        """Portão do bot: devolve (liberado, motivo).

        Na extensão essa checagem ficava no runBot(), antes de injetar o bundle.
        Aqui o código do bot já está na máquina, então o que ela decide é se o
        loop pode começar.
        """
        status = self.status()

        if not status.get("loggedIn"):
            return False, status.get("reason", "not_logged_in")

        if status.get("error"):
            return False, "network_error"

        access = status.get("access") or {}
        if not access.get("valid"):
            return False, access.get("reason") or "sem_acesso"

        return True, None

    # ------------------------------------------------- recuperação de conta

    def recover(self, username, recovery_code, new_password):
        return self._forward("/auth/recover", "POST", {
            "username": username,
            "recoveryCode": recovery_code,
            "newPassword": new_password,
        })

    def forgot(self, email):
        return self._forward("/auth/forgot", "POST", {"email": email})

    def reset(self, email, code, new_password):
        return self._forward("/auth/reset", "POST", {
            "email": email, "code": code, "newPassword": new_password,
        })

    def set_email(self, email, password):
        return self._forward("/auth/email", "POST",
                             {"email": email, "password": password}, auth=True)

    def new_recovery_code(self, password):
        return self._forward("/auth/recovery-code", "POST", {"password": password}, auth=True)

    # ------------------------------------------------------------- apoio

    def donation_info(self):
        ok, _status, data = self._request("/donation/info")
        if ok:
            return {"ok": True, "info": data}
        return {"ok": False, "error": "Não foi possível carregar as formas de apoio."}

    def create_intent(self, provider):
        return self._forward("/donation/intent", "POST", {"provider": provider}, auth=True)

    def active_intent(self):
        return self._forward("/donation/intent", auth=True)

    def check_intent(self, intent_id):
        return self._forward(f"/donation/intent/{intent_id}", auth=True)

    def cancel_intent(self, intent_id):
        return self._forward(f"/donation/intent/{intent_id}/cancel", "POST", auth=True)

    def submit_proof(self, intent_id, reference):
        return self._forward(f"/donation/intent/{intent_id}/proof", "POST",
                             {"reference": reference}, auth=True)

    def redeem_code(self, code):
        ok, _status, data = self._request("/donation/redeem", "POST", {"code": code}, auth=True)
        if ok:
            return {"ok": True, "days": data.get("days"), "access": data.get("access")}
        return {"ok": False, "error": data.get("error") or "Código inválido."}

    def submit_claim(self, channel, reference, message):
        return self._forward("/donation/claim", "POST", {
            "channel": channel, "reference": reference, "message": message,
        }, auth=True)
