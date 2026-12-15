#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
==================================================================
  FÁBRICA DARK — letreiros no estilo do desenho (2.2)

  O mesmo traço dos vídeos animados (contorno grosso escuro, bloco 3D colorido, brilho em cima) para:
    - o título que aparece no começo dos vídeos do E se...?, com os apresentadores embaixo
      (a carinha de cada um + o nome na cor dele);
    - as thumbs e a capa desses vídeos (estilo "desenho" da aba Thumbs).
==================================================================
"""
from __future__ import annotations

import math
from functools import lru_cache
from typing import Any, Sequence

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont
import fabrica_texto as FTX  # noqa: F401  (3.3: texto seguro e centralizado no Pillow)

TINTA = (24, 14, 34)
LADO = (96, 52, 176)            # o bloco 3D (roxo do E se...?)
BRANCO = (255, 255, 255)


@lru_cache(maxsize=32)
def _fonte(caminho: str, tam: int) -> Any:
    try:
        return ImageFont.truetype(caminho, tam) if caminho else ImageFont.load_default(size=tam)
    except Exception:  # noqa: BLE001
        try:
            return ImageFont.load_default(size=tam)
        except Exception:  # noqa: BLE001
            return ImageFont.load_default()


def _mix(a: tuple, b: tuple, k: float) -> tuple:
    k = max(0.0, min(1.0, k))
    return tuple(int(a[i] + (b[i] - a[i]) * k) for i in range(3))


Linhas = list[list[tuple[str, bool]]]           # [[(palavra, destacada), ...], ...]


def quebrar(texto: str, fonte: str, larg_max: float, tam_max: int = 150, tam_min: int = 48, max_linhas: int = 3,
            ultima_destacada: bool = True) -> tuple[Linhas, int]:
    """Quebra o texto no maior tamanho que cabe. Palavras *entre asteriscos* ficam destacadas; sem asteriscos,
    a última linha fica destacada (como nas capas)."""
    marcadas = [(w.strip("*"), w.startswith("*") or w.endswith("*")) for w in texto.split()]
    tem_marca = any(m for _w, m in marcadas)
    melhor: tuple[Linhas, int] = ([[(w, m) for w, m in marcadas]], tam_min)
    for tam in range(tam_max, tam_min - 1, -4):
        f = _fonte(fonte, tam)
        esp = f.getlength(" ")
        linhas: Linhas = [[]]
        larg = 0.0
        for w, m in marcadas:
            lw = f.getlength(w)
            if linhas[-1] and larg + esp + lw > larg_max:
                linhas.append([])
                larg = 0.0
            larg += (esp if linhas[-1] else 0) + lw
            linhas[-1].append((w, m))
        if len(linhas) <= max_linhas and all(f.getlength(" ".join(w for w, _m in ln)) <= larg_max for ln in linhas):
            melhor = (linhas, tam)
            break
    linhas, tam = melhor
    if not tem_marca and ultima_destacada and len(linhas) > 1:
        linhas = linhas[:-1] + [[(w, True) for w, _m in linhas[-1]]]
    return linhas, tam


def letreiro(linhas: Linhas, fonte: str, tam: int, destaque: tuple = (255, 214, 10), lado: tuple = LADO,
             inclina: float = -3.0, entrelinha: float = 1.02, branco: tuple = BRANCO) -> Image.Image:
    """O texto no estilo do desenho (RGBA): face clara em degradê, contorno grosso, bloco 3D e sombra."""
    f = _fonte(fonte, tam)
    esp = f.getlength(" ")
    alt_l = tam * entrelinha
    borda = max(5, tam // 12)
    prof = max(6, tam // 11)
    largs = [sum(f.getlength(w) for w, _m in ln) + esp * (len(ln) - 1) for ln in linhas]
    pad = borda + prof + 24
    Wt = int(max(largs or [10]) + pad * 2)
    Ht = int(alt_l * len(linhas) + tam * 0.3 + pad * 2)
    mask = Image.new("L", (Wt, Ht), 0)
    contorno = Image.new("L", (Wt, Ht), 0)
    cores = Image.new("RGB", (Wt, Ht), branco)
    dm, dc, dk = ImageDraw.Draw(mask), ImageDraw.Draw(contorno), ImageDraw.Draw(cores)
    for i, ln in enumerate(linhas):
        x = (Wt - largs[i]) / 2
        y = pad + i * alt_l
        for w, marcada in ln:
            dm.text((x, y), w, font=f, fill=255)
            dc.text((x, y), w, font=f, fill=255, stroke_width=borda, stroke_fill=255)
            dk.text((x, y), w, font=f, fill=destaque if marcada else branco, stroke_width=2,
                    stroke_fill=destaque if marcada else branco)
            x += f.getlength(w) + esp
    im = Image.new("RGBA", (Wt, Ht), (0, 0, 0, 0))
    # sombra macia embaixo
    sombra = contorno.filter(ImageFilter.GaussianBlur(max(4, tam // 14)))
    im.paste(Image.new("RGBA", (Wt, Ht), (0, 0, 0, 255)), (int(prof * 0.6), int(prof * 1.8)),
             sombra.point(lambda v: v * 120 // 255))
    escuro = _mix(lado, (0, 0, 0), 0.4)
    for k in range(prof, 0, -1):                     # o bloco 3D (de trás para a frente)
        im.paste(Image.new("RGBA", (Wt, Ht), _mix(escuro, lado, 1 - k / prof) + (255,)), (int(k * 0.55), int(k * 1.0)),
                 contorno)
    im.paste(Image.new("RGBA", (Wt, Ht), TINTA + (255,)), (0, 0), contorno)
    # a face: a cor de cada palavra, mais clara em cima de cada linha
    luz = Image.new("L", (Wt, Ht), 0)
    dl = ImageDraw.Draw(luz)
    for i in range(len(linhas)):
        y = pad + i * alt_l
        for k in range(int(tam * 0.55)):
            dl.line([(0, y + k), (Wt, y + k)], fill=int(120 * (1 - k / (tam * 0.55))))
    face = Image.composite(Image.new("RGB", (Wt, Ht), (255, 255, 255)), cores, luz)
    im.paste(face.convert("RGBA"), (0, 0), mask)
    # brilho fino na borda de cima das letras
    brilho = ImageChops.subtract(mask, ImageChops.offset(mask, 0, max(2, tam // 30)))
    im.paste(Image.new("RGBA", (Wt, Ht), (255, 255, 255, 255)), (0, 0), brilho.point(lambda v: v * 150 // 255))
    if abs(inclina) > 0.1:
        im = im.rotate(inclina, resample=Image.BICUBIC, expand=True)
    return im.crop(im.getbbox() or (0, 0, im.width, im.height))


def _pilula(texto: str, fonte: str, tam: int, cor: tuple) -> Image.Image:
    f = _fonte(fonte, tam)
    tw = f.getlength(texto)
    h = int(tam * 1.5)
    w = int(tw + h * 0.9)
    b = max(4, tam // 9)
    im = Image.new("RGBA", (w + b * 2 + 6, h + b * 2 + 8), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([b + 3, b + 8, w + b + 3, h + b + 8], radius=h // 2, fill=(0, 0, 0, 110))
    d.rounded_rectangle([0, 0, w + b * 2, h + b * 2], radius=h // 2 + b, fill=TINTA)
    d.rounded_rectangle([b, b, w + b, h + b], radius=h // 2, fill=cor)
    d.rounded_rectangle([b + h * 0.25, b + 5, w + b - h * 0.25, b + h * 0.34], radius=h // 6,
                        fill=_mix(cor, (255, 255, 255), 0.45))
    sw = max(2, tam // 12)                                     # 3.3: no meio da pílula pela tinta
    d.text(FTX.origem_centrada(texto, f, b + w / 2, b + h / 2, sw), texto, font=f, fill=(255, 255, 255), anchor="la",
           stroke_width=sw, stroke_fill=TINTA)
    return im


def _carinha(letra: str, alt: int) -> Image.Image | None:
    try:
        import fabrica_elenco as FE
        sp = FE.sprite(letra, "feliz")
        sp = sp.crop(sp.getbbox() or (0, 0, sp.width, sp.height))
        k = alt / sp.height
        return sp.resize((max(1, int(sp.width * k)), alt), Image.LANCZOS)
    except Exception:  # noqa: BLE001
        return None


def apresentadores(dupla: Sequence[str], fonte: str, alt: int = 150, tam: int = 40) -> Image.Image:
    """"COM [Pedron] E [Elinton]": a carinha de cada um e o nome na cor dele."""
    import fabrica_elenco as FE
    pecas: list[Image.Image] = []
    rotulo = letreiro([[("COM", False)]], fonte, int(tam * 0.9), inclina=0, lado=(60, 40, 90))
    pecas.append(rotulo)
    for i, q in enumerate(dupla):
        if i and i == len(dupla) - 1:                         # 3.3: no trio, "COM [P] [E] E [N]"
            pecas.append(letreiro([[("E", False)]], fonte, int(tam * 0.9), inclina=0, lado=(60, 40, 90)))
        car = _carinha(q, alt)
        pil = _pilula(FE.NOME.get(q, q).upper(), fonte, tam, FE.COR.get(q, (200, 200, 200)))
        bloco = Image.new("RGBA", ((car.width if car else 0) + pil.width - (alt // 6 if car else 0), max(alt, pil.height)),
                          (0, 0, 0, 0))
        x = 0
        if car is not None:
            bloco.alpha_composite(car, (0, (bloco.height - car.height) // 2))
            x = car.width - alt // 6
        bloco.alpha_composite(pil, (x, (bloco.height - pil.height) // 2 + alt // 8))
        pecas.append(bloco)
    vao = int(tam * 0.4)
    larg = sum(p.width for p in pecas) + vao * (len(pecas) - 1)
    alt_t = max(p.height for p in pecas)
    out = Image.new("RGBA", (larg, alt_t), (0, 0, 0, 0))
    x = 0
    for p in pecas:
        out.alpha_composite(p, (x, (alt_t - p.height) // 2))
        x += p.width + vao
    return out


@lru_cache(maxsize=4)
def titulo_e_se(titulo: str, dupla: tuple, fonte: str, destaque: tuple, larg_max: int = 960, alt_max: int = 320
                ) -> tuple[Image.Image, Image.Image]:
    """As duas peças do começo do vídeo: o título e a fileira dos apresentadores."""
    linhas, tam = quebrar((titulo or "").upper(), fonte, larg_max * 0.92, 118, 56, 3)
    t = letreiro(linhas, fonte, tam, destaque)
    k = min(1.0, larg_max / t.width, alt_max / t.height)
    if k < 1:
        t = t.resize((int(t.width * k), int(t.height * k)), Image.LANCZOS)
    a = apresentadores(dupla, fonte, alt=112, tam=34)
    if a.width > larg_max:
        a = a.resize((larg_max, int(a.height * larg_max / a.width)), Image.LANCZOS)
    return t, a


def _ease_back(x: float, s: float = 1.8) -> float:
    x = max(0.0, min(1.0, x)) - 1
    return x * x * ((s + 1) * x + s) + 1


def _ease(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return 1 - (1 - x) ** 3


def compor_titulo(fr: Image.Image, T: float, dur: float, pecas: tuple[Image.Image, Image.Image], y_topo: int = 110
                  ) -> Image.Image:
    """Desenha o título (e os apresentadores) por cima do quadro no segundo T do vídeo."""
    if T >= dur:
        return fr
    tit, apr = pecas
    W = fr.width
    sai = _ease((T - (dur - 0.35)) / 0.35) if T > dur - 0.35 else 0.0
    out = fr.convert("RGBA")
    # o título cai e quica
    e = _ease_back(T / 0.4)
    if e > 0.02:
        s = (0.35 + 0.65 * e) * (1 - 0.12 * sai)
        im = tit.resize((max(1, int(tit.width * s)), max(1, int(tit.height * s))), Image.BILINEAR)
        rot = -4 * (1 - _ease(T / 0.5)) + 1.2 * math.sin(T * 2.2) * (1 - sai)
        if abs(rot) > 0.15:
            im = im.rotate(rot, resample=Image.BILINEAR, expand=True)
        al = min(1.0, T / 0.12) * (1 - sai)
        if al < 0.999:
            im.putalpha(im.getchannel("A").point(lambda v, al=al: int(v * al)))
        cy = y_topo + tit.height / 2 + 6 * math.sin(T * 2.6)
        out.alpha_composite(im, (int(W / 2 - im.width / 2), int(cy - im.height / 2)))
    # os apresentadores sobem logo depois
    k = _ease((T - 0.28) / 0.3)
    if k > 0.02:
        al = k * (1 - sai)
        im = apr.copy()
        if al < 0.999:
            im.putalpha(im.getchannel("A").point(lambda v, al=al: int(v * al)))
        y = y_topo + tit.height + 10 + 40 * (1 - k) - 30 * sai
        out.alpha_composite(im, (int(W / 2 - im.width / 2), int(y)))
    return out.convert("RGB")
