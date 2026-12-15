#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
==================================================================
  FÁBRICA DARK — cena "infográfico" (3.3, item 40)
  O estilo dos explicadores (como o short dos dinossauros do HistoriandoTotalmente):
    - fundo escuro e limpo: planta técnica azul com grade fina, ou o espaço com estrelas;
    - um assunto no centro e muito espaço vazio;
    - desenho chapado de contorno escuro, poucas cores (branco, azul, verde e dourado no destaque) e brilho suave;
    - metáforas simples: peças de quebra-cabeça para causas, nuvem de bolinhas para poeira e fumaça, o globo com
      o Brasil à vista, setas para um processo;
    - um texto curto no alto (o número ou a ideia); a legenda continua embaixo, com a palavra falada em amarelo.

  No roteiro:   > infografico: TEXTO DO ALTO | o desenho
    o desenho:  causas: carvão + ar frio + sem vento      (peças de quebra-cabeça que se encaixam)
                chuva -> rio -> mar                        (um processo, com setas)
                globo: Brasil                              (o globo virando até o lugar)
                poeira / fumaça / névoa / smog              (a nuvem de bolinhas)
                qualquer coisa ("dinossauro", "dinheiro")   (o assunto no centro, com os ícones da Fábrica)
  Sem "|", o texto do alto é o número da frase (ou as primeiras palavras do desenho).
  Também é o que entra nas cenas de fatos sem foto boa (no lugar da ilustração por IA) e, com a linha
  "ESTILO: infografico" no roteiro, em todas as cenas de foto (fatos) ou de cena animada (animados).
