"""Ponte entre a janela Tkinter e a thread que dirige o Chrome.

Tkinter só pode ser tocado pela thread principal e o Selenium bloqueia por
segundos a fio, então eles não podem dividir a mesma thread. O desenho é o de
sempre: uma thread de trabalho publica eventos numa fila e a UI drena essa fila
num after() periódico.

O dicionário de configurações é compartilhado de propósito — é ele que faz um
checkbox marcado durante a caçada valer no tique seguinte, do mesmo jeito que o
painel dentro da página fazia na versão extensão.

>>> O NAVEGADOR NÃO É DONO DA THREAD <<<

O Chrome vive no controller, não no ciclo de vida do loop. Parar o bot, um erro
de layout ou um login que não completou não fecham a janela do navegador — só
quem fecha é o botão "Fechar navegador" ou o fim do app. Antes o driver morria
junto com a thread, e qualquer tropeço derrubava o Chrome do nada.
"""

import queue
import threading
import time

from . import browser, config, games
from .api import REASON_MESSAGES, LicenseApi
from .storage import JsonStore

# Quanto tempo o app fica lembrando a pessoa de concluir um login manual antes
# de desistir. Só o login manual tem prazo — o navegador continua aberto de
# qualquer forma.
MANUAL_LOGIN_TIMEOUT = 900
MANUAL_LOGIN_REMINDER = 60


