"""Bot do Baiak Idle — porte do content.js v1.0.8 para Selenium.

A lógica é a mesma da versão JavaScript: auto boss (por lista de prioridade),
auto hunt (reentrar quando cai na cidade), auto return (party morta ou HP
crítico), auto transfer pra backpack e auto sell.

O que mudou é como o DOM é lido e clicado:

  LEITURA — um execute_script por tique devolve o estado inteiro (onde estou,
            party, contexto). Uma dúzia de find_element por tique seriam uma
            dúzia de viagens até o navegador.

  CLIQUE  — Selenium, não .click() de JavaScript. O clique do Selenium entra
            pelo CDP como evento de entrada do navegador. Era justamente isso
            que o simulateHumanInteraction() do content.js tentava imitar na
            marra, forjando MouseEvents com isTrusted mentido (que o navegador
            ignora). Aqui o clique é real, e a simulação some.

  ACHAR   — quando o alvo só é identificável pelo texto (os botões "Hunts",
            "Chefes", "vender tudo"), o JS carimba o elemento com um atributo e
            o Selenium clica no carimbo. Achar em JS, clicar de verdade.
"""

import time

from ... import browser
from ...browser import MARK_ATTR
from ..base import BaseBot
from . import data, selectors

# Um retrato da tela por tique.
STATE_SCRIPT = """
const S = arguments[0];
const q = (s) => document.querySelector(s);
const qa = (s) => Array.prototype.slice.call(document.querySelectorAll(s));
const txt = (e) => (e && e.textContent ? e.textContent.trim() : '');
// Todas as modais do jogo já nascem no HTML; só a geometria diz se estão abertas.
const vis = (e) => { if (!e) return false; const r = e.getBoundingClientRect();
                     return r.width > 0 && r.height > 0; };

const wave = q(S.waveTitle);
const waveText = txt(wave);

return {
  ready: !!wave,
  wave: waveText,
  inCity: waveText.toLowerCase().includes(S.cityWord),
  bossWait: vis(q(S.bossWaitOverlay)),
  offlineModal: vis(q(S.offlineModal)),
  dailyNotice: vis(q(S.dailyNotice)),
  party: qa(S.partyMember).map(function (m) {
    const dead = m.classList.contains('dead');
    const hp = txt(m.querySelector(S.partyHp)).split('/');
    let cur = 0, max = 0;
    if (!dead && hp.length === 2) {
      cur = parseInt(hp[0].replace(/\\D/g, ''), 10) || 0;
      max = parseInt(hp[1].replace(/\\D/g, ''), 10) || 0;
    }
    return { isDead: dead || cur <= 0, pct: max > 0 ? (cur / max) * 100 : 0 };
  }),
  sellReady: (function () {
    const b = q(S.sellAll);
    if (!b) return false;
    return !(b.disabled || b.hasAttribute('disabled')
             || b.getAttribute('aria-disabled') === 'true'
             || b.classList.contains('disabled'));
  })()
};
"""

# Carimba a célula do boss de maior prioridade que esteja disponível.
# Devolve o nome encontrado (ou null), pra que o log diga em quem bateu.
MARK_BOSS_SCRIPT = """
const [attr, priority, sel] = arguments;
document.querySelectorAll('[' + attr + ']').forEach(e => e.removeAttribute(attr));

const cells = Array.prototype.slice.call(document.querySelectorAll(sel.cell));
const usable = (b) => b && !b.disabled && !b.hasAttribute('disabled')
  && b.getAttribute('aria-disabled') !== 'true' && !b.classList.contains('disabled');

for (const wanted of priority) {
  const target = wanted.toLowerCase();

  const cell = cells.find(function (c) {
    const nameEl = c.querySelector(sel.cellName);
    const name = nameEl ? nameEl.textContent.trim().toLowerCase() : '';
    const tip = (c.getAttribute('title') || c.getAttribute('data-tip') || '')
      .split('·')[0].trim().toLowerCase();
    return name === target || tip === target;
  });

  if (!cell) continue;
  if (cell.classList.contains('locked')) continue;
  if (cell.querySelector(sel.cellCd)) continue;      // em cooldown

  const go = cell.querySelector(sel.cellGo);
  if (!usable(go)) continue;

  // Carimba a CÉLULA, não o botão: o "Enfrentar" mora em .boss-cell-detail e
  // só fica visível quando a célula abre (classe `expanded`). Carimbar o botão
  // fechado dava "não consegui atacar" — ele existe no DOM, mas ninguém
  // consegue clicar no que não está na tela.
  cell.setAttribute(attr, '');
  return { name: wanted, expanded: cell.classList.contains(sel.expandedClass) };
}
return null;
"""

# Move o carimbo da célula do boss pro botão "Enfrentar" dela, depois que a
# célula foi clicada e abriu. Mesmo desenho do MARK_HUNT_GO_SCRIPT.
MARK_BOSS_GO_SCRIPT = """
const [attr, sel] = arguments;
const cell = document.querySelector('[' + attr + ']');
if (!cell) return false;

const go = cell.querySelector(sel.cellGo);
if (!go) return false;

cell.removeAttribute(attr);
go.setAttribute(attr, '');
return true;
"""

# Carimba a linha da hunt pelo nome exato.
MARK_HUNT_SCRIPT = """
const [attr, wanted, sel] = arguments;
document.querySelectorAll('[' + attr + ']').forEach(e => e.removeAttribute(attr));

const target = wanted.trim().toLowerCase();
for (const row of document.querySelectorAll(sel.row)) {
  const nameEl = row.querySelector(sel.rowName);
  if (nameEl && nameEl.textContent.trim().toLowerCase() === target) {
    row.setAttribute(attr, '');
    return true;
  }
}
return false;
"""

