#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
==================================================================
  FÁBRICA DARK — os vídeos animados da parte "E se...?" (2.2)

  O elenco (fabrica_elenco): Pedron (P, o próton, +, otimista), Elinton (E, o elétron, −, pessimista) e
  Neytron (N, o nêutron, 0, estoico).
  Só dois aparecem em cada vídeo (BONECOS: P E no topo do roteiro); sem isso, a dupla muda a cada vídeo.

  Quem fala vem no começo da fala:  "P: E se a Lua sumisse?"   (sem letra = o narrador)

  Tipos de cena (planos):
    > lab: P surpreso, E desanimado     os dois conversando no laboratório (a legenda fica na lousa)
    > cena: espaço; lua some            cena animada na tela toda, SEM os personagens (a voz de quem fala por
                                        cima; sem letra, o narrador explicando ou dando um exemplo)
    > experimento: ímã | atrai clipes   quem fala faz o experimento na bancada e o outro reage
    > lousa: TÍTULO | terra -> sol | 1.700 km/h
                                        3.0: zoom na lousa, a explicação escrita a giz e a mão de quem fala
                                        apontando (fabrica_lousa). A fala sem dono (o antigo narrador) vem para cá.
    > meme: chocado | NINGUÉM ESPERAVA  o personagem bem grande com o texto do meme (3.0: só com [elenco] memes)
  Roteiros antigos continuam valendo: "> boneco: A surpreso" vira o laboratório (A = o 1º da dupla, B = o 2º) e
  "> boneco: B | cena: ..." vira a cena animada com a voz do 2º.
