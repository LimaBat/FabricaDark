#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
==================================================================
  FÁBRICA DARK — Histórias animadas com narrador (3.3, item 42)
  Vídeos 100% desenho 2D, só com a voz do narrador (sem laboratório e sem apresentadores), com começo, meio e fim
  e tom emocional. Este módulo tem:
    - a biblioteca de personagens desenhados em código (menino, menina, jovem, moça, mãe, pai, avô, avó, cachorro
      e gato), com expressões e poses, sempre iguais de um vídeo para o outro;
    - os cenários comuns (casa, rua, escola, hospital, praça e floresta; de dia ou de noite);
    - a leitura das cenas ("> cena: casa; Lucas triste; Bolinha deita", "> close: Lucas chorando") e os quadros.

  No roteiro (linhas do topo):
    MODO: historias
    PERSONAGENS: Lucas = menino | Dona Rosa = avó | Caramelo = cachorro
    HISTORIA: real | inventada        (história real tem // FONTE:, como nos fatos; inventada nunca é dita real)
  Cenas:
    > cena: casa; Lucas triste; Caramelo deita       o cenário, quem aparece (com a expressão e a ação) e objetos
    > close: Lucas chorando                         close no rosto (câmera lenta), para os momentos fortes
    > pausa: 1.5                                    pausa dramática no fim da cena anterior (a música cobre)
==================================================================
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Any, Iterator

from PIL import Image, ImageDraw, ImageFilter

import fabrica_cenas as FC
from fabrica_cenas import TINTA, K, _el, _rr, _pol, _ln, _traco

W, H = 1080, 1920
Y_CHAO = 1290                 # onde os pés tocam o chão (a legenda fica embaixo, na faixa do chão)
Y_LEGENDA = 1470
FASES = 16                    # quadros do ciclo de animação de cada personagem (andar, acenar, piscar)
LARG_C, ALT_C = 300, 520      # a "folha" de cada personagem (coordenadas lógicas; desenhada em 2x)

# ======================================================================
#  A biblioteca de personagens (as cores e o cabelo de cada um nunca mudam)
# ======================================================================
TIPOS: dict[str, dict[str, Any]] = {
    "menino": {"rotulo": "Menino", "crianca": True, "pele": (198, 134, 92), "cabelo": (52, 34, 24),
               "penteado": "curto", "roupa": (66, 135, 245), "baixo": (52, 60, 92), "sapato": (240, 240, 240),
               "saia": False, "extras": ()},
    "menina": {"rotulo": "Menina", "crianca": True, "pele": (244, 200, 170), "cabelo": (150, 78, 36),
               "penteado": "chiquinha", "roupa": (244, 114, 182), "baixo": (124, 58, 237), "sapato": (250, 204, 21),
               "saia": True, "extras": ("laco",)},
    "jovem": {"rotulo": "Jovem", "crianca": False, "pele": (120, 80, 56), "cabelo": (28, 20, 18),
              "penteado": "black", "roupa": (34, 197, 94), "baixo": (40, 52, 80), "sapato": (250, 250, 250),
              "saia": False, "extras": ()},
    "moca": {"rotulo": "Moça", "crianca": False, "pele": (232, 182, 150), "cabelo": (40, 28, 22),
             "penteado": "longo", "roupa": (250, 204, 21), "baixo": (59, 130, 246), "sapato": (220, 38, 38),
             "saia": False, "extras": ()},
    "mae": {"rotulo": "Mãe", "crianca": False, "pele": (214, 160, 120), "cabelo": (70, 40, 24),
            "penteado": "medio", "roupa": (225, 64, 72), "baixo": (225, 64, 72), "sapato": (90, 50, 40),
            "saia": True, "extras": ()},
    "pai": {"rotulo": "Pai", "crianca": False, "pele": (150, 98, 64), "cabelo": (30, 22, 18),
            "penteado": "curto", "roupa": (59, 130, 246), "baixo": (60, 60, 70), "sapato": (70, 46, 34),
            "saia": False, "extras": ("barba",)},
    "avo": {"rotulo": "Avô", "crianca": False, "pele": (236, 190, 160), "cabelo": (228, 228, 234),
            "penteado": "careca", "roupa": (146, 108, 76), "baixo": (80, 80, 90), "sapato": (70, 46, 34),
            "saia": False, "extras": ("oculos", "bigode")},
    "avo_f": {"rotulo": "Avó", "crianca": False, "pele": (176, 120, 86), "cabelo": (236, 236, 240),
              "penteado": "coque", "roupa": (168, 85, 247), "baixo": (168, 85, 247), "sapato": (90, 50, 40),
              "saia": True, "extras": ("oculos",)},
    "cachorro": {"rotulo": "Cachorro", "bicho": "cachorro", "pelo": (205, 140, 70), "mancha": (240, 214, 170),
                 "coleira": (220, 38, 38)},
    "gato": {"rotulo": "Gato", "bicho": "gato", "pelo": (150, 150, 162), "mancha": (110, 110, 124),
             "coleira": (59, 130, 246)},
}
SIN_TIPOS = {
    "menino": ("menino", "garoto", "crianca", "filho", "neto", "aluno", "boy", "kid", "child", "son"),
    "menina": ("menina", "garota", "filha", "neta", "aluna", "girl", "daughter"),
    "jovem": ("jovem", "rapaz", "moco", "adolescente", "homem", "irmao", "amigo", "young", "teen", "man"),
    "moca": ("moca", "mulher", "irma", "amiga", "professora", "enfermeira", "woman"),
    "mae": ("mae", "mamae", "mother", "mom"),
    "pai": ("pai", "papai", "father", "dad"),
    "avo": ("avo", "vovo", "vo", "idoso", "velhinho", "grandpa", "grandfather"),
    "avo_f": ("avo_f", "avoa", "vovoa", "vó", "idosa", "velhinha", "grandma", "grandmother"),
    "cachorro": ("cachorro", "cachorrinho", "cao", "cadela", "cachorra", "vira-lata", "viralata", "dog", "puppy"),
    "gato": ("gato", "gata", "gatinho", "gatinha", "felino", "cat", "kitten"),
}
EXPRESSOES = ("neutro", "feliz", "triste", "surpreso", "assustado", "chorando", "emocionado", "bravo", "pensativo",
              "dormindo")
SIN_EXPR = {
    "feliz": ("feliz", "alegre", "sorri", "sorrindo", "rindo", "ri", "contente", "happy", "smile"),
    "triste": ("triste", "tristeza", "sozinho", "sozinha", "cabisbaixo", "sad"),
    "surpreso": ("surpreso", "surpresa", "espantado", "surprised"),
    "assustado": ("assustado", "assustada", "medo", "com medo", "apavorado", "scared"),
    "chorando": ("chorando", "chora", "choro", "lagrimas", "crying", "cries"),
    "emocionado": ("emocionado", "emocionada", "comovido", "saudade", "orgulho", "orgulhoso", "moved"),
    "bravo": ("bravo", "brava", "zangado", "raiva", "angry"),
    "pensativo": ("pensativo", "pensa", "pensando", "lembra", "lembrando", "thinking"),
    "dormindo": ("dormindo", "dorme", "sono", "sleeping"),
}
POSES = ("parado", "acena", "anda", "corre", "abraca", "pula", "senta", "deita", "aponta", "abana")
SIN_POSE = {
    "acena": ("acena", "acenando", "tchau", "waves"),
    "anda": ("anda", "andando", "caminha", "caminhando", "chega", "chegando", "volta", "voltando", "walks"),
    "corre": ("corre", "correndo", "foge", "fugindo", "runs"),
    "abraca": ("abraca", "abracando", "abraco", "abracam", "hugs"),
    "pula": ("pula", "pulando", "salta", "comemora", "jumps"),
    "senta": ("senta", "sentado", "sentada", "sits"),
    "deita": ("deita", "deitado", "deitada", "lies"),
    "aponta": ("aponta", "apontando", "mostra", "points"),
    "abana": ("abana", "abanando", "rabo"),
}
CENARIOS = ("casa", "rua", "escola", "hospital", "praca", "floresta", "fundo")
SIN_CENARIO = {
    "casa": ("casa", "sala", "quarto", "cozinha", "lar", "home", "house", "room"),
    "rua": ("rua", "calcada", "bairro", "cidade", "street", "city"),
    "escola": ("escola", "sala de aula", "aula", "colegio", "school", "classroom"),
    "hospital": ("hospital", "clinica", "enfermaria", "hospital"),
    "praca": ("praca", "parque", "jardim", "park", "square"),
    "floresta": ("floresta", "mata", "bosque", "trilha", "sitio", "roca", "forest", "woods"),
    "fundo": ("fundo", "nada", "vazio"),
}


def _sa(t: str) -> str:
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFD", str(t or "")) if unicodedata.category(c) != "Mn").lower()


def tipo_valido(t: str) -> str:
    """'avó' -> 'avo_f', 'vira-lata' -> 'cachorro', 'garota' -> 'menina'. Vazio se não for da biblioteca."""
    v = str(t or "").strip().lower()
    if v in ("avó", "vó", "vovó"):
        return "avo_f"
    s = _sa(v).replace("-", "").strip()
    for k, sins in SIN_TIPOS.items():
        if s == k or s in {_sa(x).replace("-", "") for x in sins}:
            return k
    return ""


# ======================================================================
#  O desenho dos personagens
# ======================================================================
ROUPAS_EXTRA = ((239, 68, 68), (16, 185, 129), (245, 158, 11), (99, 102, 241))
PELOS_EXTRA = ((60, 50, 46), (245, 245, 240), (120, 80, 50))


def _variante(tipo: str, variante: int = 0) -> dict:
    """O desenho de cada tipo é o da biblioteca, igual em todos os vídeos. Só quando a história tem dois do mesmo
    tipo (dois meninos, dois cachorros), o 2º ganha outra roupa (ou outro pelo), sempre a mesma para o 2º."""
    base = dict(TIPOS[tipo])
    if variante <= 0:
        return base
    if "bicho" in base:
        base["pelo"] = PELOS_EXTRA[(variante - 1) % len(PELOS_EXTRA)]
        return base
    base["roupa"] = ROUPAS_EXTRA[(variante - 1) % len(ROUPAS_EXTRA)]
    if base.get("saia"):
        base["baixo"] = base["roupa"]
    return base


def variantes(elenco: dict[str, str]) -> dict[str, int]:
    """{nome: 0, 1, 2...}: a ordem de cada personagem entre os do mesmo tipo (na ordem da linha PERSONAGENS)."""
    vistos: dict[str, int] = {}
    out: dict[str, int] = {}
    for nome, tipo in elenco.items():
        out[nome] = vistos.get(tipo, 0)
        vistos[tipo] = out[nome] + 1
    return out


def _olhos(d: ImageDraw.ImageDraw, cx: float, cy: float, R: float, expr: str, f: float, olhar: str,
           pele: tuple) -> None:
    """Os olhos, as sobrancelhas e a boca de cada expressão (no mesmo jeito dos ícones: tinta escura e brilho)."""
    dx = {"d": 5, "e": -5}.get(olhar, 0)
    ex, ey = R * 0.38, cy + R * 0.04
    pisca = (f * 3) % 1.0 < 0.06 and expr not in ("dormindo", "chorando", "feliz")
    boca_y = cy + R * 0.5
    for s in (-1, 1):
        x = cx + s * ex
        if expr in ("dormindo", "chorando") or pisca:
            curva = -1 if expr == "chorando" else 1
            d.arc([(x - 11) * K, (ey - 8 + 6 * curva) * K, (x + 11) * K, (ey + 8 + 6 * curva) * K],
                  200 if curva > 0 else 20, 340 if curva > 0 else 160, fill=TINTA, width=5 * K)
        elif expr == "feliz":
            d.arc([(x - 11) * K, (ey - 6) * K, (x + 11) * K, (ey + 14) * K], 200, 340, fill=TINTA, width=6 * K)
        elif expr in ("surpreso", "assustado"):
            _el(d, x, ey, 13, 15, (255, 255, 255), 3)
            p = 5 if expr == "assustado" else 7
            _el(d, x + dx * 0.6, ey + 2, p, p + 1, TINTA)
            _el(d, x + dx * 0.6 - 2, ey - 1, 2, 2, (255, 255, 255))
        elif expr == "emocionado":
            _el(d, x + dx * 0.5, ey, 10, 12, TINTA)
            _el(d, x + dx * 0.5 - 3, ey - 4, 4, 4, (255, 255, 255))
            _el(d, x + dx * 0.5 + 3, ey + 4, 2, 2, (255, 255, 255))
        else:
            _el(d, x + dx * 0.5, ey + (4 if expr in ("triste", "pensativo") else 0), 7, 9, TINTA)
            _el(d, x + dx * 0.5 - 2, ey - 3, 2.4, 2.4, (255, 255, 255))
        # as sobrancelhas
        by = ey - 19
        if expr in ("triste", "chorando", "emocionado"):      # a ponta de dentro (perto do nariz) mais alta
            _ln(d, [(x - s * 10, by - 5), (x + s * 10, by + 3)], 4, TINTA)
        elif expr == "bravo":
            _ln(d, [(x - s * 11, by - 5), (x + s * 8, by + 4)], 5, TINTA)
        elif expr in ("surpreso", "assustado"):
            d.arc([(x - 11) * K, (by - 12) * K, (x + 11) * K, (by + 4) * K], 200, 340, fill=TINTA, width=4 * K)
        elif expr == "pensativo" and s > 0:
            _ln(d, [(x - 9, by - 4), (x + 9, by - 7)], 4, TINTA)
        else:
            _ln(d, [(x - 9, by), (x + 9, by - 1)], 4, TINTA)
    # as bochechas
    if expr in ("feliz", "emocionado", "surpreso"):
        for s in (-1, 1):
            _el(d, cx + s * R * 0.58, cy + R * 0.3, 10, 6, (255, 140, 150, 150))
    # a boca
    if expr == "feliz":
        _pol(d, [(cx - 16, boca_y - 4), (cx + 16, boca_y - 4), (cx + 10, boca_y + 9), (cx, boca_y + 12),
                 (cx - 10, boca_y + 9)], (150, 40, 60), 2.4)
        _el(d, cx, boca_y + 6, 6, 4, (240, 110, 130))
    elif expr in ("triste", "pensativo"):
        d.arc([(cx - 12) * K, (boca_y) * K, (cx + 12) * K, (boca_y + 16) * K], 200, 340, fill=TINTA, width=5 * K)
    elif expr == "chorando":
        _el(d, cx, boca_y + 6, 11, 9, (150, 40, 60), 2.4)
    elif expr in ("surpreso", "assustado"):
        _el(d, cx, boca_y + 4, 7, 9 if expr == "surpreso" else 6, (150, 40, 60), 2.4)
    elif expr == "emocionado":
        d.arc([(cx - 12) * K, (boca_y - 10) * K, (cx + 12) * K, (boca_y + 6) * K], 20, 160, fill=TINTA, width=5 * K)
    elif expr == "bravo":
        _ln(d, [(cx - 11, boca_y + 4), (cx + 11, boca_y + 2)], 5, TINTA)
    elif expr == "dormindo":
        _el(d, cx, boca_y + 4, 5, 4, (150, 40, 60))
    else:
        d.arc([(cx - 10) * K, (boca_y - 8) * K, (cx + 10) * K, (boca_y + 4) * K], 30, 150, fill=TINTA, width=4 * K)
    # as lágrimas (caem sem parar quando chora; uma só quando se emociona)
    if expr in ("chorando", "emocionado"):
        n = 2 if expr == "chorando" else 1
        for s in (-1, 1)[:n] if expr == "chorando" else (1,):
            for k in range(n):
                u = (f * 2 + k / n + (0.5 if s > 0 else 0)) % 1.0
                x = cx + s * ex + s * 4
                y = ey + 10 + u * R * 0.9
                _pol(d, [(x, y - 7), (x + 5, y + 3), (x, y + 7), (x - 5, y + 3)], (120, 200, 255), 1.6)
    if expr == "assustado":                       # a gota de suor
        _pol(d, [(cx + R * 0.86, cy - R * 0.5), (cx + R * 0.95, cy - R * 0.3), (cx + R * 0.86, cy - R * 0.2),
                 (cx + R * 0.77, cy - R * 0.3)], (150, 210, 255), 2)
    if expr == "dormindo":
        for k in range(2):
            u = (f + k * 0.5) % 1.0
            alvo = FC._SOBRE[0] or d
            alvo.text(((cx + R * 0.9 + u * 26) * K, (cy - R * 0.9 - u * 40) * K), "z", fill=(255, 255, 255, 220))


def _cabelo_atras(d: ImageDraw.ImageDraw, p: dict, cx: float, cy: float, R: float) -> None:
    c = p["cabelo"]
    est = p["penteado"]
    if est == "black":
        _el(d, cx, cy - R * 0.25, R * 1.28, R * 1.12, c, 6)
    elif est == "longo":
        _rr(d, cx - R * 1.05, cy - R * 0.6, cx + R * 1.05, cy + R * 1.45, R * 0.6, c, 6)
    elif est == "medio":
        _rr(d, cx - R * 1.08, cy - R * 0.7, cx + R * 1.08, cy + R * 0.9, R * 0.7, c, 6)
    elif est == "chiquinha":
        for s in (-1, 1):
            _el(d, cx + s * R * 1.15, cy + R * 0.2, R * 0.36, R * 0.62, c, 6)
    elif est == "coque":
        _el(d, cx, cy - R * 1.08, R * 0.46, R * 0.4, c, 6)


def _cabelo_frente(d: ImageDraw.ImageDraw, p: dict, cx: float, cy: float, R: float) -> None:
    c = p["cabelo"]
    est = p["penteado"]
    if est == "careca":                            # o avô: careca em cima, cabelo branco dos lados
        for s in (-1, 1):
            _el(d, cx + s * R * 0.9, cy - R * 0.05, R * 0.24, R * 0.4, c, 4)
        FC._luz(d, cx - R * 0.3, cy - R * 0.62, R * 0.24, R * 0.12, 170)
        return
    if est == "black":
        return
    topo = [(cx - R * 1.02, cy - R * 0.1), (cx - R * 0.9, cy - R * 0.72), (cx - R * 0.4, cy - R * 1.04),
            (cx + R * 0.2, cy - R * 1.08), (cx + R * 0.8, cy - R * 0.8), (cx + R * 1.02, cy - R * 0.1),
            (cx + R * 0.7, cy - R * 0.5), (cx + R * 0.15, cy - R * 0.56), (cx - R * 0.35, cy - R * 0.44),
            (cx - R * 0.8, cy - R * 0.35)]
    _pol(d, topo, c, 5)
    if "laco" in p.get("extras", ()):
        for s in (-1, 1):
            _pol(d, [(cx + R * 0.55, cy - R * 0.9), (cx + R * 0.55 + s * R * 0.34, cy - R * 1.12),
                     (cx + R * 0.55 + s * R * 0.34, cy - R * 0.68)], (236, 72, 153), 3)
        _el(d, cx + R * 0.55, cy - R * 0.9, R * 0.1, R * 0.1, (236, 72, 153), 3)


def _extras_rosto(d: ImageDraw.ImageDraw, p: dict, cx: float, cy: float, R: float) -> None:
    ex = p.get("extras", ())
    if "oculos" in ex:
        for s in (-1, 1):
            d.ellipse([(cx + s * R * 0.38 - 17) * K, (cy - 14) * K, (cx + s * R * 0.38 + 17) * K, (cy + 20) * K],
                      outline=TINTA, width=4 * K)
        _ln(d, [(cx - R * 0.38 + 17, cy + 2), (cx + R * 0.38 - 17, cy + 2)], 4, TINTA)
    if "bigode" in ex:
        for s in (-1, 1):
            _el(d, cx + s * 11, cy + R * 0.36, 13, 6, p["cabelo"], 3)
    if "barba" in ex:
        d.chord([(cx - R * 0.92) * K, (cy - R * 0.2) * K, (cx + R * 0.92) * K, (cy + R * 1.02) * K], 15, 165,
                 fill=p["cabelo"])


def _membro(d: ImageDraw.ImageDraw, a: tuple, b: tuple, c: tuple, w: float, cor: tuple) -> None:
    _traco(d, [a, b, c], w, cor)


def _humano(d: ImageDraw.ImageDraw, p: dict, expr: str, pose: str, f: float, olhar: str) -> None:
    """Uma pessoa de frente (cabeça grande, jeito de desenho animado). Coordenadas da folha 300 x 520."""
    crianca = p.get("crianca", False)
    cx = LARG_C / 2
    R = 70 if crianca else 64                   # cabeça grande (jeito de desenho animado; criança mais ainda)
    y_quadril = 412 if crianca else 362
    y_ombro = 322 if crianca else 240
    larg = 96 if crianca else 112
    pe_y = 505
    fase = f * 2 * math.pi
    # o corpo "respira" e anda
    bob = 0.0
    if pose == "anda":
        bob = -6 * abs(math.sin(fase * 2))
    elif pose == "corre":
        bob = -12 * abs(math.sin(fase * 2.6))
    elif pose == "pula":
        bob = -60 * max(0.0, math.sin(fase * 2)) ** 1.4
    elif pose == "senta":
        bob = 70 if not crianca else 56
    y_quadril += bob
    y_ombro += bob
    cy = y_ombro - R * 0.88
    # as pernas (atrás do corpo)
    for s in (-1, 1):
        hx = cx + s * larg * 0.22
        if pose in ("anda", "corre"):
            amp = 0.42 if pose == "anda" else 0.75
            ang = math.sin(fase * (2 if pose == "anda" else 2.6) + (0 if s < 0 else math.pi)) * amp
            comp = pe_y - y_quadril + bob * 0.0
            px, py = hx + math.sin(ang) * comp * 0.8, y_quadril + math.cos(ang) * comp
            joelho = ((hx + px) / 2 + 6, (y_quadril + py) / 2)
            _membro(d, (hx, y_quadril), joelho, (px, py), 20, p["baixo"] if not p.get("saia") else p["pele"])
            _el(d, px + 8, py + 2, 16, 9, p["sapato"], 4)
        elif pose == "senta":
            jx = hx + s * 6
            _membro(d, (hx, y_quadril), (jx, y_quadril + 30), (jx, pe_y), 20, p["baixo"] if not p.get("saia") else
                    p["pele"])
            _el(d, jx + 4, pe_y, 16, 9, p["sapato"], 4)
        else:
            py = pe_y + min(0.0, bob)
            _membro(d, (hx, y_quadril), (hx + s * 2, (y_quadril + py) / 2), (hx + s * 3, py), 20,
                    p["baixo"] if not p.get("saia") else p["pele"])
            _el(d, hx + s * 7, py + 2, 16, 9, p["sapato"], 4)
    # os braços: ângulos (ombro->cotovelo e cotovelo->mão) de cada pose
    braco = (y_quadril - y_ombro) * (0.62 if crianca else 0.66)
    for s in (-1, 1):
        ox, oy = cx + s * (larg / 2 - 6), y_ombro + 16
        if pose == "acena" and s > 0:
            onda = math.sin(fase * 4) * 0.35
            a1, a2 = -1.1, -1.75 + onda
        elif pose == "abraca":
            a1, a2 = 0.15, -0.35
        elif pose == "aponta" and s > 0:
            a1, a2 = -0.25, -0.15
        elif pose == "pula":
            a1, a2 = -1.2, -1.6
        elif pose in ("anda", "corre"):
            amp = 0.35 if pose == "anda" else 0.7
            balanco = math.sin(fase * (2 if pose == "anda" else 2.6) + (math.pi if s < 0 else 0)) * amp
            a1, a2 = 1.25 + balanco, 1.05 + balanco * (1.5 if pose == "corre" else 1)
        else:
            a1, a2 = 1.38, 1.5
        def ponto(x, y, ang, comp):
            return (x + s * math.cos(ang) * comp, y + math.sin(ang) * comp)
        cot = ponto(ox, oy, a1, braco * 0.52)
        mao = ponto(cot[0], cot[1], a2, braco * 0.5)
        _membro(d, (ox, oy), cot, mao, 17, p["roupa"])
        _el(d, mao[0], mao[1], 11, 11, p["pele"], 4)
    # o corpo (a saia por cima das pernas)
    if p.get("saia"):
        _pol(d, [(cx - larg / 2 + 8, y_ombro + 70), (cx + larg / 2 - 8, y_ombro + 70),
                 (cx + larg / 2 + 16, y_quadril + 46), (cx - larg / 2 - 16, y_quadril + 46)], p["baixo"], 6)
    _rr(d, cx - larg / 2, y_ombro, cx + larg / 2, y_quadril + 10, 30, p["roupa"], 6)
    _rr(d, cx - larg / 2 + 10, y_ombro + 10, cx + larg / 2 - 10, y_ombro + 30, 10,
        tuple(min(255, int(v * 1.12)) for v in p["roupa"]))
    # a cabeça
    _cabelo_atras(d, p, cx, cy, R)
    _rr(d, cx - 12, cy + R * 0.7, cx + 12, y_ombro + 6, 6, p["pele"], 4)          # o pescoço
    _el(d, cx, cy, R, R * 1.0, p["pele"], 6)
    for s in (-1, 1):                                                              # as orelhas
        _el(d, cx + s * R * 0.98, cy + R * 0.08, R * 0.16, R * 0.22, p["pele"], 4)
    _extras_rosto(d, p, cx, cy, R) if "barba" in p.get("extras", ()) else None
    _olhos(d, cx, cy, R, expr, f, olhar, p["pele"])
    _cabelo_frente(d, p, cx, cy, R)
    if "barba" not in p.get("extras", ()):
        _extras_rosto(d, p, cx, cy, R)
    else:
        _extras_rosto(d, {**p, "extras": tuple(x for x in p["extras"] if x != "barba")}, cx, cy, R)


def _bicho(d: ImageDraw.ImageDraw, p: dict, expr: str, pose: str, f: float) -> None:
    """O cachorro (vira-lata caramelo) e o gato, de lado (olhando para a direita)."""
    gato = p["bicho"] == "gato"
    fase = f * 2 * math.pi
    pelo, mancha = p["pelo"], p["mancha"]
    cxb, cyb = 140, 420
    rx, ry = (78, 40) if gato else (92, 48)
    deitado = pose in ("deita", "senta") or expr == "dormindo"
    bob = 0.0
    if pose in ("anda", "corre"):
        bob = -5 * abs(math.sin(fase * 2))
    elif pose == "pula":
        bob = -70 * max(0.0, math.sin(fase * 2)) ** 1.4
    cyb += bob + (32 if deitado else 0)
    # o rabo
    abana = math.sin(fase * (6 if (pose == "abana" or expr == "feliz") else 1.5)) * (0.5 if not gato else 0.25)
    base_r = (cxb - rx + 6, cyb - 10)
    if gato:
        pts = [base_r, (base_r[0] - 34, base_r[1] - 20 + 8 * abana), (base_r[0] - 46, base_r[1] - 70 + 12 * abana),
               (base_r[0] - 30, base_r[1] - 104)]
        _traco(d, pts, 14, pelo)
    else:
        ang = -0.9 + abana
        pts = [base_r, (base_r[0] - 40 * math.cos(ang), base_r[1] + 40 * math.sin(ang)),
               (base_r[0] - 64 * math.cos(ang - 0.4), base_r[1] + 64 * math.sin(ang - 0.4))]
        _traco(d, pts, 18, pelo)
    # as pernas
    patas = ((cxb - rx * 0.62, 0), (cxb - rx * 0.32, math.pi), (cxb + rx * 0.4, math.pi), (cxb + rx * 0.7, 0))
    for x, ph in patas:
        if deitado:
            _el(d, x + 18, cyb + ry * 0.72, 22, 11, pelo, 4)
            continue
        ang = math.sin(fase * (2 if pose == "anda" else 3) + ph) * (0.35 if pose in ("anda", "corre") else 0.0)
        comp = 62 if not gato else 54
        px, py = x + math.sin(ang) * comp, cyb + ry * 0.5 + math.cos(ang) * comp
        _traco(d, [(x, cyb + ry * 0.3), (px, py)], 18 if not gato else 15, pelo)
        _el(d, px + 4, py + 3, 13, 8, mancha if not gato else pelo, 4)
    # o corpo
    _el(d, cxb, cyb, rx, ry, pelo, 6)
    _el(d, cxb + 8, cyb + ry * 0.35, rx * 0.62, ry * 0.5, mancha)
    if gato:                                                     # as listras do gato
        for k in range(3):
            x = cxb - 30 + k * 24
            _ln(d, [(x, cyb - ry + 6), (x + 6, cyb - ry * 0.3)], 6, mancha)
    # a cabeça
    hx, hy = cxb + rx * 0.98, cyb - ry * 1.05 + (14 if deitado else 0)
    R = 46 if gato else 52
    if gato:
        for s in (-1, 1):                                        # as orelhas pontudas
            _pol(d, [(hx + s * R * 0.75, hy - R * 0.4), (hx + s * R * 0.62, hy - R * 1.35),
                     (hx + s * R * 0.05, hy - R * 0.75)], pelo, 5)
            _pol(d, [(hx + s * R * 0.62, hy - R * 0.55), (hx + s * R * 0.56, hy - R * 1.08),
                     (hx + s * R * 0.22, hy - R * 0.74)], (240, 170, 180))
    _el(d, hx, hy, R, R * 0.92, pelo, 6)
    if not gato:                                                 # o focinho e a orelha caída do cachorro
        _el(d, hx + R * 0.62, hy + R * 0.32, R * 0.5, R * 0.36, mancha, 5)
        _el(d, hx + R * 1.0, hy + R * 0.16, R * 0.17, R * 0.13, TINTA)
        orelha_y = hy - R * (0.1 if expr in ("triste", "chorando") else 0.45)
        _el(d, hx - R * 0.42, orelha_y + R * 0.35, R * 0.28, R * 0.55, (150, 96, 46), 5)
    else:
        _el(d, hx + R * 0.18, hy + R * 0.36, R * 0.32, R * 0.22, mancha)
        _pol(d, [(hx + R * 0.14, hy + R * 0.22), (hx + R * 0.3, hy + R * 0.22), (hx + R * 0.22, hy + R * 0.32)],
             (240, 140, 160), 2)
        for s in (-1, 1):                                        # os bigodes
            _ln(d, [(hx + R * 0.36, hy + R * 0.36), (hx + R * 1.1, hy + R * (0.26 + s * 0.12))], 2.5, TINTA)
    # os olhos e a boca
    ox = hx + R * 0.26
    oy = hy - R * 0.12
    pisca = (f * 3) % 1.0 < 0.06
    for s in ((-1, 1) if gato else (1,)):
        x = ox + s * R * 0.32 if gato else ox
        if expr in ("dormindo",) or pisca:
            d.arc([(x - 9) * K, (oy - 6) * K, (x + 9) * K, (oy + 8) * K], 200, 340, fill=TINTA, width=4 * K)
        elif expr == "feliz":
            d.arc([(x - 9) * K, (oy - 4) * K, (x + 9) * K, (oy + 12) * K], 200, 340, fill=TINTA, width=5 * K)
        elif expr in ("surpreso", "assustado"):
            _el(d, x, oy, 10, 12, (255, 255, 255), 3)
            _el(d, x + 2, oy + 1, 5, 6, TINTA)
        else:
            _el(d, x, oy + (3 if expr in ("triste", "chorando") else 0), 7 if not gato else 6, 9,
                TINTA if not gato else (80, 160, 90))
            if gato:
                _ln(d, [(x, oy - 5), (x, oy + 5)], 3, TINTA)
            _el(d, x - 2, oy - 3, 2.2, 2.2, (255, 255, 255))
        if expr in ("triste", "chorando"):
            _ln(d, [(x - 10, oy - 18), (x + 8, oy - 12)], 4, TINTA)
    if not gato:
        if expr == "feliz":                                      # a língua de fora
            _el(d, hx + R * 0.7, hy + R * 0.72, R * 0.16, R * 0.24, (240, 110, 130), 3)
        elif expr in ("triste", "chorando"):
            d.arc([(hx + R * 0.4) * K, (hy + R * 0.55) * K, (hx + R * 0.86) * K, (hy + R * 0.82) * K], 200, 340,
                  fill=TINTA, width=4 * K)
    # a coleira
    _rr(d, hx - R * 0.62, hy + R * 0.66, hx + R * 0.32, hy + R * 0.84, 6, p["coleira"], 3)
    _el(d, hx - R * 0.14, hy + R * 0.95, 7, 7, (250, 204, 21), 3)
    if expr == "chorando":                                       # a lágrima
        u = (f * 2) % 1.0
        _pol(d, [(ox, oy + 12 + u * 30 - 6), (ox + 4, oy + 12 + u * 30 + 2), (ox, oy + 12 + u * 30 + 6),
                 (ox - 4, oy + 12 + u * 30 + 2)], (120, 200, 255), 1.6)
    FC._luz(d, hx - R * 0.3, hy - R * 0.5, R * 0.24, R * 0.14, 120)


def personagem(tipo: str, variante: int, expr: str, pose: str, fase: int, olhar: str = "", virado: bool = False,
               alt: int = 520) -> Image.Image:
    """O personagem pronto (RGBA), com os pés no rodapé da imagem e altura `alt` (proporção da folha 300x520).
    Mesmo tipo (e mesma variante) = o mesmo desenho, sempre (o que muda é só a expressão, a pose e a fase).
    3.3: só o desenho no tamanho da folha fica guardado (_desenho); o tamanho final é feito na hora. Antes, cada
    altura (que muda a cada quadro com a câmera chegando perto) guardava uma imagem nova, e a memória passava de 4 GB
    numa história de um minuto."""
    im = _desenho(tipo if tipo in TIPOS else "menino", int(variante), expr, pose, int(fase) % FASES, olhar,
                  bool(virado))
    alt = max(8, int(alt))
    larg = max(1, int(round(LARG_C * alt / ALT_C)))
    if (larg, alt) == im.size:
        return im.copy()
    return im.resize((larg, alt), Image.LANCZOS if alt < im.height else Image.BICUBIC)


@lru_cache(maxsize=96)
def _desenho(tipo: str, variante: int, expr: str, pose: str, fase: int, olhar: str, virado: bool) -> Image.Image:
    """O desenho do personagem no tamanho da folha (2x), guardado (no máximo 96, uns 240 MB)."""
    p = _variante(tipo, variante)
    im = Image.new("RGBA", (LARG_C * K, ALT_C * K), (0, 0, 0, 0))
    sobre = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(im, "RGBA")
    FC._SOBRE[0] = ImageDraw.Draw(sobre, "RGBA")
    f = (fase % FASES) / FASES
    try:
        if "bicho" in p:
            _bicho(d, p, expr, pose, f)
        else:
            _humano(d, p, expr, pose, f, olhar)
    finally:
        FC._SOBRE[0] = None
    from PIL import ImageChops
    sobre.putalpha(ImageChops.darker(sobre.getchannel("A"), im.getchannel("A")))
    im = FC._acabamento(Image.alpha_composite(im, sobre))
    if virado:
        im = im.transpose(Image.FLIP_LEFT_RIGHT)
    return im


# ======================================================================
#  Os cenários (tela cheia, 1080 x 1920; o chão em Y_CHAO)
# ======================================================================
def _degrade(d: ImageDraw.ImageDraw, y0: int, y1: int, c0: tuple, c1: tuple) -> None:
    for y in range(y0, y1, 4):
        k = (y - y0) / max(1, y1 - y0)
        d.rectangle([0, y, W, y + 4], fill=tuple(int(a + (b - a) * k) for a, b in zip(c0, c1)))


@lru_cache(maxsize=16)
def cenario(nome: str, noite: bool = False) -> Image.Image:
    """O fundo da cena, desenhado em código (sempre igual para o mesmo cenário)."""
    nome = nome if nome in CENARIOS else "fundo"
    im = Image.new("RGB", (W, H), (30, 24, 40))
    d = ImageDraw.Draw(im, "RGBA")
    ceu = ((22, 28, 66), (60, 54, 110)) if noite else ((120, 190, 245), (214, 236, 252))
    if nome == "casa":
        parede = (226, 196, 160) if not noite else (120, 96, 98)
        d.rectangle([0, 0, W, Y_CHAO], fill=parede)
        for x in range(0, W, 90):                                    # o papel de parede
            d.line([(x, 0), (x, Y_CHAO)], fill=tuple(max(0, v - 10) for v in parede), width=3)
        jx0, jy0, jx1, jy1 = 120, 380, 520, 820                      # a janela
        d.rectangle([jx0 - 18, jy0 - 18, jx1 + 18, jy1 + 18], fill=(250, 250, 245), outline=TINTA, width=8)
        for y in range(jy0, jy1 + 1):
            k = (y - jy0) / (jy1 - jy0)
            d.line([(jx0, y), (jx1, y)], fill=tuple(int(a + (b - a) * k) for a, b in zip(*ceu)), width=1)
        if noite:
            d.ellipse([jx1 - 130, jy0 + 50, jx1 - 60, jy0 + 120], fill=(250, 245, 220))
        else:
            d.ellipse([jx0 + 40, jy0 + 70, jx0 + 190, jy0 + 120], fill=(255, 255, 255, 230))
        d.line([((jx0 + jx1) / 2, jy0), ((jx0 + jx1) / 2, jy1)], fill=(250, 250, 245), width=12)
        d.line([(jx0, (jy0 + jy1) / 2), (jx1, (jy0 + jy1) / 2)], fill=(250, 250, 245), width=12)
        d.rectangle([640, 430, 920, 640], fill=(250, 240, 220), outline=TINTA, width=8)     # o quadro
        d.ellipse([700, 470, 780, 550], fill=(255, 196, 94))
        d.polygon([(660, 620), (760, 520), (840, 600), (900, 560), (900, 620)], fill=(74, 160, 110))
        d.rectangle([0, Y_CHAO - 40, W, Y_CHAO], fill=(176, 124, 84))                     # o rodapé
        d.rectangle([0, Y_CHAO, W, H], fill=(150, 98, 62) if not noite else (96, 64, 44))     # o piso de madeira
        for y in range(Y_CHAO + 40, H, 70):
            d.line([(0, y), (W, y)], fill=(120, 78, 50), width=4)
        d.ellipse([140, Y_CHAO + 60, 940, Y_CHAO + 260], fill=(200, 80, 90, 200))          # o tapete
        if noite:
            d.ellipse([820, 300, 1000, 480], fill=(255, 220, 140, 90))                       # o abajur aceso
    elif nome in ("rua", "praca", "floresta"):
        _degrade(d, 0, Y_CHAO, *ceu)
        if noite:
            for k in range(60):
                x, y = (k * 197) % W, (k * 131) % 900
                d.ellipse([x, y, x + 4, y + 4], fill=(255, 255, 255, 200))
            d.ellipse([780, 180, 900, 300], fill=(250, 245, 220))
        else:
            d.ellipse([800, 160, 960, 320], fill=(255, 220, 120))
        if nome == "rua":
            cores = ((244, 114, 182), (250, 204, 21), (96, 165, 250), (74, 222, 128), (251, 146, 60))
            x = -40
            k = 0
            while x < W:                                             # as casinhas coloridas
                larg = 230
                alt = 360 + (k % 3) * 70
                y0 = Y_CHAO - 120 - alt
                cor = cores[k % len(cores)]
                cor = tuple(int(v * (0.55 if noite else 1.0)) for v in cor)
                d.rectangle([x, y0, x + larg, Y_CHAO - 120], fill=cor, outline=TINTA, width=6)
                d.polygon([(x - 14, y0), (x + larg / 2, y0 - 90), (x + larg + 14, y0)], fill=(176, 72, 66),
                          outline=TINTA)
                for jx in (x + 40, x + 140):
                    luz = (255, 214, 120) if noite else (190, 226, 250)
                    d.rectangle([jx, y0 + 60, jx + 50, y0 + 130], fill=luz, outline=TINTA, width=4)
                d.rectangle([x + 90, Y_CHAO - 250, x + 140, Y_CHAO - 120], fill=(110, 70, 50), outline=TINTA,
                            width=4)
                x += larg + 10
                k += 1
            d.rectangle([0, Y_CHAO - 120, W, Y_CHAO], fill=(180, 180, 186))                  # a calçada
            d.rectangle([0, Y_CHAO, W, H], fill=(70, 72, 80))                                # a rua
            for x in range(40, W, 220):
                d.rectangle([x, Y_CHAO + 260, x + 120, Y_CHAO + 280], fill=(240, 240, 240))
            d.rectangle([940, Y_CHAO - 620, 956, Y_CHAO - 120], fill=(60, 60, 70))           # o poste
            d.ellipse([900, Y_CHAO - 660, 1000, Y_CHAO - 590], fill=(255, 230, 150) if noite else (230, 230, 230),
                      outline=TINTA, width=5)
        else:
            verde = (74, 160, 90) if nome == "praca" else (40, 110, 60)
            verde = tuple(int(v * (0.5 if noite else 1.0)) for v in verde)
            d.rectangle([0, Y_CHAO - 60, W, H], fill=verde)                                   # a grama
            n_arv = 3 if nome == "praca" else 7
            for k in range(n_arv):                                   # as árvores
                x = 90 + k * (W - 180) / max(1, n_arv - 1)
                alt = 520 if nome == "praca" else 640 + (k % 2) * 120
                tronco = (110, 70, 44)
                d.rectangle([x - 26, Y_CHAO - alt * 0.45, x + 26, Y_CHAO - 40], fill=tronco, outline=TINTA, width=6)
                cor = (46, 140, 70) if nome == "praca" else (30, 100, 56)
                cor = tuple(int(v * (0.55 if noite else 1.0)) for v in cor)
                for dx, dy, r in ((0, -alt * 0.62, 150), (-90, -alt * 0.48, 110), (90, -alt * 0.48, 110)):
                    d.ellipse([x + dx - r, Y_CHAO + dy - r, x + dx + r, Y_CHAO + dy + r], fill=cor, outline=TINTA,
                              width=6)
            if nome == "praca":
                d.rectangle([380, Y_CHAO - 140, 700, Y_CHAO - 110], fill=(170, 110, 70), outline=TINTA, width=5)
                d.rectangle([390, Y_CHAO - 110, 410, Y_CHAO - 50], fill=(90, 90, 100))
                d.rectangle([670, Y_CHAO - 110, 690, Y_CHAO - 50], fill=(90, 90, 100))
                for k in range(14):                                  # as flores
                    x = (k * 173) % W
                    y = Y_CHAO + 80 + (k * 61) % 300
                    d.ellipse([x, y, x + 22, y + 22], fill=((250, 204, 21), (244, 114, 182), (255, 255, 255))[k % 3])
            else:
                d.polygon([(470, Y_CHAO - 60), (610, Y_CHAO - 60), (900, H), (180, H)], fill=(150, 110, 70))
    elif nome == "escola":
        d.rectangle([0, 0, W, Y_CHAO], fill=(250, 232, 190) if not noite else (130, 116, 100))
        d.rectangle([120, 300, 960, 760], fill=(46, 110, 80), outline=(150, 100, 60), width=22)   # o quadro
        d.line([(200, 420), (520, 420)], fill=(240, 240, 240), width=8)
        d.line([(200, 500), (700, 500)], fill=(240, 240, 240), width=8)
        d.ellipse([820, 120, 940, 240], fill=(255, 255, 255), outline=TINTA, width=6)          # o relógio
        d.line([(880, 180), (880, 140)], fill=TINTA, width=6)
        d.line([(880, 180), (910, 190)], fill=TINTA, width=6)
        d.rectangle([0, Y_CHAO, W, H], fill=(160, 160, 170))
        for x in range(0, W, 120):
            d.line([(x, Y_CHAO), (x, H)], fill=(140, 140, 150), width=3)
        for x0 in (60, 760):                                         # as carteiras
            d.rectangle([x0, Y_CHAO - 140, x0 + 260, Y_CHAO - 116], fill=(190, 130, 80), outline=TINTA, width=5)
            d.rectangle([x0 + 20, Y_CHAO - 116, x0 + 36, Y_CHAO], fill=(90, 90, 100))
            d.rectangle([x0 + 224, Y_CHAO - 116, x0 + 240, Y_CHAO], fill=(90, 90, 100))
    elif nome == "hospital":
        d.rectangle([0, 0, W, Y_CHAO], fill=(200, 232, 226) if not noite else (90, 110, 120))
        d.rectangle([80, 260, 420, 620], fill=(190, 226, 250), outline=(250, 250, 250), width=16)    # a janela
        d.rectangle([700, 260, 980, 520], fill=(40, 46, 56), outline=TINTA, width=8)               # o monitor
        pts = []
        for k in range(30):
            x = 720 + k * 8.6
            y = 390 - (60 if k % 10 == 5 else 0) + (24 if k % 10 == 6 else 0)
            pts.append((x, y))
        d.line(pts, fill=(80, 230, 120), width=5)
        d.rectangle([0, Y_CHAO, W, H], fill=(220, 226, 232))
        for x in range(0, W, 140):
            d.line([(x, Y_CHAO), (x, H)], fill=(200, 206, 214), width=3)
        d.rectangle([560, Y_CHAO - 260, 1080, Y_CHAO - 170], fill=(250, 250, 255), outline=TINTA, width=6)  # a cama
        d.rectangle([560, Y_CHAO - 170, 1080, Y_CHAO - 120], fill=(150, 190, 230), outline=TINTA, width=6)
        d.rectangle([580, Y_CHAO - 120, 600, Y_CHAO], fill=(120, 120, 130))
    else:
        _degrade(d, 0, H, (58, 44, 86), (24, 20, 36)) if not noite else _degrade(d, 0, H, (20, 18, 40), (8, 8, 16))
        d.rectangle([0, Y_CHAO, W, H], fill=(0, 0, 0, 60))
    if noite and nome in ("casa", "escola", "hospital"):
        veu = Image.new("RGBA", (W, H), (20, 24, 70, 70))
        im = Image.alpha_composite(im.convert("RGBA"), veu).convert("RGB")
    return im.filter(ImageFilter.SMOOTH)


# ======================================================================
#  A leitura das cenas
# ======================================================================
@dataclass
class Figura:
    nome: str
    tipo: str
    expr: str = "neutro"
    pose: str = "parado"
    variante: int = 0                             # o 2º menino da história (outra roupa)


@dataclass
class CenaHistoria:
    cenario: str = "fundo"
    noite: bool = False
    figuras: list[Figura] = field(default_factory=list)
    objetos: list[str] = field(default_factory=list)
    close: str = ""                              # o nome de quem ganha o close


def ler_personagens(texto: str) -> dict[str, str]:
    """'Lucas = menino | Dona Rosa = avó | Caramelo = cachorro' -> {'lucas': 'menino', ...} (nome sem acento,
    minúsculo -> tipo). Nome que já é um tipo ("a mãe") também vale."""
    out: dict[str, str] = {}
    for parte in re.split(r"[|;,]", str(texto or "")):
        if "=" not in parte:
            continue
        nome, tipo = (x.strip() for x in parte.split("=", 1))
        t = tipo_valido(tipo)
        if nome and t:
            out[_sa(nome)] = t
    return out


def _achar_figura(txt: str, elenco: dict[str, str]) -> tuple[str, str, str] | None:
    """'Lucas triste' -> ('Lucas', 'menino', 'triste'); 'a mãe chora' -> ('Mãe', 'mae', 'chora')."""
    s = _sa(txt)
    for nome in sorted(elenco, key=len, reverse=True):
        if re.search(rf"\b{re.escape(nome)}\b", s):
            resto = re.sub(rf"\b{re.escape(nome)}\b", " ", s)
            return nome, elenco[nome], resto
    for w in re.findall(r"[a-z_-]+", s):
        t = tipo_valido(w)
        if t:
            return w, t, re.sub(rf"\b{re.escape(w)}\b", " ", s)
    return None


def _palavra(resto: str, sin: dict[str, tuple[str, ...]]) -> str:
    for k, ws in sin.items():
        for w in ws:
            if re.search(rf"\b{re.escape(_sa(w))}\b", resto):
                return k
    return ""


def interpretar(termos: str, elenco: dict[str, str], close: bool = False) -> CenaHistoria:
    """'casa; Lucas triste; Caramelo deita; carta' -> o cenário, as figuras (com expressão e pose) e os objetos."""
    ch = CenaHistoria()
    partes = [p.strip() for p in re.split(r"[;|]", str(termos or "")) if p.strip()]
    for p in partes:
        s = _sa(p)
        if not ch.figuras or ch.cenario == "fundo":
            cen = _palavra(s, SIN_CENARIO)
            if cen and not _achar_figura(p, elenco):
                ch.cenario = cen
                ch.noite = ch.noite or bool(re.search(r"\b(noite|madrugada|escuro)\b", s))
                continue
        if re.fullmatch(r"(de )?(noite|madrugada)", s):
            ch.noite = True
            continue
        fig = _achar_figura(p, elenco)
        if fig:
            nome, tipo, resto = fig
            f = Figura(nome=nome, tipo=tipo, expr=_palavra(resto, SIN_EXPR) or "neutro",
                       pose=_palavra(resto, SIN_POSE) or "parado", variante=variantes(elenco).get(nome, 0))
            if f.expr == "chorando" and f.pose == "parado":
                f.pose = "parado"
            ch.figuras.append(f)
            if close and not ch.close:
                ch.close = nome
            continue
        ach = FC._achar(p, FC._T_ICONES)
        if ach:
            ch.objetos.append(ach[0][1])
    ch.figuras = ch.figuras[:4]
    ch.objetos = ch.objetos[:2]
    return ch


def tipos_do_roteiro(r: Any) -> dict[str, str]:
    return ler_personagens(getattr(r, "personagens", "") or "")


# ======================================================================
#  Os quadros
# ======================================================================
POS_X = {1: (540,), 2: (330, 750), 3: (230, 540, 850), 4: (170, 410, 670, 910)}


def _altura(tipo: str) -> int:
    """A altura da folha do personagem na tela (a figura ocupa uns 3/4 dela; os bichos, menos)."""
    t = TIPOS.get(tipo, {})
    if "bicho" in t:
        return 620 if t["bicho"] == "gato" else 700
    return 900


def quadros(c: Any, n: int, ca: Any, ch: CenaHistoria, lento: bool = False, titulo: str = "") -> Iterator[Image.Image]:
    """Os quadros de uma cena da história: o cenário (com um zoom lento), as figuras no chão (cada uma com a sua
    expressão e pose, olhando para as outras) e os objetos. No close, o rosto bem grande e a câmera devagar."""
    import fabrica_anim as FA
    fps = ca.fps
    base = cenario(ch.cenario, ch.noite)
    figs = ch.figuras
    xs = POS_X.get(len(figs), POS_X[4])
    vel = 0.5 if lento else 1.0                  # 3.3: câmera lenta nos momentos fortes
    for i in range(n):
        t = i / fps
        fase = int(t * 8 * vel) % FASES
        if ch.close:
            alvo = next((f for f in figs if f.nome == ch.close), figs[0] if figs else None)
            yield _quadro_close(base, alvo, t, n / fps, fase)
            continue
        z = 1.0 + 0.05 * (t / max(0.1, n / fps)) * (0.6 if lento else 1.0)
        fr = base if z <= 1.001 else _zoom(base, z, W / 2, Y_CHAO - 300)
        fr = fr.copy().convert("RGBA")
        for k, f in enumerate(figs):
            x = xs[k] if k < len(xs) else W / 2
            outros = [xs[j] for j in range(len(figs)) if j != k]
            olhar = "d" if outros and sum(outros) / len(outros) > x else ("e" if outros else "")
            virado = olhar == "e" and "bicho" in TIPOS.get(f.tipo, {})
            dx = 0.0
            if f.pose == "anda":
                dx = (1 - min(1.0, t / 1.6)) * (-140 if x < W / 2 else 140)
            elif f.pose == "corre":
                dx = (1 - min(1.0, t / 0.9)) * (-320 if x < W / 2 else 320)
            elif f.pose == "abraca" and len(figs) >= 2:
                dx = (40 if x < W / 2 else -40) * min(1.0, t / 0.8)
            alt = int(_altura(f.tipo) * z)
            im = personagem(f.tipo, f.variante, f.expr, f.pose, fase, olhar if "bicho" not in TIPOS.get(f.tipo, {})
                            else "", virado, alt)
            px = int(x + dx - im.width / 2)
            py = int(Y_CHAO + (z - 1) * 120 - im.height + 8)
            fr.alpha_composite(im, (max(-im.width, min(W, px)), py))
        for k, nome in enumerate(ch.objetos):
            tam = 200
            ic = FC.icone(nome, tam, int(t * 8) % 16)
            ox = W / 2 + (0 if len(ch.objetos) == 1 else (-150 if k == 0 else 150))
            oy = 660 + 12 * math.sin(t * 2.2 + k)
            e = FA.ease_out_back(min(1.0, t / 0.4))
            if e > 0.05:
                ic2 = ic.resize((max(1, int(tam * e)), max(1, int(tam * e))), Image.LANCZOS)
                fr.alpha_composite(ic2, (int(ox - ic2.width / 2), int(oy - ic2.height / 2)))
        yield fr.convert("RGB")


def _zoom(im: Image.Image, z: float, cx: float, cy: float) -> Image.Image:
    w2, h2 = W / z, H / z
    x0 = max(0.0, min(W - w2, cx - w2 / 2))
    y0 = max(0.0, min(H - h2, cy - h2 / 2))
    return im.resize((W, H), Image.BICUBIC, box=(x0, y0, x0 + w2, y0 + h2))


def _quadro_close(base: Image.Image, f: Figura | None, t: float, dur: float, fase: int) -> Image.Image:
    """O close no rosto: o fundo desfocado e o personagem bem grande, com a câmera chegando devagar."""
    fr = base.filter(ImageFilter.GaussianBlur(14)).convert("RGBA")
    fr.alpha_composite(Image.new("RGBA", (W, H), (10, 6, 20, 70)))
    if f is None:
        return fr.convert("RGB")
    bicho = "bicho" in TIPOS.get(f.tipo, {})
    z = 1.0 + 0.08 * min(1.0, t / max(0.5, dur))
    alt = int((1650 if bicho else 2500) * z)
    im = personagem(f.tipo, f.variante, f.expr, f.pose if f.pose != "anda" else "parado", fase, "", False, alt)
    # o rosto fica no terço de cima (a cabeça é a parte de cima da folha)
    cabeca_y = (0.30 if not TIPOS.get(f.tipo, {}).get("crianca") else 0.42) if not bicho else 0.62
    px = int(W / 2 - im.width / 2 - (im.width * 0.16 if bicho else 0))
    py = int(H * 0.40 - im.height * cabeca_y)
    fr.alpha_composite(im, (px, py))
    return fr.convert("RGB")


def com_titulo(quadros_: Iterator[Image.Image], titulo: str, ca: Any, dur: float) -> Iterator[Image.Image]:
    """O título da história no começo (o mesmo letreiro do Minuto, sem os apresentadores embaixo)."""
    import fabrica_letreiro as FLT
    try:
        fonte = str(ca.fonte or "")
        linhas, tam = FLT.quebrar((titulo or "").upper(), fonte, 960 * 0.92, 118, 56, 3)
        t = FLT.letreiro(linhas, fonte, tam, tuple(ca.destaque))
        k = min(1.0, 960 / t.width, 320 / t.height)
        if k < 1:
            t = t.resize((int(t.width * k), int(t.height * k)), Image.LANCZOS)
        pecas = (t, Image.new("RGBA", (1, 1), (0, 0, 0, 0)))
    except Exception:  # noqa: BLE001 — sem título, a cena sai igual
        yield from quadros_
        return
    for i, fr in enumerate(quadros_):
        T = i / ca.fps
        yield FLT.compor_titulo(fr, T, dur, pecas, y_topo=150) if T < dur else fr


# ======================================================================
#  O pedido para a IA (PROMPT_HISTORIA.txt, na pasta da Fábrica)
# ======================================================================
PROMPT_HISTORIA = """Este é o pedido que a Fábrica manda para a IA escrever um roteiro das Histórias animadas.
Pode editar à vontade: a Fábrica usa tudo o que estiver ABAIXO da linha de ====. Os campos entre [ ] são trocados
sozinhos: [TEMA] vira o assunto, [BIBLIOTECA] vira a lista de personagens desenhados, [GUIA_ROTEIRO] e
[GUIA_TITULO] viram os blocos do GUIA_DE_VIRALIZACAO.txt.
=====================================================================

Você é roteirista de "Histórias animadas", vídeos curtos (TikTok, Reels e Shorts) em português do Brasil: histórias
100% em desenho 2D, contadas por UM narrador, com tom emocional. Não há apresentadores nem laboratório.

Escreva um roteiro sobre: [TEMA]

ARCO (com começo, meio e fim, em 45 a 90 segundos)
1. GANCHO (1ª frase, até 12 palavras): o personagem e o desejo ou o problema dele, já no primeiro segundo.
2. OS OBSTÁCULOS crescem (2 a 4 cenas): cada um pior que o anterior.
3. A VIRADA (1 cena): o que muda tudo.
4. O FIM que emociona (alívio, saudade, orgulho ou surpresa) e uma ÚLTIMA FRASE curta que fica na cabeça.
   Antes do fim a Fábrica coloca sozinha o pedido para comentarem a PALAVRA (ou uma pergunta pessoal, como
   "você já viveu algo assim?").

FRASES
- Frases curtas, como quem conta uma história em voz alta. Nada de "Era uma vez" nem de "Você sabia".
- Uma palavra de destaque por fala, entre *asteriscos*.
- História REAL: só fatos que estão na fonte (escreva // FONTE: link no topo) e HISTORIA: real.
- História INVENTADA: escreva HISTORIA: inventada e nunca diga que aconteceu de verdade.
- Nada de violência mostrada, sangue nem tragédia recente; morte e doença só com delicadeza (saudade).

[GUIA_ROTEIRO]
[GUIA_TITULO]

FORMATO (obrigatório)
TITULO: título curto (até 50 caracteres, UMA palavra-chave em MAIÚSCULAS)
MODO: historias
HISTORIA: real ou inventada
PERSONAGENS: Nome = tipo | Nome = tipo     (os tipos da biblioteca abaixo; no máximo 4 personagens)
PICO: o número da cena mais forte (a câmera fica lenta nela)
PALAVRA: a palavra para comentar no fim

Depois, as cenas. Cada cena tem a linha da imagem (começando com ">") e a fala do narrador embaixo:
> cena: o cenário; quem aparece com a expressão e a ação; um objeto (se precisar)
Fala do narrador.

> close: Nome expressão          (close no rosto, câmera lenta: use nos 1 ou 2 momentos mais fortes)
Fala do narrador.

> pausa: 1.5                     (pausa dramática de 1 a 2 segundos depois da fala de antes; use no máximo 1)

Cenários: casa, rua, escola, hospital, praça, floresta (escreva "noite" para a cena de noite).
Expressões: feliz, triste, surpreso, assustado, chorando, emocionado, bravo, pensativo, dormindo.
Ações: anda, corre, acena, abraça, pula, senta, deita, aponta, abana (o rabo).
Objetos (desenhos prontos): carta, presente, coração, estrela, relógio, telefone, bola, livro, flor, casa,
dinheiro, foguete... (use poucos).

BIBLIOTECA DE PERSONAGENS (sempre os mesmos desenhos)
[BIBLIOTECA]

No fim, uma linha "POST:" e embaixo:
GANCHO: a 1ª frase
EXPLICACAO: a história numa frase (sem contar o fim)
PERGUNTA: uma pergunta pessoal (ex.: "Você já viveu algo assim?")
BUSCA: as palavras que alguém digitaria para achar essa história
TITULOS: 3 títulos separados por " | "

EXEMPLO DO FORMATO (só o começo)
TITULO: O cachorro que ESPERAVA na estação
MODO: historias
HISTORIA: inventada
PERSONAGENS: Caramelo = cachorro | Seu João = avô
PICO: 5
PALAVRA: SAUDADE

> cena: rua; Caramelo abana; Seu João feliz
Todo dia, às cinco da tarde, o Caramelo esperava o *Seu João* na esquina.

> cena: rua de noite; Caramelo triste
Um dia, o Seu João não *voltou*.
"""


def lista_biblioteca() -> str:
    return "\n".join(f"- {k}: {v['rotulo']}" for k, v in TIPOS.items())


def texto_prompt(base: Any) -> str:
    """O pedido das Histórias: o arquivo PROMPT_HISTORIA.txt da pasta (criado com o padrão na 1ª vez)."""
    from pathlib import Path
    arq = Path(base) / "PROMPT_HISTORIA.txt"
    try:
        if not arq.exists():
            arq.write_text(PROMPT_HISTORIA, encoding="utf-8")
        return arq.read_text(encoding="utf-8-sig")
    except OSError:
        return PROMPT_HISTORIA


def previa(destino: Any) -> None:
    """A folha da biblioteca: cada personagem em algumas expressões (para conferir que saem sempre iguais)."""
    tipos = list(TIPOS)
    exprs = ("neutro", "feliz", "triste", "chorando", "surpreso")
    cel_w, cel_h = 200, 300
    fol = Image.new("RGB", (cel_w * len(exprs) + 20, cel_h * len(tipos) + 20), (34, 28, 44))
    for i, tp in enumerate(tipos):
        for j, ex in enumerate(exprs):
            im = personagem(tp, 0, ex, "parado", 3, "", False, cel_h - 20)
            fol.paste(im, (10 + j * cel_w + (cel_w - im.width) // 2, 10 + i * cel_h), im)
    fol.save(destino, quality=90)