# Carimba o botão "Caçar" da linha já carimbada (o carimbo migra da linha
# pro botão depois que a linha é clicada e o botão aparece).
MARK_HUNT_GO_SCRIPT = """
const [attr, sel] = arguments;
const row = document.querySelector('[' + attr + ']');
if (!row) return false;
const go = row.querySelector(sel.go);
if (!go) return false;
row.removeAttribute(attr);
go.setAttribute(attr, '');
return true;
"""

# Cargas de boss restantes ("3/20" -> 3), ou null se o jogo não mostrar.
BOSS_CHARGES_SCRIPT = """
const el = document.querySelector(arguments[0]);
if (!el) return null;
const n = parseInt((el.textContent || '').trim().split('/')[0], 10);
return isNaN(n) ? null : n;
"""

# Retrato das duas grades: Loot Pouch (o que caiu) e Backpack (o que você já
# tem). O nome vem do atributo `alt` da imagem — é o mesmo texto que a
# Cyclopedia mostra, e o único identificador estável entre as duas telas.
# Empilháveis trazem a contagem no `.qty`; item único vale 1.
INVENTORY_SCRIPT = """
const [pouchSel, packSel] = arguments;

const read = (sel) => Array.prototype.slice.call(document.querySelectorAll(sel))
  .map(function (cell, index) {
    const img = cell.querySelector('img');
    const qtyEl = cell.querySelector('.qty');
    const qty = qtyEl ? parseInt((qtyEl.textContent || '').replace(/[^0-9]/g, ''), 10) : 1;
    const tier = parseInt(cell.getAttribute('data-tier') || '0', 10);

    return {
      index: index,
      name: ((img && img.getAttribute('alt')) || '').trim().toLowerCase(),
      tier: isNaN(tier) ? 0 : tier,
      qty: (isNaN(qty) || qty < 1) ? 1 : qty,
      tip: (cell.getAttribute('data-tiphtml') || '').toLowerCase(),
      empty: !img
    };
  })
  .filter(function (c) { return !c.empty; });

return { pouch: read(pouchSel), pack: read(packSel) };
"""

# Carimba o "Desligado" DA LINHA da proteção de loot de boss.
#
# Procurar "qualquer botão escrito Desligado na modal" é frágil: a tela de Loot
# config tem várias linhas de configuração e todas usam o mesmo par
# Ligado/Desligado. Aqui a busca começa pela linha certa, pelo rótulo dela.
#
# Devolve em que passo parou, pra que o log diga onde quebrou em vez de um
# genérico "não consegui".
MARK_PROTECTION_OFF_SCRIPT = """
const [attr, scopeSel, rowLabel, offText] = arguments;
document.querySelectorAll('[' + attr + ']').forEach(e => e.removeAttribute(attr));

const scope = document.querySelector(scopeSel);
if (!scope) return { step: 'modal-nao-encontrada' };

const want = rowLabel.trim().toLowerCase();
const rows = Array.prototype.slice.call(scope.querySelectorAll('.set-row'));
const row = rows.find(function (r) {
  const label = r.querySelector('span');
  return label && label.textContent.trim().toLowerCase() === want;
});
if (!row) return { step: 'linha-nao-encontrada' };

const off = Array.prototype.slice.call(row.querySelectorAll('.set-seg button'))
  .find(function (b) {
    return (b.textContent || '').trim().toLowerCase() === offText;
  });
if (!off) return { step: 'botao-nao-encontrado' };

// Já desligado: o próprio botão carrega a classe do estado ativo.
if (off.classList.contains('on')) return { step: 'ja-desligado' };

off.setAttribute(attr, '');
return { step: 'marcado' };
"""

# Carimba um botão pelo TEXTO, dentro de um escopo, podendo excluir uma classe.
#
# É o que separa os dois "Coletar tudo" do Armazém: mesmo texto, mesma classe
# base, vizinhos na tela, e o da Caixa de entrada (.chest-takeall) faz coisa
# completamente diferente do da Reward Chest. Aqui o alvo errado é excluído por
# seletor, não por posição — posição muda quando o jogo reordena a tela.
MARK_BTN_IN_SCOPE = """
const [attr, scopeSel, btnSel, wanted, excludeSel] = arguments;
document.querySelectorAll('[' + attr + ']').forEach(e => e.removeAttribute(attr));

const scope = scopeSel ? document.querySelector(scopeSel) : document;
if (!scope) return null;

const want = wanted.trim().toLowerCase();
for (const b of scope.querySelectorAll(btnSel)) {
  if (excludeSel && b.matches(excludeSel)) continue;
  const t = (b.textContent || '').trim().toLowerCase();
  if (t === want || t.indexOf(want) === 0) {
    b.setAttribute(attr, '');
    return b.textContent.trim();
  }
}
return null;
"""



def _describe(cells) -> str:
    """"Boss token x34, Silver token" — o que foi salvo, com nome.

    O log antes só dizia "N item(ns) transferido(s)", e com o Auto Collect isso
    não bastava: a coleta é seguida de uma venda, e sem os nomes não dá pra
    conferir se o que estava no Auto Loot chegou à backpack antes dela.
    """
    partes, total = [], len(cells)
    for cell in cells[:8]:
        nome = (cell.get("name") or "?").strip()
        qty = cell.get("qty") or 1
        partes.append(f"{nome} x{qty}" if qty > 1 else nome)

    if total > 8:
        partes.append(f"e mais {total - 8}")
    return ", ".join(partes)


