#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
==================================================================
  FÁBRICA DARK — animações
  Cenas desenhadas quadro a quadro (Pillow) e codificadas pelo FFmpeg:
    mapa:           mapa do Brasil (ou do mundo) com zoom até o lugar e um pino pulsando;
                    "Lugar A -> Lugar B" desenha a rota entre os dois
    numero:         contador animado            ex.: "1,2 bilhão | em dívidas"
    linha do tempo: marcos aparecendo um a um   ex.: "1913 Fundação | 1999 Falência"
    jornal:         manchete de jornal girando  ex.: "NASCEU O DIABO | São Bernardo, 1975"
    frase:          frase de impacto, palavra por palavra
==================================================================
"""
from __future__ import annotations

import json
import math
import random
import re
import subprocess
import time
import urllib.parse
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any, Callable, Iterator

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps
import fabrica_texto as FTX  # noqa: F401  (3.3: texto seguro e centralizado no Pillow)

W, H = 1080, 1920
FUNDO_COR = (9, 9, 12)
TIPOS = ("mapa", "numero", "linha", "jornal", "frase")

UF_NOME = {
    "AC": "Acre", "AL": "Alagoas", "AP": "Amapá", "AM": "Amazonas", "BA": "Bahia", "CE": "Ceará",
    "DF": "Distrito Federal", "ES": "Espírito Santo", "GO": "Goiás", "MA": "Maranhão", "MT": "Mato Grosso",
    "MS": "Mato Grosso do Sul", "MG": "Minas Gerais", "PA": "Pará", "PB": "Paraíba", "PR": "Paraná",
    "PE": "Pernambuco", "PI": "Piauí", "RJ": "Rio de Janeiro", "RN": "Rio Grande do Norte",
    "RS": "Rio Grande do Sul", "RO": "Rondônia", "RR": "Roraima", "SC": "Santa Catarina", "SP": "São Paulo",
    "SE": "Sergipe", "TO": "Tocantins",
}


@dataclass
class Ctx:
    """Tudo o que as animações precisam saber do resto do programa."""
    ffmpeg: str = "ffmpeg"
    fps: int = 30
    fonte: Path | None = None          # fonte forte (a mesma da legenda)
    fonte_serif: Path | None = None    # jornal
    fonte_corpo: Path | None = None    # textos menores
    acento: tuple = (229, 56, 59)
    destaque: tuple = (255, 214, 10)
    cache: Path = Path("_cache/geo")
    http_json: Callable[..., Any] | None = None
    imagem_ref: Path | None = None     # foto da cena anterior (fundo do contador / foto do jornal)
    sp: dict = field(default_factory=dict)
    avisos: list = field(default_factory=list)
    semente: int = 1
    dupla: tuple = ()                  # 2.2: os dois do elenco no vídeo (P, E, N)
    titulo: str = ""                   # 2.2: o título no começo do vídeo (E se...?), com os apresentadores
    dur_titulo: float = 0.0
    lousa: Any = None                  # 2.3: fabrica_programa.Lousa (a lousa da abertura, nas cenas dela)
    estado_lousa: Any = None           # 3.0: a lousa de perto (o que ficou escrito na cena anterior)
    nome_programa: str = ""            # 3.0: o nome do programa (a tela final pede para seguir)
    sem_placa: bool = False            # 3.1: a bancada sem a placa "LAB" (a legenda parada fica em cima dela)
    lousa_zoom: bool = True            # 3.1: o zoom entrando e saindo da lousa de perto
    lousa_mao: bool = True             # 3.1: a mão de quem fala apontando na lousa
    mapa_nomes: bool = True            # 3.2: o nome dos lugares no mapa do desenho
    desenhos_lab: bool = True          # 3.2: as coisas da conversa desenhadas a giz na lousa do laboratório
    selo_numero: bool = True           # 3.2: o número da fala num selo nas cenas animadas e no mapa


# ----------------------------------------------------------------------------- utilidades
def lim(x: float, a: float = 0.0, b: float = 1.0) -> float:
    return a if x < a else b if x > b else x


def ease_out_cubic(t: float) -> float:
    t = lim(t)
    return 1 - (1 - t) ** 3


def ease_in_out_cubic(t: float) -> float:
    t = lim(t)
    return 4 * t * t * t if t < 0.5 else 1 - (-2 * t + 2) ** 3 / 2


def ease_out_back(t: float, s: float = 1.7) -> float:
    t = lim(t) - 1
    return t * t * ((s + 1) * t + s) + 1


def ease_out_expo(t: float) -> float:
    t = lim(t)
    return 1.0 if t >= 1 else 1 - 2 ** (-10 * t)


@lru_cache(maxsize=256)
def _fonte_cache(caminho: str, tam: int) -> Any:
    try:
        if caminho:
            return ImageFont.truetype(caminho, tam)
    except OSError:
        pass
    try:
        return ImageFont.load_default(tam)
    except TypeError:
        return ImageFont.load_default()


def fonte(caminho: Path | None, tam: int) -> Any:
    return _fonte_cache(str(caminho) if caminho else "", max(6, int(tam)))


def largura(d: ImageDraw.ImageDraw, texto: str, f: Any) -> float:
    return d.textlength(texto, font=f)


def quebrar(d: ImageDraw.ImageDraw, texto: str, f: Any, max_w: float) -> list[str]:
    linhas: list[str] = []
    atual = ""
    for p in texto.split():
        teste = (atual + " " + p).strip()
        if not atual or largura(d, teste, f) <= max_w:
            atual = teste
        else:
            linhas.append(atual)
            atual = p
    if atual:
        linhas.append(atual)
    return linhas


def caber(texto: str, caminho: Path | None, max_w: float, max_linhas: int, tam_ini: int, tam_min: int = 34
          ) -> tuple[Any, list[str]]:
    d = ImageDraw.Draw(Image.new("L", (8, 8)))
    tam = tam_ini
    while True:
        f = fonte(caminho, tam)
        linhas = quebrar(d, texto, f, max_w)
        if (len(linhas) <= max_linhas and all(largura(d, li, f) <= max_w for li in linhas)) or tam <= tam_min:
            return f, linhas
        tam -= 4


def brilho(im: Image.Image, centro: tuple[float, float], texto: str, f: Any, cor: tuple, raio: int = 18,
           forca: float = 1.0) -> None:
    """Desenha um brilho colorido (glow) atrás de um texto."""
    if forca <= 0.01:
        return
    d = ImageDraw.Draw(im)
    x0, y0, x1, y1 = d.textbbox(centro, texto, font=f, anchor="mm")
    pad = raio * 3
    caixa = (max(0, int(x0 - pad)), max(0, int(y0 - pad)), min(W, int(x1 + pad)), min(H, int(y1 + pad)))
    bw, bh = caixa[2] - caixa[0], caixa[3] - caixa[1]
    if bw <= 0 or bh <= 0:
        return
    masc = Image.new("L", (bw, bh), 0)
    ImageDraw.Draw(masc).text((centro[0] - caixa[0], centro[1] - caixa[1]), texto, font=f, fill=255, anchor="mm")
    masc = masc.filter(ImageFilter.GaussianBlur(raio)).point(lambda v: min(255, int(v * 1.6 * forca)))
    im.paste(Image.new("RGB", (bw, bh), cor), caixa[:2], masc)


def imagem_texto(texto: str, f: Any, cor: tuple, contorno: int = 6) -> Image.Image:
    """Texto em uma camada RGBA própria (para animar escala sem redesenhar a fonte)."""
    d = ImageDraw.Draw(Image.new("L", (8, 8)))
    x0, y0, x1, y1 = d.textbbox((0, 0), texto, font=f, stroke_width=contorno, anchor="lt")
    im = Image.new("RGBA", (int(x1 - x0) + 4, int(y1 - y0) + 4), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((2 - x0, 2 - y0), texto, font=f, fill=cor + (255,), anchor="lt",
                            stroke_width=contorno, stroke_fill=(0, 0, 0, 255))
    return im


def encaixar(camada: Image.Image, max_w: float) -> Image.Image:
    """2.1: nunca deixa um texto passar da largura da tela (diminui a camada se precisar)."""
    if camada.width <= max_w:
        return camada
    k = max_w / camada.width
    return camada.resize((max(1, int(camada.width * k)), max(1, int(camada.height * k))), Image.LANCZOS)


def colar_centro(base: Image.Image, camada: Image.Image, centro: tuple[float, float], escala: float = 1.0,
                 alfa: float = 1.0) -> None:
    if escala <= 0.01 or alfa <= 0.01:
        return
    if abs(escala - 1) > 0.005:
        camada = camada.resize((max(1, int(camada.width * escala)), max(1, int(camada.height * escala))),
                               Image.BICUBIC)
    if alfa < 0.999:
        r, g, b, a = camada.split()
        camada = Image.merge("RGBA", (r, g, b, a.point(lambda v: int(v * alfa))))
    base.paste(camada, (int(centro[0] - camada.width / 2), int(centro[1] - camada.height / 2)), camada)


# ----------------------------------------------------------------------------- fundo animado
class Fundo:
    """Fundo escuro com brilho na cor de acento e poeira flutuando (ou uma foto borrada)."""

    def __init__(self, ctx: Ctx, foto: Path | None = None, centro_y: float = 0.38, forca: float = 0.30):
        rnd = random.Random(ctx.semente)
        base = None
        if foto is not None and Path(foto).exists():
            try:
                with Image.open(foto) as im0:
                    im = ImageOps.fit(im0.convert("RGB"), (W // 4, H // 4), Image.BILINEAR)
                im = im.filter(ImageFilter.GaussianBlur(6)).resize((W, H), Image.BICUBIC)
                base = Image.blend(Image.new("RGB", (W, H), FUNDO_COR), im, 0.32)
            except Exception:
                base = None
        if base is None:
            base = Image.new("RGB", (W, H), FUNDO_COR)
        lado = int(W * 1.7)
        g = ImageOps.invert(Image.radial_gradient("L").resize((lado, lado), Image.BICUBIC))
        mascara = Image.new("L", (W, H), 0)
        mascara.paste(g, (W // 2 - lado // 2, int(H * centro_y) - lado // 2))
        mascara = mascara.point(lambda v: int(v * forca))
        cor = tuple(int(c * 0.55) for c in ctx.acento)
        base.paste(Image.new("RGB", (W, H), cor), (0, 0), mascara)
        vin = ImageOps.invert(Image.radial_gradient("L").resize((W, H), Image.BICUBIC)).filter(ImageFilter.GaussianBlur(40))
        self.base = Image.composite(base, Image.new("RGB", (W, H), (0, 0, 0)), vin.point(lambda v: min(255, int(v * 1.5))))
        self.poeira = [(rnd.uniform(0, W), rnd.uniform(0, H), rnd.uniform(1.0, 3.2), rnd.uniform(8, 38),
                        rnd.uniform(0, 6.28)) for _ in range(70)]

    def quadro(self, t: float) -> Image.Image:
        im = self.base.copy()
        d = ImageDraw.Draw(im, "RGBA")
        for x, y, r, vel, fase in self.poeira:
            yy = (y - vel * t) % H
            xx = x + 6 * math.sin(fase + t * 0.7)
            a = int(60 + 50 * math.sin(fase + t * 2.1))
            d.ellipse([xx - r, yy - r, xx + r, yy + r], fill=(255, 235, 210, max(0, a)))
        return im


# ----------------------------------------------------------------------------- codificação
# mesmo formato de cor dos outros clipes (ver fabrica.VF_COR): evita o FFmpeg reiniciar os filtros na montagem
VF_COR = (",scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,"
          "setparams=range=tv:colorspace=bt709:color_primaries=bt709:color_trc=bt709")
ENC_COR = ["-color_range", "tv", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709"]


ARGS_X264: list[str] = []     # 3.4 (item 7): "-threads N" (a fabrica.py preenche conforme o uso do PC)


def codificar(quadros: Iterator[Image.Image], n: int, ctx: Ctx, saida: Path, vf_extra: str = "") -> None:
    """Manda os quadros (RGB 1080x1920) direto para o FFmpeg. Sempre entrega exatamente `n` quadros."""
    cmd = [ctx.ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{W}x{H}", "-r", str(ctx.fps), "-i", "-"]
    vf = "setsar=1" + (vf_extra or "") + VF_COR
    cmd += ["-vf", vf, "-frames:v", str(n), "-an", "-c:v", "libx264", *ARGS_X264, "-preset", "veryfast", "-crf",
            "16", "-pix_fmt", "yuv420p", *ENC_COR, "-r", str(ctx.fps), str(saida)]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE, **ctx.sp)
    assert p.stdin is not None
    erro = b""
    falha: Exception | None = None
    try:
        feitos, ultimo = 0, None
        for q in quadros:
            if feitos >= n:
                break
            if q.size != (W, H) or q.mode != "RGB":
                q = q.convert("RGB").resize((W, H))
            ultimo = q.tobytes()
            p.stdin.write(ultimo)
            feitos += 1
        if ultimo is None:
            ultimo = Image.new("RGB", (W, H), FUNDO_COR).tobytes()
        while feitos < n:                     # a animação acabou antes: repete o último quadro
            p.stdin.write(ultimo)
            feitos += 1
    except BrokenPipeError:
        pass
    except Exception as e:  # noqa: BLE001
        falha = e
    finally:
        try:
            p.stdin.close()
        except Exception:  # noqa: BLE001
            pass
        if p.stderr is not None:
            erro = p.stderr.read()
        rc = p.wait()
    if falha is not None:
        raise falha
    if rc != 0:
        raise RuntimeError("FFmpeg falhou na animação: " + erro.decode("utf-8", "replace")[-400:])


def renderizar(tipo: str, dados: str, n: int, ctx: Ctx, saida: Path, vf_extra: str = "") -> None:
    """Gera a cena animada `tipo` com `n` quadros em `saida` (mp4)."""
    geradores = {"mapa": quadros_mapa, "numero": quadros_numero, "linha": quadros_linha,
                 "jornal": quadros_jornal, "frase": quadros_frase}
    gerador = geradores.get(tipo, quadros_frase)
    try:
        codificar(gerador(dados, n, ctx), n, ctx, saida, vf_extra)
    except Exception as e:  # noqa: BLE001 — qualquer falha vira uma frase simples
        ctx.avisos.append(f"animação '{tipo}' falhou ({e}); usei uma frase no lugar")
        codificar(quadros_frase(dados.split("|")[0] or tipo, n, ctx), n, ctx, saida, vf_extra)


# ----------------------------------------------------------------------------- tempos (som e imagem juntos)
def _t_numero(dur: float) -> float:
    return min(1.6, max(0.6, dur * 0.45))


def _palavras_frase(dados: str) -> list[str]:
    return (re.sub(r"\s+", " ", dados.replace("|", " ")).strip().upper() or "…").split()


def _tempos_frase(qtd: int, dur: float) -> list[float]:
    passo = min(0.42, (dur * 0.6) / max(1, qtd))
    return [0.12 + k * passo for k in range(qtd)]


def _itens_linha(dados: str) -> list[tuple[str, str]]:
    itens = []
    for parte in [p.strip() for p in dados.split("|") if p.strip()][:6]:
        m = re.match(r"^(\S+)\s*(.*)$", parte)
        if m:
            itens.append((m.group(1), m.group(2)))
    return itens


def _tempos_linha(qtd: int, dur: float) -> list[float]:
    inicio = 0.3
    passo = max(0.35, (dur * 0.72 - inicio) / max(1, qtd))
    return [inicio + k * passo for k in range(qtd)]


def _t_jornal(dur: float) -> float:
    return min(0.95, dur * 0.4)


def _t_mapa(dur: float) -> tuple[float, float]:
    return 0.25, min(1.9, max(0.9, dur * 0.5))


def momentos(tipo: str, dados: str, n: int, fps: int) -> list[tuple[str, float, float | None, float]]:
    """Quando tocar os efeitos sonoros da animação: (som, segundo dentro da cena, duração, ganho)."""
    dur = n / max(1, fps)
    if tipo == "numero":
        if interpretar_numero(dados) is None:
            return momentos("frase", dados, n, fps)
        return [("impacto", max(0.0, _t_numero(dur) - 0.03), None, 1.0)]
    if tipo == "frase":
        ts = _tempos_frase(len(_palavras_frase(dados)), dur)
        saida: list[tuple[str, float, float | None, float]] = [("tique", t, None, 0.6) for t in ts[:-1]]
        if ts:
            saida.append(("impacto", ts[-1], None, 0.9))
        return saida
    if tipo == "linha":
        itens = _itens_linha(dados)
        if not itens:
            return momentos("frase", dados, n, fps)
        return [("tique", t, None, 0.9) for t in _tempos_linha(len(itens), dur)]
    if tipo == "jornal":
        return [("impacto", max(0.0, _t_jornal(dur) - 0.03), None, 0.8)]
    if tipo == "mapa":
        return [("tique", max(0.0, _t_mapa(dur)[1] - 0.3), None, 0.9)]
    return []


# ============================================================================= NÚMERO
def interpretar_numero(dados: str) -> dict | None:
    partes = [p.strip() for p in dados.split("|")]
    principal = partes[0] if partes else ""
    rotulo = partes[1] if len(partes) > 1 else ""
    m = re.search(r"(\d{1,3}(?:\.\d{3})+|\d+)(?:,(\d+))?", principal)
    if not m:
        return None
    inteiro = int(m.group(1).replace(".", ""))
    casas = m.group(2) or ""
    valor = inteiro + (int(casas) / 10 ** len(casas) if casas else 0.0)
    prefixo, sufixo = principal[:m.start()], principal[m.end():]
    ano = (not casas and "." not in m.group(1) and 1000 <= inteiro <= 2100
           and not prefixo.strip() and not sufixo.strip())
    return {"valor": valor, "casas": len(casas), "prefixo": prefixo.upper(), "sufixo": sufixo.upper(),
            "rotulo": rotulo, "ano": ano, "milhar": "." in m.group(1)}


def formatar_numero(v: float, casas: int, ano: bool, milhar: bool) -> str:
    if ano:
        return str(int(round(v)))
    s = f"{v:,.{casas}f}".replace(",", "§").replace(".", ",").replace("§", ".")
    if not milhar and casas == 0 and v < 10000:
        s = s.replace(".", "")
    return s


def _dividir_numero(info: dict) -> tuple[str, str]:
    """Separa a unidade por extenso para a 2ª linha: "R$ 1,2 BILHÃO" -> ("R$ {n}", "BILHÃO")."""
    suf = info["sufixo"].strip()
    if len(re.sub(r"[^A-ZÀ-Ý]", "", suf)) >= 3:            # MILHÕES, BILHÃO, ANOS, MORTOS...
        return info["prefixo"] + "{n}", suf
    return info["prefixo"] + "{n}" + info["sufixo"], ""


def pilula(texto: str, f: Any, cor_borda: tuple, alt_min: int = 0) -> Image.Image:
    """Etiqueta de cantos redondos (fundo escuro translúcido + borda colorida) com o texto dentro."""
    d = ImageDraw.Draw(Image.new("L", (8, 8)))
    x0, y0, x1, y1 = d.textbbox((0, 0), texto, font=f, anchor="lt")
    tw, th = x1 - x0, y1 - y0
    px, py = int(f.size * 0.55), int(f.size * 0.32)
    w, h = int(tw + 2 * px), max(alt_min, int(th + 2 * py))
    im = Image.new("RGBA", (w + 8, h + 8), (0, 0, 0, 0))
    di = ImageDraw.Draw(im)
    di.rounded_rectangle([4, 4, w + 3, h + 3], radius=h // 2, fill=(8, 8, 12, 185), outline=cor_borda + (255,),
                         width=4)
    di.text(FTX.origem_centrada(texto, f, 4 + (w - 1) / 2, 4 + (h - 1) / 2), texto, font=f, fill=(245, 245, 248, 255),
            anchor="la")                                   # 3.3: no meio pela tinta
    return im


def quadros_numero(dados: str, n: int, ctx: Ctx) -> Iterator[Image.Image]:
    info = interpretar_numero(dados)
    if info is None:
        yield from quadros_frase(dados, n, ctx)
        return
    fps = ctx.fps
    dur = n / fps
    t1 = _t_numero(dur)
    inicio = max(0.0, info["valor"] - 60) if info["ano"] else 0.0
    modelo, unidade = _dividir_numero(info)
    final = modelo.replace("{n}", formatar_numero(info["valor"], info["casas"], info["ano"], info["milhar"]))
    f, _ = caber(final, ctx.fonte, W - 130, 1, 330, 90)
    # 2.1: a unidade ("MILHÕES DE ANOS") e a etiqueta diminuem até caber na tela (antes saíam cortadas)
    fu = caber(unidade, ctx.fonte, W - 160, 1, max(40, int(f.size * 0.42)), 34)[0] if unidade else None
    rot_txt = (info["rotulo"].upper() if len(info["rotulo"]) < 26 else info["rotulo"]) if info["rotulo"] else ""
    fr = caber(rot_txt, ctx.fonte_corpo or ctx.fonte, W - 240, 1, 54, 30)[0] if rot_txt else \
        fonte(ctx.fonte_corpo or ctx.fonte, 54)
    fundo = Fundo(ctx, ctx.imagem_ref, 0.40, 0.42)
    cy = H * (0.37 if unidade else 0.40)
    uni_img = encaixar(imagem_texto(unidade, fu, ctx.destaque, 6), W - 120) if (unidade and fu is not None) else None
    rot_img = encaixar(pilula(rot_txt, fr, ctx.acento), W - 100) if rot_txt else None
    y_uni = cy + f.size * 0.62 + (fu.size * 0.62 if fu is not None else 0)
    y_rot = (y_uni + (fu.size * 0.70 if fu is not None else 0) + 70) if uni_img is not None else cy + f.size * 0.7 + 70
    for i in range(n):
        t = i / fps
        p = ease_out_expo(t / t1)
        v = inicio + (info["valor"] - inicio) * p
        texto = modelo.replace("{n}", formatar_numero(v, info["casas"], info["ano"], info["milhar"]))
        pulso = max(0.0, 1 - (t - t1) / 0.4) if t >= t1 else 0.0
        im = fundo.quadro(t)
        if pulso > 0:                                    # anel de choque quando o número para
            d = ImageDraw.Draw(im, "RGBA")
            ra = 120 + 520 * (1 - pulso)
            d.ellipse([W / 2 - ra, cy - ra, W / 2 + ra, cy + ra], outline=ctx.acento + (int(170 * pulso),), width=6)
        brilho(im, (W / 2, cy), texto, f, ctx.acento, 26, 0.5 + 1.0 * pulso)
        entra = ease_out_back(t / 0.35)
        camada = encaixar(imagem_texto(texto, f, (255, 255, 255), 8), W - 90)
        tremor = (math.sin(t * 61) * 9 * pulso, math.cos(t * 47) * 7 * pulso)
        colar_centro(im, camada, (W / 2 + tremor[0], cy + tremor[1]), (0.6 + 0.4 * entra) * (1 + 0.14 * pulso),
                     lim(t / 0.12))
        if uni_img is not None:
            a = lim((t - 0.15) / 0.3)
            colar_centro(im, uni_img, (W / 2, y_uni + 26 * (1 - ease_out_cubic(a))), 1.0, a)
        if rot_img is not None:
            a = lim((t - (t1 - 0.2)) / 0.35)
            colar_centro(im, rot_img, (W / 2, y_rot + 34 * (1 - ease_out_cubic(a))), 0.9 + 0.1 * ease_out_back(a), a)
        d = ImageDraw.Draw(im)                           # traço de acento em cima
        larg = 300 * ease_out_cubic((t - 0.1) / 0.8)
        y_t = cy - f.size * 0.78
        d.rounded_rectangle([W / 2 - larg / 2, y_t - 5, W / 2 + larg / 2, y_t + 5], radius=5, fill=ctx.acento)
        yield im


# ============================================================================= FRASE
def quadros_frase(dados: str, n: int, ctx: Ctx) -> Iterator[Image.Image]:
    palavras = _palavras_frase(dados)
    texto = " ".join(palavras)
    fps = ctx.fps
    dur = n / fps
    f, linhas = caber(texto, ctx.fonte, W - 150, 4, 170, 64)
    d = ImageDraw.Draw(Image.new("L", (8, 8)))
    esp = largura(d, " ", f)
    alt = f.size * 1.18
    y_ini = H * 0.40 - alt * (len(linhas) - 1) / 2
    pos: list[tuple[float, float]] = []
    for li, linha in enumerate(linhas):
        ws = linha.split()
        larg_total = sum(largura(d, w, f) for w in ws) + esp * (len(ws) - 1)
        x = W / 2 - larg_total / 2
        for w in ws:
            lw = largura(d, w, f)
            pos.append((x + lw / 2, y_ini + li * alt))
            x += lw + esp
    camadas = [imagem_texto(w, f, ctx.acento if k == len(palavras) - 1 else (255, 255, 255), 7)
               for k, w in enumerate(palavras)]
    tempos = _tempos_frase(len(palavras), dur)
    fundo = Fundo(ctx, None, 0.40, 0.18)
    rnd = random.Random(ctx.semente + 99)
    for i in range(n):
        t = i / fps
        im = fundo.quadro(t)
        chegou = [k for k, tk in enumerate(tempos) if t >= tk]
        dx = dy = 0.0
        if chegou:
            ult = tempos[chegou[-1]]
            idade = t - ult - 0.12
            if 0 <= idade < 0.22:
                amp = 12 * (1 - idade / 0.22)
                dx, dy = rnd.uniform(-amp, amp), rnd.uniform(-amp, amp)
            flash = max(0.0, 1 - (t - ult) / 0.38)
            if flash > 0:
                vermelho = Image.new("RGB", (W, H), tuple(int(c * 0.5) for c in ctx.acento))
                im = Image.blend(im, vermelho, 0.22 * flash)
        # 3.3 (item 43): depois que a última palavra chega, a frase não fica parada: ela aproxima devagar e,
        # a cada ~1,2 s, a palavra forte dá um "soco" de luz (o fim do vídeo continua com movimento)
        depois = t - (tempos[-1] + 0.35) if tempos else -1.0
        aprox = 1.0 + 0.05 * ease_in_out_cubic(lim(depois / max(0.6, dur - tempos[-1] - 0.35))) if depois > 0 else 1.0
        for k in chegou:
            idade = t - tempos[k]
            esc = 1.9 - 0.9 * ease_out_cubic(idade / 0.13)
            px = W / 2 + (pos[k][0] - W / 2) * aprox
            py = H * 0.40 + (pos[k][1] - H * 0.40) * aprox
            soco = 1.0
            if depois > 0.5 and k == len(palavras) - 1:
                fase = (depois - 0.5) % 1.2
                soco = 1.0 + 0.10 * max(0.0, 1 - fase / 0.25)
            colar_centro(im, camadas[k], (px + dx, py + dy), esc * aprox * soco, lim(idade / 0.05))
        yield im


# ============================================================================= LINHA DO TEMPO
def quadros_linha(dados: str, n: int, ctx: Ctx) -> Iterator[Image.Image]:
    itens = _itens_linha(dados)
    if not itens:
        yield from quadros_frase(dados, n, ctx)
        return
    fps = ctx.fps
    dur = n / fps
    qtd = len(itens)
    fy = fonte(ctx.fonte, 124 if qtd <= 3 else (108 if qtd == 4 else 88))
    fd = fonte(ctx.fonte_corpo or ctx.fonte, 56 if qtd <= 3 else (50 if qtd == 4 else 44))
    x_lin = 150
    x_txt = x_lin + 70
    d0 = ImageDraw.Draw(Image.new("L", (8, 8)))
    descs = [quebrar(d0, txt, fd, W - x_txt - 110)[:2] for _, txt in itens]
    alturas = [fy.size * 1.05 + len(ds) * fd.size * 1.18 + 44 for ds in descs]
    gap = 34
    total = sum(alturas) + gap * (qtd - 1)
    if total > H * 0.62:
        gap = max(10, int(gap - (total - H * 0.62) / max(1, qtd - 1)))
        total = sum(alturas) + gap * (qtd - 1)
    topo = H * 0.40 - total / 2
    ys, y = [], topo
    for a in alturas:
        ys.append(y + fy.size * 0.55 + 18)                # centro do ano (o ponto fica na altura do ano)
        y += a + gap
    tempos = _tempos_linha(qtd, dur)
    fundo = Fundo(ctx, ctx.imagem_ref, 0.40, 0.25)
    cartoes = []                                          # (cartão RGBA, largura) por item
    for k, (ano, _txt) in enumerate(itens):
        larg_c = max(largura(d0, ano, fy), *(largura(d0, li, fd) for li in descs[k] or [""])) + 70
        cartao = Image.new("RGBA", (int(larg_c), int(alturas[k])), (0, 0, 0, 0))
        dc = ImageDraw.Draw(cartao)
        dc.rounded_rectangle([0, 0, cartao.width - 1, cartao.height - 1], radius=26, fill=(10, 10, 14, 170))
        dc.rounded_rectangle([0, 0, 9, cartao.height - 1], radius=4, fill=ctx.acento + (255,))
        cartoes.append(cartao)
    for i in range(n):
        t = i / fps
        im = fundo.quadro(t).convert("RGBA")
        d = ImageDraw.Draw(im, "RGBA")
        vis = [k for k in range(qtd) if t >= tempos[k]]
        if vis:                                           # a linha desce até o item atual
            k = vis[-1]
            prox = min(1.0, (t - tempos[k]) / 0.5)
            alvo = ys[k + 1] if k < qtd - 1 else ys[k]
            y_fim = ys[k] + (alvo - ys[k]) * ease_out_cubic(prox) * 0.4
        else:
            y_fim = ys[0] - 60 + 60 * ease_out_cubic(t / max(0.01, tempos[0]))
        d.rounded_rectangle([x_lin - 5, ys[0] - 80, x_lin + 5, y_fim], radius=5,
                            fill=tuple(int(c * 0.85) for c in ctx.acento) + (255,))
        for k in vis:
            idade = t - tempos[k]
            atual = k == vis[-1]
            y = ys[k]
            a = lim(idade / 0.3) * (1.0 if atual else 0.62)
            dx = 70 * (1 - ease_out_back(idade / 0.42))
            cart = cartoes[k]
            if a < 0.999:
                r_, g_, b_, al = cart.split()
                cart = Image.merge("RGBA", (r_, g_, b_, al.point(lambda v, a=a: int(v * a))))
            im.alpha_composite(cart, (int(x_txt - 30 + dx), int(y - fy.size * 0.55 - 18)))
            r = 20 * ease_out_back(idade / 0.28)
            d.ellipse([x_lin - r - 6, y - r - 6, x_lin + r + 6, y + r + 6], fill=(255, 255, 255, 255))
            d.ellipse([x_lin - r, y - r, x_lin + r, y + r], fill=ctx.acento + (255,))
            if atual:
                anel = (idade % 1.2) / 1.2
                ra = 20 + 50 * anel
                d.ellipse([x_lin - ra, y - ra, x_lin + ra, y + ra], outline=ctx.acento + (int(200 * (1 - anel)),),
                          width=4)
            ano, _txt = itens[k]
            d.text((x_txt + dx, y), ano, font=fy, fill=(ctx.destaque if atual else (255, 255, 255)) + (int(255 * a),),
                   anchor="lm", stroke_width=5, stroke_fill=(0, 0, 0, int(255 * a)))
            for j, li in enumerate(descs[k]):
                d.text((x_txt + dx, y + fy.size * 0.62 + 12 + j * fd.size * 1.18), li, font=fd,
                       fill=(238, 238, 242, int(255 * a)), anchor="lm", stroke_width=2,
                       stroke_fill=(0, 0, 0, int(200 * a)))
        yield im.convert("RGB")


# ============================================================================= JORNAL
def montar_pagina(manchete: str, linha_fina: str, data: str, ctx: Ctx) -> Image.Image:
    PW, PH = 860, 1180
    rnd = random.Random(ctx.semente + 7)
    papel = Image.new("RGB", (PW, PH), (233, 225, 205))
    papel = Image.blend(papel, Image.effect_noise((PW, PH), 26).convert("RGB"), 0.08)
    d = ImageDraw.Draw(papel)
    serif = ctx.fonte_serif or ctx.fonte
    tinta = (24, 22, 20)
    fm = fonte(serif, 86)
    d.text((PW / 2, 78), "EDIÇÃO EXTRA", font=fm, fill=tinta, anchor="mm")
    d.rectangle([40, 132, PW - 40, 136], fill=tinta)
    d.rectangle([40, 142, PW - 40, 143], fill=tinta)
    fdt = fonte(serif, 24)
    if data:
        d.text((PW / 2, 160), data.upper(), font=fdt, fill=tinta, anchor="mm")
    d.rectangle([40, 178, PW - 40, 179], fill=tinta)
    fh, linhas = caber(manchete.upper(), serif, PW - 80, 4, 98, 44)
    y = 200
    for li in linhas:
        d.text((PW / 2, y), li, font=fh, fill=(10, 10, 10), anchor="ma")
        y += int(fh.size * 1.05)
    if linha_fina:
        fs = fonte(ctx.fonte_corpo or serif, 32)
        for li in quebrar(d, linha_fina, fs, PW - 100)[:3]:
            d.text((PW / 2, y + 8), li, font=fs, fill=(45, 42, 38), anchor="ma")
            y += 40
    y += 24
    fh_foto = 330
    foto = None
    if ctx.imagem_ref is not None and Path(ctx.imagem_ref).exists():
        try:
            with Image.open(ctx.imagem_ref) as im0:
                foto = ImageOps.fit(ImageOps.grayscale(im0.convert("RGB")), (PW - 80, fh_foto), Image.BICUBIC)
            foto = ImageOps.autocontrast(foto, cutoff=2).convert("RGB")
            foto = Image.blend(foto, Image.new("RGB", foto.size, (215, 205, 180)), 0.18)
        except Exception:
            foto = None
    if foto is None:
        foto = Image.new("RGB", (PW - 80, fh_foto), (120, 116, 108))
        fd = ImageDraw.Draw(foto)
        for k in range(0, PW, 18):
            fd.line([(k, 0), (k - 200, fh_foto)], fill=(110, 106, 98), width=6)
    if y + fh_foto < PH - 120:
        papel.paste(foto, (40, y))
        d.rectangle([40, y, PW - 41, y + fh_foto - 1], outline=tinta, width=2)
        y += fh_foto + 26
    # colunas de "texto" (barras cinzas)
    col_w = (PW - 80 - 40) / 3
    for c in range(3):
        x0 = 40 + c * (col_w + 20)
        yy = y
        while yy < PH - 50:
            fim = x0 + col_w * (rnd.uniform(0.55, 1.0) if rnd.random() < 0.18 else 1.0)
            d.rectangle([x0, yy, fim, yy + 7], fill=(150, 144, 132))
            yy += 17
    # bordas envelhecidas
    vin = ImageOps.invert(Image.radial_gradient("L").resize((PW, PH))).filter(ImageFilter.GaussianBlur(30))
    papel = Image.composite(papel, Image.new("RGB", (PW, PH), (170, 150, 110)), vin.point(lambda v: min(255, int(v * 2.2))))
    # sombra
    pagina = Image.new("RGBA", (PW + 80, PH + 80), (0, 0, 0, 0))
    sombra = Image.new("L", (PW + 80, PH + 80), 0)
    ImageDraw.Draw(sombra).rectangle([50, 52, PW + 50, PH + 52], fill=170)
    pagina.paste((0, 0, 0, 255), (0, 0), sombra.filter(ImageFilter.GaussianBlur(18)))
    pagina.paste(papel, (40, 40))
    return pagina


def quadros_jornal(dados: str, n: int, ctx: Ctx) -> Iterator[Image.Image]:
    partes = [p.strip() for p in dados.split("|")]
    manchete = partes[0] if partes and partes[0] else "NOTÍCIA"
    linha_fina = partes[1] if len(partes) > 1 else ""
    data = partes[2] if len(partes) > 2 else ""
    if not data:
        m = re.search(r"\b(1[5-9]\d\d|20\d\d)\b", linha_fina)
        data = m.group(1) if m else ""
    pagina = montar_pagina(manchete, linha_fina, data, ctx)
    base_esc = (W * 0.86) / pagina.width
    pagina = pagina.resize((int(pagina.width * base_esc), int(pagina.height * base_esc)), Image.LANCZOS)
    fps = ctx.fps
    dur = n / fps
    t_giro = _t_jornal(dur)
    fundo = Fundo(ctx, None, 0.40, 0.22)
    fl = fonte(ctx.fonte_corpo or ctx.fonte, 26)
    for i in range(n):
        t = i / fps
        im = fundo.quadro(t)
        if t < t_giro:
            e = ease_out_cubic(t / t_giro)
            ang = (1 - e) * 720 - 3 * e
            esc = 0.06 + 0.94 * e
        else:
            r = (t - t_giro) / max(0.1, dur - t_giro)
            ang = -3 + 1.2 * math.sin(r * 2.2)
            esc = 1 + 0.07 * r
        camada = pagina.resize((max(1, int(pagina.width * esc)), max(1, int(pagina.height * esc))), Image.BICUBIC)
        camada = camada.rotate(ang, resample=Image.BICUBIC, expand=True)
        im.paste(camada, (int(W / 2 - camada.width / 2), int(H * 0.40 - camada.height / 2)), camada)
        ImageDraw.Draw(im).text((60, 172), "ilustração", font=fl, fill=(150, 150, 160), anchor="la")
        yield im


# ============================================================================= MAPA
def _ponto_no_poligono(x: float, y: float, anel: list) -> bool:
    dentro = False
    j = len(anel) - 1
    for i in range(len(anel)):
        xi, yi = anel[i][0], anel[i][1]
        xj, yj = anel[j][0], anel[j][1]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / ((yj - yi) or 1e-12) + xi:
            dentro = not dentro
        j = i
    return dentro


def malha_brasil(ctx: Ctx) -> list[list[list[float]]]:
    """Contornos dos estados (IBGE). Lista de anéis [[lon, lat], ...]. Guardado em cache."""
    arq = ctx.cache / "brasil_uf.json"
    dados = None
    if arq.exists():
        try:
            dados = json.loads(arq.read_text(encoding="utf-8"))
        except Exception:
            dados = None
    if dados is None and ctx.http_json is not None:
        for url in ("https://servicodados.ibge.gov.br/api/v3/malhas/paises/BR?intrarregiao=UF&qualidade=minima"
                    "&formato=application/vnd.geo+json",
                    "https://servicodados.ibge.gov.br/api/v4/malhas/paises/BR?intrarregiao=UF&qualidade=minima"
                    "&formato=application/vnd.geo+json"):
            try:
                dados = ctx.http_json(url)
                if isinstance(dados, dict) and dados.get("features"):
                    arq.parent.mkdir(parents=True, exist_ok=True)
                    arq.write_text(json.dumps(dados), encoding="utf-8")
                    break
            except Exception:
                dados = None
    aneis: list[list[list[float]]] = []
    if not isinstance(dados, dict):
        return aneis
    for feat in dados.get("features", []):
        geo = (feat or {}).get("geometry") or {}
        if geo.get("type") == "Polygon":
            polis = [geo.get("coordinates") or []]
        elif geo.get("type") == "MultiPolygon":
            polis = geo.get("coordinates") or []
        else:
            continue
        for poli in polis:
            if poli and len(poli[0]) >= 3:
                aneis.append([[float(p[0]), float(p[1])] for p in poli[0]])
    return aneis


def geocodificar(lugar: str, ctx: Ctx) -> tuple[float, float] | None:
    """Latitude/longitude de um lugar (OpenStreetMap/Nominatim), com cache."""
    m = re.search(r"@\s*(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)", lugar)
    if m:                                             # coordenadas escritas à mão: "Lugar @ -21.5, -45.4"
        return float(m.group(1)), float(m.group(2))
    arq = ctx.cache / "lugares.json"
    try:
        cache = json.loads(arq.read_text(encoding="utf-8")) if arq.exists() else {}
    except Exception:
        cache = {}
    chave = lugar.strip().lower()
    if chave in cache:
        v = cache[chave]
        return (v[0], v[1]) if v else None
    achado = None
    respondeu = False                                 # 3.3: o OpenStreetMap respondeu (mesmo que sem nada)?
    partes = [p.strip() for p in re.sub(r"@.*$", "", lugar).split(",") if p.strip()]
    no_brasil = len(partes) < 2 or e_do_brasil(partes[-1])
    for extra in (("&countrycodes=br", "") if no_brasil else ("",)) if ctx.http_json is not None else ():
        try:
            time.sleep(1.1)   # regra do OpenStreetMap: no máximo 1 pedido por segundo
            url = ("https://nominatim.openstreetmap.org/search?format=json&limit=1" + extra + "&q="
                   + urllib.parse.quote(lugar))
            res = ctx.http_json(url, {"Accept-Language": "pt-BR"})
            respondeu = True
            if res:
                achado = (float(res[0]["lat"]), float(res[0]["lon"]))
                break
        except Exception:
            continue
    if achado is None:          # 3.3: sem internet (ou sem resposta): os lugares que já vêm na Fábrica
        try:
            import fabrica_mapa as FM
            sem_coord = re.sub(r"@.*$", "", lugar).strip(" ,")
            kn = FM.achar_conhecido(sem_coord)
            if kn is not None and ("," not in sem_coord or FM._confere_resto(kn, sem_coord)):
                achado = (kn.lat, kn.lon)
        except Exception:  # noqa: BLE001
            achado = None
    if achado is None and not respondeu:
        return None             # 3.3: falha de internet não fica guardada como "lugar que não existe"
    cache[chave] = list(achado) if achado else None
    arq.parent.mkdir(parents=True, exist_ok=True)
    arq.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
    return achado


_ESTADOS_BR = {re.sub(r"[^a-z]", "", n.lower().translate(str.maketrans("áâãàéêíóôõúç", "aaaaeeiooouc"))) for n in UF_NOME.values()}


def _sem_acento_min(s: str) -> str:
    return re.sub(r"[^a-z]", "", s.lower().translate(str.maketrans("áâãàäéêèëíîìïóôõòöúûùüç", "aaaaaeeeeiiiiooooouuuuc")))


def e_do_brasil(parte: str) -> bool:
    """'MG', 'Minas Gerais', 'Brasil' -> True; 'Ucrânia', 'Japão' -> False."""
    p = parte.strip()
    return p.upper() in UF_NOME or _sem_acento_min(p) in _ESTADOS_BR | {"brasil", "brazil"}


# ============================================================================= MAPA-MÚNDI (1.8)
URLS_MUNDO = ("https://cdn.jsdelivr.net/npm/world-atlas@2/countries-50m.json",
              "https://unpkg.com/world-atlas@2/countries-50m.json",
              "https://cdn.jsdelivr.net/npm/world-atlas@2/countries-110m.json")


def decodificar_topojson(topo: dict) -> list[dict]:
    """TopoJSON (world-atlas, Natural Earth) -> [{"nome": str, "aneis": [[[lon, lat], ...], ...]}] (só os contornos
    de fora de cada pedaço do país)."""
    tr = topo.get("transform") or {}
    (sx, sy), (tx, ty) = tr.get("scale", (1, 1)), tr.get("translate", (0, 0))
    arcos: list[list[list[float]]] = []
    for arco in topo.get("arcs") or []:
        pts, x, y = [], 0, 0
        for pt in arco:
            if tr:
                x, y = x + pt[0], y + pt[1]
                pts.append([x * sx + tx, y * sy + ty])
            else:
                pts.append([float(pt[0]), float(pt[1])])
        arcos.append(pts)

    def anel(indices: list[int]) -> list[list[float]]:
        pts: list[list[float]] = []
        for i in indices:
            a = arcos[i] if i >= 0 else arcos[~i][::-1]
            pts.extend(a if not pts else a[1:])
        return pts
    objetos = topo.get("objects") or {}
    obj = objetos.get("countries") or next(iter(objetos.values()), {})
    paises = []
    for g in obj.get("geometries") or []:
        tipo, arcs = g.get("type"), g.get("arcs") or []
        polis = [arcs] if tipo == "Polygon" else arcs if tipo == "MultiPolygon" else []
        aneis = [anel(poli[0]) for poli in polis if poli and poli[0]]
        aneis = [a for a in aneis if len(a) >= 3]
        if aneis:
            paises.append({"nome": str((g.get("properties") or {}).get("name") or ""), "aneis": aneis})
    return paises


def malha_mundo(ctx: Ctx) -> list[dict]:
    """Contornos dos países (Natural Earth, domínio público), baixados uma vez e guardados no cache."""
    arq = ctx.cache / "mundo.json"
    topo = None
    if arq.exists():
        try:
            topo = json.loads(arq.read_text(encoding="utf-8"))
        except Exception:
            topo = None
    if topo is None and ctx.http_json is not None:
        for url in URLS_MUNDO:
            try:
                topo = ctx.http_json(url)
                if isinstance(topo, dict) and topo.get("arcs"):
                    arq.parent.mkdir(parents=True, exist_ok=True)
                    arq.write_text(json.dumps(topo), encoding="utf-8")
                    break
            except Exception:
                topo = None
    if not isinstance(topo, dict):
        return []
    try:
        return decodificar_topojson(topo)
    except Exception:
        return []


def _desembrulhar(anel: list[list[float]], lon0: float) -> list[tuple[float, float]]:
    """Longitudes perto da longitude central (o Pacífico não "rasga" o desenho na linha de 180°)."""
    saida: list[tuple[float, float]] = []
    ant = None
    for lon, lat in anel:
        if ant is None:
            while lon - lon0 > 180:
                lon -= 360
            while lon - lon0 < -180:
                lon += 360
        else:
            while lon - ant > 180:
                lon -= 360
            while lon - ant < -180:
                lon += 360
        saida.append((lon, lat))
        ant = lon
    return saida


def pais_do_ponto(paises: list[dict], lat: float, lon: float) -> tuple[dict | None, list | None]:
    for p in paises:
        for a in p["aneis"]:
            pts = _desembrulhar(a, lon)
            if _ponto_no_poligono(lon, lat, pts):
                return p, a
    return None, None


def _caixa(pts: list[tuple[float, float]]) -> tuple[float, float, float, float]:
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return min(xs), max(xs), min(ys), max(ys)


def _lugares_mapa(dados: str) -> tuple[list[str], str]:
    """'Lisboa, Portugal -> Salvador, BA | 1549' -> (["Lisboa, Portugal", "Salvador, BA"], "1549")."""
    partes = [p.strip() for p in dados.split("|")]
    bruto, extra = partes[0], (partes[1] if len(partes) > 1 else "")
    lugares = [x.strip() for x in re.split(r"\s*(?:->|→|=>|➜)\s*", bruto) if x.strip()]
    return lugares[:3], extra


def _rotulo_lugar(lugar: str) -> tuple[str, str]:
    pedacos = [p.strip() for p in re.sub(r"@.*$", "", lugar).split(",") if p.strip()]
    l1 = (pedacos[0] if pedacos else lugar).upper()
    resto = pedacos[1] if len(pedacos) > 1 else ""
    return l1, UF_NOME.get(resto.upper(), resto)


def _desenhar_rotulo(dd: ImageDraw.ImageDraw, px: float, py: float, l1: str, l2: str, a: float, ctx: Ctx,
                     preferir: int = 0) -> None:
    f1, f2 = fonte(ctx.fonte, 54), fonte(ctx.fonte_corpo or ctx.fonte, 36)
    lw = max(dd.textlength(l1, font=f1), dd.textlength(l2, font=f2) if l2 else 0) + 60
    while lw > W - 80 and f1.size > 30:
        f1, f2 = fonte(ctx.fonte, f1.size - 4), fonte(ctx.fonte_corpo or ctx.fonte, f2.size - 3)
        lw = max(dd.textlength(l1, font=f1), dd.textlength(l2, font=f2) if l2 else 0) + 60
    lh = 80 + (48 if l2 else 0)
    desl = 46 + 30 * (1 - ease_out_cubic(a))
    if preferir == 0:
        preferir = 1 if px + desl + lw <= W - 30 or px < W / 2 else -1
    x0 = px + desl if preferir > 0 else px - desl - lw
    x0 = max(30, min(x0, W - 30 - lw))
    y0 = py - lh / 2
    if x0 < px < x0 + lw:
        y0 = py + 56
    dd.rounded_rectangle([x0, y0, x0 + lw, y0 + lh], radius=14, fill=(10, 10, 14, int(225 * a)))
    dd.rectangle([x0, y0 + 10, x0 + 8, y0 + lh - 10], fill=ctx.acento + (int(255 * a),))
    dd.text((x0 + 30, y0 + 16), l1, font=f1, fill=(255, 255, 255, int(255 * a)), anchor="la")
    if l2:
        dd.text((x0 + 30, y0 + 16 + 62), l2, font=f2, fill=(200, 200, 210, int(255 * a)), anchor="la")


def quadros_mapa_mundo(lugares: list[str], pontos: list[tuple[float, float] | None], extra: str, n: int,
                       ctx: Ctx) -> Iterator[Image.Image]:
    """Mapa-múndi: zoom do continente até o país (pino pulsando) ou a rota entre 2 ou 3 lugares."""
    paises = malha_mundo(ctx)
    if not paises:
        ctx.avisos.append("mapa: não consegui baixar o mapa-múndi; usei um fundo quadriculado")
    validos = [(lg, pt) for lg, pt in zip(lugares, pontos) if pt is not None]
    fps = ctx.fps
    dur = n / fps
    lat_c = sum(p[0] for _l, p in validos) / len(validos) if validos else 0.0
    lon_c = sum(p[1] for _l, p in validos) / len(validos) if validos else 0.0
    destaques = []
    for _l, pt in validos:
        pais, anel = pais_do_ponto(paises, pt[0], pt[1])
        if pais and pais not in destaques:
            destaques.append(pais)
    # ----- enquadramento: final (perto) e inicial (de longe)
    if len(validos) >= 2:
        pts = [(p[1], p[0]) for _l, p in validos]
        pts = _desembrulhar([[x, y] for x, y in pts], lon_c)
        x0, x1, y0, y1 = _caixa(pts)
        mx, my = max(6.0, (x1 - x0) * 0.35), max(5.0, (y1 - y0) * 0.45)
        fim = (x0 - mx, x1 + mx, y0 - my, y1 + my)
    elif validos:
        lat, lon = validos[0][1]
        cx = cy = None
        if destaques:
            aneis = [_desembrulhar(a, lon) for a in destaques[0]["aneis"]]
            caixas = [_caixa(a) for a in aneis]
            dentro = [c for c in caixas if c[0] <= lon <= c[1] and c[2] <= lat <= c[3]] or caixas
            bx0, bx1, by0, by1 = max(dentro, key=lambda c: (c[1] - c[0]) * (c[3] - c[2]))
            larg, alt = min(60.0, max(7.0, (bx1 - bx0) * 1.35)), min(40.0, max(5.0, (by1 - by0) * 1.35))
            cx, cy = (bx0 + bx1) / 2, (by0 + by1) / 2
            cx, cy = (cx + lon) / 2, (cy + lat) / 2           # o país no meio, puxando para o ponto
        else:
            larg, alt = 14.0, 10.0
        cx, cy = (cx if cx is not None else lon), (cy if cy is not None else lat)
        fim = (cx - larg / 2, cx + larg / 2, cy - alt / 2, cy + alt / 2)
    else:
        fim = (-60.0, 60.0, -40.0, 60.0)
    fx0, fx1, fy0, fy1 = fim
    span = max(fx1 - fx0, (fy1 - fy0) * 1.4)
    ini_meia = min(170.0, max(span * 2.8, 45.0)) / 2
    icx, icy = (fx0 + fx1) / 2, (fy0 + fy1) / 2
    ini = (icx - ini_meia, icx + ini_meia, max(-80.0, icy - ini_meia * 0.75), min(82.0, icy + ini_meia * 0.75))
    # ----- mapa estático (a área inicial inteira, com detalhe suficiente para o zoom final)
    lon_min, lon_max, lat_min, lat_max = ini
    k = max(0.25, math.cos(math.radians(max(-70.0, min(70.0, (fy0 + fy1) / 2)))))
    largura_final = (fx1 - fx0) * k
    px = min(110.0, max(8.0, (W * 1.2) / max(0.5, largura_final)))
    px = min(px, 3800 / max(1.0, (lon_max - lon_min) * k), 3800 / max(1.0, lat_max - lat_min))
    MARG = 60
    mw = int((lon_max - lon_min) * k * px + 2 * MARG)
    mh = int((lat_max - lat_min) * px + 2 * MARG)

    def proj(lon: float, lat: float) -> tuple[float, float]:
        return (lon - lon_min) * k * px + MARG, (lat_max - lat) * px + MARG
    est = Image.new("RGB", (mw, mh), FUNDO_COR)
    d = ImageDraw.Draw(est)
    grade = (22, 22, 30)
    for lo in range(int(lon_min // 10 * 10) - 10, int(lon_max) + 11, 10):
        x = proj(lo, 0)[0]
        d.line([(x, 0), (x, mh)], fill=grade, width=2)
    for la in range(int(lat_min // 10 * 10) - 10, int(lat_max) + 11, 10):
        y = proj(0, la)[1]
        d.line([(0, y), (mw, y)], fill=grade, width=2)
    nomes_dest = {id(p) for p in destaques}
    ordem = [p for p in paises if id(p) not in nomes_dest] + destaques
    for pais in ordem:
        dest = id(pais) in nomes_dest
        for a in pais["aneis"]:
            pts = _desembrulhar(a, icx)
            bx0, bx1, by0, by1 = _caixa(pts)
            if bx1 < lon_min - 5 or bx0 > lon_max + 5 or by1 < lat_min - 5 or by0 > lat_max + 5:
                continue
            xy = [proj(x, y) for x, y in pts]
            d.polygon(xy, fill=(70, 16, 22) if dest else (32, 32, 42), outline=ctx.acento if dest else (84, 84, 104))
            d.line(xy + [xy[0]], fill=ctx.acento if dest else (84, 84, 104), width=3 if dest else 1)
    estatico = est
    alvos = [proj(*_desembrulhar([[p[1], p[0]]], icx)[0]) for _l, p in validos]
    rotulos = [_rotulo_lugar(lg) for lg, _p in validos]
    if extra and rotulos:
        a1, a2 = rotulos[-1]
        rotulos[-1] = (a1, " · ".join(x for x in (a2, extra) if x))
    # ----- câmera
    cfx, cfy = proj((fx0 + fx1) / 2, (fy0 + fy1) / 2)
    s_ini = min(W / mw, (H * 0.62) / mh) * 1.02
    s_fim = min((W - 120) / max(1.0, (fx1 - fx0) * k * px), (H * 0.5) / max(1.0, (fy1 - fy0) * px))
    s_fim = max(s_fim, s_ini * 1.05)
    t_zoom0, t_zoom1 = _t_mapa(dur)
    rota = len(alvos) >= 2
    for i in range(n):
        t = i / fps
        e = ease_in_out_cubic((t - t_zoom0) / max(0.1, t_zoom1 - t_zoom0))
        s = math.exp(math.log(s_ini) + (math.log(s_fim) - math.log(s_ini)) * e)
        if t > t_zoom1:
            s *= 1 + 0.03 * (t - t_zoom1) / max(0.1, dur - t_zoom1)
        wx = mw / 2 + (cfx - mw / 2) * e
        wy = mh / 2 + (cfy - mh / 2) * e
        sy = H * 0.40
        af = (1 / s, 0, wx - (W / 2) / s, 0, 1 / s, wy - sy / s)
        im = estatico.transform((W, H), Image.AFFINE, af, resample=Image.BILINEAR, fillcolor=FUNDO_COR)
        dd = ImageDraw.Draw(im, "RGBA")
        tela = [((ax - wx) * s + W / 2, (ay - wy) * s + sy) for ax, ay in alvos]
        if rota:                                   # a rota se desenha de um lugar ao outro, com um ponto viajando
            prog = lim((t - t_zoom1 * 0.7) / max(0.4, (dur - t_zoom1 * 0.7) * 0.6))
            for (x1_, y1_), (x2_, y2_) in zip(tela, tela[1:]):
                cxm, cym = (x1_ + x2_) / 2, (y1_ + y2_) / 2 - math.hypot(x2_ - x1_, y2_ - y1_) * 0.28
                curva = [((1 - u) ** 2 * x1_ + 2 * (1 - u) * u * cxm + u * u * x2_,
                          (1 - u) ** 2 * y1_ + 2 * (1 - u) * u * cym + u * u * y2_) for u in [j / 60 for j in range(61)]]
                ate = max(2, int(len(curva) * prog))
                for j in range(0, ate - 1, 2):     # tracejado
                    dd.line([curva[j], curva[j + 1]], fill=(255, 255, 255, 230), width=6)
                if 0 < prog < 1:
                    hx, hy = curva[ate - 1]
                    dd.ellipse([hx - 13, hy - 13, hx + 13, hy + 13], fill=ctx.acento + (255,))
        for j, (ppx, ppy) in enumerate(tela):
            atraso = 0.0 if not rota else j * 0.35
            for onda in (0.0, 0.55):
                fase = ((t - t_zoom1 * 0.6 - onda - atraso) % 1.1) / 1.1 if t > t_zoom1 * 0.6 + onda + atraso else None
                if fase is not None:
                    ra = 16 + 70 * fase
                    dd.ellipse([ppx - ra, ppy - ra, ppx + ra, ppy + ra], outline=ctx.acento + (int(230 * (1 - fase)),), width=5)
            rp = 15 * ease_out_back((t - 0.15 - atraso) / 0.35)
            if rp > 0:
                dd.ellipse([ppx - rp - 5, ppy - rp - 5, ppx + rp + 5, ppy + rp + 5], fill=(255, 255, 255, 255))
                dd.ellipse([ppx - rp, ppy - rp, ppx + rp, ppy + rp], fill=ctx.acento + (255,))
            a = lim((t - t_zoom1 + 0.25 - atraso) / 0.45)
            if a > 0:
                l1, l2 = rotulos[j]
                _desenhar_rotulo(dd, ppx, ppy, l1, l2, a, ctx, preferir=(-1 if rota and j == 0 and len(tela) > 1
                                                                          and tela[1][0] > ppx else 0))
        if not validos:
            a = lim((t - 0.4) / 0.5)
            # 3.3 (item 43): o nome cabe na tela (o lugar em cima, grande; o país embaixo, menor)
            pedacos = [x.strip() for x in (lugares[0] if lugares else "?").split(",") if x.strip()] or ["?"]
            f_nome, linhas_nome = caber(pedacos[0].upper(), ctx.fonte, W - 140, 2, 88, 44)
            alt_l = int(f_nome.size * 1.12)
            y_l = H * 0.40 - alt_l * (len(linhas_nome) - 1) / 2
            for i_l, li in enumerate(linhas_nome):
                dd.text((W / 2, y_l + i_l * alt_l), li, font=f_nome, fill=(255, 255, 255, int(255 * a)), anchor="mm",
                        stroke_width=6, stroke_fill=(0, 0, 0, int(255 * a)))
            if len(pedacos) > 1:
                dd.text((W / 2, y_l + (len(linhas_nome) - 1) * alt_l + 84), ", ".join(pedacos[1:]),
                        font=fonte(ctx.fonte_corpo or ctx.fonte, 40), fill=(210, 210, 220, int(255 * a)), anchor="mm")
        yield im


def _rotulos_mapa(dados: str) -> tuple[str, str, str]:
    partes = [p.strip() for p in dados.split("|")]
    lugar = re.sub(r"@.*$", "", partes[0]).strip() if partes else ""
    extra = partes[1] if len(partes) > 1 else ""
    pedacos = [p.strip() for p in lugar.split(",") if p.strip()]
    l1 = (pedacos[0] if pedacos else lugar).upper()
    resto = pedacos[1] if len(pedacos) > 1 else ""
    resto = UF_NOME.get(resto.upper(), resto)
    l2 = " · ".join(x for x in (resto, extra) if x)
    return lugar, l1, l2


def quadros_mapa(dados: str, n: int, ctx: Ctx) -> Iterator[Image.Image]:
    lugares, extra = _lugares_mapa(dados)
    if len(lugares) >= 2:                       # rota: sempre no mapa-múndi
        pontos = [geocodificar(lg, ctx) for lg in lugares]
        for lg, pt in zip(lugares, pontos):
            if pt is None:
                ctx.avisos.append(f"mapa: não achei '{lg}' no mapa")
        yield from quadros_mapa_mundo(lugares, pontos, extra, n, ctx)
        return
    lugar, l1, l2 = _rotulos_mapa(dados)
    ponto = geocodificar(dados.split("|")[0], ctx) if lugar else None
    partes = [x.strip() for x in dados.split("|")[0].split(",") if x.strip()]
    if ponto is None and len(partes) >= 2:
        # 3.3 (item 43): não achou o lugar exato: tenta a cidade/o país (o pino fica na região, com o nome certo)
        ponto = geocodificar(", ".join(partes[1:]), ctx) or geocodificar(partes[-1], ctx)
    if ponto is None and len(partes) >= 2 and not e_do_brasil(partes[-1]):
        # 3.3: lugar de outro país que não deu para achar: nunca o mapa do Brasil (vai o mapa-múndi, sem pino)
        ctx.avisos.append(f"mapa: não achei '{lugar}' no mapa; mostrei o mapa-múndi com o nome")
        yield from quadros_mapa_mundo([lugar], [None], extra, n, ctx)
        return
    aneis = malha_brasil(ctx)
    if ponto is not None:
        dentro_br = any(_ponto_no_poligono(ponto[1], ponto[0], a) for a in aneis) if aneis else \
            (-34.0 < ponto[0] < 5.5 and -74.5 < ponto[1] < -34.5)
        if not dentro_br:                       # 1.8: fora do Brasil vai para o mapa-múndi
            yield from quadros_mapa_mundo([lugar], [ponto], extra, n, ctx)
            return
    if ponto is None:
        ctx.avisos.append(f"mapa: não achei '{lugar}' no mapa; mostrei só o nome")
    if not aneis:
        ctx.avisos.append("mapa: não consegui baixar o mapa do IBGE; usei um fundo quadriculado")
    fps = ctx.fps
    dur = n / fps
    # ----- mapa estático em alta (desenhado 1 vez)
    lons = [p[0] for a in aneis for p in a] or [-74.0, -34.8]
    lats = [p[1] for a in aneis for p in a] or [-33.8, 5.3]
    lon_min, lon_max, lat_min, lat_max = min(lons), max(lons), min(lats), max(lats)
    if ponto is not None and not (lat_min - 8 < ponto[0] < lat_max + 8 and lon_min - 8 < ponto[1] < lon_max + 8):
        ctx.avisos.append(f"mapa: '{lugar}' fica fora do Brasil; o mapa mostra só o Brasil")
        ponto = None
    k = math.cos(math.radians((lat_min + lat_max) / 2))
    PX, SS, MARG = 52.0, 2, 120
    mw = int((lon_max - lon_min) * k * PX + 2 * MARG)
    mh = int((lat_max - lat_min) * PX + 2 * MARG)

    def proj(lon: float, lat: float, s: float = 1.0) -> tuple[float, float]:
        return ((lon - lon_min) * k * PX + MARG) * s, ((lat_max - lat) * PX + MARG) * s

    est = Image.new("RGB", (mw * SS, mh * SS), FUNDO_COR)
    d = ImageDraw.Draw(est)
    grade = (22, 22, 30)
    for lo in range(int(lon_min) - 10, int(lon_max) + 10, 5):
        x = proj(lo, 0, SS)[0]
        d.line([(x, 0), (x, mh * SS)], fill=grade, width=SS)
    for la in range(int(lat_min) - 10, int(lat_max) + 10, 5):
        y = proj(0, la, SS)[1]
        d.line([(0, y), (mw * SS, y)], fill=grade, width=SS)
    destaque_anel = None
    if ponto is not None:
        for anel in aneis:
            if _ponto_no_poligono(ponto[1], ponto[0], anel):
                destaque_anel = anel
                break
    ordem = [a for a in aneis if a is not destaque_anel] + ([destaque_anel] if destaque_anel is not None else [])
    for anel in ordem:                                   # o estado do pino é desenhado por último (por cima)
        pts = [proj(p[0], p[1], SS) for p in anel]
        cheio = (70, 16, 22) if anel is destaque_anel else (32, 32, 42)
        borda = ctx.acento if anel is destaque_anel else (84, 84, 104)
        d.polygon(pts, fill=cheio, outline=borda)
        d.line(pts + [pts[0]], fill=borda, width=3 * SS if anel is destaque_anel else 2 * SS)
    estatico = est.resize((mw, mh), Image.LANCZOS)
    # ----- câmera
    cx_tela, cy_ini, cy_fim = W / 2, H * 0.37, H * 0.40
    s_full = min((W - 100) / mw, (H * 0.55) / mh)
    alvo = proj(ponto[1], ponto[0]) if ponto is not None else (mw / 2, mh / 2)
    s_zoom = min(s_full * 3.2, 1.7) if ponto is not None else s_full * 1.08
    f1 = fonte(ctx.fonte, 58)
    f2 = fonte(ctx.fonte_corpo or ctx.fonte, 38)
    t_zoom0, t_zoom1 = _t_mapa(dur)
    for i in range(n):
        t = i / fps
        e = ease_in_out_cubic((t - t_zoom0) / (t_zoom1 - t_zoom0))
        s = math.exp(math.log(s_full) + (math.log(s_zoom) - math.log(s_full)) * e)
        if t > t_zoom1:
            s *= 1 + 0.035 * (t - t_zoom1) / max(0.1, dur - t_zoom1)
        wx = mw / 2 + (alvo[0] - mw / 2) * e
        wy = mh / 2 + (alvo[1] - mh / 2) * e
        sy = cy_ini + (cy_fim - cy_ini) * e
        dados_af = (1 / s, 0, wx - cx_tela / s, 0, 1 / s, wy - sy / s)
        im = estatico.transform((W, H), Image.AFFINE, dados_af, resample=Image.BILINEAR, fillcolor=FUNDO_COR)
        dd = ImageDraw.Draw(im, "RGBA")
        if ponto is not None:
            px = (alvo[0] - wx) * s + cx_tela
            py = (alvo[1] - wy) * s + sy
            for atraso in (0.0, 0.55):
                fase = ((t - t_zoom1 * 0.6 - atraso) % 1.1) / 1.1 if t > t_zoom1 * 0.6 + atraso else None
                if fase is not None:
                    ra = 16 + 70 * fase
                    dd.ellipse([px - ra, py - ra, px + ra, py + ra], outline=ctx.acento + (int(230 * (1 - fase)),),
                               width=5)
            rp = 15 * ease_out_back((t - 0.15) / 0.35)
            dd.ellipse([px - rp - 5, py - rp - 5, px + rp + 5, py + rp + 5], fill=(255, 255, 255, 255))
            dd.ellipse([px - rp, py - rp, px + rp, py + rp], fill=ctx.acento + (255,))
            a = lim((t - t_zoom1 + 0.25) / 0.45)
            if a > 0:
                fa, fb = f1, f2
                lw = max(dd.textlength(l1, font=fa), dd.textlength(l2, font=fb) if l2 else 0) + 60
                while lw > W - 80 and fa.size > 30:          # rótulo comprido: diminui a letra
                    fa, fb = fonte(ctx.fonte, fa.size - 4), fonte(ctx.fonte_corpo or ctx.fonte, fb.size - 3)
                    lw = max(dd.textlength(l1, font=fa), dd.textlength(l2, font=fb) if l2 else 0) + 60
                f1, f2 = fa, fb
                lh = 86 + (50 if l2 else 0)
                desl = 48 + 30 * (1 - ease_out_cubic(a))
                cabe_dir = px + desl + lw <= W - 30
                cabe_esq = px - desl - lw >= 30
                dir_ = 1 if (cabe_dir or not cabe_esq) and (cabe_dir or px < W / 2) else -1
                x0 = px + desl if dir_ > 0 else px - desl - lw
                x0 = max(30, min(x0, W - 30 - lw))
                y0b = py - lh / 2
                if x0 < px < x0 + lw:                        # não coube ao lado do pino: vai para baixo dele
                    y0b = py + 60
                dd.rounded_rectangle([x0, y0b, x0 + lw, y0b + lh], radius=14, fill=(10, 10, 14, int(225 * a)))
                dd.rectangle([x0, y0b + 10, x0 + 8, y0b + lh - 10], fill=ctx.acento + (int(255 * a),))
                dd.text((x0 + 30, y0b + 18), l1, font=f1, fill=(255, 255, 255, int(255 * a)), anchor="la")
                if l2:
                    dd.text((x0 + 30, y0b + 18 + 66), l2, font=f2, fill=(200, 200, 210, int(255 * a)), anchor="la")
        else:
            a = lim((t - 0.4) / 0.5)
            # 3.3 (item 43): o nome cabe na tela (antes, nome comprido saía cortado nas bordas)
            f_nome, linhas_nome = caber(l1 or "?", ctx.fonte, W - 140, 2, 96, 44)
            alt_l = int(f_nome.size * 1.12)
            y_l = H * 0.40 - alt_l * (len(linhas_nome) - 1) / 2
            for i_l, li in enumerate(linhas_nome):
                dd.text((W / 2, y_l + i_l * alt_l), li, font=f_nome, fill=(255, 255, 255, int(255 * a)),
                        anchor="mm", stroke_width=6, stroke_fill=(0, 0, 0, int(255 * a)))
            if l2:
                dd.text((W / 2, y_l + (len(linhas_nome) - 1) * alt_l + 90), l2, font=f2,
                        fill=(210, 210, 220, int(255 * a)), anchor="mm")
        yield im