==================================================================
"""
from __future__ import annotations

import array
import math
import random
import re
import wave
from functools import lru_cache
from pathlib import Path
from typing import Any, Iterator

from PIL import Image, ImageDraw, ImageFont, ImageOps

import fabrica as F
import fabrica_anim as FA
import fabrica_elenco as FE
import fabrica_texto as FTX  # noqa: F401  (3.3: texto seguro e centralizado no Pillow)

W, H = FA.W, FA.H
CONTORNO = FE.CONTORNO
EXPRESSOES = FE.EXPRESSOES
SINONIMOS = {"curioso": "pensativo", "curiosa": "pensativo", "animado": "feliz", "animada": "feliz", "alegre": "feliz",
             "sorrindo": "feliz", "gargalhando": "rindo", "chocado": "surpreso", "chocada": "surpreso",
             "espantado": "surpreso", "espantada": "surpreso", "surpresa": "surpreso", "medo": "assustado",
             "assustada": "assustado", "apavorado": "assustado", "apavorada": "assustado", "nervoso": "assustado",
             "preocupado": "assustado", "irritado": "bravo", "irritada": "bravo", "brava": "bravo", "raiva": "bravo",
             "chorando": "triste", "pensando": "pensativo", "pensativa": "pensativo", "duvida": "confuso",
             "confusa": "confuso", "cetico": "confuso", "serio": "neutro", "seria": "neutro", "normal": "neutro",
             "calmo": "neutro", "sereno": "neutro", "explicando": "feliz", "orgulhoso": "feliz", "orgulhosa": "feliz",
             "otimista": "feliz", "empolgado": "feliz", "impressionado": "surpreso", "impressionada": "surpreso",
             "pessimista": "desanimado", "entediado": "desanimado", "cansado": "desanimado", "chateado": "desanimado"}
PLANOS = ("lab", "cena", "experimento", "meme", "lousa", "mapa")
TIPOS_LAB = ("boneco", "lab")

# quem ouve reage do seu jeito ao que o outro sente
REACAO: dict[str, dict[str, str]] = {
    "P": {"surpreso": "surpreso", "assustado": "surpreso", "rindo": "rindo", "triste": "triste", "bravo": "confuso",
          "desanimado": "feliz", "_": "feliz"},
    "E": {"surpreso": "assustado", "assustado": "assustado", "rindo": "feliz", "feliz": "desanimado",
          "triste": "triste", "bravo": "assustado", "_": "neutro"},
    "N": {"rindo": "feliz", "assustado": "neutro", "surpreso": "neutro", "confuso": "pensativo", "_": "neutro"},
}


def expressao(texto: str) -> str:
    t = F.sem_acento(str(texto or "")).lower().strip()
    if t in EXPRESSOES:
        return t
    return SINONIMOS.get(t, "")


def interpretar(dados: str, cfg: F.Cfg | None = None, dupla: tuple[str, str] = ("P", "E"),
                falante: str | None = None) -> dict:
    """'P surpreso, E desanimado | cena: ... | experimento: ...' ->
    {"fala": "P", "expr": {"P": ..., "E": ...}, "cena": ..., "experimento": ..., "ilustracao": ...}"""
    partes = [p.strip() for p in str(dados or "").split("|")]
    principal, ilus, cena, exp = partes[0], "", "", ""
    for p in partes[1:]:
        mc = re.match(r"^(cena|anima[cç][aã]o|anim|quadro)\s*:\s*(.*)$", p, re.I)
        me = re.match(r"^(experimento|experi[eê]ncia)\s*:\s*(.*)$", p, re.I)
        mi = re.match(r"^(ilustra[cç][aã]o|desenho|ia|imagem|3d)\s*:\s*(.+)$", p, re.I)
        if mc:
            cena = mc.group(2).strip() or "auto"
        elif me:
            exp = me.group(2).strip() or "bequer"
        elif mi:
            ilus = mi.group(2).strip()
        elif p and not ilus:
            ilus = p
    fala, expr = "", {q: "" for q in dupla}
    atual = ""
    for tok in re.split(r"[\s,;]+", principal):
        if not tok:
            continue
        q = FE.letra(tok, dupla)
        if q in dupla:
            atual = q
            fala = fala or q
            continue
        ex = expressao(tok)
        if ex:
            alvo = atual or (falante if falante in dupla else "") or dupla[0]
            if not expr.get(alvo):
                expr[alvo] = ex
    if falante is not None:
        fala = falante if falante in dupla else ("" if falante == "" else fala)
    elif not fala:
        fala = dupla[0]
    # quem não recebeu expressão: a do jeito dele (e quem ouve reage ao que o outro sente)
    for q in dupla:
        if expr.get(q):
            continue
        if q == fala or not fala:
            expr[q] = "neutro"
        else:
            tab = REACAO.get(q, {})
            expr[q] = tab.get(expr.get(fala) or "neutro", tab.get("_", "neutro"))
    return {"fala": fala, "expr": expr, "ilustracao": ilus, "cena": cena, "experimento": exp}


def dupla_de(r: Any) -> tuple[str, str]:
    d = getattr(r, "dupla", None)
    return tuple(d) if d else FE.DUPLAS[0]  # type: ignore[return-value]


def falante_padrao(c: Any, r: Any) -> str:
    """Quem fala numa cena sem "P:" no começo: no laboratório e no meme, o primeiro citado (ou o 1º da dupla);
    no experimento, quem faz; nas cenas animadas, o narrador."""
    dupla = dupla_de(r)
    spec = (c.midia or "").strip()
    tipo, termos, _ = F.interpretar_midia(spec) if spec not in ("", "@titulo") else ("", "", 1)
    if tipo in TIPOS_LAB or tipo == "meme":
        info = interpretar(termos if tipo in TIPOS_LAB else "", None, dupla)
        if tipo in TIPOS_LAB and (info["cena"] or info["experimento"]):
            # "boneco: B | cena: ..." (2.1): quem é citado fala por cima da cena
            return info["fala"]
        return info["fala"] or dupla[0]
    if tipo == "experimento":
        for tok in re.split(r"[\s,;|]+", termos or ""):
            q = FE.letra(tok, dupla)
            if q in dupla:
                return q
        return dupla[0]
    return ""


def so_animacao(ctx: Any) -> bool:
    """Parte E se...?: só animação (sem foto nem desenho de IA)."""
    return F.tem_elenco(getattr(ctx, "modo", ""))


# ---------------------------------------------------------------- som -> boca
def envelope(wav: Path, inicio: float, n: int, fps: int) -> list[float]:
    """A "altura" da voz em cada quadro da cena (0..1), para a boca abrir no ritmo da fala."""
    vals = [0.0] * n
    try:
        with wave.open(str(wav), "rb") as w:
            taxa, canais, larg = w.getframerate(), w.getnchannels(), w.getsampwidth()
            if larg != 2:
                return vals
            w.setpos(min(w.getnframes(), max(0, int(inicio * taxa))))
            por_quadro = taxa / fps
            bruto = w.readframes(int(n * por_quadro) + 1)
    except (OSError, wave.Error, EOFError):
        return vals
    a = array.array("h")
    a.frombytes(bruto[: len(bruto) // 2 * 2])
    passo = max(1, canais * 6)
    pq = int(por_quadro) * canais
    for i in range(n):
        ini = i * pq
        trecho = a[ini: ini + pq: passo]
        if trecho:
            vals[i] = math.sqrt(sum(x * x for x in trecho) / len(trecho)) / 32768
    if not any(vals):
        return vals
    topo = sorted(vals)[int(len(vals) * 0.92)] or max(vals)
    suave, ant = [], 0.0
    for v in vals:
        v = min(1.0, v / (topo or 1))
        ant = ant * 0.35 + v * 0.65
        suave.append(ant)
    return suave


def nivel_boca(v: float) -> int:
    return 0 if v < 0.12 else 1 if v < 0.3 else 2 if v < 0.52 else 3 if v < 0.75 else 4


# ---------------------------------------------------------------- ligação com a Fábrica
def _palavra_chave(texto: str) -> str:
    m = re.search(r"\*([^*]+)\*", texto or "")
    if m:
        return m.group(1).strip()
    pal = [w for w in re.findall(r"[A-Za-zÀ-ú0-9.,%]+", texto or "") if len(w) > 4]
    return max(pal, key=len) if pal else ""


def resolver_cena(c: Any, tipo: str, termos: str, r: Any, cfg: F.Cfg, ctx: Any) -> None:
    """Chamado por fabrica.resolver_midia para as cenas do elenco: decide o plano (laboratório, cena animada,
    experimento ou meme) e guarda o que o desenho precisa."""
    import fabrica_cenas as FC
    import fabrica_lab as FL
    dupla = dupla_de(r)
    c.tipo_midia = "anim"
    c.ilustracao = None
    falante = c.falante if c.falante in dupla else ("" if getattr(c, "narrador", False) else None)
    anterior = getattr(ctx, "plano_anterior", "")
    c.plano_anterior = anterior
    if tipo in ("passo", "construir", "rodada"):              # 3.3: as cenas próprias dos formatos
        import fabrica_formatos as FFMT
        info_f = FFMT.interpretar_cena(tipo, termos)
        c.formato_info = info_f
        if tipo == "passo":                                   # o passo é uma cena animada (a placa vem por cima)
            tipo, termos = "cena", info_f.get("cena") or "auto"
        else:
            q = c.falante if c.falante in dupla else (falante_padrao(c, r) if falante is None else "")
            q = q if q in dupla else dupla[0]
            c.falante, c.narrador = q, False
            c.exprs = interpretar("", cfg, dupla, q)["expr"]
            c.cor_legenda = FE.DESTAQUE.get(q) if cfg.b("elenco", "cor_por_personagem", True) else None
            c.anim, c.anim_dados = tipo, termos
            c.y_legenda = None
            if tipo == "construir":                           # cada passo acrescenta uma peça ao mesmo cenário
                pecas = list(getattr(ctx, "pecas_construir", None) or [])
                pecas.append(info_f)
                ctx.pecas_construir = pecas
                c.pecas = list(pecas)
            ctx.cena2d_anterior = None
            ctx.plano_anterior = tipo
            return
    if tipo == "meme":
        partes = [p.strip() for p in termos.split("|", 1)]
        desc, texto = partes[0], (partes[1] if len(partes) > 1 else "")
        c.anim, c.anim_dados = "meme", texto or _palavra_chave(c.texto)
        c.expr_meme = _expr_do_texto(desc + " " + texto)
        c.quem_meme = c.falante if c.falante in dupla else dupla[0]
        ctx.plano_anterior = "meme"
        return
    if tipo == "lousa":                       # 3.0: a lousa de perto (sempre com um dos dois explicando)
        q = c.falante if c.falante in dupla else dupla[0]
        c.falante, c.narrador = q, False
        c.exprs = interpretar("", cfg, dupla, q)["expr"]
        c.cor_legenda = FE.DESTAQUE.get(q) if cfg.b("elenco", "cor_por_personagem", True) else None
        c.anim, c.anim_dados = "lousa", termos
        c.y_legenda = FL.Y_LEGENDA_ABERTURA     # embaixo da explicação
        ctx.cena2d_anterior = None
        ctx.plano_anterior = "lousa"
        return
    if tipo == "mapa":                        # 3.2: o mapa do desenho (as coisas da fala em cima do mapa)
        c.falante = falante if falante in dupla else (c.falante if c.falante in dupla else "")
        c.exprs = interpretar("", cfg, dupla, c.falante or None)["expr"]
        c.cor_legenda = FE.DESTAQUE.get(c.falante) if (c.falante and cfg.b("elenco", "cor_por_personagem", True)) \
            else None
        c.anim, c.anim_dados = "mapa_desenho", termos
        c.y_legenda = None
        ctx.cena2d_anterior = None
        ctx.plano_anterior = "mapa"
        return
    if tipo == "cena":
        info = {"fala": falante or "", "expr": {}, "cena": termos or "auto", "experimento": "", "ilustracao": ""}
    elif tipo == "experimento":
        info = interpretar("", cfg, dupla, falante if falante is not None else falante_padrao(c, r))
        info["experimento"] = termos or "bequer"
    else:
        info = interpretar(termos, cfg, dupla, falante)
    c.falante = info["fala"] if info["fala"] in dupla else ""
    c.exprs = info["expr"]
    c.cor_legenda = FE.DESTAQUE.get(c.falante) if cfg.b("elenco", "cor_por_personagem", True) else None
    if info["cena"]:                                            # cena animada na tela toda, sem os personagens
        pedido = info["cena"] if info["cena"] not in ("", "auto") else ""
        expr_f = (info["expr"] or {}).get(c.falante, "") if c.falante else ""
        c.cena2d = FC.interpretar(pedido, c.texto, expr_f, "")
        if cfg.b("elenco", "cena_completa", True):        # 3.2: o que a fala cita e a cena esqueceu
            c.cena2d = FC.completar(c.cena2d, c.texto)
        FC.ajustar_ondas(c.cena2d, pedido + " " + (c.texto or ""))   # 3.9: a onda do assunto (som, luz, rádio...)
        lugar = getattr(ctx, "lugar_anterior", "")       # 3.7: a cena sem lugar continua no lugar da cena de antes
        if c.cena2d.cenario == "fundo" and lugar and cfg.b("elenco", "lugar_continuo", True):
            c.cena2d.cenario = lugar
        elif c.cena2d.cenario != "fundo":
            ctx.lugar_anterior = c.cena2d.cenario
        ant = getattr(ctx, "cena2d_anterior", None)
        c.quadro_novo = anterior != "cena" or ant is None or ant.chave() != c.cena2d.chave()
        # 3.8: a fala de antes era uma cena no mesmo lugar: esta continua dela (o que fica desliza, o que sai some)
        prev = getattr(ctx, "cena_obj_anterior", None)
        c.cena_antes = prev if (anterior == "cena" and ant is not None and prev is not None and c.quadro_novo
                                and ant.cenario == c.cena2d.cenario and cfg.b("elenco", "transicao_suave", True)) \
            else None
        c.continua_cena = c.cena_antes is not None or (anterior == "cena" and not c.quadro_novo)
        ctx.cena2d_anterior = c.cena2d
        ctx.cena_obj_anterior = c
        c.anim, c.anim_dados = "cena", info["cena"]
        c.y_legenda = None
        ctx.plano_anterior = "cena"
        return
    ctx.cena2d_anterior = None
    if info["experimento"]:
        import fabrica_experimentos as FX
        c.experimento = FX.interpretar(info["experimento"])
        if not c.experimento.detalhe:                 # 3.3: sem detalhe, o experimento mostra o que a fala diz
            det = FX.detalhe_da_fala(c.experimento.nome, c.texto)
            if det:
                c.experimento = FX.Experimento(c.experimento.nome, det)
        c.anim, c.anim_dados = "experimento", info["experimento"]
        c.y_legenda = FL.Y_LEGENDA_EXPERIMENTO
        c.falante = c.falante or (falante_padrao(c, r) if falante is None else "")
        ctx.plano_anterior = "experimento"
        return
    c.anim, c.anim_dados = "boneco", termos
    # 2.3: na abertura a lousa mostra a logo, o título e a dupla: a legenda vai para a frente da bancada
    c.y_legenda = FL.Y_LEGENDA_ABERTURA if getattr(c, "lousa_abertura", False) else FL.Y_LEGENDA_LAB
    ctx.plano_anterior = "lab"


def _fonte_fn(fonte: Any):
    def fn(_f: Any, tam: int) -> Any:
        return FA.fonte(fonte, tam)
    return fn


def renderizar(c: Any, n: int, ca: FA.Ctx, saida: Path, efeitos_vf: str, trab: Path, cfg: F.Cfg,
               primeira: bool) -> None:
    """Gera o clipe da cena (mp4)."""
    import fabrica_experimentos as FX
    import fabrica_lab as FL
    d0 = tuple(getattr(ca, "dupla", None) or FE.DUPLAS[0])
    dupla: tuple = tuple(str(q) for q in d0[:3]) if len(d0) >= 2 else FE.DUPLAS[0]     # 3.3: ou o trio (item 41)
    fala = c.falante if c.falante in dupla else ""
    env = envelope(trab / "narracao.wav", c.inicio, n, ca.fps) if fala else [0.0] * n
    fn = _fonte_fn(ca.fonte)
    FX.usar_fonte(lambda tam: FA.fonte(ca.fonte, tam))
    semente = ca.semente * 13 + c.num
    exprs = getattr(c, "exprs", None) or {q: "neutro" for q in dupla}
    c.sfx_bonecos = []
    if c.anim == "meme":
        quadros: Iterator[Image.Image] = quadros_meme(c.anim_dados, n, ca, getattr(c, "quem_meme", dupla[0]),
                                                      getattr(c, "expr_meme", "surpreso"), env if fala else
                                                      envelope(trab / "narracao.wav", c.inicio, n, ca.fps))
        c.sfx_bonecos = [("impacto", 0.0, None, 0.8)]
    elif c.anim == "cena":
        quadros = quadros_cena(c, n, ca, cfg, fala, primeira or getattr(c, "quadro_novo", True))
        if getattr(ca, "selo_numero", True):
            quadros = com_selo(quadros, c, ca, n)
        if fala and cfg.b("elenco", "rosto_nas_cenas", True):      # 3.3: o rosto de quem fala no canto
            quadros = com_rosto(quadros, c, fala, exprs.get(fala, "neutro"), env, ca.fps)
    elif c.anim == "mapa_desenho":                                  # 3.2: o mapa do desenho
        import fabrica_mapa as FM
        quadros = FM.quadros(c, n, ca.fps, ca, semente, nomes=bool(getattr(ca, "mapa_nomes", True)))
        if getattr(ca, "selo_numero", True) and not re.search(r"\d", getattr(c, "anim_dados", "") or ""):
            quadros = com_selo(quadros, c, ca, n)
        if fala and cfg.b("elenco", "rosto_nas_cenas", True):      # 3.3: o rosto de quem fala no canto
            quadros = com_rosto(quadros, c, fala, exprs.get(fala, "neutro"), env, ca.fps)
    elif c.anim == "lousa":                                         # 3.0: a lousa de perto
        import fabrica_lousa as FLS
        quadros = FLS.quadros(c, n, ca.fps, dupla, fala or dupla[0], env, ca.fonte, fn, semente,
                              getattr(ca, "estado_lousa", None), tuple(getattr(F, "ACENTO", (229, 56, 59))),
                              str(getattr(ca, "nome_programa", "") or ""),
                              sem_placa=bool(getattr(ca, "sem_placa", False)),
                              zoom=bool(getattr(ca, "lousa_zoom", True)), mao=bool(getattr(ca, "lousa_mao", True)))
    elif c.anim == "construir":                                     # 3.3 (item 39): a obra em corte
        import fabrica_formatos as FFMT
        quadros = FFMT.quadros_construir(c, n, ca, list(getattr(c, "pecas", None) or []), fala or dupla[0],
                                         exprs.get(fala or dupla[0], "feliz"), env)
    elif c.anim == "rodada":                                        # 3.3 (item 45): a tela dividida
        import fabrica_formatos as FFMT
        hud = getattr(c, "hud", None) or {}
        info_f = getattr(c, "formato_info", None) or {}
        lados = list(hud.get("lados") or [info_f.get("lado", ""), ""])
        quadros = FFMT.quadros_rodada(c, n, ca, lados, tuple(hud.get("pontos") or (0, 0)), hud.get("acende"),
                                      str(info_f.get("acao", "")))
        if fala and cfg.b("elenco", "rosto_nas_cenas", True):
            quadros = com_rosto(quadros, c, fala, exprs.get(fala, "neutro"), env, ca.fps)
    elif c.anim == "experimento":
        ex = getattr(c, "experimento", None) or FX.interpretar(c.anim_dados)
        quadros = FL.quadros_experimento(n, ca.fps, dupla, fala, exprs, env, semente, ex,
                                         getattr(c, "plano_anterior", "") == "lab", ca.fonte, fn,
                                         sem_placa=bool(getattr(ca, "sem_placa", False)))
        c.sfx_bonecos = FX.momentos(ex, n / ca.fps)
    else:
        fundo_fn = None
        ls = getattr(ca, "lousa", None)
        if ls is not None and getattr(c, "lousa_abertura", False):   # 2.3: a lousa com a logo, o título e a dupla
            import fabrica_programa as FP
            t0 = c.inicio
            fundo_fn = lambda t: FP.quadro(t0 + t, ls)  # noqa: E731 — o tempo do vídeo (a entrada não recomeça)
        giz = []
        if fundo_fn is None and getattr(ca, "desenhos_lab", False):    # 3.2: a conversa desenhada na lousa
            try:
                giz = desenhos_lab(c, ca, semente)
            except Exception as e:  # noqa: BLE001 — sem desenho, mas a cena sai
                ca.avisos.append(f"não consegui desenhar na lousa do laboratório ({e})")
                giz = []
        quadros = FL.quadros_conversa(n, ca.fps, dupla, fala, exprs, env, semente, primeira, ca.fonte, fn,
                                      fundo_fn=fundo_fn,
                                      sem_placa=fundo_fn is not None or bool(getattr(ca, "sem_placa", False)),
                                      desenhos=giz, apagar_no_fim=getattr(c, "plano_seguinte", "") == "lab",
                                      gesto=getattr(c, "gesto", ""))
    if getattr(c, "hud", None):                                  # 3.3: o relógio, os passos, a placa e o placar
        import fabrica_formatos as FFMT
        quadros = FFMT.com_hud(quadros, c, ca, n)
    if getattr(ca, "titulo", "") and getattr(ca, "titulo_recap", False):  # 3.6: o título na recapitulação
        quadros = _com_titulo(quadros, 0.0, ca.fps, ca, dupla)
    elif getattr(ca, "titulo", "") and c.inicio < getattr(ca, "dur_titulo", 0.0):     # 2.2: o título do começo
        quadros = _com_titulo(quadros, c.inicio, ca.fps, ca, dupla)
    if c.anim == "boneco" and getattr(ca, "close_reacao", True) and fala:   # 3.3: close de reação (item 27)
        quadros = com_close_reacao(quadros, c, ca, dupla, fala,
                                   pular_ate=(T_CLOSE + T_ABRE) if getattr(ca, "close_inicial", None) is not None
                                   else 0.0)
    if getattr(ca, "close_inicial", None) is not None:          # 3.3: o close de quem diz o gancho (item 26)
        q_close = c.falante if c.falante in dupla else dupla[0]
        quadros = com_close_inicial(quadros, q_close, (exprs or {}).get(q_close) or "surpreso",
                                    env if fala else envelope(trab / "narracao.wav", c.inicio, n, ca.fps), ca,
                                    str(ca.close_inicial or ""))
        c.rosto_inicio = FRACAO_ROSTO_CLOSE
    FA.codificar(quadros, n, ca, saida, efeitos_vf)
    if c.anim == "lousa":                       # os "tiques" dos desenhos só se sabem depois de desenhar a cena
        import fabrica_lousa as FLS
        c.sfx_bonecos = FLS.momentos(c, n / ca.fps)
    elif c.anim == "mapa_desenho":
        import fabrica_mapa as FM
        c.sfx_bonecos = FM.momentos(c, n / ca.fps)


# ---------------------------------------------------------------- 3.3: o close do começo (item 26)
T_CLOSE, T_ABRE = 0.95, 0.45            # segundos no close e abrindo para o laboratório
FRACAO_ROSTO_CLOSE = 0.44               # o rosto ocupa 44% da altura da tela no primeiro quadro


def quadro_close(q: str, expr: str, nivel: int, piscando: bool, t: float, fundo: Image.Image,
                 k: float = 1.0) -> Image.Image:
    """O close de quem fala: o personagem grande (o rosto com FRACAO_ROSTO_CLOSE da altura) na frente do
    laboratório desfocado. k < 1 = a câmera abrindo (o close diminui)."""
    from PIL import ImageFilter
    base = fundo.resize((int(W * 1.25), int(H * 1.25)), Image.BILINEAR).crop(
        (int(W * 0.125), int(H * 0.125), int(W * 0.125) + W, int(H * 0.125) + H)).filter(ImageFilter.GaussianBlur(14))
    base = Image.blend(base.convert("RGB"), Image.new("RGB", (W, H), (12, 10, 24)), 0.25)
    R = FRACAO_ROSTO_CLOSE * H / 2 * k
    rg = FE.rig(q)
    s_px = round(R / (rg.anc["raio"] / rg.escala), 3)
    sp = FE.sprite_escala(q, expr, nivel, piscando, "c", "", False, s_px)
    kk = s_px / rg.escala
    acx, acy = rg.anc["centro"][0] * kk, rg.anc["centro"][1] * kk
    cy = H * 0.50 + 10 * math.sin(t * 2.4)
    out = base.convert("RGBA")
    out.alpha_composite(sp, (int(W / 2 - acx), int(cy - acy)))
    return out.convert("RGB")


ROSTO_CENA = (215, 1675, 178)          # 3.3: centro x, centro y e raio do rosto no canto das cenas (18,5% da altura)


def com_rosto(quadros: Iterator[Image.Image], c: Any, q: str, expr: str, env: list[float],
              fps: int) -> Iterator[Image.Image]:
    """3.3 (item 27): nas cenas em tela cheia, quem está falando aparece num círculo no canto de baixo, mexendo a
    boca (o rosto grande na tela por mais tempo, sem cobrir os desenhos nem a legenda)."""
    rg = FE.rig(q)
    cx, cy, R = ROSTO_CENA
    s_px = round(R * 0.92 / (rg.anc["raio"] / rg.escala), 3)
    kk = s_px / rg.escala
    acx, acy = rg.anc["centro"][0] * kk, rg.anc["centro"][1] * kk
    moldura = Image.new("RGBA", (2 * R + 40, 2 * R + 40), (0, 0, 0, 0))
    dm = ImageDraw.Draw(moldura)
    dm.ellipse([20 + 6, 20 + 12, 20 + 2 * R + 6, 20 + 2 * R + 12], fill=(0, 0, 0, 90))
    dm.ellipse([14, 14, 2 * R + 26, 2 * R + 26], fill=CONTORNO + (255,))
    dm.ellipse([20, 20, 20 + 2 * R, 20 + 2 * R], fill=FE.DESTAQUE.get(q, (255, 214, 72)) + (255,))
    masc = Image.new("L", moldura.size, 0)
    ImageDraw.Draw(masc).ellipse([26, 26, 14 + 2 * R, 14 + 2 * R], fill=255)
    c.rosto_cena = 2 * R / H
    for i, fr in enumerate(quadros):
        t = i / fps
        e = min(1.0, t / 0.25)
        e = 1 + 2.70158 * (e - 1) ** 3 + 1.70158 * (e - 1) ** 2
        nivel = nivel_boca(env[i] if i < len(env) else 0.0)
        pisca = (t % 3.1) < 0.12
        sp = FE.sprite_escala(q, expr, nivel, pisca, "c", "", False, s_px)
        cam = moldura.copy()
        lay = Image.new("RGBA", moldura.size, (0, 0, 0, 0))
        lay.alpha_composite(sp, (int(moldura.width / 2 - acx), int(moldura.height / 2 - acy + R * 0.18
                                                                     + 4 * math.sin(t * 3))))
        lay.putalpha(Image.composite(lay.getchannel("A"), Image.new("L", lay.size, 0), masc))
        cam.alpha_composite(lay)
        if e < 0.999:
            cam = cam.resize((max(1, int(cam.width * e)), max(1, int(cam.height * e))), Image.BILINEAR)
        out = fr if fr.mode == "RGB" else fr.convert("RGB")
        out.paste(cam, (int(cx - cam.width / 2), int(cy - cam.height / 2)), cam)   # só o pedaço do círculo
        yield out


def tempo_palavra_forte(c: Any) -> float | None:
    """O segundo (na cena) da palavra-chave (*assim*) da fala; sem ela, a palavra mais longa da 2ª metade."""
    pal = list(getattr(c, "palavras", None) or [])
    if not pal:
        return None
    ini = getattr(c, "inicio", 0.0)
    for a, _b, w in pal:
        if "*" in str(w):
            return float(a) - ini
    meio = pal[len(pal) // 2:]
    if not meio:
        return None
    a, _b, _w = max(meio, key=lambda x: len(re.sub(r"\W", "", str(x[2]))))
    return float(a) - ini


def com_close_reacao(quadros: Iterator[Image.Image], c: Any, ca: FA.Ctx, dupla: tuple, q: str,
                     pular_ate: float = 0.0) -> Iterator[Image.Image]:
    """3.3: na palavra forte, a câmera dá um close rápido em quem fala (e volta): mais mudança na tela e o rosto
    grande por um instante."""
    import fabrica_lab as FL
    tk = tempo_palavra_forte(c)
    if tk is None or q not in dupla:
        yield from quadros
        return
    t0 = max(pular_ate, tk - 0.06)
    t_in, t_hold, t_out = 0.12, 0.55, 0.2
    lado = dupla.index(q)
    pos, esc_base = FL.posicoes_de(dupla)                    # 3.3: no trio, as posições dos três
    cx = pos[lado] if lado < len(pos) else W / 2
    R = FL.R_PX.get(q, 170) * esc_base
    cy = FL.topo() - (R + 64 if q == "E" else 0.9 * R)
    zmax = 1.32
    fps = ca.fps
    c.reacao = (t0, t0 + t_in + t_hold + t_out, zmax)
    for i, fr in enumerate(quadros):
        t = i / fps
        u = t - t0
        if u < 0 or u > t_in + t_hold + t_out:
            yield fr
            continue
        if u < t_in:
            e = u / t_in
        elif u < t_in + t_hold:
            e = 1.0
        else:
            e = 1 - (u - t_in - t_hold) / t_out
        e = e * e * (3 - 2 * e)
        z = 1 + (zmax - 1) * e
        cw, ch = W / z, H / z
        x0 = min(max(0.0, cx - cw / 2 * (1 - 0.0) - (cx - W / 2) * (1 - e)), W - cw)
        y0 = min(max(0.0, cy - ch * 0.42), H - ch)
        yield fr.transform((W, H), Image.EXTENT, (x0, y0, x0 + cw, y0 + ch), Image.BILINEAR)


def com_close_inicial(quadros: Iterator[Image.Image], q: str, expr: str, env: list[float], ca: FA.Ctx,
                      titulo: str) -> Iterator[Image.Image]:
    """O vídeo abre num close de quem diz o gancho (rosto em pelo menos 40% da altura), já com a expressão do
    gancho e o título em até duas linhas no estilo do letreiro; depois a câmera abre para o laboratório."""
    import fabrica_letreiro as FLT
    fps = ca.fps
    tit = None
    if titulo:
        try:
            linhas, tam = FLT.quebrar(re.sub(r"[*_]", "", titulo).upper(), str(ca.fonte or ""), W * 0.86, 104, 56, 2)
            tit = FLT.letreiro(linhas, str(ca.fonte or ""), tam, tuple(getattr(ca, "destaque", (255, 214, 10))))
            if tit.width > W * 0.94:
                tit = tit.resize((int(W * 0.94), int(tit.height * W * 0.94 / tit.width)), Image.LANCZOS)
        except Exception:  # noqa: BLE001
            tit = None
    for i, fr in enumerate(quadros):
        t = i / fps
        if t >= T_CLOSE + T_ABRE:
            yield fr
            continue
        nivel = nivel_boca(env[i] if i < len(env) else 0.0)
        pisca = 0.55 < t < 0.65
        if t < T_CLOSE:
            out = quadro_close(q, expr, nivel, pisca, t, fr)
        else:                                               # a câmera abre: o close encolhe e o laboratório aparece
            u = (t - T_CLOSE) / T_ABRE
            e = u * u * (3 - 2 * u)
            close = quadro_close(q, expr, nivel, False, t, fr, k=1.0 - 0.45 * e)
            out = Image.blend(close, fr.convert("RGB"), e)
        if tit is not None and t < T_CLOSE + T_ABRE * 0.6:
            al = min(1.0, 1.0 if t < T_CLOSE else 1 - (t - T_CLOSE) / (T_ABRE * 0.6))
            im = tit.copy()
            if al < 0.999:
                im.putalpha(im.getchannel("A").point(lambda v, al=al: int(v * al)))
            o = out.convert("RGBA")
            o.alpha_composite(im, (int(W / 2 - im.width / 2), int(H * 0.085)))
            out = o.convert("RGB")
        yield out


def _com_titulo(quadros: Iterator[Image.Image], inicio: float, fps: int, ca: FA.Ctx,
                dupla: tuple[str, str]) -> Iterator[Image.Image]:
    """2.2: o título no estilo do desenho, com os apresentadores embaixo, por cima dos primeiros segundos."""
    import fabrica_letreiro as FLT
    try:
        pecas = FLT.titulo_e_se(ca.titulo, tuple(dupla), str(ca.fonte or ""), tuple(ca.destaque))
    except Exception as e:  # noqa: BLE001 — sem título, mas o vídeo sai
        ca.avisos.append(f"não consegui desenhar o título do começo ({e})")
        yield from quadros
        return
    for i, fr in enumerate(quadros):
        T = inicio + i / fps
        yield FLT.compor_titulo(fr, T, ca.dur_titulo, pecas) if T < ca.dur_titulo else fr


# ---------------------------------------------------------------- plano: cena animada (tela cheia)
def _lim_plaquinha(cfg: F.Cfg) -> float:
    """3.8.3: até onde a plaquinha com o nome de cada desenho pode descer: logo acima do "FULANO ESTÁ DIZENDO", que
    fica uns 100 px acima da legenda parada (sem a legenda parada, 62% da tela, como antes)."""
    try:
        y_fx = F.y_legenda_fixa(cfg)
    except Exception:  # noqa: BLE001
        y_fx = None
    return float(max(H * 0.5, y_fx - 125)) if y_fx else 0.0


def quadros_cena(c: Any, n: int, ca: FA.Ctx, cfg: F.Cfg, fala: str, novo: bool) -> Iterator[Image.Image]:
    import fabrica_cenas as FC
    fps = ca.fps
    pal = FC.palco_tela_cheia(W, H)
    palavras = [(a - c.inicio, b - c.inicio, w) for a, b, w in (getattr(c, "palavras", None) or [])]
    import zlib
    sf = ca.semente * 7 + zlib.crc32(str(getattr(c.cena2d, "cenario", "")).encode()) % 997   # 3.8: o mesmo fundo
    ant = None
    pc = getattr(c, "cena_antes", None)                 # 3.8: continua da montagem da fala de antes (mesmo lugar)
    if pc is not None and getattr(pc, "cena2d", None) is not None:
        try:
            ant = FC.Painel(pc.cena2d, max(0.5, float(getattr(pc, "duracao", 0.0) or 3.0)), tuple(ca.acento),
                            ca.semente + pc.num * 13, ca.fonte, entrada=True, palco=pal, palavras=[],
                            camera=False, fala=re.sub(r"[*_]", "", getattr(pc, "texto", "") or ""),
                            semente_fundo=sf)
        except Exception:  # noqa: BLE001 — sem a continuação, a cena entra como antes
            ant = None
    topo = 0.0                                          # 3.8.3: com o título no alto, os desenhos ficam embaixo dele
    if getattr(ca, "titulo", "") and (getattr(ca, "titulo_recap", False) or
                                      float(getattr(c, "inicio", 0.0) or 0.0) < float(getattr(ca, "dur_titulo", 0.0))):
        topo = H * 0.25
    pn = FC.Painel(c.cena2d, n / fps, tuple(ca.acento), ca.semente + c.num * 13, ca.fonte, entrada=novo, palco=pal,
                   palavras=palavras, camera=cfg.b("elenco", "camera_nas_cenas", True),
                   fala=re.sub(r"[*_]", "", getattr(c, "texto", "") or ""), anterior=ant, semente_fundo=sf,
                   t0_fundo=float(getattr(c, "inicio", 0.0) or 0.0), topo_livre=topo,
                   lim_plaquinha=_lim_plaquinha(cfg))
    for i in range(n):                         # 2.2: o nome de quem fala agora vai na legenda (logo acima dela)
        yield pn.quadro(i / fps).convert("RGB")


# ---------------------------------------------------------------- 3.2: o número da fala num selo
_RE_SELO = re.compile(
    r"(?i)(?<![\w.,])(quase|uns|umas|cerca\s+de|mais\s+de|menos\s+de)?\s*(\d[\d.,]*\d|\d)\s*"
    r"(mil|milh(?:[aã]o|[oõ]es)|bilh(?:[aã]o|[oõ]es)|trilh(?:[aã]o|[oõ]es))?\s*(?:de\s+)?"
    r"(km\s*/\s*h|km\s+por\s+hora|quil[oô]metros\s+por\s+hora|km²|km|quil[oô]metros|metros|°\s*c|"
    r"graus(?:\s+celsius)?|%|por\s+cento|anos-luz|anos|vezes|toneladas|litros|kg|quilos|horas|minutos|segundos|"
    r"dias|meses|pessoas|habitantes|terras|luas)?(?![\w])")


def numero_selo(texto: str) -> str:
    """'gira a quase *1.700* km por hora' -> 'QUASE 1.700 KM/H' (vazio se a fala não tem número que valha)."""
    t = F.extenso_para_numeros(re.sub(r"[*_]", "", texto or ""))     # 3.3: a fala vem por extenso
    for m in _RE_SELO.finditer(t):
        pre, num, mult, uni = m.group(1) or "", m.group(2), m.group(3) or "", m.group(4) or ""
        if not uni and not mult and re.fullmatch(r"(1[5-9]\d\d|20\d\d)", num):
            continue                                        # ano não vira selo
        if not uni and not mult and len(re.sub(r"\D", "", num)) <= 1:
            continue                                        # "um", "2"... sem unidade não diz nada
        if num.isdigit() and len(num) >= 4:                 # 3.3: 1700 -> 1.700 (o número veio da fala por extenso)
            num = f"{int(num):,}".replace(",", ".")
        u = re.sub(r"\s+", " ", uni.lower()).strip()
        u = {"km por hora": "km/h", "quilometros por hora": "km/h", "quilômetros por hora": "km/h",
             "quilometros": "km", "quilômetros": "km", "por cento": "%", "graus celsius": "°C"}.get(u, u)
        u = re.sub(r"km\s*/\s*h", "km/h", u)
        p = re.sub(r"\s+", " ", pre.lower()).strip()
        p = {"mais de": "+", "menos de": "-", "cerca de": "~", "uns": "~", "umas": "~"}.get(p, p)
        partes = [x for x in ((p + num) if p in ("+", "-", "~") else (p + " " + num).strip(), mult, u) if x]
        return " ".join(partes).upper().replace("~", "")
    return ""


def com_selo(quadros: Iterator[Image.Image], c: Any, ca: FA.Ctx, n: int) -> Iterator[Image.Image]:
    """3.2: o número que a fala diz aparece num selo amarelo no alto da cena, na hora em que é dito."""
    import fabrica_mapa as FM
    txt = numero_selo(getattr(c, "texto", "") or "")
    if not txt:
        yield from quadros
        return
    fps = ca.fps
    pal = FM.palavras_rel(c)
    t_num = FM.tempo_da_fala(pal, ("#num",), 0.0)
    t_num = 0.35 if t_num is None else max(0.1, t_num - 0.08)
    et = FM.etiqueta(txt, 66, ca, FM.AMARELO)
    hud = getattr(c, "hud", None) or {}
    y_selo = 420 if (hud.get("passos") or hud.get("lados") or hud.get("prazo_total")) else 262   # 3.3: abaixo do HUD
    for i, fr in enumerate(quadros):
        t = i / fps
        if t >= t_num:
            idade = t - t_num
            k = FM._back(idade / 0.42)
            FM._colar(fr, et, W / 2, y_selo + 5 * math.sin(idade * 2.6), k, 2.5 * math.sin(idade * 2.1))
        yield fr


# ---------------------------------------------------------------- 3.2: a lousa do laboratório desenha a conversa
def desenhos_lab(c: Any, ca: FA.Ctx, semente: int) -> list[tuple[Image.Image, float, float, float]]:
    """O que a fala cita vira desenho a giz na lousa do fundo do laboratório: [(imagem, x, y, quando)]."""
    import fabrica_cenas as FC
    import fabrica_lousa as FLS
    import fabrica_mapa as FM
    texto = re.sub(r"[*_]", "", getattr(c, "texto", "") or "")
    if not texto.strip():
        return []
    achados: list[tuple[int, str, str]] = []                 # (posição, "icone"|"numero", nome)
    vistos: set[str] = set()
    for pos, ic in FC._achar(texto, FC._T_ICONES):
        nome = "pessoa" if ic == "multidao" else ic
        if nome in vistos or ic in ("interrogacao", "exclamacao", "check", "xis"):
            continue
        if nome == "lampada" and "lampada" not in F.sem_acento(texto).lower() and "ideia" not in F.sem_acento(texto).lower():
            continue
        vistos.add(nome)
        achados.append((pos, "icone", nome))
    num = numero_selo(texto)
    if num:
        m = re.search(r"\d", texto)
        achados.append((m.start() if m else 999, "numero", num))
    achados.sort()
    achados = achados[:3]
    if not achados:
        return []
    pal = FM.palavras_rel(c)
    dur = max(0.5, float(getattr(c, "duracao", 0) or 0) or (n_quadros_cena(c) / max(1, ca.fps)))
    slots = {1: [540], 2: [392, 688], 3: [300, 540, 780]}[len(achados)]
    out = []
    ult = 0.0
    fonte = str(ca.fonte or "")
    for k, (_pos, tipo, nome) in enumerate(achados):
        if tipo == "icone":
            img = FLS.icone_giz(nome, 168, semente + k)
            chaves = tuple(sorted({sin[:6] for sin, ch in FC._T_ICONES if ch == nome and " " not in sin and len(sin) >= 3}
                                  | ({"pessoa", "gente"} if nome == "pessoa" else set())))
        else:
            tam = 84
            while tam > 44 and FLS._largura_texto(nome, fonte, tam) > (300 if len(achados) > 1 else 640):
                tam -= 6
            img = FLS.giz_texto(nome, fonte, tam, FLS.GIZ_AMARELO, semente + 9)
            chaves = ("#num",)
        tq = FM.tempo_da_fala(pal, chaves, ult)
        t0 = (tq - 0.1) if tq is not None else (0.35 + 0.5 * k)
        t0 = max(0.15, min(t0, dur - 0.5))
        ult = (tq + 0.05) if tq is not None else ult
        out.append((img, float(slots[k]), 704.0, t0))
    return out


def n_quadros_cena(c: Any) -> int:
    return int(getattr(c, "quadros", 0) or 0)


# ---------------------------------------------------------------- plano: meme
def quadros_meme(texto: str, n: int, ctx: FA.Ctx, quem: str, expr: str, env: list[float]) -> Iterator[Image.Image]:
    """Meme: o personagem bem grande (linhas de quadrinho atrás), o texto em cima e um tranco na entrada."""
    fps = ctx.fps
    fundo = Image.new("RGB", (W, H), (20, 14, 30))
    d = ImageDraw.Draw(fundo, "RGBA")
    cor = FE.COR.get(quem, tuple(ctx.acento))
    for k in range(36):                                   # linhas de velocidade de quadrinho
        a = 2 * math.pi * k / 36
        d.polygon([(W / 2, H * 0.55), (W / 2 + 1800 * math.cos(a - 0.03), H * 0.55 + 1800 * math.sin(a - 0.03)),
                   (W / 2 + 1800 * math.cos(a + 0.03), H * 0.55 + 1800 * math.sin(a + 0.03))],
                  fill=cor + (70 if k % 2 else 28,))
    f = FA.fonte(ctx.fonte, 110)
    d0 = ImageDraw.Draw(fundo)
    linhas = FA.quebrar(d0, (texto or "").upper(), f, 960)
    while len(linhas) > 3 and f.size > 60:
        f = FA.fonte(ctx.fonte, f.size - 8)
        linhas = FA.quebrar(d0, (texto or "").upper(), f, 960)
    rg = FE.rig(quem)
    R = 330
    s = round(R / (rg.anc["raio"] / rg.escala), 3)
    k = s / rg.escala
    for i in range(n):
        t = i / fps
        z = 1.0 + 0.12 * (1 - FA.ease_out_expo(FA.lim(t / 0.35))) + 0.03 * t / max(1.0, n / fps)
        w, h = int(W * z), int(H * z)
        fr = fundo.resize((w, h), Image.BILINEAR).crop(((w - W) // 2, (h - H) // 2, (w - W) // 2 + W, (h - H) // 2 + H))
        v = env[i] if i < len(env) else 0.0
        e = 0.6 + 0.4 * FA.ease_out_back(FA.lim(t / 0.35))
        sp = FE.sprite_escala(quem, expr, nivel_boca(v), False, "c", "", False, s)
        if e < 0.999:
            sp = sp.resize((max(1, int(sp.width * e)), max(1, int(sp.height * e))), Image.BILINEAR)
        cx, cy = W / 2, H * 0.6
        fr.paste(sp, (int(cx - rg.anc["centro"][0] * k * e), int(cy - rg.anc["centro"][1] * k * e)), sp)
        if t < 0.3:                                       # tremidinha
            sx = int(10 * math.sin(t * 90) * (1 - t / 0.3))
            fr = ImageOps.expand(fr, border=12, fill=(0, 0, 0)).crop((12 - sx, 12, 12 - sx + W, 12 + H))
        dd = ImageDraw.Draw(fr)
        y = 210
        for li in linhas:
            dd.text((W / 2, y), li, font=f, fill=(255, 255, 255), anchor="ma", stroke_width=10, stroke_fill=(0, 0, 0))
            y += int(f.size * 1.08)
        if t < 0.08:
            fr = Image.blend(fr, Image.new("RGB", (W, H), (255, 255, 255)), 0.5 * (1 - t / 0.08))
        yield fr


def _expr_do_texto(t: str) -> str:
    s = F.sem_acento(t).lower()
    for chaves, ex in (("laugh|funny|lol|rindo|haha|ri ", "rindo"), ("scared|fear|terrified|medo|panic", "assustado"),
                       ("angry|rage|mad|bravo|furious", "bravo"), ("sad|cry|crying|triste", "triste"),
                       ("confused|confuso|what|huh", "confuso"), ("think|thinking|hmm|pensa", "pensativo"),
                       ("happy|proud|feliz|win", "feliz")):
        if any(k in s for k in chaves.split("|")):
            return ex
    return "surpreso"


# ---------------------------------------------------------------- prévias (Ajustes)
def previa_png(cfg: F.Cfg, destino: Path) -> Path:
    """Uma folha com os três personagens em todas as expressões (para conferir o visual)."""
    cols = len(EXPRESSOES)
    folha = Image.new("RGB", (cols * 230, 3 * 300 + 30), (22, 30, 50))
    d = ImageDraw.Draw(folha)
    f = FA.fonte(F.achar_fonte(cfg), 22)
    for j, q in enumerate(FE.LETRAS):
        rg = FE.rig(q)
        R = {"P": 92, "E": 70, "N": 96}[q]
        s = round(R / (rg.anc["raio"] / rg.escala), 3)
        k = s / rg.escala
        for i, ex in enumerate(EXPRESSOES):
            sp = FE.sprite_escala(q, ex, 2 if ex in ("neutro", "feliz", "triste") else 0, False, "", "", False, s)
            cx, cy = i * 230 + 115, j * 300 + 130
            folha.paste(sp, (int(cx - rg.anc["centro"][0] * k), int(cy - rg.anc["centro"][1] * k)), sp)
            d.text((cx, j * 300 + 282), f"{FE.NOME[q]} · {ex}", fill=(230, 236, 245), font=f, anchor="mm")
    folha.save(destino)
    return destino


ROTEIROS_PREVIA = {
    "PE": """TITULO: E se a Lua sumisse?
