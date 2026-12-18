"""Fábrica Dark 3.9 — as Histórias de ficção: os lugares surreais e o tom de fantasia do roteiro.

Os lugares são desenhados em código (sempre iguais), na tela cheia (1080 x 1920), com o chão em Y_CHAO, onde os pés
dos personagens tocam. Este módulo não importa fabrica_historias (ela é que importa este): os desenhos da biblioteca
vêm de fabrica_cenas.
"""
from __future__ import annotations

import math
import random
import re
from typing import Any

from PIL import Image, ImageDraw, ImageFilter

W, H = 1080, 1920
Y_CHAO = 1290
TINTA = (36, 22, 44)

# ======================================================================
#  Os lugares de fantasia
# ======================================================================
NOVOS = ("reino_doce", "ilhas_flutuantes", "castelo_nuvens", "floresta_encantada", "mundo_sonhos", "planeta_alien",
         "cidade_brinquedos", "mundo_miniatura", "biblioteca_infinita", "reino_gelo", "trem_estrelas")
# o nome de cada lugar escrito para a IA (com acento)
NOMES = {"reino_doce": "reino dos doces", "ilhas_flutuantes": "ilhas flutuantes", "castelo_nuvens": "castelo nas nuvens",
         "floresta_encantada": "floresta encantada", "mundo_sonhos": "mundo dos sonhos",
         "planeta_alien": "planeta alienígena", "cidade_brinquedos": "cidade dos brinquedos",
         "mundo_miniatura": "mundo em miniatura", "biblioteca_infinita": "biblioteca infinita",
         "reino_gelo": "reino de gelo", "trem_estrelas": "trem das estrelas"}
# as palavras da linha "> cena:" que chamam cada lugar (sem acento). Vêm antes dos lugares comuns: "castelo nas
# nuvens" é o castelo nas nuvens, não o castelo de sempre
SIN = {
    "reino_doce": ("reino dos doces", "reino doce", "mundo dos doces", "terra dos doces", "cidade dos doces",
                   "pais dos doces", "rio de chocolate", "floresta de pirulitos", "candyland", "candy land"),
    "ilhas_flutuantes": ("ilha flutuante", "ilhas flutuantes", "ilha no ceu", "ilhas no ceu", "ilha voadora",
                         "ilhas voadoras", "terra flutuante", "floating island", "floating islands"),
    "castelo_nuvens": ("castelo nas nuvens", "castelo no ceu", "castelo das nuvens", "reino das nuvens",
                       "reino do ceu", "palacio nas nuvens", "acima das nuvens", "em cima das nuvens",
                       "sky castle", "cloud castle"),
    "floresta_encantada": ("floresta encantada", "floresta magica", "bosque encantado", "bosque magico",
                           "mata encantada", "floresta dos cogumelos", "cogumelos gigantes", "enchanted forest",
                           "magic forest"),
    "mundo_sonhos": ("mundo dos sonhos", "terra dos sonhos", "dentro do sonho", "dentro de um sonho",
                     "mundo surreal", "relogios derretidos", "dream world", "dreamland"),
    "planeta_alien": ("planeta alienigena", "outro planeta", "planeta estranho", "planeta distante",
                      "planeta de cristal", "planeta roxo", "mundo alienigena", "alien planet"),
    "cidade_brinquedos": ("cidade dos brinquedos", "mundo dos brinquedos", "terra dos brinquedos",
                          "reino dos brinquedos", "fabrica de brinquedos", "toy city", "toyland"),
    "mundo_miniatura": ("mundo miniatura", "mundo em miniatura", "mundo pequenino", "mundo dos insetos",
                        "do tamanho de uma formiga", "do tamanho de um inseto", "grama gigante", "tiny world"),
    "biblioteca_infinita": ("biblioteca infinita", "biblioteca magica", "biblioteca encantada", "biblioteca sem fim",
                            "dentro do livro", "dentro de um livro", "mundo dos livros", "infinite library"),
    "reino_gelo": ("reino de gelo", "reino do gelo", "reino gelado", "reino congelado", "palacio de gelo",
                   "castelo de gelo", "aurora boreal", "ice kingdom", "ice palace"),
    "trem_estrelas": ("trem das estrelas", "trem no ceu", "trem do ceu", "trem voador", "trem magico",
                      "estacao das estrelas", "ferrovia no ceu", "star train", "sky train"),
}
# o que o lugar já desenha (o objeto com o mesmo nome não aparece de novo, por cima)
JA_NO_CENARIO = {"reino_doce": {"sol", "nuvem", "pirulito", "chocolate", "bolo"},
                 "ilhas_flutuantes": {"sol", "nuvem", "arvore", "passaro", "casa"},
                 "castelo_nuvens": {"castelo", "nuvem", "arcoiris", "bandeira"},
                 "floresta_encantada": {"cogumelo", "arvore", "flor"},
                 "mundo_sonhos": {"lua", "relogio", "porta", "escada", "peixe", "planeta"},
                 "planeta_alien": {"planeta", "lua", "estrela", "diamante"},
                 "cidade_brinquedos": {"ursinho", "trem", "balao", "nuvem"},
                 "mundo_miniatura": {"flor", "folha", "gota"},
                 "biblioteca_infinita": {"livro", "lampada"},
                 "reino_gelo": {"castelo", "estrela", "floco", "diamante"},
                 "trem_estrelas": {"trem", "estrela", "lua", "cometa"}}
NOTURNOS = {"floresta_encantada", "planeta_alien", "reino_gelo", "trem_estrelas"}   # já são de noite


def _mistura(a: tuple, b: tuple, k: float) -> tuple:
    return tuple(int(x + (y - x) * k) for x, y in zip(a[:3], b[:3]))


def _escuro(c: tuple, k: float = 0.75) -> tuple:
    return tuple(int(v * k) for v in c[:3])


def _degrade(d: ImageDraw.ImageDraw, y0: int, y1: int, cores: list[tuple]) -> None:
    """Um degradê de cima para baixo com várias cores."""
    n = len(cores) - 1
    for y in range(y0, y1, 3):
        u = (y - y0) / max(1, y1 - y0 - 1)
        i = min(n - 1, int(u * n))
        d.rectangle([0, y, W, y + 3], fill=_mistura(cores[i], cores[i + 1], u * n - i))


def _compor(im: Image.Image, cam: Image.Image, x: float, y: float) -> None:
    """Cola uma camada RGBA em (x, y), mesmo que ela passe da borda."""
    x, y = int(x), int(y)
    x0, y0, x1, y1 = max(0, x), max(0, y), min(im.width, x + cam.width), min(im.height, y + cam.height)
    if x1 > x0 and y1 > y0:
        im.alpha_composite(cam.crop((x0 - x, y0 - y, x1 - x, y1 - y)), (x0, y0))


def _brilho(im: Image.Image, x: float, y: float, r: float, cor: tuple, a: int = 150) -> None:
    """Uma luz suave (um círculo desfocado)."""
    t = int(r * 4)
    cam = Image.new("RGBA", (t, t), (0, 0, 0, 0))
    ImageDraw.Draw(cam).ellipse([t / 2 - r, t / 2 - r, t / 2 + r, t / 2 + r], fill=tuple(cor[:3]) + (a,))
    _compor(im, cam.filter(ImageFilter.GaussianBlur(r * 0.45)), x - t / 2, y - t / 2)


def _estrela4(d: ImageDraw.ImageDraw, x: float, y: float, r: float, cor: tuple) -> None:
    k = 0.3
    d.polygon([(x, y - r), (x + r * k, y - r * k), (x + r, y), (x + r * k, y + r * k), (x, y + r),
               (x - r * k, y + r * k), (x - r, y), (x - r * k, y - r * k)], fill=cor)


def _estrelas(d: ImageDraw.ImageDraw, rnd: random.Random, n: int, y0: float, y1: float,
              cor: tuple = (255, 250, 225)) -> None:
    for _ in range(n):
        x, y, r = rnd.uniform(0, W), rnd.uniform(y0, y1), rnd.uniform(1.5, 4.5)
        if rnd.random() < 0.12:
            _estrela4(d, x, y, r * 3.2, tuple(cor[:3]) + (235,))
        else:
            d.ellipse([x - r, y - r, x + r, y + r], fill=tuple(cor[:3]) + (rnd.randint(150, 255),))


def _nuvem(d: ImageDraw.ImageDraw, cx: float, cy: float, larg: float, cor: tuple, borda: tuple | None = None) -> None:
    """Uma nuvem fofa (bolas juntas, com a base reta)."""
    bolas = ((-0.33, 0.06, 0.22), (-0.14, -0.1, 0.29), (0.1, -0.14, 0.27), (0.3, 0.02, 0.22), (0.0, 0.08, 0.26))
    for bb, extra in ((borda, 6), (cor, 0)):
        if bb is None:
            continue
        for dx, dy, r in bolas:
            R = r * larg + extra
            d.ellipse([cx + dx * larg - R, cy + dy * larg - R, cx + dx * larg + R, cy + dy * larg + R], fill=bb)
        d.rounded_rectangle([cx - larg * 0.5 - extra, cy - larg * 0.02, cx + larg * 0.5 + extra,
                             cy + larg * 0.25 + extra], radius=int(larg * 0.12), fill=bb)


def _icone(im: Image.Image, nome: str, tam: int, cx: float, base: float, fase: int = 3) -> None:
    """Um desenho da biblioteca no fundo, com a base em `base`."""
    try:
        import fabrica_cenas as FC
        ic = FC.icone(nome, tam, fase)
        _compor(im, ic, cx - tam / 2, base - tam * 0.92)
    except Exception:  # noqa: BLE001 — sem o desenho, o lugar sai sem ele
        pass


