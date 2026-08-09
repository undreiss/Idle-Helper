"""Paleta e widgets reaproveitados pelas abas.

A base é uma escala de cinza-azulado em quatro degraus — fundo, superfície,
cartão e campo. Cada degrau só existe porque marca profundidade: sem eles um
painel com dez seções vira uma parede de texto, que era o problema da versão
anterior (dois tons roxos quase iguais e um amarelo forte demais no meio).

O âmbar é a cor da marca, a mesma do ícone, e por isso aparece pouco: título,
detalhe de seção e o que precisa de atenção. Ação boa é verde, perigo é
vermelho — nunca âmbar, senão a cor da marca vira alarme.
"""

import tkinter as tk
from tkinter import ttk

BG = "#0f1117"          # fundo da janela
BG_SOFT = "#171a22"     # superfície: caixas de seção
BG_CARD = "#1e222c"     # cartão: item dentro de uma seção
BG_INPUT = "#0d1016"    # campo de entrada — mais fundo que tudo, parece "furo"
BG_HOVER = "#252a36"
BORDER = "#2a303c"

FG = "#e6e9f0"
FG_DIM = "#8b93a7"
FG_MUTE = "#5d6577"

ACCENT = "#ffc233"      # âmbar da marca (mesmo do ícone)
BLUE = "#6ea8fe"
OK = "#34d399"
WARN = "#fbbf24"
ERROR = "#f87171"

FONT = ("Segoe UI", 9)
FONT_SMALL = ("Segoe UI", 8)
FONT_BOLD = ("Segoe UI", 9, "bold")
FONT_SECTION = ("Segoe UI", 8, "bold")
FONT_TITLE = ("Segoe UI", 15, "bold")
FONT_SUB = ("Segoe UI", 8)
FONT_MONO = ("Consolas", 9)


def _line(img, x0, y0, x1, y1, color, weight=2):
    """Segmento grosso num PhotoImage. Só o suficiente pra desenhar um ✓."""
    steps = int(max(abs(x1 - x0), abs(y1 - y0))) * 2 or 1
    for i in range(steps + 1):
        t = i / steps
        cx = x0 + (x1 - x0) * t
        cy = y0 + (y1 - y0) * t
        for dx in range(weight):
            for dy in range(weight):
                img.put(color, (int(cx) + dx, int(cy) + dy))


def _indicator(root, size, fill, border, mark=None, pad=7):
    # A imagem é mais larga que a caixa: as colunas sobrando ficam transparentes
    # (um PhotoImage nasce assim) e viram o respiro entre a caixa e o texto. O
    # -padding do elemento image não produz esse espaço.
    img = tk.PhotoImage(master=root, width=size + pad, height=size)

    img.put(fill, to=(0, 0, size, size))
    img.put(border, to=(0, 0, size, 1))
    img.put(border, to=(0, size - 1, size, size))
    img.put(border, to=(0, 0, 1, size))
    img.put(border, to=(size - 1, 0, size, size))

    if mark:
        # Um ✓ em duas pernas: desce curto até o vale, sobe longo até a ponta.
        _line(img, size * 0.25, size * 0.48, size * 0.42, size * 0.66, mark)
        _line(img, size * 0.42, size * 0.66, size * 0.74, size * 0.26, mark)
    return img


def _install_check_indicator(root, style):
    """Troca o indicador do Checkbutton por imagens próprias.

    O tema 'clam' do Tk 8.6 desenha um ✗ no estado marcado — verificado na tela,
    em todas as combinações de cor. Um X ao lado de "Auto Hunt" lê como
    "cancelado", exatamente o oposto do que a caixa quer dizer. Como é o
    elemento nativo que desenha errado, a correção é substituí-lo.

    Devolve True se o elemento existe e pode entrar no layout.
    """
    size = 15
    images = (
        _indicator(root, size, BG_INPUT, BORDER),                     # normal
        _indicator(root, size, OK, OK, mark=BG),                      # marcado
        _indicator(root, size, "#161a22", "#232936"),                 # desligado
        _indicator(root, size, "#2b4a3d", "#2b4a3d", mark="#161a22"),
    )
    # Presas ao root: PhotoImage morre quando o interpretador Tk que a criou
    # morre, e guardar num global faria a segunda janela do processo usar
    # imagens de uma interpretação já destruída.
    root._ph_indicators = images
    off, on, disabled_off, disabled_on = images

    try:
        style.element_create(
            "PH.indicator", "image", off,
            ("disabled", "selected", disabled_on),
            ("disabled", disabled_off),
            ("selected", on),
            border=0, sticky="")
    except tk.TclError:
        # Já criado nesta interpretação (apply() chamado duas vezes) — ainda
        # serve. Se de fato não existir, o layout abaixo é que quebraria.
        return "PH.indicator" in style.element_names()

    return True


