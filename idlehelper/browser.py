"""Chrome dirigido por undetected-chromedriver.

Só o que é comum aos dois jogos mora aqui: abrir o Chrome, achar elemento,
clicar, digitar, esperar. O login e a detecção de "estou no jogo" são de cada
jogo (games/<jogo>/login.py), porque os dois sites não se parecem em nada.

Sobre o navegador fechar sozinho — ver `launch()`.
"""

import time

import undetected_chromedriver as uc
from selenium.common.exceptions import (
    ElementNotInteractableException,
    StaleElementReferenceException,
    WebDriverException,
)
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys


class BrowserError(RuntimeError):
    """Falha que impede continuar (Chrome não abriu, login recusado, etc.)."""


class ManualStepRequired(BrowserError):
    """A tela pediu algo que só a pessoa pode fazer (captcha, segundo fator)."""


# ---------------------------------------------------------------------------
# Abertura
# ---------------------------------------------------------------------------

def _disable_gc_quit():
    """Impede que o coletor de lixo feche o Chrome pelas costas.

    O undetected-chromedriver define um __del__ que chama quit(). Basta o objeto
    driver ficar sem referência forte por um instante — ou o interpretador
    decidir coletar durante uma pausa — pro navegador fechar sozinho no meio da
    sessão, sem erro nenhum no log. Era exatamente esse o sintoma de "o
    navegador fecha depois de um tempo".

    Quem fecha o Chrome agora é só `quit_quietly()`, chamado quando o usuário
    pede ou quando a janela do app é fechada.
    """
    if getattr(uc.Chrome, "_ph_del_patched", False):
        return

    uc.Chrome.__del__ = lambda self: None
    uc.Chrome._ph_del_patched = True


def launch(profile_path, headless: bool = False):
    """Sobe o Chrome com perfil próprio do jogo.

    headless é aceito, mas não é o modo recomendado — os dois jogos são SPAs
    pesadas e qualquer passo manual (captcha, segundo fator) fica invisível.
    """
    _disable_gc_quit()

    profile_path.mkdir(parents=True, exist_ok=True)

    options = uc.ChromeOptions()
    options.add_argument(f"--user-data-dir={profile_path}")
    options.add_argument("--lang=pt-BR")
    options.add_argument("--start-maximized")
    # Sem isto o Chrome estrangula timers de abas em segundo plano, e os dois
    # jogos passam a "andar em câmera lenta" assim que a janela perde o foco.
    options.add_argument("--disable-background-timer-throttling")
    options.add_argument("--disable-backgrounding-occluded-windows")
    options.add_argument("--disable-renderer-backgrounding")

    try:
        driver = uc.Chrome(options=options, headless=headless, use_subprocess=True)
    except WebDriverException as err:
        raise BrowserError(f"Não foi possível abrir o Chrome: {err}") from err

    driver.set_page_load_timeout(90)
    return driver


def alive(driver) -> bool:
    """O Chrome ainda está de pé?"""
    if driver is None:
        return False
    try:
        _ = driver.current_url
        return True
    except WebDriverException:
        return False


def quit_quietly(driver):
    if driver is None:
        return
    try:
        driver.quit()
    except Exception:
        pass


# ---------------------------------------------------------------------------
# Helpers de DOM
# ---------------------------------------------------------------------------

def find_visible(driver, css: str):
    """Primeiro elemento visível que casa com o seletor, ou None."""
    try:
        for element in driver.find_elements(By.CSS_SELECTOR, css):
            if element.is_displayed():
                return element
    except (StaleElementReferenceException, WebDriverException):
        pass
    return None


def exists(driver, css: str) -> bool:
    """O elemento está no DOM — VISÍVEL OU NÃO.

    Serve pra detectar estrutura permanente (o HUD do jogo carregou?). NÃO serve
    pra saber se uma modal está aberta: no Baiak todas as modais já nascem no
    HTML e só ganham/perdem a classe `hidden`. Pra isso use `visible()`.
    """
    try:
        return bool(driver.execute_script(
            "return !!document.querySelector(arguments[0]);", css))
    except WebDriverException:
        return False