class BaiakBot(BaseBot):
    # O content.js rodava a 300 ms. Mantido: o auto return depende de perceber a
    # party morrendo rápido, e cada tique agora é uma chamada só.
    tick_interval = 0.3

    def __init__(self, driver, settings, emit, should_stop):
        super().__init__(driver, settings, emit, should_stop)

        self.sel = {
            "waveTitle": selectors.WAVE_TITLE,
            "cityWord": selectors.CITY_WORD,
            "partyMember": selectors.PARTY_MEMBER,
            "partyHp": selectors.PARTY_HP,
            "sellAll": selectors.SELL_ALL,
            "bossWaitOverlay": selectors.BOSS_WAIT_OVERLAY,
            "offlineModal": selectors.OFFLINE_MODAL,
            "dailyNotice": selectors.DAILY_NOTICE,
        }

        self.returning = False
        self.reentering = False
        self.selling = False
        self.transferring = False
        self.executing_boss = False

        self._last_transfer = 0.0
        self._boss_retry_after = 0.0

        # Auto Collect - Boss. `pending` significa "sobraram bags no Reward
        # Chest porque a Loot Pouch encheu"; quem destrava é a próxima venda,
        # e `resume` é o aviso de que ela aconteceu.
        self.collecting = False
        self.collect_pending = False
        self.collect_resume = False

    # ------------------------------------------------------------ leitura DOM

    def read_state(self):
        return self.script(STATE_SCRIPT, self.sel)

    # ------------------------------------------------------------- navegação

    def open_teleport_menu(self, state=None) -> bool:
        """Abre o menu de teleporte e CONFIRMA que ele abriu.

        O #wave-title é um interruptor: o mesmo clique abre e fecha. A versão
        anterior pulava o clique quando o estado lido dizia que o menu já estava
        aberto — e era justamente isso que quebrava o Auto Boss. O menu fecha
        sozinho ao perder o foco, então "estava aberto quando li a tela" não
        garante "está aberto agora"; o clique economizado chegava a fechá-lo.

        Aqui não se confia em leitura anterior: clica, confere se alguma opção
        apareceu e, se não apareceu, tenta de novo — o que também conserta o
        caso do clique que caiu na alternância errada.
        """
        for _ in range(3):
            if self.should_stop():
                return False
            if browser.visible(self.driver, selectors.TP_ANY):
                return True
            if not self.click_css(selectors.WAVE_TITLE):
                self.status("Erro: não consegui clicar no título da onda "
                            "(é ele que abre o menu de teleporte).")
                return False
            if self.wait_css(selectors.TP_ANY, 2.0):
                return True

        return False

    def go_to_city(self, state) -> bool:
        if not state.get("ready"):
            return False
        if state.get("inCity"):
            return True

        if not self.open_teleport_menu(state):
            self.status("Erro: menu de teleporte não abriu.")
            return False

        if not (self.click_css(selectors.TP_CITY) or self.click_text("Cidade")):
            return False

        self.sleep(1.5)
        return True

    def wait_for_return_to_city(self, max_wait: float = 180.0) -> bool:
        """Espera a luta acabar. O jogo devolve o jogador à cidade sozinho."""
        self.status("Combatendo boss... Aguardando retorno para a cidade.")
        end = time.time() + max_wait

        while time.time() < end and not self.should_stop():
            if not self.settings.get("autoBossEnabled"):
                return False

            state = self.read_state() or {}

            # Enquanto a tela de espera está de pé, a luta É de verdade e o
            # relógio não corre: o limite existe pra detectar travamento, não
            # pra desistir de um boss demorado.
            if state.get("bossWait"):
                self.status("Luta de boss terminando... aguardando.")
                end = time.time() + max_wait
                self.sleep(1.0)
                continue

            if state.get("inCity"):
                self.status("Boss finalizado! Retornou para a cidade.")
                self.sleep(1.0)
                return True

            self.sleep(1.0)

        return False

    # ----------------------------------------------------------- auto boss

    def disable_auto_boss(self, message: str = ""):
        """Desliga o Auto Boss e devolve as rotinas que ele tinha suspendido."""
        self.settings["autoBossEnabled"] = False

        if self.settings.get("wasReturnEnabledBeforeBoss"):
            self.settings["autoReturnEnabled"] = True

        if self.settings.get("returnToHuntAfterBoss"):
            self.settings["autoHuntEnabled"] = True
            if self.settings.get("wasReenterEnabledBeforeBoss"):
                self.settings["autoReenterHuntEnabled"] = True
            self.status("Bosses finalizados! Reativando rotinas...")

        self.save()
        if message:
            self.status(message)

        # Antes de voltar pra hunt: recolher o que os bosses derrubaram. Uma
        # rodada só — se sobrar bag, o resto acontece em segundo plano, pelo
        # tique, e a caçada não fica esperando.
        if self.settings.get("autoCollectBossEnabled"):
            self.collect_boss_rewards()

        if self.settings.get("returnToHuntAfterBoss") and self.settings.get("selectedHunt"):
            self.reenter_hunt(self.settings["selectedHunt"])

    def execute_boss_flow(self, state):
        if self.executing_boss or self.returning or self.reentering:
            return
        if not self.settings.get("bossPriorityList"):
            return

        # Tentativa que falha volta pelo tique seguinte, 300 ms depois. Sem
        # freio, uma tela que não coopera vira três cliques por segundo no
        # título da onda — barulho no log e um padrão nada humano na página.
        if time.time() < self._boss_retry_after:
            return

        self.executing_boss = True
        failed = True
        try:
            self.status("Iniciando Auto Boss: indo para a cidade...")
            if not self.go_to_city(state):
                self.status("Erro ao tentar viajar para a cidade.")
                return

            if not self.open_teleport_menu():
                self.status("Erro: menu de teleporte não abriu.")
                return

            if not (self.click_css(selectors.TP_BOSS) or self.click_text("Chefes")):
                self.status('Erro: botão "Chefes" não encontrado.')
                return

            if not self.wait_css(selectors.BOSS_GRID, 4.0):
                self.status("Erro: modal de bosses não abriu.")
                return

            self.sleep(0.4)

            # Boss "Em andamento" com a grade aberta e nenhuma tela de espera na
            # frente = o jogo travou achando que uma luta ainda rola. Enquanto
            # isso durar, NENHUM outro boss aceita ser iniciado — era essa a
            # tentativa infinita. Só um F5 desfaz.
            if self._boss_stuck():
                return

            if self._out_of_charges():
                return

            self._reset_boss_filters()

            picked = self.script(MARK_BOSS_SCRIPT, MARK_ATTR,
                                 self.settings["bossPriorityList"], {
                                     "cell": selectors.BOSS_CELL,
                                     "cellName": selectors.BOSS_CELL_NAME,
                                     "cellGo": selectors.BOSS_CELL_GO,
                                     "cellCd": selectors.BOSS_CELL_CD,
                                     "expandedClass": selectors.BOSS_CELL_EXPANDED,
                                 })

            if not picked:
                self._close_boss_modal()
                self.disable_auto_boss("Todos os bosses da lista foram tentados ou estão em CD.")
                return

            name = picked["name"]

            # A célula precisa abrir antes: é o clique nela que revela o
            # "Enfrentar". Se já estiver aberta, clicar de novo a fecharia.
            if not picked.get("expanded"):
                if not browser.click_marked(self.driver, keep_mark=True):
                    self.status(f'Não consegui abrir a ficha de "{name}".')
                    return
                self.sleep(0.5)

            if not self.script(MARK_BOSS_GO_SCRIPT, MARK_ATTR,
                               {"cellGo": selectors.BOSS_CELL_GO}):
                self.status(f'Botão "Enfrentar" de "{name}" não encontrado.')
                return

            if not browser.click_marked(self.driver):
                self.status(f'Não consegui atacar "{name}".')
                return

            self.status(f'Atacando boss: "{name}"!')
            failed = False
            self.sleep(2.5)
            self.wait_for_return_to_city()

        finally:
            self.executing_boss = False
            self._boss_retry_after = time.time() + (data.BOSS_RETRY_COOLDOWN if failed else 0.0)

            # Falhou no meio? A modal do boss ficou aberta POR CIMA do
            # #wave-title, e a próxima tentativa não conseguiria nem abrir o
            # menu de teleporte — o phSafe recusa, com razão, clicar num
            # elemento coberto. Deixar a tela limpa é parte de desistir.
            if failed:
                browser.clear_marks(self.driver)
                if browser.visible(self.driver, selectors.BOSS_MODAL):
                    self._close_boss_modal()

    def _boss_stuck(self) -> bool:
        """Há boss "Em andamento" na grade, mas nenhuma luta de verdade?

        A tela de espera (`#boss-wait-overlay`) é o sinal de luta legítima em
        curso — nesse caso o tique nem chega aqui. Sem ela, um "Em andamento"
        pendurado é estado quebrado do jogo, e recarregar é o que o jogador
        faria na mão.
        """
        stuck = self.script(
            "const c = document.querySelector(arguments[0]);"
            "if (!c) return null;"
            "const n = c.querySelector(arguments[1]);"
            "return n ? n.textContent.trim() : '';",
            selectors.BOSS_ACTIVE_IN_GRID, selectors.BOSS_CELL_NAME,
        )

        if stuck is None:
            return False

        if browser.visible(self.driver, selectors.BOSS_WAIT_OVERLAY):
            return False   # a luta é real; quem espera é o tique

        self.emit(f'Boss "{stuck}" ficou preso em "Em andamento". '
                  "Recarregando a página pra destravar.", "warn")
        self.reload_page()
        return True

    def reload_page(self):
        """F5. O jogo remonta e o tique retoma do zero — inclusive a modal de
        recompensa offline, que reaparece como num login novo."""
        try:
            self.driver.refresh()
        except Exception:  # noqa: BLE001 — sem navegador não há o que recarregar
            return

        self.sleep(data.RELOAD_SETTLE)
        self.status("Página recarregada. Retomando.")

    def _out_of_charges(self) -> bool:
        charges = self.script(BOSS_CHARGES_SCRIPT, selectors.BOSS_CHARGES)
        if charges is None or charges > 0:
            return False

        self.status("Cargas de boss esgotadas. Fechando modal...")
        self._close_boss_modal()
        self.sleep(0.5)
        self.disable_auto_boss("Sem cargas de boss disponíveis hoje.")
        return True

    def _reset_boss_filters(self):
        """Limpa a busca e volta pra aba "todos" — senão um filtro de sessão
        anterior esconde justamente o boss da lista."""
        search = self._find(selectors.BOSS_SEARCH)
        if search:
            self._clear_input(search)

        self.click_css(selectors.BOSS_CATEGORY_ALL)
        self.sleep(0.3)

    def _close_boss_modal(self):
        if not self.click_css(selectors.BOSS_MODAL_CLOSE):
            self.click_css(selectors.WAVE_TITLE)

    # ------------------------------------------- Auto Collect — loot de boss

    def _mark_btn(self, scope, btn_sel, text, exclude=None):
        return self.script(MARK_BTN_IN_SCOPE, MARK_ATTR, scope, btn_sel, text, exclude)

    def _click_marked(self) -> bool:
        return browser.click_marked(self.driver, on_trap=self.on_trap)

    def _open_chest(self) -> bool:
        if browser.visible(self.driver, selectors.CHEST_MODAL):
            return True
        if not self.click_css(selectors.CHEST_TAB):
            return False
        return self.wait_css(selectors.CHEST_MODAL, 3.0)

    def _close_chest(self):
        self.click_css(selectors.CHEST_MODAL_CLOSE)
        self.sleep(0.3)

    def _open_reward_tab(self) -> bool:
        if not self._mark_btn(selectors.CHEST_MODAL, selectors.CHEST_SIDE_BTN,
                              selectors.REWARD_TAB_TEXT):
            return False
        if not self._click_marked():
            return False
        self.sleep(0.4)
        return True

    def _take_all_rewards(self) -> bool:
        """Clica no "Coletar tudo" DO REWARD CHEST.

        O da Caixa de entrada tem o mesmo texto e fica ao lado; ele é excluído
        pela classe, não pela ordem na tela.
        """
        if not self._mark_btn(selectors.CHEST_MODAL, "button",
                              selectors.CHEST_TAKE_ALL_TEXT,
                              selectors.CHEST_TAKE_ALL_INBOX):
            return False
        if not self._click_marked():
            return False
        self.sleep(1.2)
        return True

    def _rewards_left(self) -> int:
        return self.script("return document.querySelectorAll(arguments[0]).length;",
                           selectors.REWARD_CARD, default=0) or 0

    def _protected_loot_notice(self):
        """Texto do aviso de loot de boss protegido, ou None se não houver.

        Devolve exatamente o que o jogo escreve ("9 item(ns) de boss
        protegido(s)") pra que o log diga quanto está em jogo.
        """
        if not browser.visible(self.driver, selectors.REWARD_BANNER):
            return None

        texto = self.script(
            "const e = document.querySelector(arguments[0]);"
            "return e ? e.textContent.trim() : '';",
            selectors.REWARD_BANNER_TEXT,
        )
        return texto or "há loot de boss protegido"

    def _wait_protection_row(self, timeout: float) -> dict:
        """Espera a linha "Loot de boss" aparecer, carimbando quando aparecer.

        Devolve o último resultado do script — inclusive o de falha, pra que o
        log diga em que passo parou depois de esgotar a espera.
        """
        end = time.time() + timeout
        found = {}

        while time.time() < end and not self.should_stop():
            found = self.script(MARK_PROTECTION_OFF_SCRIPT, MARK_ATTR,
                                selectors.AUTOSELL_MODAL,
                                selectors.AUTOSELL_PROTECTION_ROW,
                                selectors.AUTOSELL_OFF_TEXT) or {}

            if found.get("step") in ("marcado", "ja-desligado"):
                return found

            self.sleep(0.25)

        return found

    def _release_loot_protection(self) -> bool:
        """Desliga a proteção que impede o loot de boss de ser vendido.

        O próprio jogo avisa que ela volta sozinha na primeira venda — por isso
        este passo se repete a cada rodada, e não uma vez só.
        """
        if not self.click_css(selectors.AUTOSELL_CFG):
            self.status("Auto Collect: botão de configurar a venda não encontrado.")
            return False

        if not self.wait_css(selectors.AUTOSELL_MODAL, 4.0):
            self.status("Auto Collect: a tela de Loot config não abriu.")
            return False

        try:
            # A modal abre na aba "Geral". A "Proteção" é outra aba, e é ela que
            # tem a linha "Loot de boss".
            if not browser.visible(self.driver, selectors.AUTOSELL_CAT_PROTECTION_ON):
                if not self.wait_css(selectors.AUTOSELL_CAT_PROTECTION, 3.0):
                    self.status('Auto Collect: aba "Proteção" não apareceu.')
                    return False
                self.click_css(selectors.AUTOSELL_CAT_PROTECTION)

            # Esperar a LINHA, não um tempo fixo. Trocar de aba re-renderiza o
            # painel inteiro, e o sono de 0,4 s que estava aqui às vezes media
            # antes da troca — o log acusava "linha-nao-encontrada" com a tela
            # certa ainda a caminho.
            found = self._wait_protection_row(data.PROTECTION_TAB_TIMEOUT)
            step = found.get("step")

            if step == "ja-desligado":
                self.status("Auto Collect: a proteção do loot já estava liberada.")
                return True

            if step != "marcado":
                self.status("Auto Collect: não achei o interruptor da proteção "
                            f"(parou em: {step}).")
                return False

            if not self._click_marked():
                self.status('Auto Collect: não consegui clicar em "Desligado".')
                return False

            # A confirmação ("Liberar até a venda") não aparece em toda versão
            # da tela; quando não aparece, o clique já valeu.
            if self.wait_css(selectors.CONFIRM_YES, 3.0):
                self.click_css(selectors.CONFIRM_YES)
                self.sleep(0.4)

            return True
        finally:
            # Fechar SEMPRE, inclusive quando dá errado. Sair daqui com o Loot
            # config aberto trava a tela inteira do jogo — foi exatamente assim
            # que o app ficou preso nessa janela.
            browser.clear_marks(self.driver)
            self.click_css(selectors.AUTOSELL_MODAL_CLOSE)
            self.sleep(0.3)

    def collect_boss_rewards(self) -> bool:
        """Uma rodada de coleta das bags de boss (Armazém → Reward Chest).

        Devolve True quando não sobrou nada. Devolve False quando ainda há bags
        esperando: a Loot Pouch encheu, e quem destrava é a próxima venda do
        Auto Sell — por isso a rotina não fica presa aqui esperando. Ela marca
        `collect_pending`, libera a proteção do loot e devolve o controle, pra
        que o personagem continue caçando enquanto isso.
        """
        if self.collecting:
            return False

        self.collecting = True
        try:
            if not self._open_chest():
                self.status("Auto Collect: não consegui abrir o Armazém.")
                return False

            if not self._open_reward_tab():
                self.status('Auto Collect: aba "Reward Chest" não encontrada.')
                self._close_chest()
                return False

            before = self._rewards_left()
            if not before:
                self._close_chest()
                self.collect_pending = False
                self.status("Auto Collect: nenhuma bag de boss esperando.")
                return True

            self.status(f"Auto Collect: {before} bag(s) de boss na Reward Chest.")

            if not self._take_all_rewards():
                self.status('Auto Collect: botão "Coletar tudo" não encontrado.')
                self._close_chest()
                return False

            left = self._rewards_left()
            if before - left > 0:
                self.status(f"Auto Collect: {before - left} bag(s) coletada(s).")

            if not left:
                self._close_chest()
                self.collect_pending = False
                self.status("Auto Collect: tudo coletado.")
                return True

            # Sobrou bag: a Loot Pouch encheu no meio da coleta.
            self.collect_pending = True
            self._close_chest()
            self.status(f"Auto Collect: {left} bag(s) esperando — a Loot Pouch encheu.")

            if not self.settings.get("autoSellEnabled"):
                self.emit("Auto Collect: o resto só sai depois de uma venda, e o "
                          "Auto Sell está desligado. Ligue-o ou venda na mão.", "warn")
                return False

            # A proteção NÃO é mexida aqui. Quem cuida dela é o Auto Sell, no
            # momento em que vai vender — é lá que ela importa, e é lá que o
            # jogo a restaura depois. Liberar antes da hora só deixava a janela
            # de configuração aberta atravancando a tela.
            self.status("Auto Collect: aguardando o Auto Sell abrir espaço.")
            return False
        finally:
            self.collecting = False

    # ------------------------------------------------------------- auto hunt

    def reenter_hunt(self, hunt_name: str):
        if self.reentering:
            return

        self.reentering = True
        try:
            self.status(f"Aguardando {data.DELAY_BEFORE_REENTER:.0f}s para entrar na hunt...")
            self.sleep(data.DELAY_BEFORE_REENTER)

            if not self.open_teleport_menu():
                self.status("Erro: menu de teleporte não abriu.")
                return

            if not self._open_hunt_list():
                self.status('Erro: botão "Hunts" não encontrado.')
                return

            self.sleep(0.3)

            search = self._find(selectors.HUNT_SEARCH)
            if search:
                self._clear_input(search)

            if self.click_css(selectors.HUNT_CATEGORY_ALL) or self.click_text("Todas"):
                self.sleep(0.3)

            marked = self.script(MARK_HUNT_SCRIPT, MARK_ATTR, hunt_name, {
                "row": selectors.HUNT_ROW,
                "rowName": selectors.HUNT_ROW_NAME,
            })

            if not marked:
                self.status(f'Erro: hunt "{hunt_name}" não encontrada.')
                return


            row = browser.find_visible(self.driver, f"[{MARK_ATTR}]")
            browser.click(self.driver, row)
            self.sleep(0.3)

            if not self.script(MARK_HUNT_GO_SCRIPT, MARK_ATTR, {"go": selectors.HUNT_GO}):
                self.status('Erro: botão "Caçar" não encontrado.')
                browser.clear_marks(self.driver)
                return

            if not browser.click_marked(self.driver):
                self.status('Erro: não consegui clicar em "Caçar".')
                return

            self.status(f"Indo para a hunt: {hunt_name}...")
            self.sleep(data.DELAY_AFTER_HUNT_CLICK)

            # O content.js desligava e religava o Auto Return aqui. O motivo:
            # durante a transição a party aparece vazia/zerada por um instante,
            # e o Auto Return leria isso como "todo mundo morreu" e mandaria
            # voltar pra cidade no exato momento em que se acabou de sair dela.
            self._suspend_auto_return()
            self.status("Entrada concluída! Auto Return reativado.")

        finally:
            self.reentering = False

    def _open_hunt_list(self) -> bool:
        for text in ("Hunts", "Fases"):
            if self.click_text(text):
                return True
        return self.click_css(selectors.TP_HUNTS)

    def _suspend_auto_return(self):
        was_enabled = self.settings.get("autoReturnEnabled")
        if not was_enabled:
            return

        self.settings["autoReturnEnabled"] = False
        self.save()
        self.sleep(0.5)
        self.settings["autoReturnEnabled"] = True
        self.save()

    # ----------------------------------------------------------- auto return

    def return_to_city(self, state):
        if self.returning or self.reentering:
            return
        if state.get("inCity"):
            return

        target_hunt = self.settings.get("selectedHunt") or state.get("wave") or ""

        self.returning = True
        try:
            self.status("Auto Return: voltando para a cidade...")
            self.click_css(selectors.WAVE_TITLE)

            if not (self.wait_css(selectors.TP_CITY, 0.8)
                    and self.click_css(selectors.TP_CITY)):
                self.sleep(2.5)
                return

            self.status("Auto Return: comando enviado!")

            should_reenter = (
                self.settings.get("autoReenterHuntEnabled")
                and target_hunt
                and selectors.CITY_WORD not in target_hunt.lower()
            )

            if should_reenter:
                self.sleep(1.0)
                self.returning = False
                self.reenter_hunt(target_hunt)
                return

            self.sleep(2.5)
        finally:
            self.returning = False

    def should_return(self, state) -> bool:
        party = state.get("party") or []
        if not party:
            return False

        alive = [m for m in party if not m.get("isDead")]
        minimum = int(self.settings.get("minAliveChars") or 1)
        limit = float(self.settings.get("autoReturnHpPercent") or 30)

        if len(alive) < minimum:
            return True

        # No limite exato de sobreviventes, um HP crítico já basta: perder mais
        # um personagem significaria não conseguir voltar.
        return len(alive) == minimum and any(m.get("pct", 0) <= limit for m in alive)

    # -------------------------------------------------- transferência e venda

    def transfer_items(self):
        if self.transferring:
            return
        if not (self.settings.get("autoTransferEnabled") or self.settings.get("autoLootEnabled")):
            return

        self.transferring = True
        try:
            grids = self.script(INVENTORY_SCRIPT, selectors.INVENTORY_CELL,
                                selectors.BACKPACK_CELL) or {}

            indexes = self._transfer_plan(grids.get("pouch") or [],
                                          grids.get("pack") or [])
            if not indexes:
                return

            from selenium.webdriver.common.by import By

            pouch = grids.get("pouch") or []
            by_index = {c["index"]: c for c in pouch}

            moved = []
            # De trás pra frente: transferir uma célula a remove da grade, e os
            # índices seguintes escorregariam.
            for index in sorted(indexes, reverse=True):
                if self.should_stop():
                    break
                try:
                    cells = self.driver.find_elements(By.CSS_SELECTOR, selectors.INVENTORY_CELL)
                    if index >= len(cells):
                        continue
                    if browser.shift_click(self.driver, cells[index]):
                        moved.append(by_index.get(index) or {})
                        self.sleep(data.DELAY_BETWEEN_ITEM_TRANSFER)
                except Exception:  # noqa: BLE001 — grade re-renderizou, próximo ciclo
                    break

            if moved:
                self.status(f"{len(moved)} item(ns) p/ backpack: {_describe(moved)}")
        finally:
            self.transferring = False

    def _transfer_plan(self, pouch, pack) -> list:
        """Decide quais células da Loot Pouch vão pra Backpack.

        Duas regras, nesta ordem:

        1. AUTO LOOT — item que está na lista tem a palavra final. Ele passa se
           a raridade alcança o mínimo escolhido E se você ainda não atingiu o
           teto de quantidade. O teto é conferido contra o que JÁ ESTÁ na
           backpack, e o que for transferido nesta rodada conta pro teto da
           próxima decisão (senão uma pilha de cinco entraria de uma vez num
           limite de um).

        2. RARIDADE — para o que não está na lista, vale o comportamento
           antigo: transfere se a raridade estiver marcada.

        Item na lista NÃO cai na regra de raridade: se você o listou e ele não
        passou, é porque você não o quer — não faz sentido o filtro genérico
        trazê-lo assim mesmo.
        """
        rules = {}
        if self.settings.get("autoLootEnabled"):
            for entry in self.settings.get("autoLootList") or []:
                name = str(entry.get("name") or "").strip().lower()
                if name:
                    rules[name] = entry

        have = {}
        for cell in pack:
            have[cell["name"]] = have.get(cell["name"], 0) + cell["qty"]

        tiers, words = self._wanted_rarities()
        by_rarity = self.settings.get("autoTransferEnabled") and tiers

        wanted = []
        for cell in pouch:
            rule = rules.get(cell["name"])

            if rule is not None:
                if cell["tier"] < int(rule.get("minTier") or 0):
                    continue

                limit = int(rule.get("maxQty") or 0)
                if limit and have.get(cell["name"], 0) >= limit:
                    continue

                wanted.append(cell["index"])
                have[cell["name"]] = have.get(cell["name"], 0) + cell["qty"]
                continue

            if not by_rarity:
                continue

            if str(cell["tier"]) in tiers or any(w in cell["tip"] for w in words):
                wanted.append(cell["index"])

        return wanted

    def _wanted_rarities(self):
        tiers, words = [], []
        for rarity in data.RARITIES:
            if self.settings.get(rarity["key"]):
                tiers.append(rarity["tier"])
                words.append(rarity["label"].lower())
                words.append(f"--rar-{rarity['tier']}")
        return tiers, words

    def auto_sell(self, state):
        if self.selling or not state.get("sellReady"):
            return

        self.selling = True
        try:
            if self.settings.get("autoTransferEnabled"):
                self.transfer_items()

            # A proteção do loot de boss volta sozinha DEPOIS DE CADA VENDA, e
            # é por isso que ela é liberada aqui e não na coleta: o momento
            # certo é este, e só quando há de fato algo protegido segurando —
            # o banner na Loot Pouch é esse sinal.
            protegido = self._protected_loot_notice()
            if protegido and self.settings.get("autoCollectBossEnabled"):
                self.status(f"Auto Sell: {protegido}. Liberando a proteção.")
                self._release_loot_protection()

            self.status("Auto Sell: vendendo o loot...")

            # Só pelo id. O texto do botão real é a contagem regressiva, e
            # "Vender tudo" é o texto da isca — procurar por ele era o bug.
            if not self.click_css(selectors.SELL_ALL):
                return

            # A confirmação só existe quando há o que vender.
            if self._wait_text(selectors.SELL_CONFIRM_TEXT, 1.5):
                self.sleep(0.1)
                if browser.click_text(self.driver, selectors.SELL_CONFIRM_TEXT,
                                      on_trap=self.on_trap):
                    self.status("Auto Sell: confirmado!")

            self.sleep(2.0)

            # A venda é o que devolve espaço na Loot Pouch — e é ela que o Auto
            # Collect está esperando pra continuar abrindo as bags de boss.
            self.collect_resume = True
        finally:
            self.selling = False

    # ------------------------------------------------- telas de pós-login

    def dismiss_offline_modal(self, state=None) -> bool:
        """Coleta o "Bem-vindo de volta" (resumo da hunt offline).

        Enquanto essa modal está aberta o jogo não responde a mais nada, então
        ela é dispensada em qualquer momento em que apareça — não só no login.
        """
        if state is not None and not state.get("offlineModal"):
            return False

        if not browser.visible(self.driver, selectors.OFFLINE_MODAL):
            return False

        self.status("Resumo da hunt offline na tela. Coletando...")

        if not self.click_css(selectors.OFFLINE_CLOSE):
            return False

        self.sleep(0.8)
        self.status("Recompensa offline coletada.")
        return True

    def collect_daily_reward(self, state=None) -> bool:
        """Aviso -> modal -> coletar -> fechar.

        O aviso só nasce quando o SPA termina de carregar, e a modal offline
        aparece antes dele. Por isso a coleta NÃO é um evento de login: ela é
        verificada a cada tique. Também é o que faz o daily das 24h ser
        coletado quando o app passa a noite ligado.
        """
        if state is not None and not state.get("dailyNotice"):
            return False

        if not browser.visible(self.driver, selectors.DAILY_NOTICE):
            return False

        self.status("Daily Reward disponível. Coletando...")

        if not self.click_css(selectors.DAILY_NOTICE):
            return False

        if not self.wait_css(selectors.DAILY_MODAL, 3.0):
            self.status("A modal do Daily Reward não abriu.")
            return False

        self.sleep(0.4)

        # O botão só existe quando há dia disponível; sem ele, é só fechar.
        if self.click_css(selectors.DAILY_CLAIM):
            self.status("Daily Reward coletado!")
            self.sleep(0.8)
        else:
            self.status("Nada para coletar no Daily Reward hoje.")

        if self.click_css(selectors.DAILY_CLOSE):
            self.sleep(0.5)

        return True

    def check_honeypot_counter(self):
        """Lê (sem tocar) o contador de iscas do site.

        O contador é do site e só sobe — nunca zera. Repetir o mesmo aviso a
        cada conexão só ensinaria a ignorá-lo, então o número herdado é dito uma
        vez e guardado; depois disso, só um AUMENTO gera aviso, porque aí sim
        algo clicou numa isca com este app rodando, o que é bug daqui.
        """
        hits = self.script(
            "try { return Number(localStorage.getItem(arguments[0]) || '0'); }"
            "catch (e) { return null; }",
            selectors.HONEYPOT_COUNTER,
        )

        if not hits:
            return

        seen = int(self.settings.get("honeypotSeen") or 0)

        if hits > seen:
            if seen:
                self.emit(f"O contador de iscas anti-bot subiu de {seen} para {hits} — "
                          "algo clicou numa isca. Por favor reporte.", "warn")
            else:
                self.status(f"O site já registrava {hits} clique(s) em isca anti-bot "
                            "nesta conta antes deste app. O contador é do site e não "
                            "zera; daqui pra frente só aviso se ele subir.")

            self.settings["honeypotSeen"] = hits
            self.save()

    def on_trap(self, what):
        self.status(f'⚠ Isca anti-bot ignorada ao procurar "{what}".')

    def on_start(self):
        """Roda uma vez, logo depois do login e antes do loop.

        Ordem importa: a modal offline bloqueia a tela, então ela sai primeiro;
        só depois o Daily Reward tem onde aparecer.
        """
        self.check_honeypot_counter()

        self.sleep(1.0)   # o SPA ainda está montando as modais
        self.dismiss_offline_modal()

        # O Daily Reward NÃO é coletado aqui: quem cuida dele é o tique, porque
        # o aviso só aparece depois que o jogo termina de carregar — e porque
        # ele reaparece a cada 24h, com o app já rodando.
        self.status("Tela limpa. Iniciando as rotinas.")

    # ------------------------------------------------------------- auxiliares

    def _find(self, css: str):
        return browser.find_visible(self.driver, css)

    def _clear_input(self, element):
        browser.type_into(self.driver, element, "")

    def _wait_text(self, text: str, timeout: float) -> bool:
        end = time.time() + timeout
        while time.time() < end and not self.should_stop():
            if browser.mark_by_text(self.driver, text, on_trap=self.on_trap):
                browser.clear_marks(self.driver)
                return True
            time.sleep(0.1)
        return False

    # -------------------------------------------------------------------- tick

    def tick(self):
        if not self.settings.get("helperEnabled"):
            return

        state = self.read_state()
        if not state or not state.get("ready"):
            return

        # A luta de boss terminando levanta uma tela cheia com z-index 100000.
        # Ela cobre TUDO: não há o que clicar em lugar nenhum da página até
        # sair. Só esperar — e não é o bot que decide desistir, porque o
        # "Fugir do boss" que ela oferece perde a recompensa E a carga do dia.
        if state.get("bossWait"):
            # emit() já colapsa repetição consecutiva em "(xN)", então isto não
            # vira enxurrada mesmo repetindo a cada 300 ms.
            self.status("Luta de boss terminando... aguardando.")
            return

        # A modal offline bloqueia a tela inteira. Se voltou (reconexão, aba
        # dormindo), nada mais funciona até ela sair.
        if state.get("offlineModal"):
            self.dismiss_offline_modal(state)
            return

        # Daily Reward: assim que o aviso aparecer, em qualquer momento.
        if self.settings.get("autoDailyReward") and state.get("dailyNotice"):
            if self.collect_daily_reward(state):
                return

        busy = self.returning or self.reentering

        # Auto Boss manda em tudo enquanto está ligado: ele mesmo suspende o
        # Auto Return na hora de ligar e devolve quando acaba.
        if self.settings.get("autoBossEnabled") and not self.executing_boss and not busy:
            self.execute_boss_flow(state)
            return

        if self.settings.get("autoHuntEnabled") and not self.settings.get("autoBossEnabled") \
                and not busy:
            if state.get("inCity") and self.settings.get("selectedHunt"):
                self.reenter_hunt(self.settings["selectedHunt"])
                return

        if self.settings.get("autoReturnEnabled") and not busy:
            if self.should_return(state):
                self.return_to_city(state)
                return

        # Auto Collect - Boss: retoma sozinho quando a venda abriu espaço na
        # Loot Pouch. Roda fora do fluxo do boss de propósito — enquanto espera,
        # o personagem segue caçando normalmente.
        if (self.settings.get("autoCollectBossEnabled") and self.collect_pending
                and self.collect_resume and not busy and not self.collecting
                and not self.selling):
            self.collect_resume = False
            self.collect_boss_rewards()
            return

        if self.settings.get("autoSellEnabled"):
            self.auto_sell(state)

        # A transferência tem ritmo próprio (a cada 5 s), como o segundo
        # setInterval do content.js.
        if ((self.settings.get("autoTransferEnabled") or self.settings.get("autoLootEnabled"))
                and not self.selling
                and time.time() - self._last_transfer >= data.TRANSFER_LOOP_INTERVAL):
            self._last_transfer = time.time()
            self.transfer_items()