MODO: hipoteticos
BONECOS: P E

> lab: P surpreso, E desanimado
P: E se a *Lua* sumisse de repente?

> cena: noite; lua some
E: Pronto. As noites iam ficar bem mais *escuras*.

> mapa: mundo | onda encolhe em Oceano Pacífico | onda encolhe em Oceano Atlântico
P: As marés iam encolher do Pacífico ao *Atlântico*!

> lousa: MARÉ | lua -> onda |
P: A *gravidade* da Lua puxa o mar: é isso que faz a maré!

> experimento: balança | o peso puxa o prato
P: A Lua puxa o mar, igual esse peso puxando a *balança*!
""",
    "EN": """TITULO: E se a Lua sumisse?
MODO: hipoteticos
BONECOS: E N

> lab: E assustado, N neutro
E: E se a *Lua* sumisse? A gente tá perdido...

> cena: mar; onda encolhe
N: Calma. O mar só ia ter marés bem mais *fracas*.

> mapa: mundo | onda encolhe em Oceano Pacífico | onda encolhe em Oceano Atlântico
E: As marés iam encolher do Pacífico ao *Atlântico*.

> lousa: MARÉ | lua -> onda |
E: Sem a *gravidade* da Lua, sobra só a força do Sol.

> experimento: balança | o peso puxa o prato
N: A Lua puxa o mar, como esse peso puxa a *balança*.
""",
    "NP": """TITULO: E se a Lua sumisse?
