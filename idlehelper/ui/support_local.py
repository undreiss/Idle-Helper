"""Aba Apoiar do MODO LOCAL — endereços de carteira e QR code.

O app é de graça e funciona inteiro sem servidor nenhum. Aqui não há cobrança,
conta, código de acesso nem verificação de pagamento: quem quiser ajudar copia o
endereço (ou lê o QR) e manda direto pra carteira. Nada é liberado em troca,
porque não há nada trancado.
"""

import re
import tkinter as tk
from tkinter import ttk

from .. import config, updater
from ..__init__ import __version__
from . import qr, theme

# Conferência de formato. Não prova que o endereço é o certo — prova que não é
# um texto truncado ou com caractere trocado, que é o erro que realmente
# acontece ao editar config.py. Em cripto não existe estorno.
BASE58 = set("123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz")
BECH32 = set("qpzry9x8gf2tvdw0s3jn54khce6mua7l")


def address_problem(address: str, kind: str) -> str:
    """Descreve o defeito do endereço, ou string vazia se parece íntegro."""
    address = (address or "").strip()
    if not address:
        return "endereço vazio"

    if kind == "eth":
        if not re.fullmatch(r"0x[0-9a-fA-F]{40}", address):
            return "não parece um endereço Ethereum (0x + 40 hexadecimais)"

    elif kind == "btc":
        if not address.startswith(("bc1", "1", "3")):
            return "não parece um endereço Bitcoin"
        if address.startswith("bc1") and not set(address[3:]) <= BECH32:
            return "tem caractere fora do alfabeto bech32"

    elif kind == "sol":
        if not 32 <= len(address) <= 44 or not set(address) <= BASE58:
            return "não parece uma chave pública Solana (base58, 32–44 caracteres)"

    return ""


