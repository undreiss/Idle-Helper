"""Login no Baiak Idle: home -> JOGAR AGORA -> modal de acesso -> jogo."""

from ... import browser, config
from . import selectors


def in_game(driver) -> bool:
    """O HUD do jogo carregou.

    #wave-title é o "onde estou" do jogo — se ele existe, a partida está de pé.
    Conferir só a URL não serve: /jogar/ responde antes do SPA montar.
    """
    try:
        if "/jogar" not in (driver.current_url or ""):
            return False
    except Exception:
        return False
    return browser.exists(driver, selectors.WAVE_TITLE)


def auth_modal_open(driver) -> bool:
    return browser.find_visible(driver, selectors.AUTH_PASSWORD) is not None


def ensure_game(driver, site_base, play_url, email, password, log, should_stop):
    if in_game(driver):
        log("Jogo já está aberto.")
        return True

    log(f"Abrindo {site_base} ...")
    driver.get(site_base + "/")
    browser.wait(2.0, should_stop)

    # A home pode mandar direto pro jogo quando a sessão do perfil ainda vale.
    if in_game(driver):
        log("Sessão do perfil ainda válida — já estamos no jogo.")
        return True

    _click_play(driver, log)

    if not browser.wait_for(driver, lambda d: in_game(d) or auth_modal_open(d),
                            30, should_stop):
        log("Nada respondeu na home. Indo direto para a página do jogo...")
        driver.get(play_url)
        browser.wait(3.0, should_stop)

    if in_game(driver):
        log("Entrou no jogo sem precisar de login.")
        return True

    if not auth_modal_open(driver):
        raise browser.BrowserError("Não achei nem a tela de acesso nem o jogo.")

    _do_login(driver, email, password, log, should_stop)

    log("Aguardando o jogo carregar...")
    if not browser.wait_for(driver, in_game, config.GAME_LOAD_TIMEOUT, should_stop):
        raise browser.BrowserError("Login aceito, mas o jogo não carregou a tempo.")

    log("Jogo carregado.")
    return True


def _click_play(driver, log):
    for css in selectors.PLAY_BUTTONS:
        element = browser.find_visible(driver, css)
        if element and browser.click(driver, element):
            log(f"Cliquei em jogar ({css}).")
            return True

    log("Botão de jogar não encontrado na home.")
    return False


def _do_login(driver, email, password, log, should_stop):
    if not email or not password:
        raise browser.ManualStepRequired(
            "A tela de acesso apareceu e não há login salvo do Baiak. "
            "Entre na janela do Chrome que está aberta — o app segue sozinho depois."
        )

    # Garante a aba "Entrar". A modal pode abrir em "Criar conta", que exige
    # captcha — território que o app não toca.
    tab = browser.find_visible(driver, selectors.AUTH_TAB_LOGIN)
    if tab and "on" not in (tab.get_attribute("class") or ""):
        browser.click(driver, tab)
        browser.wait(0.5, should_stop)

    field_email = browser.find_visible(driver, selectors.AUTH_EMAIL)
    field_password = browser.find_visible(driver, selectors.AUTH_PASSWORD)

    if not field_email or not field_password:
        raise browser.BrowserError("Campos de login não encontrados na tela de acesso.")

    log("Preenchendo o acesso...")
    browser.type_into(driver, field_email, email)
    browser.type_into(driver, field_password, password)

    if browser.find_visible(driver, selectors.AUTH_CAPTCHA):
        raise browser.ManualStepRequired(
            "A tela pediu captcha. Resolva na janela do Chrome e conclua o login por lá."
        )

    if not browser.click_css(driver, selectors.AUTH_SUBMIT):
        raise browser.BrowserError("Não consegui clicar em ENTRAR.")

    browser.wait(2.5, should_stop)

    error = _auth_error(driver)
    if error:
        raise browser.BrowserError(f"O site recusou o acesso: {error}")

    # Segundo fator: a modal continua aberta pedindo o código.
    if browser.find_visible(driver, selectors.AUTH_CODE):
        raise browser.ManualStepRequired(
            "O site pediu um código de verificação. Conclua na janela do Chrome."
        )


def _auth_error(driver) -> str:
    element = browser.find_visible(driver, selectors.AUTH_ERROR)
    if not element:
        return ""
    try:
        return (element.text or "").strip()
    except Exception:
        return ""
