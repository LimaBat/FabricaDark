#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
==================================================================
  FÁBRICA DARK — o laboratório dos vídeos animados (2.2)

  Dois planos acontecem aqui:
    conversa      os dois personagens atrás da bancada, um falando e o outro reagindo; a legenda fica na lousa
    experimento   os dois vão para as pontas e o experimento acontece no meio da bancada
  O fundo (parede, tabela periódica, átomo de neon, lousa, prateleira) e a bancada são imagens prontas
  (bonecos/laboratorio.jpg e bancada.png); aqui se desenha o que se mexe: os elétrons do átomo, as bolhas dos
  frascos e os personagens.
==================================================================
"""
from __future__ import annotations

import json
import math
import random
from functools import lru_cache
from typing import Any, Callable, Iterator

from PIL import Image, ImageDraw, ImageFilter

import fabrica_elenco as FE
import fabrica_texto as FTX  # noqa: F401  (3.3: texto seguro e centralizado no Pillow)

W, H = 1080, 1920
R_PX = {"P": 182, "E": 136, "N": 190}           # o raio de cada um na tela (px)
POS_CONVERSA = (292, 788)                       # centro x de quem fica à esquerda e à direita
POS_EXPERIMENTO = (104, 976)                    # no experimento eles vão para as pontas
POS_TRIO = (186, 540, 894)                      # 3.3 (item 41): os três atrás da bancada (sem encostar um no outro)
ESC_TRIO = 0.8                                  # 3.3: no trio eles ficam um pouco menores


def posicoes_de(dupla: tuple) -> tuple[tuple[float, ...], float]:
    """3.3: (as posições x, a escala) de quem está no laboratório: a dupla de sempre ou o trio."""
    return (POS_TRIO, ESC_TRIO) if len(dupla) >= 3 else (POS_CONVERSA, 1.0)


def olhar_para(lado: int, dupla: tuple, fala: str) -> str:
    """3.3: para onde olha quem não está falando: para o lado de quem fala (no trio, o do meio vira a cabeça)."""
    if fala not in dupla:
        return "c"
    return "d" if dupla.index(fala) > lado else "e"
CENTRO_EXP = 540                                # onde fica o experimento na bancada
Y_LEGENDA_LAB = 730                             # a legenda fica na lousa
Y_LEGENDA_EXPERIMENTO = 640
Y_LEGENDA_ABERTURA = 1440                       # 2.3: na abertura a lousa mostra o título: a legenda vai na bancada


# ---------------------------------------------------------------- o cenário
@lru_cache(maxsize=1)
def info() -> dict:
    return json.loads((FE.PASTA / "laboratorio.json").read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def fundo() -> Image.Image:
    with Image.open(FE.PASTA / "laboratorio.jpg") as im:
        return im.convert("RGB").copy()


@lru_cache(maxsize=1)
def fundo_exp() -> Image.Image:
    """2.2: o fundo dos experimentos, sem o erlenmeyer do meio da prateleira (ele aparecia através do vidro do
    béquer, que fica bem na frente dele)."""
    p = FE.PASTA / "laboratorio_exp.jpg"
    if not p.exists():
        return fundo()
    with Image.open(p) as im:
        return im.convert("RGB").copy()


@lru_cache(maxsize=1)
def bancada() -> Image.Image:
    with Image.open(FE.PASTA / "bancada.png") as im:
        return im.convert("RGBA").copy()


def topo() -> int:
    return int(info()["topo_bancada"])


@lru_cache(maxsize=1)
def bancada_sem_placa() -> Image.Image:
    """2.3: a bancada sem a plaquinha de neon "LAB" (na abertura a legenda fica bem em cima dela): a porta do meio
    é refeita esticando uma coluna dela mesma, ao lado da placa (a porta é igual na horizontal)."""
    b = bancada().copy()
    px, py = info().get("placa", (540, 1452))
    by = int(info()["bancada_y"])
    x0, x1 = int(px) - 124, int(px) + 124
    y0, y1 = int(py) - by - 52, int(py) - by + 56
    coluna = b.crop((x0 - 6, y0, x0 - 5, y1))
    b.paste(coluna.resize((x1 - x0, y1 - y0), Image.NEAREST), (x0, y0))
    return b


def colar_bancada(fr: Image.Image, sem_placa: bool = False) -> None:
    b = bancada_sem_placa() if sem_placa else bancada()
    fr.paste(b, (0, int(info()["bancada_y"])), b)


def vivos(fr: Image.Image, t: float, meio: float = 1.0) -> None:
    """O que se mexe no fundo: os elétrons girando no átomo de neon e as bolhas dos frascos.
    meio: o quanto aparece o erlenmeyer do meio (0 nos experimentos)."""
    d = ImageDraw.Draw(fr, "RGBA")
    a = info()["atomo"]
    cx, cy, rx, ry = a["cx"], a["cy"], a["rx"], a["ry"]
    for k, ang in enumerate(a["angulos"]):
        c, s = math.cos(math.radians(ang)), math.sin(math.radians(ang))
        for j in range(5):                                       # rastro
            th = t * (2.2 + 0.35 * k) + k * 2.1 - j * 0.07
            x0, y0 = rx * math.cos(th), ry * math.sin(th)
            x, y = cx + x0 * c - y0 * s, cy + x0 * s + y0 * c
            r = 8.5 - j * 1.3
            al = int(255 * (1 - j / 5))
            if j == 0:
                d.ellipse([x - 19, y - 19, x + 19, y + 19], fill=(80, 220, 255, 60))
            d.ellipse([x - r, y - r, x + r, y + r], fill=(215, 250, 255, al))
    rnd = random.Random(5)
    for fr_i, f in enumerate(info()["frascos"]):
        vis = meio if f.get("meio") else 1.0
        x0, x1, y0, y1 = f["x0"], f["x1"], f["y0"], f["y1"]
        cor = tuple(f["cor"])
        for b in range(6):
            v = rnd.uniform(18, 40)
            fase = rnd.uniform(0, 100)
            alt = y1 - y0
            y = y1 - ((t * v + fase) % alt)
            x = rnd.uniform(x0, x1) + 3 * math.sin(t * 3 + b + fr_i)
            r = rnd.uniform(2.5, 5.5)
            al = int(220 * min(1.0, (y - y0) / 14) * vis)
            if al > 4:
                d.ellipse([x - r, y - r, x + r, y + r], outline=cor + (al,), width=2)


# ---------------------------------------------------------------- um personagem
@lru_cache(maxsize=8)
def _aura_escala(letra: str, px_por_unidade: float) -> tuple[Image.Image, tuple[float, float]] | None:
    rg = FE.rig(letra)
    p = rg.pecas.get("aura")
    if not p:
        return None
    im, (ox, oy) = p
    k = px_por_unidade / rg.escala
    return im.resize((max(1, int(im.width * k)), max(1, int(im.height * k))), Image.BILINEAR), (ox * k, oy * k)


def colar(fr: Image.Image, letra: str, cx: float, t: float, expr: str = "neutro", nivel: int = 0,
          piscando: bool = False, olhar: str = "", pose: str = "", apagado: bool = False, esc: float = 1.0,
          dy: float = 0.0, respira: float = 0.0) -> tuple[float, float, float]:
    """Cola o personagem com o corpo centrado em x = cx, em pé atrás da bancada (o Elétron flutua em cima dela).
    Devolve (centro y do corpo, topo da cabeça, raio na tela)."""
    R = R_PX[letra] * esc
    rg = FE.rig(letra)
    s = round(R / (rg.anc["raio"] / rg.escala), 3)                # px por unidade de desenho
    sp = FE.sprite_escala(letra, expr, nivel, piscando, olhar, pose, apagado, s)
    k = s / rg.escala
    acx, acy = rg.anc["centro"][0] * k, rg.anc["centro"][1] * k
    T = topo()
    sx, sy = 1.0 - respira * 0.5, 1.0 + respira
    if letra == "E":
        cy = T - R - 64 * esc + 9 * esc * math.sin(2 * math.pi * t / 2.4) + dy
        d = ImageDraw.Draw(fr, "RGBA")
        lw = R * (0.62 - 0.06 * math.sin(2 * math.pi * t / 2.4))
        d.ellipse([cx - lw, T - 14, cx + lw, T + 4], fill=(0, 0, 0, 60))
        au = _aura_escala(letra, s)
        if au is not None:
            im_a, (ox, oy) = au
            pulso = 0.78 + 0.22 * math.sin(t * 3.1)
            a = im_a.getchannel("A").point(lambda v: int(v * pulso))
            fr.paste(im_a, (int(cx - acx + ox), int(cy - acy + oy)), a)
        FE.orbita(fr, cx, cy, R, t, False)
    else:
        cy = T - 0.9 * R + dy
    if abs(sx - 1) > 0.002 or abs(sy - 1) > 0.002:
        sp = sp.resize((max(1, int(sp.width * sx)), max(1, int(sp.height * sy))), Image.BILINEAR)
        if letra == "E":
            x0, y0 = cx - acx * sx, cy - acy * sy
        else:                                                     # respira "em pé": o pé não sai do lugar
            base = rg.anc["base"][1] * k
            x0, y0 = cx - acx * sx, (cy + R) - base * sy
    else:
        x0, y0 = cx - acx, cy - acy
    fr.paste(sp, (int(round(x0)), int(round(y0))), sp)
    if letra == "E":
        FE.orbita(fr, cx, cy, R, t, True)
    return cy, cy - R, R


# ---------------------------------------------------------------- o "ensaio" de cada cena
def _tempos(rnd: random.Random, dur: float, ini: tuple[float, float], passo: tuple[float, float]) -> list[float]:
    out, tt = [], rnd.uniform(*ini)
    while tt < dur:
        out.append(tt)
        tt += rnd.uniform(*passo)
    return out


class Ensaio:
    """Decide, para uma cena, quando cada um pisca, balança a cabeça, troca de gesto e para onde olha."""

    def __init__(self, dupla: tuple[str, str], fala: str, exprs: dict[str, str], dur: float, semente: int,
                 gesto: str = ""):
        rnd = random.Random(semente * 31 + 7)
        self.dupla, self.fala, self.exprs = dupla, fala, exprs
        self.piscas = {q: _tempos(rnd, dur, (0.5, 2.0), (2.4, 4.4)) for q in dupla}
        self.acenos = {q: _tempos(rnd, dur - 0.4, (0.8, 1.8), (1.6, 3.2)) for q in dupla}
        # o gesto e o olhar de quem fala mudam em "batidas"
        self.batidas: list[tuple[float, str, str]] = []
        if fala in dupla:
            lado = dupla.index(fala)
            olhar_outro = "d" if lado == 0 else "e"
            ultimo = len(dupla) - 1                                    # 3.3: no trio, o da direita é o 3º
            rs = FE.rosto(fala, exprs.get(fala, "neutro"))
            gestos = list(FE.GESTO_FALA.get(fala, ()))
            livre = exprs.get(fala, "neutro") in ("neutro", "feliz", "desanimado")
            tt, k = 0.0, 0
            while tt < dur:
                if k == 0 and gesto == "aponta" and FE.rig(fala).tem("braco_aponta_d_tras"):
                    pose = "aponta_d" if lado < ultimo else "aponta_e"  # 3.3: a ação "aponta" que saiu da fala
                    if not FE.rig(fala).tem(f"braco_{pose}_tras"):
                        pose = "aponta_d"
                elif not livre or k == 0:
                    pose = rs["pose"]
                else:
                    pose = gestos[(k - 1) % len(gestos)] if gestos else rs["pose"]
                    if pose.endswith("_d") and lado == ultimo:         # quem está à direita aponta para a esquerda
                        pose = pose[:-2] + "_e"
                if 0 < lado < ultimo:                                  # 3.3: o do meio do trio olha um e o outro
                    olhar_outro = "d" if k % 2 == 0 else "e"
                olhar = "" if rs.get("olhar") else (olhar_outro if k % 3 != 1 else "c")
                self.batidas.append((tt, pose, olhar))
                tt += rnd.uniform(1.3, 2.3)
                k += 1

    def piscando(self, q: str, t: float) -> bool:
        return any(0 <= t - p < 0.12 for p in self.piscas[q])

    def aceno(self, q: str, t: float) -> float:
        dy = 0.0
        for ta in self.acenos[q]:
            if 0 <= t - ta < 0.5:
                dy += 12 * math.sin(math.pi * (t - ta) / 0.25) ** 2
        return dy

    def gesto(self, t: float) -> tuple[str, str]:
        atual = ("", "")
        for tt, pose, olhar in self.batidas:
            if tt <= t:
                atual = (pose, olhar)
        return atual


def nivel_boca(v: float) -> int:
    return 0 if v < 0.12 else 1 if v < 0.3 else 2 if v < 0.52 else 3 if v < 0.75 else 4


def _ease_back(x: float, s: float = 1.7) -> float:
    x = max(0.0, min(1.0, x)) - 1
    return x * x * ((s + 1) * x + s) + 1


def _ease(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return 1 - (1 - x) ** 3


# ---------------------------------------------------------------- plano: conversa
def quadros_conversa(n: int, fps: int, dupla: tuple[str, str], fala: str, exprs: dict[str, str], env: list[float],
                     semente: int, entrada: bool, fonte: Any, fonte_fn: Callable,
                     posicoes: tuple[float, ...] | None = None,
                     fundo_fn: Callable[[float], Image.Image] | None = None,
                     sem_placa: bool = False, desenhos: list | None = None,
                     apagar_no_fim: bool = False, gesto: str = "") -> Iterator[Image.Image]:
    """Os dois atrás da bancada; quem fala mexe a boca no ritmo da voz e gesticula; o outro olha e reage.
    fundo_fn(t): outro fundo do laboratório no segundo t da cena (2.3: a lousa da abertura).
    sem_placa: a bancada sem a plaquinha "LAB" (2.3: na abertura a legenda fica em cima dela).
    desenhos: 3.2: [(imagem, x, y, quando)] o que a fala cita, desenhado a giz na lousa do fundo."""
    dur = n / fps
    ens = Ensaio(dupla, fala, exprs, dur, semente, gesto)
    base = fundo()
    pos_trio, esc_base = posicoes_de(dupla)                   # 3.3 (item 41): o trio fica em três lugares
    if posicoes is None or len(posicoes) < len(dupla):
        posicoes = pos_trio
    for i in range(n):
        t = i / fps
        fr = (fundo_fn(t) if fundo_fn is not None else base).copy()
        vivos(fr, t)
        if desenhos:
            giz_na_lousa(fr, t, desenhos, dur, apagar_no_fim)
        for lado, q in enumerate(dupla):
            ex = exprs.get(q, "neutro")
            falando = q == fala
            v = env[i] if (falando and i < len(env)) else 0.0
            rs = FE.rosto(q, ex)
            pose, olhar = ens.gesto(t) if falando else ("", "")
            if not falando:
                olhar = rs.get("olhar") or olhar_para(lado, dupla, fala)
            esc = 1.0
            if entrada:
                atraso = 0.15 * lado
                esc = 0.55 + 0.45 * _ease_back((t - atraso) / 0.4) if t > atraso else 0.0
            if esc <= 0.02:
                continue
            esc *= esc_base
            dy = -8 * v
            if not falando:
                dy += ens.aceno(q, t) if q != "N" or int(t) % 2 == 0 else 0.0
            if ex == "rindo":
                dy -= 10 * abs(math.sin(t * 9))
            if ex == "feliz" and q == "P":
                dy -= 6 * abs(math.sin(t * 4.2))
            dx = 4 * math.sin(2 * math.pi * t / 3.1 + lado * 1.5)
            if ex == "assustado":
                dx += 3.5 * math.sin(t * 47 + lado)
            respira = 0.012 * math.sin(2 * math.pi * t / 2.3 + lado * 1.7) + (0.02 * v if falando else 0.0)
            cy, topo_y, R = colar(fr, q, posicoes[lado] + dx, t, ex, nivel_boca(v) if falando else 0,
                                  ens.piscando(q, t) and rs["olho"] != "feliz", olhar, pose,
                                  apagado=bool(fala) and not falando, esc=esc, dy=dy, respira=respira)
            if falando or ex in ("assustado", "bravo", "confuso", "rindo", "triste"):
                FE.efeito(fr, rs["extra"], posicoes[lado] + dx, topo_y, R, t, fonte, -1 if lado == 0 else 1, fonte_fn)
        colar_bancada(fr, sem_placa)
        yield fr


def giz_na_lousa(fr: Image.Image, t: float, desenhos: list, dur: float, apagar_no_fim: bool) -> None:
    """3.2: cada desenho aparece da esquerda para a direita (o giz desenhando), com um pozinho de giz na ponta."""
    sai = 1.0
    if apagar_no_fim and t > dur - 0.28:                  # a próxima cena também é no lab: a lousa se apaga
        sai = max(0.0, (dur - t) / 0.28)
    if sai <= 0.01:
        return
    d = ImageDraw.Draw(fr, "RGBA")
    for k, (img, x, y, t0) in enumerate(desenhos):
        if t < t0:
            continue
        f = _ease((t - t0) / 0.42)
        w = int(img.width * f)
        if w <= 2:
            continue
        pedaco = img.crop((0, 0, w, img.height))
        if sai < 1:
            pedaco = pedaco.copy()
            pedaco.putalpha(pedaco.getchannel("A").point(lambda v: int(v * sai)))
        x0, y0 = int(x - img.width / 2), int(y - img.height / 2)
        fr.paste(pedaco, (x0, y0), pedaco)
        if f < 1:                                          # o pozinho de giz na ponta
            rnd = random.Random(int(t * 30) + k)
            for _ in range(5):
                px = x0 + w + rnd.uniform(-6, 6)
                py = y0 + rnd.uniform(0.15, 0.85) * img.height
                r = rnd.uniform(1.5, 3.5)
                d.ellipse([px - r, py - r, px + r, py + r], fill=(255, 255, 250, rnd.randint(120, 220)))


# ---------------------------------------------------------------- plano: experimento
REACAO_ANTES = {"P": "feliz", "E": "desanimado", "N": "neutro"}
REACAO_DEPOIS = {"P": "surpreso", "E": "assustado", "N": "surpreso"}
FAZ_DEPOIS = {"P": "feliz", "E": "surpreso", "N": "feliz"}


def quadros_experimento(n: int, fps: int, dupla: tuple[str, str], fala: str, exprs: dict[str, str],
                        env: list[float], semente: int, experimento: Any, vem_da_conversa: bool, fonte: Any,
                        fonte_fn: Callable, sem_placa: bool = False) -> Iterator[Image.Image]:
    """Os dois vão para as pontas; quem fala faz o experimento no meio da bancada e o outro reage.
    sem_placa: a bancada sem a placa "LAB" (3.1: a legenda parada fica em cima dela)."""
    import fabrica_experimentos as FX
    dur = n / fps
    quem_faz = fala if fala in dupla else dupla[0]
    if len(dupla) >= 3:          # 3.3 (item 41): no trio, quem faz o experimento e um parceiro ficam nas pontas
        outro = next(q for q in dupla if q != quem_faz and q != "E") if quem_faz == "E" else \
            next((q for q in dupla if q != quem_faz and q != "N"), dupla[1])
        dupla = tuple(q for q in dupla if q in (quem_faz, outro))[:2]
    ens = Ensaio(dupla, fala, exprs, dur, semente)
    base, base_exp = fundo(), fundo_exp()
    caixa = tuple(int(v) for v in info().get("frasco_meio", ()) or ())
    t_auge = FX.momento_auge(experimento, dur)
    for i in range(n):
        t = i / fps
        fr = base_exp.copy()
        meio = 0.0
        if vem_da_conversa and len(caixa) == 4 and t < 0.45:      # o frasco do meio some enquanto eles se afastam
            k = _ease(t / 0.45)
            fr.paste(Image.blend(base.crop(caixa), base_exp.crop(caixa), k), caixa[:2])
            meio = 1 - k
        vivos(fr, t, meio)
        ida = _ease(t / 0.45) if vem_da_conversa else 1.0
        for lado, q in enumerate(dupla):
            x = POS_CONVERSA[lado] + (POS_EXPERIMENTO[lado] - POS_CONVERSA[lado]) * ida
            falando = q == fala
            v = env[i] if (falando and i < len(env)) else 0.0
            depois = t >= t_auge
            if q == quem_faz:
                ex = FAZ_DEPOIS[q] if depois else (exprs.get(q) or REACAO_ANTES[q])
                if ex == "neutro" and not depois:
                    ex = REACAO_ANTES[q]
                pose = ("segura_d" if lado == 0 else "segura_e") if t < max(t_auge + 0.4, dur * 0.55) else ""
                olhar = "ba_d" if lado == 0 else "ba_e"
                if depois and t > t_auge + 0.6:
                    olhar = "d" if lado == 0 else "e"
            else:
                ex = REACAO_DEPOIS[q] if (depois and t < t_auge + 1.6) else (exprs.get(q) or REACAO_ANTES[q])
                if ex == "neutro":
                    ex = REACAO_ANTES[q]
                pose = ""
                olhar = "ba_d" if lado == 0 else "ba_e"
            rs = FE.rosto(q, ex)
            dy = -6 * v
            if q != quem_faz and depois and t < t_auge + 0.5 and q != "N":          # o susto/a alegria: um pulinho
                dy -= 26 * math.sin(math.pi * min(1.0, (t - t_auge) / 0.5))
            respira = 0.012 * math.sin(2 * math.pi * t / 2.3 + lado * 1.7) + (0.02 * v if falando else 0.0)
            cy, topo_y, R = colar(fr, q, x, t, ex, nivel_boca(v) if falando else 0,
                                  ens.piscando(q, t) and rs["olho"] != "feliz", olhar, pose, apagado=False, dy=dy,
                                  respira=respira)
            if (depois and t < t_auge + 2.0) or ex in ("assustado", "rindo"):
                FE.efeito(fr, rs["extra"], x, topo_y, R, t, fonte, 1 if lado == 0 else -1, fonte_fn)
        colar_bancada(fr, sem_placa)
        FX.desenhar(fr, experimento, t, dur, CENTRO_EXP, topo() + 8, semente)
        yield fr


# ---------------------------------------------------------------- capa dos vídeos com o elenco
CAPA_EXPR = {"P": "surpreso", "E": "assustado", "N": "surpreso"}


def _quebrar(d: ImageDraw.ImageDraw, texto: str, f: Any, larg: float) -> list[str]:
    linhas, atual = [], ""
    for p in texto.split():
        teste = (atual + " " + p).strip()
        if not atual or d.textlength(teste, font=f) <= larg:
            atual = teste
        else:
            linhas.append(atual)
            atual = p
    if atual:
        linhas.append(atual)
    return linhas


def fundo_thumb(dupla: tuple[str, str], cenario: str = "", item: str = "", acento: tuple = (168, 85, 247),
                semente: int = 7, tam: tuple[int, int] = (W, H), selo: str = "", fonte: Any = None,
                perigo: bool = False, extras: tuple = ()) -> Image.Image:
    """2.2: o fundo das thumbs do E se...? no estilo do desenho: o cenário do vídeo, o desenho principal bem grande
    no meio e a dupla na frente, reagindo. Sem texto (o título entra por cima, no estilo "desenho").
    3.3: o desenho principal é o assunto do título e, se o vídeo tem um número forte, ele vem num selo amarelo.
    3.5: `extras` = mais 1 ou 2 desenhos do vídeo, menores e inclinados, aparecendo atrás do principal."""
    w, h = tam
    bg = None
    if cenario:
        try:
            import fabrica_cenarios as FCN
            bg = FCN.desenhar(cenario, acento, semente, w, h, (item,) if item else (), FE.PASTA)
        except Exception:  # noqa: BLE001
            bg = None
    if bg is None:
        bg = fundo_exp().resize((w, h), Image.LANCZOS)
    fr = bg.convert("RGBA")
    if item:
        try:
            import fabrica_cenas as FC
            lado = int(min(w * 0.68, h * 0.34))
            luz = Image.new("L", (lado * 2, lado * 2), 0)
            ImageDraw.Draw(luz).ellipse([lado * 0.45, lado * 0.45, lado * 1.55, lado * 1.55], fill=200)
            luz = luz.filter(ImageFilter.GaussianBlur(lado * 0.22))
            halo = Image.new("RGBA", luz.size, (255, 244, 200, 0))
            halo.putalpha(luz)
            cy = h * 0.565
            for k, ex in enumerate(tuple(extras or ())[:2]):   # 3.5: os desenhos de apoio, atrás do principal
                if ex not in FC.DESENHOS or ex == item:
                    continue
                lx = int(lado * 0.46)
                ie = FC.icone(ex, lx, 1).rotate(12 if k == 0 else -12, resample=Image.BICUBIC, expand=True)
                ex_x = w * (0.17 if k == 0 else 0.83)
                fr.alpha_composite(ie, (int(ex_x - ie.width / 2), int(cy - lado * 0.38 - ie.height / 2)))
            fr.alpha_composite(halo, (int(w / 2 - lado), int(cy - lado)))
            ic = FC.icone(item, lado, 1)            # 3.3: fase 1 (na 0 o olho está piscando, fechado)
            fr.alpha_composite(ic, (int(w / 2 - lado / 2), int(cy - lado / 2)))
            if perigo:                              # 3.3 (item 46): o círculo vermelho com a seta no perigo
                fr.alpha_composite(_circulo_perigo(w, h, w / 2, cy, lado))
            if selo:
                fr.alpha_composite(*_selo_capa(selo, fonte, w / 2 + lado * 0.36, cy - lado * 0.5))
        except Exception:  # noqa: BLE001
            pass
    alt = int(h * (0.4 if len(dupla) < 3 else 0.31))            # 3.3: o trio na capa fica um pouco menor
    expr_capa = {q: "assustado" for q in dupla} if perigo else CAPA_EXPR   # 3.3: na Sobrevivência, cara de susto
    xs = (0.26, 0.74) if len(dupla) < 3 else (0.18, 0.5, 0.82)
    for lado_i, q in enumerate(dupla):
        try:
            sp = FE.sprite(q, expr_capa.get(q, "surpreso"), 3)
        except Exception:  # noqa: BLE001
            continue
        sp = sp.crop(sp.getbbox() or (0, 0, sp.width, sp.height))
        k = alt / sp.height * (0.82 if q == "E" else 1.0)
        sp = sp.resize((max(1, int(sp.width * k)), max(1, int(sp.height * k))), Image.LANCZOS)
        cx = w * xs[min(lado_i, len(xs) - 1)]
        y = h - sp.height + int(h * 0.05)
        sombra = Image.new("L", sp.size, 0)
        sombra.paste(sp.getchannel("A"), (0, 0))
        sombra = sombra.filter(ImageFilter.GaussianBlur(18)).point(lambda v: v * 150 // 255)
        fr.paste(Image.new("RGBA", sp.size, (0, 0, 0, 255)), (int(cx - sp.width / 2) + 10, y + 16), sombra)
        fr.alpha_composite(sp, (int(cx - sp.width / 2), y))
    return fr.convert("RGB")


def _circulo_perigo(w: int, h: int, cx: float, cy: float, lado: int) -> Image.Image:
    """3.3 (item 46): o círculo vermelho (à mão) em volta do perigo e a seta grossa apontando para ele, como nas
    capas dos canais de sobrevivência."""
    S = 2
    im = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    r = lado * 0.62 * S
    cx2, cy2 = cx * S, cy * S
    verm = (235, 34, 40, 255)
    for k, (dx, dy, larg) in enumerate(((0, 0, 22), (6, -4, 14))):      # dois traços: parece feito à mão
        d.ellipse([cx2 - r * 1.05 + dx * S, cy2 - r * 0.92 + dy * S, cx2 + r * 1.05 + dx * S, cy2 + r * 0.92 + dy * S],
                  outline=verm, width=larg * S)
    # a seta: vem de cima, à direita, e aponta para a borda do círculo
    ax, ay = cx2 + r * 0.78, cy2 - r * 0.78
    bx, by = min(w * S - 40 * S, ax + 230 * S), max(60 * S, ay - 260 * S)
    d.line([(bx, by), (ax + 26 * S, ay - 30 * S)], fill=(255, 255, 255, 255), width=46 * S)
    d.line([(bx, by), (ax + 26 * S, ay - 30 * S)], fill=verm, width=30 * S)
    ang = math.atan2(ay - by, ax - bx)
    pts = [(ax + 10 * S * math.cos(ang), ay + 10 * S * math.sin(ang))]
    for da in (2.55, -2.55):
        pts.append((ax + 90 * S * math.cos(ang + da), ay + 90 * S * math.sin(ang + da)))
    d.polygon(pts, fill=verm, outline=(255, 255, 255, 255))
    return im.resize((w, h), Image.LANCZOS)


def _selo_capa(texto: str, fonte: Any, cx: float, cy: float) -> tuple[Image.Image, tuple[int, int]]:
    """3.3: o selo amarelo do número na capa (inclinado, com o contorno do desenho)."""
    from PIL import ImageFont
    texto = (texto or "").strip().upper()[:16]
    try:
        f = ImageFont.truetype(str(fonte), 92) if fonte else ImageFont.load_default(92)
    except Exception:  # noqa: BLE001
        f = ImageFont.load_default(92)
    texto = FTX.seguro(texto, f)
    lw = f.getlength(texto)
    sw, sh = int(lw + 90), 150
    im = Image.new("RGBA", (sw + 40, sh + 40), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([20, 28, sw + 20, sh + 28], radius=34, fill=(0, 0, 0, 120))
    d.rounded_rectangle([20, 20, sw + 20, sh + 20], radius=34, fill=(255, 214, 72), outline=FE.CONTORNO, width=9)
    d.text(FTX.origem_centrada(texto, f, 20 + sw / 2, 20 + sh / 2), texto, font=f, fill=(40, 28, 18), anchor="la")
    im = im.rotate(7, resample=Image.BICUBIC, expand=True)
    k = min(1.0, 520 / im.width)
    if k < 1:
        im = im.resize((int(im.width * k), int(im.height * k)), Image.LANCZOS)
    return im, (int(cx - im.width / 2), int(cy - im.height / 2))


def capa(dupla: tuple[str, str], titulo: str, fonte: Any, destino: Any, destaque: tuple = (255, 214, 10),
         serie: str = "", cenario: str = "", item: str = "") -> Any:
    """A capa (se a thumb automática falhar): o fundo das thumbs com o título no estilo do desenho."""
    import fabrica_letreiro as FLT
    fr = fundo_thumb(dupla, cenario, item).convert("RGBA")
    linhas, tam = FLT.quebrar((titulo or "").upper(), str(fonte or ""), W * 0.84, 150, 60, 3)
    tit = FLT.letreiro(linhas, str(fonte or ""), tam, destaque)
    k = min(1.0, (W - 100) / tit.width, 520 / tit.height)
    if k < 1:
        tit = tit.resize((int(tit.width * k), int(tit.height * k)), Image.LANCZOS)
    y = 300
    if serie:
        selo = FLT._pilula(serie.upper(), str(fonte or ""), 40, (230, 57, 70))
        fr.alpha_composite(selo, (int(W / 2 - selo.width / 2), y))
        y += selo.height + 14
    fr.alpha_composite(tit, (int(W / 2 - tit.width / 2), y))
    fr.convert("RGB").save(destino, "JPEG", quality=92)
    return destino
