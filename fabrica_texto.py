"""3.3: texto seguro e centralizado em tudo o que a Fábrica desenha com o Pillow (itens 2, 7 e 8).

- `seguro(texto, fonte)`: troca a letra ou o símbolo que a fonte não tem por um equivalente que ela tem
  ("‑" vira "-", "℃" vira "°C", "Á" vira "A" se faltar o acento...). Nunca deixa sair um quadradinho e nunca
  apaga uma letra com acento que a fonte tem. Não depende do fontTools (o PC não tem): confere desenhando a letra
  e comparando com o desenho da letra que falta.
- `instalar()`: liga essa troca no próprio Pillow (FreeTypeFont), assim o mapa, a lousa, as cenas, os selos, o
  letreiro e a capa passam todos por ela, sem precisar lembrar em cada desenho.
- `limpar_roteiro(texto)`: na leitura do roteiro, espaços especiais viram espaço comum e as aspas curvas, os
  hífens especiais e as reticências viram as versões que as fontes têm.
- `caixa_tinta` / `origem_centrada` / `origens_bloco`: centralizam pela tinta de verdade (o desenho das letras),
  e não pela caixa da fonte (que guarda espaço para acentos e letras que descem e deixa as MAIÚSCULAS baixas).
"""
from __future__ import annotations

import os
import threading
import unicodedata
from functools import lru_cache
from typing import Any

try:                                   # (o leitor de roteiro usa este módulo antes de o Pillow estar instalado)
    from PIL import Image, ImageDraw, ImageFont
except Exception:  # noqa: BLE001
    Image = ImageDraw = ImageFont = None  # type: ignore[assignment]

# ------------------------------------------------------------------ trocas (do mais parecido para o mais simples)
ESPACOS = {" ", " ", " ", " ", " ", " ", " ", " ", " ", " ",
           " ", " ", " ", " ", "　", " "}
INVISIVEIS = {"​", "‌", "‍", "⁠", "﻿", "­", "‎", "‏"}

TROCAS: dict[str, str] = {
    # traços e sinais de menos
    "‐": "-", "‑": "-", "‒": "-", "–": "-", "—": "-", "―": "-", "−": "-",
    "⁃": "-", "﹣": "-", "－": "-",
    # aspas e apóstrofos
    "“": '"', "”": '"', "„": '"', "‟": '"', "«": '"', "»": '"', "″": '"',
    "‘": "'", "’": "'", "‚": "'", "‛": "'", "′": "'", "´": "'", "`": "'",
    # reticências e pontos
    "…": "...", "·": ".", "•": ".", "⋅": ".", "∙": ".",
    # contas e setas
    "×": "x", "✕": "x", "✖": "x", "÷": "/", "⁄": "/", "∕": "/",
    "≈": "~", "∼": "~", "≃": "~", "→": ">", "←": "<", "↑": "^", "↓": "v",
    "⇒": "=>", "➡": ">", "➜": ">", "➔": ">", "±": "+-", "≠": "=/",
    "≤": "<=", "≥": ">=", "∞": "infinito", "√": "raiz ", "✓": "V", "✔": "V",
    "✗": "X", "✘": "X",
    # graus, ordinais, potências e frações
    "℃": "°C", "℉": "°F", "°": "º", "º": "o", "ª": "a", "˚": "°",
    "¹": "1", "²": "2", "³": "3", "⁰": "0", "⁴": "4", "⁵": "5", "⁶": "6",
    "⁷": "7", "⁸": "8", "⁹": "9", "⁻": "-", "⁺": "+",
    "₀": "0", "₁": "1", "₂": "2", "₃": "3", "₄": "4", "₅": "5", "₆": "6",
    "₇": "7", "₈": "8", "₉": "9",
    "½": "1/2", "¼": "1/4", "¾": "3/4", "⅓": "1/3", "⅔": "2/3", "⅛": "1/8",
    # letras gregas e unidades (quando a fonte não tem)
    "Ω": "Ohm", "Ω": "Ohm", "ω": "omega", "Δ": "Delta", "δ": "delta", "α": "alfa",
    "β": "beta", "γ": "gama", "λ": "lambda", "μ": "u", "µ": "u", "π": "pi",
    "σ": "sigma", "θ": "teta", "φ": "fi", "Σ": "Soma",
    # moedas e marcas
    "€": "EUR", "£": "GBP", "¥": "JPY", "™": "", "®": "", "©": "(c)",
    "☉": "",                       # ☉ (massa solar): some sem deixar quadradinho
}

