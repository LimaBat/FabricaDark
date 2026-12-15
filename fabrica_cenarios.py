#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
==================================================================
  FÁBRICA DARK — os cenários das cenas animadas na tela toda (2.2)

  O mesmo acabamento dos experimentos e dos bonecos: contorno grosso escuro, sombra chapada (luz vindo de
  cima, à esquerda), brilhos e camadas (longe, meio e perto). Desenhado uma vez por cena, em 2x, e reduzido.
  O que se mexe (estrelas piscando, nuvens, ondas, neve...) continua no fabrica_cenas._cenario.

  Cenários: espaco, noite, ceu, mar, cidade, natureza, gelo, calor, laboratorio, lousa e fundo.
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


CENARIOS = {"espaco": _espaco, "noite": _noite, "ceu": _ceu, "mar": _mar, "cidade": _cidade,
            "natureza": _natureza, "gelo": _gelo, "calor": _calor, "lousa": _lousa, "fundo": _fundo}
