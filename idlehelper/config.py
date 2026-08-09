"""Configuração do aplicativo.

O app atende dois jogos diferentes (Baiak Idle e Poke Idle World). Cada um tem
site, conta, preferências e perfil de Chrome próprios.

>>> VALORES PRA CONFERIR ANTES DE DISTRIBUIR <<<

  GITHUB_REPO      — de onde vem o aviso de atualização (+ BRANCH e SUBPATH).
  SUPPORT_WALLETS  — os endereços que aparecem na aba Apoiar. São endereços
                     PÚBLICOS de recebimento; publicar é o objetivo deles.
                     Troque pelos seus se for distribuir em seu nome.
  MODE             — "local" (padrão) ou "server".

Nada aqui é segredo. O app não guarda chave, token nem senha no código: o que é
seu (login do jogo, sessão do Chrome) fica só na sua máquina, em APP_DIR.
"""

import os
import sys
from pathlib import Path


# ---------------------------------------------------------------------------
# Arquivos que acompanham o programa (ícone, etc.)
# ---------------------------------------------------------------------------

def asset(name: str) -> Path:
    """Caminho de um arquivo da pasta assets/.

    No executável do PyInstaller o conteúdo é extraído pra uma pasta temporária
    apontada por sys._MEIPASS; rodando do código-fonte, assets/ fica ao lado do
    pacote. Sem este desvio o ícone só apareceria numa das duas formas de uso.
    """
    base = getattr(sys, "_MEIPASS", None)
    root = Path(base) if base else Path(__file__).resolve().parent.parent
    return root / "assets" / name

# ---------------------------------------------------------------------------
# Modo de operação
# ---------------------------------------------------------------------------

# "local"  — o app é livre: não fala com backend nenhum, não tem conta, não tem
#            licença. É o modo que o usuário final recebe.
# "server" — mantém o backend de licença do projeto original (conta, acesso por
#            período, cobranças automáticas). Continua funcionando pra quem
#            precisar, mas não é mais o padrão.
MODE = os.environ.get("PH_MODE", "local").strip().lower()

LOCAL_MODE = MODE != "server"

# Só usado quando MODE=server. Em produção, obrigatoriamente HTTPS: em HTTP o
# token de acesso trafega em texto puro na rede.
API_BASE = os.environ.get("PH_API_BASE", "http://localhost:3000/api")


# ===========================================================================
#  >>>  ORIGEM DAS ATUALIZAÇÕES — MUDE ESTAS TRÊS LINHAS AO TROCAR DE REPO  <<<
# ===========================================================================
#
# É o único lugar do código que sabe onde o projeto mora. Publicando numa conta
# diferente, troque GITHUB_REPO e pronto — nada mais precisa ser tocado.
#
#   GITHUB_REPO    "usuario/repositorio", como aparece na URL do GitHub.
#   GITHUB_BRANCH  branch principal ("main" ou "master").
#   SOURCE_SUBPATH pasta, DENTRO do repositório, que contém idlehelper/.
#                  Vazio quando a pasta desktop/ virou a raiz do repositório
#                  (o caso normal de distribuição). Use "desktop" se você
#                  publicou o projeto inteiro com a desktop/ lá dentro.
#
# Os três também aceitam variável de ambiente, útil pra testar sem editar o
# arquivo: PH_GITHUB_REPO, PH_GITHUB_BRANCH, PH_SOURCE_SUBPATH.

GITHUB_REPO = os.environ.get("PH_GITHUB_REPO", "undreiss/Idle-Helper")
GITHUB_BRANCH = os.environ.get("PH_GITHUB_BRANCH", "main")
SOURCE_SUBPATH = os.environ.get("PH_SOURCE_SUBPATH", "")

# ===========================================================================

GITHUB_URL = f"https://github.com/{GITHUB_REPO}"
RELEASES_URL = f"{GITHUB_URL}/releases/latest"

# O app não baixa nem instala nada sozinho: mostra um aviso e abre a página de
# releases no navegador padrão quando a pessoa clica. Desligue a checagem com
# PH_CHECK_UPDATES=0.
CHECK_UPDATES = os.environ.get("PH_CHECK_UPDATES", "1") != "0"
UPDATE_TIMEOUT = 8


