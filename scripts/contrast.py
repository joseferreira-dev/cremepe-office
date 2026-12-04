"""Contraste WCAG (AA) das cores do tema contra os fundos reais.

Roda com o python do venv:  python scripts/contrast.py
Converte oklch (Tailwind v4) -> sRGB e calcula a razao de luminancia.
"""
import math

def oklch_to_srgb(L, C, H):
    h = math.radians(H)
    a = C * math.cos(h)
    b = C * math.sin(h)
    # oklab -> LMS
    l_ = L + 0.3963377774 * a + 0.2158037573 * b
    m_ = L - 0.1055613458 * a - 0.0638541728 * b
    s_ = L - 0.0894841775 * a - 1.2914855480 * b
    l, m, s = l_ ** 3, m_ ** 3, s_ ** 3
    r = +4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s
    g = -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s
    bb = -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s

    def gamma(c):
        c = max(0.0, min(1.0, c))
        return 12.92 * c if c <= 0.0031308 else 1.055 * (c ** (1 / 2.4)) - 0.055

    return tuple(gamma(c) for c in (r, g, bb))


def luminancia(rgb):
    def lin(c):
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (lin(c) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def razao(fg, bg):
    l1, l2 = luminancia(fg), luminancia(bg)
    if l1 < l2:
        l1, l2 = l2, l1
    return (l1 + 0.05) / (l2 + 0.05)


# Tailwind v4 (oklch do proprio CSS gerado)
CORES = {
    'zinc-300': (0.871, 0.006, 286.286),
    'zinc-400': (0.705, 0.015, 286.067),
    'zinc-500': (0.552, 0.016, 285.938),
    'zinc-600': (0.442, 0.017, 285.786),
    'zinc-700': (0.370, 0.013, 285.805),
    'zinc-800': (0.274, 0.006, 286.033),
}
FUNDOS = {
    'branco (#fff)': (1.0, 1.0, 1.0),
    'zinc-50': oklch_to_srgb(0.985, 0.0, 0.0),
    'zinc-100': oklch_to_srgb(0.967, 0.001, 286.375),
}

if __name__ == '__main__':
    print(f"{'cor':10} {'fundo':14} {'razao':>7}  AA normal (4.5)  AA grande (3.0)")
    print('-' * 62)
    for nome, ok in CORES.items():
        rgb = oklch_to_srgb(*ok)
        for fname, frgb in FUNDOS.items():
            r = razao(rgb, frgb)
            ok_n = 'PASSA' if r >= 4.5 else 'FALHA'
            ok_g = 'PASSA' if r >= 3.0 else 'FALHA'
            marca = '  <-- ' if (nome in ('zinc-300', 'zinc-400') and r < 4.5) else ''
            print(f"{nome:10} {fname:14} {r:7.2f}  {ok_n:15} {ok_g}{marca}")
        print()