def visible(driver, css: str) -> bool:
    """O elemento existe E ocupa espaço na tela.

    É o teste certo pra "esta janela está aberta?", e independe de COMO o site
    esconde: classe, style inline, ancestral com display:none — tudo cai no
    offsetParent/rect.
    """
    try:
        return bool(driver.execute_script(
            "const e = document.querySelector(arguments[0]);"
            "if (!e) return false;"
            "const r = e.getBoundingClientRect();"
            "return r.width > 0 && r.height > 0;",
            css))
    except WebDriverException:
        return False


# ---------------------------------------------------------------------------
# Honeypot: o clique que não pode acontecer
# ---------------------------------------------------------------------------

# O Baiak planta iscas anti-bot no DOM. A que conhecemos é assim:
#
#     const t = document.createElement("button");
#     t.id = "sell-all-now";
#     t.textContent = "Vender tudo";
#     t.style.display = "none";
#     t.setAttribute("aria-hidden", "true");
#     t.tabIndex = -1;
#     t.addEventListener("click", () => { ...contador em localStorage... });
#
# Um humano nunca clica nela: não tem tamanho, não recebe foco, não aparece.
# Um bot que procura "o botão escrito Vender tudo" clica na hora — e se
# identifica. O botão de verdade é o #sell-all, cujo texto nem é "Vender tudo":
# é a contagem regressiva ("1:18") quando está em recarga.
#
# A defesa não é decorar este id: a próxima isca vai ter outro. É clicar apenas
# no que um humano conseguiria clicar. Esta checagem roda antes de TODO clique.
PH_SAFE_FN = """
function phSafe(el) {
  if (!el || el.nodeType !== 1) return false;

  // Escondido de tecnologia assistiva = escondido de gente.
  if (el.closest('[aria-hidden="true"]')) return false;

  const s = getComputedStyle(el);
  if (s.display === 'none' || s.visibility === 'hidden') return false;
  if (parseFloat(s.opacity || '1') === 0) return false;
  if (s.pointerEvents === 'none') return false;

  // Caixa de conteúdo colapsada. Precisa de checagem própria porque um <button>
  // com width:0;height:0 AINDA tem retângulo: com box-sizing:border-box (o que
  // o Baiak usa), borda e padding sozinhos medem 16x6 px, o bastante pra passar
  // pela conferência de tamanho logo abaixo. O que denuncia é a caixa de
  // CONTEÚDO — 12x2 px para um rótulo que precisa de 66 px, ou seja, texto
  // recortado até sumir. Ninguém clica no que não consegue ler.
  if (s.overflow === 'hidden' || s.overflow === 'clip') {
    if (el.clientWidth < 4 || el.clientHeight < 4) return false;
  }
  if (s.width === '0px' && s.height === '0px') return false;

  const r = el.getBoundingClientRect();

  // Alvo clicável de verdade tem alguns pixels. O piso é baixo de propósito:
  // serve pra descartar resíduo, não pra julgar design.
  if (r.width < 4 || r.height < 4) return false;

  // Jogado pra fora da tela (o clássico "left: -9999px").
  if (r.right < 0 || r.bottom < 0) return false;
  if (r.left > (window.innerWidth || 0) * 2) return false;
  if (r.top > (window.innerHeight || 0) * 3) return false;

  // Teste de acerto: o que está por cima no centro do elemento? Se for outra
  // coisa sem parentesco, um clique humano ali acertaria a outra coisa.
  //
  // elementFromPoint devolvendo null NÃO reprova: acontece quando o centro cai
  // fora da viewport, e aí a resposta é inconclusiva, não negativa. Reprovar em
  // caso de dúvida deixaria o bot travado por causa de um tooltip qualquer.
  // O ponto testado sai do PRIMEIRO retângulo de linha, não do centro do
  // getBoundingClientRect. Num elemento inline cujo texto quebra em duas
  // linhas, o bounding rect é a UNIÃO das linhas e seu centro cai no vazio
  // entre elas — elementFromPoint devolve o container e um alvo perfeitamente
  // clicável seria recusado. Verificado com um <a> quebrado em duas linhas:
  // união 297x48 com centro no vácuo, primeira linha 60x17 com o próprio <a>.
  const rects = el.getClientRects();
  const hit = rects.length ? rects[0] : r;

  const cx = hit.left + hit.width / 2;
  const cy = hit.top + hit.height / 2;

  // Repare que um ANCESTRAL por cima também reprova: se o que responde no
  // centro é o pai, o clique humano acertaria o pai, não este elemento.
  if (cx >= 0 && cy >= 0 && cx <= (window.innerWidth || 0) && cy <= (window.innerHeight || 0)) {
    const top = document.elementFromPoint(cx, cy);
    if (top && top !== el && !el.contains(top)) return false;
  }

  return true;
}
"""