def apply(root: tk.Misc):
    """Configura o ttk pro tema escuro. Chamado uma vez, na criação da janela."""
    style = ttk.Style(root)

    # 'clam' é o único tema do ttk que respeita cor de fundo em todo widget no
    # Windows; os nativos ignoram background em botões e abas.
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass

    style.configure(".", background=BG, foreground=FG, font=FONT, borderwidth=0)
    style.configure("TFrame", background=BG)
    style.configure("Soft.TFrame", background=BG_SOFT)
    # Um degrau acima do Soft: itens de lista dentro de uma seção precisam de
    # contorno próprio, senão a lista vira um bloco só de texto.
    style.configure("Card.TFrame", background=BG_CARD)
    style.configure("TLabel", background=BG, foreground=FG)
    style.configure("Soft.TLabel", background=BG_SOFT, foreground=FG)
    style.configure("Card.TLabel", background=BG_CARD, foreground=FG)
    style.configure("Dim.TLabel", background=BG, foreground=FG_DIM)
    style.configure("Title.TLabel", background=BG, foreground=FG, font=FONT_TITLE)
    style.configure("Sub.TLabel", background=BG, foreground=FG_MUTE, font=FONT_SUB)
    style.configure("Section.TLabel", background=BG_SOFT, foreground=FG_DIM,
                    font=FONT_SECTION)
    style.configure("Ok.TLabel", background=BG, foreground=OK)
    style.configure("Warn.TLabel", background=BG, foreground=WARN)
    style.configure("Error.TLabel", background=BG, foreground=ERROR)

    style.configure("TButton", background="#232936", foreground=FG,
                    bordercolor=BORDER, focuscolor=BG, padding=(12, 7),
                    font=FONT, relief="flat")
    style.map("TButton",
              background=[("active", BG_HOVER), ("disabled", "#1a1e27")],
              foreground=[("disabled", FG_MUTE)])

    # Verde de "pode ir": o botão principal do app é este.
    style.configure("Primary.TButton", background="#146b48", foreground="#d6ffe9",
                    font=FONT_BOLD, padding=(12, 9))
    style.map("Primary.TButton",
              background=[("active", "#188556"), ("disabled", "#16241f")],
              foreground=[("disabled", FG_MUTE)])

    style.configure("Danger.TButton", background="#7a2230", foreground="#ffdde1",
                    font=FONT_BOLD, padding=(12, 9))
    style.map("Danger.TButton",
              background=[("active", "#94293a"), ("disabled", "#241a1d")],
              foreground=[("disabled", FG_MUTE)])

    # Botão discreto pra ação secundária dentro de um cartão.
    style.configure("Ghost.TButton", background=BG_CARD, foreground=FG_DIM,
                    padding=(8, 4), font=FONT_SMALL)
    style.map("Ghost.TButton",
              background=[("active", BG_HOVER)], foreground=[("active", FG)])

    # Botões da fila de pokébolas: quatro precisam caber lado a lado na coluna,
    # então o padding padrão de 10px não serve.
    style.configure("Ball.TButton", background="#1c212b", foreground=FG_DIM,
                    padding=(2, 3), font=FONT_SMALL)
    style.map("Ball.TButton", background=[("active", BG_HOVER)])
    style.configure("BallOn.TButton", background="#146b48", foreground="#d6ffe9",
                    padding=(2, 3), font=("Segoe UI", 8, "bold"))
    style.map("BallOn.TButton", background=[("active", "#188556")])
    style.configure("Arrow.TButton", background="#272d3a", foreground=FG_DIM,
                    padding=(0, 3), font=("Segoe UI", 7))
    style.map("Arrow.TButton", background=[("active", "#3a4356")],
              foreground=[("disabled", "#2a303c")])

    custom_indicator = _install_check_indicator(root, style)

    for name, bg in (("TCheckbutton", BG), ("Soft.TCheckbutton", BG_SOFT),
                     ("Card.TCheckbutton", BG_CARD)):
        style.configure(name, background=bg, foreground=FG, focuscolor=bg,
                        indicatorbackground=BG_INPUT, indicatorforeground=OK,
                        bordercolor=BORDER, padding=(2, 3))
        style.map(name,
                  background=[("active", bg)],
                  foreground=[("disabled", FG_MUTE)],
                  indicatorbackground=[("selected", OK), ("disabled", "#1a1e27")],
                  indicatorforeground=[("selected", BG)])

        if custom_indicator:
            style.layout(name, [("Checkbutton.padding", {"sticky": "nswe", "children": [
                ("PH.indicator", {"side": "left", "sticky": ""}),
                ("Checkbutton.focus", {"side": "left", "sticky": "w", "children": [
                    ("Checkbutton.label", {"sticky": "nswe"})]})]})])

    style.configure("TEntry", fieldbackground=BG_INPUT, foreground=FG,
                    bordercolor=BORDER, lightcolor=BORDER, darkcolor=BORDER,
                    insertcolor=ACCENT, padding=5)
    style.map("TEntry", bordercolor=[("focus", ACCENT)],
              lightcolor=[("focus", ACCENT)], darkcolor=[("focus", ACCENT)])

    style.configure("TSpinbox", fieldbackground=BG_INPUT, foreground=FG,
                    background="#232936", bordercolor=BORDER, arrowcolor=FG_DIM,
                    insertcolor=ACCENT, padding=3)
    style.map("TSpinbox", fieldbackground=[("readonly", BG_INPUT)],
              foreground=[("readonly", FG)])

    style.configure("TCombobox", fieldbackground=BG_INPUT, background=BG_INPUT,
                    foreground=FG, arrowcolor=FG_DIM, bordercolor=BORDER,
                    lightcolor=BORDER, darkcolor=BORDER, padding=4)
    # Sem este map, o 'clam' pinta o combobox readonly com as cores de seleção do
    # sistema — texto cinza sobre cinza, ilegível justamente quando há um valor
    # escolhido.
    style.map("TCombobox",
              fieldbackground=[("readonly", BG_INPUT), ("disabled", BG_SOFT)],
              foreground=[("readonly", FG), ("disabled", FG_DIM)],
              selectbackground=[("readonly", BG_INPUT)],
              selectforeground=[("readonly", FG)],
              background=[("readonly", BG_INPUT)])
    root.option_add("*TCombobox*Listbox.background", BG_CARD)
    root.option_add("*TCombobox*Listbox.foreground", FG)
    root.option_add("*TCombobox*Listbox.selectBackground", "#2f6b4f")
    root.option_add("*TCombobox*Listbox.selectForeground", "#ffffff")
    root.option_add("*TCombobox*Listbox.borderWidth", 0)

    style.configure("TNotebook", background=BG, borderwidth=0, tabmargins=(0, 0, 0, 0))
    style.configure("TNotebook.Tab", background=BG, foreground=FG_MUTE,
                    padding=(18, 9), font=FONT_BOLD, borderwidth=0)
    style.map("TNotebook.Tab",
              background=[("selected", BG_SOFT), ("active", BG_SOFT)],
              foreground=[("selected", FG), ("active", FG_DIM)])

    style.configure("TSeparator", background=BORDER)
    style.configure("Vertical.TScrollbar", background="#252a36", troughcolor=BG,
                    arrowcolor=FG_MUTE, bordercolor=BG, relief="flat", width=10)
    style.map("Vertical.TScrollbar", background=[("active", "#39414f")])


