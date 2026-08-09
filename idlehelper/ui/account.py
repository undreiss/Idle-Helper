"""Aba Conta — porte das seções de login/recuperação do popup.html.

Toda chamada de rede roda numa thread separada e volta pra UI por root.after:
uma requisição lenta não pode congelar a janela.
"""

import re
import threading
import tkinter as tk
from tkinter import ttk

from .. import config
from ..api import LicenseApi
from . import theme

EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")

# Mesmas regras do popup.js.
PASSWORD_RULES = [
    (re.compile(r".{8,}"), "pelo menos 8 caracteres"),
    (re.compile(r"[a-z]"), "uma letra minúscula"),
    (re.compile(r"[A-Z]"), "uma letra maiúscula"),
    (re.compile(r"\d"), "um número"),
]


def password_problems(password: str) -> list:
    return [label for rule, label in PASSWORD_RULES if not rule.search(password or "")]


class AccountTab(ttk.Frame):
    def __init__(self, parent, api: LicenseApi, on_status_change=None):
        super().__init__(parent, padding=16)
        self.api = api
        self.on_status_change = on_status_change
        self._registering = False
        self._status_job = None

        self._build()
        self.refresh_status()

    # ------------------------------------------------------------------ layout

    def _build(self):
        ttk.Label(self, text="Poke Helper", style="Title.TLabel").pack(anchor="w")
        ttk.Label(self, text="Sua conta e o acesso ao helper.",
                  style="Dim.TLabel").pack(anchor="w", pady=(0, 12))

        # --- painel de login ------------------------------------------------
        self.auth_box = theme.section(self, "Entrar")

        self.username_var = tk.StringVar()
        self.password_var = tk.StringVar()
        self.email_var = tk.StringVar()

        self._field(self.auth_box, "Usuário", self.username_var)
        self._field(self.auth_box, "Senha", self.password_var, show="•")

        self.email_row = self._field(self.auth_box, "E-mail (opcional)", self.email_var)
        self.email_row.pack_forget()

        self.pass_hint = ttk.Label(self.auth_box, text="", style="Dim.TLabel", wraplength=420)

        self.auth_btn = ttk.Button(self.auth_box, text="Entrar", style="Primary.TButton",
                                   command=self._submit_auth)
        self.auth_btn.pack(fill="x", pady=(8, 4))

        self.auth_msg = ttk.Label(self.auth_box, text="", style="Error.TLabel", wraplength=420)
        self.auth_msg.pack(anchor="w")

        links = ttk.Frame(self.auth_box, style="Soft.TFrame")
        links.pack(fill="x", pady=(6, 0))
        self.toggle_btn = ttk.Button(links, text="Criar uma conta", command=self._toggle_mode)
        self.toggle_btn.pack(side="left")
        ttk.Button(links, text="Esqueci minha senha",
                   command=self._open_recovery).pack(side="right")

        # --- painel do usuário logado ---------------------------------------
        self.user_box = theme.section(self, "Sua conta")

        self.status_line = ttk.Label(self.user_box, text="Verificando...", style="Soft.TLabel")
        self.status_line.pack(anchor="w")
        self.status_sub = ttk.Label(self.user_box, text="", style="Soft.TLabel",
                                    foreground=theme.FG_DIM, wraplength=420)
        self.status_sub.pack(anchor="w", pady=(2, 10))

        buttons = ttk.Frame(self.user_box, style="Soft.TFrame")
        buttons.pack(fill="x")
        ttk.Button(buttons, text="Atualizar", command=self.refresh_status).pack(side="left")
        ttk.Button(buttons, text="Conta e recuperação",
                   command=self._open_account_window).pack(side="left", padx=6)
        ttk.Button(buttons, text="Sair da conta", style="Danger.TButton",
                   command=self._logout).pack(side="right")

        self.footer = ttk.Label(self, text="", style="Dim.TLabel")
        self.footer.pack(anchor="w", side="bottom", pady=(12, 0))

        self._show_auth()

    def _field(self, parent, label, var, show=None):
        row = ttk.Frame(parent, style="Soft.TFrame")
        row.pack(fill="x", pady=3)
        ttk.Label(row, text=label, style="Soft.TLabel", width=18).pack(side="left")
        entry = ttk.Entry(row, textvariable=var, show=show)
        entry.pack(side="left", fill="x", expand=True)
        entry.bind("<Return>", lambda _e: self._submit_auth())
        return row

    def _show_auth(self):
        self.user_box.pack_forget()
        self.auth_box.pack(fill="x")

    def _show_user(self):
        self.auth_box.pack_forget()
        self.user_box.pack(fill="x")

    # ---------------------------------------------------------------- helpers

    def _run_async(self, work, done):
        """Executa `work()` fora da thread da UI e devolve o resultado nela."""
        def runner():
            try:
                result = work()
            except Exception as err:  # noqa: BLE001
                result = {"ok": False, "error": str(err)}

            try:
                self.after(0, lambda: done(result))
            except (RuntimeError, tk.TclError):
                # A janela fechou enquanto a requisição estava no ar. Nada a
                # atualizar — e agendar num widget morto derruba a thread.
                pass

        threading.Thread(target=runner, daemon=True).start()

    def _set_msg(self, label, text, style="Error.TLabel"):
        label.configure(text=text, style=style)

    # ------------------------------------------------------------ login/cadastro

    def _toggle_mode(self):
        self._registering = not self._registering
        self._set_msg(self.auth_msg, "")

        self.auth_btn.configure(text="Criar conta" if self._registering else "Entrar")
        self.toggle_btn.configure(
            text="Já tenho conta — entrar" if self._registering else "Criar uma conta"
        )

        if self._registering:
            self.email_row.pack(fill="x", pady=3, before=self.auth_btn)
            self.pass_hint.pack(anchor="w", pady=(2, 0), before=self.auth_btn)
            self.pass_hint.configure(
                text="A senha precisa ter: " + ", ".join(label for _r, label in PASSWORD_RULES) + "."
            )
        else:
            self.email_row.pack_forget()
            self.pass_hint.pack_forget()

    def _submit_auth(self):
        username = self.username_var.get().strip().lower()
        password = self.password_var.get()
        email = self.email_var.get().strip()

        self._set_msg(self.auth_msg, "")

        if not username or not password:
            return self._set_msg(self.auth_msg, "Preencha usuário e senha.")

        if self._registering:
            problems = password_problems(password)
            if problems:
                return self._set_msg(self.auth_msg, "A senha precisa ter " + ", ".join(problems) + ".")
            if email and not EMAIL_RE.match(email):
                return self._set_msg(self.auth_msg,
                                     "E-mail inválido. Corrija ou deixe o campo em branco.")

        self.auth_btn.configure(state="disabled")
        registering = self._registering

        def work():
            if registering:
                return self.api.register(username, password, email or None)
            return self.api.login(username, password)

        def done(res):
            self.auth_btn.configure(state="normal")

            if not res.get("ok"):
                return self._set_msg(self.auth_msg, res.get("error") or "Falha na autenticação.")

            self.password_var.set("")
            self.email_var.set("")

            if res.get("recoveryCode"):
                warning = ("Atenção: o e-mail não foi salvo. Cadastre-o depois em "
                           "'Conta e recuperação'.") if (registering and email and
                                                         res.get("hasEmail") is False) else ""
                self._show_recovery_code(res["recoveryCode"],
                                         "Guarde seu código de recuperação", warning)

            self.refresh_status()

        self._run_async(work, done)

    def _logout(self):
        self._run_async(self.api.logout, lambda _res: self.refresh_status())

    # ------------------------------------------------------------------ status

    def refresh_status(self):
        def done(status):
            self._apply_status(status)

            # Reconferência periódica, igual ao alarme do service worker.
            if self._status_job:
                self.after_cancel(self._status_job)
            self._status_job = self.after(config.STATUS_INTERVAL_MIN * 60_000, self.refresh_status)

        self._run_async(self.api.status, done)

    def _apply_status(self, status: dict):
        if not status.get("loggedIn"):
            self._show_auth()
            self.footer.configure(text="")
            if callable(self.on_status_change):
                self.on_status_change(status)
            return

        self._show_user()
        access = status.get("access") or {}

        if access.get("valid"):
            self.status_line.configure(text="✅ Acesso liberado", foreground=theme.OK)
            self.status_sub.configure(
                text=f"Válido até {_fmt_date(access.get('expiresAt'))} · "
                     f"{access.get('daysLeft')} dia(s) restante(s)"
            )
        else:
            self.status_line.configure(text="⚠️ Sem acesso ativo", foreground=theme.WARN)
            reason = access.get("reason")
            self.status_sub.configure(
                text=f"Seu acesso venceu em {_fmt_date(access.get('expiresAt'))}."
                if reason == "acesso_expirado"
                else "Apoie o projeto na aba Apoiar para liberar o acesso."
            )

        user = status.get("user") or {}
        parts = [f"conta: {user.get('username') or '—'}"]
        bundle = status.get("bundle") or {}
        if bundle.get("version"):
            parts.append(f"helper v{bundle['version']}")
        if user.get("channel") == "beta":
            parts.append("canal beta")
        self.footer.configure(text=" · ".join(parts))

        if callable(self.on_status_change):
            self.on_status_change(status)

    # -------------------------------------------------- janelas auxiliares

    def _show_recovery_code(self, code: str, title: str, warning: str = ""):
        win = _Dialog(self, title, width=440)

        ttk.Label(win.body, text="Este código é a única forma de recuperar a conta sem e-mail. "
                                 "Ele não aparece de novo.",
                  style="Dim.TLabel", wraplength=400).pack(anchor="w", pady=(0, 10))

        box = tk.Text(win.body, height=2, background="#101014", foreground=theme.ACCENT,
                      font=theme.FONT_MONO, relief="flat", wrap="word", padx=8, pady=8,
                      highlightthickness=1, highlightbackground=theme.BORDER)
        box.insert("1.0", code)
        box.configure(state="disabled")
        box.pack(fill="x")

        if warning:
            ttk.Label(win.body, text=warning, style="Error.TLabel",
                      wraplength=400).pack(anchor="w", pady=(8, 0))

        row = ttk.Frame(win.body)
        row.pack(fill="x", pady=(12, 0))
        ttk.Button(row, text="Copiar código",
                   command=lambda: self._copy(code)).pack(side="left")
        ttk.Button(row, text="Já guardei", style="Primary.TButton",
                   command=win.destroy).pack(side="right")

    def _copy(self, text: str):
        self.clipboard_clear()
        self.clipboard_append(text)

    def _open_recovery(self):
        win = _Dialog(self, "Recuperar acesso", width=480)
        notebook = ttk.Notebook(win.body)
        notebook.pack(fill="both", expand=True)

        notebook.add(self._recovery_by_code(notebook), text="Código de recuperação")
        notebook.add(self._recovery_by_email(notebook), text="Por e-mail")

    def _recovery_by_code(self, parent):
        frame = ttk.Frame(parent, padding=12)

        username = tk.StringVar()
        code = tk.StringVar()
        new_password = tk.StringVar()

        _labeled(frame, "Usuário", username)
        _labeled(frame, "Código PHR-", code)
        _labeled(frame, "Nova senha", new_password, show="•")

        msg = ttk.Label(frame, text="", style="Error.TLabel", wraplength=420)
        msg.pack(anchor="w", pady=(6, 0))

        def submit():
            problems = password_problems(new_password.get())
            if not username.get().strip() or not code.get().strip():
                return msg.configure(text="Informe o usuário e o código.", style="Error.TLabel")
            if problems:
                return msg.configure(text="A nova senha precisa ter " + ", ".join(problems) + ".",
                                     style="Error.TLabel")

            def done(res):
                if not res.get("ok"):
                    return msg.configure(text=res.get("error") or "Não foi possível recuperar.",
                                         style="Error.TLabel")
                msg.configure(text="Senha redefinida.", style="Ok.TLabel")
                if res.get("recoveryCode"):
                    self._show_recovery_code(res["recoveryCode"], "Novo código de recuperação")

            self._run_async(
                lambda: self.api.recover(username.get().strip().lower(),
                                         code.get().strip(), new_password.get()),
                done,
            )

        ttk.Button(frame, text="Redefinir senha", style="Primary.TButton",
                   command=submit).pack(fill="x", pady=(10, 0))
        return frame

    def _recovery_by_email(self, parent):
        frame = ttk.Frame(parent, padding=12)

        email = tk.StringVar()
        code = tk.StringVar()
        new_password = tk.StringVar()

        _labeled(frame, "E-mail", email)
        msg_send = ttk.Label(frame, text="", style="Ok.TLabel", wraplength=420)

        def send_code():
            def done(res):
                msg_send.configure(
                    text=res.get("message") or ("Código enviado." if res.get("ok")
                                                else res.get("error") or "Falhou."),
                    style="Ok.TLabel" if res.get("ok") else "Error.TLabel",
                )
            self._run_async(lambda: self.api.forgot(email.get().strip()), done)

        ttk.Button(frame, text="Enviar código", command=send_code).pack(fill="x", pady=(4, 6))
        msg_send.pack(anchor="w")

        ttk.Separator(frame).pack(fill="x", pady=10)

        _labeled(frame, "Código recebido", code)
        _labeled(frame, "Nova senha", new_password, show="•")

        msg = ttk.Label(frame, text="", style="Error.TLabel", wraplength=420)
        msg.pack(anchor="w", pady=(6, 0))

        def submit():
            problems = password_problems(new_password.get())
            if problems:
                return msg.configure(text="A nova senha precisa ter " + ", ".join(problems) + ".")

            def done(res):
                msg.configure(
                    text="Senha redefinida. Já pode entrar." if res.get("ok")
                    else (res.get("error") or "Não foi possível redefinir."),
                    style="Ok.TLabel" if res.get("ok") else "Error.TLabel",
                )

            self._run_async(
                lambda: self.api.reset(email.get().strip(), code.get().strip(), new_password.get()),
                done,
            )

        ttk.Button(frame, text="Redefinir senha", style="Primary.TButton",
                   command=submit).pack(fill="x", pady=(10, 0))
        return frame

    def _open_account_window(self):
        win = _Dialog(self, "Conta e recuperação", width=460)

        email = tk.StringVar()
        password = tk.StringVar()

        ttk.Label(win.body, text="Cadastrar ou trocar o e-mail da conta",
                  style="Section.TLabel", background=theme.BG).pack(anchor="w")
        ttk.Label(win.body, text="Sem e-mail, a única forma de recuperar a conta é o código PHR-.",
                  style="Dim.TLabel", wraplength=410).pack(anchor="w", pady=(0, 8))

        _labeled(win.body, "Novo e-mail", email)
        _labeled(win.body, "Sua senha", password, show="•")

        msg = ttk.Label(win.body, text="", style="Error.TLabel", wraplength=410)

        def save_email():
            if not EMAIL_RE.match(email.get().strip()):
                return msg.configure(text="E-mail inválido.", style="Error.TLabel")

            def done(res):
                msg.configure(
                    text="E-mail salvo." if res.get("ok") else (res.get("error") or "Falhou."),
                    style="Ok.TLabel" if res.get("ok") else "Error.TLabel",
                )
                self.refresh_status()

            self._run_async(lambda: self.api.set_email(email.get().strip(), password.get()), done)

        def new_code():
            if not password.get():
                return msg.configure(text="Digite a senha para gerar um código novo.",
                                     style="Error.TLabel")

            def done(res):
                if not res.get("ok"):
                    return msg.configure(text=res.get("error") or "Falhou.", style="Error.TLabel")
                win.destroy()
                self._show_recovery_code(res.get("recoveryCode", ""), "Novo código de recuperação")

            self._run_async(lambda: self.api.new_recovery_code(password.get()), done)

        ttk.Button(win.body, text="Salvar e-mail", style="Primary.TButton",
                   command=save_email).pack(fill="x", pady=(10, 4))
        ttk.Button(win.body, text="Gerar novo código de recuperação",
                   command=new_code).pack(fill="x")
        msg.pack(anchor="w", pady=(8, 0))


