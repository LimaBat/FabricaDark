#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
==================================================================
  FÁBRICA DARK — o elenco dos vídeos animados (2.2)

  Três personagens originais, com a personalidade da carga de cada um:
    P  Pedron   (o próton, +)   o otimista: tudo é incrível, tudo vai dar certo
    E  Elinton  (o elétron, −)  o pessimista: pequenininho, flutua, sempre espera o pior
    N  Neytron  (o nêutron, 0)  o estoico: calmo, neutro, mãos para trás, poucas palavras
  Só dois aparecem em cada vídeo, e a dupla muda de um vídeo para o outro (P+E, E+N, N+P...).

  As peças (corpo, olhos, sobrancelhas, bocas, braços) são desenhos em vetor já renderizados em
  bonecos/<nome>.png (+ .json com a posição de cada peça). Aqui só se monta o boneco com a expressão,
  a boca no ritmo da voz, o olhar, a piscada e a pose dos braços.
==================================================================
"""
from __future__ import annotations

import os
import json
import math
import re
from functools import lru_cache
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageEnhance
import fabrica_texto as FTX  # noqa: F401  (3.3: texto seguro e centralizado no Pillow)

PASTA = Path(os.environ.get("FABRICA_RAIZ") or Path(__file__).resolve().parent) / "bonecos"   # 3.4
CONTORNO = (43, 27, 56)

LETRAS = ("P", "E", "N")
CHAVE = {"P": "proton", "E": "eletron", "N": "neutron"}
NOME = {"P": "Pedron", "E": "Elinton", "N": "Neytron"}
PARTICULA = {"P": "próton", "E": "elétron", "N": "nêutron"}       # o que cada um é
SINAL = {"P": "+", "E": "−", "N": "0"}
COR = {"P": (255, 107, 93), "E": (71, 166, 255), "N": (168, 163, 153)}        # a cor do corpo
DESTAQUE = {"P": (255, 122, 107), "E": (96, 184, 255), "N": (142, 230, 193)}   # a palavra em destaque na legenda
COR_CLARA = {"P": (255, 196, 186), "E": (176, 222, 255), "N": (226, 221, 211)}
DUPLAS = (("P", "E"), ("E", "N"), ("N", "P"))                                 # a ordem do rodízio

EXPRESSOES = ("neutro", "feliz", "rindo", "surpreso", "assustado", "bravo", "triste", "pensativo", "confuso",
              "desanimado")

# expressão de cada um: olhos, sobrancelhas, boca (família e abertura mínima), pose dos braços, sinal em volta
# da cabeça, bochechas. A personalidade aparece aqui: o mesmo "feliz" é um sorrisão no Pedron, um sorriso
# meio sem graça no Elinton e um canto de boca no Neytron.
R = dict
ROSTOS: dict[str, dict[str, dict[str, Any]]] = {
    "P": {
        "neutro": R(olho="normal", sobr="alta", boca="sorriso", bmin=0, pose="baixo", extra="", boch=True),
        "feliz": R(olho="normal", sobr="muito_alta", boca="sorriso", bmin=2, pose="aberto", extra="brilho", boch=True),
        "rindo": R(olho="feliz", sobr="muito_alta", boca="gargalhada", bmin=1, pose="barriga", extra="haha", boch=True),
        "surpreso": R(olho="arregalado", sobr="muito_alta", boca="o", bmin=2, pose="cima", extra="exclamacao", boch=False),
        "assustado": R(olho="pavor", sobr="preocupada", boca="tremida", bmin=1, pose="cabeca2", extra="suor", boch=False),
        "bravo": R(olho="bravo", sobr="brava", boca="careta", bmin=0, pose="punho", extra="vapor", boch=False),
        "triste": R(olho="triste", sobr="triste", boca="triste", bmin=0, pose="baixo", extra="lagrima", boch=False),
        "pensativo": R(olho="normal", olhar="ci_d", sobr="pensativa", boca="pensando", bmin=0, pose="queixo",
                       extra="pontinhos", boch=False),
        "confuso": R(olho="normal", sobr="confusa", boca="ondulada", bmin=0, pose="cabeca", extra="interrogacao", boch=False),
        "desanimado": R(olho="triste", sobr="preocupada", boca="meh", bmin=0, pose="baixo", extra="", boch=False),
    },
    "E": {
        "neutro": R(olho="cansado", sobr="preocupada", boca="meh", bmin=0, pose="baixo", extra="", boch=False),
        "feliz": R(olho="cansado", sobr="alta", boca="sorriso", bmin=0, pose="baixo", extra="", boch=True),
        "rindo": R(olho="feliz", sobr="alta", boca="gargalhada", bmin=1, pose="barriga", extra="haha", boch=True),
        "surpreso": R(olho="arregalado", sobr="muito_alta", boca="o", bmin=2, pose="cima", extra="exclamacao", boch=False),
        "assustado": R(olho="pavor", sobr="preocupada", boca="tremida", bmin=1, pose="cabeca2", extra="suor", boch=False),
        "bravo": R(olho="bravo", sobr="brava", boca="careta", bmin=0, pose="punho", extra="vapor", boch=False),
        "triste": R(olho="triste", sobr="triste", boca="triste", bmin=0, pose="baixo", extra="nuvem", boch=False),
        "pensativo": R(olho="cansado", olhar="ci_e", sobr="pensativa", boca="pensando", bmin=0, pose="queixo",
                       extra="pontinhos", boch=False),
        "confuso": R(olho="normal", sobr="confusa", boca="ondulada", bmin=0, pose="ombros", extra="interrogacao", boch=False),
        "desanimado": R(olho="cansado", sobr="triste", boca="meh", bmin=0, pose="ombros", extra="", boch=False),
    },
    "N": {
        "neutro": R(olho="meio", sobr="reta", boca="reta", bmin=0, pose="atras", extra="", boch=False),
        "feliz": R(olho="meio", sobr="reta", boca="meio_sorriso", bmin=0, pose="atras", extra="", boch=False),
        "rindo": R(olho="feliz", sobr="reta", boca="sorriso", bmin=0, pose="atras", extra="heh", boch=True),
        "surpreso": R(olho="normal", sobr="cetica", boca="o", bmin=0, pose="atras", extra="", boch=False),
        "assustado": R(olho="normal", sobr="preocupada", boca="reta", bmin=0, pose="atras", extra="suor", boch=False),
        "bravo": R(olho="meio", sobr="brava", boca="reta", bmin=0, pose="cruzados", extra="", boch=False),
        "triste": R(olho="triste", sobr="reta", boca="triste", bmin=0, pose="baixo", extra="", boch=False),
        "pensativo": R(olho="meio", olhar="ci_e", sobr="pensativa", boca="reta", bmin=0, pose="queixo",
                       extra="pontinhos", boch=False),
        "confuso": R(olho="meio", sobr="cetica", boca="ondulada", bmin=0, pose="cruzados", extra="interrogacao", boch=False),
        "desanimado": R(olho="meio", sobr="reta", boca="reta", bmin=0, pose="atras", extra="", boch=False),
    },
}
# o gesto de quem está explicando (troca de vez em quando com a pose da expressão)
GESTO_FALA = {"P": ("aberto", "explica", "aponta_d"), "E": ("ombros", "explica", "baixo"), "N": ("explica", "atras")}


# ---------------------------------------------------------------- quem é quem no roteiro
_NOMES = {"pedron": "P", "elinton": "E", "neytron": "N", "neutron": "N", "neytrons": "N",
          "proton": "P", "protons": "P", "eletron": "E", "eletrons": "E", "neutrons": "N",
          "positivo": "P", "negativo": "E"}
PERSONALIDADE = {
    "P": "o otimista: animado, acha tudo incrível, sempre vê o lado bom e se empolga com a ciência",
    "E": "o pessimista: pequeno e meio cansado, sempre espera o pior e reclama com humor seco (mas aprende e às "
         "vezes se surpreende)",
    "N": "o estoico: calmo e neutro, fala pouco e com precisão; nada o abala (no máximo levanta uma sobrancelha)",
}
JEITO = {"P": 'o Pedron empolgado ("Que demais!", "Imagina só!")',
         "E": 'o Elinton desanimado ("Claro que ia dar errado...", "Ótimo. Era só o que faltava.")',
         "N": 'o Neytron calmo e direto ("Na verdade, é simples.", "Interessante.")'}


def _sem_acento(s: str) -> str:
    import unicodedata
    return "".join(ch for ch in unicodedata.normalize("NFD", s or "") if unicodedata.category(ch) != "Mn")


def letra(token: str, dupla: tuple[str, str] | None = None) -> str | None:
    """'P', 'Pedron', 'Próton', 'elinton', 'N'... -> 'P' | 'E' | 'N'. 'A'/'B' (roteiros antigos) viram o 1º/2º
    da dupla. O "e" minúsculo é a conjunção, não o Elinton."""
    t = str(token or "").strip().strip(",;.:!?()")
    if t in LETRAS:
        return t
    if t in ("A", "B"):
        return (dupla[0] if t == "A" else dupla[1]) if dupla else t
    s = _sem_acento(t).lower()
    if s in ("p", "n"):
        return s.upper()
    return _NOMES.get(s)


TRIO = ("P", "E", "N")                     # 3.3 (item 41): "ELENCO: trio" = os três apresentadores


def ler_dupla(texto: str) -> tuple[str, ...] | None:
    """'P E', 'PE', 'P+E', 'Pedron e Elinton' -> ('P', 'E'). None se não der dois personagens diferentes.
    3.3: 'trio', 'os três' ou 'P E N' -> ('P', 'E', 'N') (os três, na ordem escrita)."""
    t = str(texto or "").strip()
    if not t:
        return None
    if re.fullmatch(r"(?i)\s*(o\s+)?trio\s*|\s*(os\s+)?(tr[eê]s|3)\s*", t):
        return TRIO
    compacto = re.sub(r"[\s+,/&-]+", "", t).upper()
    if re.fullmatch(r"[PEN]{3}", compacto) and len(set(compacto)) == 3:
        return tuple(compacto)  # type: ignore[return-value]
    if re.fullmatch(r"[PEN]{2}", compacto):
        achadas = list(compacto)
    else:
        achadas = []
        for tok in re.split(r"[\s,;+/&]+", t):
            q = letra(tok)
            if q in LETRAS and q not in achadas:
                achadas.append(q)
    if len(achadas) >= 3 and len(set(achadas[:3])) == 3:          # 3.3: os três escritos por extenso
        return tuple(achadas[:3])  # type: ignore[return-value]
    if len(achadas) >= 2 and achadas[0] != achadas[1]:
        return achadas[0], achadas[1]
    return None


def dupla_do_rodizio(dupla: tuple[str, str] | None) -> int:
    """Em que posição do rodízio está a dupla (a ordem não importa). -1 se não está."""
    if not dupla:
        return -1
    for i, d in enumerate(DUPLAS):
        if set(d) == set(dupla):
            return i
    return -1


def completar_dupla(q: str) -> tuple[str, str]:
    """Só um personagem citado: a dupla do rodízio que começa com ele."""
    return next(d for d in DUPLAS if d[0] == q)


# quem fala, no começo da fala: "P: ...", "Elinton: ...", "Narrador: ..." (e "A:"/"B:" dos roteiros antigos)
RE_FALA = re.compile(r"^\s*(?:(P|E|N|A|B)\s*[:–—]|(A|B)\s*-|((?i:pedron|elinton|neytron|pr[oó]ton|el[eé]tron|n[eê]utron|"
                     r"narrador|narradora))\s*[:–—-])\s+(.+)$", re.S)


def fala_do_texto(texto: str) -> tuple[str | None, str]:
    """'E: Ótimo...' -> ('E', 'Ótimo...'); 'Narrador: ...' -> ('', '...'); sem prefixo -> (None, texto)."""
    m = RE_FALA.match(texto or "")
    if not m:
        return None, texto
    quem = m.group(1) or m.group(2) or m.group(3) or ""
    resto = m.group(4).strip()
    if _sem_acento(quem).lower().startswith("narrador"):
        return "", resto
    return (letra(quem) or quem), resto


class Rig:
    """As peças de um personagem (recortadas do atlas) e os pontos de referência."""

    def __init__(self, chave: str):
        info = json.loads((PASTA / f"{chave}.json").read_text(encoding="utf-8"))
        self.chave = chave
        self.nome = info["nome"]
        self.tela = tuple(info["tela"])
        self.escala = float(info["escala"])
        self.anc = info["ancoras"]
        with Image.open(PASTA / f"{chave}.png") as atlas0:
            atlas = atlas0.convert("RGBA")
        self.pecas: dict[str, tuple[Image.Image, tuple[int, int]]] = {}
        for nome, (x, y, w, h, ox, oy) in info["pecas"].items():
            self.pecas[nome] = (atlas.crop((x, y, x + w, y + h)), (ox, oy))

    def tem(self, nome: str) -> bool:
        return nome in self.pecas

    def colar(self, base: Image.Image, nome: str, dx: int = 0, dy: int = 0) -> None:
        p = self.pecas.get(nome)
        if p:
            im, (ox, oy) = p
            base.alpha_composite(im, (ox + dx, oy + dy))


@lru_cache(maxsize=3)
def rig(letra: str) -> Rig:
    return Rig(CHAVE[letra])


def rosto(letra: str, expr: str) -> dict[str, Any]:
    tab = ROSTOS[letra]
    return tab.get(expr) or tab["neutro"]


@lru_cache(maxsize=300)
def sprite(letra: str, expr: str, nivel: int = 0, piscando: bool = False, olhar: str = "", pose: str = "",
           apagado: bool = False) -> Image.Image:
    """O personagem montado (RGBA, na escala do atlas). nivel = abertura da boca 0..4.
    3.3: guarda no máximo 300 (cada um tem uns 4 MB; um vídeo usa uns 100). Eram 1500: depois de uns 15 vídeos
    seguidos, a Fábrica podia passar de 6 GB de memória."""
    rg = rig(letra)
    rs = rosto(letra, expr)
    pose = pose or rs["pose"]
    im = Image.new("RGBA", rg.tela, (0, 0, 0, 0))
    rg.colar(im, "pernas")
    if pose != "cruzados":
        rg.colar(im, f"braco_{pose}_tras")
    rg.colar(im, "corpo")
    rg.colar(im, "topete")
    if rs.get("boch"):
        rg.colar(im, "bochechas")
    tipo = rs["olho"]
    if piscando and tipo not in ("feliz",):
        rg.colar(im, "olho_fechado")
    elif tipo in ("feliz", "fechado"):
        rg.colar(im, f"olho_{tipo}")
    else:
        rg.colar(im, f"olho_{tipo}_{olhar or rs.get('olhar', 'c')}")
    rg.colar(im, f"sobr_{rs['sobr']}")
    nv = max(int(rs.get("bmin", 0)), min(4, int(nivel)))
    rg.colar(im, f"boca_{rs['boca']}_{nv}")
    if rg.tem("barba"):
        rg.colar(im, "barba", 0, int(nv * 3 * rg.escala))
    if pose == "cruzados":
        rg.colar(im, "braco_cruzados_frente")
    else:
        rg.colar(im, f"braco_{pose}_frente")
    if apagado:
        rgb = ImageEnhance.Brightness(im.convert("RGB")).enhance(0.84)
        rgb.putalpha(im.getchannel("A"))
        im = rgb
    return im


def sprite_escala(letra: str, expr: str, nivel: int, piscando: bool, olhar: str, pose: str, apagado: bool,
                  px_por_unidade: float) -> Image.Image:
    """O sprite já reduzido para o tamanho da cena (px por unidade de desenho).
    3.3: o sprite grande do close (até 12 MB cada, e com a câmera abrindo o tamanho muda a cada quadro) fica num
    guardado pequeno, separado do dos tamanhos de sempre."""
    if px_por_unidade / rig(letra).escala > 1.1:
        return _sprite_escala_grande(letra, expr, nivel, piscando, olhar, pose, apagado, px_por_unidade)
    return _sprite_escala(letra, expr, nivel, piscando, olhar, pose, apagado, px_por_unidade)


def _redimensionar_sprite(letra: str, expr: str, nivel: int, piscando: bool, olhar: str, pose: str, apagado: bool,
                          px_por_unidade: float) -> Image.Image:
    sp = sprite(letra, expr, nivel, piscando, olhar, pose, apagado)
    k = px_por_unidade / rig(letra).escala
    if abs(k - 1) < 0.01:
        return sp
    return sp.resize((max(1, round(sp.width * k)), max(1, round(sp.height * k))), Image.LANCZOS)


_sprite_escala = lru_cache(maxsize=64)(_redimensionar_sprite)
_sprite_escala_grande = lru_cache(maxsize=12)(_redimensionar_sprite)


def aura(letra: str) -> Image.Image | None:
    p = rig(letra).pecas.get("aura")
    return p[0] if p else None


# ---------------------------------------------------------------- sinais em volta da cabeça
def _estrela(d: ImageDraw.ImageDraw, x: float, y: float, r: float, cor: tuple) -> None:
    pts = []
    for i in range(8):
        a = math.pi / 4 * i
        rr = r if i % 2 == 0 else r * 0.32
        pts.append((x + rr * math.cos(a), y + rr * math.sin(a)))
    d.polygon(pts, fill=cor)


def efeito(fr: Image.Image, extra: str, cx: float, topo: float, raio: float, t: float, fonte: Any, lado: int,
           fonte_fn: Any = None) -> None:
    """!, ?, gota de suor, lágrima, vapor, brilhos, pontinhos, HA HA, heh, nuvem de chuva (o Elinton triste)."""
    if not extra:
        return
    d = ImageDraw.Draw(fr, "RGBA")
    k = raio / 200
    if extra in ("exclamacao", "interrogacao", "haha", "heh") and fonte_fn is not None:
        txt = {"exclamacao": "!", "interrogacao": "?", "haha": "HA HA", "heh": "heh"}[extra]
        tam = {"exclamacao": 120, "interrogacao": 120, "haha": 64, "heh": 52}[extra] * k
        e = min(1.0, t / 0.3)
        e = 1 + 2.70158 * (e - 1) ** 3 + 1.70158 * (e - 1) ** 2
        f = fonte_fn(fonte, max(10, int(tam * e)))
        x = cx + lado * 130 * k
        y = topo - 50 * k - 10 * math.sin(t * 6)
        cor = {"exclamacao": (255, 214, 64), "interrogacao": (130, 228, 255), "haha": (255, 236, 150),
               "heh": (214, 230, 226)}[extra]
        d.text((x, y), txt, font=f, fill=cor, anchor="mm", stroke_width=max(3, int(8 * k)), stroke_fill=CONTORNO)
    elif extra == "suor":
        y = topo + 70 * k + (t * 60 * k) % (50 * k)
        x = cx + lado * 150 * k
        r = 18 * k
        d.polygon([(x, y - 34 * k), (x - r, y), (x + r, y)], fill=(150, 220, 255, 235))
        d.ellipse([x - r, y - r, x + r, y + r], fill=(150, 220, 255, 235))
        d.ellipse([x - 7 * k, y - 8 * k, x, y - 1 * k], fill=(255, 255, 255, 220))
    elif extra == "lagrima":
        for s in (-1, 1):
            y = topo + 210 * k + (t * 90 * k + (0 if s < 0 else 40 * k)) % (90 * k)
            x = cx + s * 64 * k
            d.ellipse([x - 11 * k, y - 11 * k, x + 11 * k, y + 15 * k], fill=(150, 220, 255, 230))
    elif extra == "vapor":
        for i in range(3):
            fase = (t * 0.9 + i / 3) % 1.0
            r = (18 + 26 * fase) * k
            x = cx + (i - 1) * 80 * k
            y = topo - 10 * k - 120 * k * fase
            d.ellipse([x - r, y - r, x + r, y + r], fill=(235, 235, 240, int(200 * (1 - fase))))
    elif extra == "brilho":
        for i, (dx, dy) in enumerate(((-170, 10), (170, 30), (120, -80))):
            a = 0.5 + 0.5 * math.sin(t * 5 + i * 2.1)
            _estrela(d, cx + dx * k, topo + dy * k, (14 + 14 * a) * k, (255, 240, 170, int(110 + 140 * a)))
    elif extra == "pontinhos":
        n = int(t * 3) % 4
        for i in range(n):
            x = cx + lado * (110 + i * 46) * k
            yy = topo - (30 + i * 26) * k
            r = 13 * k
            d.ellipse([x - r, yy - r, x + r, yy + r], fill=(255, 255, 255, 230), outline=CONTORNO, width=max(2, int(4 * k)))
    elif extra == "nuvem":                                    # a nuvenzinha de chuva do Elinton
        x = cx + 6 * math.sin(t * 1.3)
        y = topo - 70 * k
        cor = (120, 132, 160, 245)
        for dx, dy, r in ((-46, 6, 30), (0, -10, 40), (46, 6, 30), (-20, 16, 28), (22, 16, 28)):
            d.ellipse([x + (dx - r) * k, y + (dy - r) * k, x + (dx + r) * k, y + (dy + r) * k], fill=cor)
        for i in range(6):
            fase = (t * 1.6 + i / 6) % 1.0
            gx = x + (-50 + i * 20) * k
            gy = y + (40 + 90 * fase) * k
            d.line([(gx, gy), (gx - 4 * k, gy + 16 * k)], fill=(150, 210, 255, int(230 * (1 - fase))), width=max(2, int(5 * k)))


def orbita(fr: Image.Image, cx: float, cy: float, raio: float, t: float, frente: bool) -> None:
    """As faíscas que giram embaixo do Elinton (ele flutua num anel de energia); as de trás passam atrás dele."""
    d = ImageDraw.Draw(fr, "RGBA")
    rx, ry, inc = raio * 1.32, raio * 0.24, math.radians(-6)
    ci, si = math.cos(inc), math.sin(inc)
    oy = cy + raio * 0.84

    def ponto(a: float) -> tuple[float, float]:
        x0, y0 = rx * math.cos(a), ry * math.sin(a)
        return cx + x0 * ci - y0 * si, oy + x0 * si + y0 * ci

    n = 16
    for k in range(2):
        cab = t * 2.6 + k * math.pi
        pts = [ponto(cab - j * 0.055) for j in range(n)]
        for j in range(n - 1):
            a = cab - j * 0.055
            if (math.sin(a) > 0) != frente:
                continue
            f = 1 - j / (n - 1)
            larg = max(1.0, raio * 0.07 * f)
            d.line([pts[j], pts[j + 1]], fill=(110, 225, 255, int(70 * f)), width=int(larg * 2.6))
            d.line([pts[j], pts[j + 1]], fill=(225, 250, 255, int(235 * f)), width=int(max(1, larg)))
        if (math.sin(cab) > 0) == frente:
            x, y = pts[0]
            r = raio * 0.055
            d.ellipse([x - r * 2.4, y - r * 2.4, x + r * 2.4, y + r * 2.4], fill=(110, 225, 255, 70))
            d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 255, 250))