# ---------------------------------------------------------------- o reino dos doces
def _pirulito_arvore(d: ImageDraw.ImageDraw, x: float, ytop: float, r: float, c1: tuple, c2: tuple) -> None:
    d.rounded_rectangle([x - 14, ytop + r * 0.6, x + 14, Y_CHAO - 30], radius=10, fill=(250, 246, 240),
                        outline=(214, 196, 200), width=5)
    d.ellipse([x - r - 6, ytop - r - 6, x + r + 6, ytop + r + 6], fill=_escuro(c1, 0.78))
    d.ellipse([x - r, ytop - r, x + r, ytop + r], fill=c1)
    pts = [(x + (3 + k / 89 * r * 0.9) * math.cos(k / 89 * 5.4 * math.pi),
            ytop + (3 + k / 89 * r * 0.9) * math.sin(k / 89 * 5.4 * math.pi)) for k in range(90)]
    d.line(pts, fill=c2, width=max(6, int(r * 0.16)), joint="curve")
    d.ellipse([x - r * 0.55, ytop - r * 0.7, x - r * 0.25, ytop - r * 0.45], fill=(255, 255, 255, 150))


def _bengala(d: ImageDraw.ImageDraw, x: float, y0: float, alt: float) -> None:
    """Uma bengala de doce (listrada de vermelho e branco)."""
    pts = [(x, y0 - v) for v in range(0, int(alt), 6)]
    pts += [(x - 40 + 40 * math.cos(a), y0 - alt + 40 * math.sin(a) * -1) for a in [k / 12 * math.pi for k in range(13)]]
    d.line(pts, fill=TINTA, width=36, joint="curve")
    for k in range(len(pts) - 1):
        d.line([pts[k], pts[k + 1]], fill=(236, 54, 70) if (k // 3) % 2 else (255, 250, 250), width=26)


def _cupcake_casa(d: ImageDraw.ImageDraw, cx: float, base: float) -> None:
    d.polygon([(cx - 150, base - 200), (cx + 150, base - 200), (cx + 118, base), (cx - 118, base)],
              fill=(255, 150, 190), outline=(200, 90, 140))
    for k in range(-5, 6):
        d.line([(cx + k * 26, base - 200), (cx + k * 21, base)], fill=(240, 120, 170), width=6)
    for dy, r in ((-230, 175), (-300, 140), (-360, 100)):
        d.ellipse([cx - r - 5, base + dy - r * 0.42 - 5, cx + r + 5, base + dy + r * 0.42 + 5], fill=(226, 180, 200))
        d.ellipse([cx - r, base + dy - r * 0.42, cx + r, base + dy + r * 0.42], fill=(255, 244, 248))
    d.ellipse([cx - 26, base - 450, cx + 26, base - 398], fill=(220, 30, 60), outline=TINTA, width=4)
    d.line([(cx, base - 446), (cx + 18, base - 480)], fill=(90, 150, 60), width=6)
    d.rounded_rectangle([cx - 34, base - 110, cx + 34, base], radius=30, fill=(140, 80, 50), outline=TINTA, width=5)
    for wx in (cx - 84, cx + 84):
        d.ellipse([wx - 24, base - 150, wx + 24, base - 102], fill=(255, 232, 140), outline=TINTA, width=5)


def _reino_doce(im: Image.Image, noite: bool) -> None:
    d = ImageDraw.Draw(im, "RGBA")
    rnd = random.Random(11)
    _degrade(d, 0, Y_CHAO, [(255, 150, 196), (255, 196, 214), (255, 230, 204)])
    _brilho(im, 820, 230, 170, (255, 250, 220), 170)
    d = ImageDraw.Draw(im, "RGBA")
    d.ellipse([740, 150, 900, 310], fill=(255, 246, 214))
    for cx, cy, s_ in ((210, 210, 1.0), (560, 340, 0.75), (980, 520, 0.85), (320, 560, 0.6)):
        _nuvem(d, cx, cy, 240 * s_, (255, 236, 246), (240, 170, 206))
    for cx, cy, r, cor in ((120, 1040, 300, (164, 226, 200)), (560, 1000, 360, (200, 176, 242)),
                           (1000, 1050, 300, (255, 200, 126))):
        d.ellipse([cx - r - 6, cy - r * 0.8 - 6, cx + r + 6, cy + r * 0.8 + 6], fill=_escuro(cor, 0.8))
        d.ellipse([cx - r, cy - r * 0.8, cx + r, cy + r * 0.8], fill=cor)
        for _ in range(22):
            a, rr = rnd.uniform(math.pi * 1.05, math.pi * 1.95), rnd.uniform(0.25, 0.9)
            x, y = cx + math.cos(a) * r * rr, cy + math.sin(a) * r * 0.8 * rr
            d.ellipse([x - 5, y - 5, x + 5, y + 5], fill=(255, 255, 255, 170))
    d.rectangle([0, 1090, W, 1190], fill=(122, 70, 42))                          # o rio de chocolate
    for k in range(7):
        y = 1100 + k * 13
        for x in range((k * 157) % 300 - 300, W, 300):
            d.arc([x, y, x + 130, y + 20], 200, 340, fill=(170, 108, 68), width=5)
    d.line([(0, 1090), (W, 1090)], fill=(92, 50, 30), width=6)
    _cupcake_casa(d, 790, 1092)
    for x, ytop, r, c1, c2 in ((92, 700, 120, (255, 90, 150), (255, 240, 250)),
                               (330, 870, 80, (120, 200, 255), (255, 255, 255)),
                               (1000, 640, 130, (255, 170, 60), (255, 250, 230))):
        _pirulito_arvore(d, x, ytop, r, c1, c2)
    for x, alt in ((560, 220), (650, 190)):
        _bengala(d, x, 1180, alt)
    yc = Y_CHAO - 40                                                              # a cobertura (o chão)
    d.rectangle([0, yc + 20, W, H], fill=(255, 226, 236))
    for x in range(-40, W + 90, 90):
        d.ellipse([x - 64, yc - 26, x + 64, yc + 50], fill=(240, 170, 200))
        d.ellipse([x - 58, yc - 20, x + 58, yc + 44], fill=(255, 226, 236))
    cores = ((255, 90, 120), (90, 170, 255), (255, 210, 60), (120, 220, 140), (200, 120, 255))
    for _ in range(150):
        x, y = rnd.uniform(0, W), rnd.uniform(yc + 50, H)
        a = rnd.uniform(0, math.pi)
        d.line([(x, y), (x + 18 * math.cos(a), y + 18 * math.sin(a))], fill=rnd.choice(cores), width=7)


# ---------------------------------------------------------------- as ilhas flutuantes
def _ilha(d: ImageDraw.ImageDraw, rnd: random.Random, cx: float, cy: float, w: float, nevoa: float) -> None:
    """Uma ilha no céu: a grama em cima, a pedra pontuda embaixo, uma cachoeira e uma arvorezinha."""
    ceu = (200, 226, 250)
    pedra, risco = _mistura((140, 104, 76), ceu, nevoa), _mistura((106, 76, 54), ceu, nevoa)
    grama, grama_esc = _mistura((110, 196, 96), ceu, nevoa), _mistura((74, 150, 70), ceu, nevoa)
    pts = [(cx - w / 2, cy)]
    for k in range(1, 8):
        u = k / 8
        pts.append((cx - w / 2 + w * u * 0.5 + rnd.uniform(-8, 8), cy + w * 0.75 * math.sin(math.pi * u / 2) +
                    rnd.uniform(-10, 10)))
    pts.append((cx + w * 0.04, cy + w * 0.85))
    for k in range(7, 0, -1):
        u = k / 8
        pts.append((cx + w / 2 - w * u * 0.48 + rnd.uniform(-8, 8), cy + w * 0.75 * math.sin(math.pi * u / 2) +
                    rnd.uniform(-10, 10)))
    pts.append((cx + w / 2, cy))
    d.polygon(pts, fill=pedra, outline=risco)
    for k in range(3):
        y = cy + w * (0.14 + k * 0.17)
        larg = w * (0.42 - k * 0.11)
        d.line([(cx - larg, y), (cx - larg * 0.2, y + 10), (cx + larg * 0.4, y - 4), (cx + larg, y + 6)], fill=risco,
               width=5)
    for k in range(5):                                                          # as raízes penduradas
        x = cx - w * 0.3 + k * w * 0.15
        y0 = cy + w * 0.18 + abs(x - cx) * -0.3 + w * 0.1
        d.line([(x, y0), (x + 6, y0 + w * 0.14), (x - 4, y0 + w * 0.24)], fill=risco, width=3)
    d.ellipse([cx - w / 2 - 8, cy - w * 0.1, cx + w / 2 + 8, cy + w * 0.1], fill=grama_esc)
    d.ellipse([cx - w / 2, cy - w * 0.12, cx + w / 2, cy + w * 0.06], fill=grama)
    if w > 160:
        tx = cx - w * 0.18
        d.rectangle([tx - 7, cy - w * 0.3, tx + 7, cy - w * 0.04], fill=_mistura((120, 80, 50), ceu, nevoa))
        d.ellipse([tx - w * 0.13, cy - w * 0.48, tx + w * 0.13, cy - w * 0.22], fill=grama_esc)
        hx = cx + w * 0.16                                                       # a casinha
        d.rectangle([hx - w * 0.08, cy - w * 0.16, hx + w * 0.08, cy - w * 0.02], fill=_mistura((250, 240, 220), ceu,
                                                                                                    nevoa))
        d.polygon([(hx - w * 0.1, cy - w * 0.16), (hx, cy - w * 0.27), (hx + w * 0.1, cy - w * 0.16)],
                  fill=_mistura((220, 80, 70), ceu, nevoa))
    xq = cx + w * 0.42                                                           # a cachoeira
    for k in range(4):
        d.line([(xq + k * 4, cy - 2), (xq + k * 5, cy + w * 1.1)], fill=(230, 244, 255, int(190 - k * 30)), width=4)


def _ilhas_flutuantes(im: Image.Image, noite: bool) -> None:
    d = ImageDraw.Draw(im, "RGBA")
    rnd = random.Random(23)
    _degrade(d, 0, H, [(70, 140, 230), (140, 200, 248), (222, 240, 255)])
    _brilho(im, 880, 190, 230, (255, 248, 210), 190)
    d = ImageDraw.Draw(im, "RGBA")
    d.ellipse([800, 110, 960, 270], fill=(255, 250, 226))
    for cx, cy, w, nev in ((560, 260, 150, 0.6), (170, 380, 250, 0.45), (900, 560, 300, 0.35)):
        _ilha(d, rnd, cx, cy, w, nev)
    for x, y, s_ in ((380, 540, 1.0), (430, 575, 0.8), (700, 420, 0.7)):              # os passarinhos
        d.arc([x - 24 * s_, y - 12 * s_, x, y + 12 * s_], 200, 340, fill=(60, 80, 120), width=4)
        d.arc([x, y - 12 * s_, x + 24 * s_, y + 12 * s_], 200, 340, fill=(60, 80, 120), width=4)
    for fila in range(5):                                                           # o mar de nuvens lá embaixo
        y = 1470 + fila * 110
        for x in range(-140 + (fila % 2) * 130, W + 260, 260):
            _nuvem(d, x, y, 300, (255, 255, 255), (206, 224, 244))
    # a ilha grande, onde todo mundo está
    pedra = [(-40, Y_CHAO - 8), (W + 40, Y_CHAO - 8), (1010, 1430), (860, 1560), (640, 1690), (430, 1640),
             (240, 1540), (70, 1420)]
    d.polygon(pedra, fill=(146, 108, 78), outline=(110, 78, 56))
    for y0, larg in ((Y_CHAO + 70, 1.0), (Y_CHAO + 170, 0.8), (Y_CHAO + 270, 0.6)):
        d.line([(W * (0.5 - larg / 2), y0), (W * 0.4, y0 + 14), (W * 0.62, y0 - 6), (W * (0.5 + larg / 2), y0 + 8)],
               fill=(112, 80, 58), width=6)
    for k in range(9):
        x = 120 + k * 110
        d.line([(x, Y_CHAO + 30), (x + 8, Y_CHAO + 120), (x - 6, Y_CHAO + 190)], fill=(96, 68, 48), width=4)
    for k in range(5):
        d.line([(1046 + k * 5, Y_CHAO - 30), (1050 + k * 7, H)], fill=(225, 242, 255, 200 - k * 30), width=5)
    d.rectangle([0, Y_CHAO - 70, W, Y_CHAO - 6], fill=(90, 172, 80))
    for x in range(0, W + 40, 40):
        d.ellipse([x - 30, Y_CHAO - 100, x + 30, Y_CHAO - 40], fill=(112, 196, 96))
    for _ in range(26):
        x = rnd.uniform(20, W - 20)
        d.ellipse([x - 7, Y_CHAO - 66, x + 7, Y_CHAO - 52], fill=rnd.choice(((255, 240, 120), (255, 150, 190),
                                                                             (255, 255, 255))))


# ---------------------------------------------------------------- o castelo nas nuvens
def _torre(d: ImageDraw.ImageDraw, x0: float, x1: float, y_topo: float, base: float, telhado: tuple,
           ponta: float) -> None:
    parede, linha = (246, 240, 255), (120, 100, 170)
    d.rectangle([x0, y_topo, x1, base], fill=parede, outline=linha, width=6)
    d.polygon([(x0 - 14, y_topo), ((x0 + x1) / 2, y_topo - ponta), (x1 + 14, y_topo)], fill=telhado, outline=linha)
    d.line([((x0 + x1) / 2, y_topo - ponta), ((x0 + x1) / 2, y_topo - ponta - 50)], fill=linha, width=4)
    d.polygon([((x0 + x1) / 2, y_topo - ponta - 50), ((x0 + x1) / 2 + 44, y_topo - ponta - 38),
               ((x0 + x1) / 2, y_topo - ponta - 26)], fill=(255, 200, 60))
    cx = (x0 + x1) / 2
    for yy in range(int(y_topo + 50), int(base - 60), 110):
        d.rounded_rectangle([cx - 16, yy, cx + 16, yy + 46], radius=16, fill=(255, 226, 130), outline=linha, width=4)


def _castelo_nuvens(im: Image.Image, noite: bool) -> None:
    d = ImageDraw.Draw(im, "RGBA")
    rnd = random.Random(31)
    _degrade(d, 0, Y_CHAO, [(130, 118, 220), (226, 160, 214), (255, 214, 170)])
    raios = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dr = ImageDraw.Draw(raios)
    for k in range(14):
        a = -math.pi + k * math.pi / 13
        dr.polygon([(540, 520), (540 + 1500 * math.cos(a - 0.05), 520 + 1500 * math.sin(a - 0.05)),
                    (540 + 1500 * math.cos(a + 0.05), 520 + 1500 * math.sin(a + 0.05))], fill=(255, 250, 220, 40))
    im.alpha_composite(raios.filter(ImageFilter.GaussianBlur(10)))
    d = ImageDraw.Draw(im, "RGBA")
    for k, cor in enumerate(((240, 80, 90), (255, 160, 60), (255, 230, 80), (110, 210, 120), (90, 160, 240),
                             (150, 110, 220))):
        r = 640 - k * 26
        d.arc([540 - r, 1000 - r, 540 + r, 1000 + r], 180, 360, fill=cor + (170,), width=26)
    for cx, cy, s_ in ((140, 980, 1.3), (940, 960, 1.4), (540, 1050, 1.8)):
        _nuvem(d, cx, cy, 300 * s_, (255, 250, 255), (220, 206, 240))
    _torre(d, 175, 265, 640, 1010, (90, 120, 230), 170)
    _torre(d, 815, 905, 640, 1010, (90, 120, 230), 170)
    d.rectangle([265, 760, 815, 1010], fill=(246, 240, 255), outline=(120, 100, 170), width=6)
    for x in range(265, 815, 46):
        d.rectangle([x, 732, x + 26, 760], fill=(246, 240, 255), outline=(120, 100, 170), width=4)
    _torre(d, 470, 610, 470, 760, (240, 190, 70), 220)
    d.rounded_rectangle([490, 860, 590, 1010], radius=50, fill=(110, 80, 160), outline=(255, 200, 60), width=8)
    for cx, cy, s_ in ((260, 1080, 1.2), (820, 1080, 1.2)):
        _nuvem(d, cx, cy, 300 * s_, (255, 252, 255), (222, 210, 242))
    yc = Y_CHAO - 60                                                               # o chão de nuvem
    d.rectangle([0, yc + 40, W, H], fill=(246, 240, 255))
    for x in range(-60, W + 120, 120):
        d.ellipse([x - 80, yc - 30, x + 80, yc + 90], fill=(226, 214, 244))
        d.ellipse([x - 74, yc - 24, x + 74, yc + 84], fill=(252, 248, 255))
    d.polygon([(470, H), (610, H), (556, yc + 30), (524, yc + 30)], fill=(255, 214, 110, 200))
    for k in range(9):
        y = yc + 60 + k * 64
        larg = 30 + (y - yc) * 0.11
        d.line([(540 - larg, y), (540 + larg, y)], fill=(236, 180, 70, 200), width=3)
    for _ in range(40):
        _estrela4(d, rnd.uniform(0, W), rnd.uniform(60, 1250), rnd.uniform(5, 13), (255, 255, 240, 220))


# ---------------------------------------------------------------- a floresta encantada
def _cogumelo(im: Image.Image, d: ImageDraw.ImageDraw, x: float, base: float, r: float, cap: tuple, pinta: tuple,
              brilha: bool) -> None:
    if brilha:
        _brilho(im, x, base - r * 0.9, r * 1.3, cap, 110)
    d.polygon([(x - r * 0.22, base), (x - r * 0.16, base - r * 0.9), (x + r * 0.16, base - r * 0.9),
               (x + r * 0.22, base)], fill=(250, 236, 210), outline=TINTA)
    d.chord([x - r - 6, base - r * 1.75 - 6, x + r + 6, base - r * 0.55 + 6], 180, 360, fill=TINTA)
    d.chord([x - r, base - r * 1.75, x + r, base - r * 0.55], 180, 360, fill=cap)
    for dx, dy, rr in ((-0.5, -1.25, 0.14), (0.05, -1.45, 0.17), (0.5, -1.2, 0.12), (-0.15, -1.05, 0.1)):
        d.ellipse([x + dx * r - rr * r, base + dy * r - rr * r, x + dx * r + rr * r, base + dy * r + rr * r],
                  fill=pinta)


def _floresta_encantada(im: Image.Image, noite: bool) -> None:
    d = ImageDraw.Draw(im, "RGBA")
    rnd = random.Random(41)
    _degrade(d, 0, Y_CHAO, [(14, 26, 58), (26, 62, 92), (46, 100, 102)])
    _estrelas(d, rnd, 50, 0, 600)
    luz = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dl = ImageDraw.Draw(luz)
    for x0 in (180, 470, 760):
        dl.polygon([(x0, 0), (x0 + 120, 0), (x0 + 330, Y_CHAO), (x0 + 120, Y_CHAO)], fill=(180, 255, 240, 34))
    im.alpha_composite(luz.filter(ImageFilter.GaussianBlur(24)))
    d = ImageDraw.Draw(im, "RGBA")
    for camada, (cor, n, h0) in enumerate((((30, 64, 92), 8, 860), ((22, 48, 74), 7, 960))):
        for k in range(n):
            x = (k + 0.5) * W / n + rnd.uniform(-40, 40)
            alt = h0 - rnd.uniform(0, 220)
            d.rectangle([x - 16, Y_CHAO - alt * 0.6, x + 16, Y_CHAO], fill=cor)
            for _ in range(4):
                rr = rnd.uniform(80, 130)
                d.ellipse([x - rr + rnd.uniform(-60, 60), Y_CHAO - alt - rr * 0.6 + rnd.uniform(-60, 60),
                           x + rr + rnd.uniform(-60, 60), Y_CHAO - alt + rr * 0.6 + rnd.uniform(-60, 60)], fill=cor)
    for x, lado in ((30, 1), (1050, -1)):                                          # as árvores retorcidas
        tronco = [(x - 60, Y_CHAO), (x - 30, 900), (x - 70, 600), (x - 10, 300), (x + 20, 0), (x + 90, 0),
                  (x + 70, 320), (x + 110, 620), (x + 60, 900), (x + 80, Y_CHAO)]
        tronco = [(x + (px - x) * lado, py) for px, py in tronco]
        d.polygon(tronco, fill=(70, 46, 74), outline=TINTA)
        for y0 in (520, 760):
            d.arc([x + lado * 20 - 90, y0 - 60, x + lado * 20 + 90, y0 + 60], 0, 300, fill=(54, 34, 60), width=10)
    for cx, cy, r, cor in ((80, 180, 170, (110, 60, 140)), (1000, 140, 190, (60, 110, 130)),
                           (200, 60, 150, (80, 50, 120))):
        d.ellipse([cx - r, cy - r * 0.7, cx + r, cy + r * 0.7], fill=cor)
    _cogumelo(im, d, 220, Y_CHAO - 6, 150, (220, 60, 90), (255, 240, 240), True)
    d = ImageDraw.Draw(im, "RGBA")
    _cogumelo(im, d, 930, Y_CHAO - 14, 185, (150, 80, 220), (150, 255, 230), True)
    d = ImageDraw.Draw(im, "RGBA")
    _cogumelo(im, d, 640, Y_CHAO - 24, 66, (255, 140, 60), (255, 250, 220), False)
    _cogumelo(im, d, 430, Y_CHAO - 16, 52, (90, 200, 240), (240, 255, 255), False)
    d.rectangle([0, Y_CHAO - 50, W, H], fill=(36, 82, 64))                           # o musgo
    for _ in range(90):
        x, y, r = rnd.uniform(0, W), rnd.uniform(Y_CHAO - 40, H), rnd.uniform(8, 30)
        d.ellipse([x - r, y - r * 0.4, x + r, y + r * 0.4], fill=(46, 104, 78))
    d.polygon([(380, H), (700, H), (590, Y_CHAO - 40), (500, Y_CHAO - 40)], fill=(82, 120, 94))
    for _ in range(14):                                                             # as flores que brilham
        x, y = rnd.uniform(40, W - 40), rnd.uniform(Y_CHAO - 30, Y_CHAO + 260)
        cor = rnd.choice(((120, 255, 230), (255, 160, 230), (255, 240, 140)))
        _brilho(im, x, y, 26, cor, 120)
        d = ImageDraw.Draw(im, "RGBA")
        d.ellipse([x - 8, y - 8, x + 8, y + 8], fill=cor)
    for _ in range(36):                                                             # os vaga-lumes
        x, y = rnd.uniform(0, W), rnd.uniform(500, Y_CHAO - 60)
        _brilho(im, x, y, 16, (255, 240, 140), 150)
        d = ImageDraw.Draw(im, "RGBA")
        d.ellipse([x - 4, y - 4, x + 4, y + 4], fill=(255, 250, 200))


# ---------------------------------------------------------------- o mundo dos sonhos
def _mundo_sonhos(im: Image.Image, noite: bool) -> None:
    d = ImageDraw.Draw(im, "RGBA")
    rnd = random.Random(53)
    hor = 900
    _degrade(d, 0, hor, [(36, 32, 104), (122, 82, 172), (250, 162, 150)])
    _estrelas(d, rnd, 60, 0, 500)
    _brilho(im, 800, 300, 210, (255, 244, 200), 120)
    d = ImageDraw.Draw(im, "RGBA")
    d.ellipse([650, 150, 950, 450], fill=(255, 244, 206))
    for cx, cy, r in ((730, 250, 30), (850, 330, 22), (790, 390, 16)):
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(236, 220, 180))
    d.ellipse([130, 170, 230, 270], fill=(150, 220, 200), outline=(80, 140, 130), width=4)
    d.arc([80, 196, 280, 244], 160, 380, fill=(255, 220, 150), width=8)
    for cx, cy, r in ((260, 520, 60), (560, 640, 44)):                              # as nuvens em espiral
        pts = [(cx + (4 + k / 59 * r) * math.cos(k / 59 * 4.5 * math.pi), cy + (4 + k / 59 * r) * 0.55 *
                math.sin(k / 59 * 4.5 * math.pi)) for k in range(60)]
        d.line(pts, fill=(255, 220, 236, 200), width=10, joint="curve")
    _brilho(im, 540, hor, 260, (255, 200, 170), 110)
    d = ImageDraw.Draw(im, "RGBA")
    claro, escuro = (250, 238, 228), (70, 46, 100)                                  # o chão de xadrez
    linhas = 12
    for i in range(linhas):
        y0 = hor + (H - hor) * (i / linhas) ** 1.7
        y1 = hor + (H - hor) * ((i + 1) / linhas) ** 1.7
        for j in range(-14, 15):
            def xp(y: float, jj: float) -> float:
                return 540 + jj * 6 + jj * (y - hor) * 0.36
            q = [(xp(y0, j), y0), (xp(y0, j + 1), y0), (xp(y1, j + 1), y1), (xp(y1, j), y1)]
            d.polygon(q, fill=claro if (i + j) % 2 else escuro)
    # a porta flutuando, com luz saindo
    _brilho(im, 230, 690, 150, (255, 236, 150), 140)
    d = ImageDraw.Draw(im, "RGBA")
    d.rectangle([156, 540, 304, 840], fill=(255, 240, 170), outline=(90, 60, 120), width=10)
    d.polygon([(156, 540), (96, 570), (96, 820), (156, 840)], fill=(160, 100, 70), outline=TINTA)
    d.ellipse([108, 690, 122, 704], fill=(255, 210, 80))
    d.ellipse([170, 1060, 290, 1090], fill=(40, 20, 60, 90))
    # a escada para lugar nenhum
    for k in range(6):
        x0, y0 = 720 + k * 52, 860 - k * 64
        d.rectangle([x0, y0, x0 + 70, y0 + 30], fill=(250, 226, 200), outline=(110, 70, 120), width=5)
        d.rectangle([x0, y0 + 30, x0 + 70, y0 + 58], fill=(214, 180, 170), outline=(110, 70, 120), width=5)
    d.ellipse([740, 1140, 1000, 1180], fill=(40, 20, 60, 80))
    # o cubo flutuando com o relógio derretido
    cx, cy, a = 900, 1010, 70
    d.polygon([(cx - a, cy - a * 0.5), (cx, cy - a), (cx + a, cy - a * 0.5), (cx, cy)], fill=(160, 220, 255),
              outline=TINTA)
    d.polygon([(cx - a, cy - a * 0.5), (cx, cy), (cx, cy + a), (cx - a, cy + a * 0.5)], fill=(110, 170, 230),
              outline=TINTA)
    d.polygon([(cx + a, cy - a * 0.5), (cx, cy), (cx, cy + a), (cx + a, cy + a * 0.5)], fill=(80, 130, 200),
              outline=TINTA)
    relogio = [(cx - 60, cy - 66), (cx + 30, cy - 96), (cx + 40, cy - 40), (cx - 6, cy + 4), (cx - 20, cy + 70),
               (cx - 34, cy + 40), (cx - 58, cy - 10)]
    d.polygon(relogio, fill=(255, 250, 236), outline=TINTA)
    d.line([(cx - 14, cy - 40), (cx - 10, cy - 66)], fill=TINTA, width=5)
    d.line([(cx - 14, cy - 40), (cx + 10, cy - 30)], fill=TINTA, width=5)
    for k in range(8):
        a_ = k * math.pi / 4
        d.ellipse([cx - 14 + 34 * math.cos(a_) - 3, cy - 40 + 26 * math.sin(a_) - 3,
                   cx - 14 + 34 * math.cos(a_) + 3, cy - 40 + 26 * math.sin(a_) + 3], fill=TINTA)
    _icone(im, "peixe", 220, 470, 520)                                              # o peixe nadando no céu
    d = ImageDraw.Draw(im, "RGBA")
    for x, y in ((420, 330), (510, 300), (380, 260)):
        d.ellipse([x - 9, y - 9, x + 9, y + 9], outline=(220, 240, 255), width=3)


# ---------------------------------------------------------------- o planeta alienígena
def _cristais(im: Image.Image, x: float, base: float, s_: float, cor: tuple, rnd: random.Random) -> None:
    _brilho(im, x, base - 160 * s_, 170 * s_, cor, 90)
    d = ImageDraw.Draw(im, "RGBA")
    for k in range(5):
        dx = (k - 2) * 46 * s_ + rnd.uniform(-10, 10)
        alt = (260 - abs(k - 2) * 60) * s_ * rnd.uniform(0.85, 1.1)
        lg = 34 * s_
        incl = (k - 2) * 16 * s_
        topo = (x + dx + incl, base - alt)
        esq, dir_ = (x + dx - lg, base), (x + dx + lg, base)
        meio = (x + dx + incl * 0.5, base - alt * 0.8)
        d.polygon([esq, (x + dx - lg * 0.8 + incl * 0.6, base - alt * 0.8), topo, meio], fill=_mistura(cor,
                                                                                                    (255, 255, 255), 0.35))
        d.polygon([meio, topo, (x + dx + lg * 0.8 + incl * 0.6, base - alt * 0.8), dir_], fill=_escuro(cor, 0.78))
        d.polygon([esq, meio, dir_], fill=cor)
        d.line([esq, (x + dx - lg * 0.8 + incl * 0.6, base - alt * 0.8), topo,
                (x + dx + lg * 0.8 + incl * 0.6, base - alt * 0.8), dir_], fill=_escuro(cor, 0.5), width=4)


def _planeta_alien(im: Image.Image, noite: bool) -> None:
    d = ImageDraw.Draw(im, "RGBA")
    rnd = random.Random(61)
    _degrade(d, 0, Y_CHAO, [(16, 8, 46), (78, 26, 118), (194, 70, 150)])
    _estrelas(d, rnd, 120, 0, 900)
    _brilho(im, 300, 520, 260, (170, 80, 220), 80)
    d = ImageDraw.Draw(im, "RGBA")
    cx, cy, r = 760, 470, 220                                                       # o planeta com anel
    d.arc([cx - 360, cy - 70, cx + 360, cy + 70], 180, 360, fill=(255, 210, 150), width=18)
    plan = Image.new("RGBA", (2 * r + 4, 2 * r + 4), (0, 0, 0, 0))
    dp = ImageDraw.Draw(plan)
    dp.ellipse([2, 2, 2 * r + 2, 2 * r + 2], fill=(236, 140, 90))
    faixas = Image.new("RGBA", plan.size, (0, 0, 0, 0))
    df = ImageDraw.Draw(faixas)
    for k, cor in enumerate(((210, 110, 70), (250, 180, 120), (190, 90, 60), (246, 166, 110))):
        y = 60 + k * 90
        df.rectangle([0, y, plan.width, y + 40], fill=cor)
    mascara = Image.new("L", plan.size, 0)
    ImageDraw.Draw(mascara).ellipse([2, 2, 2 * r + 2, 2 * r + 2], fill=255)
    plan.paste(faixas, (0, 0), mascara)
    ImageDraw.Draw(plan).ellipse([2, 2, 2 * r + 2, 2 * r + 2], outline=(120, 50, 60), width=6)
    _compor(im, plan, cx - r - 2, cy - r - 2)
    d = ImageDraw.Draw(im, "RGBA")
    d.arc([cx - 360, cy - 70, cx + 360, cy + 70], 0, 180, fill=(255, 220, 170), width=18)
    for x, y, rr, cor in ((160, 220, 46, (120, 230, 240)), (310, 150, 24, (255, 170, 220))):
        d.ellipse([x - rr, y - rr, x + rr, y + rr], fill=cor, outline=_escuro(cor, 0.6), width=4)
    for camada, (cor, y0) in enumerate((((76, 30, 100), 1000), ((104, 44, 120), 1080))):   # as montanhas
        pts = [(0, Y_CHAO)]
        x = 0
        while x < W:
            x += rnd.uniform(70, 150)
            pts.append((x, y0 - rnd.uniform(60, 240)))
            x += rnd.uniform(40, 90)
            pts.append((x, y0 + rnd.uniform(-20, 40)))
        pts.append((W, Y_CHAO))
        d.polygon(pts, fill=cor)
    d.rectangle([0, Y_CHAO - 70, W, H], fill=(56, 150, 146))                         # o chão
    for _ in range(14):
        x, y, rr = rnd.uniform(0, W), rnd.uniform(Y_CHAO, H - 40), rnd.uniform(30, 90)
        d.ellipse([x - rr, y - rr * 0.32, x + rr, y + rr * 0.32], fill=(40, 120, 118), outline=(90, 190, 180), width=4)
    for _ in range(40):
        x, y, rr = rnd.uniform(0, W), rnd.uniform(Y_CHAO - 50, H), rnd.uniform(4, 12)
        d.ellipse([x - rr, y - rr * 0.6, x + rr, y + rr * 0.6], fill=(36, 110, 108))
    _cristais(im, 150, Y_CHAO - 20, 0.9, (120, 236, 255), rnd)
    _cristais(im, 960, Y_CHAO - 30, 1.05, (255, 120, 220), rnd)
    d = ImageDraw.Draw(im, "RGBA")
    for x, alt in ((360, 300), (420, 220), (700, 260)):                             # as plantas que brilham
        pts = [(x + 30 * math.sin(v / alt * 3), Y_CHAO - 40 - v) for v in range(0, alt, 10)]
        d.line(pts, fill=(60, 180, 120), width=10, joint="curve")
        bx, by = pts[-1]
        _brilho(im, bx, by, 40, (220, 255, 120), 160)
        d = ImageDraw.Draw(im, "RGBA")
        d.ellipse([bx - 18, by - 18, bx + 18, by + 18], fill=(230, 255, 150), outline=(80, 150, 80), width=4)


# ---------------------------------------------------------------- a cidade dos brinquedos
def _bloco(d: ImageDraw.ImageDraw, x: float, y: float, a: float, cor: tuple, k: int) -> None:
    """Um bloco de brinquedo de frente, com a tampa e o lado (e um desenho na frente)."""
    p = a * 0.22
    d.polygon([(x, y), (x + p, y - p), (x + a + p, y - p), (x + a, y)], fill=_mistura(cor, (255, 255, 255), 0.35),
              outline=TINTA)
    d.polygon([(x + a, y), (x + a + p, y - p), (x + a + p, y + a - p), (x + a, y + a)], fill=_escuro(cor, 0.72),
              outline=TINTA)
    d.rectangle([x, y, x + a, y + a], fill=cor, outline=TINTA, width=5)
    m, cx, cy = a * 0.22, x + a / 2, y + a / 2
    claro = (255, 252, 240)
    if k % 3 == 0:
        d.ellipse([cx - a / 2 + m, cy - a / 2 + m, cx + a / 2 - m, cy + a / 2 - m], fill=claro)
    elif k % 3 == 1:
        d.polygon([(cx, y + m), (x + a - m, y + a - m), (x + m, y + a - m)], fill=claro)
    else:
        pts = [(cx + (a / 2 - m) * (1 if i % 2 == 0 else 0.45) * math.cos(-math.pi / 2 + i * math.pi / 5),
                cy + (a / 2 - m) * (1 if i % 2 == 0 else 0.45) * math.sin(-math.pi / 2 + i * math.pi / 5))
               for i in range(10)]
        d.polygon(pts, fill=claro)


def _cidade_brinquedos(im: Image.Image, noite: bool) -> None:
    d = ImageDraw.Draw(im, "RGBA")
    rnd = random.Random(71)
    _degrade(d, 0, Y_CHAO, [(90, 170, 245), (160, 214, 252), (226, 244, 255)])
    for cx, cy, s_ in ((200, 220, 0.9), (760, 160, 1.1), (520, 420, 0.7)):
        _nuvem(d, cx, cy, 240 * s_, (255, 255, 255), (200, 222, 244))
    cores = ((235, 70, 70), (60, 130, 235), (255, 200, 50), (80, 190, 100), (200, 110, 230))
    for x, n, a in ((330, 5, 120), (470, 7, 110), (610, 4, 130), (760, 6, 112), (880, 3, 120)):   # as torres
        for k in range(n):
            _bloco(d, x - a / 2, 1150 - (k + 1) * a, a, cores[(x // 10 + k) % len(cores)], x // 10 + k)
    for x, y in ((470 + 60, 1150 - 7 * 110 - 40), (760 + 50, 1150 - 6 * 112 - 40)):      # os balões amarrados
        for k, dx in enumerate((-50, 0, 50)):
            d.line([(x, y + 40), (x + dx, y - 120 - k * 20)], fill=(90, 90, 110), width=3)
            _icone(im, "balao", 110, x + dx, y - 90 - k * 20, 3 + k)
            d = ImageDraw.Draw(im, "RGBA")
    _icone(im, "ursinho", 400, 140, 1160)                                              # o ursão sentado
    d = ImageDraw.Draw(im, "RGBA")
    for y in (1176, 1200):                                                           # os trilhos de madeira
        d.rectangle([0, y, W, y + 10], fill=(190, 140, 90), outline=TINTA, width=3)
    for x in range(0, W, 46):
        d.rectangle([x, 1170, x + 22, 1216], fill=(220, 170, 110), outline=TINTA, width=3)
    _icone(im, "trem", 300, 900, 1206)
    d = ImageDraw.Draw(im, "RGBA")
    x0 = 620                                                                          # o pião
    d.polygon([(x0 - 70, 1060), (x0 + 70, 1060), (x0, 1170)], fill=(255, 120, 160), outline=TINTA)
    d.ellipse([x0 - 72, 1030, x0 + 72, 1090], fill=(255, 210, 90), outline=TINTA, width=5)
    d.rectangle([x0 - 8, 990, x0 + 8, 1040], fill=(140, 90, 60), outline=TINTA, width=3)
    lado = 180                                                                        # o tapete de quebra-cabeça
    cores_t = ((255, 150, 150), (150, 200, 255), (255, 230, 130), (160, 230, 170))
    for i, y in enumerate(range(Y_CHAO - 50, H, lado)):
        for j, x in enumerate(range(-60, W, lado)):
            cor = cores_t[(i + j) % 4]
            d.rectangle([x, y, x + lado, y + lado], fill=cor, outline=_escuro(cor, 0.82), width=4)
            d.ellipse([x + lado - 24, y + lado / 2 - 24, x + lado + 24, y + lado / 2 + 24], fill=cor)
    for _ in range(10):
        x, y = rnd.uniform(0, W), rnd.uniform(60, 600)
        _estrela4(d, x, y, rnd.uniform(6, 12), (255, 255, 255, 200))


# ---------------------------------------------------------------- o mundo em miniatura
def _folha_grama(d: ImageDraw.ImageDraw, x: float, alt: float, larg: float, curva: float, cor: tuple) -> None:
    esq, dir_ = [], []
    for k in range(13):
        u = k / 12
        cx = x + curva * u * u
        w = larg * (1 - u) ** 0.9 / 2
        y = Y_CHAO + 40 - alt * u
        esq.append((cx - w, y))
        dir_.append((cx + w, y))
    d.polygon(esq + dir_[::-1], fill=cor, outline=_escuro(cor, 0.7))
    d.line([(x, Y_CHAO + 40), (x + curva * 0.5, Y_CHAO + 40 - alt * 0.7)], fill=_mistura(cor, (255, 255, 255), 0.25),
           width=3)


def _mundo_miniatura(im: Image.Image, noite: bool) -> None:
    d = ImageDraw.Draw(im, "RGBA")
    rnd = random.Random(83)
    _degrade(d, 0, H, [(170, 220, 204), (204, 236, 190), (236, 246, 200)])
    bokeh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    db = ImageDraw.Draw(bokeh)
    for _ in range(22):
        x, y, r = rnd.uniform(0, W), rnd.uniform(0, 1100), rnd.uniform(30, 90)
        db.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 230, rnd.randint(40, 90)))
    for _ in range(9):                                                              # a grama lá de trás, desfocada
        x = rnd.uniform(0, W)
        alt, larg = rnd.uniform(900, 1500), rnd.uniform(60, 110)
        pts = [(x - larg / 2, Y_CHAO + 40), (x + rnd.uniform(-160, 160), Y_CHAO + 40 - alt), (x + larg / 2, Y_CHAO + 40)]
        db.polygon(pts, fill=(120, 190, 140, 170))
    im.alpha_composite(bokeh.filter(ImageFilter.GaussianBlur(10)))
    d = ImageDraw.Draw(im, "RGBA")
    xh, yh = 880, 260                                                                # a margarida gigante
    d.line([(xh + 20, Y_CHAO + 40), (xh + 6, yh + 60), (xh, yh)], fill=(80, 150, 70), width=34, joint="curve")
    d.ellipse([xh + 6, 700, xh + 200, 780], fill=(100, 176, 86), outline=(60, 120, 60), width=5)
    for k in range(14):
        a = k * 2 * math.pi / 14
        px, py = xh + 120 * math.cos(a), yh + 120 * math.sin(a)
        pet = [(xh + 40 * math.cos(a + s_ * 0.35), yh + 40 * math.sin(a + s_ * 0.35)) for s_ in (-1, 1)]
        d.polygon([pet[0], (px + 30 * math.cos(a - 1.2), py + 30 * math.sin(a - 1.2)),
                   (px + 22 * math.cos(a), py + 22 * math.sin(a)),
                   (px + 30 * math.cos(a + 1.2), py + 30 * math.sin(a + 1.2)), pet[1]], fill=(255, 255, 250),
                  outline=(210, 210, 220))
    d.ellipse([xh - 62, yh - 62, xh + 62, yh + 62], fill=(255, 200, 40), outline=(210, 150, 30), width=6)
    for _ in range(40):
        a, r = rnd.uniform(0, 2 * math.pi), rnd.uniform(0, 52)
        d.ellipse([xh + r * math.cos(a) - 4, yh + r * math.sin(a) - 4, xh + r * math.cos(a) + 4,
                   yh + r * math.sin(a) + 4], fill=(220, 150, 30))
    folha = [(40, 820), (180, 700), (360, 760), (420, 860), (250, 900), (60, 880)]    # a joaninha na folha
    d.polygon(folha, fill=(110, 190, 90), outline=(60, 120, 60))
    d.line([(60, 860), (400, 820)], fill=(70, 140, 70), width=5)
    jx, jy = 250, 790
    d.ellipse([jx - 70, jy - 50, jx + 70, jy + 50], fill=(220, 40, 40), outline=TINTA, width=6)
    d.line([(jx, jy - 50), (jx, jy + 50)], fill=TINTA, width=5)
    for dx, dy in ((-34, -14), (36, -10), (-24, 24), (28, 26)):
        d.ellipse([jx + dx - 13, jy + dy - 13, jx + dx + 13, jy + dy + 13], fill=TINTA)
    d.ellipse([jx + 50, jy - 36, jx + 104, jy + 16], fill=TINTA)
    for ex in (66, 88):
        d.ellipse([jx + ex - 7, jy - 26, jx + ex + 7, jy - 12], fill=(255, 255, 255))
    for x, y, r in ((560, 380, 46), (150, 300, 34), (700, 600, 28), (420, 520, 22)):    # as gotas de orvalho
        d.ellipse([x - r, y - r, x + r, y + r], fill=(200, 240, 255, 150), outline=(120, 190, 220), width=4)
        d.ellipse([x - r * 0.5, y - r * 0.6, x - r * 0.1, y - r * 0.2], fill=(255, 255, 255, 220))
    for x, alt, larg, curva, cor in ((-10, 1500, 120, 160, (70, 150, 70)), (70, 1100, 90, -120, (90, 170, 80)),
                                     (1010, 1400, 120, -180, (70, 150, 70)), (1090, 1000, 100, -60, (96, 176, 84))):
        _folha_grama(d, x, alt, larg, curva, cor)
    d.rectangle([0, Y_CHAO + 20, W, H], fill=(124, 88, 62))                           # a terra
    for _ in range(26):
        x, y, r = rnd.uniform(0, W), rnd.uniform(Y_CHAO + 120, H), rnd.uniform(26, 70)
        cor = rnd.choice(((150, 150, 156), (170, 130, 96), (120, 116, 120)))
        d.ellipse([x - r, y - r * 0.7, x + r, y + r * 0.7], fill=cor, outline=_escuro(cor, 0.7), width=4)
        d.ellipse([x - r * 0.5, y - r * 0.5, x - r * 0.1, y - r * 0.25], fill=(255, 255, 255, 90))
    folha_chao = [(-60, Y_CHAO - 10)]                                                 # a folha onde todos pisam
    for k in range(1, 20):
        u = k / 20
        folha_chao.append((-60 + (W + 120) * u, Y_CHAO - 30 - 50 * math.sin(math.pi * u)))
    folha_chao += [(W + 60, Y_CHAO - 10)]
    for k in range(19, 0, -1):
        u = k / 20
        folha_chao.append((-60 + (W + 120) * u, Y_CHAO + 40 + 120 * math.sin(math.pi * u)))
    d.polygon(folha_chao, fill=(150, 200, 90), outline=(90, 140, 60))
    d.line([(-40, Y_CHAO + 10), (W + 40, Y_CHAO + 10)], fill=(110, 160, 70), width=8)
    for k in range(1, 9):
        x = k * W / 9
        d.line([(x, Y_CHAO + 10), (x + 60, Y_CHAO - 50)], fill=(120, 170, 76), width=4)
        d.line([(x, Y_CHAO + 10), (x + 60, Y_CHAO + 90)], fill=(120, 170, 76), width=4)


# ---------------------------------------------------------------- a biblioteca infinita
def _biblioteca_infinita(im: Image.Image, noite: bool) -> None:
    d = ImageDraw.Draw(im, "RGBA")
    rnd = random.Random(97)
    vx, vy = 540, 720
    _degrade(d, 0, H, [(40, 22, 30), (82, 46, 40), (56, 32, 30)])
    _brilho(im, vx, vy, 230, (255, 210, 140), 170)
    d = ImageDraw.Draw(im, "RGBA")
    d.rounded_rectangle([vx - 70, vy - 160, vx + 70, vy + 120], radius=70, fill=(255, 226, 160))

    def perto(lado: int, y: float, u: float) -> tuple[float, float]:
        """O ponto da parede: u=0 perto (na borda da tela), u=1 longe (no fundo)."""
        x0 = 0 if lado < 0 else W
        k = u ** 0.7
        return x0 + (vx + lado * 90 - x0) * k, y + (vy - y) * k
    cores = ((170, 50, 50), (50, 100, 170), (60, 140, 80), (200, 150, 50), (120, 60, 140), (200, 100, 60))
    for lado in (-1, 1):
        d.polygon([perto(lado, -200, 0), perto(lado, -200, 1), perto(lado, Y_CHAO + 40, 1),
                   perto(lado, Y_CHAO + 40, 0)], fill=(96, 58, 40))
        prateleiras = [y for y in range(-160, Y_CHAO, 150)]
        for y_a, y_b in zip(prateleiras, prateleiras[1:]):
            for k in range(34):
                u0, u1 = k / 34, (k + 0.82) / 34
                a0, b0 = perto(lado, y_a + 16, u0), perto(lado, y_b - 6, u0)
                a1, b1 = perto(lado, y_a + 16 + rnd.uniform(0, 30) * (1 - u0), u1), perto(lado, y_b - 6, u1)
                d.polygon([a0, a1, b1, b0], fill=rnd.choice(cores))
            for y_ in (y_b,):
                d.polygon([perto(lado, y_ - 6, 0), perto(lado, y_ - 6, 1), perto(lado, y_ + 14, 1),
                           perto(lado, y_ + 14, 0)], fill=(140, 92, 56))
    d.polygon([(0, -10), (W, -10), (vx + 90, vy - 160), (vx - 90, vy - 160)], fill=(46, 26, 26))
    for k in range(6):                                                              # os arcos do teto
        u = (k + 1) / 7
        y = vy - 160 + (0 - (vy - 160)) * (1 - u) ** 1.3
        larg = 90 + (540 - 90) * (1 - u) ** 1.3
        d.arc([vx - larg, y - larg * 0.3, vx + larg, y + larg * 0.3], 180, 360, fill=(120, 80, 60), width=8)
    d.polygon([(0, Y_CHAO + 40), (W, Y_CHAO + 40), (W, H), (0, H)], fill=(120, 74, 44))
    for j in range(-10, 11):
        d.line([(vx + j * 9, vy + 120), (vx + j * 160, H)], fill=(96, 58, 34), width=4)
    d.polygon([(vx - 30, vy + 120), (vx + 30, vy + 120), (vx + 260, H), (vx - 260, H)], fill=(170, 40, 50))
    d.line([(vx - 30, vy + 120), (vx - 260, H)], fill=(230, 190, 80), width=6)
    d.line([(vx + 30, vy + 120), (vx + 260, H)], fill=(230, 190, 80), width=6)
    for x, y in ((300, 220), (780, 190), (540, 120)):                               # os lustres
        d.line([(x, 0), (x, y)], fill=(60, 40, 30), width=4)
        _brilho(im, x, y + 20, 70, (255, 220, 150), 160)
        d = ImageDraw.Draw(im, "RGBA")
        d.ellipse([x - 22, y, x + 22, y + 44], fill=(255, 236, 170), outline=(120, 80, 40), width=4)
    for x, y, s_, cor in ((250, 520, 1.0, (60, 110, 190)), (800, 430, 1.15, (190, 60, 70)),     # os livros voando
                          (620, 610, 0.6, (60, 150, 90)), (150, 860, 0.8, (200, 150, 50)),
                          (930, 800, 0.85, (130, 70, 160))):
        a = 60 * s_
        d.polygon([(x, y), (x - a, y - a * 0.5), (x - a * 1.05, y + a * 0.15), (x, y + a * 0.55)], fill=cor,
                  outline=TINTA)
        d.polygon([(x, y), (x + a, y - a * 0.5), (x + a * 1.05, y + a * 0.15), (x, y + a * 0.55)],
                  fill=_escuro(cor, 0.85), outline=TINTA)
        d.polygon([(x, y + 6), (x - a * 0.85, y - a * 0.35), (x - a * 0.9, y + a * 0.05), (x, y + a * 0.45)],
                  fill=(255, 250, 236))
        d.polygon([(x, y + 6), (x + a * 0.85, y - a * 0.35), (x + a * 0.9, y + a * 0.05), (x, y + a * 0.45)],
                  fill=(246, 240, 222))
        for k in range(3):
            d.line([(x - a * 1.3 - k * 10, y - a * 0.2 + k * 14), (x - a * 1.6 - k * 10, y - a * 0.25 + k * 14)],
                   fill=(255, 240, 200, 160), width=3)
    for _ in range(70):                                                             # a poeira brilhando
        x, y, r = rnd.uniform(0, W), rnd.uniform(100, Y_CHAO), rnd.uniform(1.5, 4)
        d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 240, 200, rnd.randint(90, 200)))


