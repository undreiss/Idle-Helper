"""Janela principal — seletor de jogo, aviso de atualização e abas.

A fila de eventos do controller é drenada aqui, num after() de 150 ms. É o único
ponto em que a thread do bot toca a UI, e ela toca por dados, não por chamada
direta: Tkinter não é thread-safe.

As abas dependem do modo (config.MODE):

  local   — Helper + Apoiar (endereços de carteira). Sem conta, sem licença.
  server  — Helper + Conta + Apoiar (cobranças pelo backend do projeto).
"""

import queue
import tkinter as tk
from tkinter import messagebox, ttk

from .. import config, games, updater
from ..__init__ import __version__
from ..controller import Controller
from ..storage import JsonStore
from . import theme
from .bot_tab import BotTab

DRAIN_INTERVAL_MS = 150


class App(tk.Tk):
    def __init__(self):
        super().__init__()

        self.title("Idle Helper Desktop")
        self.geometry("1020x760")
        self.minsize(920, 660)
        self.configure(background=theme.BG)

        theme.apply(self)
        self._set_icon()

        self._closing = False
        self._drain_job = None

        self.app_store = JsonStore(config.LAST_GAME_FILE)
        self.api = self._make_api()
        self.controller = Controller(self.app_store.get("game"), self.api)

        self._build_header()
        self._build_update_banner()
        self._build_tabs()

        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self.after(DRAIN_INTERVAL_MS, self._drain_events)

        self.bot_tab.log_line(f"Idle Helper Desktop v{__version__}"
                              f"{'' if config.LOCAL_MODE else ' · modo servidor'}")
        self.bot_tab.log_line(f"Jogo ativo: {self.controller.game.label}")

        updater.check_async(self._on_update_result)

    def _set_icon(self):
        """Ícone da janela e da barra de tarefas.

        Duas chamadas porque cobrem coisas diferentes no Windows: iconbitmap
        troca o ícone da janela e o do alt-tab, iconphoto é o que o Tk usa nas
        janelas filhas (as caixas de confirmação). Falhar aqui não é motivo pra
        não abrir o app — no pior caso ele fica com o ícone genérico do Tk.
        """
        try:
            self.iconbitmap(default=str(config.asset("icon.ico")))
        except tk.TclError:
            pass

        try:
            self._icon = tk.PhotoImage(file=str(config.asset("icon.png")))
            self.iconphoto(True, self._icon)
        except tk.TclError:
            pass

    def _make_api(self):
        """No modo local não existe backend — nem o cliente HTTP é criado."""
        if config.LOCAL_MODE:
            return None

        from ..api import LicenseApi
        return LicenseApi()

    # ------------------------------------------------------------------ header

    def _build_header(self):
        bar = ttk.Frame(self, padding=(16, 14, 16, 12))
        bar.pack(fill="x")

        # Marca: ícone + nome + linha de contexto. O ícone repetido aqui não é
        # enfeite — é o que amarra a janela ao atalho da barra de tarefas.
        if getattr(self, "_icon", None) is not None:
            brand = tk.Canvas(bar, width=34, height=34, highlightthickness=0,
                              background=theme.BG)
            brand.pack(side="left", padx=(0, 11))
            # subsample: o PNG é 256px; 256/8 = 32.
            self._icon_small = self._icon.subsample(8, 8)
            brand.create_image(17, 17, image=self._icon_small)

        titles = ttk.Frame(bar)
        titles.pack(side="left")
        ttk.Label(titles, text="Idle Helper", style="Title.TLabel").pack(anchor="w")

        # No modo servidor a legenda continua, porque ali ela muda o que o app
        # faz (conta, licença). No local não dizia nada de útil.
        if not config.LOCAL_MODE:
            ttk.Label(titles, text="modo servidor",
                      style="Sub.TLabel").pack(anchor="w")

        ttk.Label(bar, text=f"v{__version__}", style="Sub.TLabel").pack(side="right")

        picker = ttk.Frame(bar)
        picker.pack(side="right", padx=(0, 16))
        ttk.Label(picker, text="JOGO", style="Sub.TLabel").pack(anchor="w")

        self.var_game = tk.StringVar(value=self.controller.game.label)
        self.combo_game = ttk.Combobox(picker, textvariable=self.var_game, state="readonly",
                                       values=games.labels(), width=22)
        self.combo_game.pack()
        self.combo_game.bind("<<ComboboxSelected>>", lambda _e: self._switch_game())

        ttk.Separator(self).pack(fill="x")

    # ---------------------------------------------------- aviso de atualização

    def _build_update_banner(self):
        """Faixa escondida até a checagem dizer que há versão nova."""
        self.update_bar = ttk.Frame(self, style="Soft.TFrame", padding=(12, 8))

        self.update_label = ttk.Label(self.update_bar, style="Soft.TLabel",
                                      foreground=theme.ACCENT, wraplength=700)
        self.update_label.pack(side="left")

        ttk.Button(self.update_bar, text="Dispensar",
                   command=self.update_bar.pack_forget).pack(side="right")
        self.update_button = ttk.Button(self.update_bar, text="Baixar no GitHub",
                                        style="Primary.TButton")
        self.update_button.pack(side="right", padx=(0, 6))

    def _on_update_result(self, info):
        """Chamado pela thread da checagem — volta pra thread da UI."""
        if not info:
            return

        try:
            self.after(0, lambda: self._show_update(info))
        except (RuntimeError, tk.TclError):
            pass  # janela já fechou

    def _show_update(self, info):
        version = info.get("version")
        self.update_label.configure(
            text=f"Versão {version} disponível (você está na {__version__}). "
                 "O download é feito por você, no GitHub."
        )
        self.update_button.configure(
            command=lambda: updater.open_release_page(info.get("url")))

        # Entra logo abaixo do cabeçalho, antes das abas.
        self.update_bar.pack(fill="x", padx=10, pady=(0, 6), before=self.notebook)
        self.bot_tab.log_line(f"Atualização disponível: v{version}", "warn")

    # -------------------------------------------------------------------- abas

    def _build_tabs(self):
        notebook = ttk.Notebook(self)
        notebook.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        self.notebook = notebook

        self.bot_tab = BotTab(notebook, self.controller)
        notebook.add(self.bot_tab, text="Helper")

        self.account_tab = None
        self._support_loaded = False

        if config.LOCAL_MODE:
            from .support_local import SupportLocalTab

            self.support_tab = SupportLocalTab(notebook)
            notebook.add(self.support_tab, text="Apoiar")
            return

        from .account import AccountTab
        from .support_server import SupportTab

        self.account_tab = AccountTab(notebook, self.api,
                                      on_status_change=self._on_status_change)
        self.support_tab = SupportTab(notebook, self.api,
                                      on_access_change=self.account_tab.refresh_status)

        notebook.add(self.account_tab, text="Conta")
        notebook.add(self.support_tab, text="Apoiar")

        # A lista de formas de apoio só é carregada quando a aba é aberta —
        # não faz sentido bater no backend em quem só quer caçar.
        notebook.bind("<<NotebookTabChanged>>", self._on_tab_change)

    def _on_tab_change(self, _event=None):
        current = self.notebook.nametowidget(self.notebook.select())
        if current is self.support_tab and not self._support_loaded:
            self._support_loaded = True
            self.support_tab.load()

    def _on_status_change(self, status):
        """Modo servidor: quando a licença muda, a conexão reflete na hora."""
        if not status.get("loggedIn"):
            self.bot_tab.lbl_state.set(
                "Entre na sua conta (aba Conta) para usar o helper.", theme.WARN)

    # ------------------------------------------------------------------- jogo

    def _switch_game(self):
        game = games.by_label(self.var_game.get())

        if game.id == self.controller.game.id:
            return

        # Trocar de jogo com o helper rodando significaria dirigir a página de um
        # jogo com o bot do outro. Melhor barrar do que explicar depois.
        if self.controller.is_running or self.controller.browser_open:
            if not messagebox.askokcancel(
                "Trocar de jogo",
                f"Trocar para {game.label} vai parar o helper e fechar o navegador atual. "
                "Continuar?",
            ):
                self.var_game.set(self.controller.game.label)
                return
            self.controller.close_browser()

        self.controller.load_game(game.id)
        self.app_store.set(game=game.id)

        self.bot_tab.load_panel()
        self.bot_tab.log_line(f"Jogo ativo: {game.label}")

    # ------------------------------------------------------------------ eventos

    def _drain_events(self):
        if self._closing:
            return

        try:
            while True:
                self.bot_tab.on_event(self.controller.events.get_nowait())
        except queue.Empty:
            pass

        self._drain_job = self.after(DRAIN_INTERVAL_MS, self._drain_events)

    def _on_close(self):
        if self.controller.is_running or self.controller.browser_open:
            if not messagebox.askokcancel(
                "Sair", "Fechar o app vai parar o helper e fechar o Chrome. Continuar?"
            ):
                return

        # Cancelar antes de destruir: um after() pendente disparando durante a
        # destruição vira "invalid command name" no console — barulho sem
        # utilidade, e confuso pra quem for depurar outra coisa.
        self._closing = True
        if self._drain_job is not None:
            try:
                self.after_cancel(self._drain_job)
            except tk.TclError:
                pass
            self._drain_job = None

        self.controller.shutdown()
        self.destroy()


def main():
    App().mainloop()