_LOCAL = threading.local()


def _chave_fonte(fonte: Any) -> Any:
    if isinstance(fonte, (str, os.PathLike)):
        return str(fonte)
    p = getattr(fonte, "path", None)
    if isinstance(p, (str, os.PathLike)):
        return str(p)
    try:
        return ("sem_caminho",) + tuple(fonte.getname())
    except Exception:  # noqa: BLE001
        return ("sem_caminho", id(fonte))


@lru_cache(maxsize=64)
def _fonte_teste(chave: Any) -> Any:
    try:
        if isinstance(chave, str) and chave:
            return ImageFont.truetype(chave, 44)
    except Exception:  # noqa: BLE001
        pass
    return None


def _desenho(fonte: Any, ch: str) -> bytes:
    _LOCAL.dentro = True
    try:
        tam = int(getattr(fonte, "size", 44) or 44)
        lado = int(tam * 2.4) + 24
        im = Image.new("L", (lado, lado), 0)
        ImageDraw.Draw(im).text((12, 12), ch, font=fonte, fill=255)
        return im.tobytes()
    finally:
        _LOCAL.dentro = False


_CACHE_GLIFO: dict[tuple, bool] = {}


def tem_glifo(fonte: Any, ch: str) -> bool:
    """A fonte tem o desenho desta letra? (compara com o quadradinho da letra que falta; sem fontTools)."""
    if not ch or (ch.isascii() and ch.isprintable()):
        return True
    chave = (_chave_fonte(fonte), ch)
    r = _CACHE_GLIFO.get(chave)
    if r is not None:
        return r
    f = fonte
    if isinstance(fonte, (str, os.PathLike)):
        f = _fonte_teste(str(fonte))
    if f is None or Image is None:
        r = ch.isascii()
    else:
        try:
            r = _desenho(f, ch) != _desenho(f, "\U0010FFFD")
        except Exception:  # noqa: BLE001
            r = True
    _CACHE_GLIFO[chave] = r
    return r


def _troca(fonte: Any, ch: str, prof: int = 0) -> str:
    if ch in INVISIVEIS:
        return ""
    if ch in ESPACOS:
        return " "
    if tem_glifo(fonte, ch):
        return ch
    if prof < 3 and ch in TROCAS:
        return "".join(_troca(fonte, c, prof + 1) for c in TROCAS[ch])
    base = unicodedata.normalize("NFD", ch)
    letra = "".join(c for c in base if not unicodedata.combining(c))
    if letra and letra != ch and all(tem_glifo(fonte, c) for c in letra):
        return letra                                   # "Á" sem o acento (nunca apagar a letra)
    if unicodedata.category(ch).startswith("M"):
        return ""                                      # acento solto
    if ch.isspace():
        return " "
    return ""                                          # emoji, símbolo raro: some sem deixar quadradinho


def seguro(texto: Any, fonte: Any) -> Any:
    """O texto só com o que a fonte sabe desenhar (o resto vira um equivalente; nada de quadradinho)."""
    if not isinstance(texto, str) or texto.isascii() or getattr(_LOCAL, "dentro", False):
        return texto
    return "".join(ch if (ch.isascii() and (ch.isprintable() or ch in "\n\t")) else _troca(fonte, ch) for ch in texto)


_ORIGINAIS: dict[str, Any] = {}


def instalar() -> None:
    """Liga o `seguro` dentro do Pillow: todo texto desenhado ou medido com uma fonte TrueType passa por ele."""
    if ImageFont is None or getattr(ImageFont.FreeTypeFont, "_fabrica_seguro", False):
        return
    for nome in ("getmask2", "getmask", "getbbox", "getlength"):
        orig = getattr(ImageFont.FreeTypeFont, nome, None)
        if orig is None:
            continue
        _ORIGINAIS[nome] = orig

        def novo(self: Any, text: Any, *a: Any, _orig: Any = orig, **k: Any) -> Any:
            return _orig(self, seguro(text, self), *a, **k)
        novo.__name__ = nome
        novo.__doc__ = orig.__doc__
        setattr(ImageFont.FreeTypeFont, nome, novo)
    ImageFont.FreeTypeFont._fabrica_seguro = True  # type: ignore[attr-defined]