# ---------------------------------------------------------------- o reino de gelo
def _reino_gelo(im: Image.Image, noite: bool) -> None:
    d = ImageDraw.Draw(im, "RGBA")
    rnd = random.Random(101)
    _degrade(d, 0, Y_CHAO, [(8, 14, 46), (18, 46, 96), (62, 122, 172)])
    _estrelas(d, rnd, 110, 0, 800)
    aurora = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    da = ImageDraw.Draw(aurora)
    for base, amp, fase, cor in ((260, 70, 0.0, (90, 255, 170)), (380, 60, 1.7, (80, 210, 255)),
                                 (200, 50, 3.1, (200, 120, 255))):
        for x in range(0, W, 5):
            y = base + amp * math.sin(x / 170 + fase)
            for k in range(6):
                da.line([(x, y + k * 26), (x, y + k * 26 + 26)], fill=cor + (int(120 * (1 - k / 6)),), width=6)
    im.alpha_composite(aurora.filter(ImageFilter.GaussianBlur(16)))
    d = ImageDraw.Draw(im, "RGBA")
    for x, alt in ((120, 420), (360, 320), (720, 360), (980, 460)):                 # as montanhas de gelo
        d.polygon([(x - 260, 1150), (x, 1150 - alt), (x + 260, 1150)], fill=(200, 226, 246))
        d.polygon([(x, 1150 - alt), (x + 260, 1150), (x + 30, 1150)], fill=(150, 188, 222))
    claro, medio, linha = (214, 246, 255), (150, 212, 242), (40, 90, 140)
    for cx, w, alt in ((200, 70, 260), (880, 70, 260), (300, 92, 400), (780, 92, 400), (410, 104, 520),
                       (670, 104, 520), (540, 140, 700)):
        base = 1120
        topo = base - alt
        d.polygon([(cx - w / 2, base), (cx - w / 2, topo + w * 0.6), (cx, topo), (cx, base)], fill=claro)
        d.polygon([(cx + w / 2, base), (cx + w / 2, topo + w * 0.6), (cx, topo), (cx, base)], fill=medio)
        d.line([(cx - w / 2, base), (cx - w / 2, topo + w * 0.6), (cx, topo), (cx + w / 2, topo + w * 0.6),
                (cx + w / 2, base)], fill=linha, width=5)
        for yy in range(int(topo + w * 0.9), int(base - 40), 90):
            d.rounded_rectangle([cx - w * 0.16, yy, cx + w * 0.16, yy + 44], radius=int(w * 0.16),
                                fill=(200, 255, 255, 220), outline=linha, width=3)
    _brilho(im, 540, 1050, 110, (190, 255, 255), 150)
    d = ImageDraw.Draw(im, "RGBA")
    d.rectangle([250, 1000, 830, 1130], fill=claro, outline=linha, width=5)
    d.rounded_rectangle([490, 1010, 590, 1130], radius=50, fill=(120, 220, 255), outline=linha, width=5)
    d.rectangle([0, 1130, W, 1215], fill=(130, 190, 230))                            # o lago congelado
    for _ in range(12):
        x, y = rnd.uniform(0, W), rnd.uniform(1140, 1200)
        d.line([(x, y), (x + rnd.uniform(60, 160), y)], fill=(230, 250, 255, 180), width=3)
    yc = Y_CHAO - 50                                                                 # a neve
    d.rectangle([0, yc + 30, W, H], fill=(236, 246, 255))
    for x in range(-60, W + 140, 140):
        d.ellipse([x - 100, yc - 20, x + 100, yc + 80], fill=(214, 232, 250))
        d.ellipse([x - 92, yc - 14, x + 92, yc + 74], fill=(240, 248, 255))
    for x, base, s_ in ((60, Y_CHAO + 20, 0.8), (1010, Y_CHAO + 10, 0.9)):         # os cristais de gelo
        for k in range(3):
            dx = (k - 1) * 40 * s_
            alt = (200 - abs(k - 1) * 60) * s_
            d.polygon([(x + dx - 22 * s_, base), (x + dx, base - alt), (x + dx + 22 * s_, base)],
                      fill=(190, 240, 255), outline=linha)
    for _ in range(40):
        _estrela4(d, rnd.uniform(0, W), rnd.uniform(yc + 40, H), rnd.uniform(4, 10), (255, 255, 255, 230))
    for _ in range(30):                                                             # os flocos no ar
        x, y, r = rnd.uniform(0, W), rnd.uniform(500, Y_CHAO), rnd.uniform(3, 8)
        d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 255, 220))