_IS_SAFE = PH_SAFE_FN + "return phSafe(arguments[0]);"


def is_safe_target(driver, element) -> bool:
    """O elemento é clicável por um humano? Ver PH_SAFE_FN."""
    if element is None:
        return False
    try:
        return bool(driver.execute_script(_IS_SAFE, element))
    except (StaleElementReferenceException, WebDriverException):
        return False


def click(driver, element, on_trap=None) -> bool:
    """Clique real, com a checagem de armadilha antes.

    Se o alvo não passar no phSafe, o clique é RECUSADO — nem por Selenium nem
    por JavaScript. Isso é o oposto do que um clique "esforçado" faria, e é de
    propósito: a única coisa que só um bot alcança é a isca.
    """
    if element is None:
        return False

    # Rolar primeiro: um botão abaixo da dobra tem rect válido, mas centralizar
    # antes deixa a checagem e o clique lidando com a mesma geometria.
    try:
        driver.execute_script(
            "arguments[0].scrollIntoView({block:'center', behavior:'instant'});", element)
    except WebDriverException:
        pass

    if not is_safe_target(driver, element):
        if on_trap:
            on_trap(element)
        return False

    try:
        element.click()
        return True
    except (ElementNotInteractableException, StaleElementReferenceException, WebDriverException):
        try:
            driver.execute_script("arguments[0].click();", element)
            return True
        except WebDriverException:
            return False


def click_css(driver, css: str) -> bool:
    return click(driver, find_visible(driver, css))


def shift_click(driver, element) -> bool:
    """Shift+clique de verdade (transferência de item no Baiak)."""
    if element is None:
        return False
    try:
        driver.execute_script(
            "arguments[0].scrollIntoView({block:'center', behavior:'instant'});", element)
        (ActionChains(driver)
            .key_down(Keys.SHIFT).click(element).key_up(Keys.SHIFT)
            .perform())
        return True
    except (StaleElementReferenceException, WebDriverException):
        return False


def type_into(driver, element, text: str) -> bool:
    """Digita num input de React.

    send_keys dispara eventos de teclado de verdade, que é o que faz o onChange
    do React rodar. Só atribuir .value não atualiza o estado do componente — era
    por isso que o content.js precisava disparar Event('input') na mão.
    """
    try:
        element.click()
        element.send_keys(Keys.CONTROL, "a")
        element.send_keys(Keys.DELETE)
        element.send_keys(text)
        return True
    except (WebDriverException, StaleElementReferenceException):
        return False


# ---------------------------------------------------------------------------
# Marcação: achar no JS, clicar no Selenium
# ---------------------------------------------------------------------------

MARK_ATTR = "data-ph-hit"

# Procurar "o botão cujo texto é X" é trivial em JS e horrível em XPath. Mas
# clicar no JS entrega um evento com isTrusted=false. A saída é combinar os
# dois: o JS acha e carimba o elemento, o Selenium acha o carimbo e clica de
# verdade.
_MARK_BY_TEXT = PH_SAFE_FN + """
const [attr, needle, selector] = arguments;
document.querySelectorAll('[' + attr + ']').forEach(e => e.removeAttribute(attr));
const rx = new RegExp('^' + needle.replace(/[.*+?^${}()|[\\]\\\\]/g, '\\\\$&') + '$', 'i');

let trap = false;

for (const el of document.querySelectorAll(selector)) {
  if (el.children.length !== 0) continue;
  if (!rx.test((el.textContent || '').trim())) continue;

  // Casou pelo texto — mas texto é justamente o que a isca imita. Só carimba
  // o que um humano conseguiria clicar; o resto vira aviso, não alvo.
  if (!phSafe(el)) { trap = true; continue; }

  el.setAttribute(attr, '');
  return { found: true, trap: trap };
}
return { found: false, trap: trap };
"""

