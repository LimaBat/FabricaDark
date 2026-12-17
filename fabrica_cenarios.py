#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
==================================================================
  FÁBRICA DARK — os cenários das cenas animadas na tela toda (2.2)

  O mesmo acabamento dos experimentos e dos bonecos: contorno grosso escuro, sombra chapada (luz vindo de
  cima, à esquerda), brilhos e camadas (longe, meio e perto). Desenhado uma vez por cena, em 2x, e reduzido.
  O que se mexe (estrelas piscando, nuvens, ondas, neve...) continua no fabrica_cenas._cenario.

  Cenários: espaco, noite, ceu, mar, cidade, natureza, gelo, calor, laboratorio, lousa e fundo.
  3.5: cozinha, corpo (por dentro, com os vasos e os glóbulos) e quarto (dentro de casa).
  3.7: fundo do mar, caverna, tempestade, hospital, estrada, mundo microscópico, vulcão, montanha, indústria,
  pré-história e cidade do futuro.
  `sem`: os desenhos que já aparecem como item da cena (ex.: "lua") não entram de enfeite no cenário.
==================================================================
"""
from __future__ import annotations

import math
import random
from pathlib import Path
from typing import Any, Sequence

from PIL import Image, ImageDraw, ImageFilter
import fabrica_texto as FTX  # noqa: F401  (3.3: texto seguro e centralizado no Pillow)

TINTA = (36, 22, 44)
K = 2


def _mix(a: tuple, b: tuple, k: float) -> tuple:
    k = max(0.0, min(1.0, k))
    return tuple(int(a[i] + (b[i] - a[i]) * k) for i in range(3))


class Pincel:
    """Desenha em 2x numa tela RGB (com mistura das cores translúcidas)."""

    def __init__(self, w: int, h: int, cima: tuple, baixo: tuple, ate: float | None = None):
        self.w, self.h = w, h
        g = Image.linear_gradient("L").resize((w * K, int((ate or h) * K)))
        topo = Image.composite(Image.new("RGB", g.size, baixo), Image.new("RGB", g.size, cima), g)
        self.im = Image.new("RGB", (w * K, h * K), baixo)
        self.im.paste(topo, (0, 0))
        self.d = ImageDraw.Draw(self.im, "RGBA")

    # ---- formas com contorno
    def pol(self, pts: Sequence[tuple[float, float]], fill: Any, b: float = 0, cor_b: Any = TINTA) -> None:
        p2 = [(x * K, y * K) for x, y in pts]
        if b:
            self.d.line(p2 + [p2[0]], fill=cor_b, width=int(b * K * 2), joint="curve")
            r = b * K
            for x, y in p2:
                self.d.ellipse([x - r, y - r, x + r, y + r], fill=cor_b)
        self.d.polygon(p2, fill=fill)

    def el(self, cx: float, cy: float, rx: float, ry: float, fill: Any, b: float = 0, cor_b: Any = TINTA) -> None:
        if b:
            self.d.ellipse([(cx - rx - b) * K, (cy - ry - b) * K, (cx + rx + b) * K, (cy + ry + b) * K], fill=cor_b)
        self.d.ellipse([(cx - rx) * K, (cy - ry) * K, (cx + rx) * K, (cy + ry) * K], fill=fill)

    def rr(self, x0: float, y0: float, x1: float, y1: float, r: float, fill: Any, b: float = 0) -> None:
        if b:
            self.d.rounded_rectangle([(x0 - b) * K, (y0 - b) * K, (x1 + b) * K, (y1 + b) * K], radius=(r + b) * K,
                                     fill=TINTA)
        self.d.rounded_rectangle([x0 * K, y0 * K, x1 * K, y1 * K], radius=max(0, r) * K, fill=fill)

    def ln(self, pts: Sequence[tuple[float, float]], w: float, cor: Any) -> None:
        p2 = [(x * K, y * K) for x, y in pts]
        self.d.line(p2, fill=cor, width=max(1, int(w * K)), joint="curve")
        r = w * K / 2
        for x, y in (p2[0], p2[-1]):
            self.d.ellipse([x - r, y - r, x + r, y + r], fill=cor)

    def traco(self, pts: Sequence[tuple[float, float]], w: float, cor: Any, b: float = 4) -> None:
        self.ln(pts, w + 2 * b, TINTA)
        self.ln(pts, w, cor)

    # ---- peças
    def morro(self, y: float, amp: float, periodo: float, fase: float, cor: Any, b: float = 5,
              sombra: Any = None) -> list[tuple[float, float]]:
        """Um morro que atravessa a tela (topo ondulado em y) até o pé da tela."""
        pts = []
        x = -40.0
        while x <= self.w + 40:
            pts.append((x, y - amp * (0.5 + 0.5 * math.sin(x / periodo + fase)) - amp * 0.25 * math.sin(x / (periodo * 0.43) + fase * 2)))
            x += 20
        self.pol(pts + [(self.w + 40, self.h + 40), (-40, self.h + 40)], cor, b)
        if sombra is not None:                      # faixa de sombra logo abaixo do topo
            fundo = [(px, py + 34) for px, py in pts]
            self.pol(pts[::-1] + fundo, sombra)
        return pts

    def nuvem(self, cx: float, cy: float, s: float, cor: tuple = (255, 255, 255), b: float = 5) -> None:
        bolas = [(-0.55, 0.12, 0.42), (-0.12, -0.18, 0.55), (0.38, -0.05, 0.46), (0.75, 0.18, 0.33)]
        for bx, by, br in bolas:
            self.el(cx + bx * s, cy + by * s, br * s + b, br * s + b, TINTA)
        self.rr(cx - 0.9 * s - b, cy + 0.05 * s, cx + 1.05 * s + b, cy + 0.48 * s + b, 0.2 * s, TINTA)
        for bx, by, br in bolas:
            self.el(cx + bx * s, cy + by * s, br * s, br * s, cor)
        self.rr(cx - 0.9 * s, cy + 0.05 * s, cx + 1.05 * s, cy + 0.48 * s, 0.2 * s, cor)
        self.rr(cx - 0.8 * s, cy + 0.3 * s, cx + 0.98 * s, cy + 0.46 * s, 0.08 * s, _mix(cor, (150, 180, 230), 0.35))
        self.el(cx - 0.25 * s, cy - 0.38 * s, 0.14 * s, 0.07 * s, (255, 255, 255))

    def brilho(self, x: float, y: float, r: float, cor: tuple = (255, 255, 255), a: int = 255) -> None:
        pts = []
        for i in range(8):
            ang = i * math.pi / 4
            rr = r if i % 2 == 0 else r * 0.28
            pts.append((x + rr * math.cos(ang), y + rr * math.sin(ang)))
        self.pol(pts, cor + (a,))

    def arvore(self, x: float, y: float, s: float, cor: tuple = (70, 170, 80)) -> None:
        self.rr(x - 0.12 * s, y - 0.75 * s, x + 0.12 * s, y, 0.05 * s, (128, 86, 52), 4)
        for bx, by, br in ((-0.32, -0.95, 0.42), (0.3, -0.98, 0.44), (0.0, -1.32, 0.5)):
            self.el(x + bx * s, y + by * s, br * s + 5, br * s + 5, TINTA)
        for bx, by, br in ((-0.32, -0.95, 0.42), (0.3, -0.98, 0.44), (0.0, -1.32, 0.5)):
            self.el(x + bx * s, y + by * s, br * s, br * s, cor)
        self.el(x + 0.28 * s, y - 0.86 * s, 0.3 * s, 0.22 * s, _mix(cor, (20, 60, 30), 0.35))
        self.el(x - 0.14 * s, y - 1.5 * s, 0.14 * s, 0.08 * s, _mix(cor, (255, 255, 255), 0.45))

    def lua(self, x: float, y: float, r: float) -> None:
        self.el(x, y, r, r, (250, 244, 222), 5)
        self.el(x + r * 0.35, y + r * 0.3, r * 0.62, r * 0.6, (226, 218, 196))
        self.el(x + r * 0.25, y - r * 0.05, r * 0.2, r * 0.18, (214, 206, 184), 2.5)
        self.el(x - r * 0.35, y + r * 0.35, r * 0.13, r * 0.12, (214, 206, 184), 2)
        self.el(x - r * 0.3, y - r * 0.45, r * 0.22, r * 0.1, (255, 255, 255, 200))

    def sol(self, x: float, y: float, r: float, raios: bool = True) -> None:
        if raios:
            for i in range(12):
                a = i * math.pi / 6
                p1 = (x + math.cos(a - 0.12) * r * 1.2, y + math.sin(a - 0.12) * r * 1.2)
                p2 = (x + math.cos(a) * r * 1.62, y + math.sin(a) * r * 1.62)
                p3 = (x + math.cos(a + 0.12) * r * 1.2, y + math.sin(a + 0.12) * r * 1.2)
                self.pol([p1, p2, p3], (255, 196, 60), 4)
        self.el(x, y, r, r, (255, 214, 72), 5)
        self.el(x + r * 0.25, y + r * 0.25, r * 0.7, r * 0.7, (255, 190, 50))
        self.el(x - r * 0.35, y - r * 0.35, r * 0.25, r * 0.16, (255, 246, 190))

    def final(self, w: int, h: int) -> Image.Image:
        return self.im.resize((w, h), Image.LANCZOS)


def _brilhos_suaves(im: Image.Image, manchas: list[tuple[float, float, float, tuple, int]], borrao: float) -> Image.Image:
    cam = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(cam)
    for x, y, r, cor, a in manchas:
        d.ellipse([x - r, y - r, x + r, y + r], fill=cor + (a,))
    cam = cam.filter(ImageFilter.GaussianBlur(borrao))
    out = im.convert("RGBA")
    out.alpha_composite(cam)
    return out.convert("RGB")


def _estrelas(P: Pincel, rnd: random.Random, n: int, ate: float, grandes: int = 14) -> None:
    for _ in range(n):
        x, y = rnd.uniform(0, P.w), rnd.uniform(0, ate)
        r = rnd.uniform(1.2, 3.0)
        P.el(x, y, r, r, (255, 255, 255, rnd.randint(110, 255)))
    for _ in range(grandes):
        x, y = rnd.uniform(30, P.w - 30), rnd.uniform(30, ate * 0.85)
        P.el(x, y, 9, 9, (255, 255, 255, 40))
        P.brilho(x, y, rnd.uniform(10, 17), rnd.choice([(255, 255, 255), (255, 240, 180), (190, 220, 255)]))


# ====================================================================== cada cenário
def desenhar(nome: str, acento: tuple, semente: int, w: int, h: int, sem: tuple = (), pasta_lab: Path | None = None) -> Image.Image:
    rnd = random.Random(semente * 13 + 1)
    fn = CENARIOS.get(nome, _fundo)
    if nome == "laboratorio" and pasta_lab is not None:
        im = _laboratorio_foto(pasta_lab, w, h)
        if im is not None:
            return im
    return fn(rnd, acento, w, h, set(sem))


def _espaco(rnd: random.Random, acento: tuple, w: int, h: int, sem: set) -> Image.Image:
    P = Pincel(w, h, (8, 6, 30), (34, 16, 62))
    _estrelas(P, rnd, 240, h * 0.85, 18)
    if "planeta" not in sem:                       # planetinha com anel lá no alto
        x, y, r = w * 0.18, h * 0.16, 62

        def anel(a0: float, a1: float) -> list[tuple[float, float]]:
            out = []
            for i in range(25):
                th = math.radians(a0 + (a1 - a0) * i / 24)
                ex, ey = r * 2.0 * math.cos(th), r * 0.5 * math.sin(th)
                out.append((x + ex * 0.97 - ey * 0.26, y + ex * 0.26 + ey * 0.97))
            return out
        P.traco(anel(180, 360), 9, (255, 214, 150), 4)            # a metade de trás do anel
        P.el(x, y, r, r, (240, 150, 110), 5)
        P.el(x + r * 0.3, y + r * 0.25, r * 0.7, r * 0.68, (214, 118, 90))
        P.rr(x - r * 0.9, y - r * 0.22, x + r * 0.9, y - r * 0.04, 4, (255, 196, 150, 200))
        P.traco(anel(0, 180), 9, (255, 214, 150), 4)              # a da frente
        P.el(x - r * 0.4, y - r * 0.45, r * 0.25, r * 0.13, (255, 236, 210))
    # o chão de um planeta rochoso lá embaixo
    cx, cy, rx = w / 2, h * 1.42, w * 1.15
    P.el(cx, cy, rx, h * 0.6, (66, 50, 110), 6)
    P.el(cx, cy + 26, rx - 30, h * 0.6 - 10, (54, 40, 94))
    for _ in range(9):
        x = rnd.uniform(60, w - 60)
        topo = cy - math.sqrt(max(0.0, 1 - ((x - cx) / rx) ** 2)) * h * 0.6
        y = rnd.uniform(topo + 40, h - 30)
        r = rnd.uniform(26, 62)
        P.el(x, y, r, r * 0.38, (44, 32, 80), 4)
        P.el(x + r * 0.15, y + r * 0.08, r * 0.75, r * 0.24, (36, 26, 66))
    P.ln([(cx - rx * 0.55, h * 0.83 + 18), (cx, h * 0.82 + 8), (cx + rx * 0.55, h * 0.83 + 18)], 6, (120, 100, 170, 150))
    im = P.final(w, h)
    return _brilhos_suaves(im, [(w * 0.2, h * 0.35, 260, acento, 60), (w * 0.85, h * 0.25, 220, (60, 180, 230), 46),
                                (w * 0.7, h * 0.6, 300, acento, 50), (w * 0.15, h * 0.68, 200, (90, 140, 255), 40)], 90)


def _noite(rnd: random.Random, acento: tuple, w: int, h: int, sem: set) -> Image.Image:
    P = Pincel(w, h, (8, 12, 40), (40, 36, 92), ate=h * 0.78)
    _estrelas(P, rnd, 180, h * 0.62, 12)
    if "lua" not in sem:
        x, y, r = w * 0.78, h * 0.15, 92
        P.el(x, y, r * 1.9, r * 1.9, (255, 250, 220, 26))
        P.el(x, y, r * 1.45, r * 1.45, (255, 250, 220, 30))
        P.lua(x, y, r)
    P.morro(h * 0.72, 70, 180, 0.6, (40, 46, 104), 5, sombra=(34, 38, 88))
    # casinhas no morro, com janelas acesas
    for x in (w * 0.16, w * 0.62, w * 0.86):
        y = h * 0.72 - 40
        P.rr(x - 46, y - 56, x + 46, y + 30, 4, (58, 52, 110), 4)
        P.pol([(x - 58, y - 52), (x, y - 104), (x + 58, y - 52)], (90, 60, 120), 4)
        P.rr(x - 26, y - 34, x - 4, y - 10, 3, (255, 214, 110), 2)
        P.rr(x + 6, y - 34, x + 28, y - 10, 3, (255, 214, 110), 2)
    P.morro(h * 0.8, 60, 220, 2.2, (26, 30, 72), 5, sombra=(22, 24, 62))
    for _ in range(26):                              # vaga-lumes
        x, y = rnd.uniform(0, w), rnd.uniform(h * 0.8, h * 0.98)
        P.el(x, y, 9, 9, (255, 240, 140, 50))
        P.el(x, y, 3.5, 3.5, (255, 246, 170))
    return P.final(w, h)


def _ceu(rnd: random.Random, acento: tuple, w: int, h: int, sem: set) -> Image.Image:
    P = Pincel(w, h, (68, 156, 252), (196, 234, 255), ate=h * 0.7)
    if "sol" not in sem:
        P.el(w * 0.2, h * 0.13, 190, 190, (255, 250, 210, 40))
        P.sol(w * 0.2, h * 0.13, 82)
    for x, y, s in ((w * 0.75, h * 0.2, 70), (w * 0.12, h * 0.4, 52), (w * 0.88, h * 0.47, 46)):
        P.nuvem(x, y, s, (240, 248, 255), 4)
    P.morro(h * 0.74, 90, 160, 1.0, (122, 196, 255), 5)
    P.morro(h * 0.8, 70, 210, 2.4, (110, 200, 110), 5, sombra=(92, 176, 96))
    P.morro(h * 0.88, 50, 260, 4.0, (88, 176, 86), 5, sombra=(74, 156, 74))
    for _ in range(4):                               # passarinhos de longe
        x, y = rnd.uniform(w * 0.3, w * 0.9), rnd.uniform(h * 0.25, h * 0.4)
        P.ln([(x - 16, y), (x - 6, y - 8), (x, y)], 4, TINTA)
        P.ln([(x, y), (x + 6, y - 8), (x + 16, y)], 4, TINTA)
    return P.final(w, h)


def _mar(rnd: random.Random, acento: tuple, w: int, h: int, sem: set) -> Image.Image:
    linha = h * 0.47                                  # onde fica a água (as ondas se mexem por cima)
    P = Pincel(w, h, (104, 186, 255), (200, 236, 255), ate=linha)
    if "sol" not in sem:
        P.el(w * 0.8, h * 0.12, 170, 170, (255, 250, 210, 45))
        P.sol(w * 0.8, h * 0.12, 70)
    P.nuvem(w * 0.22, h * 0.16, 56, (240, 248, 255), 4)
    g = Image.linear_gradient("L").resize((w * K, int((h - linha) * K)))
    agua = Image.composite(Image.new("RGB", g.size, (10, 34, 100)), Image.new("RGB", g.size, (36, 120, 220)), g)
    P.im.paste(agua, (0, int(linha * K)))
    P.d = ImageDraw.Draw(P.im, "RGBA")
    for i in range(5):                               # raios de luz dentro da água
        x0 = w * (0.1 + 0.2 * i)
        P.pol([(x0 - 30, linha), (x0 + 40, linha), (x0 + 200, h * 0.95), (x0 + 60, h * 0.95)], (200, 236, 255, 26))
    # areia no fundo
    pts = [(x, h * 0.9 + 22 * math.sin(x / 130 + 1.3)) for x in range(-40, w + 60, 20)]
    P.pol(pts + [(w + 40, h + 40), (-40, h + 40)], (236, 206, 140), 5)
    P.pol(pts[::-1] + [(px, py + 26) for px, py in pts], (214, 180, 116))
    for _ in range(10):
        x, y = rnd.uniform(20, w - 20), rnd.uniform(h * 0.93, h * 0.99)
        P.el(x, y, rnd.uniform(5, 10), rnd.uniform(3, 6), (200, 166, 106))
    # coral à esquerda e pedras à direita
    base = h * 0.9
    for dx, alt, cor in ((-20, 230, (255, 110, 150)), (50, 300, (255, 140, 120)), (120, 200, (255, 110, 150))):
        x = 70 + dx
        P.traco([(x, base), (x - 10, base - alt * 0.5), (x + 18, base - alt)], 16, cor, 4)
        P.traco([(x - 6, base - alt * 0.45), (x - 46, base - alt * 0.7)], 12, cor, 4)
        P.el(x + 18, base - alt, 12, 12, _mix(cor, (255, 255, 255), 0.4), 3)
    for x, r in ((w - 150, 80), (w - 60, 60), (w - 240, 46)):
        P.el(x, base + 10, r, r * 0.7, (110, 120, 150), 5)
        P.el(x + r * 0.25, base + 10 + r * 0.2, r * 0.7, r * 0.4, (90, 98, 128))
        P.el(x - r * 0.3, base - r * 0.25, r * 0.25, r * 0.12, (160, 170, 196))
    return P.final(w, h)


def _cidade(rnd: random.Random, acento: tuple, w: int, h: int, sem: set) -> Image.Image:
    rua = h * 0.635
    P = Pincel(w, h, (48, 32, 100), (255, 150, 112), ate=rua)
    if "sol" not in sem:
        P.el(w * 0.5, rua - 120, 300, 300, (255, 220, 150, 40))
        P.el(w * 0.5, rua - 120, 150, 150, (255, 196, 130))
    x = -30.0
    while x < w:                                      # prédios de trás (sem contorno, mais escuros)
        bw, bh = rnd.uniform(90, 160), rnd.uniform(260, 560)
        P.rr(x, rua - bh, x + bw, rua + 10, 6, (92, 64, 134))
        x += bw + rnd.uniform(-20, 10)
    x = -20.0
    while x < w:                                      # prédios da frente
        bw, bh = rnd.uniform(130, 210), rnd.uniform(220, 420)
        cor = rnd.choice([(66, 48, 104), (78, 56, 118), (58, 44, 94)])
        P.rr(x, rua - bh, x + bw, rua + 10, 6, cor, 5)
        P.rr(x + bw * 0.62, rua - bh + 6, x + bw - 6, rua + 6, 4, _mix(cor, (20, 10, 40), 0.3))   # sombra lateral
        if rnd.random() < 0.5:                        # antena / caixa d'água
            P.traco([(x + bw * 0.3, rua - bh), (x + bw * 0.3, rua - bh - 60)], 4, (150, 140, 180), 3)
        else:
            P.rr(x + bw * 0.55, rua - bh - 46, x + bw * 0.85, rua - bh, 4, (110, 90, 140), 4)
        jx = x + 22
        while jx < x + bw - 34:
            jy = rua - bh + 34
            while jy < rua - 40:
                acesa = rnd.random() < 0.55
                P.rr(jx, jy, jx + 22, jy + 30, 3, (255, 214, 120) if acesa else (44, 34, 72), 2)
                jy += 52
            jx += 40
        x += bw + rnd.uniform(6, 26)
    # calçada, meio-fio e a rua
    P.rr(-20, rua, w + 20, rua + 46, 0, (150, 136, 176), 5)
    P.rr(-20, rua + 46, w + 20, h + 20, 0, (44, 36, 62), 5)
    for x in range(0, w + 160, 160):
        P.rr(x, rua + 150, x + 84, rua + 166, 6, (255, 214, 100))
    # postes com luz
    for x in (w * 0.12, w * 0.88):
        P.pol([(x, rua - 250), (x - 110, rua + 40), (x + 110, rua + 40)], (255, 236, 170, 34))
        P.traco([(x, rua + 30), (x, rua - 250)], 10, (90, 84, 120), 4)
        P.el(x, rua - 258, 22, 16, (255, 240, 170), 4)
    return P.final(w, h)


def _natureza(rnd: random.Random, acento: tuple, w: int, h: int, sem: set) -> Image.Image:
    P = Pincel(w, h, (106, 192, 255), (214, 242, 255), ate=h * 0.62)
    if "sol" not in sem:
        P.el(w * 0.82, h * 0.12, 170, 170, (255, 250, 210, 45))
        P.sol(w * 0.82, h * 0.12, 64)
    for x, y, s in ((w * 0.2, h * 0.17, 58), (w * 0.62, h * 0.29, 44)):
        P.nuvem(x, y, s, (244, 250, 255), 4)
    # montanhas de longe
    for x, alt, larg in ((w * 0.2, 330, 380), (w * 0.62, 400, 460), (w * 1.0, 300, 360)):
        base = h * 0.62
        P.pol([(x - larg, base), (x, base - alt), (x + larg, base)], (150, 178, 232), 5)
        P.pol([(x, base - alt), (x + larg, base), (x + larg * 0.15, base)], (128, 156, 214))
        P.pol([(x - larg * 0.22, base - alt * 0.78), (x, base - alt), (x + larg * 0.22, base - alt * 0.78),
               (x + larg * 0.08, base - alt * 0.72), (x - larg * 0.06, base - alt * 0.8)], (250, 252, 255), 3)
    P.morro(h * 0.64, 80, 170, 0.4, (126, 206, 104), 5, sombra=(108, 188, 92))
    for x, s in ((w * 0.08, 70), (w * 0.3, 54), (w * 0.9, 78), (w * 0.72, 50)):
        P.arvore(x, h * 0.64 + 10, s, rnd.choice([(70, 170, 80), (60, 150, 74), (90, 184, 86)]))
    P.morro(h * 0.72, 46, 240, 2.1, (98, 184, 88), 5, sombra=(84, 166, 78))
    for _ in range(70):                               # tufos de grama
        x, y = rnd.uniform(0, w), rnd.uniform(h * 0.74, h * 0.99)
        k = 0.7 + 0.7 * (y - h * 0.74) / (h * 0.25)
        for dx in (-7, 0, 7):
            P.ln([(x + dx * k, y), (x + dx * 1.7 * k, y - 18 * k)], 3.5 * k, (62, 142, 62))
    for _ in range(14):                               # florzinhas
        x, y = rnd.uniform(20, w - 20), rnd.uniform(h * 0.76, h * 0.98)
        cor = rnd.choice([(255, 214, 64), (255, 120, 170), (255, 255, 255), (170, 140, 255)])
        for a2 in range(5):
            ang = a2 * 2 * math.pi / 5
            P.el(x + 9 * math.cos(ang), y + 9 * math.sin(ang), 6.5, 6.5, cor, 2)
        P.el(x, y, 5, 5, (255, 196, 60), 2)
    return P.final(w, h)


def _gelo(rnd: random.Random, acento: tuple, w: int, h: int, sem: set) -> Image.Image:
    P = Pincel(w, h, (132, 190, 240), (226, 244, 255), ate=h * 0.62)
    for x, alt, larg in ((w * 0.1, 360, 340), (w * 0.5, 470, 440), (w * 0.92, 380, 360)):
        base = h * 0.64
        P.pol([(x - larg, base), (x, base - alt), (x + larg, base)], (232, 244, 255), 5)
        P.pol([(x, base - alt), (x + larg, base), (x + larg * 0.1, base)], (190, 214, 242))
        P.ln([(x - larg * 0.3, base - alt * 0.55), (x - larg * 0.12, base - alt * 0.75)], 5, (255, 255, 255))
    # o chão de gelo
    P.rr(-20, h * 0.64, w + 20, h + 20, 0, (222, 240, 255), 5)
    P.pol([(-20, h * 0.66), (w + 20, h * 0.66), (w + 20, h * 0.7), (-20, h * 0.7)], (206, 230, 252))
    for _ in range(10):                               # rachaduras
        x, y = rnd.uniform(40, w - 40), rnd.uniform(h * 0.72, h * 0.97)
        pts = [(x, y)]
        for _k in range(3):
            x += rnd.uniform(20, 60)
            y += rnd.uniform(-14, 14)
            pts.append((x, y))
        P.ln(pts, 3, (160, 196, 230))
    for _ in range(12):                               # brilhos no gelo
        x, y = rnd.uniform(20, w - 20), rnd.uniform(h * 0.7, h * 0.98)
        P.brilho(x, y, rnd.uniform(8, 14), (255, 255, 255))
    for x, r, y in ((w * 0.12, 80, h * 0.8), (w * 0.86, 100, h * 0.86)):     # montes de neve (meia-lua no chão)
        topo = [(x + r * 1.6 * math.cos(math.radians(a)), y - r * 0.8 * math.sin(math.radians(a)))
                for a in range(0, 181, 12)]
        P.pol(topo, (250, 253, 255), 5)
        P.pol([(x + r * 0.2, y - r * 0.78), (x + r * 1.6, y), (x + r * 0.3, y)], (214, 232, 252))
        P.ln([(x - r * 0.9, y - r * 0.5), (x - r * 0.3, y - r * 0.74)], 5, (255, 255, 255))
    return P.final(w, h)


def _calor(rnd: random.Random, acento: tuple, w: int, h: int, sem: set) -> Image.Image:
    P = Pincel(w, h, (255, 132, 60), (255, 214, 140), ate=h * 0.62)
    if "sol" not in sem:
        P.el(w * 0.72, h * 0.14, 230, 230, (255, 240, 180, 50))
        P.sol(w * 0.72, h * 0.14, 100)
    cores = [((246, 190, 108), (226, 166, 88)), ((234, 168, 88), (214, 146, 70)), ((222, 150, 74), (200, 128, 60))]
    for k, (y, amp, fase) in enumerate(((h * 0.62, 70, 0.3), (h * 0.7, 60, 2.0), (h * 0.8, 50, 3.5))):
        pts = P.morro(y, amp, 200 + k * 40, fase, cores[k][0], 5, sombra=cores[k][1])
        for j in range(3):                            # marcas do vento na areia
            x0 = rnd.uniform(40, w - 200)
            yy = y + 60 + j * 34
            P.ln([(x0, yy), (x0 + 60, yy - 8), (x0 + 130, yy)], 4, _mix(cores[k][1], (150, 90, 40), 0.3))
    for x, s in ((w * 0.1, 1.0), (w * 0.9, 0.8)):     # cactos
        y = h * 0.72
        P.rr(x - 26 * s, y - 230 * s, x + 26 * s, y, 24 * s, (80, 170, 90), 5)
        P.rr(x - 86 * s, y - 160 * s, x - 56 * s, y - 80 * s, 14 * s, (80, 170, 90), 5)
        P.rr(x - 86 * s, y - 96 * s, x - 20 * s, y - 70 * s, 12 * s, (80, 170, 90), 5)
        P.rr(x + 56 * s, y - 190 * s, x + 86 * s, y - 110 * s, 14 * s, (80, 170, 90), 5)
        P.rr(x + 20 * s, y - 126 * s, x + 86 * s, y - 100 * s, 12 * s, (80, 170, 90), 5)
        P.ln([(x + 8 * s, y - 210 * s), (x + 8 * s, y - 20 * s)], 5 * s, (60, 140, 70))
    for _ in range(8):
        x, y = rnd.uniform(30, w - 30), rnd.uniform(h * 0.84, h * 0.98)
        r = rnd.uniform(14, 30)
        P.el(x, y, r, r * 0.6, (170, 120, 90), 4)
    return P.final(w, h)


def _lousa(rnd: random.Random, acento: tuple, w: int, h: int, sem: set) -> Image.Image:
    P = Pincel(w, h, (36, 82, 64), (24, 58, 46))
    # moldura de madeira
    m = 40
    P.rr(0, 0, w, m, 0, (150, 100, 58), 5)
    P.rr(0, h - m * 3, w, h, 0, (150, 100, 58), 5)
    P.rr(0, 0, m, h, 0, (150, 100, 58), 5)
    P.rr(w - m, 0, w, h, 0, (150, 100, 58), 5)
    P.rr(-10, h - m * 3 - 20, w + 10, h - m * 3 + 10, 8, (176, 120, 70), 5)          # a calha do giz
    P.rr(w * 0.2, h - m * 3 - 44, w * 0.2 + 90, h - m * 3 - 22, 8, (250, 250, 250), 3)
    P.rr(w * 0.32, h - m * 3 - 42, w * 0.32 + 60, h - m * 3 - 22, 8, (255, 210, 210), 3)
    P.rr(w * 0.7, h - m * 3 - 60, w * 0.7 + 150, h - m * 3 - 20, 8, (80, 60, 120), 4)  # apagador
    P.rr(w * 0.7 + 6, h - m * 3 - 34, w * 0.7 + 144, h - m * 3 - 22, 4, (230, 230, 236))
    for _ in range(46):                               # marcas de giz apagado
        x, y = rnd.uniform(60, w - 60), rnd.uniform(60, h - 200)
        P.ln([(x, y), (x + rnd.uniform(-60, 60), y + rnd.uniform(-10, 10))], rnd.uniform(6, 16), (255, 255, 255, 12))
    giz = (255, 255, 255, 38)                         # rabiscos de fundo (bem apagados)
    P.ln([(110, 260), (220, 260)], 5, giz)
    P.ln([(165, 205), (165, 315)], 5, giz)
    P.ln([(w - 300, 250), (w - 150, 330), (w - 260, 380)], 5, giz)
    for ang in (0, 60, -60):
        cx, cy = w - 200, h * 0.8
        pts = []
        for i in range(31):
            th = 2 * math.pi * i / 30
            x0, y0 = 90 * math.cos(th), 30 * math.sin(th)
            c, s = math.cos(math.radians(ang)), math.sin(math.radians(ang))
            pts.append((cx + x0 * c - y0 * s, cy + x0 * s + y0 * c))
        P.ln(pts, 4, giz)
    return P.final(w, h)


def _fundo(rnd: random.Random, acento: tuple, w: int, h: int, sem: set) -> Image.Image:
    topo = tuple(min(255, int(c * 0.35) + 30) for c in acento)
    P = Pincel(w, h, topo, (24, 16, 42))
    for i in range(7):                                # raios de luz em diagonal
        x0 = w * (i / 6) - 200
        P.pol([(x0, 0), (x0 + 90, 0), (x0 + 520, h), (x0 + 380, h)], (255, 255, 255, 10))
    im = P.final(w, h)
    return _brilhos_suaves(im, [(rnd.uniform(0, w), rnd.uniform(0, h), rnd.uniform(40, 120), _mix(acento, (255, 255, 255), 0.3),
                                 rnd.randint(30, 70)) for _ in range(16)], 10)


def _laboratorio_foto(pasta: Path, w: int, h: int) -> Image.Image | None:
    """O laboratório dos bonecos (sem o frasco do meio), com a bancada na frente."""
    try:
        import json
        fundo = pasta / "laboratorio_exp.jpg"
        if not fundo.exists():
            fundo = pasta / "laboratorio.jpg"
        with Image.open(fundo) as f:
            im = f.convert("RGB").resize((w, h))
        info = json.loads((pasta / "laboratorio.json").read_text(encoding="utf-8"))
        with Image.open(pasta / "bancada.png") as b:
            banc = b.convert("RGBA")
        im.paste(banc, (0, int(info["bancada_y"])), banc)
        return im
    except Exception:  # noqa: BLE001
        return None


# ====================================================================== 3.5: cozinha, corpo e quarto
def _cozinha(rnd: random.Random, acento: tuple, w: int, h: int, sem: set) -> Image.Image:
    """A cozinha: azulejos, armário em cima, janela, a bancada com o fogão e os armários embaixo."""
    banc = h * 0.70
    P = Pincel(w, h, (252, 242, 226), (240, 226, 206), ate=banc)
    lado = 96
    for y in range(int(h * 0.22), int(banc), lado):          # os azulejos
        for x in range(-lado // 2 if (y // lado) % 2 else 0, w + lado, lado):
            P.rr(x + 4, y + 4, x + lado - 4, y + lado - 4, 10, (247, 250, 244))
    P.rr(-30, -30, w * 0.56, h * 0.19, 12, (190, 128, 78), 5)  # o armário de cima
    for k in range(3):
        x0 = k * w * 0.18
        P.rr(x0 + 16, 4, x0 + w * 0.18 - 6, h * 0.19 - 18, 10, (212, 150, 96), 4)
        P.rr(x0 + w * 0.18 - 44, h * 0.12, x0 + w * 0.18 - 30, h * 0.16, 5, (250, 236, 200), 2.5)
    jx0, jx1, jy0, jy1 = w * 0.64, w * 0.95, h * 0.04, h * 0.21  # a janela
    P.rr(jx0, jy0, jx1, jy1, 10, (156, 214, 255), 6)
    P.el(jx0 + (jx1 - jx0) * 0.3, jy0 + (jy1 - jy0) * 0.3, 40, 16, (255, 255, 255, 180))
    P.ln([((jx0 + jx1) / 2, jy0), ((jx0 + jx1) / 2, jy1)], 7, TINTA)
    P.ln([(jx0, (jy0 + jy1) / 2), (jx1, (jy0 + jy1) / 2)], 7, TINTA)
    P.rr(w * 0.06, h * 0.40, w * 0.40, h * 0.415, 4, (176, 118, 70), 4)   # a prateleira com potes
    for k, cor in enumerate(((255, 200, 80), (240, 110, 90), (130, 200, 120), (250, 250, 250))):
        x = w * 0.09 + k * w * 0.08
        P.rr(x, h * 0.355, x + w * 0.055, h * 0.40, 8, cor + (230,), 4)
        P.rr(x - 4, h * 0.345, x + w * 0.055 + 4, h * 0.36, 4, (120, 86, 60), 3)
    P.rr(w * 0.52, h * 0.30, w * 0.86, h * 0.36, 10, (200, 204, 216), 5)  # a coifa
    P.pol([(w * 0.56, h * 0.36), (w * 0.82, h * 0.36), (w * 0.88, h * 0.40), (w * 0.50, h * 0.40)], (214, 218, 228), 5)
    P.rr(-30, banc - 22, w + 30, banc + 26, 8, (222, 224, 234), 5)    # a bancada
    P.rr(-30, banc + 26, w + 30, h + 30, 0, (184, 124, 74), 5)
    for k in range(4):                                                  # as portas de baixo
        x0 = -10 + k * (w + 20) / 4
        P.rr(x0 + 14, banc + 60, x0 + (w + 20) / 4 - 14, h - 40, 10, (204, 142, 88), 4)
        P.rr(x0 + (w + 20) / 8 - 30, banc + 90, x0 + (w + 20) / 8 + 30, banc + 104, 5, (250, 236, 200), 2.5)
    fx = w * 0.69                                                       # o fogão embutido
    for dx in (-90, 90):
        P.el(fx + dx, banc - 8, 64, 15, (64, 66, 82), 4)
        P.el(fx + dx, banc - 10, 34, 8, (100, 104, 120))
    return P.final(w, h)


def _corpo(rnd: random.Random, acento: tuple, w: int, h: int, sem: set) -> Image.Image:
    """Dentro do corpo: fundo vermelho escuro, vasos sanguíneos ao fundo e glóbulos vermelhos parados."""
    P = Pincel(w, h, (150, 34, 60), (64, 10, 32))
    for k in range(5):                                   # os vasos (sem contorno: ficam longe)
        y0 = h * (0.1 + 0.2 * k) + rnd.uniform(-60, 60)
        larg = rnd.uniform(70, 120)
        pts = [(x, y0 + 110 * math.sin(x / 300 + k * 1.7)) for x in range(-60, w + 80, 40)]
        P.ln(pts, larg + 18, (110, 20, 44))
        P.ln(pts, larg, (176, 44, 72))
        P.ln([(x, y - larg * 0.22) for x, y in pts], larg * 0.18, (206, 84, 104, 150))
    for _ in range(22):                                  # os glóbulos de longe
        x, y, r = rnd.uniform(0, w), rnd.uniform(0, h), rnd.uniform(18, 34)
        P.el(x, y, r, r * 0.82, (218, 58, 78), 3, (120, 16, 40))
        P.el(x + r * 0.1, y + r * 0.08, r * 0.48, r * 0.36, (178, 34, 58))
        P.el(x - r * 0.35, y - r * 0.32, r * 0.22, r * 0.12, (255, 170, 170, 170))
    im = P.final(w, h)
    return _brilhos_suaves(im, [(rnd.uniform(0, w), rnd.uniform(0, h), rnd.uniform(60, 140), (255, 120, 140),
                                 rnd.randint(20, 46)) for _ in range(10)], 18)


def _quarto(rnd: random.Random, acento: tuple, w: int, h: int, sem: set) -> Image.Image:
    """Dentro de casa: parede listrada, janela com cortina, quadro, luminária e o piso de madeira com tapete."""
    chao = h * 0.74
    P = Pincel(w, h, (238, 218, 196), (226, 202, 176), ate=chao)
    for x in range(0, w + 80, 80):                       # o papel de parede
        P.rr(x, -10, x + 34, chao, 0, (232, 210, 186))
    P.rr(-20, chao, w + 20, h + 20, 0, (178, 122, 78))   # o piso
    for y in range(int(chao) + 60, h + 60, 76):
        P.ln([(-10, y), (w + 10, y)], 4, (150, 100, 62))
        for x in range(int(rnd.uniform(0, 200)), w, 260):
            P.ln([(x, y - 76), (x, y)], 3, (150, 100, 62))
    P.rr(-20, chao - 26, w + 20, chao + 4, 0, (250, 244, 236), 4)    # o rodapé
    jx0, jx1, jy0, jy1 = w * 0.08, w * 0.44, h * 0.10, h * 0.34      # a janela com cortina
    P.rr(jx0, jy0, jx1, jy1, 10, (150, 210, 255), 6)
    P.nuvem((jx0 + jx1) / 2 - 30, jy0 + (jy1 - jy0) * 0.32, 34, (255, 255, 255), 3)
    P.ln([((jx0 + jx1) / 2, jy0), ((jx0 + jx1) / 2, jy1)], 7, TINTA)
    P.ln([(jx0, (jy0 + jy1) / 2), (jx1, (jy0 + jy1) / 2)], 7, TINTA)
    for xc, lado in ((jx0, -1), (jx1, 1)):
        P.pol([(xc - 40 * lado, jy0 - 30), (xc + 50 * lado, jy0 - 30), (xc + 20 * lado, jy1 + 40),
               (xc - 50 * lado, jy1 + 40)], (220, 90, 110), 5)
    P.rr(jx0 - 70, jy0 - 44, jx1 + 70, jy0 - 26, 8, (150, 98, 62), 4)
    P.rr(w * 0.60, h * 0.12, w * 0.88, h * 0.26, 8, (250, 244, 226), 6)  # o quadro
    P.pol([(w * 0.62, h * 0.245), (w * 0.70, h * 0.17), (w * 0.76, h * 0.21), (w * 0.80, h * 0.18), (w * 0.86, h * 0.245)],
          (80, 170, 100), 3)
    P.sol(w * 0.66, h * 0.16, 16, raios=False)
    lx = w * 0.88                                        # a luminária de chão
    P.rr(lx - 6, h * 0.46, lx + 6, chao - 10, 4, (80, 70, 90), 3)
    P.pol([(lx - 70, h * 0.46), (lx + 70, h * 0.46), (lx + 44, h * 0.38), (lx - 44, h * 0.38)], (255, 220, 140), 5)
    P.el(lx, chao - 8, 50, 12, (80, 70, 90), 3)
    P.el(w * 0.5, chao + (h - chao) * 0.5, w * 0.42, 74, (210, 84, 104, 170), 4)   # o tapete
    P.el(w * 0.5, chao + (h - chao) * 0.5, w * 0.32, 50, (236, 130, 146, 150))
    im = P.final(w, h)
    return _brilhos_suaves(im, [(lx, h * 0.43, 150, (255, 230, 160), 50)], 30)


# ====================================================================== 3.7: mais lugares para as cenas
def _galhos(P: Pincel, galhos: list, w: float, cor: Any, b: float = 4) -> None:
    """Vários traços com um contorno só (o contorno de um galho não passa por cima do outro)."""
    for pts in galhos:
        P.ln(pts, w + 2 * b, TINTA)
    for pts in galhos:
        P.ln(pts, w, cor)


def _estrela_mar(P: Pincel, x: float, y: float, r: float, cor: tuple) -> None:
    pts = []
    for i in range(10):
        a = -math.pi / 2 + i * math.pi / 5
        rr = r if i % 2 == 0 else r * 0.45
        pts.append((x + rr * math.cos(a), y + rr * math.sin(a) * 0.8))
    P.pol(pts, cor, 4)
    P.el(x, y, r * 0.18, r * 0.14, _mix(cor, (255, 255, 255), 0.4))


def _fundo_mar(rnd: random.Random, acento: tuple, w: int, h: int, sem: set) -> Image.Image:
    """Debaixo d'água: a luz vindo de cima, a areia com corais, algas, pedras e conchas (as bolhas e os peixinhos
    passam no fabrica_cenas._cenario)."""
    P = Pincel(w, h, (44, 160, 222), (10, 44, 100), ate=h * 0.8)
    for _ in range(8):                                    # os raios de luz que vêm da superfície
        x0 = rnd.uniform(-160, w)
        P.pol([(x0, -10), (x0 + 60, -10), (x0 + 280, h * 0.72), (x0 + 160, h * 0.72)], (255, 255, 255, 13))
    P.ln([(x, 24 + 10 * math.sin(x / 60)) for x in range(-20, w + 40, 30)], 12, (200, 240, 255, 110))
    for _ in range(5):                                    # peixes de longe (só a sombra)
        x, y, s = rnd.uniform(60, w - 60), rnd.uniform(h * 0.15, h * 0.45), rnd.uniform(14, 26)
        P.el(x, y, s * 1.4, s * 0.7, (24, 86, 150, 160))
        P.pol([(x + s * 1.2, y), (x + s * 2.2, y - s * 0.7), (x + s * 2.2, y + s * 0.7)], (24, 86, 150, 160))
    P.morro(h * 0.70, 70, 230, 1.3, (30, 96, 150), 0)    # os morros de areia lá longe
    P.morro(h * 0.79, 46, 260, 3.1, (232, 202, 138), 5, sombra=(212, 180, 116))
    for x, r in ((w * 0.1, 80), (w * 0.9, 100), (w * 0.62, 46)):          # as pedras
        y = h * 0.82
        P.el(x, y, r, r * 0.6, (112, 106, 134), 5)
        P.el(x + r * 0.2, y + r * 0.15, r * 0.7, r * 0.33, (92, 86, 114))
        P.el(x - r * 0.35, y - r * 0.3, r * 0.25, r * 0.1, (160, 156, 180))
    for k, (x, base, cor) in enumerate(((w * 0.22, h * 0.8, (255, 120, 150)), (w * 0.78, h * 0.8, (255, 160, 80)))):
        s = 1.2 if k == 0 else 1.0                       # os corais de galho
        galhos = [[(x, base), (x, base - 150 * s)], [(x, base - 70 * s), (x - 60 * s, base - 160 * s)],
                  [(x, base - 90 * s), (x + 56 * s, base - 190 * s)], [(x - 30 * s, base - 120 * s), (x - 80 * s, base - 140 * s)]]
        _galhos(P, galhos, 20 * s, cor, 4)
        for g in galhos:
            ex, ey = g[-1]
            P.el(ex, ey, 9 * s, 9 * s, _mix(cor, (255, 255, 255), 0.45))
    for x in (w * 0.36, w * 0.95, w * 0.04):              # o coral redondo (cérebro)
        y = h * 0.83
        P.el(x, y - 30, 58, 44, (190, 120, 220), 5)
        for k in range(3):
            P.ln([(x - 40 + k * 6, y - 44 + k * 14), (x + 40 - k * 6, y - 44 + k * 14)], 4, (150, 86, 190))
    for k in range(6):                                    # as algas
        x = rnd.uniform(30, w - 30)
        fase = rnd.uniform(0, 6)
        alt = rnd.uniform(180, 320)
        pts = [(x + 18 * math.sin(j * 0.55 + fase), h * 0.84 - j * alt / 10) for j in range(11)]
        P.traco(pts, 14, rnd.choice([(70, 180, 110), (50, 160, 120), (110, 190, 90)]), 4)
    _estrela_mar(P, w * 0.48, h * 0.9, 34, (255, 140, 70))
    for x in (w * 0.7, w * 0.15):                         # as conchas
        y = h * 0.92
        P.pol([(x - 26, y), (x, y - 34), (x + 26, y)], (255, 226, 214), 4)
        for dx in (-12, 0, 12):
            P.ln([(x, y - 30), (x + dx, y - 2)], 3, (230, 180, 170))
    im = P.final(w, h)
    return _brilhos_suaves(im, [(w * 0.5, 0, 420, (200, 240, 255), 60), (w * 0.2, h * 0.3, 200, (120, 220, 255), 30)], 80)


def _caverna(rnd: random.Random, acento: tuple, w: int, h: int, sem: set) -> Image.Image:
    """Dentro da caverna: paredes de pedra, estalactites, estalagmites, cristais brilhando e a saída clara lá no fundo."""
    P = Pincel(w, h, (62, 52, 82), (34, 28, 48))
    sx, sy = w * 0.26, h * 0.46                          # a saída lá no fundo (a luz de fora)
    P.el(sx, sy, 150, 210, (210, 236, 255), 6)
    P.el(sx, sy + 120, 150, 90, (120, 190, 120))
    P.el(sx + 40, sy - 90, 50, 22, (255, 255, 255))
    P.pol([(sx - 160, sy - 260), (sx + 160, sy - 260), (sx + 160, sy - 160), (sx + 100, sy - 200),
           (sx + 20, sy - 170), (sx - 70, sy - 210), (sx - 160, sy - 160)], (62, 52, 82))
    # as paredes dos lados
    esq = [(-20, -20), (w * 0.10, -20), (w * 0.14, h * 0.22), (w * 0.08, h * 0.45), (w * 0.16, h * 0.68),
           (w * 0.06, h * 0.9), (-20, h + 20)]
    P.pol(esq, (88, 74, 110), 6)
    P.pol([(-20, -20), (w * 0.05, -20), (w * 0.08, h * 0.3), (w * 0.03, h * 0.6), (-20, h * 0.8)], (74, 62, 96))
    dir_ = [(w + 20, -20), (w * 0.86, -20), (w * 0.82, h * 0.25), (w * 0.9, h * 0.5), (w * 0.83, h * 0.72),
            (w * 0.94, h * 0.92), (w + 20, h + 20)]
    P.pol(dir_, (80, 66, 102), 6)
    # o teto com as estalactites
    teto = [(x, 120 + 40 * math.sin(x / 90) + 20 * math.sin(x / 37)) for x in range(-20, w + 41, 30)]
    P.pol([(-20, -20), (w + 20, -20)] + teto[::-1], (96, 80, 120), 6)
    for _ in range(11):
        x = rnd.uniform(40, w - 40)
        y0 = 120 + 40 * math.sin(x / 90) + 20 * math.sin(x / 37) - 8
        comp, larg = rnd.uniform(90, 260), rnd.uniform(24, 46)
        P.pol([(x - larg, y0), (x + larg, y0), (x + 3, y0 + comp), (x - 3, y0 + comp)], (110, 94, 134), 4)
        P.pol([(x + larg * 0.2, y0), (x + larg, y0), (x + 3, y0 + comp)], (92, 78, 116))
    # o chão com as estalagmites e a poça
    P.morro(h * 0.8, 40, 200, 1.7, (74, 62, 92), 5, sombra=(64, 54, 82))
    P.el(w * 0.56, h * 0.9, 170, 34, (70, 120, 170), 4)
    P.el(w * 0.52, h * 0.895, 80, 10, (170, 210, 240, 200))
    for x, comp in ((w * 0.14, 230), (w * 0.24, 150), (w * 0.8, 260), (w * 0.9, 170), (w * 0.68, 110)):
        y0 = h * 0.82
        P.pol([(x - 40, y0), (x - 4, y0 - comp), (x + 4, y0 - comp), (x + 40, y0)], (112, 96, 136), 4)
        P.pol([(x + 4, y0 - comp), (x + 40, y0), (x + 12, y0)], (94, 80, 118))
    brilhos = []
    for x, y, cor in ((w * 0.12, h * 0.94, (120, 230, 255)), (w * 0.86, h * 0.95, (220, 140, 255)),
                      (w * 0.94, h * 0.62, (120, 230, 255))):       # os cristais
        for k, (dx, alt, ang) in enumerate(((-30, 120, -0.35), (0, 170, 0.0), (34, 110, 0.4), (-56, 80, -0.6))):
            c2, s2 = math.cos(ang), math.sin(ang)
            pts0 = [(-16, 0), (-16, -alt * 0.8), (0, -alt), (16, -alt * 0.8), (16, 0)]
            pts = [(x + dx + px * c2 - py * s2, y + px * s2 + py * c2) for px, py in pts0]
            P.pol(pts, cor, 4)
            P.pol([pts[2], pts[3], pts[4], ((pts[4][0] + pts[0][0]) / 2, (pts[4][1] + pts[0][1]) / 2)],
                  _mix(cor, (40, 40, 120), 0.3))
            P.ln([pts[1], pts[2]], 4, (255, 255, 255, 200))
        brilhos.append((x, y - 80, 150, cor, 70))
    im = P.final(w, h)
    return _brilhos_suaves(im, brilhos + [(sx, sy, 260, (200, 230, 255), 50)], 50)


def _tempestade(rnd: random.Random, acento: tuple, w: int, h: int, sem: set) -> Image.Image:
    """A tempestade: nuvens pesadas, o campo escuro com a árvore dobrada pelo vento e a casa de janela acesa (a
    chuva e o raio piscando ficam no fabrica_cenas._cenario)."""
    P = Pincel(w, h, (36, 40, 66), (96, 104, 136), ate=h * 0.72)
    for linha, (y, s, cor) in enumerate(((h * 0.05, 170, (64, 68, 94)), (h * 0.13, 150, (80, 84, 112)),
                                         (h * 0.21, 120, (98, 102, 130)))):
        for k in range(4):
            x = (k + 0.5 * (linha % 2)) * w / 3 - 80 + rnd.uniform(-40, 40)
            P.nuvem(x, y, s, cor, 5)
    P.morro(h * 0.73, 80, 190, 0.9, (54, 74, 78), 5, sombra=(46, 64, 68))
    x, y = w * 0.8, h * 0.72                              # a casinha com a janela acesa
    P.rr(x - 70, y - 110, x + 70, y + 10, 6, (90, 86, 110), 5)
    P.pol([(x - 90, y - 104), (x, y - 180), (x + 90, y - 104)], (120, 70, 80), 5)
    P.rr(x - 40, y - 80, x - 6, y - 44, 4, (255, 214, 110), 3)
    P.rr(x + 10, y - 60, x + 44, y + 4, 4, (70, 60, 80), 3)
    P.el(x - 23, y - 62, 60, 50, (255, 220, 120, 40))
    P.morro(h * 0.82, 50, 240, 2.6, (40, 58, 62), 5, sombra=(34, 50, 54))
    tx, ty = w * 0.17, h * 0.83                           # a árvore dobrada pelo vento
    P.traco([(tx, ty), (tx + 20, ty - 120), (tx + 70, ty - 220)], 26, (90, 66, 50), 4)
    P.traco([(tx + 30, ty - 150), (tx + 110, ty - 180)], 12, (90, 66, 50), 3)
    for bx, by, r in ((tx + 100, ty - 250, 70), (tx + 170, ty - 210, 56), (tx + 50, ty - 280, 54)):
        P.el(bx, by, r * 1.2, r * 0.8, (50, 96, 70), 5)
    for bx, by, r in ((tx + 100, ty - 250, 70), (tx + 170, ty - 210, 56), (tx + 50, ty - 280, 54)):
        P.el(bx, by, r * 1.2, r * 0.8, (50, 96, 70))
        P.el(bx + r * 0.3, by + r * 0.3, r * 0.7, r * 0.4, (40, 80, 58))
    for _ in range(8):                                    # as folhas voando
        x, y = rnd.uniform(w * 0.3, w), rnd.uniform(h * 0.35, h * 0.7)
        P.el(x, y, 12, 6, (90, 150, 90), 2)
    for _ in range(12):                                   # as poças
        x, y = rnd.uniform(0, w), rnd.uniform(h * 0.86, h * 0.98)
        P.el(x, y, rnd.uniform(40, 90), 10, (90, 104, 140, 160))
    return P.final(w, h)


def _hospital(rnd: random.Random, acento: tuple, w: int, h: int, sem: set) -> Image.Image:
    """O quarto do hospital: a cruz na parede, a janela de persiana, o monitor do coração, o soro e a cama (a linha
    do monitor e a gota do soro se mexem no fabrica_cenas._cenario)."""
    chao = h * 0.74
    P = Pincel(w, h, (214, 238, 232), (196, 226, 220), ate=chao)
    P.rr(-20, h * 0.5, w + 20, chao, 0, (178, 214, 208))            # a faixa de baixo da parede
    P.ln([(-20, h * 0.5), (w + 20, h * 0.5)], 6, (150, 190, 184))
    P.rr(-20, chao, w + 20, h + 20, 0, (226, 230, 236), 5)            # o piso de lajotas
    for y in range(int(chao) + 70, h + 80, 110):
        P.ln([(-10, y), (w + 10, y)], 3, (196, 202, 214))
    for x in range(-40, w + 80, 150):
        P.ln([(x, chao), (x - 60, h)], 3, (196, 202, 214))
    cx, cy = w * 0.16, h * 0.11                                       # a cruz
    P.rr(cx - 62, cy - 62, cx + 62, cy + 62, 18, (255, 255, 255), 5)
    P.rr(cx - 16, cy - 44, cx + 16, cy + 44, 5, (230, 60, 70))
    P.rr(cx - 44, cy - 16, cx + 44, cy + 16, 5, (230, 60, 70))
    jx0, jx1, jy0, jy1 = w * 0.42, w * 0.94, h * 0.05, h * 0.25       # a janela com a persiana
    P.rr(jx0, jy0, jx1, jy1, 10, (170, 220, 255), 6)
    P.nuvem(jx0 + (jx1 - jx0) * 0.35, jy0 + (jy1 - jy0) * 0.45, 40, (255, 255, 255), 3)
    for k in range(7):
        y = jy0 + 14 + k * (jy1 - jy0 - 20) / 6.5
        if k < 4:
            P.rr(jx0 + 8, y, jx1 - 8, y + 18, 4, (240, 244, 248), 2)
    P.ln([(jx1 - 40, jy0), (jx1 - 40, jy0 + (jy1 - jy0) * 0.62)], 3, (120, 130, 150))
    mx, my = w * 0.84, h * 0.42                                       # o monitor no suporte
    P.rr(mx - 8, my + 60, mx + 8, chao - 6, 4, (150, 156, 170), 3)
    P.el(mx, chao - 4, 70, 14, (130, 136, 150), 3)
    P.rr(mx - 120, my - 90, mx + 120, my + 70, 18, (90, 96, 116), 6)
    P.rr(mx - 102, my - 72, mx + 102, my + 46, 10, (20, 40, 36))
    for k in range(3):
        P.ln([(mx - 100, my - 50 + k * 34), (mx + 100, my - 50 + k * 34)], 2, (40, 80, 70))
    P.el(mx + 80, my + 58, 7, 7, (120, 255, 160))
    sx = w * 0.07                                                     # o soro
    P.rr(sx - 6, h * 0.22, sx + 6, chao - 6, 4, (170, 176, 190), 3)
    P.el(sx, chao - 4, 50, 10, (150, 156, 170), 3)
    P.ln([(sx - 40, h * 0.22), (sx + 40, h * 0.22)], 6, (150, 156, 170))
    P.rr(sx + 14, h * 0.23, sx + 74, h * 0.33, 14, (230, 244, 255, 230), 4)
    P.rr(sx + 18, h * 0.27, sx + 70, h * 0.325, 10, (190, 230, 255))
    P.ln([(sx + 44, h * 0.335), (sx + 44, h * 0.36), (sx + 70, h * 0.45), (sx + 120, h * 0.62)], 3, (200, 220, 240))
    bx0, bx1, by = -40, w * 0.36, h * 0.68                            # a cama (de lado, cortada na borda)
    P.rr(bx0, by - 30, bx1, by + 50, 14, (150, 170, 196), 5)
    P.rr(bx0, by - 70, bx1 - 20, by - 18, 18, (255, 255, 255), 5)
    P.rr(bx0, by - 62, bx1 * 0.5, by - 22, 14, (170, 210, 240))
    P.rr(bx1 - 120, by - 110, bx1 - 26, by - 62, 20, (250, 250, 252), 4)
    P.rr(bx1 - 16, by - 160, bx1 + 6, by + 120, 8, (130, 150, 176), 4)
    for x in (bx0 + 60, bx1 - 50):
        P.rr(x - 8, by + 50, x + 8, chao + 60, 4, (130, 150, 176), 3)
        P.el(x, chao + 66, 16, 16, (70, 76, 90), 3)
    im = P.final(w, h)
    return _brilhos_suaves(im, [(mx, my - 12, 150, (120, 255, 180), 26), ((jx0 + jx1) / 2, jy1, 300, (255, 255, 255), 36)], 40)


def _estrada(rnd: random.Random, acento: tuple, w: int, h: int, sem: set) -> Image.Image:
    """A estrada em perspectiva até o horizonte, com o campo, as placas e as árvores (as faixas do meio andam no
    fabrica_cenas._cenario, como se a câmera estivesse indo pela estrada)."""
    hz = h * 0.5
    P = Pincel(w, h, (92, 170, 250), (210, 236, 255), ate=hz)
    if "sol" not in sem:
        P.el(w * 0.78, h * 0.13, 150, 150, (255, 250, 210, 45))
        P.sol(w * 0.78, h * 0.13, 56)
    P.nuvem(w * 0.2, h * 0.17, 54, (244, 250, 255), 4)
    for x, alt, larg in ((w * 0.12, 170, 300), (w * 0.5, 230, 360), (w * 0.95, 160, 300)):    # as serras lá longe
        P.pol([(x - larg, hz + 6), (x, hz - alt), (x + larg, hz + 6)], (140, 170, 224), 4)
        P.pol([(x, hz - alt), (x + larg, hz + 6), (x + larg * 0.2, hz + 6)], (124, 152, 208))
    P.rr(-20, hz, w + 20, h + 20, 0, (120, 196, 96), 5)              # o campo
    for k in range(9):
        y = hz + (h - hz) * ((k + 1) / 9) ** 1.6
        P.ln([(-10, y), (w + 10, y)], 2 + k * 0.6, (106, 180, 86))
    vx = w * 0.5                                                      # a estrada
    P.pol([(vx - 18, hz), (vx + 18, hz), (w * 1.05, h + 10), (-w * 0.05, h + 10)], (88, 88, 104), 5)
    P.pol([(vx - 18, hz), (vx - 10, hz), (w * 0.04, h + 10), (-w * 0.05, h + 10)], (240, 240, 240))
    P.pol([(vx + 10, hz), (vx + 18, hz), (w * 1.05, h + 10), (w * 0.96, h + 10)], (240, 240, 240))
    for k in range(7):                                                # os postes de cerca e as árvores
        q = ((k + 0.5) / 7) ** 1.7
        y = hz + (h - hz) * q
        for lado in (-1, 1):
            x = vx + lado * (40 + (w * 0.62) * q)
            alt = 20 + 200 * q
            if k % 2:
                P.arvore(x + lado * 40 * q, y, 30 + 120 * q, (70, 160, 80))
            else:
                P.rr(x - 3 - 6 * q, y - alt * 0.5, x + 3 + 6 * q, y, 2, (240, 240, 240), 2 + 2 * q)
    px, py = w * 0.86, h * 0.8                                         # a placa
    P.rr(px - 8, py - 200, px + 8, py, 4, (150, 156, 170), 3)
    P.rr(px - 110, py - 300, px + 110, py - 180, 14, (40, 150, 90), 5)
    P.rr(px - 96, py - 286, px + 96, py - 194, 10, (40, 150, 90))
    P.ln([(px - 70, py - 240), (px + 40, py - 240)], 10, (255, 255, 255))
    P.pol([(px + 40, py - 262), (px + 80, py - 240), (px + 40, py - 218)], (255, 255, 255))
    return P.final(w, h)


def _micro(rnd: random.Random, acento: tuple, w: int, h: int, sem: set) -> Image.Image:
    """O mundo microscópico: o líquido visto pela lente, células e bactérias de fundo e a borda redonda do
    microscópio (as partículas e as células passam devagar no fabrica_cenas._cenario)."""
    P = Pincel(w, h, (60, 170, 150), (24, 96, 104))
    for _ in range(7):                                    # as células grandes de fundo (sem contorno)
        x, y, r = rnd.uniform(0, w), rnd.uniform(0, h), rnd.uniform(110, 190)
        P.el(x, y, r, r * 0.86, (150, 230, 200, 60))
        P.el(x, y, r - 12, r * 0.86 - 12, (110, 210, 180, 40))
        P.el(x + r * 0.2, y - r * 0.1, r * 0.3, r * 0.26, (90, 120, 200, 90))
        P.el(x + r * 0.2, y - r * 0.1, r * 0.12, r * 0.1, (60, 80, 170, 110))
    for _ in range(14):                                   # as bactérias de bastão
        x, y = rnd.uniform(0, w), rnd.uniform(0, h)
        ang = rnd.uniform(0, math.pi)
        comp = rnd.uniform(30, 60)
        dx, dy = comp * math.cos(ang), comp * math.sin(ang)
        P.ln([(x - dx, y - dy), (x + dx, y + dy)], rnd.uniform(16, 24), (210, 240, 120, 120))
    for _ in range(40):                                   # os pontinhos
        x, y, r = rnd.uniform(0, w), rnd.uniform(0, h), rnd.uniform(3, 8)
        P.el(x, y, r, r, (230, 255, 240, 90))
    im = P.final(w, h)
    im = _brilhos_suaves(im, [(w * 0.4, h * 0.35, 360, (200, 255, 230), 40)], 90)
    vin = Image.new("L", (w, h), 0)                       # a borda redonda da lente
    ImageDraw.Draw(vin).ellipse([w * 0.5 - h * 0.48, h * 0.47 - h * 0.48, w * 0.5 + h * 0.48, h * 0.47 + h * 0.48],
                                fill=255)
    vin = vin.filter(ImageFilter.GaussianBlur(60))
    escuro = Image.blend(im, Image.new("RGB", (w, h), (8, 30, 36)), 0.75)
    return Image.composite(im, escuro, vin)


def _vulcao(rnd: random.Random, acento: tuple, w: int, h: int, sem: set) -> Image.Image:
    """A região de vulcões: céu alaranjado de cinza, o vulcão soltando lava lá no fundo e o chão de pedra com rachaduras
    de lava (a fumaça e as faíscas sobem no fabrica_cenas._cenario)."""
    P = Pincel(w, h, (70, 34, 56), (255, 140, 80), ate=h * 0.64)
    for x, y, s in ((w * 0.2, h * 0.1, 90), (w * 0.62, h * 0.06, 110), (w * 0.92, h * 0.16, 70)):
        P.nuvem(x, y, s, (96, 70, 84), 4)                  # as nuvens de cinza
    P.pol([(-40, h * 0.64), (w * 0.12, h * 0.5), (w * 0.2, h * 0.52), (w * 0.38, h * 0.64)], (90, 54, 66), 4)
    vx, vy, larg = w * 0.74, h * 0.3, 380                  # o vulcão grande
    P.pol([(vx - larg, h * 0.66), (vx - 70, vy), (vx + 70, vy), (vx + larg, h * 0.66)], (100, 62, 70), 6)
    P.pol([(vx + 10, vy), (vx + 70, vy), (vx + larg, h * 0.66), (vx + 120, h * 0.66)], (82, 50, 58))
    P.el(vx, vy, 72, 18, (255, 150, 60), 5)
    P.el(vx, vy - 2, 50, 10, (255, 230, 120))
    for pts in ([(vx - 30, vy + 10), (vx - 60, vy + 120), (vx - 40, vy + 220), (vx - 110, vy + 380)],
                [(vx + 24, vy + 12), (vx + 60, vy + 160), (vx + 140, vy + 320)]):
        P.traco(pts, 16, (255, 120, 40), 3)                 # a lava descendo
        P.ln(pts, 6, (255, 220, 110))
    P.morro(h * 0.68, 40, 200, 2.0, (70, 46, 56), 5, sombra=(60, 40, 50))
    P.rr(-20, h * 0.72, w + 20, h + 20, 0, (54, 40, 50), 5)
    for _ in range(9):                                     # as rachaduras de lava no chão
        x, y = rnd.uniform(0, w), rnd.uniform(h * 0.75, h * 0.98)
        pts = [(x, y)]
        for _k in range(4):
            x += rnd.uniform(30, 80)
            y += rnd.uniform(-18, 18)
            pts.append((x, y))
        P.ln(pts, 12, (255, 110, 40))
        P.ln(pts, 4, (255, 220, 120))
    for _ in range(8):                                     # as pedras
        x, y, r = rnd.uniform(0, w), rnd.uniform(h * 0.76, h * 0.98), rnd.uniform(20, 46)
        P.el(x, y, r, r * 0.6, (84, 66, 76), 4)
        P.el(x - r * 0.3, y - r * 0.25, r * 0.3, r * 0.12, (120, 100, 110))
    im = P.final(w, h)
    return _brilhos_suaves(im, [(vx, vy, 200, (255, 160, 60), 90), (w * 0.5, h * 0.85, 400, (255, 100, 40), 40)], 60)


def _montanha(rnd: random.Random, acento: tuple, w: int, h: int, sem: set) -> Image.Image:
    """As montanhas: o pico nevado bem grande com a trilha até a bandeira no topo, os pinheiros e as pedras (as
    nuvens passam no fabrica_cenas._cenario)."""
    P = Pincel(w, h, (86, 160, 240), (214, 238, 255), ate=h * 0.62)
    if "sol" not in sem:
        P.el(w * 0.84, h * 0.1, 130, 130, (255, 250, 210, 45))
        P.sol(w * 0.84, h * 0.1, 50)
    for x, alt, larg in ((w * 0.05, 520, 360), (w * 0.98, 600, 400)):            # as de trás
        base = h * 0.64
        P.pol([(x - larg, base), (x, base - alt), (x + larg, base)], (150, 176, 226), 5)
        P.pol([(x, base - alt), (x + larg, base), (x + larg * 0.2, base)], (130, 156, 210))
        P.pol([(x - larg * 0.2, base - alt * 0.8), (x, base - alt), (x + larg * 0.2, base - alt * 0.8),
               (x, base - alt * 0.74)], (250, 252, 255), 3)
    alto = 0.42 if "montanha" in sem else 0.56            # o pico grande (menor se a montanha for um desenho da cena)
    x, base, larg = w * 0.46, h * 0.7, 560
    topo = base - h * alto
    P.pol([(x - larg, base), (x - 30, topo), (x + 30, topo), (x + larg, base)], (124, 120, 150), 6)
    P.pol([(x + 10, topo), (x + 30, topo), (x + larg, base), (x + 160, base)], (104, 100, 132))
    neve = [(x - 150, topo + 230), (x - 30, topo), (x + 30, topo), (x + 170, topo + 250), (x + 90, topo + 210),
            (x + 30, topo + 260), (x - 40, topo + 200), (x - 100, topo + 250)]
    P.pol(neve, (250, 252, 255), 4)
    P.pol([(x + 30, topo), (x + 170, topo + 250), (x + 90, topo + 210)], (214, 226, 246))
    trilha = [(x - 260, base - 10), (x + 80, base - 130), (x - 150, base - 260), (x + 40, base - 420),
              (x - 60, base - 560)]
    for (ax, ay), (bx, by) in zip(trilha, trilha[1:]):     # a trilha (pontinhos)
        for k in range(12):
            f = k / 12
            px, py = ax + (bx - ax) * f, ay + (by - ay) * f
            if py > topo + 250:
                P.el(px, py, 4, 3, (236, 222, 190, 230))
    P.ln([(x, topo), (x, topo - 70)], 5, TINTA)            # a bandeira no topo
    P.pol([(x, topo - 70), (x + 54, topo - 56), (x, topo - 40)], acento, 3)
    P.morro(h * 0.74, 50, 210, 1.5, (100, 170, 110), 5, sombra=(86, 150, 98))
    for k in range(9):                                     # os pinheiros
        px = (k + 0.3) * w / 8.5 + rnd.uniform(-30, 30)
        py = h * 0.8 + rnd.uniform(-20, 30)
        s = rnd.uniform(0.8, 1.3)
        for j, (lg, al) in enumerate(((90, 100), (72, 90), (52, 80))):
            yb = py - j * 56 * s
            P.pol([(px - lg * s, yb), (px, yb - al * s - 30 * s), (px + lg * s, yb)], (44, 120, 80), 4)
        P.rr(px - 10 * s, py, px + 10 * s, py + 30 * s, 3, (110, 76, 50), 3)
    P.morro(h * 0.88, 30, 260, 3.3, (90, 160, 98), 5, sombra=(78, 142, 88))
    for _ in range(6):
        x2, y2, r = rnd.uniform(0, w), rnd.uniform(h * 0.9, h * 0.99), rnd.uniform(22, 40)
        P.el(x2, y2, r, r * 0.62, (150, 146, 170), 4)
        P.el(x2 - r * 0.3, y2 - r * 0.25, r * 0.3, r * 0.12, (200, 196, 214))
    return P.final(w, h)


def _industria(rnd: random.Random, acento: tuple, w: int, h: int, sem: set) -> Image.Image:
    """A zona industrial: as fábricas de telhado serrilhado, as chaminés listradas, a torre de resfriamento, os canos
    e a cerca (a fumaça sobe no fabrica_cenas._cenario)."""
    chao = h * 0.7
    P = Pincel(w, h, (150, 146, 150), (236, 214, 176), ate=chao)
    for x, y, s in ((w * 0.25, h * 0.1, 80), (w * 0.75, h * 0.16, 96)):
        P.nuvem(x, y, s, (196, 190, 190), 4)
    for cx, topo in ((w * 0.18, h * 0.3), (w * 0.3, h * 0.26)):          # as chaminés (o _cenario põe a fumaça)
        P.rr(cx - 30, topo, cx + 30, chao, 4, (220, 220, 226), 5)
        for k in range(4):
            y = topo + 30 + k * 90
            P.rr(cx - 30, y, cx + 30, y + 40, 0, (220, 70, 70))
        P.rr(cx - 40, topo - 14, cx + 40, topo + 10, 4, (90, 90, 104), 4)
    tx, ty = w * 0.78, h * 0.42                           # a torre de resfriamento
    torre = [(tx - 150, chao), (tx - 100, ty + 140), (tx - 90, ty), (tx + 90, ty), (tx + 100, ty + 140), (tx + 150, chao)]
    P.pol(torre, (200, 204, 214), 6)
    P.pol([(tx + 30, ty), (tx + 90, ty), (tx + 100, ty + 140), (tx + 150, chao), (tx + 60, chao)], (176, 180, 194))
    P.el(tx, ty, 90, 16, (150, 154, 168), 4)
    x = -30.0                                            # os galpões de telhado serrilhado
    while x < w * 0.66:
        larg, alt = rnd.uniform(220, 300), rnd.uniform(140, 200)
        cor = rnd.choice([(110, 116, 140), (124, 120, 150), (100, 110, 130)])
        P.rr(x, chao - alt, x + larg, chao + 10, 4, cor, 5)
        dentes = int(larg // 70)
        for k in range(dentes):
            x0 = x + k * larg / dentes
            P.pol([(x0, chao - alt), (x0 + larg / dentes, chao - alt), (x0 + larg / dentes, chao - alt - 50)],
                  _mix(cor, (255, 255, 255), 0.15), 4)
            P.pol([(x0 + larg / dentes - 26, chao - alt - 10), (x0 + larg / dentes - 4, chao - alt - 10),
                   (x0 + larg / dentes - 4, chao - alt - 40)], (170, 220, 255))
        for k in range(int(larg // 60)):
            P.rr(x + 20 + k * 60, chao - alt * 0.55, x + 50 + k * 60, chao - alt * 0.3, 3, (255, 210, 120), 2)
        x += larg + rnd.uniform(10, 40)
    P.traco([(-20, chao - 70), (w * 0.62, chao - 70), (w * 0.62, chao - 200), (tx - 110, chao - 200)], 18,
            (190, 140, 90), 4)                            # o cano
    P.rr(-20, chao, w + 20, h + 20, 0, (120, 118, 128), 5)                 # o pátio
    for x in range(-20, w + 40, 60):                       # a cerca
        P.ln([(x, chao + 30), (x, chao - 40)], 4, (80, 84, 100))
    P.ln([(-20, chao - 30), (w + 20, chao - 30)], 4, (80, 84, 100))
    P.ln([(-20, chao + 4), (w + 20, chao + 4)], 4, (80, 84, 100))
    for _ in range(8):                                    # as poças e as manchas de óleo
        x, y = rnd.uniform(0, w), rnd.uniform(h * 0.76, h * 0.98)
        P.el(x, y, rnd.uniform(40, 100), rnd.uniform(10, 18), (90, 92, 110, 160))
    for k, x in enumerate((w * 0.14, w * 0.86)):           # os barris
        y = h * 0.86
        P.rr(x - 44, y - 110, x + 44, y, 10, ((230, 180, 60) if k == 0 else (70, 130, 200)), 5)
        P.ln([(x - 44, y - 74), (x + 44, y - 74)], 5, TINTA)
        P.ln([(x - 44, y - 36), (x + 44, y - 36)], 5, TINTA)
    return P.final(w, h)


def _pre_historia(rnd: random.Random, acento: tuple, w: int, h: int, sem: set) -> Image.Image:
    """A pré-história: o céu quente, o vulcão fumegando longe, o lago, as samambaias gigantes, as cicadáceas e o
    dinossauro de pescoço comprido lá no fundo (o pterossauro passa no fabrica_cenas._cenario)."""
    P = Pincel(w, h, (255, 186, 130), (255, 236, 196), ate=h * 0.6)
    P.el(w * 0.28, h * 0.14, 120, 120, (255, 246, 200, 60))
    P.el(w * 0.28, h * 0.14, 70, 70, (255, 236, 170), 4)
    vx = w * 0.82                                         # o vulcão de longe
    P.pol([(vx - 260, h * 0.6), (vx - 50, h * 0.36), (vx + 50, h * 0.36), (vx + 260, h * 0.6)], (190, 130, 120), 5)
    P.pol([(vx + 20, h * 0.36), (vx + 50, h * 0.36), (vx + 260, h * 0.6), (vx + 80, h * 0.6)], (170, 112, 106))
    P.el(vx, h * 0.36, 52, 12, (255, 140, 70), 4)
    for k, (dx, dy, r) in enumerate(((0, -60, 46), (30, -130, 60), (-10, -210, 74))):
        P.el(vx + dx, h * 0.36 + dy, r, r * 0.8, (210, 200, 200, 200), 4)
    P.morro(h * 0.62, 60, 200, 0.5, (150, 190, 110), 5, sombra=(132, 172, 98))
    if "dinossauro" not in sem:                           # o pescoço comprido de longe
        dx0, dy0 = w * 0.36, h * 0.6
        P.el(dx0, dy0 - 40, 120, 50, (90, 130, 90), 4)
        P.traco([(dx0 + 90, dy0 - 60), (dx0 + 150, dy0 - 170), (dx0 + 170, dy0 - 250)], 30, (90, 130, 90), 4)
        P.el(dx0 + 182, dy0 - 262, 28, 18, (90, 130, 90), 4)
        P.traco([(dx0 - 110, dy0 - 40), (dx0 - 200, dy0 - 10), (dx0 - 260, dy0 + 20)], 22, (90, 130, 90), 4)
        for lx in (dx0 - 70, dx0 - 30, dx0 + 40, dx0 + 80):
            P.rr(lx - 14, dy0 - 20, lx + 14, dy0 + 30, 6, (80, 118, 82), 4)
        P.el(dx0, dy0 - 40, 120, 50, (90, 130, 90))
        P.el(dx0 + 20, dy0 - 24, 90, 24, (76, 112, 78))
    P.el(w * 0.62, h * 0.7, 300, 50, (90, 170, 210), 5)  # o lago
    P.el(w * 0.58, h * 0.69, 160, 14, (180, 230, 250, 180))
    P.morro(h * 0.76, 40, 240, 2.4, (120, 180, 90), 5, sombra=(104, 160, 80))

    def samambaia(x: float, y: float, s: float, lado: int) -> None:
        for k in range(6):
            ang = math.radians(-90 + lado * (20 + k * 18))
            comp = (220 - k * 18) * s
            pts = [(x + comp * f * math.cos(ang) + lado * 30 * s * f * f, y + comp * f * math.sin(ang) + 40 * s * f * f)
                   for f in (0, 0.33, 0.66, 1.0)]
            P.traco(pts, 12 * s, (60, 150, 80), 3)
            for f in (0.3, 0.5, 0.7, 0.9):
                px = x + comp * f * math.cos(ang) + lado * 30 * s * f * f
                py = y + comp * f * math.sin(ang) + 40 * s * f * f
                P.el(px, py, 16 * s, 8 * s, (80, 170, 90), 2)
    for x, s, lado in ((w * 0.06, 1.3, 1), (w * 0.94, 1.2, -1), (w * 0.2, 0.8, -1)):
        samambaia(x, h * 0.86, s, lado)
    for x in (w * 0.72, w * 0.5):                         # as cicadáceas (o tronco grosso e as folhas em leque)
        y = h * 0.84
        P.rr(x - 28, y - 160, x + 28, y, 14, (150, 110, 70), 4)
        for k in range(3):
            P.ln([(x - 26, y - 40 - k * 44), (x + 26, y - 20 - k * 44)], 3, (110, 80, 50))
        folhas = [[(x, y - 160), (x + 140 * math.cos(a), y - 160 - 90 * math.sin(a) + 40)] for a in
                  (0.2, 0.8, 1.4, 2.0, 2.6, 3.0)]
        _galhos(P, folhas, 18, (70, 160, 90), 3)
    im = P.final(w, h)
    return _brilhos_suaves(im, [(w * 0.28, h * 0.14, 260, (255, 240, 200), 50)], 60)


def _futuro(rnd: random.Random, acento: tuple, w: int, h: int, sem: set) -> Image.Image:
    """A cidade do futuro: as torres finas com luzes, a cúpula, o trilho suspenso e o chão de neon em perspectiva (os
    carros voadores passam no fabrica_cenas._cenario)."""
    chao = h * 0.66
    P = Pincel(w, h, (30, 20, 70), (230, 120, 200), ate=chao)
    _estrelas(P, rnd, 60, h * 0.3, 4)
    P.el(w * 0.5, chao - 40, 260, 160, (255, 170, 230, 50))
    x = -40.0
    while x < w:                                          # as torres de trás (sem contorno)
        bw, bh = rnd.uniform(60, 120), rnd.uniform(300, 700)
        P.rr(x, chao - bh, x + bw, chao, bw / 2.5, (70, 50, 130))
        x += bw + rnd.uniform(10, 40)
    for k, (tx, larg, alt, cor) in enumerate(((w * 0.14, 90, 820, (90, 220, 240)), (w * 0.36, 70, 600, (255, 120, 220)),
                                              (w * 0.66, 110, 900, (120, 255, 180)), (w * 0.9, 80, 680, (255, 210, 90)))):
        P.rr(tx - larg / 2, chao - alt, tx + larg / 2, chao + 10, larg / 2.2, (52, 40, 100), 5)
        P.rr(tx + larg * 0.05, chao - alt + 30, tx + larg / 2 - 6, chao, larg / 4, (40, 30, 84))
        for j in range(int(alt // 70)):                    # as faixas de luz
            y = chao - alt + 50 + j * 70
            P.rr(tx - larg * 0.35, y, tx + larg * 0.35, y + 10, 5, cor + (220,))
        P.ln([(tx, chao - alt), (tx, chao - alt - 60)], 4, (200, 200, 230))
        P.el(tx, chao - alt - 64, 8, 8, cor, 2)
    P.el(w * 0.52, chao, 170, 120, (110, 200, 255, 120), 5)     # a cúpula
    P.el(w * 0.48, chao - 70, 60, 20, (230, 250, 255, 160))
    trilho = [(x2, chao - 320 + 40 * math.sin(x2 / 260)) for x2 in range(-20, w + 41, 30)]
    P.traco(trilho, 14, (210, 220, 240), 4)                     # o trilho suspenso
    for x2 in range(80, w, 260):
        y2 = chao - 320 + 40 * math.sin(x2 / 260)
        P.rr(x2 - 8, y2, x2 + 8, chao, 4, (120, 110, 170), 3)
    P.rr(-20, chao, w + 20, h + 20, 0, (24, 16, 50), 5)          # o chão de neon
    vx = w * 0.5
    for k in range(-8, 9):
        P.ln([(vx + k * 30, chao), (vx + k * 260, h + 20)], 3, (255, 90, 220, 150))
    for k in range(10):
        y = chao + (h - chao) * ((k + 1) / 10) ** 1.8
        P.ln([(-20, y), (w + 20, y)], 2 + k * 0.4, (90, 220, 255, 130))
    im = P.final(w, h)
    return _brilhos_suaves(im, [(w * 0.66, chao - 500, 260, (120, 255, 180), 30), (w * 0.14, chao - 400, 200, (90, 220, 240), 30),
                                (w * 0.5, chao, 400, (255, 120, 220), 40)], 70)


CENARIOS_37 = {"fundo_mar": _fundo_mar, "caverna": _caverna, "tempestade": _tempestade, "hospital": _hospital,
               "estrada": _estrada, "micro": _micro, "vulcao": _vulcao, "montanha": _montanha,
               "industria": _industria, "pre_historia": _pre_historia, "cidade_futuro": _futuro}


CENARIOS = {"espaco": _espaco, "noite": _noite, "ceu": _ceu, "mar": _mar, "cidade": _cidade,
            "natureza": _natureza, "gelo": _gelo, "calor": _calor, "lousa": _lousa, "fundo": _fundo,
            "cozinha": _cozinha, "corpo": _corpo, "quarto": _quarto}       # 3.5: cozinha, corpo e quarto
CENARIOS.update(CENARIOS_37)                                                # 3.7: mais 11 lugares