# ---------------------------------------------------------------- o trem das estrelas
def _trem_estrelas(im: Image.Image, noite: bool) -> None:
    d = ImageDraw.Draw(im, "RGBA")
    rnd = random.Random(113)
    _degrade(d, 0, H, [(6, 8, 30), (22, 18, 70), (66, 38, 112)])
    for x, y, r, cor in ((300, 520, 320, (150, 80, 210)), (820, 860, 280, (60, 120, 230)), (160, 1100, 200,
                                                                                        (200, 80, 160))):
        _brilho(im, x, y, r, cor, 70)
    d = ImageDraw.Draw(im, "RGBA")
    _estrelas(d, rnd, 220, 0, Y_CHAO)
    for x, y, lg in ((120, 160, 200), (640, 90, 150)):                             # as estrelas cadentes
        for k in range(10):
            d.line([(x + k * lg / 10, y + k * lg / 20), (x + (k + 1) * lg / 10, y + (k + 1) * lg / 20)],
                   fill=(255, 255, 230, int(25 * k)), width=4)
        _estrela4(d, x + lg, y + lg / 2, 14, (255, 255, 240))
    lua = Image.new("RGBA", (360, 360), (0, 0, 0, 0))                                # a lua crescente
    dl = ImageDraw.Draw(lua)
    dl.ellipse([30, 30, 330, 330], fill=(255, 244, 200))
    furo = Image.new("L", lua.size, 0)
    ImageDraw.Draw(furo).ellipse([110, 0, 380, 300], fill=255)
    lua.putalpha(Image.composite(Image.new("L", lua.size, 0), lua.getchannel("A"), furo))   # tira a "mordida"
    _brilho(im, 830, 300, 190, (255, 240, 190), 90)
    _compor(im, lua, 650, 120)
    d = ImageDraw.Draw(im, "RGBA")

    def trilho(u: float) -> tuple[float, float]:
        """O caminho do trem no céu (uma curva que sobe para a direita)."""
        return -80 + (W + 200) * u, 1120 - 560 * u ** 1.25 + 60 * math.sin(u * 3)
    luzc = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dlc = ImageDraw.Draw(luzc)
    dlc.line([trilho(k / 60) for k in range(61)], fill=(140, 200, 255, 120), width=60, joint="curve")
    im.alpha_composite(luzc.filter(ImageFilter.GaussianBlur(20)))
    d = ImageDraw.Draw(im, "RGBA")
    for k in range(0, 61, 2):                                                        # os dormentes
        x, y = trilho(k / 60)
        d.line([(x - 6, y - 16), (x + 6, y + 16)], fill=(190, 150, 110), width=7)
    for off in (-12, 12):
        d.line([(x_, y_ + off) for x_, y_ in (trilho(k / 60) for k in range(61))], fill=(230, 236, 250), width=5,
               joint="curve")
    for k in (8, 22, 38, 52):                                                        # nuvenzinhas embaixo
        x, y = trilho(k / 60)
        _nuvem(d, x, y + 50, 120, (220, 226, 255, 200))
    trem = Image.new("RGBA", (560, 170), (0, 0, 0, 0))                                # o trem (desenhado deitado)
    dt = ImageDraw.Draw(trem)
    for k, cor in enumerate(((60, 90, 170), (150, 60, 90))):
        x0 = 20 + k * 170
        dt.rounded_rectangle([x0, 50, x0 + 150, 140], radius=14, fill=cor, outline=TINTA, width=5)
        for j in range(3):
            dt.rectangle([x0 + 16 + j * 44, 66, x0 + 44 + j * 44, 96], fill=(255, 226, 120), outline=TINTA, width=3)
        for xr in (x0 + 34, x0 + 116):
            dt.ellipse([xr - 18, 124, xr + 18, 160], fill=(50, 50, 60), outline=TINTA, width=4)
    x0 = 360
    dt.rounded_rectangle([x0, 40, x0 + 170, 140], radius=16, fill=(200, 50, 60), outline=TINTA, width=5)
    dt.rectangle([x0 + 10, 10, x0 + 70, 60], fill=(200, 50, 60), outline=TINTA, width=5)
    dt.rectangle([x0 + 110, 0, x0 + 140, 42], fill=(60, 60, 70), outline=TINTA, width=4)
    dt.ellipse([x0 + 150, 70, x0 + 182, 102], fill=(255, 240, 160), outline=TINTA, width=4)
    for xr in (x0 + 40, x0 + 120):
        dt.ellipse([xr - 22, 118, xr + 22, 162], fill=(50, 50, 60), outline=TINTA, width=4)
    u_t = 0.7
    (xa, ya), (xb, yb) = trilho(u_t - 0.01), trilho(u_t + 0.01)
    ang = math.degrees(math.atan2(-(yb - ya), xb - xa))
    trem_g = trem.rotate(ang, expand=True, resample=Image.BICUBIC)
    xt, yt = trilho(u_t)
    _brilho(im, xt + 240, yt - 60, 60, (255, 240, 160), 150)
    _compor(im, trem_g, xt - trem_g.width / 2, yt - trem_g.height / 2 - 40)
    d = ImageDraw.Draw(im, "RGBA")
    for k in range(14):                                                              # a fumaça de estrelinhas
        x, y = xt + 140 - k * 34, yt - 190 - k * 18 + 16 * math.sin(k)
        _estrela4(d, x, y, 14 - k * 0.6, (255, 250, 220, 230 - k * 12))
    d.rectangle([0, Y_CHAO - 40, W, H], fill=(110, 76, 60))                            # a plataforma
    for y in range(Y_CHAO - 40, H, 70):
        d.line([(0, y), (W, y)], fill=(86, 58, 46), width=5)
    for x in range(0, W, 180):
        d.line([(x, Y_CHAO - 40), (x - 30, H)], fill=(96, 64, 50), width=3)
    d.rectangle([0, Y_CHAO - 54, W, Y_CHAO - 36], fill=(220, 190, 110))
    xp = 100                                                                          # o poste de luz
    d.rectangle([xp - 10, 620, xp + 10, Y_CHAO - 40], fill=(50, 54, 70), outline=TINTA, width=3)
    _brilho(im, xp, 600, 110, (255, 230, 150), 170)
    d = ImageDraw.Draw(im, "RGBA")
    d.polygon([(xp - 34, 580), (xp + 34, 580), (xp + 22, 630), (xp - 22, 630)], fill=(255, 236, 170), outline=TINTA)
    d.rectangle([xp - 40, 568, xp + 40, 582], fill=(50, 54, 70), outline=TINTA, width=3)
    d.rectangle([860, 1150, 1050, 1180], fill=(160, 110, 70), outline=TINTA, width=4)    # o banco
    d.rectangle([860, 1100, 1050, 1124], fill=(160, 110, 70), outline=TINTA, width=4)
    for x in (880, 1030):
        d.rectangle([x - 6, 1180, x + 6, Y_CHAO - 40], fill=(50, 54, 70))


