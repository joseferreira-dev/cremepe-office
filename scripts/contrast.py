"""Contraste WCAG das cores do tema contra os fundos reais.

Roda: npm run contrast   (venv\\Scripts\\python.exe scripts/contrast.py)

Converte o oklch do Tailwind v4 para sRGB e calcula a razão de
luminância. A paleta é lida de `frontend/css/tailwind.css` — fonte
única, então as duas seções sempre medem o que está de fato no ar.

Duas seções:
  1. rampa de zinc      — TEXTO (AA exige 4,5:1 em texto normal)
  2. bordas/controles   — NÃO-TEXTO (WCAG1.4.11 exige 3:1 para
                          identificar um componente de UI); os
                          decorativos aparecem só como referência
"""
import math
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TAILWIND = ROOT / 'frontend' / 'css' / 'tailwind.css'


# ----------------------------------------------------------- conversao
def oklch_to_srgb(L, C, H):
    h = math.radians(H)
    a = C * math.cos(h)
    b = C * math.sin(h)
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


# ------------------------------------------------------------ paleta
_RE_COR = re.compile(r'--color-([a-z0-9-]+)\s*:\s*([^;]+);', re.I)


def _para_rgb(valor: str):
    v = valor.strip()
    m = re.match(r'oklch\(([^)]+)\)', v)
    if m:
        p = m.group(1).split()
        L = float(p[0].rstrip('%')) / (100.0 if p[0].endswith('%') else 1.0)
        C = float(p[1])
        H = 0.0 if p[2] == 'none' else float(p[2])
        return oklch_to_srgb(L, C, H)
    if v.startswith('#'):
        h = v[1:]
        if len(h) == 3:
            h = ''.join(c * 2 for c in h)
        if len(h) >= 6:
            return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    return None


def carregar_cores() -> dict:
    """Paleta real do CSS gerado (nome -> rgb). Vazia se não gerado."""
    if not TAILWIND.exists():
        return {}
    css = TAILWIND.read_text(encoding='utf-8', errors='replace')
    cores = {}
    for nome, valor in _RE_COR.findall(css):
        rgb = _para_rgb(valor)
        if rgb:
            cores[nome] = rgb
    return cores


CORES = carregar_cores()
FUNDOS = {
    'branco (#fff)': (1.0, 1.0, 1.0),
    'zinc-50': oklch_to_srgb(0.985, 0.0, 0.0),
    'zinc-100': oklch_to_srgb(0.967, 0.001, 286.375),
}

# ------------------------------------------------- leitura do input.css
INPUT_CSS = ROOT / 'frontend' / 'css' / 'input.css'

# tokens que aparecem em `border-*` mas NÃO são cor
_NAO_COR = {'b', 't', 'l', 'r', 'x', 'y', 'dashed', 'solid', 'none',
            'double', 'dotted', 'collapse', 'separate', 'current',
            'transparent'}
_RE_BORDA = re.compile(r'(?<![:\w-])border-([a-z0-9]+(?:-[a-z0-9]+)?)')
_RE_FOCO = re.compile(r'focus:border-([a-z0-9]+(?:-[a-z0-9]+)?)')


def _bloco(css: str, seletor: str) -> str:
    """Conteúdo da regra `seletor { ... }` (input.css é plano, sem aninhamento)."""
    m = re.search(re.escape(seletor) + r'\s*\{([^{}]*)\}', css)
    return m.group(1) if m else ''


def _cor(tokens) -> str | None:
    for tok in tokens:
        if tok not in _NAO_COR and not tok.isdigit():
            return tok
    return None


def borda_de(css: str, seletor: str) -> str | None:
    """Cor da borda de repouso da regra (ignora focus:/hover:)."""
    return _cor(_RE_BORDA.findall(_bloco(css, seletor)))


def foco_de(css: str, seletor: str) -> str | None:
    """Cor da borda em foco (o indicador de ESTADO precisa de3:1 também).

    Duas formas no input.css: variante `focus:border-x` DENTRO da regra
    (.form-control/.form-select) ou uma regra separada `sel:focus {}`
    (#global-search).
    """
    m = _RE_FOCO.search(_bloco(css, seletor))
    if m:
        return m.group(1)
    return borda_de(css, seletor + ':focus')


