#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
==================================================================
  FÁBRICA DARK — o começo dos vídeos de Curiosidades (2.2)

  O estilo dos reels que prendem nos 3 primeiros segundos:
    - cortes rápidos com zoom no gancho, no ritmo das palavras (a cada ~1 s);
    - a PALAVRA-CHAVE do gancho (*entre asteriscos*) vira uma CARTELA na tela toda: o fundo da própria cena
      desfocado e tingido, linhas de velocidade, partículas voando na direção da câmera, a palavra gigante em
      3D batendo na tela (com tremida) e, quando a palavra tem desenho (dinheiro, foguete, lua...), ele entra
      girando como uma moeda;
    - um "whoosh" na entrada da cartela e um impacto quando a palavra bate.
  Config: seção [abertura]. Só nos vídeos de Curiosidades (os do E se...? já são animados).
==================================================================
"""
from __future__ import annotations

import math
import random
import re
import unicodedata
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any, Iterator

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont
import fabrica_texto as FTX  # noqa: F401  (3.3: texto seguro e centralizado no Pillow)

W, H = 1080, 1920
TINTA = (20, 10, 26)
INICIO_MIN = 0.45          # a cartela nunca é a primeira coisa: a imagem do gancho aparece antes
INICIO_MAX = 7.0           # e só vale para o começo do vídeo
DUR_MIN, DUR_MAX = 0.62, 1.25


@dataclass
class Cartela:
    cena: int              # índice da cena (0 = a primeira)
    ini: float             # segundo do vídeo em que a cartela entra
    fim: float
    palavra: str           # como aparece (maiúsculas, sem asteriscos)
    icone: str = ""        # desenho do fabrica_cenas ("" = sem desenho)


def _sa(s: str) -> str:
    return "".join(ch for ch in unicodedata.normalize("NFD", s or "") if unicodedata.category(ch) != "Mn").lower()


def _limpa(p: str) -> str:
    return p.replace("*", "").strip().strip("\"'“”‘’()«»[]").strip()


def grupos_chave(palavras: list) -> list[tuple[float, float, str]]:
    """As palavras-chave (*entre asteriscos*) de uma cena: [(início, fim, texto)] em tempo do vídeo."""
    out: list[tuple[float, float, str]] = []
    atual: list = []
    for a, b, orig in palavras:
        o = str(orig).strip()
        abre = o.lstrip("\"'“‘(«¿¡").startswith("*")
        fecha = o.rstrip("\"'”’)».,;:!?…").endswith("*")
        if abre or atual:
            atual.append((a, b, o))
        if atual and fecha:
            texto = " ".join(_limpa(x[2]) for x in atual)
            texto = re.sub(r"[.,;:!?…]+$", "", texto).strip()
            if texto:
                out.append((atual[0][0], atual[-1][1], texto))
            atual = []
    return out


DINHEIRO = re.compile(r"(r\$|us\$|€|£|\bdolar|\breais\b|\bbilh|\bmilh|\bfortuna|\bdinheiro|\bdivida|\blucro)")


def icone_da_palavra(palavra: str, frase: str = "") -> str:
    """O desenho que combina com a palavra-chave (só a palavra; dinheiro também pela frase)."""
    try:
        import fabrica_cenas as FC
        achados = FC._achar(palavra, FC._T_ICONES)
        if achados:
            return achados[0][1]
    except Exception:  # noqa: BLE001
        pass
    if DINHEIRO.search(_sa(palavra)) or (re.search(r"\d", palavra) and DINHEIRO.search(_sa(frase))):
        return "dinheiro"
    return ""


def escolher(cenas: list, cfg: Any) -> Cartela | None:
    """A cartela do gancho: a 1ª palavra-chave das cenas 1 e 2 entre 0,45 s e 7 s (cena com foto ou vídeo)."""
    if not cfg.b("abertura", "cartela", True):
        return None
    for i, c in enumerate(cenas[:2]):
        if getattr(c, "tipo_midia", "") not in ("img", "vid") or not c.palavras:
            continue
        fim_cena = c.inicio + c.duracao
        for a, b, texto in grupos_chave(c.palavras):
            if a < INICIO_MIN:
                continue
            if a > INICIO_MAX:
                return None
            ini = max(c.inicio + 0.25, a - 0.05)
            fim = min(max(b + 0.32, ini + 0.8), ini + DUR_MAX, fim_cena - 0.02)
            if fim - ini < DUR_MIN or len(texto) > 26:
                continue
            ic = icone_da_palavra(texto, c.texto) if cfg.b("abertura", "desenho_na_cartela", True) else ""
            return Cartela(i, ini, fim, texto.upper(), ic)
    return None


# ====================================================================== desenho
def _ease(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return 1 - (1 - x) ** 3


def _ease_back(x: float, s: float = 1.9) -> float:
    x = max(0.0, min(1.0, x)) - 1
    return x * x * ((s + 1) * x + s) + 1


def _mix(a: tuple, b: tuple, k: float) -> tuple:
    k = max(0.0, min(1.0, k))
    return tuple(int(a[i] + (b[i] - a[i]) * k) for i in range(3))


@lru_cache(maxsize=8)
def _fonte(caminho: str, tam: int) -> Any:
    try:
        return ImageFont.truetype(caminho, tam)
    except Exception:  # noqa: BLE001
        try:
            return ImageFont.load_default(size=tam)
        except Exception:  # noqa: BLE001
            return ImageFont.load_default()


def _linhas(palavra: str) -> list[str]:
    ps = palavra.split()
    if len(palavra) <= 13 or len(ps) == 1:
        return [palavra]
    melhor, dif = [palavra], 10 ** 9
    for i in range(1, len(ps)):
        a, b = " ".join(ps[:i]), " ".join(ps[i:])
        if abs(len(a) - len(b)) < dif:
            melhor, dif = [a, b], abs(len(a) - len(b))
    return melhor


def texto_3d(palavra: str, fonte_path: str, cor: tuple, lado: tuple, larg_max: int = 940) -> Image.Image:
    """A palavra em 3D: bloco de extrusão na diagonal, contorno grosso, face em degradê e inclinada (itálico)."""
    linhas = _linhas(palavra)
    tam = 230
    while tam > 60:
        f = _fonte(fonte_path, tam)
        larg = max(f.getbbox(li, stroke_width=0)[2] - f.getbbox(li, stroke_width=0)[0] for li in linhas)
        if larg * 1.12 <= larg_max:
            break
        tam -= 6
    f = _fonte(fonte_path, tam)
    esp = int(tam * 0.98)
    caixas = [f.getbbox(li) for li in linhas]
    larg = max(b[2] - b[0] for b in caixas)
    prof = max(8, tam // 13)                        # profundidade da extrusão
    borda = max(8, tam // 18)
    pad = borda * 2 + prof * 2 + 40
    Wt, Ht = larg + pad * 2 + int(tam * 0.3), esp * len(linhas) + pad * 2
    mask = Image.new("L", (Wt, Ht), 0)
    md = ImageDraw.Draw(mask)
    for i, li in enumerate(linhas):
        b = caixas[i]
        x = (Wt - (b[2] - b[0])) / 2 - b[0]
        y = pad + i * esp - b[1] * 0.2
        md.text((x, y), li, font=f, fill=255)
    contorno = mask.filter(ImageFilter.MaxFilter(borda * 2 + 1))
    im = Image.new("RGBA", (Wt, Ht), (0, 0, 0, 0))
    escuro = _mix(lado, (0, 0, 0), 0.35)
    for k in range(prof, 0, -1):                   # o bloco 3D (de trás para a frente)
        cam = Image.new("RGBA", (Wt, Ht), _mix(escuro, lado, 1 - k / prof) + (255,))
        im.paste(cam, (int(k * 0.9), int(k * 1.25)), contorno)
    im.paste(Image.new("RGBA", (Wt, Ht), TINTA + (255,)), (0, 0), contorno)
    # a face: degradê de cima (claro) para baixo (cor)
    topo, base = _mix(cor, (255, 255, 255), 0.55), cor
    grad = Image.linear_gradient("L").resize((Wt, Ht))
    face = Image.composite(Image.new("RGBA", (Wt, Ht), base + (255,)), Image.new("RGBA", (Wt, Ht), topo + (255,)), grad)
    im.paste(face, (0, 0), mask)
    # brilho fino em cima das letras
    brilho = ImageChops.subtract(mask, mask.transform(mask.size, Image.AFFINE, (1, 0, 0, 0, 1, -max(3, tam // 26))))
    im.paste(Image.new("RGBA", (Wt, Ht), (255, 255, 255, 150)), (0, 0), brilho.point(lambda v: int(v * 0.6)))
    k = 0.2                                         # inclinação (itálico)
    im = im.transform((Wt + int(Ht * k), Ht), Image.AFFINE, (1, k, -Ht * k, 0, 1, 0), resample=Image.BICUBIC)
    return im.crop(im.getbbox() or (0, 0, Wt, Ht))


def _brilho_redondo(r: int, cor: tuple) -> Image.Image:
    g = Image.new("L", (r * 2, r * 2), 0)
    ImageDraw.Draw(g).ellipse([r * 0.62, r * 0.62, r * 1.38, r * 1.38], fill=255)
    g = g.filter(ImageFilter.GaussianBlur(r * 0.2))
    im = Image.new("RGBA", g.size, cor + (0,))
    im.putalpha(g)
    return im


def _estrelinha(d: ImageDraw.ImageDraw, x: float, y: float, r: float, cor: tuple) -> None:
    pts = []
    for i in range(8):
        a = i * math.pi / 4
        rr = r if i % 2 == 0 else r * 0.32
        pts.append((x + rr * math.cos(a), y + rr * math.sin(a)))
    d.polygon(pts, fill=cor)


def quadros(n: int, fps: int, fundo: Image.Image, cart: Cartela, acento: tuple, destaque: tuple,
            fonte_path: str, semente: int = 1) -> Iterator[Image.Image]:
    """Os quadros da cartela (RGB 1080x1920)."""
    rnd = random.Random(semente * 31 + 7)
    dur = n / fps
    # fundo: a própria cena, maior, desfocada, escura e tingida com a cor do canal
    f = fundo.convert("RGB")
    esc = max(W * 1.3 / f.width, H * 1.3 / f.height)
    f = f.resize((int(f.width * esc), int(f.height * esc)), Image.BILINEAR)
    f = f.crop(((f.width - int(W * 1.3)) // 2, (f.height - int(H * 1.3)) // 2,
                (f.width - int(W * 1.3)) // 2 + int(W * 1.3), (f.height - int(H * 1.3)) // 2 + int(H * 1.3)))
    f = f.filter(ImageFilter.GaussianBlur(26))
    tinta = Image.new("RGB", f.size, _mix(acento, (0, 0, 0), 0.3))
    f = Image.blend(f.point(lambda v: int(v * 0.75)), tinta, 0.48)
    vinheta = Image.radial_gradient("L").resize(f.size).point(lambda v: int(min(235, max(0, v - 40) * 1.4)))
    f = Image.composite(Image.new("RGB", f.size, (6, 3, 10)), f, vinheta)
    texto = texto_3d(cart.palavra, fonte_path, destaque, acento)
    ic_img = None
    if cart.icone:
        try:
            import fabrica_cenas as FC
            ic_img = [FC.icone(cart.icone, 470, fase) for fase in range(0, FC.FASES, 2)]
            mini = FC.icone(cart.icone, 120, 0)
        except Exception:  # noqa: BLE001
            ic_img, mini = None, None
    else:
        mini = None
    luz = _brilho_redondo(700, _mix(acento, (255, 255, 255), 0.3))
    cx, cy_ic = W / 2, 720
    cy_txt = 1060 if ic_img else 900
    # partículas voando para a câmera
    parts = [(rnd.uniform(0, 2 * math.pi), rnd.uniform(0.55, 1.25), rnd.uniform(0, 1), rnd.uniform(-3, 3),
              rnd.random() < 0.5) for _ in range(34)]
    linhas = [(rnd.uniform(0, 2 * math.pi), rnd.uniform(0, 1), rnd.uniform(0.6, 1.4)) for _ in range(56)]
    for i in range(n):
        t = i / fps
        # câmera: entra de longe (zoom) e continua aproximando devagar
        z = 1.0 + 0.16 * (1 - _ease(t / 0.32)) + 0.035 * t
        cw, ch = int(W * 1.3 / (1.3 * z) * 1.0), int(H * 1.3 / (1.3 * z))
        ox, oy = (f.width - cw) // 2, (f.height - ch) // 2
        fr = f.crop((ox, oy, ox + cw, oy + ch)).resize((W, H), Image.BILINEAR).convert("RGBA")
        cam = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(cam)
        # linhas de velocidade
        for ang, fase, v in linhas:
            r0 = 140 + ((fase + t * 0.9 * v) % 1.0) * 1200
            L = 60 + r0 * 0.35
            a = int(70 * min(1.0, t / 0.12) * min(1.0, (r0 - 140) / 200))
            c_, s_ = math.cos(ang), math.sin(ang)
            d.line([(cx + c_ * r0, H / 2 + s_ * r0), (cx + c_ * (r0 + L), H / 2 + s_ * (r0 + L))],
                   fill=(255, 255, 255, a), width=3)
        fr = Image.alpha_composite(fr, cam)
        # luz atrás do desenho/palavra (pulsando)
        pul = 0.85 + 0.15 * math.sin(t * 9)
        lz = luz.resize((int(1400 * pul), int(1400 * pul)))
        fr.alpha_composite(lz, (int(cx - lz.width / 2), int((cy_ic if ic_img else cy_txt) - lz.height / 2)))
        # partículas
        cam = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(cam)
        for ang, vel, fase, giro, usa_ic in parts:
            u = (fase + t * 0.75 * vel) % 1.0
            dist = 60 + (u ** 1.7) * 1250
            x, y = cx + math.cos(ang) * dist, H / 2 + math.sin(ang) * dist * 1.25
            tam = 10 + u * 46
            al = int(235 * min(1.0, u * 5) * min(1.0, t / 0.1))
            if mini is not None and usa_ic:
                m = mini.resize((max(8, int(tam * 2.1)), max(8, int(tam * 2.1)))).rotate(giro * 40 * t + ang * 57,
                                                                                         expand=True)
                if al < 235:
                    m.putalpha(m.getchannel("A").point(lambda v, al=al: v * al // 255))
                cam.alpha_composite(m, (int(x - m.width / 2), int(y - m.height / 2)))
            else:
                x0 = cx + math.cos(ang) * (dist - 40 - u * 60)
                y0 = H / 2 + math.sin(ang) * (dist - 40 - u * 60) * 1.25
                d.line([(x0, y0), (x, y)], fill=destaque + (al // 3,), width=max(2, int(tam / 7)))
                _estrelinha(d, x, y, tam * 0.5, destaque + (al,))
        fr = Image.alpha_composite(fr, cam)
        # o desenho entrando como uma moeda
        if ic_img:
            p = _ease_back(t / 0.42)
            phi = (1 - _ease(t / 0.5)) * 3 * math.pi
            sx = max(0.08, abs(math.cos(phi)))
            e = 0.25 + 0.75 * p + 0.03 * math.sin(t * 6)
            base_ic = ic_img[int(t * 14) % len(ic_img)]
            w_i, h_i = max(4, int(470 * e * sx)), max(4, int(470 * e))
            im_i = base_ic.resize((w_i, h_i), Image.BILINEAR)
            fr.alpha_composite(im_i, (int(cx - w_i / 2), int(cy_ic - h_i / 2 + 8 * math.sin(t * 5))))
        # a palavra batendo na tela
        t0 = 0.05 if not ic_img else 0.14
        p = (t - t0) / 0.15
        if p > 0:
            if p <= 1:
                s = 2.3 - 1.36 * _ease(p)
            else:
                s = 0.94 + 0.06 * _ease((t - t0 - 0.15) / 0.08) + 0.045 * max(0.0, t - t0 - 0.23)
            rot = -8 * (1 - _ease(p))
            tx = texto.resize((max(4, int(texto.width * s)), max(4, int(texto.height * s))), Image.BILINEAR)
            if abs(rot) > 0.2:
                tx = tx.rotate(rot, resample=Image.BILINEAR, expand=True)
            al = min(1.0, p * 3)
            if al < 1:
                tx.putalpha(tx.getchannel("A").point(lambda v, al=al: int(v * al)))
            fr.alpha_composite(tx, (int(cx - tx.width / 2), int(cy_txt - tx.height / 2)))
        # tremida quando a palavra bate
        tb = t - (t0 + 0.15)
        if 0 <= tb < 0.32:
            amp = 16 * math.exp(-tb * 11)
            dx, dy = int(amp * math.sin(tb * 75)), int(amp * 0.7 * math.cos(tb * 61))
            fr = ImageChops.offset(fr, dx, dy)
        out = fr.convert("RGB")
        if t < 0.1:                                 # o flash do corte
            out = Image.blend(out, Image.new("RGB", (W, H), (255, 255, 255)), 0.55 * (1 - t / 0.1))
        if t > dur - 0.1:                           # sai aproximando (emenda com o soco da próxima tomada)
            k = (t - (dur - 0.1)) / 0.1
            zz = 1 + 0.12 * k
            out = out.resize((int(W * zz), int(H * zz)), Image.BILINEAR)
            out = out.crop(((out.width - W) // 2, (out.height - H) // 2, (out.width - W) // 2 + W,
                            (out.height - H) // 2 + H))
        yield out


def sfx(cart: Cartela, inicio_cena: float) -> list[tuple[str, float, None, float]]:
    """Whoosh antes da cartela e o impacto quando a palavra bate (segundos contados do começo da cena)."""
    t = cart.ini - inicio_cena
    bate = t + (0.14 if cart.icone else 0.05) + 0.15
    return [("transicao", t - 0.26, None, 1.0), ("impacto", bate - 0.02, None, 0.85)]


def pulsos_do_gancho(c: Any, fps: int, cada: int = 3) -> list[int]:
    """Socos de zoom a cada `cada` palavras no gancho (o ritmo de corte dos reels), em quadros da cena."""
    out = []
    for i, (a, _b, _w) in enumerate(c.palavras):
        if i and i % cada == 0:
            out.append(int(round((a - c.inicio) * fps)))
    return out


def folha(destino: Path, fundo: Image.Image, fonte_path: str, exemplos: list[tuple[str, str]],
          acento: tuple = (229, 56, 59), destaque: tuple = (255, 214, 10)) -> Path:
    """Uma folha para conferir as cartelas (um quadro de cada, depois da batida)."""
    ims = []
    for palavra, ic in exemplos:
        cart = Cartela(0, 0.0, 1.0, palavra, ic)
        for k, q in enumerate(quadros(30, 30, fundo, cart, acento, destaque, fonte_path)):
            if k == 16:                                 # um quadro logo depois da batida (para antes de gerar o resto)
                ims.append(q.resize((360, 640)))
                break
    out = Image.new("RGB", (360 * len(ims), 640))
    for i, im in enumerate(ims):
        out.paste(im, (i * 360, 0))
    out.save(destino)
    return destino
