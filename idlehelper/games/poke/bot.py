"""O bot — porte do backend/bundle-source/content.js para Selenium.

A lógica é a mesma da versão JavaScript (auto hunt, auto catch, auto compra) e o
loop mantém o mesmo intervalo. O que mudou é como o DOM é lido e clicado:

  LEITURA  — um único execute_script por tick devolve o estado inteiro da tela
             (cidade, lista de captura, estoque de bolas). Fazer dez
             find_element por tick custaria dez viagens até o navegador.

  CLIQUE   — Selenium, não .click() de JavaScript. O clique do Selenium entra
             pelo CDP como evento de entrada do navegador, indistinguível de um
             clique humano do ponto de vista da página. Um clique via JS chega
             com isTrusted=false.

React re-renderiza a lista de captura a todo momento, então todo clique busca o
elemento imediatamente antes de usá-lo e trata StaleElementReferenceException
como "a tela mudou, tento no próximo tick".
"""

import re
import time

from selenium.common.exceptions import StaleElementReferenceException, WebDriverException
from selenium.webdriver.common.by import By

from ... import browser
from ..base import BaseBot
from . import selectors
from .data import BALL_BY_ID, BALL_TYPES

# "🎉 Pikachu capturado com Great Ball" -> Pikachu
CAPTURE_RE = re.compile(r"🎉\s*(.*?)\s+capturado", re.IGNORECASE)

# Um snapshot da tela por tick.
STATE_SCRIPT = """
const S = arguments[0];
const q = (s) => document.querySelector(s);
const qa = (s) => Array.prototype.slice.call(document.querySelectorAll(s));
const vis = (e) => !!(e && e.offsetWidth > 0 && e.offsetHeight > 0);
const txt = (e) => (e && e.textContent ? e.textContent.trim() : '');
const num = (s) => { const n = parseInt(s, 10); return isNaN(n) ? 0 : n; };

const capList = q(S.capList);

return {
  ready: !!(q(S.dockHome) || q(S.marketCta) || capList),
  inCity: vis(q(S.marketCta)),
  flash: txt(q(S.capFlash)),
  hasShopLink: vis(q(S.shopLink)),
  rows: capList
    ? qa(S.capList + ' ' + S.capRow).map(function (row) {
        return {
          name: txt(row.querySelector(S.capName)),
          canThrow: vis(row.querySelector(S.capThrow))
        };
      })
    : [],
  balls: qa(S.ballChip).map(function (chip) {
    const img = chip.querySelector(S.ballIcon);
    return {
      title: chip.getAttribute('title') || '',
      src: img ? (img.getAttribute('src') || '') : '',
      count: num(txt(chip.querySelector(S.ballCount))),
      on: chip.classList.contains('on')
    };
  })
};
"""

# Estado da loja de pokébolas, lido só quando a janela está aberta. A ordem das
# linhas aqui é a mesma que o find_elements devolve depois, e é por índice que o
# clique encontra a linha certa.
SHOP_SCRIPT = """
const S = arguments[0];
const txt = (e) => (e && e.textContent ? e.textContent.trim() : '');

return Array.prototype.slice.call(document.querySelectorAll(S.shopRow)).map(function (row) {
  const own = txt(row.querySelector(S.shopRowOwn)).match(/(\\d+)\\s*×/);
  return {
    name: txt(row.querySelector(S.shopRowName)),
    own: own ? parseInt(own[1], 10) : 0
  };
});
"""