def source_url(path: str) -> str:
    """URL crua de um arquivo do repositório, respeitando SOURCE_SUBPATH."""
    prefix = SOURCE_SUBPATH.strip("/")
    full = f"{prefix}/{path}" if prefix else path
    return f"https://raw.githubusercontent.com/{GITHUB_REPO}/{GITHUB_BRANCH}/{full}"


# ---------------------------------------------------------------------------
# Apoio (modo local)
# ---------------------------------------------------------------------------

# O app é de graça. Estes são os endereços mostrados na aba Apoiar — quem quiser
# ajudar manda direto pra carteira, sem intermediário e sem nada em troca.
#
# Endereço errado em cripto é dinheiro perdido, sem estorno. Estes passaram por
# conferência de formato (ETH: 0x + 40 hex; BTC: bech32 v0; SOL: base58 que
# decodifica pra 32 bytes) e a aba refaz essa checagem ao desenhar — um endereço
# malformado aparece marcado em vez de convidar alguém a copiá-lo.
SUPPORT_WALLETS = [
    {
        "label": "Solana (SOL)",
        "address": os.environ.get(
            "PH_SOLANA_ADDRESS", "6u5sgdPtchoUCcsbUM5BKvRnPfxUZxpRjmkoYS7ky6wu"),
        "network": "Rede Solana",
        "kind": "sol",
        "hint": "Envie apenas pela rede Solana.",
    },
    {
        "label": "Ethereum (ETH)",
        "address": os.environ.get(
            "PH_ETH_ADDRESS", "0x4e9e63b931FcBfeaB6267F9E7CD853B616a8Fe86"),
        "network": "Rede Ethereum (ERC-20)",
        "kind": "eth",
        "hint": "Rede Ethereum. Não envie por BSC, Polygon ou outra rede.",
    },
    {
        "label": "Bitcoin (BTC)",
        "address": os.environ.get(
            "PH_BTC_ADDRESS", "bc1qua3wwxqkndv7hfjgkm0xaa2yrmjzf84gfsglm7"),
        "network": "Rede Bitcoin (SegWit / bech32)",
        "kind": "btc",
        "hint": "Endereço nativo SegWit. Aceita envio de qualquer carteira Bitcoin.",
    },
]


# ---------------------------------------------------------------------------
# Pastas locais
# ---------------------------------------------------------------------------

def _app_dir() -> Path:
    if os.name == "nt":
        base = os.environ.get("LOCALAPPDATA") or str(Path.home())
    else:
        base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(base) / "IdleHelperDesktop"


APP_DIR = _app_dir()

SESSION_FILE = APP_DIR / "session.json"      # tokens da licença + deviceId
LAST_GAME_FILE = APP_DIR / "app.json"        # qual jogo estava aberto


def game_dir(game_id: str) -> Path:
    return APP_DIR / "games" / game_id


def settings_file(game_id: str) -> Path:
    return game_dir(game_id) / "settings.json"


def creds_file(game_id: str) -> Path:
    return game_dir(game_id) / "account.json"


def profile_dir(game_id: str) -> Path:
    """Perfil do Chrome do jogo.

    Um por jogo, e é ele que faz a sessão sobreviver entre execuções: na maioria
    das vezes o app nem precisa digitar a senha de novo. Misturar os dois num
    perfil só faria o login de um derrubar o do outro.
    """
    return game_dir(game_id) / "chrome-profile"


# ---------------------------------------------------------------------------
# Tempos
# ---------------------------------------------------------------------------

# Quanto o app espera a página do jogo carregar depois do login.
GAME_LOAD_TIMEOUT = 60

# Quanto ele espera o captcha do site se resolver sozinho antes de pedir ajuda.
CAPTCHA_WAIT = 25

# De quanto em quanto tempo a aba Conta reconfere acesso/versão (minutos).
STATUS_INTERVAL_MIN = 30

# Timeout das chamadas ao backend de licença.
HTTP_TIMEOUT = 20
