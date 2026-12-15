#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
==================================================================
  FÁBRICA DARK — os experimentos da bancada (2.2)

  No roteiro:   > experimento: ímã | atrai os clipes
  Quem fala faz o experimento no meio da bancada; o outro personagem reage (o Pedron vibra, o Elinton leva
  um susto, o Neytron só levanta a sobrancelha). Tudo desenhado aqui, no estilo dos bonecos.

  Experimentos: ímã, vulcão, circuito (lâmpada), béquer (reação que muda de cor), balança, prisma (arco-íris),
  pêndulo, queda (gravidade), foguete, aquecer (ferver), gelo (derreter), balão, planta, átomo, microscópio,
  cronômetro.
==================================================================
"""
from __future__ import annotations

import math
import random
import re
import unicodedata
from dataclasses import dataclass
from typing import Any, Callable, Sequence

from contextlib import contextmanager

from PIL import Image, ImageChops, ImageDraw
import fabrica_texto as FTX  # noqa: F401  (3.3: texto seguro e centralizado no Pillow)

TINTA = (36, 22, 44)
VIDRO = (225, 246, 255)
LW, LH = 640, 700                 # tela local de cada experimento
BASE = 650                        # onde fica o tampo da bancada (na tela local)
K = 2                             # desenha em 2x e reduz


def _sa(s: str) -> str:
    return "".join(ch for ch in unicodedata.normalize("NFD", s or "") if unicodedata.category(ch) != "Mn").lower()


SINONIMOS: dict[str, tuple[str, ...]] = {
    "ima": ("ima", "imas", "magnetismo", "magnetico", "magnetica", "magnet", "clipe", "clipes", "atracao", "atrai"),
    "vulcao": ("vulcao", "erupcao", "bicarbonato", "vinagre", "lava", "volcano", "espuma"),
    "circuito": ("circuito", "lampada", "pilha", "bateria", "corrente", "eletricidade", "energia", "interruptor",
                 "eletrica", "eletrico", "circuit", "bulb", "luz acende"),
    "bequer": ("bequer", "reacao", "quimica", "mistura", "misturar", "solucao", "tubo de ensaio", "frasco", "pocao",
               "acido", "base", "reaction", "cor muda", "muda de cor"),
    "balanca": ("balanca", "peso", "pesar", "massa", "pesado", "leve", "scale", "weight"),
    "prisma": ("prisma", "arco-iris", "arco iris", "arcoiris", "espectro", "rainbow", "prism", "laser", "luz branca"),
    "pendulo": ("pendulo", "balanco", "oscila", "oscilar", "pendulum"),
    "queda": ("queda", "cair", "caindo", "gravidade", "galileu", "bolas", "gravity", "drop"),
    "foguete": ("foguete", "lancamento", "lancar", "decolar", "decola", "garrafa", "pressao", "rocket", "propulsao"),
    "aquecer": ("aquecer", "ferver", "fervura", "fervendo", "chama", "bico de bunsen", "bunsen", "esquentar",
                "aquece", "boil", "heat", "evapora", "evaporar", "vapor"),
    "gelo": ("gelo", "derreter", "derretendo", "derrete", "cubo de gelo", "melt", "ice", "fusao"),
    "balao": ("balao", "bexiga", "encher", "enchendo", "gas", "co2", "balloon", "infla"),
    "planta": ("planta", "semente", "broto", "crescer", "cresce", "fotossintese", "plant", "seed", "grow", "germinar"),
    "atomo": ("atomo", "atomos", "molecula", "nucleo", "eletron", "proton", "neutron", "atom", "modelo atomico"),
    "microscopio": ("microscopio", "celula", "celulas", "bacteria", "bacterias", "microrganismo", "microbio",
                    "microscope", "cell", "virus", "zoom"),
    "cronometro": ("cronometro", "relogio", "segundos", "tempo", "timer", "stopwatch", "clock", "contagem"),
}
NOMES = tuple(SINONIMOS)


@dataclass(frozen=True)
class Experimento:
    nome: str = "bequer"
    detalhe: str = ""


def interpretar(spec: str) -> Experimento:
    """'ímã | atrai clipes' -> Experimento('ima', 'atrai clipes'). Sem nada reconhecido: o béquer que muda de cor."""
    partes = [p.strip() for p in str(spec or "").split("|", 1)]
    texto = " " + re.sub(r"[^a-z0-9\- ]+", " ", _sa(" ".join(partes))) + " "
    melhor: tuple[int, str] | None = None
    for nome, sins in SINONIMOS.items():
        for s in sins:
            m = re.search(r"(?<= )" + re.escape(s) + r"(?= )", texto)
            if m and (melhor is None or m.start() < melhor[0]):
                melhor = (m.start(), nome)
    nome = melhor[1] if melhor else "bequer"
    return Experimento(nome, partes[1] if len(partes) > 1 else "")


# quando acontece o "uau" (fração da cena): os personagens reagem nesse momento
AUGE = {"ima": 0.3, "vulcao": 0.4, "circuito": 0.32, "bequer": 0.38, "balanca": 0.32, "prisma": 0.28,
        "pendulo": 0.22, "queda": 0.3, "foguete": 0.45, "aquecer": 0.45, "gelo": 0.3, "balao": 0.3, "planta": 0.3,
        "atomo": 0.2, "microscopio": 0.3, "cronometro": 0.2}


def momento_auge(ex: Any, dur: float) -> float:
    nome = getattr(ex, "nome", "bequer")
    return max(0.5, min(dur * AUGE.get(nome, 0.35), dur - 0.9))


def momentos(ex: Any, dur: float) -> list[tuple[str, float, float | None, float]]:
    """Os efeitos sonoros do experimento: (som, segundo, duração, ganho)."""
    nome = getattr(ex, "nome", "bequer")
    ta = momento_auge(ex, dur)
    if nome in ("vulcao", "foguete"):
        return [("impacto", ta, None, 0.8)]
    if nome == "queda":
        return [("tique", ta + 0.42, None, 1.0)]
    if nome in ("circuito", "ima", "balanca", "cronometro"):
        return [("tique", ta, None, 0.9)]
    if nome in ("bequer", "prisma", "microscopio", "balao"):
        return [("transicao", max(0.0, ta - 0.1), None, 0.5)]
    return []


# ---------------------------------------------------------------- desenho (em 2x)
class Tela:
    """Desenha em 2x e reduz no fim. 2.2: as cores translúcidas são compostas POR CIMA do que já está desenhado.
    (O ImageDraw do PIL troca o pixel em vez de misturar: as bolhas e os brilhos furavam o líquido, e o vidro e a
    fumaça ficavam cinza-escuros.)"""

    def __init__(self) -> None:
        self.im = Image.new("RGBA", (LW * K, LH * K), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.im)

    def _pinta(self, caixa: Sequence[float], cores: Sequence[Any], fn: Callable[[Any, float, float], None]) -> None:
        """fn(draw, dx, dy) desenha deslocado. Tudo opaco: direto na tela. Algo translúcido: numa camada do tamanho
        da caixa, composta por cima (assim o contorno e o miolo de uma forma não se misturam entre si)."""
        if all(not isinstance(c, tuple) or len(c) < 4 or c[3] >= 255 for c in cores):
            fn(self.d, 0.0, 0.0)
            return
        x0, y0 = max(0, int(math.floor(caixa[0])) - 3), max(0, int(math.floor(caixa[1])) - 3)
        x1, y1 = min(self.im.width, int(math.ceil(caixa[2])) + 3), min(self.im.height, int(math.ceil(caixa[3])) + 3)
        if x1 <= x0 or y1 <= y0:
            return
        cam = Image.new("RGBA", (x1 - x0, y1 - y0), (0, 0, 0, 0))
        fn(ImageDraw.Draw(cam), -x0, -y0)
        self.im.alpha_composite(cam, (x0, y0))

    def el(self, cx: float, cy: float, rx: float, ry: float, fill: Any, b: float = 0, cor_b: Any = TINTA) -> None:
        rx, ry = abs(rx), abs(ry)
        fora = [(cx - rx - b) * K, (cy - ry - b) * K, (cx + rx + b) * K, (cy + ry + b) * K]
        dentro = [(cx - rx) * K, (cy - ry) * K, (cx + rx) * K, (cy + ry) * K]

        def f(d: Any, dx: float, dy: float) -> None:
            if b:
                d.ellipse([fora[0] + dx, fora[1] + dy, fora[2] + dx, fora[3] + dy], fill=cor_b)
            d.ellipse([dentro[0] + dx, dentro[1] + dy, dentro[2] + dx, dentro[3] + dy], fill=fill)
        self._pinta(fora, (fill, cor_b) if b else (fill,), f)

    def rr(self, x0: float, y0: float, x1: float, y1: float, r: float, fill: Any, b: float = 0) -> None:
        x0, x1 = min(x0, x1), max(x0, x1)
        y0, y1 = min(y0, y1), max(y0, y1)
        fora = [(x0 - b) * K, (y0 - b) * K, (x1 + b) * K, (y1 + b) * K]

        def f(d: Any, dx: float, dy: float) -> None:
            if b:
                d.rounded_rectangle([fora[0] + dx, fora[1] + dy, fora[2] + dx, fora[3] + dy], radius=(max(0, r) + b) * K,
                                    fill=TINTA)
            d.rounded_rectangle([x0 * K + dx, y0 * K + dy, x1 * K + dx, y1 * K + dy], radius=max(0, r) * K, fill=fill)
        self._pinta(fora, (fill,), f)

    def pol(self, pts: Sequence[tuple[float, float]], fill: Any, b: float = 0) -> None:
        p2 = [(x * K, y * K) for x, y in pts]
        m = b * K + 2
        caixa = (min(x for x, _ in p2) - m, min(y for _, y in p2) - m, max(x for x, _ in p2) + m, max(y for _, y in p2) + m)

        def f(d: Any, dx: float, dy: float) -> None:
            q = [(x + dx, y + dy) for x, y in p2]
            if b:
                d.line(q + [q[0]], fill=TINTA, width=int(b * K * 2), joint="curve")
                r = b * K
                for x, y in q:
                    d.ellipse([x - r, y - r, x + r, y + r], fill=TINTA)
            d.polygon(q, fill=fill)
        self._pinta(caixa, (fill,), f)

    def ln(self, pts: Sequence[tuple[float, float]], w: float, cor: Any) -> None:
        p2 = [(x * K, y * K) for x, y in pts]
        r = w * K / 2
        caixa = (min(x for x, _ in p2) - r, min(y for _, y in p2) - r, max(x for x, _ in p2) + r, max(y for _, y in p2) + r)

        def f(d: Any, dx: float, dy: float) -> None:
            q = [(x + dx, y + dy) for x, y in p2]
            d.line(q, fill=cor, width=max(1, int(w * K)), joint="curve")
            for x, y in (q[0], q[-1]):
                d.ellipse([x - r, y - r, x + r, y + r], fill=cor)
        self._pinta(caixa, (cor,), f)

    def traco(self, pts: Sequence[tuple[float, float]], w: float, cor: Any, b: float = 5) -> None:
        self.ln(pts, w + 2 * b, TINTA)
        self.ln(pts, w, cor)

    def arco(self, cx: float, cy: float, rx: float, ry: float, a0: float, a1: float, cor: Any, w: float) -> None:
        caixa = ((cx - rx) * K, (cy - ry) * K, (cx + rx) * K, (cy + ry) * K)

        def f(d: Any, dx: float, dy: float) -> None:
            d.arc([caixa[0] + dx, caixa[1] + dy, caixa[2] + dx, caixa[3] + dy], a0, a1, fill=cor, width=max(1, int(w * K)))
        self._pinta(caixa, (cor,), f)

    @contextmanager
    def junto(self, alfa: float = 1.0, some: tuple[float, float] | None = None) -> Any:
        """Desenha várias formas como UMA peça (uma por cima da outra, sem misturar) e compõe por cima no fim,
        com a opacidade alfa; some=(y_cima, y_baixo): a peça vai sumindo para cima (fumaça, vapor)."""
        tela, d = self.im, self.d
        self.im = Image.new("RGBA", tela.size, (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.im)
        try:
            yield self
        finally:
            cam = self.im
            self.im, self.d = tela, d
            a = cam.getchannel("A")
            if some is not None:
                y0, y1 = int(some[0] * K), int(some[1] * K)
                m = Image.new("L", cam.size, 255)
                if y1 > y0:
                    if y0 > 0:
                        m.paste(0, (0, 0, cam.width, y0))
                    m.paste(Image.linear_gradient("L").resize((cam.width, y1 - y0)), (0, y0))
                a = ImageChops.multiply(a, m)
            if alfa < 0.999:
                a = a.point(lambda v: int(v * max(0.0, alfa)))
            cam.putalpha(a)
            self.im.alpha_composite(cam)

    def texto(self, x: float, y: float, s: str, tam: float, cor: Any, fonte: Any) -> None:
        if fonte is None:
            return
        self.d.text((x * K, y * K), s, font=fonte(int(tam * K)), fill=cor, anchor="mm", stroke_width=int(5 * K),
                    stroke_fill=TINTA)

    def imagem(self, spr: Image.Image, cx: float, cy: float, tam: float, alfa: float = 1.0) -> None:
        """3.3: cola um desenho (os ícones de fabrica_cenas) centrado em (cx, cy), com `tam` de altura."""
        if spr is None or tam <= 1:
            return
        k = tam * K / max(1, spr.height)
        im = spr.resize((max(1, int(spr.width * k)), max(1, int(spr.height * k))), Image.LANCZOS)
        if alfa < 0.999:
            a = im.getchannel("A").point(lambda v: int(v * alfa))
            im.putalpha(a)
        x, y = int(cx * K - im.width / 2), int(cy * K - im.height / 2)
        cam = Image.new("RGBA", self.im.size, (0, 0, 0, 0))
        cam.paste(im, (x, y), im)
        self.im.alpha_composite(cam)

    def selo(self, cx: float, cy: float, s: str, tam: float, fonte: Any, cor: tuple = (255, 214, 72)) -> None:
        """3.3: um selo com o número/a palavra que a fala diz (centrado pela tinta)."""
        if fonte is None or not s:
            return
        f = fonte(int(tam * K))
        larg = f.getlength(s) / K
        self.rr(cx - larg / 2 - 18, cy - tam * 0.72, cx + larg / 2 + 18, cy + tam * 0.72, tam * 0.6, cor, 4)
        x, y = FTX.origem_centrada(s, f, cx * K, cy * K)
        self.d.text((x, y), s, font=f, fill=TINTA, anchor="la")

    def sombra(self, cx: float, rx: float) -> None:
        self.el(cx, BASE + 4, rx, 12, (0, 0, 0, 70))

    def final(self, esc: float = 1.0) -> Image.Image:
        return self.im.resize((int(LW * esc), int(LH * esc)), Image.LANCZOS)


def _ease(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return 1 - (1 - x) ** 3


def _ease_inout(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def _ease_back(x: float, s: float = 1.7) -> float:
    x = max(0.0, min(1.0, x)) - 1
    return x * x * ((s + 1) * x + s) + 1


def _mix(a: tuple, b: tuple, k: float) -> tuple:
    k = max(0.0, min(1.0, k))
    return tuple(int(a[i] + (b[i] - a[i]) * k) for i in range(3))


def _vidro_erlenmeyer(T: Tela, cx: float, yb: float, alt: float, larg: float, liq: float, cor: tuple,
                      bolhas: float = 0.0, t: float = 0.0, rnd: random.Random | None = None) -> float:
    """Um erlenmeyer de vidro com líquido (liq = fração da altura). Devolve o y do gargalo."""
    gx = larg * 0.2
    topo = yb - alt
    ys = topo + alt * 0.38                                   # o "ombro": onde o gargalo vira o corpo
    corpo = [(cx - gx, topo), (cx - gx, ys), (cx - larg / 2, yb - 8), (cx - larg / 2 + 6, yb),
             (cx + larg / 2 - 6, yb), (cx + larg / 2, yb - 8), (cx + gx, ys), (cx + gx, topo)]
    T.pol(corpo, VIDRO + (78,), 5)
    # o vidro tem espessura: uma faixa mais escura por dentro da parede direita
    T.pol([(cx + gx - 3, topo + 8), (cx + gx - 3, ys + 2), (cx + larg / 2 - 5, yb - 10), (cx + larg / 2 - 20, yb - 10),
           (cx + gx - 15, ys + 8), (cx + gx - 15, topo + 8)], (120, 170, 215, 70))

    def meia(y: float) -> float:                             # metade da largura de dentro, na altura y
        if y <= ys:
            return gx - 6
        fr = (yb - 8 - y) / max(1.0, yb - 8 - ys)          # 0 no fundo, 1 no ombro
        return larg / 2 - (larg / 2 - gx) * max(0.0, min(1.0, fr)) - 7

    yl = yb - alt * liq
    if liq > 0:
        mf = meia(yb - 8)
        fundo = [(cx - mf, yb - 8), (cx - larg / 2 + 14, yb - 5), (cx + larg / 2 - 14, yb - 5), (cx + mf, yb - 8)]
        if yl > ys:
            pts = [(cx - meia(yl), yl)] + fundo + [(cx + meia(yl), yl)]
        else:
            pts = [(cx - gx + 6, yl), (cx - gx + 6, ys)] + fundo + [(cx + gx - 6, ys), (cx + gx - 6, yl)]
        T.pol(pts, cor + (238,))
        escuro = _mix(cor, (20, 10, 40), 0.25)
        if yl > ys:                                          # sombra do lado direito (volume)
            m = meia(yl)
            T.pol([(cx + 0.42 * m, yl), (cx + m, yl), (cx + mf, yb - 8), (cx + larg / 2 - 14, yb - 5),
                   (cx + 0.42 * (larg / 2 - 14), yb - 5)], escuro + (150,))
        # a superfície vista um pouco de cima
        T.el(cx, yl, meia(yl) if yl > ys else gx - 6, 7, _mix(cor, (255, 255, 255), 0.4) + (235,))
    if bolhas > 0 and rnd is not None and liq > 0:
        for i in range(int(14 * bolhas)):
            v = rnd.uniform(60, 140)
            fase = rnd.uniform(0, 10)
            altura = max(10.0, yb - yl - 18)
            y = yb - 14 - ((t * v + fase * 30) % altura)
            x = cx + rnd.uniform(-0.75, 0.75) * meia(y)
            r = rnd.uniform(3, 7)
            T.el(x, y, r, r, (255, 255, 255, 205))
    T.ln([(cx - larg / 2 + 24, yb - 30), (cx - gx - 1, ys + 12)], 7, (255, 255, 255, 200))
    T.ln([(cx - gx + 9, topo + 16), (cx - gx + 9, ys - 6)], 6, (255, 255, 255, 180))
    T.rr(cx - gx - 9, topo - 9, cx + gx + 9, topo + 6, 5, (214, 236, 250, 235), 4)
    T.ln([(cx - gx - 2, topo - 4), (cx + gx - 10, topo - 4)], 3, (255, 255, 255, 220))
    return topo


def _fumaca(T: Tela, x0: float, y0: float, t: float, k: float, cor: tuple = (236, 232, 250), n: int = 6,
            altura: float = 260.0, esp: float = 1.0, vel: float = 0.8) -> None:
    """Fumaça de desenho: bolotas claras com contorno que saem de (x0, y0), sobem, crescem e somem no alto."""
    if k <= 0:
        return
    claro = _mix(cor, (255, 255, 255), 0.55)
    sombra = _mix(cor, (150, 140, 190), 0.3)
    linha = _mix(cor, (120, 110, 160), 0.42)
    with T.junto(alfa=min(1.0, k * 1.6) * 0.95, some=(y0 - altura * 1.05, y0 - altura * 0.45)):
        for fase, i in sorted((((t * vel + i / n) % 1.0), i) for i in range(n))[::-1]:     # as de cima primeiro
            r = (12 + 34 * fase) * esp * (0.85 + 0.3 * ((i * 7) % 5) / 4)
            lado = 1 if i % 2 else -1
            x = x0 + esp * fase * (16 * lado + 14 * math.sin(i * 2.3 + t * 1.4))
            y = y0 - 6 - altura * fase
            bolas = ((-0.62 * r, 0.22 * r, 0.68 * r), (0.6 * r, 0.2 * r, 0.72 * r), (0.0, 0.0, r))
            for bx, by, br in bolas:
                T.el(x + bx, y + by, br + 2.5, br * 0.92 + 2.5, linha)
            for bx, by, br in bolas:
                T.el(x + bx, y + by, br, br * 0.92, claro)
            T.el(x + 0.3 * r, y + 0.36 * r, 0.6 * r, 0.3 * r, sombra)
            T.el(x - 0.3 * r, y - 0.36 * r, 0.22 * r, 0.14 * r, (255, 255, 255))


def _corta_abaixo(pts: list[tuple[float, float]], nivel: float) -> list[tuple[float, float]]:
    """A parte do polígono (convexo) que fica abaixo da linha y = nivel."""
    out: list[tuple[float, float]] = []
    for i, a in enumerate(pts):
        b = pts[(i + 1) % len(pts)]
        dentro_a, dentro_b = a[1] >= nivel, b[1] >= nivel
        if dentro_a:
            out.append(a)
        if dentro_a != dentro_b:
            f = (nivel - a[1]) / (b[1] - a[1])
            out.append((a[0] + (b[0] - a[0]) * f, nivel))
    return out


def _area(pts: list[tuple[float, float]]) -> float:
    return abs(sum(pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1]
                   for i in range(len(pts)))) / 2 if len(pts) >= 3 else 0.0


def _tubo_ensaio(T: Tela, px: float, py: float, ang: float, vol: float, cor: tuple) -> tuple[float, float]:
    """Um tubo de ensaio girado `ang` graus em volta de (px, py), com `vol` (0 a 1) do líquido. O líquido fica
    sempre na horizontal, como de verdade. Devolve a ponta da boca por onde ele escorre."""
    c, s = math.cos(math.radians(ang)), math.sin(math.radians(ang))

    def rot(x: float, y: float) -> tuple[float, float]:
        return px + x * c - y * s, py + x * s + y * c

    def contorno(r: float, boca: float) -> list[tuple[float, float]]:
        arco = [rot(r * math.cos(math.radians(a)), 62 + r * math.sin(math.radians(a))) for a in range(0, 181, 15)]
        return [rot(-r, boca), rot(r, boca)] + arco
    T.pol(contorno(18, -80), VIDRO + (90,), 4)
    dentro = contorno(12, -74)
    if vol > 0.01:
        alvo = vol * (24 * 52 + math.pi * 144 / 2)          # cheio até a metade (com o tubo em pé)
        ys = [y for _, y in dentro]
        lo, hi = min(ys), max(ys)
        for _ in range(28):                                  # acha a altura do líquido com esse volume
            meio = (lo + hi) / 2
            if _area(_corta_abaixo(dentro, meio)) > alvo:
                lo = meio
            else:
                hi = meio
        liq = _corta_abaixo(dentro, lo)
        if len(liq) >= 3:
            T.pol(liq, cor + (240,))
            xs = [x for x, y in liq if abs(y - lo) < 0.5]
            if len(xs) >= 2:
                T.ln([(min(xs) + 3, lo + 2), (max(xs) - 3, lo + 2)], 4, _mix(cor, (255, 255, 255), 0.5) + (230,))
    T.ln([rot(-9, -66), rot(-9, 52)], 5, (255, 255, 255, 170))
    T.traco([rot(-22, -80), rot(22, -80)], 5, (214, 236, 250), 3)
    a, b = rot(-18, -82), rot(18, -82)
    return a if a[1] > b[1] else b


def _suporte(T: Tela, x: float, y_garra: float, ate_x: float) -> None:
    """O suporte universal: a base na bancada, a haste e o braço da garra até ate_x."""
    T.sombra(x - 20, 80)
    T.rr(x - 90, BASE - 22, x + 50, BASE - 4, 8, (78, 86, 106), 5)
    T.ln([(x - 82, BASE - 17), (x + 40, BASE - 17)], 3, (130, 140, 164))
    T.traco([(x, BASE - 20), (x, y_garra - 70)], 10, (170, 177, 196), 4)
    T.ln([(x - 2, BASE - 26), (x - 2, y_garra - 64)], 3, (226, 232, 244))
    T.el(x, y_garra - 72, 8, 8, (190, 196, 214), 4)
    T.traco([(x, y_garra), (ate_x, y_garra)], 8, (150, 157, 178), 4)
    T.rr(x - 13, y_garra - 15, x + 13, y_garra + 15, 4, (104, 112, 134), 4)
    T.el(x + 22, y_garra, 7, 7, (196, 160, 70), 3)             # o parafuso da mufa


# ---------------------------------------------------------------- os experimentos
def _ima(T: Tela, t: float, dur: float, ta: float, rnd: random.Random, det: str, fonte: Any) -> None:
    desce = _ease(t / max(0.3, ta))
    my = 250 + 70 * desce
    cx = 320
    # o ímã em U de cabeça para baixo
    T.traco([(cx - 82, my + 150), (cx - 82, my + 40)], 50, (232, 62, 70), 6)
    T.traco([(cx + 82, my + 150), (cx + 82, my + 40)], 50, (232, 62, 70), 6)
    T.arco(cx, my + 40, 82 + 25 + 6, 82 + 25 + 6, 180, 360, TINTA, 62)
    T.arco(cx, my + 40, 82 + 25, 82 + 25, 180, 360, (232, 62, 70), 50)
    for sx in (-1, 1):
        T.rr(cx + sx * 82 - 25, my + 140, cx + sx * 82 + 25, my + 186, 6, (214, 220, 232), 5)
    T.ln([(cx - 70, my - 30), (cx - 40, my - 56)], 9, (255, 255, 255, 110))
    # linhas do campo, pulsando
    if t > ta * 0.6:
        for k in range(3):
            fase = (t * 1.5 + k / 3) % 1.0
            r = 40 + 70 * fase
            T.arco(cx, my + 200, r * 1.3, r * 0.7, 200, 340, (120, 200, 255, int(200 * (1 - fase))), 5)
    # os clipes pulando até o ímã
    xs = (150, 220, 300, 380, 470)
    for i, x0 in enumerate(xs):
        t0 = ta + i * 0.16
        p = _ease_back((t - t0) / 0.35) if t > t0 else 0.0
        lado = -1 if x0 < cx else 1
        alvo_x = cx + lado * 82 + (i % 2) * 14 * lado
        alvo_y = my + 200 + (i // 2) * 30
        x = x0 + (alvo_x - x0) * p
        y = (BASE - 12) + (alvo_y - (BASE - 12)) * p
        ang = (i * 37) % 180 if p < 0.05 else 90
        c, s = math.cos(math.radians(ang)), math.sin(math.radians(ang))

        def rot(px: float, py: float) -> tuple[float, float]:
            return x + px * c - py * s, y + px * s + py * c
        pts = [rot(-22, -8), rot(22, -8), rot(22, 8), rot(-16, 8), rot(-16, -2), rot(14, -2)]
        T.ln(pts, 8, TINTA)
        T.ln(pts, 4, (190, 200, 215))


def _vulcao(T: Tela, t: float, dur: float, ta: float, rnd: random.Random, det: str, fonte: Any) -> None:
    cx = 320
    T.sombra(cx, 200)
    T.rr(cx - 210, BASE - 24, cx + 210, BASE, 10, (150, 160, 178), 5)
    topo = BASE - 250
    cone = [(cx - 190, BASE - 22), (cx - 52, topo), (cx + 52, topo), (cx + 190, BASE - 22)]
    T.pol(cone, (156, 104, 66), 5)
    T.pol([(cx - 120, BASE - 22), (cx - 34, topo + 60), (cx - 10, topo + 70), (cx - 60, BASE - 22)], (182, 128, 84))
    T.el(cx, topo, 52, 14, (70, 42, 30), 4)
    if t < ta:                                            # borbulhando antes
        for i in range(3):
            fase = (t * 2 + i / 3) % 1.0
            T.el(cx - 20 + i * 20, topo - 6 - 26 * fase, 7 * (1 - fase) + 2, 7 * (1 - fase) + 2, (255, 120, 120, 200))
        return
    p = _ease((t - ta) / 0.6)
    # a lava (espuma) escorrendo pelos lados
    for lado in (-1, 1):
        alt = 40 + 180 * _ease((t - ta) / 1.6)
        pts: list[tuple[float, float]] = [(cx + lado * 30, topo - 4), (cx + lado * 60, topo + 10)]
        for k in range(1, 7):
            yy = topo + alt * k / 6
            xx = cx + lado * (52 + (190 - 52) * (yy - topo) / 250) + lado * 10 * math.sin(k * 1.3 + t * 3)
            pts.append((xx, yy))
        pts += [(cx + lado * 12, topo + alt * 0.7), (cx + lado * 6, topo)]
        T.pol(pts, (238, 64, 72), 4)
    # o "jorro" de espuma e as gotas
    jorro = 120 * p * (0.8 + 0.2 * math.sin(t * 10))
    T.el(cx, topo - jorro * 0.5, 48 + 10 * p, jorro * 0.5 + 16, (255, 92, 92), 5)
    T.el(cx - 18, topo - jorro * 0.55, 20, 16, (255, 190, 180))
    for i in range(30):
        t0 = ta + i * 0.06
        idade = t - t0
        if idade < 0 or idade > 1.3:
            continue
        r2 = random.Random(i * 7 + 1)
        vx, vy = r2.uniform(-160, 160), r2.uniform(-460, -300)
        x = cx + vx * idade
        y = topo - 20 + vy * idade + 520 * idade * idade
        if y > BASE - 10:
            continue
        r = r2.uniform(6, 13) * (1 - idade / 1.6)
        cor = r2.choice([(255, 92, 92), (255, 170, 90), (255, 236, 200), (255, 120, 150)])
        T.el(x, y, r, r, cor + (240,))


def _circuito(T: Tela, t: float, dur: float, ta: float, rnd: random.Random, det: str, fonte: Any) -> None:
    ligado = t >= ta
    T.sombra(320, 250)
    # pilha
    T.rr(90, BASE - 110, 210, BASE - 6, 14, (60, 66, 84), 5)
    T.rr(90, BASE - 110, 210, BASE - 70, 14, (245, 186, 50))
    T.rr(208, BASE - 76, 224, BASE - 40, 4, (190, 196, 210), 4)
    T.texto(150, BASE - 46, "+", 34, (255, 255, 255), fonte)
    # lâmpada no soquete
    lx, ly = 470, BASE - 250
    if ligado:
        k = _ease((t - ta) / 0.25)
        for r, a in ((150, 50), (110, 80), (80, 110)):
            T.el(lx, ly, r * k, r * k, (255, 236, 140, int(a * k)))
        for i in range(10):
            ang = i * math.pi / 5 + t * 0.6
            T.ln([(lx + 96 * math.cos(ang), ly + 96 * math.sin(ang)), (lx + 128 * math.cos(ang), ly + 128 * math.sin(ang))],
                 7, (255, 226, 120, int(220 * k)))
    T.el(lx, ly, 66, 70, (255, 246, 190) if ligado else (228, 240, 250, 210), 5)
    T.ln([(lx - 14, ly + 10), (lx - 6, ly - 18), (lx + 4, ly + 10), (lx + 14, ly - 18)], 5,
         (255, 150, 40) if ligado else (130, 130, 150))
    T.rr(lx - 34, ly + 58, lx + 34, ly + 110, 6, (180, 186, 200), 5)
    T.rr(lx - 60, BASE - 40, lx + 60, BASE - 6, 8, (92, 70, 58), 5)
    T.rr(lx - 14, ly + 108, lx + 14, BASE - 40, 4, (120, 100, 88), 4)
    # fios e o interruptor
    T.traco([(224, BASE - 58), (300, BASE - 58)], 8, (230, 60, 60), 4)
    T.traco([(370, BASE - 58), (lx - 60, BASE - 24)], 8, (230, 60, 60), 4)
    T.traco([(90, BASE - 50), (60, BASE - 50), (60, BASE - 170), (lx - 34, ly + 84)], 8, (60, 120, 230), 4)
    T.rr(290, BASE - 46, 380, BASE - 30, 6, (80, 86, 104), 4)
    ang = -28 * (1 - _ease((t - ta) / 0.15)) if ligado else -28
    a = math.radians(ang)
    T.traco([(300, BASE - 58), (300 + 74 * math.cos(a), BASE - 58 + 74 * math.sin(a))], 9, (200, 206, 220), 4)
    if ligado:                                            # os elétrons andando no fio
        trilha = [(224, BASE - 58), (300, BASE - 58), (370, BASE - 58), (lx - 60, BASE - 24), (lx - 34, ly + 84),
                  (60, BASE - 170), (60, BASE - 50), (90, BASE - 50)]
        segs = [math.dist(trilha[i], trilha[i + 1]) for i in range(len(trilha) - 1)]
        total = sum(segs)
        for j in range(8):
            u = ((t - ta) * 180 + j * total / 8) % total
            for i, sl in enumerate(segs):
                if u <= sl:
                    f = u / sl
                    x = trilha[i][0] + (trilha[i + 1][0] - trilha[i][0]) * f
                    y = trilha[i][1] + (trilha[i + 1][1] - trilha[i][1]) * f
                    T.el(x, y, 7, 7, (120, 220, 255), 2)
                    break
                u -= sl


_CORES = {"vermelh": (236, 60, 80), "rosa": (255, 92, 170), "roxo": (150, 80, 230), "lilas": (190, 140, 255),
          "azul": (60, 140, 255), "verde": (70, 210, 110), "amarel": (255, 214, 64), "laranja": (255, 140, 50),
          "preto": (40, 40, 50), "branc": (240, 240, 245), "dourad": (240, 190, 60)}


def _cores_det(det: str) -> list[tuple]:
    s = _sa(det)
    achadas = sorted((s.find(k), c) for k, c in _CORES.items() if k in s)
    return [c for _p, c in achadas]


def _bequer(T: Tela, t: float, dur: float, ta: float, rnd: random.Random, det: str, fonte: Any) -> None:
    """O tubo de ensaio preso no suporte vira, o líquido escorre no erlenmeyer e a mistura muda de cor e solta
    fumaça. 2.2: o líquido não sai mais para fora do vidro, a fumaça é clara e o tubo não fica flutuando."""
    cores = _cores_det(det)
    c0 = cores[0] if len(cores) >= 2 else (60, 140, 255)
    c1 = cores[-1] if cores else (255, 92, 170)
    if c0 == c1:
        c1 = (255, 92, 170)
    reagente = (255, 214, 64)
    cx, yb, alt, larg = 262, BASE - 4, 330, 260
    topo = yb - alt
    px, py = 356, 212                                       # onde a garra segura o tubo
    k = _ease((t - ta) / 0.7) if t > ta else 0.0
    # o tubo: vira até ~118°, despeja e volta
    t1, t2 = 0.3, max(0.55, ta - 0.3)
    volta0 = ta + 0.35
    if t < volta0:
        ang = -118 * _ease_inout((t - t1) / max(0.2, t2 - t1))
    else:
        ang = -118 * (1 - _ease_inout((t - volta0) / 0.6))
    despeja0 = t1 + (t2 - t1) * 0.78                       # quando passa de ~100° o líquido começa a sair
    fim_despejo = ta + 0.15
    vol = 1.0 if t < despeja0 else max(0.0, 1 - (t - despeja0) / max(0.15, fim_despejo - despeja0))
    yl = yb - alt * (0.42 + 0.06 * k)
    T.sombra(cx + 10, 170)
    _suporte(T, 560, py, px + 20)
    # o fio de líquido caindo (atrás do vidro do erlenmeyer)
    if despeja0 <= t < fim_despejo and ang < -95:
        c, s_ = math.cos(math.radians(ang)), math.sin(math.radians(ang))
        lx, ly = px + (-18) * c - (-82) * s_, py + (-18) * s_ + (-82) * c
        ex, ey = cx + 6, yl
        pts = [(lx + (ex - lx) * u + 2 * math.sin(t * 30 + u * 6), ly + (ey - ly) * u * u)
               for u in (i / 14 for i in range(15))]
        T.traco(pts, 9, reagente, 2.5)
        T.ln(pts[2:-2], 3, (255, 244, 190))
        for i in range(3):                                   # respingos na superfície
            f = (t * 4 + i / 3) % 1.0
            T.el(ex + (i - 1) * 16 * f, ey - 18 * math.sin(math.pi * f), 4, 5, reagente + (230,))
    cor = _mix(c0, c1, k)
    if t >= despeja0 and k < 1:                              # o amarelo se espalhando antes de virar
        cor = _mix(cor, reagente, 0.25 * (1 - k) * min(1.0, (t - despeja0) / 0.3))
    topo = _vidro_erlenmeyer(T, cx, yb, alt, larg, 0.42 + 0.06 * k, cor, 0.4 + 1.5 * k, t, rnd)
    _fumaca(T, cx, topo - 4, t - ta, k, _mix(c1, (236, 232, 250), 0.72), n=6, altura=250)
    _tubo_ensaio(T, px, py, ang, vol, reagente)
    # a garra por cima do tubo (gira junto)
    c, s_ = math.cos(math.radians(ang)), math.sin(math.radians(ang))
    for yy in (-16, 16):
        a = (px + (-24) * c - yy * s_, py + (-24) * s_ + yy * c)
        b = (px + 24 * c - yy * s_, py + 24 * s_ + yy * c)
        T.traco([a, b], 6, (150, 157, 178), 3)


# ---------------------------------------------------------------- 3.3: o detalhe que a fala diz (itens 11 e 14)
_RE_NUM_UN = re.compile(r"(?i)(?<![\w])(-?\d+(?:[.,]\d+)?)\s*(kg|quilos?|g|gramas?|t|toneladas?|°\s?c|ºc|graus?|"
                        r"segundos?|s|minutos?|min|horas?|h|metros?|m|cm|km|litros?|l|ml|dias?|anos?|%|watts?|w|volts?|v)\b")


def numero_com_unidade(texto: str) -> str:
    """'ferve a 100 °C' -> '100 °C'; '10 segundos' -> '10 s' (vazio se não tiver)."""
    m = _RE_NUM_UN.search(texto or "")
    if not m:
        return ""
    un = _sa(m.group(2)).replace(" ", "")
    un = {"quilo": "kg", "quilos": "kg", "grama": "g", "gramas": "g", "tonelada": "t", "toneladas": "t", "°c": "°C",
          "ºc": "°C", "grau": "°", "graus": "°", "segundo": "s", "segundos": "s", "minuto": "min", "minutos": "min",
          "hora": "h", "horas": "h", "metro": "m", "metros": "m", "litro": "L", "litros": "L", "dia": "dias",
          "ano": "anos", "watt": "W", "watts": "W", "volt": "V", "volts": "V"}.get(un, m.group(2))
    return f"{m.group(1)}{un}" if un.startswith("°") else f"{m.group(1)} {un}"


def _kg(texto: str) -> float | None:
    m = _RE_NUM_UN.search(texto or "")
    if not m:
        return None
    v = float(m.group(1).replace(",", "."))
    un = _sa(m.group(2))
    if un in ("g", "grama", "gramas"):
        return v / 1000
    if un in ("t", "tonelada", "toneladas"):
        return v * 1000
    if un in ("kg", "quilo", "quilos"):
        return v
    return None


def lados_balanca(det: str) -> tuple[str, str, str]:
    """'1 kg de ferro contra 1 kg de algodão | iguais' -> ('1 kg de ferro', '1 kg de algodão', 'iguais')."""
    partes = [p.strip() for p in (det or "").split("|")]
    lados, res = (partes[0] if partes else ""), (partes[1] if len(partes) > 1 else "")
    m = re.split(r"(?i)\s+(?:contra|vs\.?|versus|x|ou|e)\s+", lados, maxsplit=1)
    esq, dir_ = (m[0], m[1]) if len(m) == 2 else (lados, "")
    return esq.strip(" .,"), dir_.strip(" .,"), res.strip(" .,")


def lado_mais_pesado(esq: str, dir_: str, res: str) -> int:
    """-1 = o prato da esquerda desce; 1 = o da direita; 0 = ficam iguais."""
    r = _sa(res)
    if re.search(r"igua|mesmo|equilibr|empat|nenhum", r):
        return 0
    if "esquerd" in r:
        return -1
    if "direit" in r:
        return 1
    if r:
        def cita(lado: str) -> bool:
            return any(w in r for w in re.findall(r"[a-z]{3,}", _sa(lado))
                       if w not in ("mais", "pesado", "pesada", "leve", "que", "com", "sem", "kg"))
        leve = "leve" in r or "menos" in r
        if cita(esq) and not cita(dir_):
            return 1 if leve else -1
        if cita(dir_) and not cita(esq):
            return -1 if leve else 1
    ke, kd = _kg(esq), _kg(dir_)
    if ke is not None and kd is not None:
        return 0 if abs(ke - kd) < 1e-9 else (-1 if ke > kd else 1)
    return -1


def detalhe_da_fala(nome: str, fala: str) -> str:
    """3.3: sem detalhe no roteiro, tira da própria fala o que o experimento mostra."""
    f = re.sub(r"[*_]", "", fala or "")
    if nome == "balanca":
        m = re.search(r"(?i)([\wÀ-ú ,.]{2,60}?)\s+(?:contra|vs\.?|versus|ou)\s+([\wÀ-ú ,.]{2,60}?)(?:[?!.;:]|$|,)", f)
        if not m:
            m = re.search(r"(?i)(?:entre|pesar)\s+([\wÀ-ú ,.]{2,60}?)\s+e\s+([\wÀ-ú ,.]{2,60}?)(?:[?!.;:]|$|,)", f)
        if m:
            esq_t = m.group(1).replace(",", " ").split()[-5:]
            # o lado esquerdo começa no artigo, no número ou no nome (tira "se pusermos", "coloque"...)
            ini = next((i for i, w in enumerate(esq_t) if _sa(w) in ("a", "o", "um", "uma", "os", "as") or
                        w[:1].isdigit() or (w[:1].isupper() and i > 0)), 0)
            esq_t = esq_t[ini:] or esq_t[-2:]
            dir_t = []
            for w in m.group(2).replace(",", " ").split()[:5]:
                if _sa(w) in ("na", "no", "em", "da", "do", "para", "pra", "que", "e", "qual", "quem"):
                    break
                dir_t.append(w)
            res = ""
            if re.search(r"(?i)mesmo peso|pesam igual|iguais|empate", f):
                res = "iguais"
            else:
                mm = re.search(r"(?i)([\wÀ-ú]+)\s+(?:é|fica|pesa)\s+mais\s+(pesad[oa]|leve)", f)
                if mm:
                    res = f"{mm.group(1)} mais {mm.group(2)}"
            if esq_t and dir_t:
                return f"{' '.join(esq_t)} contra {' '.join(dir_t)}" + (f" | {res}" if res else "")
        return ""
    if nome == "prisma":
        return " ".join(w for w in ("laser", "dois prismas", "gota", "chuva", "sol", "violeta", "vermelho", "azul",
                                    "verde", "amarelo", "gira", "volta", "junta") if w in _sa(f))
    return numero_com_unidade(f)


def _icone_de(texto: str, tam: int, fase: int = 0) -> Image.Image | None:
    """O desenho (de fabrica_cenas) da coisa citada, ou None."""
    try:
        import fabrica_cenas as FC
        ics = [ic for _p, ic in FC._achar(texto or "", FC._T_ICONES)
               if ic not in ("interrogacao", "exclamacao", "check", "xis", "multidao")]
        return FC.icone(ics[0], int(tam), fase) if ics else None
    except Exception:  # noqa: BLE001
        return None


def _rotulo_curto(texto: str) -> str:
    """'1 kg de algodão' -> 'ALGODÃO' (o nome da coisa, curto)."""
    pals = [w for w in re.findall(r"[A-Za-zÀ-ú]{3,}", texto or "")
            if _sa(w) not in ("quilo", "quilos", "gramas", "grama", "toneladas", "tonelada", "uma", "dos", "das", "com")]
    return (pals[-1] if pals else (texto or "?"))[:9].upper()


def _balanca(T: Tela, t: float, dur: float, ta: float, rnd: random.Random, det: str, fonte: Any) -> None:
    """3.3: cada prato com a coisa que a fala compara (o ícone dela, ou um peso com o nome); o braço inclina para o
    lado mais pesado (ou fica reto quando são iguais) e o número de cada lado aparece se a fala tiver."""
    cx = 320
    T.sombra(cx, 220)
    T.rr(cx - 90, BASE - 30, cx + 90, BASE - 4, 10, (120, 96, 80), 5)
    T.traco([(cx, BASE - 30), (cx, BASE - 360)], 18, (150, 124, 104), 5)
    esq, dir_, res = lados_balanca(det)
    antigo = not esq and not dir_
    lado = -1 if antigo else lado_mais_pesado(esq, dir_, res)
    alvo = 14.0 * (-lado)                       # ângulo positivo: o prato da esquerda desce
    if t < ta + 0.35:
        ang = 0.0
    else:
        u = t - ta - 0.35
        ang = alvo * (1 - math.exp(-3.2 * u) * math.cos(9 * u)) if alvo else 6 * math.exp(-3.0 * u) * math.sin(9 * u)
    a = math.radians(ang)
    L = 210
    pe = (cx - L * math.cos(a), BASE - 360 + L * math.sin(a))
    pd = (cx + L * math.cos(a), BASE - 360 - L * math.sin(a))
    T.traco([pe, pd], 16, (236, 196, 80), 5)
    T.el(cx, BASE - 360, 16, 16, (236, 196, 80), 5)
    for (px, py), lado_p in ((pe, -1), (pd, 1)):
        prato_y = py + 170
        T.ln([(px, py), (px - 64, prato_y)], 4, TINTA)
        T.ln([(px, py), (px + 64, prato_y)], 4, TINTA)
        T.el(px, prato_y, 84, 16, (220, 226, 236), 5)
        if antigo:
            if lado_p == -1:                                 # o desenho de antes: o peso contra a pena
                if t >= ta:
                    q = min(1.0, (t - ta) / 0.35)
                    yy = (prato_y - 300) + 280 * q * q
                    T.rr(px - 38, yy - 46, px + 38, min(yy + 10, prato_y - 6), 10, (90, 96, 112), 5)
                    T.rr(px - 14, yy - 64, px + 14, yy - 44, 6, (90, 96, 112), 4)
                    T.texto(px, yy - 18, "1kg", 26, (255, 255, 255), fonte)
            else:
                fx, fy = px, prato_y - 28 + 4 * math.sin(t * 3)
                T.pol([(fx - 50, fy + 10), (fx - 10, fy - 18), (fx + 46, fy - 22), (fx + 10, fy + 6)], (250, 250, 255), 3)
                T.ln([(fx - 56, fy + 14), (fx + 44, fy - 20)], 3, (180, 180, 200))
            continue
        coisa = esq if lado_p == -1 else dir_
        quando = ta - 0.25 if lado_p == -1 else ta - 0.05     # as duas coisas caem nos pratos, uma de cada vez
        if t < quando:
            continue
        q = min(1.0, (t - quando) / 0.35)
        yy = (prato_y - 250) + 230 * q * q
        spr = _icone_de(coisa, 120, int(t * 10) % 16)
        if spr is not None:
            T.imagem(spr, px, yy - 62, 116)
        else:                                               # sem desenho: um peso com o nome
            T.rr(px - 54, yy - 92, px + 54, yy - 12, 12, (90, 96, 112), 5)
            T.rr(px - 16, yy - 110, px + 16, yy - 90, 6, (90, 96, 112), 4)
            T.texto(px, yy - 52, _rotulo_curto(coisa), 22, (255, 255, 255), fonte)
        num = numero_com_unidade(coisa)
        if num and t >= ta + 0.2:
            T.selo(px, prato_y + 52, num.upper(), 26, fonte)
    if not antigo and t >= ta + 0.9 and res:
        T.selo(cx, BASE - 430, ("IGUAIS" if lado == 0 else res.upper())[:22], 28, fonte,
               cor=(120, 230, 150) if lado == 0 else (255, 214, 72))


_CORES_ARCO = [("vermelho", (255, 60, 60)), ("laranja", (255, 150, 40)), ("amarelo", (255, 230, 60)),
               ("verde", (80, 220, 100)), ("azul", (60, 160, 255)), ("anil", (90, 80, 230)), ("violeta", (170, 80, 220))]


def _fonte_de_luz(T: Tela, qual: str, cx: float, cy: float, t: float) -> None:
    if qual == "sol":
        T.el(cx, cy, 52, 52, (255, 210, 60), 5)
        for k in range(10):
            a = k * math.pi / 5 + t * 0.6
            T.ln([(cx + 62 * math.cos(a), cy + 62 * math.sin(a)), (cx + 84 * math.cos(a), cy + 84 * math.sin(a))], 7,
                 (255, 210, 60))
    elif qual == "laser":
        T.rr(cx - 70, cy - 22, cx + 50, cy + 22, 8, (60, 64, 80), 5)
        T.rr(cx + 44, cy - 12, cx + 66, cy + 12, 4, (200, 40, 40), 4)
    else:                                                   # a lanterna
        T.rr(cx - 60, cy - 34, cx + 60, cy + 34, 12, (70, 76, 96), 5)
        T.rr(cx + 52, cy - 46, cx + 80, cy + 46, 8, (180, 186, 200), 5)


def _prisma(T: Tela, t: float, dur: float, ta: float, rnd: random.Random, det: str, fonte: Any) -> None:
    """3.3: o prisma muda com a fala: luz branca vira arco-íris; laser (uma cor só) não se divide; dois prismas
    juntam as cores de volta; a gota de chuva faz o arco-íris no céu; a cor citada fica em destaque; a fonte de luz
    segue a fala (sol, lanterna ou laser) e o prisma pode girar, com o leque acompanhando."""
    d = _sa(det)
    if "gota" in d or "chuva" in d:
        _gota_arco(T, t, ta, fonte, d)
        return
    luz = "sol" if re.search(r"\bsol\b", d) else ("laser" if "laser" in d else "lanterna")
    uma_cor = "laser" in d or "uma cor" in d
    dois = "dois prismas" in d or "volta" in d or "junta" in d
    gira = "gira" in d
    destaque = next((nome for nome, _c in _CORES_ARCO if nome in d), "")
    cx, cy = (250 if dois else 330), BASE - 140
    T.sombra(cx, 120)
    lx = 80 if luz != "sol" else 90
    ly = cy if luz != "sol" else cy - 230
    _fonte_de_luz(T, luz, lx, ly, t)
    giro = math.radians(10 * math.sin(max(0.0, t - ta) * 2.2)) if gira else 0.0
    tri0 = [(-110, 130), (0, -110), (110, 130)]
    tri = [(cx + x * math.cos(giro) - y * math.sin(giro), cy + x * math.sin(giro) + y * math.cos(giro)) for x, y in tri0]
    cor_feixe = (255, 70, 70, 235) if uma_cor else (255, 255, 240, 230)
    if t >= ta:
        p = _ease((t - ta) / 0.4)
        x0, y0 = (lx + 70, ly) if luz != "sol" else (lx + 40, ly + 50)
        x1, y1 = cx - 70, cy
        T.pol([(x0, y0 - 14), (x0, y0 + 14), (x0 + (x1 - x0) * p, y0 + (y1 - y0) * p + 7),
               (x0 + (x1 - x0) * p, y0 + (y1 - y0) * p - 7)], cor_feixe)
        if p >= 0.99:
            q = _ease((t - ta - 0.4) / 0.5)
            ox, oy = cx + 40, cy - 6
            if uma_cor:                                     # o laser atravessa sem se dividir (só desvia)
                comp = 300 * q
                a0 = math.radians(-8) + giro
                T.pol([(ox, oy - 6), (ox, oy + 6), (ox + comp * math.cos(a0), oy + comp * math.sin(a0) + 6),
                       (ox + comp * math.cos(a0), oy + comp * math.sin(a0) - 6)], (255, 70, 70, 235))
            else:
                abre = 6.5 if not dois else 4.0
                comp = (170 if dois else 300) * q
                for i, (nome, c) in enumerate(_CORES_ARCO):
                    a0 = math.radians(-14 + i * abre) + giro * 1.6
                    a1 = math.radians(-14 + (i + 1) * abre) + giro * 1.6
                    alfa = 235 if (not destaque or nome == destaque) else 90
                    T.pol([(ox, oy), (ox + comp * math.cos(a0), oy + comp * math.sin(a0)),
                           (ox + comp * math.cos(a1), oy + comp * math.sin(a1))], c + (alfa,))
                if destaque and q > 0.6:
                    i = [n for n, _c in _CORES_ARCO].index(destaque)
                    a = math.radians(-14 + (i + 0.5) * abre) + giro * 1.6
                    T.selo(min(LW - 90, ox + (comp + 30) * math.cos(a) - 30), oy + (comp + 30) * math.sin(a) - 40,
                           destaque.upper(), 26, fonte, cor=_CORES_ARCO[i][1])
                if dois and q >= 0.99:                      # o 2º prisma (de cabeça para baixo) junta as cores
                    cx2 = cx + 230
                    tri2 = [(cx2 - 100, cy - 120), (cx2 + 100, cy - 120), (cx2, cy + 110)]
                    r = _ease((t - ta - 0.9) / 0.5)
                    if r > 0:
                        T.pol([(cx2 + 40, cy - 8), (cx2 + 40, cy + 8), (cx2 + 40 + 150 * r, cy + 4),
                               (cx2 + 40 + 150 * r, cy - 4)], (255, 255, 240, 235))
                    T.pol(tri2, (200, 236, 255, 150), 5)
    T.pol(tri, (200, 236, 255, 150), 5)
    T.ln([(tri[0][0] + 50, tri[0][1] - 30), (tri[1][0] - 10, tri[1][1] + 50)], 7, (255, 255, 255, 160))


def _gota_arco(T: Tela, t: float, ta: float, fonte: Any, d: str) -> None:
    """A gota de chuva fazendo o arco-íris no céu: o sol atrás, a gota grande e o arco aparecendo."""
    cx, cy = 320, BASE - 260
    _fonte_de_luz(T, "sol", 90, 120, t)
    q = _ease((t - ta) / 0.8) if t >= ta else 0.0
    for i, (_nome, c) in enumerate(_CORES_ARCO):
        r = 250 - i * 14
        if q > 0:
            T.arco(cx + 60, BASE + 40, r, r, 180, 180 + 180 * q, c + (235,), 13)
    T.el(cx - 30, cy + 40, 52, 66, (170, 220, 255, 210), 5)
    T.pol([(cx - 76, cy + 30), (cx - 30, cy - 70), (cx + 16, cy + 30)], (170, 220, 255, 210))
    T.el(cx - 46, cy + 20, 12, 18, (255, 255, 255, 200))


def _pendulo(T: Tela, t: float, dur: float, ta: float, rnd: random.Random, det: str, fonte: Any) -> None:
    cx, top = 320, BASE - 470
    T.sombra(cx, 170)
    T.rr(cx - 150, BASE - 28, cx + 150, BASE - 4, 8, (120, 96, 80), 5)
    T.traco([(cx - 130, BASE - 28), (cx - 130, top)], 14, (150, 156, 176), 5)
    T.traco([(cx - 130, top), (cx + 20, top)], 14, (150, 156, 176), 5)
    L = 330
    if t < ta:
        ang = 38.0
    else:
        u = t - ta
        ang = 38 * math.exp(-0.15 * u) * math.cos(2 * math.pi * u / 1.6)
    for j in range(1, 6):                              # rastro
        if t - j * 0.05 < ta:
            break
        u = t - j * 0.05 - ta
        aj = math.radians(38 * math.exp(-0.15 * u) * math.cos(2 * math.pi * u / 1.6))
        T.el(cx + L * math.sin(aj), top + L * math.cos(aj), 34, 34, (255, 200, 80, int(90 * (1 - j / 6))))
    a = math.radians(ang)
    bx, by = cx + L * math.sin(a), top + L * math.cos(a)
    T.ln([(cx, top), (bx, by)], 8, TINTA)
    T.ln([(cx, top), (bx, by)], 4, (230, 234, 244))
    T.el(bx, by, 36, 36, (255, 186, 60), 5)
    T.el(bx - 10, by - 12, 10, 8, (255, 240, 190))


def _queda(T: Tela, t: float, dur: float, ta: float, rnd: random.Random, det: str, fonte: Any) -> None:
    cx, top = 320, BASE - 520
    T.sombra(cx, 160)
    T.rr(cx - 160, BASE - 26, cx + 160, BASE - 4, 8, (120, 96, 80), 5)
    T.traco([(cx - 150, BASE - 26), (cx - 150, top)], 14, (150, 156, 176), 5)
    T.traco([(cx - 150, top), (cx + 120, top)], 14, (150, 156, 176), 5)
    queda = BASE - 30 - (top + 60)
    if t < ta:
        y = 0.0
    else:
        u = t - ta
        tq = 0.42
        y = queda * min(1.0, (u / tq) ** 2)
        if u > tq:                                     # quicam juntas
            y = queda - 60 * abs(math.sin(math.pi * min(1.0, (u - tq) / 0.35))) * math.exp(-(u - tq) * 2)
    esq_d, dir_d, _res = lados_balanca(det) if re.search(r"(?i)\b(e|contra|ou|x)\b", det or "") else ("", "", "")
    sprs = [_icone_de(esq_d, 92) if esq_d else None, _icone_de(dir_d, 60) if dir_d else None]
    for k, (x, r, cor) in enumerate(((cx - 40, 46, (90, 96, 120)), (cx + 80, 24, (255, 120, 80)))):
        yy = top + 60 + y - r + 24
        if sprs[k] is not None:                         # 3.3: as coisas que a fala cita, no lugar das bolas
            T.imagem(sprs[k], x, yy, r * 2.1)
            continue
        if t >= ta and y < queda - 5:
            for j in range(1, 4):
                T.ln([(x - r * 0.5, yy - r - j * 26), (x - r * 0.5, yy - r - j * 26 - 14)], 4, (255, 255, 255, 120))
                T.ln([(x + r * 0.5, yy - r - j * 26), (x + r * 0.5, yy - r - j * 26 - 14)], 4, (255, 255, 255, 120))
        T.el(x, yy, r, r, cor, 5)
        T.el(x - r * 0.35, yy - r * 0.35, r * 0.25, r * 0.2, (255, 255, 255, 160))
    if t < ta:                                         # a garra que segura as duas
        T.rr(cx - 100, top + 6, cx + 120, top + 30, 6, (200, 206, 220), 4)


def _foguete(T: Tela, t: float, dur: float, ta: float, rnd: random.Random, det: str, fonte: Any) -> None:
    cx = 320
    T.sombra(cx, 150)
    T.rr(cx - 120, BASE - 30, cx + 120, BASE - 4, 8, (110, 116, 132), 5)
    if t < ta:                                         # contagem
        resta = ta - t
        n = min(3, int(math.ceil(resta / (ta / 3)))) if ta > 0 else 1
        e = _ease_back((ta / 3 - (resta % (ta / 3))) / 0.25)
        T.texto(cx + 200, BASE - 420, str(max(1, n)), 90 * max(0.3, e), (255, 214, 64), fonte)
        dy = 0.0
    else:
        u = t - ta
        dy = 220 * u * u * 3 + 40 * u
    yb = BASE - 34 - dy
    # fumaça e água na base
    if t >= ta:
        for i in range(18):
            t0 = ta + i * 0.05
            idade = t - t0
            if idade < 0 or idade > 1.2:
                continue
            r2 = random.Random(i * 13 + 5)
            x = cx + r2.uniform(-1, 1) * 160 * idade
            y = BASE - 40 - 30 * idade
            r = 30 + 60 * idade
            T.el(x, y, r, r * 0.7, (235, 240, 250, int(200 * (1 - idade / 1.2))))
    if yb > -300:
        # a garrafa-foguete
        T.pol([(cx - 44, yb - 60), (cx - 90, yb + 4), (cx - 44, yb - 4)], (230, 60, 70), 4)
        T.pol([(cx + 44, yb - 60), (cx + 90, yb + 4), (cx + 44, yb - 4)], (230, 60, 70), 4)
        T.rr(cx - 46, yb - 230, cx + 46, yb, 30, (190, 232, 255, 235), 5)
        T.ln([(cx - 26, yb - 200), (cx - 26, yb - 40)], 7, (255, 255, 255, 200))
        T.pol([(cx - 46, yb - 200), (cx, yb - 300), (cx + 46, yb - 200)], (230, 60, 70), 5)
        T.rr(cx - 46, yb - 150, cx + 46, yb - 100, 4, (255, 214, 64), 3)
        if t >= ta:
            for i in range(6):
                T.el(cx + rnd.uniform(-20, 20), yb + 20 + i * 18, 14 - i * 1.6, 18, (120, 200, 255, 200))


def _aquecer(T: Tela, t: float, dur: float, ta: float, rnd: random.Random, det: str, fonte: Any) -> None:
    cx = 300
    T.sombra(cx, 170)
    # tripé e o bico de bunsen
    T.traco([(cx - 110, BASE - 4), (cx - 90, BASE - 220)], 10, (110, 116, 132), 4)
    T.traco([(cx + 110, BASE - 4), (cx + 90, BASE - 220)], 10, (110, 116, 132), 4)
    T.rr(cx - 120, BASE - 232, cx + 120, BASE - 214, 6, (130, 136, 152), 4)
    T.rr(cx - 50, BASE - 26, cx + 50, BASE - 4, 8, (90, 96, 112), 4)
    T.rr(cx - 16, BASE - 110, cx + 16, BASE - 24, 5, (150, 156, 176), 4)
    for i in range(3):
        fl = 34 + 10 * math.sin(t * 14 + i * 2)
        T.pol([(cx - 22 + i * 4, BASE - 112), (cx, BASE - 112 - fl - 30 + i * 8), (cx + 22 - i * 4, BASE - 112)],
              [(80, 150, 255, 220), (140, 200, 255, 230), (220, 240, 255, 240)][i])
    k = _ease((t - ta) / 0.8) if t > ta else 0.0
    topo = _vidro_erlenmeyer(T, cx, BASE - 234, 250, 210, 0.42, _mix((90, 170, 255), (120, 200, 255), k),
                             0.3 + 1.8 * k + 0.6 * min(1.0, t / max(0.4, ta)), t, rnd)
    _fumaca(T, cx, topo - 4, t - ta, k, (244, 248, 255), n=6, altura=230, vel=0.7)       # o vapor
    # termômetro do lado
    tx = 520
    T.rr(tx - 18, BASE - 330, tx + 18, BASE - 30, 18, (240, 244, 250), 5)
    T.el(tx, BASE - 40, 30, 30, (236, 60, 70), 5)
    nivel = 0.25 + 0.6 * _ease(t / max(0.5, ta + 0.8))
    T.rr(tx - 8, BASE - 40 - 280 * nivel, tx + 8, BASE - 40, 8, (236, 60, 70))


def _gelo(T: Tela, t: float, dur: float, ta: float, rnd: random.Random, det: str, fonte: Any) -> None:
    cx = 320
    T.sombra(cx, 190)
    p = _ease((t - ta) / max(1.0, dur - ta)) if t > ta else 0.0
    T.el(cx, BASE - 16, 190, 26, (220, 226, 238), 5)
    T.el(cx, BASE - 20, 70 + 110 * p, 12 + 8 * p, (140, 210, 255, 200))
    lado = 170 * (1 - 0.65 * p)
    h = lado * (1 - 0.25 * p)
    x0, y1 = cx - lado / 2, BASE - 24
    T.pol([(x0, y1), (x0, y1 - h), (x0 + lado * 0.25, y1 - h - lado * 0.2), (x0 + lado * 1.25, y1 - h - lado * 0.2),
           (x0 + lado * 1.25, y1 - lado * 0.2), (x0 + lado, y1)], (180, 226, 255, 235), 5)
    T.pol([(x0, y1 - h), (x0 + lado * 0.25, y1 - h - lado * 0.2), (x0 + lado * 1.25, y1 - h - lado * 0.2),
           (x0 + lado, y1 - h)], (220, 244, 255, 240))
    T.ln([(x0 + lado, y1 - h), (x0 + lado, y1)], 4, (120, 180, 230))
    T.ln([(x0 + 16, y1 - h + 18), (x0 + 16, y1 - 20)], 6, (255, 255, 255, 170))
    if p > 0:
        for i in range(4):
            fase = (t * 1.3 + i / 4) % 1.0
            gx = x0 + lado * (0.2 + 0.25 * i)
            T.el(gx, y1 - h * (1 - fase) + 6, 7, 10, (140, 210, 255, 220))


def _balao(T: Tela, t: float, dur: float, ta: float, rnd: random.Random, det: str, fonte: Any) -> None:
    cx = 320
    T.sombra(cx, 160)
    k = _ease((t - ta) / max(1.0, (dur - ta) * 0.8)) if t > ta else 0.08 * min(1.0, t / max(0.3, ta))
    topo = _vidro_erlenmeyer(T, cx, BASE - 4, 230, 230, 0.36, (240, 236, 220), 0.6 + 1.2 * k, t, rnd)
    r = 34 + 120 * k
    by = topo - r * 0.95
    bal = 3 * math.sin(t * 2)
    T.pol([(cx - 26, topo + 6), (cx - 18, topo - 26), (cx + 18, topo - 26), (cx + 26, topo + 6)], (236, 60, 110), 4)
    T.el(cx + bal, by, r * 0.92, r, (236, 60, 110), 5)
    T.el(cx + bal - r * 0.35, by - r * 0.4, r * 0.18, r * 0.24, (255, 190, 210, 220))


def _planta(T: Tela, t: float, dur: float, ta: float, rnd: random.Random, det: str, fonte: Any) -> None:
    cx = 320
    T.sombra(cx, 150)
    T.pol([(cx - 110, BASE - 170), (cx + 110, BASE - 170), (cx + 80, BASE - 4), (cx - 80, BASE - 4)], (214, 110, 70), 5)
    T.rr(cx - 124, BASE - 196, cx + 124, BASE - 160, 8, (228, 126, 82), 5)
    T.el(cx, BASE - 196, 108, 12, (110, 74, 52))
    g = _ease((t - ta * 0.5) / max(1.0, dur - ta * 0.5)) if t > ta * 0.5 else 0.0
    alt = 40 + 300 * g
    pts = [(cx + 14 * math.sin(i * 0.7 + t * 1.5) * (i / 8), BASE - 196 - alt * i / 8) for i in range(9)]
    T.traco(pts, 12, (90, 190, 80), 4)
    for j in range(4):
        if g * 4 > j + 0.3:
            fy = 0.25 + 0.2 * j
            x, y = pts[int(fy * 8)]
            e = _ease_back(min(1.0, g * 4 - j - 0.3))
            lado = -1 if j % 2 == 0 else 1
            T.pol([(x, y), (x + lado * 70 * e, y - 30 * e), (x + lado * 90 * e, y - 6 * e), (x + lado * 40 * e, y + 14 * e)],
                  (110, 210, 90), 4)
    if g > 0.85:
        x, y = pts[-1]
        e = _ease_back((g - 0.85) / 0.15)
        for i in range(6):
            a = i * math.pi / 3
            T.el(x + 24 * e * math.cos(a), y + 24 * e * math.sin(a), 16 * e, 16 * e, (255, 120, 170), 3)
        T.el(x, y, 14 * e, 14 * e, (255, 214, 64), 3)


def _atomo(T: Tela, t: float, dur: float, ta: float, rnd: random.Random, det: str, fonte: Any) -> None:
    cx, cy = 320, BASE - 260
    T.sombra(cx, 130)
    T.rr(cx - 100, BASE - 30, cx + 100, BASE - 4, 8, (92, 70, 58), 5)
    T.traco([(cx, BASE - 30), (cx, cy + 40)], 10, (150, 156, 176), 4)
    e = _ease_back(t / 0.5)
    for a in (0, 60, -60):
        pts = []
        for i in range(41):
            th = 2 * math.pi * i / 40
            x0, y0 = 200 * e * math.cos(th), 70 * e * math.sin(th)
            c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
            pts.append((cx + x0 * c - y0 * s, cy + x0 * s + y0 * c))
        T.ln(pts, 5, (120, 210, 255))
    for i, (dx, dy, cor) in enumerate(((-14, -8, (255, 107, 93)), (12, -12, (168, 163, 153)), (14, 10, (255, 107, 93)),
                                       (-12, 12, (168, 163, 153)), (0, 0, (255, 107, 93)))):
        T.el(cx + dx * e, cy + dy * e, 20 * e, 20 * e, cor, 4)
    for k, a in enumerate((0, 60, -60)):
        th = t * (2.6 + 0.4 * k) + k * 2
        x0, y0 = 200 * e * math.cos(th), 70 * e * math.sin(th)
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        x, y = cx + x0 * c - y0 * s, cy + x0 * s + y0 * c
        T.el(x, y, 22, 22, (71, 166, 255, 80))
        T.el(x, y, 12, 12, (71, 166, 255), 4)


def _microscopio(T: Tela, t: float, dur: float, ta: float, rnd: random.Random, det: str, fonte: Any) -> None:
    cx = 200
    T.sombra(cx, 130)
    T.rr(cx - 100, BASE - 34, cx + 100, BASE - 4, 10, (70, 76, 96), 5)
    T.traco([(cx + 40, BASE - 34), (cx + 60, BASE - 200), (cx + 20, BASE - 300)], 34, (230, 234, 242), 5)
    T.rr(cx - 70, BASE - 140, cx + 40, BASE - 120, 5, (70, 76, 96), 4)
    T.traco([(cx - 20, BASE - 160), (cx + 30, BASE - 330)], 30, (70, 76, 96), 5)
    T.traco([(cx + 30, BASE - 330), (cx + 44, BASE - 380)], 22, (70, 76, 96), 4)
    if t >= ta:                                       # o "zoom": um balão mostrando as células
        e = _ease_back((t - ta) / 0.45)
        bx, by, r = 420, BASE - 380, 170 * e
        T.ln([(cx + 50, BASE - 360), (bx - r * 0.7, by + r * 0.4)], 4, (255, 255, 255, 150))
        T.el(bx, by, r, r, (200, 240, 210), 6)
        for i in range(6):
            r2 = random.Random(i * 5 + 2)
            ox = bx + r * 0.55 * math.cos(i * 1.1 + t * 0.6 * r2.uniform(0.6, 1.2))
            oy = by + r * 0.5 * math.sin(i * 1.7 + t * 0.5 * r2.uniform(0.6, 1.2))
            rr = r * r2.uniform(0.16, 0.24)
            T.el(ox, oy, rr * (1 + 0.08 * math.sin(t * 4 + i)), rr, (120, 210, 140, 230), 3)
            T.el(ox + rr * 0.2, oy - rr * 0.1, rr * 0.35, rr * 0.35, (60, 140, 90))


def _cronometro(T: Tela, t: float, dur: float, ta: float, rnd: random.Random, det: str, fonte: Any) -> None:
    cx, cy = 320, BASE - 210
    T.sombra(cx, 150)
    T.rr(cx - 22, cy - 230, cx + 22, cy - 190, 8, (180, 186, 200), 4)
    T.el(cx, cy, 190, 190, (236, 60, 70), 6)
    T.el(cx, cy, 160, 160, (250, 250, 252), 5)
    for i in range(12):
        a = i * math.pi / 6
        T.ln([(cx + 140 * math.cos(a), cy + 140 * math.sin(a)), (cx + 152 * math.cos(a), cy + 152 * math.sin(a))], 6, TINTA)
    seg = max(0.0, t - ta)
    m = _RE_NUM_UN.search(det or "")
    if m and _sa(m.group(2)).startswith(("s", "seg", "min")):        # 3.3: conta até o tempo que a fala diz
        alvo_s = float(m.group(1).replace(",", ".")) * (60 if _sa(m.group(2)).startswith("min") else 1)
        seg = min(alvo_s, seg * max(1.0, alvo_s / 2.5))
    a = -math.pi / 2 + seg * 2 * math.pi / 5
    T.ln([(cx, cy), (cx + 130 * math.cos(a), cy + 130 * math.sin(a))], 8, (236, 60, 70))
    T.el(cx, cy, 14, 14, TINTA)
    T.texto(cx, cy + 70, f"{seg:04.1f}s", 40, (255, 255, 255), fonte)


DESENHOS: dict[str, Callable] = {"ima": _ima, "vulcao": _vulcao, "circuito": _circuito, "bequer": _bequer,
                                 "balanca": _balanca, "prisma": _prisma, "pendulo": _pendulo, "queda": _queda,
                                 "foguete": _foguete, "aquecer": _aquecer, "gelo": _gelo, "balao": _balao,
                                 "planta": _planta, "atomo": _atomo, "microscopio": _microscopio,
                                 "cronometro": _cronometro}

_FONTE: list[Any] = [None]


def usar_fonte(fn: Any) -> None:
    """fn(tamanho) -> fonte do PIL (a mesma das legendas)."""
    _FONTE[0] = fn


def quadro(ex: Any, t: float, dur: float, semente: int = 1, esc: float = 1.0) -> Image.Image:
    """O experimento sozinho (RGBA, LW x LH vezes esc, com o tampo da bancada em y = BASE * esc)."""
    nome = getattr(ex, "nome", "bequer")
    det = getattr(ex, "detalhe", "")
    T = Tela()
    entra = _ease_back(t / 0.35)
    fn = DESENHOS.get(nome, _bequer)
    ta = momento_auge(ex, dur)
    fn(T, t, dur, ta, random.Random(semente * 17 + 3), det, _FONTE[0])
    if nome not in ("balanca", "prisma", "cronometro") and t >= ta + 0.15:   # 3.3: o número que a fala diz
        num = numero_com_unidade(det)
        if num:
            T.selo(LW / 2, 70, num.upper(), 34, _FONTE[0])
    im = T.final(esc)
    if entra < 0.999:                                   # entra crescendo de baixo para cima
        e = max(0.05, entra)
        lw, lh, base = im.width, im.height, BASE * esc
        w, h = max(1, int(lw * e)), max(1, int(lh * e))
        pequeno = im.resize((w, h), Image.BILINEAR)
        im = Image.new("RGBA", (lw, lh), (0, 0, 0, 0))
        im.paste(pequeno, ((lw - w) // 2, int(base - base * e)))        # cópia direta (a tela está vazia)
    return im


ESCALA_BANCADA = 1.15            # o experimento fica um pouco maior que o desenho original


def desenhar(fr: Image.Image, ex: Any, t: float, dur: float, cx: float, base_y: float, semente: int = 1,
             esc: float = ESCALA_BANCADA) -> None:
    """Cola o experimento no quadro, com o tampo da bancada (BASE) em base_y e centrado em cx."""
    im = quadro(ex, t, dur, semente, esc)
    fr.paste(im, (int(cx - im.width / 2), int(base_y - BASE * esc)), im)


def folha(destino: Any, fonte_fn: Any = None) -> Any:
    """Uma folha com todos os experimentos (para conferir)."""
    usar_fonte(fonte_fn)
    cols = 4
    nomes = list(DESENHOS)
    lin = math.ceil(len(nomes) / cols)
    out = Image.new("RGB", (cols * 330, lin * 380), (24, 32, 56))
    d = ImageDraw.Draw(out)
    f = fonte_fn(24) if fonte_fn else None
    rotulos = {"ima": "ímã", "vulcao": "vulcão", "bequer": "béquer", "balanca": "balança", "pendulo": "pêndulo",
               "atomo": "átomo", "microscopio": "microscópio", "cronometro": "cronômetro", "balao": "balão"}
    for i, n in enumerate(nomes):
        ex = Experimento(n, "azul vira rosa" if n == "bequer" else "")
        im = quadro(ex, 2.6, 4.0, 3).resize((LW // 2, LH // 2), Image.LANCZOS)
        c, li = i % cols, i // cols
        out.paste(im, (c * 330 + 5, li * 380), im)
        d.text((c * 330 + 165, li * 380 + 360), rotulos.get(n, n), fill=(230, 236, 245), anchor="mm", font=f)
    out.save(destino)
    return destino
