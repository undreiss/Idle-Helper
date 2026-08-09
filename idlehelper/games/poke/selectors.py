"""Seletores do Poke Idle World — site e jogo.

O jogo é um SPA em React: as classes mudam quando o autor mexe no layout. Ter
tudo aqui é o que faz uma quebra de layout virar uma linha editada em vez de uma
caça pelo bot.py.

Os seletores do jogo vieram do backend/bundle-source/content.js sem alteração.
Os do login vieram do HTML de poke.idleworld.online/login.
"""

# ---------------------------------------------------------------------------
# Site — página de login (poke.idleworld.online/login)
# ---------------------------------------------------------------------------

AUTH_USER = 'form.auth-card input[autocomplete="username"]'
AUTH_PASSWORD = 'form.auth-card input[type="password"]'

# O botão é uma imagem e nasce disabled: ele só libera quando o Turnstile
# termina. Esperar ele habilitar é o sinal de que dá pra enviar.
AUTH_SUBMIT = "button.auth-imgbtn.primary"

AUTH_MESSAGE = ".form-msg"

# Captcha (Cloudflare Turnstile). O app não resolve captcha nenhum — ele espera
# o widget se resolver sozinho e, se não resolver, devolve a vez pra pessoa.
AUTH_CAPTCHA = ".turnstile-widget"


# ---------------------------------------------------------------------------
# Jogo — dock e navegação
# ---------------------------------------------------------------------------

DOCK_HOME = 'button.dock-btn[data-guide="dock-home"]'
DOCK_MAP = 'button.dock-btn[data-guide="dock-map"]'
DOCK_MAP_FALLBACK_IMG = 'img[src*="map.png"]'

# Botão que só existe na cidade — é ele que responde "o jogador está na cidade?"
MARKET_CTA = "button.market-cta"

MAP_SEARCH = "input.map-filter-q"
MAP_SEARCH_FALLBACK = 'input[placeholder*="Buscar"]'
MAP_HUNT_BUTTONS = "button.hunt-marker, button[data-hunt], .map-container button"

# Enfermeira: falar com o NPC e depois confirmar a cura no diálogo.
NPC_TALK = "button.npc-plate-btn"
NPC_DIALOG = "button.npc-dlg-btn"


# ---------------------------------------------------------------------------
# Jogo — tela de captura
# ---------------------------------------------------------------------------

CAP_LIST = ".cap-list"
CAP_ROW = ".cap-row"
CAP_NAME = ".cap-name"
CAP_THROW = "button.cap-throw"
CAP_FLASH = ".cap-flash"

BALL_CHIP = ".cap-balls button.cap-chip"
BALL_CHIP_ICON = "img.cap-chip-ico"
BALL_CHIP_COUNT = ".cap-chip-n"


# ---------------------------------------------------------------------------
# Jogo — loja de pokébolas
# ---------------------------------------------------------------------------

SHOP_LINK = "button.cap-shop-link"
SHOP_WINDOW = ".ball-window"
SHOP_ROW = ".ball-row"
SHOP_ROW_NAME = ".ball-name"
SHOP_ROW_OWN = ".ball-own"
SHOP_BUY_BUTTON = "button.ball-buy"
SHOP_CLOSE = "button.cfg-x"


def as_dict() -> dict:
    """Seletores no formato consumido pelos snapshots JS do bot."""
    return {
        "marketCta": MARKET_CTA,
        "dockHome": DOCK_HOME,
        "capList": CAP_LIST,
        "capRow": CAP_ROW,
        "capName": CAP_NAME,
        "capThrow": CAP_THROW,
        "capFlash": CAP_FLASH,
        "ballChip": BALL_CHIP,
        "ballIcon": BALL_CHIP_ICON,
        "ballCount": BALL_CHIP_COUNT,
        "shopLink": SHOP_LINK,
        "shopWindow": SHOP_WINDOW,
        "shopRow": SHOP_ROW,
        "shopRowName": SHOP_ROW_NAME,
        "shopRowOwn": SHOP_ROW_OWN,
        "shopBuy": SHOP_BUY_BUTTON,
    }
