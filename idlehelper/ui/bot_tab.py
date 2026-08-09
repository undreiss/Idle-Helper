"""Aba Helper — a casca que serve aos dois jogos.

O que é igual nos dois (conexão, botões de execução, log) mora aqui. O que muda
(hunts, bolas, bosses, raridades) vem do painel do jogo, criado por
`game.make_panel()` e encaixado na coluna da esquerda.
"""

import tkinter as tk
from datetime import datetime
from tkinter import ttk

from . import theme


class BotTab(ttk.Frame):
    def __init__(self, parent, controller):
        super().__init__(parent, padding=0)
        self.controller = controller
        self.panel = None

        self._build()
        self.load_panel()

    # ------------------------------------------------------------------ layout

    def _build(self):
        # Coluna esquerda rola (são muitas opções); a direita é fixa: conexão,
        # execução e log.
        self.left = theme.ScrollFrame(self, width=440)
        self.left.pack(side="left", fill="both", expand=True)

        ttk.Separator(self, orient="vertical").pack(side="left", fill="y")

        right = ttk.Frame(self, padding=(14, 14))
        right.pack(side="right", fill="both", expand=True)

        self._build_connection(right)
        self._build_run(right)
        self._build_log(right)

    def _build_connection(self, parent):
        box = theme.section(parent, "Conexão com o jogo", accent=theme.BLUE)
        box.pack(fill="x")

        self.lbl_site = ttk.Label(box, text="", style="Soft.TLabel",
                                  foreground=theme.FG, font=theme.FONT_BOLD)
        self.lbl_site.pack(anchor="w", pady=(0, 4))

        ttk.Label(box, text="O app abre o Chrome, entra no site e faz o login por você. "
                            "Deixe em branco para entrar na mão na janela que abrir — "
                            "o perfil guarda a sessão depois disso.",
                  style="Soft.TLabel", foreground=theme.FG_DIM,
                  wraplength=360).pack(anchor="w", pady=(0, 8))

        self.var_email = tk.StringVar()
        self.var_password = tk.StringVar()
        self.var_remember = tk.BooleanVar()

        for label, var, show in (("E-mail / login", self.var_email, None),
                                 ("Senha", self.var_password, "•")):
            row = ttk.Frame(box, style="Soft.TFrame")
            row.pack(fill="x", pady=2)
            ttk.Label(row, text=label, style="Soft.TLabel", width=14).pack(side="left")
            ttk.Entry(row, textvariable=var, show=show).pack(side="left", fill="x", expand=True)

        ttk.Checkbutton(box, text="Salvar o login nesta máquina", variable=self.var_remember,
                        style="Soft.TCheckbutton").pack(anchor="w", pady=(6, 8))

        buttons = ttk.Frame(box, style="Soft.TFrame")
        buttons.pack(fill="x")
        self.btn_connect = ttk.Button(buttons, text="Conectar", style="Primary.TButton",
                                      command=self._connect)
        self.btn_connect.pack(side="left", fill="x", expand=True)
        self.btn_stop = ttk.Button(buttons, text="Parar", style="Danger.TButton",
                                   state="disabled", command=self._stop)
        self.btn_stop.pack(side="left", fill="x", expand=True, padx=(6, 0))

        # Parar o helper NÃO fecha o navegador — quem fecha é este botão. Assim
        # dá pra examinar a tela do jogo depois de um erro em vez de ficar
        # olhando pra um Chrome que sumiu.
        self.btn_close = ttk.Button(box, text="Fechar navegador", state="disabled",
                                    command=self._close_browser)
        self.btn_close.pack(fill="x", pady=(6, 0))

    def _build_run(self, parent):
        self.run_box = theme.section(parent, "Execução", accent=theme.OK)
        self.run_box.pack(fill="x", pady=(12, 0))

        # Um botão só, igual nos dois jogos: liga e desliga o helper inteiro.
        # Antes dizia "Iniciar Auto Hunt", o que descrevia mal o que ele faz —
        # e no Baiak ele nem existia, deixando a interface incoerente.
        self.btn_power = ttk.Button(self.run_box, text="Ligar Helper",
                                    style="Primary.TButton",
                                    command=self._toggle_power, state="disabled")
        self.btn_power.pack(fill="x")

        self.lbl_state = theme.StatusDot(self.run_box)
        self.lbl_state.pack(fill="x", pady=(10, 0))
        self.lbl_state.set("Desconectado.")

    def _build_log(self, parent):
        frame = ttk.Frame(parent)
        frame.pack(fill="both", expand=True, pady=(12, 0))

        head = ttk.Frame(frame)
        head.pack(fill="x", pady=(0, 6))
        tk.Frame(head, background=theme.ACCENT, width=3, height=13).pack(side="left")
        ttk.Label(head, text="ATIVIDADE", style="Section.TLabel",
                  background=theme.BG).pack(side="left", padx=(8, 0))

        self.log = theme.log_box(frame, height=14)

    # -------------------------------------------------------- painel do jogo

    def load_panel(self):
        """(Re)desenha a coluna esquerda com o painel do jogo ativo."""
        if self.panel is not None:
            self.panel.destroy()
            self.panel = None

        game = self.controller.game

        self.lbl_site.configure(text=f"{game.label} · {game.site_base}")

        self.panel = game.make_panel(self.left.inner, self.controller)
        self.panel.pack(fill="x", padx=12, pady=12)

        email, password = self.controller.get_credentials()
        self.var_email.set(email)
        self.var_password.set(password)
        self.var_remember.set(bool(email))

        self.sync_run_state()

    def _drives_hunt(self) -> bool:
        """O Poke tem uma viagem até a hunt que precisa ser disparada; o Baiak
        não — lá as rotinas reagem sozinhas ao estado da tela."""
        return "autoHuntRunning" in self.controller.settings

    # -------------------------------------------------------------- conexão/run

    def _connect(self):
        email = self.var_email.get().strip()
        password = self.var_password.get()

        self.controller.save_credentials(email, password, self.var_remember.get())
        self.btn_connect.configure(state="disabled")
        self.controller.start(email=email, password=password)

    def _stop(self):
        self.controller.stop()

    def _close_browser(self):
        self.controller.close_browser()

    def _toggle_power(self):
        settings = self.controller.settings
        on = not settings.get("helperEnabled")
        settings["helperEnabled"] = on

        if self._drives_hunt():
            # No Poke, "helper ligado" e "caçando" são a mesma decisão.
            settings["autoHuntRunning"] = on

        self.controller.save_settings()

        if on:
            if settings.get("autoCatchEnabled"):
                self.controller.reset_catch_counts()
            if self._drives_hunt():
                self.controller.request_hunt_flow()
            self.log_line(f"Helper ligado — hunt: {settings.get('selectedHunt') or '—'}")
        else:
            self.log_line("Helper desligado.")

        self.sync_run_state()
        if self.panel is not None and hasattr(self.panel, "sync"):
            self.panel.sync()

    # -------------------------------------------------------------------- sync

    def sync_run_state(self):
        connected = self.controller.is_running
        has_browser = self.controller.browser_open

        self.btn_connect.configure(state="disabled" if connected else "normal")
        self.btn_stop.configure(state="normal" if connected else "disabled")
        self.btn_close.configure(state="normal" if has_browser else "disabled")

        settings = self.controller.settings
        # Sem conexão nada está rodando, mesmo com helperEnabled gravado da sessão
        # passada — anunciar "Parar Helper" ali é justamente o que confundia.
        on = connected and bool(settings.get("helperEnabled"))
        # No Poke não adianta ligar sem hunt escolhida: ele não teria pra onde ir.
        ready = (not self._drives_hunt()) or bool(settings.get("selectedHunt"))

        self.btn_power.configure(
            text="Parar Helper" if on else "Ligar Helper",
            style="Danger.TButton" if on else "Primary.TButton",
            state="normal" if (connected and (on or ready)) else "disabled",
        )

    # -------------------------------------------------------------------- log

    def log_line(self, message, tag="", replace=False):
        """`replace=True` reescreve a última linha em vez de acrescentar uma.

        É como a repetição vira "(x37)" na mesma linha ao invés de 37 linhas.
        """
        if replace:
            theme.replace_last_log(self.log, f"[{datetime.now():%H:%M:%S}] {message}", tag)
        else:
            theme.append_log(self.log, f"[{datetime.now():%H:%M:%S}] {message}", tag)

    def on_event(self, event):
        """Consome um evento publicado pela thread do bot."""
        if event.get("kind") == "state":
            if event.get("running"):
                self.lbl_state.set("Conectado ao jogo.", theme.OK)
            elif event.get("browser"):
                self.lbl_state.set("Navegador aberto, helper parado.", theme.WARN)
            else:
                self.lbl_state.set("Desconectado.")

            self.sync_run_state()
            if self.panel is not None and hasattr(self.panel, "sync"):
                self.panel.sync()
            return

        message = event.get("message", "")
        kind = event.get("kind")
        tag = {"error": "error", "warn": "warn"}.get(kind, "")

        self.log_line(message, tag, replace=event.get("replace", False))
        self.lbl_state.set(message, {"error": theme.ERROR, "warn": theme.WARN}.get(
            kind, theme.OK if self.controller.is_running else theme.FG_MUTE))

        if self.panel is not None and hasattr(self.panel, "on_event"):
            self.panel.on_event(event)
