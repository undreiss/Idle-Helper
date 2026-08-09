"""Aviso de atualização, consultando o GitHub.

O app **não** baixa nem instala nada sozinho. Ele pergunta ao GitHub qual é a
última versão publicada, compara com a que está rodando e, se houver novidade,
mostra um aviso com um botão que abre a página de releases no navegador padrão.
Quem atualiza é a pessoa.

Isso é deliberado: um app que se auto-atualiza é um app que executa código
baixado da internet sem ninguém olhar. Aqui o download passa pelo navegador,
onde a pessoa vê o que está pegando.

A consulta é um GET anônimo e não manda nada da máquina — nem versão, nem
identificador, nem configuração.
"""

import re
import threading
import webbrowser

import requests

from . import config
from .__init__ import __version__

API_LATEST = "https://api.github.com/repos/{repo}/releases/latest"

# Fallback pra quando o repositório ainda não tem release publicada: lê a versão
# direto do arquivo no branch principal. O caminho sai de config.source_url,
# porque depende de onde a pasta do app ficou dentro do repositório.
RAW_INIT_PATH = "idlehelper/__init__.py"

VERSION_RE = re.compile(r'__version__\s*=\s*["\']([\d.]+)["\']')


def parse_version(text: str):
    """"1.2.10" -> (1, 2, 10). Partes não numéricas viram 0."""
    if not text:
        return ()

    cleaned = str(text).strip().lstrip("vV")
    parts = []
    for chunk in cleaned.split("."):
        digits = re.match(r"\d+", chunk)
        parts.append(int(digits.group()) if digits else 0)
    return tuple(parts)


def is_newer(remote: str, current: str) -> bool:
    """Comparação por número, não por texto — "1.10.0" > "1.9.0"."""
    a, b = parse_version(remote), parse_version(current)
    if not a:
        return False

    size = max(len(a), len(b))
    a += (0,) * (size - len(a))
    b += (0,) * (size - len(b))
    return a > b


def fetch_latest() -> dict | None:
    """Última versão publicada, ou None se não deu pra saber.

    Falha em silêncio de propósito: estar sem internet, atrás de um proxy ou com
    o GitHub fora do ar não é problema do usuário — ele quer jogar.
    """
    repo = config.GITHUB_REPO
    if not repo or "/" not in repo:
        return None

    try:
        res = requests.get(
            API_LATEST.format(repo=repo),
            timeout=config.UPDATE_TIMEOUT,
            headers={"Accept": "application/vnd.github+json"},
        )
        if res.ok:
            data = res.json()
            tag = (data.get("tag_name") or data.get("name") or "").strip()
            if tag:
                return {
                    "version": tag.lstrip("vV"),
                    "url": data.get("html_url") or config.RELEASES_URL,
                    "notes": (data.get("body") or "").strip(),
                }
    except (requests.RequestException, ValueError):
        pass

    # Sem release publicada: tenta a versão do código no branch principal.
    try:
        res = requests.get(config.source_url(RAW_INIT_PATH), timeout=config.UPDATE_TIMEOUT)
        if res.ok:
            match = VERSION_RE.search(res.text)
            if match:
                return {"version": match.group(1), "url": config.GITHUB_URL, "notes": ""}
    except requests.RequestException:
        pass

    return None


def check_async(on_result):
    """Consulta em segundo plano e chama on_result(info | None).

    `info` só vem preenchido quando existe versão MAIS NOVA que a instalada.
    """
    if not config.CHECK_UPDATES:
        return

    def worker():
        latest = fetch_latest()
        if latest and is_newer(latest["version"], __version__):
            on_result(latest)
        else:
            on_result(None)

    threading.Thread(target=worker, name="update-check", daemon=True).start()


def open_release_page(url: str = None):
    webbrowser.open(url or config.RELEASES_URL)