# ------------------------------------------------------------------ na leitura do roteiro
_ROTEIRO = {"‑": "-", "‐": "-", "‒": "-", "…": "...", "“": '"', "”": '"',
            "„": '"', "«": '"', "»": '"', "‘": "'", "’": "'", "‚": "'",
            "′": "'", "″": '"', "℃": "°C", "℉": "°F", "˚": "°"}


def limpar_roteiro(texto: str) -> str:
    """Espaços especiais (fino, sem quebra...) viram espaço comum; os invisíveis somem; aspas curvas, hífens
    especiais, reticências e "℃" viram as versões que todas as fontes têm. O travessão (—) e o traço (–) ficam:
    a voz faz a pausa e a legenda/desenho trocam se a fonte não tiver."""
    if not texto or texto.isascii():
        return texto
    out = []
    for ch in texto:
        if ch in INVISIVEIS:
            continue
        if ch in ESPACOS:
            out.append(" ")
        else:
            out.append(_ROTEIRO.get(ch, ch))
    return "".join(out)


# ------------------------------------------------------------------ centralizar pela tinta (item 2)
@lru_cache(maxsize=4096)
def _tinta(chave: Any, fonte: Any, texto: str, contorno: int) -> tuple[int, int, int, int] | None:
    d0 = ImageDraw.Draw(Image.new("L", (4, 4)))
    x0, y0, x1, y1 = d0.textbbox((0, 0), texto, font=fonte, anchor="la", stroke_width=contorno)
    pad = 8 + contorno
    w, h = int(x1 - x0) + 2 * pad, int(y1 - y0) + 2 * pad
    if w <= 2 * pad or h <= 2 * pad:
        return None
    im = Image.new("L", (w, h), 0)
    ImageDraw.Draw(im).text((pad - x0, pad - y0), texto, font=fonte, fill=255, anchor="la", stroke_width=contorno,
                            stroke_fill=255)
    bb = im.point(lambda v: 255 if v > 40 else 0).getbbox()
    if not bb:
        return None
    return (bb[0] - (pad - x0), bb[1] - (pad - y0), bb[2] - (pad - x0), bb[3] - (pad - y0))


def caixa_tinta(texto: str, fonte: Any, contorno: int = 0) -> tuple[int, int, int, int] | None:
    """A caixa da tinta do texto (x0, y0, x1, y1) em relação ao ponto onde ele é desenhado com anchor="la"."""
    if not texto or not texto.strip():
        return None
    return _tinta((_chave_fonte(fonte), getattr(fonte, "size", 0)), fonte, seguro(texto, fonte), int(contorno))


def origem_centrada(texto: str, fonte: Any, cx: float, cy: float, contorno: int = 0) -> tuple[float, float]:
    """Onde desenhar o texto (com anchor="la") para o MEIO DA TINTA cair em (cx, cy)."""
    cx_ = caixa_tinta(texto, fonte, contorno)
    if not cx_:
        return cx, cy
    x0, y0, x1, y1 = cx_
    return cx - (x0 + x1) / 2, cy - (y0 + y1) / 2


def origens_bloco(linhas: list[str], fonte: Any, cx: float, cy: float, entrelinha: float,
                  contorno: int = 0) -> list[tuple[float, float]]:
    """Várias linhas centradas: cada uma no meio na horizontal e o bloco todo (da tinta da 1ª à da última) no meio
    na vertical. `entrelinha` = distância entre as linhas de base."""
    if not linhas:
        return []
    caixas = [caixa_tinta(li, fonte, contorno) for li in linhas]
    topo = min((c[1] + i * entrelinha for i, c in enumerate(caixas) if c), default=0)
    fundo = max((c[3] + i * entrelinha for i, c in enumerate(caixas) if c), default=0)
    y_base = cy - (topo + fundo) / 2
    saida = []
    for i, c in enumerate(caixas):
        x = cx - ((c[0] + c[2]) / 2 if c else 0)
        saida.append((x, y_base + i * entrelinha))
    return saida


instalar()