def section(parent, title: str, accent: str = None) -> ttk.Frame:
    """Caixa de seção. Devolve o frame onde o conteúdo deve ser empacotado.

    O título vem com uma barrinha colorida à esquerda. É o que dá ritmo a uma
    coluna de oito seções: só o texto em maiúsculas não separa nada, e todas as
    seções acabavam parecendo a mesma coisa.
    """
    outer = ttk.Frame(parent, style="Soft.TFrame", padding=(12, 11))

    head = ttk.Frame(outer, style="Soft.TFrame")
    head.pack(fill="x", pady=(0, 9))

    # tk.Frame, não ttk: aqui a cor muda por seção, e criar um estilo ttk novo
    # pra cada cor seria peso à toa.
    tk.Frame(head, background=accent or ACCENT, width=3, height=13).pack(side="left")

    ttk.Label(head, text=title.upper(), style="Section.TLabel").pack(side="left", padx=(8, 0))
    return outer


class SearchSelect(ttk.Frame):
    """Combobox que dá pra digitar pra filtrar.

    O ttk.Combobox readonly obriga a rolar a lista inteira — com 95 bosses ou
    52 hunts isso é uma caçada dentro da caçada. Aqui o campo é um Entry que
    filtra a lista conforme se digita.

    A escolha continua PRESA ao catálogo: texto que não casa com nenhuma opção
    é descartado quando o campo perde o foco. Diferente do Auto Loot, onde
    qualquer nome vale, aqui um valor inventado só faria o bot procurar uma
    hunt que não existe.
    """

    def __init__(self, parent, variable, values, on_change=None,
                 frame_style="Soft.TFrame", height=7):
        super().__init__(parent, style=frame_style)

        self.variable = variable
        self.values = list(values)
        self.on_change = on_change
        self._max_height = height

        row = ttk.Frame(self, style=frame_style)
        row.pack(fill="x")

        self.entry = ttk.Entry(row, textvariable=variable)
        self.entry.pack(side="left", fill="x", expand=True)
        self.entry.bind("<KeyRelease>", self._on_key)
        self.entry.bind("<FocusIn>", lambda _e: self._show(self.values))
        self.entry.bind("<FocusOut>", self._on_blur)
        self.entry.bind("<Down>", self._focus_list)
        self.entry.bind("<Return>", self._take_first)
        self.entry.bind("<Escape>", lambda _e: self._hide())

        ttk.Button(row, text="▾", width=3, style="Arrow.TButton",
                   command=self._toggle).pack(side="left", padx=(4, 0))

        self.list = tk.Listbox(
            self, height=height, background=BG_INPUT, foreground=FG,
            selectbackground=OK, selectforeground=BG, relief="flat",
            highlightthickness=1, highlightbackground=BORDER,
            activestyle="none", font=FONT, borderwidth=0, exportselection=False,
        )
        self.list.bind("<<ListboxSelect>>", self._on_pick)
        self.list.bind("<Return>", self._on_pick)
        self.list.bind("<Escape>", lambda _e: self._hide())

        self._last_valid = variable.get()

    # ------------------------------------------------------------------ API

    def set_values(self, values, keep_selection: bool = False):
        """Troca o catálogo (ex.: mudou a dificuldade do boss)."""
        self.values = list(values)
        if not keep_selection or self.variable.get() not in self.values:
            self.variable.set("")
            self._last_valid = ""
        self._hide()

    # -------------------------------------------------------------- interno

    def _matches(self, term):
        term = (term or "").strip().lower()
        if not term:
            return self.values

        # Quem começa com o termo vem primeiro: digitar "dra" mostra "Dragon
        # Lair" antes de "Undead Dragon".
        starts = [v for v in self.values if v.lower().startswith(term)]
        contains = [v for v in self.values if term in v.lower() and v not in starts]
        return starts + contains

    def _show(self, matches):
        self.list.delete(0, "end")
        for value in matches:
            self.list.insert("end", value)

        if not matches:
            self._hide()
            return

        self.list.configure(height=min(self._max_height, len(matches)))
        self.list.pack(fill="x", pady=(3, 0))

    def _hide(self):
        self.list.pack_forget()

    def _toggle(self):
        if self.list.winfo_ismapped():
            self._hide()
        else:
            self.entry.focus_set()
            self._show(self.values)

    def _on_key(self, event):
        if event.keysym in ("Up", "Down", "Return", "Escape"):
            return
        self._show(self._matches(self.variable.get()))

    def _focus_list(self, _event=None):
        if self.list.winfo_ismapped() and self.list.size():
            self.list.focus_set()
            self.list.selection_clear(0, "end")
            self.list.selection_set(0)
        return "break"

    def _take_first(self, _event=None):
        matches = self._matches(self.variable.get())
        if matches:
            self._commit(matches[0])
        return "break"

    def _on_pick(self, _event=None):
        selection = self.list.curselection()
        if selection:
            self._commit(self.list.get(selection[0]))

    def _on_blur(self, _event=None):
        # O clique na lista também tira o foco do Entry; só descarta o texto se
        # ele de fato não casa com nada, senão a escolha se perderia no caminho.
        if self.variable.get() not in self.values:
            self.variable.set(self._last_valid)
        self.after(120, self._hide)

    def _commit(self, value):
        self.variable.set(value)
        self._last_valid = value
        self._hide()
        self.entry.icursor("end")
        if self.on_change:
            self.on_change()