# Ids de iscas anti-bot conhecidas. Excluí-las aqui é otimização, não defesa: a
# defesa de verdade é o phSafe, que não depende de conhecer a isca. Mas tirar as
# conhecidas da varredura evita gastar tempo avaliando um alvo que já sabemos
# que será recusado — e evita que o log encha de aviso a cada tique.
KNOWN_TRAPS = ("#sell-all-now",)

_NOT_TRAPS = "".join(f":not({t})" for t in KNOWN_TRAPS)

LEAF_SELECTOR = ", ".join(
    tag + _NOT_TRAPS
    for tag in ('button', 'a', 'li', 'span', 'div[role="menuitem"]',
                'div[role="button"]', 'b', 'p')
)


def clear_marks(driver):
    try:
        driver.execute_script(
            "document.querySelectorAll('[' + arguments[0] + ']')"
            ".forEach(e => e.removeAttribute(arguments[0]));", MARK_ATTR)
    except WebDriverException:
        pass


def mark_by_text(driver, text: str, selector: str = LEAF_SELECTOR, on_trap=None) -> bool:
    """Carimba a folha do DOM cujo texto é exatamente `text`.

    Porte do findLeafByText do content.js, com a diferença que importa: elemento
    escondido nunca é carimbado. Quando um casa pelo texto mas não passa no
    phSafe, `on_trap` é avisado — é isca anti-bot, e saber disso vale um log.
    """
    try:
        res = driver.execute_script(_MARK_BY_TEXT, MARK_ATTR, text.strip(), selector) or {}
    except WebDriverException:
        return False

    if res.get("trap") and on_trap:
        on_trap(text)

    return bool(res.get("found"))


def click_marked(driver, on_trap=None, keep_mark: bool = False) -> bool:
    """Clica no elemento carimbado. Sem carimbo visível, não clica nada.

    Não existe mais fallback pra "pega o primeiro mesmo que invisível": era
    exatamente por ali que a isca do Baiak entrava.

    `keep_mark` deixa o carimbo no lugar depois do clique. Serve pros alvos de
    dois tempos — clicar na célula do boss pra abri-la e só então carimbar o
    "Enfrentar" dela —, onde apagar o carimbo perderia a referência.
    """
    element = find_visible(driver, f"[{MARK_ATTR}]")
    done = click(driver, element, on_trap=on_trap) if element is not None else False
    if not keep_mark:
        clear_marks(driver)
    return done


def click_text(driver, text: str, selector: str = LEAF_SELECTOR, on_trap=None) -> bool:
    if not mark_by_text(driver, text, selector, on_trap=on_trap):
        return False
    return click_marked(driver, on_trap=on_trap)


# ---------------------------------------------------------------------------
# Esperas
# ---------------------------------------------------------------------------

def wait(seconds: float, should_stop=lambda: False):
    """Sleep que responde ao botão Parar em vez de segurar a thread."""
    end = time.time() + seconds
    while time.time() < end:
        if should_stop():
            return
        time.sleep(min(0.2, max(0.0, end - time.time())))


def wait_for(driver, predicate, timeout: float, should_stop=lambda: False,
             interval: float = 0.5) -> bool:
    end = time.time() + timeout
    while time.time() < end:
        if should_stop():
            return False
        try:
            if predicate(driver):
                return True
        except WebDriverException:
            pass
        time.sleep(interval)
    return False


def wait_for_css(driver, css: str, timeout: float = 3.0, should_stop=lambda: False) -> bool:
    return wait_for(driver, lambda d: find_visible(d, css) is not None,
                    timeout, should_stop, interval=0.15)
