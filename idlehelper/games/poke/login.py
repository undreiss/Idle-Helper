"""Login no Poke Idle World: /login -> formulário -> /play.

A diferença pro Baiak é o Cloudflare Turnstile: o botão ENTRAR nasce `disabled`
e só libera quando o widget termina. O app **não resolve** o captcha — ele
preenche os campos e espera o widget concluir sozinho, o que num Chrome normal
costuma acontecer sem interação. Se não concluir, ele devolve a vez pra pessoa
em vez de tentar qualquer contorno.
"""

from ... import browser, config
from . import selectors


def in_game(driver) -> bool:
    """A página do jogo carregou de verdade (não é só a URL)."""
    try:
        url = driver.current_url or ""
    except Exception:
        return False

    if "/login" in url or "/register" in url:
        return False

    return browser.exists(driver, selectors.DOCK_HOME) \
        or browser.exists(driver, selectors.MARKET_CTA) \
        or browser.exists(driver, selectors.CAP_LIST)


def login_form_open(driver) -> bool:
    return browser.find_visible(driver, selectors.AUTH_PASSWORD) is not None


def ensure_game(driver, site_base, play_url, email, password, log, should_stop):
    if in_game(driver):
        log("Jogo já está aberto.")
        return True

    log(f"Abrindo {play_url} ...")
    driver.get(play_url)
    browser.wait(2.5, should_stop)

    # Com a sessão do perfil válida, /play responde direto.
    if in_game(driver):
        log("Sessão do perfil ainda válida — já estamos no jogo.")
        return True

    if not login_form_open(driver):
        log("Indo para a tela de login...")
        driver.get(site_base + "/login")
        browser.wait(2.0, should_stop)

    if in_game(driver):
        return True

    if not login_form_open(driver):
        raise browser.BrowserError("Não achei nem a tela de login nem o jogo.")

    _do_login(driver, play_url, email, password, log, should_stop)

    log("Aguardando o jogo carregar...")
    if not browser.wait_for(driver, in_game, config.GAME_LOAD_TIMEOUT, should_stop):
        raise browser.BrowserError("Login aceito, mas o jogo não carregou a tempo.")

    log("Jogo carregado.")
    return True


def _do_login(driver, play_url, email, password, log, should_stop):
    if not email or not password:
        raise browser.ManualStepRequired(
            "A tela de login apareceu e não há login salvo do Poke. "
            "Entre na janela do Chrome que está aberta — o app segue sozinho depois."
        )

    field_user = browser.find_visible(driver, selectors.AUTH_USER)
    field_password = browser.find_visible(driver, selectors.AUTH_PASSWORD)

    if not field_user or not field_password:
        raise browser.BrowserError("Campos de login não encontrados.")

    log("Preenchendo o acesso...")
    browser.type_into(driver, field_user, email)
    browser.type_into(driver, field_password, password)

    log("Aguardando a verificação do site (Turnstile)...")
    if not _wait_submit_enabled(driver, should_stop):
        raise browser.ManualStepRequired(
            "A verificação anti-robô do site não concluiu sozinha. "
            "Resolva na janela do Chrome e clique em ENTRAR por lá — "
            "o app segue sozinho quando o jogo abrir."
        )

    if not browser.click_css(driver, selectors.AUTH_SUBMIT):
        raise browser.BrowserError("Não consegui clicar em ENTRAR.")

    browser.wait(2.5, should_stop)

    error = _form_error(driver)
    if error:
        raise browser.BrowserError(f"O site recusou o acesso: {error}")


def _wait_submit_enabled(driver, should_stop) -> bool:
    """Espera o botão ENTRAR sair do estado disabled.

    É o próprio site quem diz que a verificação passou: enquanto o Turnstile não
    devolve o token, o botão fica travado. Nada aqui interage com o widget.
    """
    def enabled(d):
        button = browser.find_visible(d, selectors.AUTH_SUBMIT)
        if button is None:
            return False
        return button.is_enabled() and not button.get_attribute("disabled")

    return browser.wait_for(driver, enabled, config.CAPTCHA_WAIT, should_stop, interval=0.5)


def _form_error(driver) -> str:
    element = browser.find_visible(driver, selectors.AUTH_MESSAGE)
    if not element:
        return ""
    try:
        return (element.text or "").strip()
    except Exception:
        return ""
