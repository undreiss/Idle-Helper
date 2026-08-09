"""Seletores do Baiak Idle — site e jogo.

Vieram do content.js v1.0.8 do Baiak Idle Helper e do HTML da página inicial.
Uma classe renomeada no jogo vira uma linha editada aqui, sem passar pelo bot.
"""

# ---------------------------------------------------------------------------
# Site (baiakidle.com) — home e modal de acesso
# ---------------------------------------------------------------------------

# O "JOGAR AGORA" hoje é <button data-action="auth-play">; em versões anteriores
# da página era <a href="/jogar/">. A ordem é a de preferência.
PLAY_BUTTONS = [
    'button[data-action="auth-play"]',
    "a.btn-play.side-play",
    "button.btn-play.side-play",
    'a[href="/jogar/"]',
    "button.btn-play.nav-play",
]

AUTH_EMAIL = "#auth-email"
AUTH_PASSWORD = "#auth-pass"
AUTH_SUBMIT = '[data-action="auth-submit"]'
AUTH_ERROR = "#auth-error"
AUTH_TAB_LOGIN = '[data-action="auth-tab-login"]'

# Captcha (Cloudflare Turnstile) e código de verificação. O app não resolve
# nenhum dos dois: quando aparecem, ele avisa e espera a pessoa.
AUTH_CAPTCHA = "#auth-captcha"
AUTH_CODE = "#auth-code"


# ---------------------------------------------------------------------------
# Jogo — navegação
# ---------------------------------------------------------------------------

# O título da onda é o "onde estou" do jogo e também o botão que abre o menu de
# teleporte. Ele conter "cidade" é o que define estar na cidade.
WAVE_TITLE = "#wave-title"

TP_CITY = 'button.tp-opt[data-tp="city"]'
TP_BOSS = 'button.tp-opt[data-tp="boss"]'
TP_HUNTS = 'button.tp-opt[data-tp="hunts"]'

# Qualquer opção do menu: é como se confirma que o menu REALMENTE abriu, já que
# ele não existe no DOM enquanto está fechado.
TP_ANY = "button.tp-opt"

CITY_WORD = "cidade"


# ---------------------------------------------------------------------------
# Jogo — seleção de hunt
# ---------------------------------------------------------------------------

HUNT_SEARCH = 'input.pick-search[placeholder*="fase"], input.pick-search[placeholder*="monstro"]'
HUNT_CATEGORY_ALL = "button.sp-cat"
HUNT_ROW = ".sp-list.hunt-grid .stage-row"
HUNT_ROW_NAME = ".stage-name-line b"
HUNT_GO = "button.stage-go"


# ---------------------------------------------------------------------------
# Jogo — bosses
# ---------------------------------------------------------------------------

# Mesma armadilha do offline-modal: #boss-modal-body existe vazio desde o load.
BOSS_MODAL = "#boss-modal:not(.hidden)"
BOSS_GRID = "#boss-modal:not(.hidden) .boss-cardgrid"
BOSS_CELL = "#boss-modal:not(.hidden) .boss-cell"
BOSS_CELL_NAME = ".boss-cell-name"
BOSS_CELL_GO = "button.boss-fight.boss-cell-go"
# O "Enfrentar" fica em .boss-cell-detail, que só aparece quando a célula é
# clicada e ganha esta classe. Antes disso o botão existe, mas está fora da
# tela — e o bot não clica no que ninguém consegue ver.
BOSS_CELL_EXPANDED = "expanded"
BOSS_CELL_CD = ".boss-cell-status.cd"

BOSS_ACTIVE_IN_GRID = "#boss-modal:not(.hidden) .boss-cell.active"

# Tela cheia que o jogo levanta enquanto termina uma luta de boss. Tem
# z-index 100000 e cobre tudo: enquanto ela está de pé não há o que clicar na
# página, em lugar nenhum. Só esperar — o botão "Fugir do boss" que ela oferece
# encerra a luta SEM recompensa e ainda consome a carga do dia, então o bot não
# encosta nele.
BOSS_WAIT_OVERLAY = "#boss-wait-overlay"
BOSS_CHARGES = "#boss-modal:not(.hidden) .boss-global b"
BOSS_SEARCH = '#boss-modal:not(.hidden) input.pick-search'
BOSS_CATEGORY_ALL = "#boss-modal:not(.hidden) button.pick-leanbtn"
# Ancorado na modal do boss. O fallback largo `button.im-closebtn` que estava
# aqui casava com o "Fechar" de QUALQUER modal da página (picker, cyclopedia,
# store...) — fecharia a janela errada.
BOSS_MODAL_CLOSE = "#boss-modal:not(.hidden) #boss-modal-close"


# ---------------------------------------------------------------------------
# Jogo — party, inventário e venda
# ---------------------------------------------------------------------------

PARTY_MEMBER = "#party-list .member:not(.member-empty)"
PARTY_HP = ".bar.hp b"

INVENTORY_CELL = "#inv-grid .cell"

BACKPACK_CELL = "#backpack-grid .cell"

# O botão de verdade é identificado pelo id, nunca pelo texto: quando está em
# recarga o texto dele é a contagem regressiva ("1:18"), e "Vender tudo" é
# justamente o texto que a isca anti-bot usa (ver PH_SAFE_FN em browser.py).
SELL_ALL = "#sell-all"

# A confirmação, essa sim, só dá pra achar pelo texto — mas passando pelo
# phSafe, que recusa qualquer elemento escondido.
SELL_CONFIRM_TEXT = "vender tudo"