==================================================================
"""
from __future__ import annotations

import math
import random
import re
from functools import lru_cache
from pathlib import Path
from typing import Any, Iterator

from PIL import Image, ImageChops, ImageDraw, ImageFilter

import fabrica_anim as FA
import fabrica_texto as FTX

W, H = 1080, 1920
PALETA = {
    "tinta": (8, 14, 28),            # contorno escuro
    "branco": (240, 246, 255),
    "azul": (77, 163, 255),
    "azul_claro": (150, 205, 255),
    "verde": (61, 220, 151),
    "ouro": (255, 201, 74),
    "planta": (11, 33, 58),           # o azul de planta técnica
    "planta2": (6, 18, 34),
    "grade": (46, 98, 150),
    "espaco": (6, 9, 22),
    "espaco2": (2, 3, 10),
}
CORES_PECAS = ("azul", "verde", "ouro", "branco")
Y_ALTO = 330                         # o texto curto no alto
Y_CENTRO = 930                       # o centro do assunto
_ESPACO = re.compile(r"\b(espaco|estrela|planeta|lua|sol|galaxia|cometa|asteroide|meteoro|orbita|universo|"
                     r"dinossauro|extin\w*|foguete|astronauta|via lactea|buraco negro)\b")
_NUVEM = re.compile(r"\b(poeira|fumaca|nevoa|smog|neblina|nuvem de|cinza|cinzas|poluicao|gas|gases|vapor|polen|"
                    r"fuligem|particula|particulas|virus|bacteria|bacterias|microbio|microbios)\b")
_GLOBO = re.compile(r"\b(globo|mundo|planeta terra|continente|continentes|paises|global|oceano|oceanos|"
                    r"hemisferio|terra inteira)\b")
_CAUSAS = re.compile(r"^\s*(causas?|motivos?|fatores?|razoes?|ingredientes?|pecas?)\s*:", re.I)
_SETA = re.compile(r"\s*(?:->|→|=>|➜|➔)\s*")
_NUM = re.compile(r"(?:R\$\s*)?\d[\d.,]*\s*(?:%|°C|°|mil|milh(?:ão|ões|oes)|bilh(?:ão|ões|oes)|km/h|km|kg|anos?|"
                  r"metros?|m\b|graus|vezes|x\b)?", re.I)


# palavras comuns nos explicadores que o vocabulário das cenas não tem (só valem aqui)
EXTRAS = {"carvao": "fogo", "fumaca": "fogo", "queima": "fogo", "rio": "onda", "rios": "onda", "mar": "onda",
          "oceano": "onda", "oceanos": "onda", "frio": "gelo", "inverno": "neve", "calor": "sol", "verao": "sol",
          "dinheiro": "dinheiro", "divida": "dinheiro", "dividas": "dinheiro", "lucro": "dinheiro",
          "doenca": "alerta", "doencas": "alerta", "morte": "alerta", "mortes": "alerta", "mortos": "alerta",
          "cidade": "predio", "cidades": "predio", "fabrica": "predio", "fabricas": "predio", "loja": "predio",
          "ideia": "lampada", "invencao": "lampada", "tempo": "relogio", "horas": "relogio", "anos": "relogio",
          "temperatura": "termometro", "graus": "termometro", "vento": "tornado", "ventos": "tornado",
          "vapor": "nuvem", "evapora": "nuvem", "evaporacao": "nuvem", "ferve": "fogo", "fervura": "fogo"}   # 3.3


def _sa(s: str) -> str:
    import unicodedata
    return "".join(ch for ch in unicodedata.normalize("NFD", s or "") if unicodedata.category(ch) != "Mn").lower()


# ====================================================================== o que desenhar
def interpretar(dados: str, fala: str = "") -> dict:
    """{"alto", "tipo" (causas|processo|nuvem|globo|objeto), "itens" [(rótulo, ícone)], "fundo", "lugar"}."""
    import fabrica_cenas as FC
    bruto = re.sub(r"\*", "", str(dados or "")).strip()
    dicas = ""
    if bruto.startswith("@"):                  # só dicas para os ícones (ex.: os termos em inglês da busca de foto)
        dicas, bruto = bruto[1:].strip(), ""
    alto, desenho = "", bruto
    if "|" in bruto:
        alto, desenho = (x.strip() for x in bruto.split("|", 1))
    sa = _sa(desenho + " " + dicas + " " + fala)

    def icone_de(texto: str, padrao: str = "") -> str:
        for w in re.findall(r"[a-z]+", _sa(texto)):
            if w in EXTRAS:
                return EXTRAS[w]
        ach = FC._achar(texto, FC._T_ICONES)
        return ach[0][1] if ach else padrao

    tipo, itens, lugar = "objeto", [], ""
    m = _CAUSAS.match(desenho)
    partes = [p.strip() for p in re.split(r"\s*\+\s*", desenho[m.end():] if m else desenho) if p.strip()]
    if m or len(partes) >= 2:
        tipo = "causas"
        itens = [(p[:22], icone_de(p, ("lampada", "engrenagem", "alerta", "estrela")[i % 4])) for i, p in
                 enumerate(partes[:4])]
        if not m and not alto and ":" in desenho.split("+")[0]:
            alto = desenho.split(":", 1)[0].strip()
    elif _SETA.search(desenho):
        tipo = "processo"
        passos = [p.strip() for p in _SETA.split(desenho) if p.strip()][:4]
        itens = [(p[:22], icone_de(p, ("interrogacao", "lampada", "check", "estrela")[i % 4])) for i, p in
                 enumerate(passos)]
    elif _sa(desenho).startswith("globo") or _GLOBO.search(_sa(desenho)):
        tipo = "globo"
        lugar = desenho.split(":", 1)[1].strip() if ":" in desenho else ""
        if not lugar and re.search(r"\bbrasil\b", sa):
            lugar = "Brasil"
    elif _NUVEM.search(_sa(desenho + " " + dicas)) or (_NUVEM.search(sa) and not FC._achar(desenho, FC._T_ICONES)):
        tipo = "nuvem"
        base = [k for _p, k in FC._achar(desenho + " " + dicas + " " + fala, FC._T_ICONES) if k not in ("nuvem",)]
        itens = [(desenho[:22], base[0] if base else "")]
    else:
        achados = []
        for _p, k in FC._achar(desenho, FC._T_ICONES) + FC._achar(fala, FC._T_ICONES) + FC._achar(dicas,
                                                                                                   FC._T_ICONES):
            if k not in achados:
                achados.append(k)
        itens = [("", k) for k in achados[:3]] or [("", "lampada")]
    if not alto:
        nums = _NUM.findall(desenho) or _NUM.findall(fala)
        nums = [x.strip() for x in nums if re.search(r"\d", x)]
        if nums:
            alto = max(nums, key=len)
        elif tipo not in ("causas", "processo"):
            alto = " ".join(re.sub(r"^[^:]*:\s*", "", desenho).split()[:4])
    fundo = "espaco" if (_ESPACO.search(sa) or tipo == "globo") else "planta"
    return {"alto": alto.strip(" .,:;")[:40], "tipo": tipo, "itens": itens, "fundo": fundo, "lugar": lugar}


# ====================================================================== fundo
class Fundo:
    """Planta técnica (azul com grade fina) ou espaço (estrelas piscando); vinheta escura nas bordas."""

    def __init__(self, tipo: str, semente: int = 1):
        self.tipo = tipo
        rnd = random.Random(semente)
        if tipo == "espaco":
            base = _gradiente(PALETA["espaco"], PALETA["espaco2"])
            self.estrelas = [(rnd.uniform(0, W), rnd.uniform(0, H), rnd.choice((1.2, 1.6, 2.2, 3.0)),
                              rnd.uniform(0, 6.28), rnd.uniform(0.6, 2.2)) for _ in range(150)]
        else:
            base = _gradiente(PALETA["planta"], PALETA["planta2"])
            d = ImageDraw.Draw(base, "RGBA")
            for x in range(0, W + 1, 40):
                d.line([(x, 0), (x, H)], fill=PALETA["grade"] + ((46 if x % 200 == 0 else 20),), width=1)
            for y in range(0, H + 1, 40):
                d.line([(0, y), (W, y)], fill=PALETA["grade"] + ((46 if y % 200 == 0 else 20),), width=1)
            self.estrelas = []
        vin = Image.radial_gradient("L").resize((W, H), Image.BICUBIC).filter(ImageFilter.GaussianBlur(60))
        escuro = Image.new("RGB", (W, H), (0, 0, 0))
        self.base = Image.composite(escuro, base, vin.point(lambda v: int(min(255, max(0, (v - 110) * 0.95)))))

    def quadro(self, t: float) -> Image.Image:
        im = self.base.copy()
        if self.estrelas:
            d = ImageDraw.Draw(im, "RGBA")
            for x, y, r, fase, vel in self.estrelas:
                a = int(120 + 110 * math.sin(fase + t * vel))
                d.ellipse([x - r, y - r, x + r, y + r], fill=(235, 242, 255, max(30, a)))
        return im


def _gradiente(c1: tuple, c2: tuple) -> Image.Image:
    g = Image.linear_gradient("L").resize((W, H))
    return Image.composite(Image.new("RGB", (W, H), c2), Image.new("RGB", (W, H), c1), g)


# ====================================================================== desenho chapado
@lru_cache(maxsize=256)
def icone_info(nome: str, tam: int, fase: int = 0) -> Image.Image:
    """O ícone da Fábrica redesenhado na paleta do infográfico: chapado, contorno escuro, 4 cores."""
    import fabrica_cenas as FC
    if nome == "multidao":                                # "pessoas": três pessoas juntas
        out = Image.new("RGBA", (tam, tam), (0, 0, 0, 0))
        for k, (dx, dy, e) in enumerate(((-0.27, 0.06, 0.62), (0.27, 0.06, 0.62), (0.0, -0.02, 0.72))):
            p = FC.icone("pessoa", int(tam * e), fase, k)
            out.alpha_composite(p, (int(tam / 2 + dx * tam - p.width / 2), int(tam / 2 + dy * tam - p.height / 2)))
        im = out
    else:
        im = FC.icone(nome, tam, fase)
    hsv = im.convert("RGB").convert("HSV")
    h_, s_, v_ = hsv.split()
    a = im.getchannel("A")
    out = Image.new("RGBA", im.size, PALETA["tinta"] + (0,))
    # as faixas: sem cor = branco; azul/roxo = azul; verde = verde; o resto (vermelho, laranja, amarelo) = dourado
    cinza = s_.point(lambda v: 255 if v < 70 else 0)
    azul = h_.point(lambda v: 255 if 120 <= v < 215 else 0)
    verde = h_.point(lambda v: 255 if 45 <= v < 120 else 0)
    claro = v_.point(lambda v: 255 if v > 175 else 0)
    escuro_m = v_.point(lambda v: 255 if v < 72 else 0)
    camadas = [("ouro", Image.new("L", im.size, 255)), ("verde", verde), ("azul", azul), ("branco", cinza)]
    for nome_cor, m in camadas:
        cor = PALETA[nome_cor]
        out.paste(Image.new("RGBA", im.size, cor + (255,)), (0, 0), m)
    # um tom mais claro onde o desenho tinha luz (o volume continua, mas chapado em 2 tons)
    luz = ImageChops.multiply(claro, ImageChops.invert(cinza)).point(lambda v: v * 70 // 255)
    branco = Image.new("RGBA", im.size, (255, 255, 255, 0))
    branco.putalpha(luz)
    out = Image.alpha_composite(out, branco)
    out.paste(Image.new("RGBA", im.size, PALETA["tinta"] + (255,)), (0, 0), escuro_m)
    out.putalpha(a)
    return out


def _brilho(im: Image.Image, cx: float, cy: float, r: float, cor: tuple, forca: float) -> None:
    """Brilho suave (luz difusa) atrás do assunto."""
    if forca <= 0.01:
        return
    lado = int(r * 2)
    g = _mascara_redonda(lado)
    g = Image.eval(g, lambda v: int(v * forca * 0.85))
    camada = Image.new("RGB", (lado, lado), cor)
    x0, y0 = int(cx - r), int(cy - r)
    caixa = im.crop((x0, y0, x0 + lado, y0 + lado))
    caixa = Image.composite(ImageChops.screen(caixa, camada), caixa, g)
    im.paste(caixa, (x0, y0))


@lru_cache(maxsize=16)
def _mascara_redonda(lado: int) -> Image.Image:
    """255 no meio e 0 a partir do raio (o radial_gradient do Pillow só chega a 255 nos cantos do quadrado)."""
    g = Image.radial_gradient("L").resize((lado, lado), Image.BICUBIC)
    return g.point(lambda v: int(max(0.0, 255 - v * 1.45) ** 1.0))


def _colar(base: Image.Image, camada: Image.Image, cx: float, cy: float, escala: float = 1.0,
           alfa: float = 1.0) -> None:
    if escala <= 0.01 or alfa <= 0.01:
        return
    if abs(escala - 1) > 0.01:
        camada = camada.resize((max(1, int(camada.width * escala)), max(1, int(camada.height * escala))),
                               Image.BICUBIC)
    if alfa < 0.999:
        camada = camada.copy()
        camada.putalpha(camada.getchannel("A").point(lambda v: int(v * alfa)))
    base.paste(camada, (int(cx - camada.width / 2), int(cy - camada.height / 2)), camada)


def _texto_alto(txt: str, ctx: FA.Ctx, cor: tuple) -> Image.Image | None:
    """O texto curto no alto (o número ou a ideia): branco com o número em dourado, contorno escuro."""
    if not txt:
        return None
    f = FA.fonte(ctx.fonte, 104)
    d0 = ImageDraw.Draw(Image.new("RGB", (8, 8)))
    tam = 104
    while tam > 54 and d0.textlength(FTX.seguro(txt.upper(), f), font=f) > W - 150:
        tam -= 6
        f = FA.fonte(ctx.fonte, tam)
    t = FTX.seguro(txt.upper(), f)
    larg = int(d0.textlength(t, font=f)) + 60
    im = Image.new("RGBA", (larg, int(tam * 1.6)), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    ox, oy = FTX.origem_centrada(t, f, larg / 2, im.height / 2, 7)
    d.text((ox, oy), t, font=f, fill=cor, stroke_width=7, stroke_fill=PALETA["tinta"])
    return im


def _tam_rotulo(txt: str, ctx: FA.Ctx, larg_max: int = 0) -> int:
    """3.3: o tamanho da letra para a etiqueta caber em `larg_max` (40 se couber; nunca menos que 22)."""
    d0 = ImageDraw.Draw(Image.new("RGB", (8, 8)))
    tam = 40
    while larg_max and tam > 22:
        f = FA.fonte(ctx.fonte_corpo or ctx.fonte, tam)
        if int(d0.textlength(FTX.seguro(txt.upper(), f), font=f)) + 44 <= larg_max:
            break
        tam -= 2
    return tam


def _rotulo(txt: str, ctx: FA.Ctx, cor_borda: tuple, tam: int = 40) -> Image.Image:
    """A etiqueta (pílula) com o nome. 3.3: o tamanho vem de _tam_rotulo (antes "CONCORRÊNCIA" passava da peça e
    ficava embaixo da etiqueta do lado); as etiquetas de um mesmo desenho saem todas do mesmo tamanho."""
    d0 = ImageDraw.Draw(Image.new("RGB", (8, 8)))
    f = FA.fonte(ctx.fonte_corpo or ctx.fonte, tam)
    t = FTX.seguro(txt.upper(), f)
    larg = int(d0.textlength(t, font=f)) + 44
    alt = 64
    im = Image.new("RGBA", (larg + 8, alt + 8), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([4, 4, larg + 4, alt + 4], radius=alt // 2, fill=PALETA["tinta"] + (235,),
                        outline=cor_borda, width=4)
    ox, oy = FTX.origem_centrada(t, f, (larg + 8) / 2, (alt + 8) / 2)
    d.text((ox, oy), t, font=f, fill=PALETA["branco"])
    return im


# ---------------------------------------------------------------------- peças de quebra-cabeça
def _peca(lado: int, cor: tuple, dentes: tuple[int, int, int, int]) -> Image.Image:
    """Uma peça de quebra-cabeça (dentes: cima, direita, baixo, esquerda; 1 = para fora, -1 = para dentro,
    0 = reto). Chapada, contorno escuro e uma faixa de luz em cima."""
    k = 2
    m = int(lado * 0.28)                                  # a margem para os dentes para fora
    tam = (lado + 2 * m) * k
    msk = Image.new("L", (tam, tam), 0)
    d = ImageDraw.Draw(msk)
    x0, y0 = m * k, m * k
    x1, y1 = x0 + lado * k, y0 + lado * k
    d.rounded_rectangle([x0, y0, x1, y1], radius=int(lado * 0.08 * k), fill=255)
    r = int(lado * 0.17 * k)
    meio_x, meio_y = (x0 + x1) // 2, (y0 + y1) // 2
    centros = [(meio_x, y0 - int(r * 0.55)), (x1 + int(r * 0.55), meio_y), (meio_x, y1 + int(r * 0.55)),
               (x0 - int(r * 0.55), meio_y)]
    for (cx, cy), sinal in zip(centros, dentes):
        if sinal > 0:
            d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=255)
    for (cx, cy), sinal, lado_i in zip(centros, dentes, range(4)):
        if sinal < 0:
            dx, dy = [(0, 1), (-1, 0), (0, -1), (1, 0)][lado_i]
            px, py = cx + dx * int(r * 1.1), cy + dy * int(r * 1.1)
            d.ellipse([px - r, py - r, px + r, py + r], fill=0)
    contorno = msk.filter(ImageFilter.MaxFilter(13))
    out = Image.new("RGBA", (tam, tam), (0, 0, 0, 0))
    out.paste(Image.new("RGBA", (tam, tam), PALETA["tinta"] + (255,)), (0, 0), contorno)
    out.paste(Image.new("RGBA", (tam, tam), cor + (255,)), (0, 0), msk)
    luz = ImageChops.subtract(msk, ImageChops.offset(msk, 0, int(lado * 0.07 * k))).point(lambda v: v * 60 // 255)
    camada_luz = Image.new("RGBA", (tam, tam), (255, 255, 255, 0))
    camada_luz.putalpha(luz)
    out = Image.alpha_composite(out, camada_luz)
    return out.resize((tam // k, tam // k), Image.LANCZOS)


# ---------------------------------------------------------------------- globo
def _globo(ctx: FA.Ctx, raio: int, lon0: float, lat0: float, destaque: str = "Brasil") -> Image.Image:
    """O globo chapado (projeção ortográfica) com o país em destaque em dourado. Sem o mapa do mundo, o ícone."""
    try:
        paises = FA.malha_mundo(ctx)
    except Exception:  # noqa: BLE001
        paises = []
    k = 2
    lado = (raio * 2 + 40) * k
    im = Image.new("RGBA", (lado, lado), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    c = lado / 2
    R = raio * k
    d.ellipse([c - R - 9 * k, c - R - 9 * k, c + R + 9 * k, c + R + 9 * k], fill=PALETA["tinta"])
    d.ellipse([c - R, c - R, c + R, c + R], fill=(28, 84, 150))
    if not paises:
        return icone_info("terra", raio * 2)
    l0, f0 = math.radians(lon0), math.radians(lat0)
    alvo = _sa(destaque)

    def proj(lon: float, lat: float) -> tuple[float, float, bool]:
        lo, la = math.radians(lon), math.radians(lat)
        cosc = math.sin(f0) * math.sin(la) + math.cos(f0) * math.cos(la) * math.cos(lo - l0)
        x = math.cos(la) * math.sin(lo - l0)
        y = math.cos(f0) * math.sin(la) - math.sin(f0) * math.cos(la) * math.cos(lo - l0)
        if cosc < 0:                                    # atrás do globo: vai para a borda (o recorte fica limpo)
            n_ = math.hypot(x, y) or 1.0
            x, y = x / n_, y / n_
        return c + x * R, c - y * R, cosc >= 0

    nomes_en = {"brasil": "brazil", "japao": "japan", "eua": "united states", "estados unidos": "united states",
                "russia": "russia", "india": "india", "mexico": "mexico", "argentina": "argentina", "egito": "egypt",
                "italia": "italy", "franca": "france", "alemanha": "germany", "inglaterra": "united kingdom",
                "portugal": "portugal", "australia": "australia", "china": "china", "africa do sul": "south africa"}
    alvo_en = next((v for k_, v in nomes_en.items() if k_ == alvo), alvo)
    for p in paises:
        nome = _sa(str(p.get("nome") or p.get("name") or ""))
        cor = PALETA["ouro"] if alvo and (nome == alvo or nome.startswith(alvo_en)) else PALETA["verde"]
        for anel in p.get("aneis") or p.get("rings") or []:
            pts = [proj(lon, lat) for lon, lat in anel]
            if sum(1 for _x, _y, ok in pts if ok) >= 2 and len(pts) >= 3:
                d.polygon([(x, y) for x, y, _ok in pts], fill=cor, outline=PALETA["tinta"])
    # meridianos e paralelos finos
    for lat in range(-60, 61, 30):
        linha = [proj(lon, lat) for lon in range(-180, 181, 6)]
        d.line([(x, y) for x, y, ok in linha if ok], fill=(150, 205, 255, 90), width=k)
    for lon in range(-180, 180, 30):
        linha = [proj(lon, lat) for lat in range(-90, 91, 6)]
        d.line([(x, y) for x, y, ok in linha if ok], fill=(150, 205, 255, 90), width=k)
    mascara = Image.new("L", im.size, 0)
    ImageDraw.Draw(mascara).ellipse([c - R - 9 * k, c - R - 9 * k, c + R + 9 * k, c + R + 9 * k], fill=255)
    im.putalpha(ImageChops.multiply(im.getchannel("A"), mascara))
    luz = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(luz).ellipse([c - R * 0.75, c - R * 0.85, c - R * 0.05, c - R * 0.35], fill=(255, 255, 255, 46))
    im = Image.alpha_composite(im, luz.filter(ImageFilter.GaussianBlur(14 * k)))
    return im.resize((lado // k, lado // k), Image.LANCZOS)


_LUGARES = {"brasil": (-53.0, -12.0), "brazil": (-53.0, -12.0), "africa": (20.0, 5.0), "europa": (12.0, 50.0),
            "asia": (95.0, 35.0), "eua": (-98.0, 38.0), "estados unidos": (-98.0, 38.0), "japao": (138.0, 37.0),
            "china": (104.0, 35.0), "russia": (90.0, 60.0), "australia": (134.0, -25.0), "india": (79.0, 22.0),
            "mexico": (-102.0, 23.0), "argentina": (-64.0, -34.0), "egito": (30.0, 27.0), "italia": (12.0, 42.0),
            "franca": (2.0, 46.0), "alemanha": (10.0, 51.0), "inglaterra": (-2.0, 53.0), "londres": (-0.1, 51.5),
            "portugal": (-8.0, 39.5), "antartida": (0.0, -80.0), "artico": (0.0, 80.0), "oceano pacifico": (-150, 0),
            "pacifico": (-150.0, 0.0), "atlantico": (-30.0, 10.0)}


# ====================================================================== os quadros
def quadros(dados: str, fala: str, n: int, ctx: FA.Ctx) -> Iterator[Image.Image]:
    info = interpretar(dados, fala)
    fps = ctx.fps
    dur = n / max(1, fps)
    fundo = Fundo(info["fundo"], ctx.semente)
    alto = _texto_alto(info["alto"], ctx, PALETA["ouro"] if re.search(r"\d", info["alto"]) else PALETA["branco"])
    tipo, itens = info["tipo"], info["itens"]
    rnd = random.Random(ctx.semente * 7 + 3)
    # os tempos: o alto entra já; o desenho monta no primeiro 55% da cena
    t_itens = [0.25 + i * min(0.55, (dur * 0.55) / max(1, len(itens))) for i in range(max(1, len(itens)))]

    pecas, rotulos = [], []
    if tipo == "causas":
        q = len(itens)
        lado = 300 if q <= 2 else 270
        tam_r = min(_tam_rotulo(rot, ctx, lado - 6) for rot, _ic in itens) if itens else 40   # 3.3: cabe na peça
        arr = {2: [(0, 0), (1, 0)], 3: [(0, 0), (1, 0), (2, 0)], 4: [(0, 0), (1, 0), (0, 1), (1, 1)]}.get(q, [(0, 0)])
        for i, ((rot, ic), (gx, gy)) in enumerate(zip(itens, arr)):
            dentes = (-1 if gy else 0, 1 if (gx + 1, gy) in arr else 0,
                      1 if (gy == 0 and (gx, 1) in arr) else 0, -1 if gx else 0)
            pecas.append((_peca(lado, PALETA[CORES_PECAS[i % 4]], dentes), gx, gy, ic, lado))
            rotulos.append(_rotulo(rot, ctx, PALETA[CORES_PECAS[i % 4]], tam_r))
        linhas_g = max(gy for _p, _x, gy, _i, _l in pecas) + 1
        colunas = max(gx for _p, gx, _y, _i, _l in pecas) + 1
    elif tipo == "processo":
        tam_r = min(_tam_rotulo(rot, ctx, 2 * (W // 2 - 140 - 30)) for rot, _ic in itens) if itens else 40
        rotulos = [_rotulo(rot, ctx, PALETA[("azul", "verde", "ouro", "branco")[i % 4]], tam_r)
                   for i, (rot, _ic) in enumerate(itens)]                  # 3.3: cabe até a borda
    elif tipo == "nuvem":
        bolinhas = [(rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.uniform(5, 15), rnd.uniform(0, 6.28),
                     rnd.choice(("branco", "azul_claro", "branco", "ouro"))) for _ in range(170)]
    globo = None
    if tipo == "globo":
        chave = _sa(info["lugar"] or "brasil")
        lon, lat = next((v for k, v in _LUGARES.items() if k in chave), (-53.0, -12.0))
        globo = (lon, lat, info["lugar"] or "Brasil")

    for i in range(n):
        t = i / fps
        im = fundo.quadro(t)
        # brilho do assunto (pulsa devagar)
        _brilho(im, W / 2, Y_CENTRO, 520, PALETA["azul"] if info["fundo"] == "planta" else (90, 110, 200),
                0.42 + 0.08 * math.sin(t * 2.2))
        if alto is not None:
            a = FA.lim((t - 0.08) / 0.35)
            _colar(im, alto, W / 2, Y_ALTO + 40 * (1 - FA.ease_out_cubic(a)), 0.9 + 0.1 * FA.ease_out_back(a), a)
            if a >= 1:                                           # sublinhado que se desenha
                d = ImageDraw.Draw(im)
                u = FA.ease_out_cubic(FA.lim((t - 0.45) / 0.4))
                meia = min(alto.width, W - 160) / 2 * u
                d.rounded_rectangle([W / 2 - meia, Y_ALTO + alto.height / 2 - 6, W / 2 + meia,
                                     Y_ALTO + alto.height / 2 + 4], radius=5, fill=PALETA["ouro"])
        if tipo == "causas":
            vao = 0
            for k_, (pc, gx, gy, ic, lado) in enumerate(pecas):
                a = FA.lim((t - t_itens[k_]) / 0.45)
                if a <= 0:
                    continue
                e = FA.ease_out_back(a)
                cx = W / 2 + (gx - (colunas - 1) / 2) * (lado + vao)
                cy = Y_CENTRO + (gy - (linhas_g - 1) / 2) * (lado + vao)
                de_x = (-1 if gx < (colunas - 1) / 2 else 1 if gx > (colunas - 1) / 2 else 0) * 420 * \
                    (1 - FA.ease_out_cubic(a))
                cy += (0 if de_x else 300 * (1 - FA.ease_out_cubic(a)))
                _colar(im, pc, cx + de_x, cy, 0.6 + 0.4 * e, min(1.0, a * 1.6))
                icn = icone_info(ic, int(lado * 0.52), int(t * 8) % 16)
                _colar(im, icn, cx + de_x, cy - lado * 0.06, 0.6 + 0.4 * e, min(1.0, a * 1.6))
                r_ = rotulos[k_]
                _colar(im, r_, cx + de_x, cy + lado * 0.36, 1.0, FA.lim((t - t_itens[k_] - 0.25) / 0.3))
            fim = t_itens[-1] + 0.55
            if t > fim:                                          # encaixou: o contorno dourado em volta
                a = FA.lim((t - fim) / 0.35)
                lado = pecas[0][4]
                w_ = colunas * lado + 40
                h_ = linhas_g * lado + 40
                d = ImageDraw.Draw(im, "RGBA")
                d.rounded_rectangle([W / 2 - w_ / 2, Y_CENTRO - h_ / 2, W / 2 + w_ / 2, Y_CENTRO + h_ / 2],
                                    radius=30, outline=PALETA["ouro"] + (int(230 * a),), width=7)
        elif tipo == "processo":
            q = len(itens)
            passo_y = min(330, 1000 / max(1, q))
            y0 = Y_CENTRO - passo_y * (q - 1) / 2
            for k_, (rot, ic) in enumerate(itens):
                a = FA.lim((t - t_itens[k_]) / 0.4)
                if a <= 0:
                    continue
                cy = y0 + k_ * passo_y
                tam = int(min(210, passo_y * 0.62))
                _colar(im, icone_info(ic, tam, int(t * 8) % 16), W / 2 - 170, cy, 0.5 + 0.5 * FA.ease_out_back(a), a)
                _colar(im, rotulos[k_], W / 2 + 140, cy, 1.0, a)
                if k_:                                           # a seta desce do passo anterior até este
                    d = ImageDraw.Draw(im, "RGBA")
                    ya, yb = cy - passo_y + tam * 0.55, cy - tam * 0.55
                    yy = ya + (yb - ya) * FA.ease_out_cubic(a)
                    d.line([(W / 2 - 170, ya), (W / 2 - 170, yy)], fill=PALETA["tinta"], width=22)
                    d.line([(W / 2 - 170, ya), (W / 2 - 170, yy)], fill=PALETA["ouro"], width=12)
                    if a > 0.6:
                        d.polygon([(W / 2 - 200, yy - 26), (W / 2 - 140, yy - 26), (W / 2 - 170, yy + 8)],
                                  fill=PALETA["ouro"], outline=PALETA["tinta"])
        elif tipo == "nuvem":
            ic = itens[0][1]
            a0 = FA.lim((t - 0.2) / 0.45)
            if ic:
                _colar(im, icone_info(ic, 420, int(t * 8) % 16), W / 2, Y_CENTRO + 120,
                       0.6 + 0.4 * FA.ease_out_back(a0), a0)
            esp = FA.ease_out_cubic(FA.lim((t - 0.5) / max(0.6, dur * 0.6)))
            d = ImageDraw.Draw(im, "RGBA")
            for bx, by, br, fase, cor in bolinhas:
                x = W / 2 + bx * 300 * (0.25 + 0.75 * esp) + 18 * math.sin(fase + t * 1.3)
                y = Y_CENTRO - 60 + by * 220 * (0.25 + 0.75 * esp) - 30 * esp + 10 * math.cos(fase + t)
                al = int(200 * min(1.0, esp * 2.5))
                d.ellipse([x - br - 3, y - br - 3, x + br + 3, y + br + 3], fill=PALETA["tinta"] + (al // 2,))
                d.ellipse([x - br, y - br, x + br, y + br], fill=PALETA[cor] + (al,))
        elif tipo == "globo" and globo is not None:
            a0 = FA.lim((t - 0.1) / 0.5)
            giro = 1 - FA.ease_in_out_cubic(FA.lim(t / max(1.2, dur * 0.7)))
            g = _globo_cache(ctx, globo[0] + 70 * giro, globo[1] * (1 - 0.3 * giro), globo[2])
            _colar(im, g, W / 2, Y_CENTRO, 0.7 + 0.3 * FA.ease_out_back(a0), a0)
        else:
            q = len(itens)
            for k_, (_rot, ic) in enumerate(itens):
                a = FA.lim((t - t_itens[k_]) / 0.45)
                tam = 520 if q == 1 else (380 if q == 2 else 300)
                dx = (k_ - (q - 1) / 2) * (tam * 0.95 if q > 1 else 0)
                flut = 12 * math.sin(t * 1.8 + k_)
                _colar(im, icone_info(ic, tam, int(t * 8) % 16), W / 2 + dx, Y_CENTRO + flut,
                       0.5 + 0.5 * FA.ease_out_back(a), a)
        yield im


_GLOBO_MEMO: dict = {}


def _globo_cache(ctx: FA.Ctx, lon: float, lat: float, destaque: str) -> Image.Image:
    chave = (round(lon, 0), round(lat, 0), destaque)
    if chave not in _GLOBO_MEMO:
        if len(_GLOBO_MEMO) > 200:
            _GLOBO_MEMO.clear()
        _GLOBO_MEMO[chave] = _globo(ctx, 360, lon, lat, destaque)
    return _GLOBO_MEMO[chave]


def renderizar(dados: str, fala: str, n: int, ctx: FA.Ctx, saida: Path, vf_extra: str = "") -> None:
    try:
        FA.codificar(quadros(dados, fala, n, ctx), n, ctx, saida, vf_extra)
    except Exception as e:  # noqa: BLE001 — qualquer falha vira uma frase simples
        ctx.avisos.append(f"infográfico falhou ({e}); usei uma frase no lugar")
        FA.codificar(FA.quadros_frase((dados.split("|")[0] or fala or "?")[:60], n, ctx), n, ctx, saida, vf_extra)


def momentos(dados: str, fala: str, n: int, fps: int) -> list[tuple[str, float, float | None, float]]:
    """Os sons: um tique quando cada peça/passo entra e um impacto quando o quebra-cabeça encaixa."""
    info = interpretar(dados, fala)
    dur = n / max(1, fps)
    itens = info["itens"]
    ts = [0.25 + i * min(0.55, (dur * 0.55) / max(1, len(itens))) for i in range(max(1, len(itens)))]
    sons: list[tuple[str, float, float | None, float]] = [("tique", t, None, 0.7) for t in ts if t < dur - 0.2]
    if info["tipo"] == "causas" and ts[-1] + 0.55 < dur - 0.1:
        sons.append(("impacto", ts[-1] + 0.55, None, 0.8))
    return sons


def previa(destino: Path, ctx: FA.Ctx) -> Path:
    """Uma folha com os 5 jeitos (para conferir o estilo)."""
    exemplos = [("12 MIL MORTOS | causas: carvão + ar frio + sem vento", "A névoa matou doze mil pessoas."),
                ("chuva -> rio -> mar", "A água da chuva desce pelo rio até o mar."),
                ("globo: Brasil", "O Brasil fica bem no meio desse mapa."),
                ("poeira", "Uma nuvem de poeira cobriu a cidade inteira."),
                ("66 MILHÕES DE ANOS | dinossauro", "Os dinossauros sumiram há sessenta e seis milhões de anos.")]
    folhas = []
    for dados, fala in exemplos:
        fr = None
        for k, q in enumerate(quadros(dados, fala, int(ctx.fps * 2.6), ctx)):
            fr = q
        folhas.append(fr.resize((W // 4, H // 4), Image.LANCZOS))
    out = Image.new("RGB", (len(folhas) * (W // 4 + 12) + 12, H // 4 + 24), (20, 20, 26))
    for i, f in enumerate(folhas):
        out.paste(f, (12 + i * (W // 4 + 12), 12))
    out.save(destino)
    return destino


_ = Any