MODO: hipoteticos
BONECOS: N P

> lab: N neutro, P feliz
N: E se a *Lua* sumisse?

> cena: mar; onda encolhe
P: O mar ia ficar quase sem *maré*. Que estranho!

> mapa: mundo | onda encolhe em Oceano Pacífico | onda encolhe em Oceano Atlântico
N: Do Pacífico ao *Atlântico*, as marés encolhem.

> lousa: MARÉ | lua -> onda |
N: A *gravidade* da Lua é o que puxa o mar.

> experimento: balança | o peso puxa o prato
N: A Lua puxa o mar, como esse peso puxa a *balança*.
""",
}
ROTEIRO_PREVIA = ROTEIROS_PREVIA["PE"]
ARQ_PREVIA = "previa_bonecos.mp4"

# 3.5: a prévia das Histórias animadas (vários personagens na mesma cena, objetos, cozinha, sala de noite e o close)
ROTEIRO_PREVIA_HISTORIA = """TITULO: O bolo de domingo da vovó
MODO: historias
HISTORIA: inventada
PERSONAGENS: Dona Rosa = avó | Lia = menina | Pipoca = cachorro
PICO: 3

> cena: cozinha; Dona Rosa feliz mexe a massa; Lia animada ajuda; tigela; ovo
Todo domingo, a Dona Rosa e a Lia faziam o *bolo* da família.

