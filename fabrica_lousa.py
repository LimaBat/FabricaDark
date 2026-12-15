#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
==================================================================
  FÁBRICA DARK — a lousa de perto (3.0)

  Nos vídeos animados só os dois apresentadores falam. Quando um deles explica alguma coisa (o que antes era a
  fala do narrador), a câmera dá um zoom na lousa do laboratório: só a lousa na tela, a explicação aparecendo
  escrita a giz no ritmo da fala e a mão de quem fala apontando cada parte.

    > lousa: TÍTULO | coisa -> coisa | DESTAQUE
        TÍTULO     escrito em cima e sublinhado (vazio: a palavra-chave da fala)
        coisas     desenhos a giz (os mesmos da "cena:": terra, sol, foguete, termômetro...). Com "->" vêm
                   ligados por setas; com "+" ou "," ficam lado a lado. "termometro: 200 °C" põe um rótulo
                   embaixo do desenho. Palavra que não é desenho vira texto a giz.
        DESTAQUE   o número (arredondado) ou uma comparação curta, grande e num quadro (1.700 km/h, 200 °C)
    > lousa: @seguir   a tela final: quem fala pede para seguir o programa e aperta o botão de seguir
    > lousa: @comentar MÃE   (3.3) o pedido de comentar: a palavra grande a giz e a mão de quem fala digitando
                             a palavra num painel de comentário (e apertando o botão de enviar)

  Vindo do laboratório, a cena começa com o zoom na lousa; voltando para ele, termina com o zoom saindo.
  Duas lousas seguidas: o apagador limpa o que estava escrito antes da explicação nova.