class StatusDot(ttk.Frame):
    """Bolinha colorida + texto. Diz o estado sem precisar ler a frase inteira."""

    def __init__(self, parent, style_name="Soft.TFrame", label_style="Soft.TLabel",
                 background=BG_SOFT, wraplength=340):
        super().__init__(parent, style=style_name)

        self._dot = tk.Canvas(self, width=10, height=10, highlightthickness=0,
                              background=background)
        self._dot.pack(side="left", pady=(3, 0))
        self._oval = self._dot.create_oval(1, 1, 9, 9, fill=FG_MUTE, outline="")

        self._label = ttk.Label(self, text="", style=label_style, foreground=FG_DIM,
                                wraplength=wraplength, justify="left")
        self._label.pack(side="left", padx=(8, 0), fill="x", expand=True)

    def set(self, text: str, color: str = FG_MUTE):
        self._dot.itemconfigure(self._oval, fill=color)
        self._label.configure(text=text, foreground=FG if color != FG_MUTE else FG_DIM)


def log_box(parent, height: int = 10) -> tk.Text:
    frame = ttk.Frame(parent)
    frame.pack(fill="both", expand=True)

    text = tk.Text(
        frame, height=height, background=BG_INPUT, foreground=FG_DIM,
        insertbackground=FG, font=FONT_MONO, relief="flat", wrap="word",
        highlightthickness=1, highlightbackground=BORDER, padx=10, pady=8,
        spacing1=1, spacing3=1,
    )
    scroll = ttk.Scrollbar(frame, orient="vertical", command=text.yview)
    text.configure(yscrollcommand=scroll.set, state="disabled")

    text.pack(side="left", fill="both", expand=True)
    scroll.pack(side="right", fill="y")

    text.tag_configure("error", foreground=ERROR)
    text.tag_configure("warn", foreground=WARN)
    text.tag_configure("ok", foreground=OK)

    return text