> cena: cozinha; Pipoca pula; Lia assustada; Dona Rosa surpresa; bolo
Até que o Pipoca pulou na mesa e o bolo foi parar no *chão*.

> close: Lia chorando
A Lia achou que o domingo tinha *acabado*.

> cena: sala, noite; todos riem; bolo; coração
Mas a vovó riu, fez outro, e o Pipoca ganhou o primeiro *pedaço*.
"""


def previa_video(cfg: F.Cfg, dupla: str = "", modo: str = "hipoteticos") -> Path:
    """Monta um trecho curto (laboratório, cena animada, mapa, lousa de perto e experimento) com a dupla, as vozes, a
    legenda e a música escolhidas em Ajustes. Roda em silêncio (não mexe na barra de produção nem no registro).
    3.0: sem a tela final (o pedido de seguir), para a prévia continuar curta.
    3.4.2: modo = a aba de Ajustes (E se...? ou Ciência): a prévia sai com o visual e a música daquela parte.
    3.5: modo "historias" = uma história curta (personagens, objetos, a cozinha, a sala de noite e o close)."""
    pasta = F.P_CACHE / "previa_bonecos"
    pasta.mkdir(parents=True, exist_ok=True)
    arq = pasta / "previa_bonecos.txt"
    if F.e_historia(modo):                       # 3.5: a prévia das Histórias (sem a dupla)
        texto = ROTEIRO_PREVIA_HISTORIA
    else:
        par = FE.ler_dupla(dupla) or F.proxima_dupla(cfg)
        chave = next((k for k in ROTEIROS_PREVIA if set(k) == set(par)), "PE")
        texto = ROTEIROS_PREVIA[chave]
    if F.modo_valido(modo) == "ciencia":
        texto = texto.replace("MODO: hipoteticos", "MODO: ciencia", 1)
    arq.write_text(texto, encoding="utf-8")
    c = F.copiar_cfg(cfg)
    for sec, k, v in (("ilustracao", "ativar", "nao"), ("imagens", "conferir_com_ia", "nao"),
                      ("programa", "pedido_seguir", "nao")):
        if not c.cp.has_section(sec):
            c.cp.add_section(sec)
        c.cp.set(sec, k, v)
    with F.Quieto():
        return F.produzir(arq, c, previa=pasta / ARQ_PREVIA)