==================================================================
"""
from __future__ import annotations

import math
import random
import re
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any, Iterator

from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter, ImageFont

import fabrica_elenco as FE
import fabrica_texto as FTX

W, H = 1080, 1920
GIZ = (244, 243, 232)
GIZ_AMARELO = (255, 226, 122)
CONTORNO = FE.CONTORNO
AREA = (96, 150, 984, 1225)        # onde vai a explicação (embaixo ficam o nome de quem fala e a legenda)
CENTRO_LOUSA_LAB = (540, 730)      # o meio da lousa no laboratório (para onde o zoom vai)
DUR_ZOOM = 0.42                    # o zoom entrando na lousa
DUR_SAIDA = 0.36                   # o zoom saindo (quando a cena seguinte é o laboratório)
DUR_APAGAR = 0.38                  # o apagador limpando a lousa anterior
SEGUIR = "@seguir"
COMENTAR = "@comentar"             # 3.3: o pedido de comentar uma palavra (fabrica_pedido)
_SEM = ("interrogacao", "exclamacao", "check", "xis")


# ---------------------------------------------------------------- utilidades
def _lim(x: float, a: float = 0.0, b: float = 1.0) -> float:
    return a if x < a else b if x > b else x


def _suave(x: float) -> float:
    x = _lim(x)
    return x * x * (3 - 2 * x)


def _saida_cubica(x: float) -> float:
    x = _lim(x)
    return 1 - (1 - x) ** 3


def _entrada_cubica(x: float) -> float:
    x = _lim(x)
    return x * x * x


def _mix(a: tuple, b: tuple, k: float) -> tuple:
    return tuple(int(a[i] + (b[i] - a[i]) * k) for i in range(3))


@lru_cache(maxsize=32)
def _fonte(caminho: str, tam: int) -> Any:
    try:
        return ImageFont.truetype(caminho, max(8, int(tam))) if caminho else ImageFont.load_default(size=int(tam))
    except Exception:  # noqa: BLE001
        return ImageFont.load_default(size=int(tam))


def _tem(caminho: str, ch: str) -> bool:
    """3.3: a fonte do giz tem esta letra? Confere desenhando (o PC não tem o fontTools: antes, sem ele, toda letra
    com acento era dada como "faltando" e sumia: "rápido" virava "rpido")."""
    return FTX.tem_glifo(_fonte(caminho, 44) if caminho else _fonte("", 44), ch)


_TROCA_SIMBOLO = {"−": "-", "×": "x", "·": ".", "≈": "~", "→": ">", "÷": "/", "±": "+-", "≠": "=/", "°": "º",
                  "✓": "V", "√": "V"}


def _so_com_glifos(texto: str, caminho: str) -> str:
    """3.3: só troca o que a fonte do giz não tem (letra com acento sem desenho vira a letra sem acento; nunca some)."""
    return FTX.seguro(texto, _fonte(caminho, 44))


# ---------------------------------------------------------------- a lousa de perto (o fundo)
@lru_cache(maxsize=2)
def fundo(semente: int = 5) -> Image.Image:
    """A lousa vista de perto, na tela toda: verde com a luz no meio, as passadas do apagador, o pó do giz e restos
    de contas apagadas; a moldura de madeira nas bordas e a calha com o giz e o apagador embaixo."""
    rnd = random.Random(semente)
    base = Image.new("RGB", (W, H), (22, 47, 40))
    luz = Image.new("L", (W, H), 0)
    ImageDraw.Draw(luz).ellipse([-300, 60, W + 300, H - 120], fill=255)
    base = Image.composite(Image.new("RGB", (W, H), (41, 79, 67)), base, luz.filter(ImageFilter.GaussianBlur(240)))
    marcas = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(marcas)
    for _ in range(11):                                   # as passadas do apagador
        cx, cy = rnd.uniform(80, W - 80), rnd.uniform(140, H - 260)
        comp, ang = rnd.uniform(380, 760), rnd.uniform(-0.3, 0.3)
        dx, dy = math.cos(ang) * comp / 2, math.sin(ang) * comp / 2
        d.line([(cx - dx, cy - dy), (cx + dx, cy + dy)], fill=(255, 255, 255, rnd.randint(9, 17)),
               width=int(rnd.uniform(70, 150)))
    giz = (255, 255, 255, 16)                             # contas e desenhos apagados (bem fracos)
    f = _fonte(_fonte_padrao(), 74)
    for txt, x, y, ang in (("E = mc²", 150, 300, -4), ("F = m·a", 690, 1180, 3), ("2πr", 820, 420, 6),
                           ("H₂O", 170, 1120, -2), ("v = d/t", 600, 1640, -3)):
        lay = Image.new("RGBA", (520, 160), (0, 0, 0, 0))
        ImageDraw.Draw(lay).text((10, 20), _so_com_glifos(txt, _fonte_padrao()), font=f, fill=giz)
        lay = lay.rotate(ang, resample=Image.BICUBIC, expand=True)
        marcas.alpha_composite(lay, (x - 60, y - 60))
    for _ in range(3):                                    # o átomo apagado e uns rabiscos
        cx, cy, r = rnd.uniform(200, 880), rnd.uniform(600, 1500), rnd.uniform(60, 110)
        for ang in (0, 60, -60):
            pts = []
            for i in range(41):
                th = 2 * math.pi * i / 40
                x0, y0 = r * math.cos(th), r * 0.36 * math.sin(th)
                c, s = math.cos(math.radians(ang)), math.sin(math.radians(ang))
                pts.append((cx + x0 * c - y0 * s, cy + x0 * s + y0 * c))
            d.line(pts, fill=(255, 255, 255, 11), width=5)
    marcas = marcas.filter(ImageFilter.GaussianBlur(5))
    base = Image.alpha_composite(base.convert("RGBA"), marcas).convert("RGB")
    grao = Image.effect_noise((W // 2, H // 2), 16).resize((W, H), Image.BICUBIC)
    base = ImageChops.add(base, Image.merge("RGB", [grao] * 3), 1.0, -128)
    po = Image.effect_noise((W, H), 40).point(lambda v: 255 if v > 214 else 0).filter(ImageFilter.GaussianBlur(0.6))
    base.paste((205, 220, 210), (0, 0), po.point(lambda v: v * 28 // 255))       # o pó de giz
    _moldura(base, rnd)
    return base


def _fonte_padrao() -> str:
    try:
        import fabrica as F
        return str(F.achar_fonte(F.carregar_cfg()) or "")
    except Exception:  # noqa: BLE001
        return ""


def _madeira(d: ImageDraw.ImageDraw, caixa: tuple, rnd: random.Random, horizontal: bool = True) -> None:
    x0, y0, x1, y1 = caixa
    d.rectangle(caixa, fill=(146, 100, 60))
    n = 9 if horizontal else 5
    for _ in range(n):                                    # os veios da madeira
        if horizontal:
            y = rnd.uniform(y0 + 6, y1 - 6)
            d.line([(x0, y), (x1, y + rnd.uniform(-5, 5))], fill=(122, 82, 47), width=2)
        else:
            x = rnd.uniform(x0 + 4, x1 - 4)
            d.line([(x, y0), (x + rnd.uniform(-4, 4), y1)], fill=(122, 82, 47), width=2)
    if horizontal:
        d.line([(x0, y0 + 3), (x1, y0 + 3)], fill=(184, 134, 86), width=4)       # a luz de cima
    else:
        d.line([(x0 + 3, y0), (x0 + 3, y1)], fill=(176, 126, 80), width=3)


def _moldura(base: Image.Image, rnd: random.Random) -> None:
    d = ImageDraw.Draw(base, "RGBA")
    m, lado, fundo_y = 58, 30, H - 104
    d.rectangle([0, m, W, m + 26], fill=(0, 0, 0, 46))                             # a sombra da moldura
    d.rectangle([lado, 0, lado + 16, H], fill=(0, 0, 0, 40))
    d.rectangle([W - lado - 16, 0, W - lado, H], fill=(0, 0, 0, 40))
    _madeira(d, (0, 0, W, m), rnd)
    _madeira(d, (0, 0, lado, H), rnd, False)
    _madeira(d, (W - lado, 0, W, H), rnd, False)
    d.line([(0, m), (W, m)], fill=(96, 61, 34), width=4)
    d.line([(lado, m), (lado, H)], fill=(96, 61, 34), width=4)
    d.line([(W - lado, m), (W - lado, H)], fill=(96, 61, 34), width=4)
    d.rectangle([0, fundo_y - 18, W, fundo_y], fill=(0, 0, 0, 52))
    _madeira(d, (0, fundo_y, W, H), rnd)
    d.rectangle([0, fundo_y, W, fundo_y + 22], fill=(170, 118, 72))                # a calha do giz
    d.line([(0, fundo_y + 22), (W, fundo_y + 22)], fill=(96, 61, 34), width=4)
    d.rounded_rectangle([210, fundo_y - 20, 330, fundo_y + 4], radius=11, fill=(248, 248, 244), outline=(160, 160, 150), width=2)
    d.rounded_rectangle([360, fundo_y - 18, 440, fundo_y + 4], radius=10, fill=(255, 205, 205), outline=(170, 130, 130), width=2)
    d.rounded_rectangle([700, fundo_y - 40, 880, fundo_y + 4], radius=8, fill=(78, 58, 118), outline=(44, 30, 70), width=3)
    d.rounded_rectangle([708, fundo_y - 12, 872, fundo_y + 2], radius=4, fill=(228, 228, 236))


# ---------------------------------------------------------------- giz
def _textura(masc: Image.Image, cor: tuple, semente: int, po: int = 70) -> Image.Image:
    """Transforma uma máscara (L) em traço de giz (RGBA): falhas, riscos na direção da escrita e um pouco de pó."""
    w, h = masc.size
    rnd = random.Random(semente)
    grao = Image.effect_noise((w, h), 70).point(lambda v: max(0, min(255, 120 + v)))
    riscos = Image.new("L", (w, h), 255)
    dr = ImageDraw.Draw(riscos)
    for _ in range(max(6, w * h // 1400)):
        y, x0 = rnd.uniform(0, h), rnd.uniform(-20, w)
        dr.line([(x0, y), (x0 + rnd.uniform(20, 70), y + rnd.uniform(-4, 4))], fill=rnd.randint(150, 205), width=2)
    alfa = ImageChops.multiply(ImageChops.multiply(masc, grao), riscos)
    poeira = masc.filter(ImageFilter.GaussianBlur(max(2, min(w, h) // 30))).point(lambda v: v * po // 255)
    out = Image.new("RGBA", (w, h), tuple(cor) + (0,))
    out.putalpha(ImageChops.lighter(alfa, poeira))
    return out


_SUP = "⁰¹²³⁴⁵⁶⁷⁸⁹⁻⁺"
_DE_SUP = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁻⁺", "0123456789-+")


def partes_formula(texto: str) -> list[tuple[str, bool]]:
    """'1,4 x 10^3 km/h' -> [('1,4 × 10', False), ('3', True), (' km/h', False)]: o expoente vai pequeno e
    para cima (a fonte não tem os números sobrescritos, então eles são desenhados assim)."""
    t = (texto or "").replace("**", "^")
    t = re.sub(r"(?<=\d)\s*[xX*]\s*(?=10\s*(\^|[⁰¹²³⁴⁵⁶⁷⁸⁹⁻⁺]))", " × ", t)
    t = re.sub(r"(?<=\d)\s*·\s*(?=10)", " × ", t)
    out: list[tuple[str, bool]] = []
    buf, i = "", 0
    while i < len(t):
        ch = t[i]
        if ch == "^":
            m = re.match(r"\^\s*(?:\(\s*([-+−]?\s*\d+(?:[.,]\d+)?)\s*\)|([-+−]?\d+(?:[.,]\d+)?))", t[i:])
            if m:
                out.append((buf, False))
                buf = ""
                out.append((re.sub(r"\s+", "", m.group(1) or m.group(2)).replace("−", "-"), True))
                i += m.end()
                continue
        if ch in _SUP:
            j = i
            while j < len(t) and t[j] in _SUP:
                j += 1
            out.append((buf, False))
            buf = ""
            out.append((t[i:j].translate(_DE_SUP), True))
            i = j
            continue
        buf += ch
        i += 1
    out.append((buf, False))
    return [(s, sup) for s, sup in out if s]


def giz_texto(texto: str, fonte: str, tam: int, cor: tuple = GIZ, semente: int = 3) -> Image.Image:
    """Uma linha escrita a giz (RGBA recortada), com os expoentes no lugar certo."""
    partes = [(_so_com_glifos(s, fonte), sup) for s, sup in partes_formula(texto)]
    f, fs = _fonte(fonte, tam), _fonte(fonte, int(tam * 0.6))
    larg = sum((fs if sup else f).getlength(s) + (4 if sup else 0) for s, sup in partes)
    pad = max(10, tam // 4)
    w, h = int(larg + pad * 2 + 6), int(tam * 1.6 + pad * 2)
    masc = Image.new("L", (w, h), 0)
    dm = ImageDraw.Draw(masc)
    base = pad + int(tam * 1.18)
    x = float(pad)
    for s, sup in partes:
        ff = fs if sup else f
        dm.text((x + (2 if sup else 0), base - (int(tam * 0.5) if sup else 0)), s, font=ff, fill=255, anchor="ls",
                stroke_width=1, stroke_fill=255)
        x += ff.getlength(s) + (4 if sup else 0)
    out = _textura(masc, cor, semente)
    return out.crop(out.getbbox() or (0, 0, w, h))


def _largura_texto(texto: str, fonte: str, tam: int) -> float:
    f, fs = _fonte(fonte, tam), _fonte(fonte, int(tam * 0.6))
    return sum((fs if sup else f).getlength(_so_com_glifos(s, fonte)) + (4 if sup else 0)
               for s, sup in partes_formula(texto)) + tam * 0.5


def _tremido(pts: list[tuple[float, float]], amp: float, semente: int, passo: float = 18) -> list[tuple[float, float]]:
    """Os pontos do traço com a tremidinha de quem desenha à mão."""
    rnd = random.Random(semente)
    fa, fb, pa, pb = rnd.uniform(0.006, 0.012), rnd.uniform(0.02, 0.04), rnd.uniform(0, 6), rnd.uniform(0, 6)
    out, dist = [], 0.0
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        seg = math.hypot(x1 - x0, y1 - y0)
        n = max(1, int(seg / passo))
        nx, ny = (-(y1 - y0) / seg, (x1 - x0) / seg) if seg else (0.0, 0.0)
        for i in range(n):
            k = i / n
            s = dist + seg * k
            o = amp * (0.7 * math.sin(s * fa + pa) + 0.3 * math.sin(s * fb + pb))
            out.append((x0 + (x1 - x0) * k + nx * o, y0 + (y1 - y0) * k + ny * o))
        dist += seg
    out.append(pts[-1])
    return out


def giz_traco(pts: list[tuple[float, float]], larg: int, cor: tuple, semente: int,
              amp: float = 3.0) -> tuple[Image.Image, tuple[int, int], list[tuple[float, float]]]:
    """Um traço a giz pelos pontos (na tela). Devolve (imagem, canto, caminho dentro da imagem)."""
    cam = _tremido(pts, amp, semente)
    xs, ys = [p[0] for p in cam], [p[1] for p in cam]
    m = larg + 14
    x0, y0 = int(min(xs) - m), int(min(ys) - m)
    w, h = int(max(xs) + m) - x0, int(max(ys) + m) - y0
    loc = [(x - x0, y - y0) for x, y in cam]
    masc = Image.new("L", (w, h), 0)
    dm = ImageDraw.Draw(masc)
    dm.line(loc, fill=255, width=larg, joint="curve")
    for x, y in (loc[0], loc[-1]):
        dm.ellipse([x - larg / 2, y - larg / 2, x + larg / 2, y + larg / 2], fill=255)
    return _textura(masc, cor, semente, po=60), (x0, y0), loc


@lru_cache(maxsize=48)
def icone_giz(nome: str, tam: int, semente: int = 1) -> Image.Image:
    """O desenho da cena (fabrica_cenas.icone) feito a giz: o contorno em giz branco e o miolo pintado com giz
    colorido, em hachura, deixando a lousa aparecer."""
    import fabrica_cenas as FC
    ic = FC.icone(nome, tam)
    w, h = ic.size
    a = ic.getchannel("A")
    solido = a.point(lambda v: 255 if v > 110 else 0)
    lum = ic.convert("RGB").convert("L")
    linhas = ImageChops.multiply(solido, lum.point(lambda v: 255 if v < 78 else 0))
    linhas = linhas.filter(ImageFilter.MaxFilter(3))
    miolo = ImageChops.subtract(solido.filter(ImageFilter.MinFilter(3)), linhas)
    pastel = ImageEnhance.Color(Image.blend(ic.convert("RGB"), Image.new("RGB", (w, h), (255, 255, 255)), 0.34)).enhance(0.8)
    hach = Image.new("L", (w, h), 0)
    dh = ImageDraw.Draw(hach)
    passo = max(6, tam // 30)
    for k in range(-h, w + h, passo):                      # a hachura do giz colorido
        dh.line([(k, h), (k + h * 0.8, 0)], fill=255, width=max(2, passo // 2))
    grao = Image.effect_noise((w, h), 70).point(lambda v: max(0, min(255, 125 + v)))
    preenche = ImageChops.lighter(miolo.point(lambda v: v * 92 // 255),
                                  ImageChops.multiply(miolo, hach).point(lambda v: v * 210 // 255))
    out = pastel.convert("RGBA")
    out.putalpha(ImageChops.multiply(preenche, grao))
    contorno = _textura(linhas, GIZ, semente, po=50)
    return Image.alpha_composite(out, contorno)


# ---------------------------------------------------------------- o que vai escrito
@dataclass
class Explicacao:
    titulo: str = ""
    itens: list = field(default_factory=list)      # [(icone ou "", texto, rótulo)]
    setas: bool = False
    destaque: str = ""
    seguir: bool = False
    comentar: str = ""                             # 3.3: a palavra do pedido de comentar


_RE_NUM = re.compile(r"(?:R\$\s*|US\$\s*)?[-−]?\d[\d.,]*(?:\s*(?:[x×*]\s*10\s*(?:\^\s*[-−]?\d+|[⁰¹²³⁴⁵⁶⁷⁸⁹⁻]+)))?"
                     r"(?:\s*(?:%|°\s?[CF]|º\s?[CF]|graus|km/h|km/s|m/s²?|km²|m²|km|cm|mm|kg|g|t|h|min|s|anos|"
                     r"bilh[õo]es|milh[õo]es|mil|vezes|x)\b)?", re.I)


def _icones(texto: str) -> list[str]:
    import fabrica_cenas as FC
    out: list[str] = []
    t = re.sub(r"\ba gente\b", "nós", texto or "", flags=re.I)        # "a gente" = nós (não é uma multidão)
    for _pos, ic in FC._achar(t, FC._T_ICONES):
        if ic not in out and ic not in _SEM:
            out.append(ic)
    return out


def _palavra_chave(texto: str) -> str:
    m = re.search(r"\*([^*]+)\*", texto or "")
    if m:
        return m.group(1).strip()
    pal = [w for w in re.findall(r"[A-Za-zÀ-ú]+", texto or "") if len(w) > 4]
    return max(pal, key=len) if pal else ""


def interpretar(spec: str, texto: str = "") -> Explicacao:
    """'TÍTULO | terra -> sol | 1.700 km/h' (+ a fala, para completar o que faltar) -> Explicacao."""
    s = (spec or "").strip()
    if s.lower().startswith(SEGUIR):
        return Explicacao(seguir=True)
    if s.lower().startswith(COMENTAR):              # 3.3: "@comentar MÃE"
        resto = s[len(COMENTAR):].strip()
        if re.fullmatch(r"(?i)quem\s+ganha\s*\??", resto):      # 3.3 (item 45): o pedido do Quem ganha?
            return Explicacao(comentar="QUEM GANHA?")
        ws = re.findall(r"[A-Za-zÀ-ÿ]+", resto)
        return Explicacao(comentar=(ws[0] if ws else "jabuticaba").upper())
    partes = [p.strip() for p in s.split("|")]
    while len(partes) < 3:
        partes.append("")
    titulo, meio, destaque = partes[0], partes[1], " | ".join(p for p in partes[2:] if p)
    if not destaque and _RE_NUM.fullmatch(titulo.strip() or "-"):      # "lousa: 1.700 km/h" (só o número)
        titulo, destaque = "", titulo
    setas = "->" in meio or "→" in meio or "=>" in meio
    itens = []
    for tok in re.split(r"\s*(?:->|→|=>|\+|,|;)\s*", meio):
        tok = tok.strip()
        if not tok:
            continue
        nome, rot = (tok.split(":", 1) + [""])[:2] if ":" in tok else (tok, "")
        ics = _icones(nome)
        itens.append((ics[0] if ics else "", nome.strip(), rot.strip()))
    limpo = re.sub(r"[*_]", "", texto or "")
    if not itens and not meio:                       # sem desenho no roteiro: os que a fala cita
        itens = [(ic, ic, "") for ic in _icones(limpo)[:3]]
        setas = len(itens) > 1 and bool(re.search(r"\b(vira|vai|faz|causa|leva|empurra|puxa|esquenta|derrete|"
                                                   r"gira|cai|sobe|e depois|então|entao|por isso)\b", limpo, re.I))
    if not destaque and not partes[2]:
        m = _RE_NUM.search(limpo)
        if m and len(m.group(0).strip()) >= 2 and re.search(r"\d", m.group(0)):
            destaque = m.group(0).strip()
    if not titulo:
        titulo = _palavra_chave(texto)
        if titulo and destaque and _sa(titulo) in _sa(destaque):
            titulo = ""
    return Explicacao(titulo=titulo.strip().upper(), itens=itens[:3], setas=setas, destaque=destaque.strip())


def _sa(s: str) -> str:
    import unicodedata
    return "".join(ch for ch in unicodedata.normalize("NFD", (s or "").lower()) if unicodedata.category(ch) != "Mn")


# ---------------------------------------------------------------- as peças (o que aparece e quando)
@dataclass
class Peca:
    img: Image.Image
    pos: tuple[int, int]
    modo: str = "escrever"           # escrever (da esquerda para a direita) | traco (segue o caminho) | surgir
    dur: float = 0.4
    t0: float = 0.0
    caminho: list | None = None      # traco: os pontos dentro da imagem
    largura: int = 14
    alvo: tuple[float, float] | None = None
    chaves: tuple = ()               # palavras da fala que fazem a peça aparecer (sincronia com a voz)
    escala: bool = False             # surgir com um pulinho

    @property
    def caixa(self) -> tuple[int, int, int, int]:
        return (self.pos[0], self.pos[1], self.pos[0] + self.img.width, self.pos[1] + self.img.height)

    def ponta(self, k: float) -> tuple[float, float]:
        """Onde o dedo fica enquanto a peça aparece (k de 0 a 1)."""
        x0, y0, x1, y1 = self.caixa
        if self.modo == "escrever":
            return (x0 + (x1 - x0) * _lim(k), y1 + 8)
        if self.modo == "traco" and self.caminho:
            px, py = _no_caminho(self.caminho, k)
            return (x0 + px, y0 + py + 10)
        return self.alvo or ((x0 + x1) / 2, y1)


def _comprimento(cam: list) -> list[float]:
    acc = [0.0]
    for (x0, y0), (x1, y1) in zip(cam, cam[1:]):
        acc.append(acc[-1] + math.hypot(x1 - x0, y1 - y0))
    return acc


def _sub_caminho(cam: list, k: float) -> list:
    acc = _comprimento(cam)
    alvo = acc[-1] * _lim(k)
    out = [cam[0]]
    for i in range(1, len(cam)):
        if acc[i] <= alvo:
            out.append(cam[i])
            continue
        seg = acc[i] - acc[i - 1]
        f = (alvo - acc[i - 1]) / seg if seg else 0
        out.append((cam[i - 1][0] + (cam[i][0] - cam[i - 1][0]) * f, cam[i - 1][1] + (cam[i][1] - cam[i - 1][1]) * f))
        break
    return out


def _no_caminho(cam: list, k: float) -> tuple[float, float]:
    return _sub_caminho(cam, k)[-1]


def _parcial(p: Peca, k: float) -> tuple[Image.Image, tuple[int, int]]:
    """A peça aparecendo (k de 0 a 1): a escrita da esquerda para a direita, o traço pelo caminho ou o desenho
    surgindo do meio."""
    if k >= 1:
        return p.img, p.pos
    w, h = p.img.size
    masc = Image.new("L", (w, h), 0)
    dm = ImageDraw.Draw(masc)
    if p.modo == "escrever":
        x = w * k
        dm.rectangle([0, 0, max(0, x - 14), h], fill=255)
        for i in range(14):                               # a borda macia da escrita
            dm.line([(x - 14 + i, 0), (x - 14 + i, h)], fill=255 - i * 18)
    elif p.modo == "traco" and p.caminho:
        sub = _sub_caminho(p.caminho, k)
        if len(sub) >= 2:
            dm.line(sub, fill=255, width=p.largura + 12, joint="curve")
        x, y = sub[0]
        r = (p.largura + 12) / 2
        dm.ellipse([x - r, y - r, x + r, y + r], fill=255)
    else:
        r = math.hypot(w, h) / 2 * _saida_cubica(k)
        dm.ellipse([w / 2 - r, h / 2 - r, w / 2 + r, h / 2 + r], fill=255)
    im = p.img.copy()
    im.putalpha(ImageChops.multiply(p.img.getchannel("A"), masc))
    if p.escala:
        e = 0.82 + 0.18 * _saida_cubica(k)
        nw, nh = max(1, int(w * e)), max(1, int(h * e))
        im = im.resize((nw, nh), Image.BILINEAR)
        return im, (p.pos[0] + (w - nw) // 2, p.pos[1] + (h - nh) // 2)
    return im, p.pos


def _seta(a: tuple[float, float], b: tuple[float, float], semente: int, cor: tuple = GIZ,
          larg: int = 12) -> Peca:
    """Uma seta a giz de a até b (um pouco curva), com a ponta desenhada no fim."""
    mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
    dx, dy = b[0] - a[0], b[1] - a[1]
    dist = math.hypot(dx, dy) or 1
    nx, ny = -dy / dist, dx / dist
    curva = dist * 0.12
    pts = []
    for i in range(13):                                   # curva de Bézier simples
        t = i / 12
        cx, cy = mx + nx * curva, my + ny * curva
        pts.append(((1 - t) ** 2 * a[0] + 2 * (1 - t) * t * cx + t * t * b[0],
                    (1 - t) ** 2 * a[1] + 2 * (1 - t) * t * cy + t * t * b[1]))
    tx, ty = pts[-1][0] - pts[-3][0], pts[-1][1] - pts[-3][1]
    ang = math.atan2(ty, tx)
    ponta = max(26, larg * 2.6)
    p1 = (b[0] - ponta * math.cos(ang - 0.55), b[1] - ponta * math.sin(ang - 0.55))
    p2 = (b[0] - ponta * math.cos(ang + 0.55), b[1] - ponta * math.sin(ang + 0.55))
    img, pos, cam = giz_traco(pts + [p1, b, p2], larg, cor, semente, amp=2.0)
    return Peca(img, pos, "traco", 0.3, caminho=cam, largura=larg, alvo=b)


def _caixa_giz(x0: float, y0: float, x1: float, y1: float, semente: int, cor: tuple) -> Peca:
    r = 26
    pts = []
    for cx, cy, a0 in ((x1 - r, y0 + r, -90), (x1 - r, y1 - r, 0), (x0 + r, y1 - r, 90), (x0 + r, y0 + r, 180)):
        for i in range(7):
            th = math.radians(a0 + 90 * i / 6)
            pts.append((cx + r * math.cos(th), cy + r * math.sin(th)))
    pts = [(x0 + r + 10, y0 - 2)] + pts + [(x0 + r + 40, y0 + 3)]      # o fim passa um pouco do começo
    img, pos, cam = giz_traco(pts, 9, cor, semente, amp=3.2)
    return Peca(img, pos, "traco", 0.45, caminho=cam, largura=9, alvo=((x0 + x1) / 2, y1 + 6))


def _tempo_palavras(palavras: list, chaves: tuple, desde: float) -> float | None:
    """Quando a fala diz uma das palavras (para a peça aparecer junto com a voz)."""
    if not chaves:
        return None
    for ini, _fim, pal in palavras:
        if ini < desde - 0.05:
            continue
        p = _sa(re.sub(r"[^\wÀ-ú.,]", "", str(pal)))
        if not p:
            continue
        for ch in chaves:
            if ch == "#num" and re.search(r"\d", p):
                return ini
            if ch != "#num" and len(ch) >= 3 and (p.startswith(ch) or (len(p) >= 4 and ch.startswith(p))):
                return ini
    return None


def _chaves_icone(ic: str, nome: str) -> tuple:
    import fabrica_cenas as FC
    out = {_sa(nome)[:6]} if nome else set()
    for sin, chave in FC._T_ICONES:
        if chave == ic and " " not in sin:
            out.add(_sa(sin)[:6])
    return tuple(x for x in out if len(x) >= 3)


def montar(ex: Explicacao, fonte: str, cor_fala: tuple, semente: int) -> list[Peca]:
    """Distribui o título, os desenhos e o destaque na lousa (de cima para baixo, centralizados)."""
    x0, y0, x1, y1 = AREA
    larg = x1 - x0
    blocos: list[tuple[str, Any]] = []
    vao = 64
    # título (até 2 linhas)
    tit_imgs: list[Image.Image] = []
    if ex.titulo:
        for tam in range(92, 47, -4):
            linhas = _quebrar(ex.titulo, fonte, tam, larg - 40)
            if len(linhas) <= 2:
                break
        tit_imgs = [giz_texto(li, fonte, tam, GIZ, semente + i) for i, li in enumerate(linhas[:2])]
        blocos.append(("titulo", sum(im.height for im in tit_imgs) + 10 * (len(tit_imgs) - 1) + 34))
    # desenhos
    n = len(ex.itens)
    tam_ic = 0
    if n:
        vao_it = 150 if ex.setas else 60
        tam_ic = int(min(330 if n > 1 else 380, (larg - vao_it * (n - 1)) / n))
        com_rotulo = any(rot for _ic, _t, rot in ex.itens)
        blocos.append(("itens", tam_ic + (70 if com_rotulo else 0)))
    # destaque
    dest_img = None
    if ex.destaque:
        for tam in range(132, 55, -6):
            if _largura_texto(ex.destaque, fonte, tam) <= larg - 110:
                break
        dest_img = giz_texto(ex.destaque, fonte, tam, GIZ_AMARELO, semente + 7)
        blocos.append(("destaque", dest_img.height + 76))
    if not blocos:
        return []
    total = sum(h for _k, h in blocos) + vao * (len(blocos) - 1)
    k_enc = min(1.0, (y1 - y0) / total)                 # não cabe: encolhe os desenhos
    if k_enc < 1 and tam_ic:
        tam_ic = int(tam_ic * k_enc)
        blocos = [(k, (tam_ic + (70 if any(r for _i, _t, r in ex.itens) else 0)) if k == "itens" else h)
                  for k, h in blocos]
        total = sum(h for _k, h in blocos) + vao * (len(blocos) - 1)
    y = y0 + max(0, (y1 - y0 - total) / 2) - (40 if len(blocos) == 1 else 0)
    pecas: list[Peca] = []
    for qual, alt in blocos:
        if qual == "titulo":
            yy = y
            for i, im in enumerate(tit_imgs):
                px = int((W - im.width) / 2)
                pecas.append(Peca(im, (px, int(yy)), "escrever", _lim(0.25 + 0.025 * len(ex.titulo), 0.35, 0.9),
                                  alvo=(px + im.width * 0.15, yy + im.height + 6)))
                yy += im.height + 10
            ux0 = W / 2 - min(larg / 2 - 30, max(im.width for im in tit_imgs) / 2 + 20)
            ux1 = W - ux0
            sub = giz_traco([(ux0, yy + 6), ((ux0 + ux1) / 2, yy + 12), (ux1, yy + 4)], 10,
                            _mix(cor_fala, (255, 255, 255), 0.25), semente + 3, amp=2.5)
            pecas.append(Peca(sub[0], sub[1], "traco", 0.25, caminho=sub[2], largura=10, alvo=(ux1 - 40, yy + 20)))
        elif qual == "itens":
            vao_it = 150 if ex.setas else 60
            larg_tot = n * tam_ic + vao_it * (n - 1)
            xx = (W - larg_tot) / 2
            centros = []
            for j, (ic, txt, rot) in enumerate(ex.itens):
                if ic:
                    im = icone_giz(ic, tam_ic, semente + j)
                    chaves = _chaves_icone(ic, txt)
                else:
                    tt = (txt or "").upper()
                    tam_t = 72
                    while tam_t > 34 and _largura_texto(tt, fonte, tam_t) > tam_ic + vao_it * 0.6:
                        tam_t -= 4
                    im = giz_texto(tt, fonte, tam_t, GIZ, semente + 11 + j)
                    chaves = tuple(_sa(w)[:6] for w in re.findall(r"[A-Za-zÀ-ú]{3,}", txt or ""))
                cx = xx + tam_ic / 2
                cy = y + tam_ic / 2
                px, py = int(cx - im.width / 2), int(cy - im.height / 2)
                pecas.append(Peca(im, (px, py), "surgir" if ic else "escrever", 0.42 if ic else 0.35,
                                  alvo=(cx - im.width * 0.28, py + im.height * 0.92), chaves=chaves, escala=bool(ic)))
                if rot:
                    ri = giz_texto(rot.upper(), fonte, 50, GIZ_AMARELO, semente + 21 + j)
                    if ri.width > tam_ic + vao_it - 10:
                        k = (tam_ic + vao_it - 10) / ri.width
                        ri = ri.resize((int(ri.width * k), int(ri.height * k)), Image.LANCZOS)
                    pecas.append(Peca(ri, (int(cx - ri.width / 2), int(y + tam_ic + 8)), "escrever", 0.3,
                                      alvo=(cx - ri.width * 0.2, y + tam_ic + 8 + ri.height)))
                centros.append((cx, cy))
                if j and ex.setas:
                    a = (centros[j - 1][0] + tam_ic * 0.45, cy)
                    b = (cx - tam_ic * 0.45, cy)
                    if b[0] - a[0] > 40:
                        seta = _seta(a, b, semente + 31 + j, _mix(cor_fala, (255, 255, 255), 0.35))
                        pecas.insert(len(pecas) - (2 if rot else 1), seta)
                xx += tam_ic + vao_it
        elif qual == "destaque" and dest_img is not None:
            px, py = int((W - dest_img.width) / 2), int(y + 38)
            pecas.append(Peca(dest_img, (px, py), "escrever", _lim(0.3 + 0.03 * len(ex.destaque), 0.4, 0.95),
                              alvo=(px + dest_img.width * 0.12, py + dest_img.height + 8), chaves=("#num",)))
            pecas.append(_caixa_giz(px - 46, py - 30, px + dest_img.width + 46, py + dest_img.height + 30,
                                    semente + 41, _mix(cor_fala, (255, 255, 255), 0.3)))
        y += alt + vao
    return pecas


def _quebrar(texto: str, fonte: str, tam: int, larg_max: float) -> list[str]:
    linhas, atual = [], ""
    for p in texto.split():
        teste = (atual + " " + p).strip()
        if not atual or _largura_texto(teste, fonte, tam) <= larg_max:
            atual = teste
        else:
            linhas.append(atual)
            atual = p
    if atual:
        linhas.append(atual)
    return linhas


def agendar(pecas: list[Peca], palavras: list, inicio: float, fim: float) -> None:
    """Quando cada peça aparece: na ordem, junto com a palavra da fala que fala dela (se houver), e tudo pronto
    antes do fim da cena."""
    t = inicio
    for p in pecas:
        quando = _tempo_palavras(palavras, p.chaves, t)
        p.t0 = max(t, quando - 0.12) if quando is not None else t
        t = p.t0 + p.dur + 0.05
    if not pecas:
        return
    ult = max(p.t0 + p.dur for p in pecas)
    if ult > fim and ult > inicio:
        k = max(0.15, (fim - inicio) / (ult - inicio))
        for p in pecas:
            p.t0 = inicio + (p.t0 - inicio) * k
            p.dur = max(0.12, p.dur * k)


# ---------------------------------------------------------------- a mão de quem fala
@lru_cache(maxsize=6)
def luva(q: str) -> tuple[Image.Image, float]:
    """A mão de luva branca apontando, desenhada com o pulso no meio da imagem e o dedo para a direita.
    Devolve (imagem quadrada RGBA, distância do pulso até a ponta do dedo)."""
    S = 3
    lado = 520
    im = Image.new("RGBA", (lado * S, lado * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    cx, cy = lado / 2, lado / 2                           # o pulso
    b = 6                                                 # a grossura do contorno
    branco, sombra = (252, 252, 250), (214, 214, 226)

    def el(x: float, y: float, rx: float, ry: float, cor: tuple, borda: float = 0) -> None:
        d.ellipse([(x - rx - borda) * S, (y - ry - borda) * S, (x + rx + borda) * S, (y + ry + borda) * S], fill=cor)

    def capsula(x0: float, y0: float, x1: float, y1: float, r: float, cor: tuple, borda: float = 0) -> None:
        d.line([(x0 * S, y0 * S), (x1 * S, y1 * S)], fill=cor, width=int((r + borda) * 2 * S))
        el(x0, y0, r, r, cor, borda)
        el(x1, y1, r, r, cor, borda)

    palma = (cx + 78, cy + 4, 50, 44)
    dedo = (cx + 116, cy - 18, cx + 196, cy - 22, 15)
    polegar = (cx + 96, cy - 34, cx + 126, cy - 58, 13)
    dobrados = [(cx + 124, cy + 6, 17), (cx + 120, cy + 30, 16), (cx + 108, cy + 48, 15)]
    punho = (cx + 14, cy - 50, cx + 40, cy + 54)
    for borda, cor in ((b, CONTORNO), (0, branco)):      # primeiro o contorno (tudo um pouco maior), depois o branco
        capsula(*polegar, cor, borda)
        el(*palma, cor, borda)
        capsula(*dedo, cor, borda)
        for x, y, r in dobrados:
            el(x, y, r, r, cor, borda)
        x0, y0, x1, y1 = punho
        d.rounded_rectangle([(x0 - borda) * S, (y0 - borda) * S, (x1 + borda) * S, (y1 + borda) * S],
                            radius=int((12 + borda) * S), fill=cor)
    el(cx + 74, cy + 24, 36, 18, sombra)                  # a sombra embaixo da palma
    for x, y, r in dobrados:                              # a divisão entre os dedos dobrados
        d.arc([(x - r) * S, (y - r) * S, (x + r) * S, (y + r) * S], 200, 330, fill=CONTORNO, width=int(3 * S))
    d.line([((punho[0] + punho[2]) / 2 * S, (punho[1] + 10) * S), ((punho[0] + punho[2]) / 2 * S, (punho[3] - 10) * S)],
           fill=sombra, width=int(5 * S))                 # o friso do punho da luva
    d.line([((cx + 128) * S, (cy - 26) * S), ((cx + 186) * S, (cy - 28) * S)], fill=(255, 255, 255), width=int(4 * S))
    out = im.resize((lado, lado), Image.LANCZOS)
    return out, math.hypot(196 + 15, 22)


@lru_cache(maxsize=96)
def _luva_girada(q: str, graus: int) -> Image.Image:
    im, _ = luva(q)
    return im.rotate(-graus, resample=Image.BICUBIC, center=(im.width / 2, im.height / 2))


def desenhar_mao(fr: Image.Image, q: str, ponta: tuple[float, float], ombro: tuple[float, float]) -> None:
    """O braço de quem fala (na cor do corpo, fininho como no desenho) saindo de fora da tela até a mão que
    aponta para `ponta`."""
    im, alcance = luva(q)
    ang = math.atan2(ponta[1] - ombro[1], ponta[0] - ombro[0])
    graus = int(round(math.degrees(ang)))
    pulso = (ponta[0] - math.cos(math.radians(graus)) * (alcance - 6), ponta[1] - math.sin(math.radians(graus)) * (alcance - 6))
    # o braço: uma curva de "macarrão" do ombro até o pulso
    mx, my = (ombro[0] + pulso[0]) / 2, (ombro[1] + pulso[1]) / 2
    dx, dy = pulso[0] - ombro[0], pulso[1] - ombro[1]
    dist = math.hypot(dx, dy) or 1
    lado = -1 if ombro[0] < W / 2 else 1
    cx, cy = mx + (-dy / dist) * dist * 0.10 * lado, my + (dx / dist) * dist * 0.10 * lado
    pts = []
    for i in range(25):
        t = i / 24
        pts.append(((1 - t) ** 2 * ombro[0] + 2 * (1 - t) * t * cx + t * t * pulso[0],
                    (1 - t) ** 2 * ombro[1] + 2 * (1 - t) * t * cy + t * t * pulso[1]))
    larg, borda = 34, 6
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    m = larg + borda + 4
    bx0, by0 = int(max(0, min(xs) - m)), int(max(0, min(ys) - m))
    bx1, by1 = int(min(W, max(xs) + m)), int(min(H, max(ys) + m))
    if bx1 > bx0 and by1 > by0:
        loc = [(x - bx0, y - by0) for x, y in pts]
        tam = (bx1 - bx0, by1 - by0)
        m_out, m_in, m_luz = Image.new("L", tam, 0), Image.new("L", tam, 0), Image.new("L", tam, 0)
        for msk, w_ in ((m_out, larg + borda * 2), (m_in, larg)):
            dd = ImageDraw.Draw(msk)
            dd.line(loc, fill=255, width=int(w_), joint="curve")
            x, y = loc[-1]
            dd.ellipse([x - w_ / 2, y - w_ / 2, x + w_ / 2, y + w_ / 2], fill=255)
        luz = [(x + (-dy / dist) * larg * 0.2 * -lado, y + (dx / dist) * larg * 0.2 * -lado) for x, y in loc]
        ImageDraw.Draw(m_luz).line(luz[2:-2], fill=110, width=int(larg * 0.26), joint="curve")
        cor = FE.COR.get(q, (200, 200, 200))
        regiao = fr.crop((bx0, by0, bx1, by1))
        regiao.paste(CONTORNO, (0, 0), m_out.filter(ImageFilter.GaussianBlur(0.7)))
        regiao.paste(cor, (0, 0), m_in.filter(ImageFilter.GaussianBlur(0.7)))
        regiao.paste(_mix(cor, (255, 255, 255), 0.45), (0, 0), ImageChops.multiply(m_luz.filter(ImageFilter.GaussianBlur(2)), m_in))
        fr.paste(regiao, (bx0, by0))
    g = _luva_girada(q, graus)
    fr.paste(g, (int(pulso[0] - g.width / 2), int(pulso[1] - g.height / 2)), g)


# ---------------------------------------------------------------- o botão de seguir (a tela final)
def _botao_seguir(fonte: str, cor: tuple, apertado: bool) -> Image.Image:
    texto = "SEGUINDO" if apertado else "SEGUIR"
    f = _fonte(fonte, 62)
    lw = max(f.getlength("SEGUINDO"), f.getlength("SEGUIR"))
    w, h = int(lw + 190), 132
    im = Image.new("RGBA", (w + 24, h + 30), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([12, 22, w + 12, h + 22], radius=h // 2, fill=(0, 0, 0, 110))
    fundo_b = (60, 60, 64) if apertado else cor
    d.rounded_rectangle([12, 10, w + 12, h + 10], radius=h // 2, fill=fundo_b, outline=(255, 255, 255), width=5)
    cx, cy = 12 + 70, 10 + h / 2
    if apertado:                                          # o "certinho"
        d.line([(cx - 22, cy + 2), (cx - 6, cy + 18), (cx + 24, cy - 16)], fill=(255, 255, 255), width=12, joint="curve")
    else:                                                 # o "+"
        d.line([(cx - 22, cy), (cx + 22, cy)], fill=(255, 255, 255), width=12)
        d.line([(cx, cy - 22), (cx, cy + 22)], fill=(255, 255, 255), width=12)
    d.text(FTX.origem_centrada(texto, f, 12 + 112 + lw / 2, cy), texto, font=f, fill=(255, 255, 255),
           anchor="la")                                    # 3.3: no meio do botão pela tinta
    return im


def _coracao(cheio: bool, cor: tuple) -> Image.Image:
    S, r = 3, 66
    im = Image.new("RGBA", (r * 2 * S + 40 * S, r * 2 * S + 40 * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    c = r * S + 20 * S
    d.ellipse([c - r * S + 6 * S, c - r * S + 14 * S, c + r * S + 6 * S, c + r * S + 14 * S], fill=(0, 0, 0, 110))
    d.ellipse([c - r * S, c - r * S, c + r * S, c + r * S], fill=(255, 255, 255))
    pts = []
    for i in range(60):
        t = 2 * math.pi * i / 60
        x = 16 * math.sin(t) ** 3
        y = -(13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t))
        pts.append((c + x * 2.5 * S, c + y * 2.5 * S + 4 * S))
    d.polygon(pts, fill=cor if cheio else (180, 180, 180))
    return im.resize((im.width // S, im.height // S), Image.LANCZOS)


def montar_seguir(fonte: str, nome_prog: str, cor_fala: tuple, semente: int) -> tuple[list[Peca], dict]:
    """A tela final: a logo, "CURTIU? SEGUE A GENTE!" a giz, as setas e o botão de seguir com o coração."""
    import fabrica_programa as FP
    pecas: list[Peca] = []
    try:
        logo = FP._com_sombra(FP._logo(300, fonte, nome_prog))
        if logo.width > 900:
            k = 900 / logo.width
            logo = logo.resize((int(logo.width * k), int(logo.height * k)), Image.LANCZOS)
        pecas.append(Peca(logo, (int((W - logo.width) / 2), 160), "surgir", 0.45, escala=True,
                          alvo=(W / 2 - logo.width * 0.25, 160 + logo.height * 0.95)))
        y = 160 + logo.height + 24
    except Exception:  # noqa: BLE001
        y = 240
    t1 = giz_texto("CURTIU?", fonte, 76, _mix(cor_fala, (255, 255, 255), 0.35), semente)
    pecas.append(Peca(t1, (int((W - t1.width) / 2), int(y)), "escrever", 0.35,
                      alvo=((W - t1.width) / 2 + 20, y + t1.height + 6), chaves=("curti",)))
    y += t1.height + 12
    t2 = giz_texto("SEGUE A GENTE!", fonte, 104, GIZ, semente + 1)
    if t2.width > 900:
        k = 900 / t2.width
        t2 = t2.resize((int(t2.width * k), int(t2.height * k)), Image.LANCZOS)
    pecas.append(Peca(t2, (int((W - t2.width) / 2), int(y)), "escrever", 0.55,
                      alvo=((W - t2.width) / 2 + 40, y + t2.height + 6), chaves=("segue", "siga", "seguir")))
    info_i = len(pecas) - 1
    y += t2.height + 18
    sub = giz_traco([(W / 2 - t2.width / 2, y), (W / 2, y + 7), (W / 2 + t2.width / 2, y - 2)], 10,
                    GIZ_AMARELO, semente + 2, amp=2.5)
    pecas.append(Peca(sub[0], sub[1], "traco", 0.25, caminho=sub[2], largura=10))
    yb = max(y + 150, 1010)
    for lado in (-1, 1):                                  # as duas setas descendo até o botão
        a = (W / 2 + lado * 300, y + 40)
        b = (W / 2 + lado * 190, yb - 96)
        s = _seta(a, b, semente + 5 + lado, GIZ_AMARELO, 11)
        s.dur = 0.22
        pecas.append(s)
    info = {"y_botao": yb, "peca_segue": info_i}
    return pecas, info


def inicio_botao(c: Any, dur: float) -> float:
    """(Tela final) quando o botão de seguir aparece, em segundos desde o começo da cena. O "clique" vem 0,85 s
    depois (o mesmo tempo do botão das outras cenas, em fabrica.eventos_cta e no som de fabrica.eventos_sfx)."""
    t = getattr(c, "cta_rel", None)
    if isinstance(t, (int, float)):
        return float(t)
    return _lim(dur * 0.45, 0.6, max(0.6, dur - 1.2))


# ---------------------------------------------------------------- 3.3: o pedido de comentar (a tela do fim)
LARG_PAINEL, ALT_PAINEL = 880, 182


def montar_comentar(fonte: str, palavra: str, cor_fala: tuple, semente: int) -> tuple[list[Peca], dict]:
    """"COMENTA:" a giz e a palavra bem grande (amarela), para ninguém errar a grafia; embaixo, o painel de
    comentário onde a mão digita (desenhado em quadros())."""
    pecas: list[Peca] = []
    y = 250
    t1 = giz_texto("COMENTA:", fonte, 88, _mix(cor_fala, (255, 255, 255), 0.35), semente)
    pecas.append(Peca(t1, (int((W - t1.width) / 2), y), "surgir", 0.28, escala=True, chaves=("coment",),
                      alvo=(W / 2, y + t1.height)))
    y += t1.height + 26
    tam = 240
    while tam > 70 and _largura_texto(palavra, fonte, tam) > 880:
        tam -= 10
    t2 = giz_texto(palavra, fonte, tam, GIZ_AMARELO, semente + 1)
    pecas.append(Peca(t2, (int((W - t2.width) / 2), y), "surgir", 0.32, escala=True, chaves=(_sa(palavra)[:6],),
                      alvo=(W / 2, y + t2.height)))
    y += t2.height
    return pecas, {"y_painel": int(max(y + 40 + ALT_PAINEL / 2, 1010))}


def _painel_comentario(cor_avatar: tuple) -> Image.Image:
    """O painel de comentário (como o do celular): o avatar na cor de quem fala e o campo branco."""
    S = 2
    w, h = LARG_PAINEL * S, ALT_PAINEL * S
    im = Image.new("RGBA", (w + 24 * S, h + 30 * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([12 * S, 22 * S, w + 12 * S, h + 22 * S], radius=h // 2, fill=(0, 0, 0, 110))
    d.rounded_rectangle([12 * S, 10 * S, w + 12 * S, h + 10 * S], radius=h // 2, fill=(255, 255, 255),
                        outline=CONTORNO, width=6 * S)
    cx, cy, r = (12 + 32 + 54) * S, (10 + ALT_PAINEL / 2) * S, 54 * S
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=cor_avatar, outline=CONTORNO, width=5 * S)
    d.ellipse([cx - 19 * S, cy - 34 * S, cx + 19 * S, cy + 4 * S], fill=(255, 255, 255))
    d.chord([cx - 32 * S, cy + 10 * S, cx + 32 * S, cy + 66 * S], 180, 360, fill=(255, 255, 255))
    return im.resize((im.width // S, im.height // S), Image.LANCZOS)


def _botao_enviar(cor: tuple) -> Image.Image:
    S, d0 = 3, 112
    im = Image.new("RGBA", (d0 * S, d0 * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse([3 * S, 3 * S, (d0 - 3) * S, (d0 - 3) * S], fill=cor, outline=CONTORNO, width=5 * S)
    c = d0 * S / 2
    d.polygon([(c - 20 * S, c - 24 * S), (c + 28 * S, c), (c - 20 * S, c + 24 * S), (c - 10 * S, c)],
              fill=(255, 255, 255))
    return im.resize((d0, d0), Image.LANCZOS)


def tempos_comentar(palavras: list, palavra: str, inicio: float, fim_util: float) -> tuple[float, float, float]:
    """(começa a digitar, termina de digitar, aperta enviar), em segundos da cena: a digitação vai do "comenta"
    até o fim da palavra falada."""
    t_com = _tempo_palavras(palavras, ("coment",), 0.0)
    alvo = _sa(palavra)
    fim_pal = next((b for a, b, w in palavras if _sa(re.sub(r"[^\wÀ-ú]", "", str(w))) == alvo), None)
    ini = max(inicio + 0.15, t_com if t_com is not None else inicio + 0.35)
    fim = max(ini + 0.35, (fim_pal + 0.05) if fim_pal is not None else ini + 0.8)
    fim = min(fim, max(ini + 0.3, fim_util - 0.25))
    return ini, fim, min(fim + 0.18, max(fim, fim_util - 0.02))


# ---------------------------------------------------------------- a cena inteira
def _quadro_lab(n_dupla: tuple, fala: str, exprs: dict, semente: int, fonte: Any, fn: Any,
                sem_placa: bool = False) -> Image.Image:
    """Um quadro do laboratório (com a dupla atrás da bancada), de onde o zoom sai ou para onde ele volta."""
    import fabrica_lab as FL
    try:
        return next(FL.quadros_conversa(1, 30, n_dupla, fala, exprs, [0.0], semente, False, fonte, fn,
                                        sem_placa=sem_placa)).convert("RGB")
    except Exception:  # noqa: BLE001
        return FL.fundo().copy()


def _zoom(lab: Image.Image, z: float) -> Image.Image:
    """O laboratório com zoom z na direção da lousa."""
    u = (z - 1) / 2.4
    cx = W / 2 + (CENTRO_LOUSA_LAB[0] - W / 2) * _lim(u * 1.4)
    cy = H / 2 + (CENTRO_LOUSA_LAB[1] - H / 2) * _lim(u * 1.4)
    w, h = W / z, H / z
    x0 = _lim(cx - w / 2, 0, W - w)
    y0 = _lim(cy - h / 2, 0, H - h)
    return lab.resize((W, H), Image.BILINEAR, box=(x0, y0, x0 + w, y0 + h))


def quadros(c: Any, n: int, fps: int, dupla: tuple[str, str], fala: str, env: list[float], fonte: Any,
            fn: Any, semente: int, estado: dict | None = None, cor_botao: tuple = (229, 56, 59),
            nome_prog: str = "", sem_placa: bool = False, zoom: bool = True,
            mao: bool = True) -> Iterator[Image.Image]:
    """Os quadros da cena da lousa (RGB 1080x1920)."""
    estado = estado if estado is not None else {}
    fonte_s = str(fonte or "")
    dur = n / fps
    q = fala if fala in dupla else dupla[0]
    cor_fala = FE.DESTAQUE.get(q, (220, 220, 220))
    anterior = getattr(c, "plano_anterior", "")
    seguinte = getattr(c, "plano_seguinte", "")
    ex = interpretar(getattr(c, "anim_dados", ""), getattr(c, "texto", ""))
    base = fundo().copy()
    exprs = getattr(c, "exprs", None) or {x: "neutro" for x in dupla}
    zoom_in = zoom and anterior == "lab" and dur >= 1.2
    zoom_out = zoom and seguinte == "lab" and dur >= 1.8     # 3.3: o pedido pode vir antes do fecho
    t_zoom = DUR_ZOOM if zoom_in else 0.0
    lab = _quadro_lab(dupla, q, exprs, semente, fonte, fn, sem_placa) if (zoom_in or zoom_out) else None
    velho = estado.get("conteudo") if anterior == "lousa" else None
    t_apagar = DUR_APAGAR if velho is not None and dur >= 1.0 else 0.0
    inicio = t_zoom + t_apagar + 0.05
    fim_util = dur - (DUR_SAIDA if zoom_out else 0.0) - 0.3
    palavras = [(a - c.inicio, b - c.inicio, w) for a, b, w in (getattr(c, "palavras", None) or [])]
    info: dict = {}
    if ex.seguir:
        pecas, info = montar_seguir(fonte_s, nome_prog, cor_fala, semente)
    elif ex.comentar:                                     # 3.3: o pedido de comentar a palavra
        pecas, info = montar_comentar(fonte_s, ex.comentar, cor_fala, semente)
    else:
        pecas = montar(ex, fonte_s, cor_fala, semente)
    agendar(pecas, palavras, inicio, max(inicio + 0.3, fim_util))
    painel = None
    if ex.comentar:
        painel = _painel_comentario(cor_fala)
        envio = (_botao_enviar((196, 196, 200)), _botao_enviar(cor_botao))
        ini_dig, fim_dig, t_envia = tempos_comentar(palavras, ex.comentar, inicio, fim_util)
        tam_dig = 96
        larg_txt = LARG_PAINEL - 150 - 150
        while tam_dig > 40 and _largura_texto(ex.comentar, fonte_s, tam_dig) > larg_txt:
            tam_dig -= 4
        f_dig = _fonte(fonte_s, tam_dig)
        f_dica = _fonte(fonte_s, 40)
    t_tap = None
    if ex.seguir:          # o botão entra quando "SEGUE A GENTE!" acaba de ser escrito; o clique, 0,85 s depois
        ps = pecas[info["peca_segue"]] if 0 <= info.get("peca_segue", -1) < len(pecas) else None
        t_entra = (ps.t0 + ps.dur + 0.05) if ps is not None else inicio_botao(c, dur)
        t_entra = _lim(t_entra, inicio + 0.2, max(inicio + 0.2, dur - 1.15))
        t_tap = t_entra + 0.85
    try:
        c.lousa_tiques = [p.t0 for p in pecas if p.modo == "surgir"]
        if t_tap is not None:
            c.cta_rel = t_tap - 0.85
    except Exception:  # noqa: BLE001
        pass
    botao = (_botao_seguir(fonte_s, cor_botao, False), _botao_seguir(fonte_s, cor_botao, True)) if ex.seguir else None
    coracao = (_coracao(False, cor_botao), _coracao(True, cor_botao)) if ex.seguir else None
    lado = 0 if q == dupla[0] else 1                      # 3.3: no trio, o 2º e o 3º entram pela direita
    ombro_x = -150 if lado == 0 else W + 150
    pronto = Image.new("RGBA", (W, H), (0, 0, 0, 0))       # as peças já terminadas
    feitas: set[int] = set()
    ponta = estado.get("ponta") if anterior == "lousa" else None
    ultima = None
    for i in range(n):
        t = i / fps
        fr = base.copy()
        # o apagador limpando a explicação anterior
        if velho is not None and t < t_zoom + t_apagar:
            k = _lim((t - t_zoom) / t_apagar) if t_apagar else 1.0
            xa = -160 + (W + 320) * _suave(k)
            if xa < W + 160:
                resto = velho.copy()
                corte = Image.new("L", (W, H), 255)
                ImageDraw.Draw(corte).rectangle([0, 0, max(0, xa), H], fill=0)
                resto.putalpha(ImageChops.multiply(resto.getchannel("A"), corte))
                fr.paste(resto, (0, 0), resto)
                _apagador(fr, xa, t)
        # as peças
        alvo = None
        for j, p in enumerate(pecas):
            if j in feitas or t < p.t0:
                continue
            k = (t - p.t0) / p.dur if p.dur > 0 else 1.0
            if k >= 1:
                pronto.alpha_composite(p.img, p.pos)
                feitas.add(j)
                alvo = p.alvo or p.ponta(1.0)
                continue
        fr.paste(pronto, (0, 0), pronto)
        for j, p in enumerate(pecas):
            if j in feitas or t < p.t0:
                continue
            k = (t - p.t0) / p.dur if p.dur > 0 else 1.0
            im, pos = _parcial(p, k)
            fr.paste(im, pos, im)
            alvo = p.ponta(k)
        if alvo is None:
            ativos = [p for j, p in enumerate(pecas) if j in feitas]
            alvo = (ativos[-1].alvo or ativos[-1].ponta(1.0)) if ativos else None
        # o botão de seguir (a tela final)
        if botao is not None and coracao is not None:
            yb = info["y_botao"]
            t_entra = (t_tap - 0.85) if t_tap is not None else dur * 0.4
            if t >= t_entra:
                apertado = t_tap is not None and t >= t_tap
                bi = botao[1 if apertado else 0]
                e = 0.6 + 0.4 * _saida_cubica((t - t_entra) / 0.22)
                if t_tap is not None and t_tap - 0.06 <= t < t_tap + 0.12:
                    e *= 0.93
                ci = coracao[1 if (t_tap is not None and t >= t_tap + 0.4) else 0]
                total_w = bi.width + 30 + ci.width
                bx = (W - total_w) / 2
                bw, bh = int(bi.width * e), int(bi.height * e)
                b2 = bi.resize((max(1, bw), max(1, bh)), Image.BILINEAR) if e < 0.999 else bi
                fr.paste(b2, (int(bx + (bi.width - bw) / 2), int(yb - bh / 2)), b2)
                ec = e * (1.18 if (t_tap is not None and t_tap + 0.4 <= t < t_tap + 0.55) else 1.0)
                cw = int(ci.width * ec)
                c2 = ci.resize((max(1, cw), max(1, cw)), Image.BILINEAR) if abs(ec - 1) > 0.001 else ci
                fr.paste(c2, (int(bx + bi.width + 30 + (ci.width - cw) / 2), int(yb - cw / 2 + 4)), c2)
                if t_tap is not None and t >= t_tap - 0.5:
                    alvo = (bx + bi.width * 0.62, yb + 18)
                if t_tap is not None and t_tap <= t < t_tap + 0.45:               # a onda do toque
                    kk = (t - t_tap) / 0.45
                    r = 40 + 130 * kk
                    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
                    ImageDraw.Draw(ov).ellipse([bx + bi.width * 0.62 - r, yb - r, bx + bi.width * 0.62 + r, yb + r],
                                               outline=(255, 255, 255, int(200 * (1 - kk))), width=8)
                    fr.paste(ov, (0, 0), ov)
        # 3.3: o painel de comentário: a mão digita a palavra, letra por letra, e aperta enviar
        toque_dig = 0.0
        if painel is not None and t >= inicio:
            e = 0.7 + 0.3 * _saida_cubica((t - inicio) / 0.22)
            pim = painel.copy()
            dp = ImageDraw.Draw(pim)
            n_let = len(ex.comentar)
            k_let = 0 if t < ini_dig else min(n_let, int((t - ini_dig) / max(0.01, (fim_dig - ini_dig) / n_let)) + 1)
            x_txt, y_mid = 12 + 150, 10 + ALT_PAINEL / 2
            if k_let == 0:
                dica = FTX.seguro("Adicione um comentário...", f_dica)
                dp.text(FTX.origem_centrada(dica, f_dica, x_txt + f_dica.getlength(dica) / 2, y_mid), dica,
                        font=f_dica, fill=(150, 150, 156), anchor="la")
            else:
                parte = ex.comentar[:k_let]
                lw = f_dig.getlength(parte)
                dp.text(FTX.origem_centrada(parte, f_dig, x_txt + lw / 2, y_mid), parte, font=f_dig,
                        fill=(26, 26, 30), anchor="la")
                if t < t_envia and int(t * 4) % 2 == 0:                     # o cursor piscando
                    dp.rectangle([x_txt + lw + 8, y_mid - tam_dig * 0.4, x_txt + lw + 15, y_mid + tam_dig * 0.4],
                                 fill=cor_botao)
            bot = envio[1 if t >= fim_dig else 0]
            eb = 0.86 if t_envia <= t < t_envia + 0.12 else 1.0
            b2 = bot.resize((int(bot.width * eb), int(bot.height * eb)), Image.BILINEAR) if eb < 1 else bot
            bx_rel = 12 + LARG_PAINEL - 30 - bot.width // 2
            pim.alpha_composite(b2, (int(bx_rel - b2.width / 2), int(y_mid - b2.height / 2)))
            pw, ph = int(pim.width * e), int(pim.height * e)
            p2 = pim.resize((max(1, pw), max(1, ph)), Image.BILINEAR) if e < 0.999 else pim
            px0 = (W - pim.width) / 2
            py0 = info["y_painel"] - pim.height / 2
            fr.paste(p2, (int(px0 + (pim.width - pw) / 2), int(py0 + (pim.height - ph) / 2)), p2)
            if ini_dig - 0.3 <= t:                               # a mão no painel (depois, no botão de enviar)
                if t < t_envia - 0.06:
                    lw_atual = f_dig.getlength(ex.comentar[:max(1, k_let)])
                    alvo = (px0 + x_txt + lw_atual - 6, py0 + y_mid + 22)
                    passo_l = max(0.01, (fim_dig - ini_dig) / n_let)
                    if ini_dig <= t < fim_dig:
                        fase = ((t - ini_dig) % passo_l) / passo_l
                        toque_dig = 12 * math.sin(math.pi * min(1.0, fase / 0.45)) if fase < 0.45 else 0.0
                else:
                    alvo = (px0 + bx_rel, py0 + y_mid + 14)
                    if t_envia - 0.06 <= t < t_envia + 0.16:
                        toque_dig = 16 * math.sin(math.pi * (t - t_envia + 0.06) / 0.22)
            if t_envia <= t < t_envia + 0.45:                     # a onda do toque no enviar
                kk = (t - t_envia) / 0.45
                rr = 40 + 120 * kk
                ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
                cxe, cye = px0 + bx_rel, py0 + y_mid
                ImageDraw.Draw(ov).ellipse([cxe - rr, cye - rr, cxe + rr, cye + rr],
                                           outline=(255, 255, 255, int(200 * (1 - kk))), width=8)
                fr.paste(ov, (0, 0), ov)
        # a mão de quem fala
        if alvo is not None or ponta is not None:
            alvo = alvo or ponta
            if ponta is None:
                ponta = (alvo[0] + (-260 if lado == 0 else 260), alvo[1] + 700)   # entra de baixo, de fora da tela
            k_seg = 0.24 if t >= inicio else 0.0
            ponta = (ponta[0] + (alvo[0] - ponta[0]) * k_seg, ponta[1] + (alvo[1] - ponta[1]) * k_seg)
            v = env[i] if i < len(env) else 0.0
            bob = (0.0, -7 * v + 3 * math.sin(t * 5.1))
            toque = toque_dig
            if t_tap is not None and t_tap - 0.08 <= t < t_tap + 0.14:
                toque = 16 * math.sin(math.pi * (t - t_tap + 0.08) / 0.22)
            ombro = (ombro_x, min(H + 260, max(1000.0, ponta[1] + 760)))
            ang = math.atan2(ponta[1] - ombro[1], ponta[0] - ombro[0])
            pt = (ponta[0] + bob[0] + math.cos(ang) * toque, ponta[1] + bob[1] + math.sin(ang) * toque)
            if mao and t >= t_zoom * 0.7:
                desenhar_mao(fr, q, pt, ombro)
        # o zoom entrando na lousa (vindo do laboratório)
        if zoom_in and lab is not None and t < t_zoom:
            u = t / t_zoom
            zl = _zoom(lab, 1 + 2.4 * _entrada_cubica(u))
            fr = Image.blend(zl, fr, _suave((u - 0.45) / 0.55))
        # o zoom saindo (a cena seguinte é o laboratório)
        if zoom_out and lab is not None and t > dur - DUR_SAIDA:
            u = (t - (dur - DUR_SAIDA)) / DUR_SAIDA
            zl = _zoom(lab, 1 + 2.4 * (1 - _saida_cubica(u)))
            fr = Image.blend(fr, zl, _suave(u / 0.55))
        ultima = fr
        yield fr
    estado["conteudo"] = pronto
    estado["ponta"] = ponta
    if ultima is None:
        return


def _apagador(fr: Image.Image, x: float, t: float) -> None:
    """O apagador passando (a borda dele limpa a lousa)."""
    d = ImageDraw.Draw(fr, "RGBA")
    y = 620 + 140 * math.sin(t * 22)
    d.rectangle([x - 40, 0, x + 6, H], fill=(255, 255, 255, 14))            # o rastro de pó
    d.rounded_rectangle([x - 70, y - 190, x + 70, y + 190], radius=18, fill=(78, 58, 118), outline=CONTORNO, width=6)
    d.rounded_rectangle([x + 30, y - 176, x + 64, y + 176], radius=8, fill=(228, 228, 236))


def momentos(c: Any, dur: float) -> list[tuple[str, float, float | None, float]]:
    """Os sons da cena: um "tique" baixinho quando cada desenho aparece (o clique do botão de seguir já vem do
    pedido de seguir, em fabrica.eventos_sfx)."""
    return [("tique", t, None, 0.35) for t in getattr(c, "lousa_tiques", [])[:3] if 0 < t < dur]


# ---------------------------------------------------------------- prévia (Ajustes)
def previa(destino: Path, dupla: tuple[str, str], fonte: Any, nome_prog: str = "") -> Path:
    """Quatro lousas de exemplo lado a lado (uma explicação, uma conta, o pedido de comentar e o de seguir), como
    ficam no vídeo."""
    from types import SimpleNamespace
    import fabrica_anim as FA
    fn = (lambda _f, tam: FA.fonte(fonte, tam))
    exemplos = [("ROTAÇÃO | terra -> pessoa | 1.700 km/h", "O chão gira a quase *1.700* km/h.", dupla[0]),
                ("QUANTO CALOR? | sol + termometro | 5.500 °C", "A superfície do Sol passa de *5.500* graus.", dupla[1]),
                (COMENTAR + " FREEZER", "Se você curtiu, comenta *freezer* aí embaixo!", dupla[1]),
                (SEGUIR, "Curtiu? Então segue o *programa*!", dupla[0])]
    fps, dur = 10, 3.4
    n = int(fps * dur)
    folha = Image.new("RGB", (len(exemplos) * 360 + (len(exemplos) + 1) * 16, 640 + 32), (18, 22, 34))
    for j, (spec, texto, q) in enumerate(exemplos):
        c = SimpleNamespace(anim_dados=spec, texto=texto, inicio=0.0, palavras=[], plano_anterior="",
                            plano_seguinte="", exprs=None, num=j + 1)
        ultimo = None
        for fr in quadros(c, n, fps, dupla, q, [0.25] * n, fonte, fn, 11 + j, {}, nome_prog=nome_prog):
            ultimo = fr
        if ultimo is not None:
            folha.paste(ultimo.resize((360, 640), Image.LANCZOS), (16 + j * 376, 16))
    folha.save(destino)
    return destino