_LUGARES = {"reino_doce": _reino_doce, "ilhas_flutuantes": _ilhas_flutuantes, "castelo_nuvens": _castelo_nuvens,
            "floresta_encantada": _floresta_encantada, "mundo_sonhos": _mundo_sonhos, "planeta_alien": _planeta_alien,
            "cidade_brinquedos": _cidade_brinquedos, "mundo_miniatura": _mundo_miniatura,
            "biblioteca_infinita": _biblioteca_infinita, "reino_gelo": _reino_gelo, "trem_estrelas": _trem_estrelas}


def lugar(nome: str, noite: bool = False) -> Image.Image:
    """O fundo de um lugar de fantasia (RGB, 1080 x 1920). De noite, mais escuro e com estrelas (os que já são de
    noite ficam iguais)."""
    im = Image.new("RGBA", (W, H), (30, 24, 40, 255))
    _LUGARES[nome](im, noite)
    if noite and nome not in NOTURNOS:
        im.alpha_composite(Image.new("RGBA", (W, H), (16, 20, 64, 110)))
        d = ImageDraw.Draw(im, "RGBA")
        _estrelas(d, random.Random(7), 70, 0, 700)
    return im.convert("RGB")


# ======================================================================
#  O tom de ficção do roteiro (3.9)
# ======================================================================
ESTILOS = ("fantasia", "dia_a_dia")