HONEYPOT_COUNTER = "antibot_honeypot_hits"


# ---------------------------------------------------------------------------
# Jogo — telas que aparecem logo depois do login
# ---------------------------------------------------------------------------

# >>> LEIA ANTES DE MEXER NOS SELETORES DE MODAL <<<
#
# TODAS as modais do Baiak já nascem no HTML, vazias, e ficam lá pra sempre:
#
#     <div id="offline-modal" class="hidden">
#       <div id="offline-modal-body"></div>          <- SEMPRE existe
#       <button id="offline-modal-close">Coletar</button>
#     </div>
#
# Quem abre e fecha é a classe `hidden` no CONTAINER. Procurar pelo corpo
# (`#offline-modal-body`) responde "está aberta" o tempo inteiro — foi
# exatamente esse o bug que fez o helper repetir "Coletando..." três vezes por
# segundo, pra sempre, com a tela limpa.
#
# Por isso todo seletor de modal aqui é ancorado em `:not(.hidden)`, e a
# detecção usa visibilidade real (não `querySelector`) — ver bot.py.

# "Bem-vindo de volta": o resumo da hunt offline. Enquanto ela está aberta o
# jogo fica bloqueado, então o bot precisa coletar antes de qualquer coisa.
OFFLINE_MODAL = "#offline-modal:not(.hidden)"
OFFLINE_CLOSE = "#offline-modal:not(.hidden) #offline-modal-close"

# ---------------------------------------------------------------------------
# Jogo — Armazém / Reward Chest (Auto Collect - Boss)
# ---------------------------------------------------------------------------

# A aba "Armazém" do HUD. O selo mostra quantos itens esperam na Caixa de
# entrada — não conta as bags de boss, que ficam na outra aba.
CHEST_TAB = "#tab-chest"

CHEST_MODAL = "#chest-modal:not(.hidden)"
CHEST_MODAL_CLOSE = "#chest-modal:not(.hidden) #chest-modal-close"

# As abas laterais do armazém: "Caixa de entrada (2)", "Reward Chest (0)",
# "Bau 1 (loja)"... Não têm id; a identificação é pelo texto.
CHEST_SIDE_BTN = "button.store-sidebtn"
REWARD_TAB_TEXT = "reward chest"

# >>> CUIDADO: EXISTEM DOIS "Coletar tudo" NO ARMAZÉM <<<
#
#   .chest-takeall  — o da CAIXA DE ENTRADA. Manda as compras pro backpack.
#   (sem classe)    — o do REWARD CHEST. Abre as bags de boss na Loot Pouch.
#
# São botões idênticos no texto e vizinhos na tela. Clicar no errado esvazia a
# caixa de entrada em vez de coletar o loot de boss, então o do Reward Chest é
# achado excluindo explicitamente a classe do outro.
CHEST_TAKE_ALL_TEXT = "coletar tudo"
CHEST_TAKE_ALL_INBOX = "button.chest-takeall"

# Cada bag de boss ainda não aberta. Enquanto sobrar card aqui, é porque a Loot
# Pouch encheu — e quem destrava é a próxima venda.
REWARD_CARD = "#chest-modal:not(.hidden) .rw-card"

# Configuração da auto-venda, na Loot Pouch. É lá que fica a proteção que
# impede o loot de boss de ser vendido.
AUTOSELL_CFG = "#autosell-cfg"

# Aviso que o jogo mostra na Loot Pouch quando há loot de boss protegido:
#
#   <div id="reward-banner"><span class="reward-banner-txt">
#       9 item(ns) de boss protegido(s)</span> ...
#
# É o sinal POSITIVO de que a proteção está segurando alguma coisa. Sem ele não
# há motivo pra abrir a configuração da venda — e mexer nela à toa foi o que
# deixou o app preso naquela tela.
REWARD_BANNER = "#panel-pouch #reward-banner"
REWARD_BANNER_TEXT = "#panel-pouch #reward-banner .reward-banner-txt"

AUTOSELL_MODAL = "#autosell-modal:not(.hidden)"
AUTOSELL_MODAL_CLOSE = "#autosell-modal:not(.hidden) #autosell-modal-close"
AUTOSELL_CAT_PROTECTION = ('#autosell-modal:not(.hidden) '
                           'button.set-navitem[data-cat="protecao"]')
AUTOSELL_OFF_TEXT = "desligado"

# A aba já vem selecionada quando o jogo lembra a última escolha — clicar de
# novo é ruído e pode chegar antes da tela montar.
AUTOSELL_CAT_PROTECTION_ON = ('#autosell-modal:not(.hidden) '
                              'button.set-navitem.on[data-cat="protecao"]')

# O interruptor Ligado/Desligado é achado pela LINHA a que pertence, não por
# "qualquer botão escrito Desligado na modal": a tela tem outras linhas de
# configuração e todas usam o mesmo par de botões.
AUTOSELL_PROTECTION_ROW = "Loot de boss"

CONFIRM_YES = "#confirm-modal:not(.hidden) #confirm-yes"


# Daily Reward: o aviso na tela abre a modal, a modal tem o botão de coletar.
DAILY_NOTICE = "#daily-notice:not(.hidden)"
DAILY_MODAL = "#daily-modal:not(.hidden)"
DAILY_CLAIM = "#daily-modal:not(.hidden) #daily-claim-btn"
DAILY_CLOSE = "#daily-modal:not(.hidden) #daily-modal-close"
