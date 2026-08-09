"""QR code desenhado direto no Tkinter, sem Pillow.

A biblioteca `qrcode` é Python puro e sabe devolver a matriz de módulos
(`get_matrix()`); só a exportação em imagem é que depende de Pillow. Como o Tk
já sabe pintar pixel a pixel, a matriz vira um PhotoImage aqui mesmo — e o app
economiza uma dependência binária que engordaria bastante o executável.

O desenho é feito no tamanho natural (1 pixel por módulo) e só depois ampliado
com `zoom()`. Pintar direto no tamanho final significaria montar uma string de
centenas de milhares de cores; assim são algumas centenas.
"""

import tkinter as tk

try:
    import qrcode
    AVAILABLE = True
except ImportError:      # o app continua útil sem QR — só mostra o endereço
    AVAILABLE = False


def make_photo(data: str, scale: int = 5, fg: str = "#000000", bg: str = "#ffffff"):
    """PhotoImage com o QR de `data`, ou None se não der pra gerar.

    As cores são fixas em preto no branco de propósito: leitor de QR depende de
    contraste, e um QR "temático" em cinza sobre cinza é um QR que a câmera não
    lê. O fundo branco também serve de zona de silêncio.
    """
    if not AVAILABLE or not data:
        return None

    try:
        code = qrcode.QRCode(
            box_size=1,
            border=2,   # o padrão pede 4 módulos; 2 basta com fundo branco em tela
            error_correction=qrcode.constants.ERROR_CORRECT_M,
        )
        code.add_data(data)
        code.make(fit=True)
        matrix = code.get_matrix()
    except Exception:  # noqa: BLE001 — QR é enfeite, não pode derrubar a aba
        return None

    size = len(matrix)
    if not size:
        return None

    photo = tk.PhotoImage(width=size, height=size)

    # Uma chamada só: cada linha vira "{cor cor cor ...}".
    rows = " ".join(
        "{" + " ".join(fg if module else bg for module in row) + "}"
        for row in matrix
    )
    photo.put(rows)

    if scale > 1:
        photo = photo.zoom(scale)

    return photo