class SupportLocalTab(ttk.Frame):
    def __init__(self, parent):
        super().__init__(parent, padding=0)
        self._qr_images = {}     # referências vivas: o Tk descarta a imagem sem elas
        self._qr_frames = {}

        # A aba inteira rola. Abrir um QR acrescenta ~200 px de altura, e sem
        # rolagem o conteúdo de baixo simplesmente saía pela borda da janela —
        # sem barra, sem aviso, sem como alcançar.
        scroller = theme.ScrollFrame(self)
        scroller.pack(fill="both", expand=True)

        self.body = ttk.Frame(scroller.inner, padding=16)
        self.body.pack(fill="both", expand=True)

        self._build()

    def _build(self):
        ttk.Label(self.body, text="Apoie o projeto", style="Title.TLabel").pack(anchor="w")
        ttk.Label(self.body,
                  text="O Idle Helper é livre e de graça. Não há licença, conta nem "
                       "nada bloqueado — tudo o que o app faz, ele faz sem pedir "
                       "autorização a servidor nenhum.\n\n"
                       "Se ele te ajudou e você quiser retribuir, os endereços abaixo "
                       "são meus. É voluntário e não libera nada extra: quem apoia e "
                       "quem não apoia usam exatamente o mesmo app.",
                  style="Dim.TLabel", wraplength=560, justify="left").pack(anchor="w", pady=(6, 12))

        self._build_wallets()
        self._build_other_ways()

        ttk.Label(self.body, text=f"Idle Helper Desktop v{__version__}",
                  style="Dim.TLabel").pack(anchor="w", pady=(16, 0))

    # ----------------------------------------------------------------- carteiras

    def _build_wallets(self):
        wallets = [w for w in config.SUPPORT_WALLETS if (w.get("address") or "").strip()]

        box = theme.section(self.body, "Carteiras", accent=theme.OK)
        box.pack(fill="x")

        if not wallets:
            # Um campo vazio que alguém pode copiar por engano é pior que a
            # ausência dele. Melhor dizer o que falta e onde arrumar.
            ttk.Label(box,
                      text="Nenhum endereço configurado nesta build.\n"
                           "Quem for publicar o app preenche SUPPORT_WALLETS em "
                           "idlehelper/config.py.",
                      style="Soft.TLabel", foreground=theme.WARN,
                      wraplength=560, justify="left").pack(anchor="w")
            return

        for index, wallet in enumerate(wallets):
            self._wallet_card(box, index, wallet)

        if not qr.AVAILABLE:
            ttk.Label(box, text="(QR code indisponível: a biblioteca 'qrcode' não está "
                                "instalada nesta build. Os endereços continuam válidos.)",
                      style="Soft.TLabel", foreground=theme.FG_DIM,
                      wraplength=560).pack(anchor="w", pady=(6, 0))

    def _wallet_card(self, parent, index, wallet):
        address = wallet["address"].strip()
        problem = address_problem(address, wallet.get("kind", ""))

        card = ttk.Frame(parent, style="Soft.TFrame", padding=(0, 6))
        card.pack(fill="x", pady=(0, 10))

        head = ttk.Frame(card, style="Soft.TFrame")
        head.pack(fill="x")
        ttk.Label(head, text=wallet.get("label", "Carteira"), style="Soft.TLabel",
                  foreground=theme.ACCENT).pack(side="left")

        network = wallet.get("network")
        if network:
            # A rede vem em destaque porque mandar cripto pela rede errada perde
            # o valor, e não tem como desfazer.
            ttk.Label(head, text=network, style="Soft.TLabel",
                      foreground=theme.WARN).pack(side="right")

        line = ttk.Frame(card, style="Soft.TFrame")
        line.pack(fill="x", pady=(4, 0))

        value = tk.Text(line, height=2, background="#101014",
                        foreground=theme.ERROR if problem else theme.FG,
                        font=theme.FONT_MONO, relief="flat", wrap="char", padx=6, pady=4,
                        highlightthickness=1, highlightbackground=theme.BORDER)
        value.insert("1.0", address)
        value.configure(state="disabled")
        value.pack(side="left", fill="x", expand=True)

        buttons = ttk.Frame(line, style="Soft.TFrame")
        buttons.pack(side="left", padx=(6, 0))

        if problem:
            # Endereço quebrado: nem copiar nem QR. Oferecer os dois seria
            # ajudar alguém a mandar dinheiro pro vazio.
            ttk.Label(card, text=f"⚠ Endereço inválido — {problem}. Não use.",
                      style="Soft.TLabel", foreground=theme.ERROR,
                      wraplength=560).pack(anchor="w", pady=(4, 0))
            return

        copy_btn = ttk.Button(buttons, text="copiar")
        copy_btn.configure(command=lambda a=address, b=copy_btn: self._copy(a, b))
        copy_btn.pack(fill="x")

        if qr.AVAILABLE:
            qr_btn = ttk.Button(buttons, text="ver QR")
            qr_btn.configure(command=lambda i=index, a=address, b=qr_btn: self._toggle_qr(i, a, b))
            qr_btn.pack(fill="x", pady=(4, 0))

        hint = wallet.get("hint")
        if hint:
            ttk.Label(card, text=hint, style="Soft.TLabel", foreground=theme.FG_DIM,
                      wraplength=560).pack(anchor="w", pady=(4, 0))

        # O QR nasce escondido: três abertos de uma vez tomariam a tela toda.
        holder = ttk.Frame(card, style="Soft.TFrame")
        self._qr_frames[index] = holder

    def _toggle_qr(self, index, address, button):
        holder = self._qr_frames.get(index)
        if holder is None:
            return

        if holder.winfo_ismapped():
            holder.pack_forget()
            button.configure(text="ver QR")
            return

        if index not in self._qr_images:
            photo = qr.make_photo(address, scale=5)
            if photo is None:
                button.configure(text="QR falhou", state="disabled")
                return

            self._qr_images[index] = photo
            ttk.Label(holder, image=photo, background="#ffffff",
                      padding=4).pack(anchor="w")
            ttk.Label(holder, text="Aponte a câmera da carteira para o código.",
                      style="Soft.TLabel", foreground=theme.FG_DIM).pack(anchor="w", pady=(4, 0))

        holder.pack(anchor="w", pady=(6, 0))
        button.configure(text="ocultar")

    def _copy(self, text, button):
        self.clipboard_clear()
        self.clipboard_append(text)

        button.configure(text="copiado!")
        self.after(1500, lambda: button.configure(text="copiar"))

    # ------------------------------------------------------------- outras formas

    def _build_other_ways(self):
        box = theme.section(self.body, "Outras formas de ajudar", accent=theme.BLUE)
        box.pack(fill="x", pady=(10, 0))

        ttk.Label(box,
                  text="Reportar um bug, sugerir uma melhoria ou avisar quando o layout "
                       "de um dos jogos mudar ajuda tanto quanto dinheiro — o app quebra "
                       "quando o site muda, e quem joga percebe antes de mim.",
                  style="Soft.TLabel", foreground=theme.FG_DIM,
                  wraplength=560, justify="left").pack(anchor="w", pady=(0, 8))

        ttk.Button(box, text="Abrir o repositório no GitHub",
                   command=lambda: updater.open_release_page(config.GITHUB_URL)).pack(anchor="w")