# (rotulo, seletor, fundo adjacente, tem regra :focus?)
COMPONENTES = [
    ('.form-control (input de texto)', '.form-control', 'branco (#fff)', True),
    ('.form-select (select)', '.form-select', 'branco (#fff)', True),
    ('#global-search (busca lateral)', '#global-search', 'zinc-50', True),
    ('.btn-outline-secondary', '.btn-outline-secondary', 'branco (#fff)', False),
    ('.btn-outline-success', '.btn-outline-success', 'branco (#fff)', False),
    ('.btn-outline-danger', '.btn-outline-danger', 'branco (#fff)', False),
    ('.quick-card.drag-over (alvo do drag)', '.quick-card.drag-over .card',
     'branco (#fff)', False),
]
# decorativos/contêineres: isentos do1.4.11 (não identificam componente)
DECORATIVOS = [
    ('.card', '.card'),
    ('#sidebar', '#sidebar'),
    ('.log-area', '.log-area'),
    ('.estado-vazio', '.estado-vazio'),
]


def _status(r, alvo):
    return 'PASSA' if r >= alvo else 'FALHA'


def main():
    if not CORES:
        print(f'ERRO: {TAILWIND} nao existe — rode npm run build:css')
        return 1
    if not INPUT_CSS.exists():
        print(f'ERRO: {INPUT_CSS} nao existe')
        return 1
    css = INPUT_CSS.read_text(encoding='utf-8', errors='replace')

    #1) rampa de zinc (texto)
    print('--- texto (AA = 4,5:1) ---')
    print(f'{"cor":10} {"fundo":14} {"razao":>7}  status')
    print('-' * 44)
    for nome in ('zinc-300', 'zinc-400', 'zinc-500', 'zinc-600',
                 'zinc-700', 'zinc-800'):
        if nome not in CORES:
            continue
        for fundo in ('branco (#fff)', 'zinc-50'):
            r = razao(CORES[nome], FUNDOS[fundo])
            print(f'{nome:10} {fundo:14} {r:6.2f}  {_status(r, 4.5)}')
        print()

    #2) bordas e controles (WCAG1.4.11 = 3:1) — cor lida do input.css
    print('--- nao-texto: componentes de UI (WCAG1.4.11 = 3,0:1) ---')
    print(f'{"onde":34} {"estado":8} {"borda":10} {"fundo":14} {"razao":>7}  status')
    print('-' * 90)
    falhas = 0

    def checar(rotulo, estado, cor, fundo):
        nonlocal falhas
        if not cor:
            print(f'{rotulo:34} {estado:8} {"?":10} {fundo:14}   '
                  f'(borda nao encontrada no input.css)')
            falhas += 1
            return
        if cor not in CORES:
            print(f'{rotulo:34} {estado:8} {cor:10} {fundo:14}   '
                  f'(cor ausente do CSS gerado)')
            falhas += 1
            return
        r = razao(CORES[cor], FUNDOS[fundo])
        if r < 3.0:
            falhas += 1
        print(f'{rotulo:34} {estado:8} {cor:10} {fundo:14} {r:6.2f}  '
              f'{_status(r, 3.0)}')

    for rotulo, seletor, fundo, tem_foco in COMPONENTES:
        checar(rotulo, 'repouso', borda_de(css, seletor), fundo)
        if tem_foco:
            checar(rotulo, 'foco', foco_de(css, seletor), fundo)

    print('\n--- decorativos (isentos do 1.4.11; so referencia) ---')
    for rotulo, seletor in DECORATIVOS:
        cor = borda_de(css, seletor)
        if cor and cor in CORES:
            r = razao(CORES[cor], FUNDOS['branco (#fff)'])
            print(f'{rotulo:34} {"-":8} {cor:10} {"branco (#fff)":14} '
                  f'{r:6.2f}  {r:.2f}:1')

    print(f'\ncomponentes reprovados: {falhas}')
    return 1 if falhas else 0


if __name__ == '__main__':
    sys.exit(main())