# ---------------------------------------------------------------------------
# Auxiliares de UI
# ---------------------------------------------------------------------------

class _Dialog(tk.Toplevel):
    """Janela modal simples com o tema aplicado."""

    def __init__(self, parent, title, width=420):
        super().__init__(parent)
        self.title(title)
        self.configure(background=theme.BG)
        self.resizable(False, False)
        self.transient(parent.winfo_toplevel())

        self.body = ttk.Frame(self, padding=16)
        self.body.pack(fill="both", expand=True)

        # Largura fixa, altura pelo conteúdo: os diálogos têm poucos campos e
        # uma altura chutada só cria espaço morto ou corta o último botão.
        self.update_idletasks()
        self.minsize(width, self.winfo_reqheight())
        self.geometry(f"{width}x{self.winfo_reqheight()}")


def _labeled(parent, label, var, show=None):
    row = ttk.Frame(parent)
    row.pack(fill="x", pady=3)
    ttk.Label(row, text=label, width=18).pack(side="left")
    entry = ttk.Entry(row, textvariable=var, show=show)
    entry.pack(side="left", fill="x", expand=True)
    return entry


def _fmt_date(iso: str) -> str:
    if not iso:
        return "—"
    try:
        from datetime import datetime
        return datetime.fromisoformat(str(iso).replace("Z", "+00:00")).strftime("%d/%m/%Y")
    except ValueError:
        return str(iso)