class PokeBot(BaseBot):
    """Um tique de cada vez, dirigido pelas configurações que a UI edita."""

    # Intervalo do content.js: dá tempo do React re-renderizar entre uma ação e
    # a leitura seguinte.
    tick_interval = 1.5

    def __init__(self, driver, settings: dict, emit, should_stop):
        super().__init__(driver, settings, emit, should_stop)

        self.sel = selectors.as_dict()

        self.is_processing = False
        self.in_active_hunt = False
        self.is_buying_balls = False

        self.caught_counts = {}
        self.last_flash = ""

        # Ligado quando a UI aperta "Iniciar Auto Hunt": manda o próximo tick
        # fazer a viagem inicial até a hunt.
        self.flow_requested = False

    # ------------------------------------------------------------- utilidades

    def reset_catch_counts(self):
        self.caught_counts = {}
        self.last_flash = ""

    # ------------------------------------------------------------ leitura DOM

    def read_state(self) -> dict | None:
        return self.script(STATE_SCRIPT, self.sel)

    # ------------------------------------------------------------ ações no DOM

    def wait_for_city(self, max_wait: float = 10.0) -> bool:
        end = time.time() + max_wait
        while time.time() < end and not self.should_stop():
            state = self.read_state()
            if state and state.get("inCity"):
                return True
            self.sleep(0.5)
        return False

    # ------------------------------------------------------- captura por flash

    def check_capture_flash(self, flash_text: str):
        """Conta capturas lendo o aviso que o jogo mostra ao capturar."""
        text = (flash_text or "").strip()
        if not text or text == self.last_flash:
            return

        if "capturado com" not in text:
            return

        self.last_flash = text
        match = CAPTURE_RE.search(text)
        if not match:
            return

        name = match.group(1).strip()
        key = name.lower()
        self.caught_counts[key] = self.caught_counts.get(key, 0) + 1
        self.status(f"✅ {name} capturado! Total nesta sessão: {self.caught_counts[key]}")

    # -------------------------------------------------------------- pokébolas

    @staticmethod
    def _chip_matches(chip: dict, ball: dict) -> bool:
        title = (chip.get("title") or "").lower()
        src = chip.get("src") or ""
        return ball["name"].lower() in title or ball["id"] in src or ball["icon"] in src

    def _find_chip_index(self, state: dict, ball_id: str):
        ball = BALL_BY_ID.get(ball_id)
        if not ball:
            return None
        for index, chip in enumerate(state.get("balls") or []):
            if self._chip_matches(chip, ball):
                return index
        return None

    def ball_stock(self, state: dict, ball_id: str):
        index = self._find_chip_index(state, ball_id)
        if index is None:
            return None
        return state["balls"][index].get("count", 0)

    def select_best_available_ball(self, state: dict, priority_ids: list):
        """Seleciona a primeira bola da prioridade que tenha estoque.

        Devolve o id da bola escolhida, ou None se nenhuma serve.
        """
        for ball_id in priority_ids:
            index = self._find_chip_index(state, ball_id)
            if index is None:
                continue

            chip = state["balls"][index]
            if chip.get("count", 0) <= 0:
                continue

            if not chip.get("on"):
                chips = self.driver.find_elements(By.CSS_SELECTOR, selectors.BALL_CHIP)
                if index >= len(chips):
                    continue
                if not browser.click(self.driver, chips[index]):
                    continue
                self.sleep(0.3)

            return ball_id

        return None

    # ------------------------------------------------------------ auto compra

    def needs_purchase(self, state: dict) -> bool:
        for ball in BALL_TYPES:
            cfg = (self.settings.get("autoBuy") or {}).get(ball["id"])
            if not cfg or not cfg.get("enabled"):
                continue

            stock = self.ball_stock(state, ball["id"])
            if stock is not None and stock < int(cfg.get("min") or 0):
                return True
        return False

    def process_shop_purchases(self):
        try:
            rows = self.driver.execute_script(SHOP_SCRIPT, self.sel) or []
        except WebDriverException:
            return

        for ball in BALL_TYPES:
            cfg = (self.settings.get("autoBuy") or {}).get(ball["id"])
            if not cfg or not cfg.get("enabled"):
                continue

            min_qty = int(cfg.get("min") or 0)
            buy_qty = int(cfg.get("buyQty") or 10)

            row_index = next(
                (i for i, row in enumerate(rows) if row.get("name") == ball["name"]),
                None,
            )
            if row_index is None:
                continue

            if rows[row_index].get("own", 0) >= min_qty:
                continue

            self.status(
                f"🛒 Comprando {ball['name']}... "
                f"Estoque ({rows[row_index]['own']}) < Mínimo ({min_qty})"
            )

            # O jogo vende de 10 em 10; a quantidade desejada vira N cliques.
            for _ in range(max(1, -(-buy_qty // 10))):
                if self.should_stop():
                    return
                if not self._click_shop_plus10(row_index):
                    break
                # Espera o React renderizar a confirmação antes do próximo clique.
                self.sleep(0.45)

    def _click_shop_plus10(self, row_index: int) -> bool:
        try:
            rows = self.driver.find_elements(By.CSS_SELECTOR, selectors.SHOP_ROW)
            if row_index >= len(rows):
                return False

            for button in rows[row_index].find_elements(By.CSS_SELECTOR, selectors.SHOP_BUY_BUTTON):
                if (button.text or "").strip() == "+10":
                    return browser.click(self.driver, button)
        except (StaleElementReferenceException, WebDriverException):
            return False
        return False

    def check_and_auto_buy(self, state: dict):
        if self.is_buying_balls:
            return
        if not self.settings.get("helperEnabled") or not self.settings.get("autoHuntRunning"):
            return

        auto_buy = self.settings.get("autoBuy") or {}
        if not any(cfg.get("enabled") for cfg in auto_buy.values()):
            return

        if not self.needs_purchase(state):
            return

        if not state.get("hasShopLink"):
            return

        self.is_buying_balls = True
        try:
            if not self.click_css(selectors.SHOP_LINK):
                return

            if not self.wait_css(selectors.SHOP_WINDOW, 3.0):
                return

            self.sleep(0.4)          # animação de abertura da modal
            self.process_shop_purchases()
            self.sleep(0.5)          # deixa o React fechar as notificações de compra

            if self.click_css(selectors.SHOP_CLOSE):
                self.sleep(0.5)
        except WebDriverException as err:
            self.status(f"Erro durante a compra: {err.__class__.__name__}")
        finally:
            self.is_buying_balls = False

    # -------------------------------------------------------------- auto catch

    def perform_auto_catch(self, state: dict):
        if not self.settings.get("autoCatchEnabled"):
            return
        if not self.settings.get("autoHuntRunning"):
            return
        if state.get("inCity") or self.is_buying_balls:
            return

        self.check_capture_flash(state.get("flash"))

        rows = state.get("rows") or []
        if not rows:
            return

        mode = self.settings.get("autoCatchMode", "all")

        for index, row in enumerate(rows):
            if self.should_stop():
                return
            if not row.get("canThrow"):
                continue

            name = (row.get("name") or "").strip()
            if not name:
                continue

            key = name.lower()

            if mode == "all":
                priority = self.settings.get("globalBallPriority") or []
            else:
                matched = next(
                    (item for item in self.settings.get("catchList") or []
                     if (item.get("name") or "").strip().lower() == key),
                    None,
                )
                if not matched:
                    continue

                max_catches = int(matched.get("maxCatches") or 0)
                if max_catches > 0 and self.caught_counts.get(key, 0) >= max_catches:
                    continue

                priority = matched.get("ballPriority") or []

            active = [b["id"] for b in priority if b.get("enabled") is not False]
            if not active:
                continue

            ball_id = self.select_best_available_ball(state, active)
            if not ball_id:
                continue

            if self._click_throw(index):
                self.status(f"Lançando {ball_id.upper()} em {name}...")
                self.sleep(0.6)

                fresh = self.read_state()
                if fresh:
                    self.check_and_auto_buy(fresh)

            # Uma bola por tick: o content.js também parava no primeiro lance.
            return

    def _click_throw(self, row_index: int) -> bool:
        try:
            rows = self.driver.find_elements(
                By.CSS_SELECTOR, f"{selectors.CAP_LIST} {selectors.CAP_ROW}"
            )
            if row_index >= len(rows):
                return False

            button = rows[row_index].find_element(By.CSS_SELECTOR, selectors.CAP_THROW)
            return browser.click(self.driver, button)
        except (StaleElementReferenceException, WebDriverException):
            # A lista re-renderizou entre o snapshot e o clique. Próximo tick.
            return False

    # ------------------------------------------------------------- cura/viagem

    def perform_heal_sequence(self) -> bool:
        self.status("Iniciando rotina de cura...")

        self.click_with_retry(selectors.DOCK_HOME, 5, 0.4)
        self.sleep(0.7)

        self.status("Conversando com a Enfermeira...")
        if not self.click_with_retry(selectors.NPC_TALK, 8, 0.5):
            return False

        self.sleep(0.7)
        self.status("Curando equipe...")
        if not self.click_with_retry(selectors.NPC_DIALOG, 8, 0.5):
            return False

        self.status("Equipe curada com sucesso!")
        self.sleep(0.9)
        return True

    def perform_travel_to_hunt(self, target: str) -> bool:
        self.status(f"Abrindo mapa para viajar até {target}...")

        if not self.click_css(selectors.DOCK_MAP):
            # Fallback: o ícone do mapa dentro de um botão sem data-guide.
            image = browser.find_visible(self.driver, selectors.DOCK_MAP_FALLBACK_IMG)
            button = None
            if image:
                try:
                    button = self.driver.execute_script("return arguments[0].closest('button');", image)
                except WebDriverException:
                    button = None

            if not browser.click(self.driver, button):
                self.status("Erro: botão de mapa não encontrado.")
                return False

        self.sleep(0.9)

        search = (browser.find_visible(self.driver, selectors.MAP_SEARCH)
                  or browser.find_visible(self.driver, selectors.MAP_SEARCH_FALLBACK))
        if search:
            browser.type_into(self.driver, search, target)
            self.sleep(0.5)

        index = self._find_hunt_button(target)
        if index is None:
            self.status(f'Hunt "{target}" não encontrada no mapa.')
            return False

        try:
            buttons = self.driver.find_elements(By.CSS_SELECTOR, selectors.MAP_HUNT_BUTTONS)
            if index >= len(buttons) or not browser.click(self.driver, buttons[index]):
                return False
        except WebDriverException:
            return False

        self.status(f"Viajando para: {target}")
        self.sleep(1.8)
        return True

    def _find_hunt_button(self, target: str):
        """Índice do botão do mapa cujo título ou texto casa com a hunt."""
        try:
            entries = self.driver.execute_script(
                "return Array.prototype.slice.call(document.querySelectorAll(arguments[0]))"
                ".map(function (b) {"
                "  return { title: b.getAttribute('title') || '',"
                "           text: (b.textContent || '').trim() };"
                "});",
                selectors.MAP_HUNT_BUTTONS,
            ) or []
        except WebDriverException:
            return None

        needle = target.lower()
        for index, entry in enumerate(entries):
            if needle in (entry.get("title") or "").lower() or needle in (entry.get("text") or "").lower():
                return index
        return None

    # ------------------------------------------------------------ fluxo e tick

    def execute_auto_hunt_flow(self, state: dict):
        if self.is_processing:
            return
        if not self.settings.get("autoHuntRunning") or not self.settings.get("selectedHunt"):
            return

        self.is_processing = True
        try:
            if not state.get("inCity"):
                self.status("Jogador na hunt. Forçando retorno para a cidade...")
                self.click_with_retry(selectors.DOCK_HOME, 5, 0.4)

                if not self.wait_for_city(10.0):
                    self.status("Erro: o botão de mercado não apareceu a tempo.")
                    return

            if self.settings.get("autoHealEnabled"):
                self.perform_heal_sequence()

            if self.perform_travel_to_hunt(self.settings["selectedHunt"]):
                self.in_active_hunt = True
                self.status(f"Em caça ativa em: {self.settings['selectedHunt']}")
            else:
                self.in_active_hunt = False
        except WebDriverException as err:
            self.status(f"Erro inesperado no fluxo: {err.__class__.__name__}")
            self.in_active_hunt = False
        finally:
            self.is_processing = False

    def tick(self):
        """Um passo do loop. Mesma árvore de decisão do tick() do content.js."""
        if not self.settings.get("helperEnabled"):
            return
        if self.is_processing or self.is_buying_balls:
            return

        state = self.read_state()
        if not state or not state.get("ready"):
            return

        if not (self.settings.get("autoHuntRunning") and self.settings.get("selectedHunt")):
            return

        # Viagem inicial, pedida pelo botão "Iniciar Auto Hunt".
        if self.flow_requested:
            self.flow_requested = False
            self.execute_auto_hunt_flow(state)
            return

        if self.in_active_hunt and state.get("inCity"):
            self.status("Detecção de morte ou retorno à cidade!")
            self.in_active_hunt = False

            if not self.settings.get("autoReturnEnabled"):
                self.status("Auto Return desligado. Pausando Auto Hunt.")
                self.settings["autoHuntRunning"] = False
                return

            self.execute_auto_hunt_flow(state)
            return

        if not state.get("inCity"):
            self.perform_auto_catch(state)

