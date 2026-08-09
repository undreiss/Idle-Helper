"""Contrato de um jogo e a base dos dois bots.

Cada jogo (games/poke, games/baiak) entrega um GameProfile: onde fica o site,
como logar, como saber que a página do jogo carregou, qual bot roda e qual
painel a UI desenha. Fora isso, o app inteiro é agnóstico.
"""

import time

from selenium.common.exceptions import WebDriverException

from .. import browser


class GameProfile:
    """Descrição de um jogo. Cada módulo de jogo instancia uma subclasse."""

    id = ""            # identificador curto, vira nome de pasta
    label = ""         # nome mostrado na UI
    site_base = ""     # raiz do site
    login_url = ""     # onde o login acontece
    play_url = ""      # a página do jogo

    # ---- ciclo de vida (implementado por cada jogo) ----

    def in_game(self, driver) -> bool:
        """A página do jogo carregou de verdade (não é só a URL)."""
        raise NotImplementedError

    def ensure_game(self, driver, email, password, log, should_stop):
        """Deixa o navegador dentro do jogo, logando se precisar.

        Levanta ManualStepRequired quando a tela pede captcha ou segundo fator —
        o app não resolve nenhum dos dois.
        """
        raise NotImplementedError

    def make_bot(self, driver, settings, emit, should_stop):
        raise NotImplementedError

    def make_panel(self, parent, controller):
        raise NotImplementedError

    # ---- configurações ----

    def default_settings(self) -> dict:
        raise NotImplementedError

    def normalize_settings(self, raw: dict) -> dict:
        raise NotImplementedError


class BaseBot:
    """O que os dois bots compartilham: loop, status e cliques.

    Cada jogo implementa `tick()`. O resto — ritmo do loop, parada limpa,
    tratamento de erro — é igual nos dois.
    """

    tick_interval = 1.0

    def __init__(self, driver, settings: dict, emit, should_stop):
        self.driver = driver
        self.settings = settings      # dicionário vivo, editado pela UI
        self.emit = emit              # callback de status (thread-safe)
        self.should_stop = should_stop

    # ------------------------------------------------------------- utilidades

    def status(self, message: str):
        self.emit(message)

    def sleep(self, seconds: float):
        browser.wait(seconds, self.should_stop)

    def save(self):
        """Gancho pra persistir settings depois que o bot mexe neles."""
        callback = getattr(self, "on_settings_changed", None)
        if callback:
            callback()

    # ------------------------------------------------------------ ações no DOM

    def click_css(self, css: str) -> bool:
        return browser.click_css(self.driver, css)

    def on_trap(self, what):
        """Gancho: chamado quando uma busca por texto esbarra numa isca
        anti-bot. Cada jogo decide o que fazer (o padrão é ignorar em
        silêncio); o clique já foi recusado antes de chegar aqui."""

    def click_text(self, text: str) -> bool:
        return browser.click_text(self.driver, text, on_trap=self.on_trap)

    def click_with_retry(self, css: str, attempts: int = 8, interval: float = 0.5) -> bool:
        """Equivalente ao clickWithRetry() dos content scripts."""
        for _ in range(attempts):
            if self.should_stop():
                return False
            if self.click_css(css):
                return True
            self.sleep(interval)
        return False

    def wait_css(self, css: str, timeout: float = 3.0) -> bool:
        return browser.wait_for_css(self.driver, css, timeout, self.should_stop)

    def script(self, js: str, *args, default=None):
        try:
            return self.driver.execute_script(js, *args)
        except WebDriverException:
            return default

    # ------------------------------------------------------------------- loop

    def tick(self):
        raise NotImplementedError

    def on_start(self):
        """Chamado uma vez, quando o loop começa."""

    def run(self):
        self.status("Helper inicializado.")
        self.on_start()

        while not self.should_stop():
            started = time.time()
            try:
                self.tick()
            except WebDriverException as err:
                self.status(f"Navegador não respondeu: {err.__class__.__name__}")
                self.sleep(3.0)
            except Exception as err:  # noqa: BLE001 — um tick ruim não derruba o app
                self.status(f"Erro no tick: {err}")

            self.sleep(max(0.0, self.tick_interval - (time.time() - started)))