class Controller:
    def __init__(self, game_id: str = None, api: LicenseApi = None):
        # No modo local não existe backend: `api` fica None e o portão de
        # licença some junto. Ver _check_access().
        self.api = api
        self.events = queue.Queue()

        self._thread = None
        self._stop = threading.Event()
        self._bot = None
        self._driver = None
        self._lock = threading.Lock()

        # Colapso de mensagens repetidas — ver emit().
        self._emit_lock = threading.Lock()
        self._last_message = None
        self._last_kind = None
        self._repeat_count = 0

        self.game = None
        self.settings = {}
        self.settings_store = None
        self.creds_store = None

        self.load_game(game_id or games.DEFAULT_GAME_ID)

    # ------------------------------------------------------------------- jogo

    def load_game(self, game_id: str):
        """Troca o jogo ativo. Só pode com tudo parado."""
        self.game = games.get(game_id)

        self.settings_store = JsonStore(config.settings_file(self.game.id))
        self.creds_store = JsonStore(config.creds_file(self.game.id), private=True)

        # Mesmo dicionário do início ao fim: o painel guarda a referência.
        self.settings = self.game.normalize_settings(self.settings_store.all())

    # ------------------------------------------------------------- eventos

    def emit(self, message: str, kind: str = "status"):
        """Publica uma mensagem, colapsando repetições consecutivas.

        Um tique de 300 ms que erre a mesma coisa despeja três linhas idênticas
        por segundo — foi o que aconteceu com a modal de hunt offline. Repetição
        seguida vira contador na MESMA linha; assim o log continua legível e o
        problema fica mais visível, não menos.
        """
        with self._emit_lock:
            if message == self._last_message and kind == self._last_kind:
                self._repeat_count += 1
                self.events.put({
                    "kind": kind,
                    "message": f"{message}  (x{self._repeat_count + 1})",
                    "replace": True,
                })
                return

            self._last_message = message
            self._last_kind = kind
            self._repeat_count = 0

        self.events.put({"kind": kind, "message": message})

    def notify_run_state(self):
        self.events.put({
            "kind": "state",
            "running": self.is_running,
            "browser": browser.alive(self._driver),
        })

    # --------------------------------------------------------- persistência

    def save_settings(self):
        self.settings_store.update(self.settings)

    def get_credentials(self):
        return (self.creds_store.get("email") or "", self.creds_store.get("password") or "")

    def save_credentials(self, email: str, password: str, remember: bool):
        """Guarda (ou apaga) o login do jogo.

        Fica em texto no arquivo do usuário — o app precisa digitar a senha no
        site. Quem não quiser isso deixa em branco e entra na mão na janela do
        Chrome; o perfil do Chrome mantém a sessão depois disso, então na prática
        é uma vez só.
        """
        if remember and email and password:
            self.creds_store.set(email=email, password=password)
        else:
            self.creds_store.remove("email", "password")

    # ----------------------------------------------------------- ciclo de vida

    @property
    def is_running(self) -> bool:
        return bool(self._thread and self._thread.is_alive())

    @property
    def browser_open(self) -> bool:
        return browser.alive(self._driver)

    def start(self, email: str = "", password: str = "", headless: bool = False):
        with self._lock:
            if self.is_running:
                self.emit("O helper já está rodando.")
                return

            self._stop.clear()
            self._thread = threading.Thread(
                target=self._run,
                args=(email, password, headless),
                name=f"helper-{self.game.id}",
                daemon=True,
            )
            self._thread.start()

        self.notify_run_state()

    def stop(self):
        """Para o loop. O navegador continua aberto de propósito."""
        self._stop.set()
        self.emit("Parando o helper (o navegador continua aberto).")

    def close_browser(self):
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=10)

        driver, self._driver = self._driver, None
        browser.quit_quietly(driver)
        self.emit("Navegador fechado.")
        self.notify_run_state()

    def shutdown(self):
        self.stop()
        if self._thread:
            self._thread.join(timeout=15)
        browser.quit_quietly(self._driver)
        self._driver = None

    # ------------------------------------------------------- ganchos do painel

    def request_hunt_flow(self):
        """Poke: manda o bot viajar até a hunt agora."""
        if self._bot is not None and hasattr(self._bot, "flow_requested"):
            self._bot.flow_requested = True

    def reset_catch_counts(self):
        if self._bot is not None and hasattr(self._bot, "reset_catch_counts"):
            self._bot.reset_catch_counts()

    def caught_counts(self) -> dict:
        counts = getattr(self._bot, "caught_counts", None)
        return dict(counts) if counts else {}

    # ------------------------------------------------------------------ thread

    def _check_access(self) -> bool:
        """Portão de licença — só existe no modo servidor.

        No modo local o app é livre: não há conta, não há período de acesso e
        nada é consultado. A função devolve True sem tocar na rede.
        """
        if config.LOCAL_MODE or self.api is None:
            return True

        self.emit("Conferindo seu acesso...")
        allowed, reason = self.api.access_check()

        if not allowed:
            self.emit(REASON_MESSAGES.get(reason, REASON_MESSAGES["not_logged_in"]), "error")
            return False

        return True

    def _run(self, email, password, headless):
        try:
            if not self._check_access():
                return

            if not browser.alive(self._driver):
                self.emit(f"Abrindo o Chrome ({self.game.label})...")
                self._driver = browser.launch(config.profile_dir(self.game.id), headless)

            driver = self._driver

            try:
                self.game.ensure_game(driver, email, password,
                                      self.emit, self._stop.is_set)
            except browser.ManualStepRequired as err:
                # Captcha ou segundo fator: o app não resolve nenhum dos dois. A
                # janela do Chrome fica aberta e ele espera a pessoa concluir —
                # quando o jogo carregar, o loop começa sozinho.
                self.emit(str(err), "warn")
                if not self._wait_for_manual_login(driver):
                    return
                self.emit("Login concluído. Seguindo daqui.")

            if self._stop.is_set():
                return

            self._bot = self.game.make_bot(driver, self.settings,
                                           self.emit, self._stop.is_set)
            self._bot.on_settings_changed = self.save_settings
            self._bot.run()

        except browser.BrowserError as err:
            self.emit(str(err), "error")

        except Exception as err:  # noqa: BLE001 — nada pode derrubar a janela
            self.emit(f"Erro inesperado: {err}", "error")

        finally:
            self._bot = None
            self.emit("Helper parado.")
            self.notify_run_state()

    def _wait_for_manual_login(self, driver) -> bool:
        """Espera a pessoa concluir o login na janela do Chrome."""
        deadline = time.time() + MANUAL_LOGIN_TIMEOUT
        next_reminder = time.time() + MANUAL_LOGIN_REMINDER

        while time.time() < deadline:
            if self._stop.wait(1.0):
                return False

            if not browser.alive(driver):
                self.emit("A janela do Chrome foi fechada.", "warn")
                return False

            if self.game.in_game(driver):
                return True

            if time.time() >= next_reminder:
                next_reminder = time.time() + MANUAL_LOGIN_REMINDER
                self.emit("Ainda esperando o login na janela do Chrome...")

        self.emit("Tempo esgotado esperando o login manual.", "warn")
        return False
