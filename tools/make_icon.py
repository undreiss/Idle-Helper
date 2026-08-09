"""Gera assets/icon.png e assets/icon.ico.

Só stdlib, de propósito: o app não depende de Pillow, e adicionar uma dependência
de imagem só pra desenhar um ícone deixaria o executável maior e a instalação
mais frágil. Rodar de novo só é preciso se o desenho mudar:

    python tools/make_icon.py

Desenho: crachá quadrado-arredondado com degradê âmbar (o mesmo #ffcc00 de
destaque do app) e um raio escuro vazado. O raio lê bem a 16px, que é o tamanho
que o Windows usa na barra de tarefas e onde a maioria dos desenhos vira borrão.
"""

import struct
import zlib
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "assets"
SIZES = (256, 128, 64, 48, 32, 16)
SUPER = 1024  # desenha grande uma vez e reduz; sai antisserrilhado de graça

BG_TOP = (255, 216, 90)
BG_BOTTOM = (243, 154, 0)
INK = (26, 26, 34)


def rounded_rect_alpha(x, y, size, radius, inset):
    """Cobertura 0..1 do quadrado arredondado no ponto (x, y)."""
    lo, hi = inset, size - inset
    r = radius

    cx = min(max(x, lo + r), hi - r)
    cy = min(max(y, lo + r), hi - r)
    dx, dy = x - cx, y - cy
    dist = (dx * dx + dy * dy) ** 0.5

    if x < lo or x > hi or y < lo or y > hi:
        return 0.0
    return 1.0 if dist <= r else 0.0


def point_in_poly(x, y, poly):
    inside = False
    n = len(poly)
    j = n - 1
    for i in range(n):
        xi, yi = poly[i]
        xj, yj = poly[j]
        if (yi > y) != (yj > y):
            if x < (xj - xi) * (y - yi) / (yj - yi) + xi:
                inside = not inside
        j = i
    return inside


def bolt(size):
    """Raio, em coordenadas relativas ao lado do ícone."""
    pts = [
        (0.560, 0.130), (0.270, 0.560), (0.455, 0.560),
        (0.400, 0.880), (0.720, 0.430), (0.530, 0.430),
    ]
    return [(px * size, py * size) for px, py in pts]


def render(size):
    """RGBA linear, tamanho x tamanho, já composto sobre transparência."""
    radius = size * 0.235
    inset = size * 0.030
    shape = bolt(size)

    # Bounding box do raio: fora dela nem testa o polígono.
    bx0 = min(p[0] for p in shape); bx1 = max(p[0] for p in shape)
    by0 = min(p[1] for p in shape); by1 = max(p[1] for p in shape)

    rows = []
    for y in range(size):
        yc = y + 0.5
        t = yc / size
        # Degradê na diagonal fica mais vivo que na vertical pura.
        row = bytearray()
        for x in range(size):
            xc = x + 0.5
            a = rounded_rect_alpha(xc, yc, size, radius, inset)
            if a <= 0.0:
                row += b"\x00\x00\x00\x00"
                continue

            g = min(1.0, max(0.0, (t * 0.78) + (xc / size) * 0.22))
            r_ = int(BG_TOP[0] + (BG_BOTTOM[0] - BG_TOP[0]) * g)
            g_ = int(BG_TOP[1] + (BG_BOTTOM[1] - BG_TOP[1]) * g)
            b_ = int(BG_TOP[2] + (BG_BOTTOM[2] - BG_TOP[2]) * g)

            if bx0 <= xc <= bx1 and by0 <= yc <= by1 and point_in_poly(xc, yc, shape):
                r_, g_, b_ = INK

            row += bytes((r_, g_, b_, 255))
        rows.append(bytes(row))
    return rows


def downsample(rows, src, dst):
    """Média de blocos src/dst — o antisserrilhado do ícone."""
    factor = src // dst
    out = []
    for y in range(dst):
        row = bytearray()
        for x in range(dst):
            r = g = b = a = 0
            for sy in range(y * factor, (y + 1) * factor):
                line = rows[sy]
                for sx in range(x * factor, (x + 1) * factor):
                    o = sx * 4
                    pa = line[o + 3]
                    # Média com peso do alfa: sem isso a borda puxa preto.
                    r += line[o] * pa
                    g += line[o + 1] * pa
                    b += line[o + 2] * pa
                    a += pa
            n = factor * factor
            if a:
                row += bytes((r // a, g // a, b // a, a // n))
            else:
                row += b"\x00\x00\x00\x00"
        out.append(bytes(row))
    return out


def png_bytes(rows, size):
    raw = b"".join(b"\x00" + r for r in rows)

    def chunk(tag, data):
        c = tag + data
        return struct.pack(">I", len(data)) + c + struct.pack(">I", zlib.crc32(c))

    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 9))
            + chunk(b"IEND", b""))


def ico_bytes(pngs):
    """ICO com payload PNG — aceito pelo Windows desde o Vista e bem menor."""
    header = struct.pack("<HHH", 0, 1, len(pngs))
    offset = 6 + 16 * len(pngs)

    entries, blobs = b"", b""
    for size, blob in pngs:
        entries += struct.pack("<BBBBHHII",
                               0 if size >= 256 else size,
                               0 if size >= 256 else size,
                               0, 0, 1, 32, len(blob), offset)
        offset += len(blob)
        blobs += blob
    return header + entries + blobs


def main():
    OUT.mkdir(exist_ok=True)

    print(f"desenhando {SUPER}x{SUPER}...")
    master = render(SUPER)

    pngs = []
    for size in SIZES:
        rows = downsample(master, SUPER, size)
        blob = png_bytes(rows, size)
        pngs.append((size, blob))
        print(f"  {size:>3}px  {len(blob):>7} bytes")

    (OUT / "icon.png").write_bytes(dict(pngs)[256])
    (OUT / "icon.ico").write_bytes(ico_bytes(pngs))

    print(f"\nicon.png  {(OUT / 'icon.png').stat().st_size} bytes")
    print(f"icon.ico  {(OUT / 'icon.ico').stat().st_size} bytes")


if __name__ == "__main__":
    main()