def replace_last_log(text: tk.Text, line: str, tag: str = ""):
    """Reescreve a última linha do log. Ver BotTab.log_line(replace=True)."""
    text.configure(state="normal")

    last = int(text.index("end-1c").split(".")[0])
    if last > 1:
        text.delete(f"{last - 1}.0", f"{last}.0")

    text.insert("end", line + "\n", tag or ())
    text.see("end")
    text.configure(state="disabled")


def append_log(text: tk.Text, line: str, tag: str = ""):
    text.configure(state="normal")
    text.insert("end", line + "\n", tag or ())
    text.see("end")

    # Sem isso o log de uma madrugada inteira vira alguns MB de widget.
    if int(text.index("end-1c").split(".")[0]) > 500:
        text.delete("1.0", "200.0")

    text.configure(state="disabled")


class ScrollFrame(ttk.Frame):
    """Área rolável. Coloque o conteúdo em `.inner`.

    Sem isto, um painel que cresce (o QR de uma carteira, uma lista de bosses
    longa) simplesmente vaza pra fora da janela: o Tk não rola nada sozinho, e o
    que passa da borda some sem aviso.
    """

    def __init__(self, parent, width: int = None):
        super().__init__(parent)

        canvas = tk.Canvas(self, background=BG, highlightthickness=0,
                           **({"width": width} if width else {}))
        scroll = ttk.Scrollbar(self, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=scroll.set)

        canvas.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")

        self.inner = ttk.Frame(canvas)
        window = canvas.create_window((0, 0), window=self.inner, anchor="nw")

        self.inner.bind("<Configure>",
                        lambda _e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind("<Configure>", lambda e: canvas.itemconfigure(window, width=e.width))

        # Roda do mouse: só rola quando o ponteiro está SOBRE esta área. O
        # bind_all global de antes fazia a coluna de opções rolar mesmo com o
        # cursor em cima do log, na outra metade da janela.
        canvas.bind("<Enter>", lambda _e: canvas.bind_all("<MouseWheel>", _on_wheel(canvas)))
        canvas.bind("<Leave>", lambda _e: canvas.unbind_all("<MouseWheel>"))

        self.canvas = canvas


def _on_wheel(canvas):
    def handler(event):
        try:
            canvas.yview_scroll(int(-event.delta / 120), "units")
        except tk.TclError:
            pass
    return handler