def estilo(cfg: Any = None) -> str:
    """[historias] estilo: "fantasia" (3.9, o padrão: mundos impossíveis) ou "dia_a_dia" (como antes)."""
    try:
        if cfg is None:
            import fabrica as F
            cfg = F.carregar_cfg()
        v = re.sub(r"[^a-z_]", "", str(cfg.s("historias", "estilo", "fantasia")).lower().replace("-", "_"))
    except Exception:  # noqa: BLE001
        return "fantasia"
    return v if v in ESTILOS else "fantasia"


def lista_lugares() -> str:
    return ", ".join(NOMES[k] for k in NOVOS)


REGRAS_FANTASIA = """
TOM: FICÇÃO E FANTASIA (3.9 — a Fábrica acrescentou; vale mais do que o que estiver escrito acima sobre o tom e o tema)
- A história é INVENTADA (escreva HISTORIA: inventada) e o IMPOSSÍVEL acontece: a chuva cai para cima, a sombra foge,
  o guarda-roupa tem uma escada para as nuvens, o gato fala só às terças, a biblioteca não tem fim, a lua cai no
  quintal, o elevador para num andar que não existe. Nunca diga que aconteceu de verdade.
- O impossível aparece JÁ NA 1ª FRASE, com o personagem, dito direto: "Lia abriu a geladeira e encontrou uma *escada*
  lá dentro." Nada de "Era uma vez", nada de explicar antes.
- Abra um MISTÉRIO logo no começo (por que isso está acontecendo? quem fez? como voltar?) e só resolva na VIRADA,
  perto do fim, com uma surpresa que ninguém espera mas que faz sentido.
- Cada cena traz uma coisa NOVA desse mundo (uma regra mágica, um perigo maior, uma criatura, um lugar): é a
  curiosidade que segura quem assiste até o fim.
- O mágico serve à emoção: o personagem quer muito alguma coisa (voltar para casa, salvar o amigo, achar a avó) e
  sente medo, coragem, saudade ou alegria.
- FIM que fica na cabeça: a surpresa final ou uma última imagem estranha ("Mas no bolso dela ainda tinha uma *pena*
  dourada.").
- AÇÃO EM TODA CENA: cada "> cena:" tem um verbo de ação (corre, pula, pega, abre, entrega, voa, cai, se esconde...)
  — é isso que a animação mostra. Nada de cena parada só com gente em pé.
- Use os LUGARES DE FANTASIA em pelo menos metade das cenas: [LUGARES]. Pode começar num lugar comum (quarto,
  cozinha, escola) e passar para o mundo fantástico: o contraste prende.
- Objetos e seres mágicos com desenho pronto: varinha, poção, portal, dragão, fada, unicórnio, alienígena, cometa,
  baú do tesouro, mapa do tesouro, pena dourada, pirulito, floco de neve, cristal, coroa, chave, estrela, lua.
- Nada de terror pesado, violência, sangue nem morte: é para todas as idades (o medo vira suspense e aventura).
- Só ignore este bloco se o tema for um ACONTECIMENTO REAL (um crime, uma guerra, um desastre, a vida de alguém):
  aí conte como aconteceu. Lugar de verdade, escola, objeto, profissão ou curiosidade de ciência NÃO são
  acontecimentos: viram fantasia (o fato de verdade pode aparecer como uma curiosidade dentro da aventura).
"""

REGRAS_ACAO = """
CENAS QUE SE MEXEM (3.9 — a Fábrica acrescentou)
- Toda "> cena:" tem quem faz o quê, com verbo de ação: "Lia corre até o portal", "Bento pega a chave", "Vovó entrega
  o mapa para Lia", "Pipoca pula no sofá". Quem anda ou corre entra e sai andando; o que alguém pega fica na mão.
- Nos 1 ou 2 momentos de ação mais fortes, mostre o DETALHE (a câmera chega perto da parte do corpo):
  > detalhe: Nome mãos segurando a chave        (as mãos com o objeto)
  > detalhe: Nome pés correndo                  (os pés correndo, andando ou pulando)
  > detalhe: Nome olhos                         (os olhos bem de perto, para o susto ou a surpresa)
  Fala do narrador.
"""


CABECALHO_FANTASIA = """ATENÇÃO, REGRA PRINCIPAL DA FÁBRICA (vale mais do que tudo o que vem abaixo): ESTA HISTÓRIA É DE FICÇÃO E
FANTASIA. Pegue o tema e conte uma AVENTURA em que algo IMPOSSÍVEL acontece já na 1ª frase (a meia perdida fala, o
relógio da avó para o tempo, a geladeira tem uma escada para as nuvens, o cachorro abre um portal no quintal). Pelo
menos 3 cenas acontecem nos lugares de fantasia ([LUGARES]). Tema com lugar de verdade, escola, objeto ou curiosidade
de ciência também vira fantasia (o fato de verdade pode aparecer como curiosidade dentro da aventura). Só conte como
aconteceu de verdade se o tema for um ACONTECIMENTO REAL (crime, guerra, desastre, a vida de alguém).

"""


def cabecalho(cfg: Any = None) -> str:
    """3.9.1: o aviso do tom de ficção NO COMEÇO do pedido (no fim, a IA às vezes deixava a história do dia a dia)."""
    if estilo(cfg) != "fantasia":
        return ""
    return CABECALHO_FANTASIA.replace("[LUGARES]", lista_lugares())


def regras(cfg: Any = None) -> str:
    """O bloco do pedido das Histórias (o tom de ficção e as cenas com ação)."""
    if estilo(cfg) == "fantasia":
        return REGRAS_FANTASIA.replace("[LUGARES]", lista_lugares()).rstrip() + "\n" + REGRAS_ACAO
    return REGRAS_ACAO


PEDIDO_TEMAS = (
    'Você cria ideias para "Histórias animadas" de FICÇÃO E FANTASIA, vídeos curtos (TikTok, Reels e Shorts) em '
    "português do Brasil: histórias 100% em desenho, contadas por um narrador, em que o IMPOSSÍVEL acontece com gente "
    "comum (crianças, pais, avós, cachorros e gatos): portais, mundos surreais, objetos mágicos, criaturas, sonhos que "
    "viram verdade, um dia em que as regras do mundo mudam.\n"
)
REGRAS_TEMAS = (
    "- Cada ideia tem um personagem com um desejo claro, uma coisa impossível que muda tudo, um mistério e uma virada "
    "surpreendente.\n"
    "- Prefira lugares surreais (" + ", ".join(NOMES[k] for k in NOVOS) + ") ou a passagem de um lugar comum para "
    "um mundo fantástico.\n"
    "- Sempre inventada (wiki vazio). Para todas as idades: nada de terror pesado, violência nem morte.\n"
)
