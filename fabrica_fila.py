#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
==================================================================
  FÁBRICA DARK — fila de roteiros e "Gerar tudo sozinho" (v1.9)
  - Fila: você joga vários temas (ou ideias do banco) de uma vez e a Fábrica escreve um roteiro por
    vez, na ordem. Dá para acrescentar mais enquanto ela trabalha, mudar a ordem, pausar e cancelar.
    Com "já produzir", cada roteiro pronto vai direto para a produção do vídeo (que roda em paralelo:
    enquanto um vídeo renderiza, o próximo roteiro já está sendo escrito).
  - Gerar tudo sozinho: cada item "automático" escolhe o tema (uma ideia boa do banco, com fonte, ou
    pede ideias novas à IA), escreve o roteiro e manda produzir o vídeo.
  A fila fica em fila.json (na pasta da Fábrica) e continua de onde parou se o programa fechar.
==================================================================
"""
from __future__ import annotations

import json
import random
import threading
import time
import traceback
from pathlib import Path
from typing import Any, Callable

import fabrica as F

ARQ = F.BASE / "fila.json"
ESTADOS = ("esperando", "escrevendo", "aprovar", "produzindo", "pronto", "erro", "cancelado")   # 3.3: "aprovar"
_TRAVA = threading.RLock()
_ACORDA = threading.Event()
_CANCELAR = threading.Event()
_THREAD: list[threading.Thread | None] = [None]
ATUAL: dict[str, Any] = {"id": "", "titulo": "", "etapa": ""}
ESPERA_IA: list[float] = [0.0]      # 3.4 (item 9): até quando a fila espera a IA voltar (limite/cota), sem pausar
# a interface liga estes ganchos
AO_ROTEIRO: list[Callable[[Path, dict], str] | None] = [None]   # manda o roteiro para a produção do vídeo
AVISAR: list[Callable[[str, str], None] | None] = [None]


class EsperaAprovacao(Exception):
    """3.3 (item 38): o roteiro ficou pronto, mas só vira vídeo depois que você aprovar (Roteiros › Aprovar)."""


def _avisar(texto: str, tipo: str = "info") -> None:
    try:
        if AVISAR[0]:
            AVISAR[0](texto, tipo)
        else:
            F.msg(texto, tipo)
    except Exception:  # noqa: BLE001
        pass


# ---------------------------------------------------------------- arquivo
_SEQ = __import__("itertools").count(random.randint(0, 1 << 20))


def _novo_id() -> str:
    """Único mesmo para vários itens criados no mesmo milissegundo (o contador nunca se repete)."""
    return f"f{int(time.time() * 1000):x}{next(_SEQ) & 0xFFFFFF:06x}"


def carregar() -> dict:
    with _TRAVA:
        try:
            d = json.loads(ARQ.read_text(encoding="utf-8")) if ARQ.exists() else {}
        except Exception:  # noqa: BLE001 — arquivo estragado: guarda uma cópia e recomeça
            try:
                ARQ.replace(ARQ.with_name(f"fila_estragada_{time.strftime('%Y%m%d_%H%M%S')}.json"))
            except OSError:
                pass
            d = {}
        itens = [x for x in (d.get("itens") or []) if isinstance(x, dict) and x.get("id")]
        for x in itens:
            x.setdefault("tipo", "livre")
            x.setdefault("status", "esperando")
            if x["status"] == "escrevendo" and x["id"] != ATUAL["id"]:   # o programa fechou no meio: escreve de novo
                x["status"] = "esperando"
            x["modo"] = F.modo_valido(x.get("modo"))
            for k in ("titulo", "erro", "roteiro", "tid", "foco", "etapa", "falha"):
                x.setdefault(k, "")
            x.setdefault("produzir", True)
        return {"itens": itens, "pausada": bool(d.get("pausada"))}


def salvar(d: dict) -> None:
    with _TRAVA:
        tmp = ARQ.with_suffix(".tmp")
        tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(ARQ)


def _mexer(func: Callable[[dict], Any]) -> Any:
    with _TRAVA:
        d = carregar()
        res = func(d)
        salvar(d)
    _ACORDA.set()
    return res


# ---------------------------------------------------------------- acrescentar
def _item(tipo: str, titulo: str, modo: str, produzir: bool, **extra: Any) -> dict:
    return {"id": _novo_id(), "tipo": tipo, "titulo": titulo.strip()[:120], "modo": F.modo_valido(modo),
            "produzir": bool(produzir), "status": "esperando", "erro": "", "roteiro": "", "etapa": "",
            "criado": time.strftime("%Y-%m-%d %H:%M"), **extra}


def adicionar_temas(textos: list[str], modo: str = "fatos", produzir: bool = True) -> int:
    """Temas digitados (um por linha)."""
    novos = [_item("livre", t, modo, produzir) for t in textos if str(t or "").strip()]
    _mexer(lambda d: d["itens"].extend(novos))
    iniciar()
    return len(novos)


def adicionar_ideias(ids: list[str], produzir: bool = True, refazer: bool = False) -> int:
    """Ideias do banco (aba Ideias)."""
    import fabrica_ia as IA
    dados = IA.carregar_temas()

    def faz(d: dict) -> int:
        na_fila = {x.get("tid") for x in d["itens"] if x["status"] in ("esperando", "escrevendo")}
        n = 0
        for t in dados["temas"]:
            if t["id"] in ids and t["id"] not in na_fila and (refazer or IA.caminho_roteiro(t) is None):
                d["itens"].append(_item("tema", t["titulo"], t.get("modo", ""), produzir, tid=t["id"]))
                n += 1
        return n
    n = _mexer(faz)
    iniciar()
    return n


def adicionar_auto(n: int, modo: str = "fatos", foco: str = "", produzir: bool = True) -> int:
    """'Gerar tudo sozinho': a IA escolhe o tema, escreve e produz."""
    n = max(1, min(20, int(n or 1)))
    rotulo = "Tema escolhido pela IA" + (f" ({foco.strip()[:40]})" if foco.strip() else "")
    novos = [_item("auto", rotulo, modo, produzir, foco=foco.strip()[:120]) for _ in range(n)]
    _mexer(lambda d: d["itens"].extend(novos))
    iniciar()
    return n


# ---------------------------------------------------------------- controles
def remover(iid: str) -> None:
    def faz(d: dict) -> None:
        for x in d["itens"]:
            if x["id"] == iid:
                if x["status"] == "escrevendo":
                    raise F.ErroUsuario("esse roteiro está sendo escrito agora: use Cancelar")
                d["itens"].remove(x)
                return
    _mexer(faz)


def mover(iid: str, direcao: int) -> None:
    """Troca de lugar com o vizinho que também está esperando (os prontos no meio não contam)."""
    def faz(d: dict) -> None:
        lista = d["itens"]
        i = next((k for k, x in enumerate(lista) if x["id"] == iid), None)
        if i is None or lista[i]["status"] != "esperando":
            return
        passo = 1 if direcao > 0 else -1
        j = i + passo
        while 0 <= j < len(lista) and lista[j]["status"] != "esperando":
            j += passo
        if 0 <= j < len(lista):
            lista[i], lista[j] = lista[j], lista[i]
    _mexer(faz)


def pausar(pausada: bool) -> None:
    def faz(d: dict) -> None:
        d["pausada"] = bool(pausada)
    _mexer(faz)
    if not pausada:
        tentar_ja()                                       # 3.4: Retomar = tenta a IA agora, sem esperar
        iniciar()


def limpar_concluidos() -> int:
    def faz(d: dict) -> int:
        antes = len(d["itens"])
        d["itens"] = [x for x in d["itens"] if x["status"] in ("esperando", "escrevendo", "produzindo")]
        return antes - len(d["itens"])
    return _mexer(faz)


def tentar_de_novo(iid: str) -> None:
    """Volta para a fila. Se o roteiro já estava escrito e só o vídeo falhou, manda só o vídeo de novo."""
    so_video: list[dict] = []

    def faz(d: dict) -> None:
        for x in d["itens"]:
            if x["id"] != iid or x["status"] not in ("erro", "cancelado"):
                continue
            roteiro = F.P_ROTEIROS / (str(x.get("roteiro") or "") + ".txt")
            if x.get("falha") == "video" and x.get("roteiro") and roteiro.exists() and AO_ROTEIRO[0]:
                x.update({"status": "produzindo", "erro": "", "etapa": "na fila de produção", "falha": ""})
                so_video.append(dict(x))
            else:
                x.update({"status": "esperando", "erro": "", "etapa": "", "falha": ""})
    _mexer(faz)
    for x in so_video:
        try:
            texto = AO_ROTEIRO[0](F.P_ROTEIROS / (x["roteiro"] + ".txt"), x)   # type: ignore[misc]
            _atualizar(x["id"], etapa=texto or "na fila de produção")
        except Exception as e:  # noqa: BLE001
            _atualizar(x["id"], status="erro", etapa="", erro=f"vídeo: {e}"[:400], falha="video")
    iniciar()


def cancelar_atual() -> bool:
    if not ATUAL["id"]:
        return False
    _CANCELAR.set()
    return True


def _atualizar(iid: str, **campos: Any) -> None:
    def faz(d: dict) -> None:
        for x in d["itens"]:
            if x["id"] == iid:
                x.update(campos)
                x["atualizado"] = time.strftime("%Y-%m-%d %H:%M")
    with _TRAVA:
        d = carregar()
        faz(d)
        salvar(d)


# ---------------------------------------------------------------- trabalho
def iniciar() -> None:
    with _TRAVA:
        t = _THREAD[0]
        if t is not None and t.is_alive():
            _ACORDA.set()
            return
        t = threading.Thread(target=_laco, name="fila-roteiros", daemon=True)
        _THREAD[0] = t
        t.start()


def _proximo() -> dict | None:
    d = carregar()
    if d["pausada"] or time.time() < ESPERA_IA[0]:
        return None
    agora = time.time()
    return next((x for x in d["itens"] if x["status"] == "esperando" and float(x.get("retomar_em") or 0) <= agora),
                None)


def _problema_da_ia(e: Exception, msg: str) -> str:
    """3.4: "" = não é problema da IA (o item fica com o erro e a fila segue); "passageiro" = limite por minuto,
    cota do dia, serviço sobrecarregado ou internet; "chave" = a IA recusou a chave (ou ela falta)."""
    if isinstance(e, F.ErroUsuario):
        return ""
    nome = e.__class__.__name__
    m = msg.lower()
    if nome == "ErroIATemporario" or any(k in m for k in ("limite", "cota", "quota", "429", "sobrecarreg",
                                                          "rate limit", "exhausted", "indisponí")):
        return "passageiro"
    if nome in ("ErroIA", "_ErroHTTP") and any(k in m for k in ("chave", "http 401", "http 403")):
        return "chave"
    return ""


MAX_ESPERAS_IA = 8      # 3.4: no mesmo item (≈ 5 h de espera somadas); depois ele fica com o erro e a fila segue


def _esperar_ia(item: dict, msg: str, tipo: str) -> None:
    """3.4 (item 9): antes a fila PAUSAVA quando a IA dava limite e só voltava com o Retomar. Agora ela espera
    (5, 10, 20, 40 e depois 60 minutos) e tenta de novo sozinha; os vídeos que já estão na produção continuam."""
    n = int(item.get("tentativas_ia") or 0) + 1
    if n > MAX_ESPERAS_IA:
        _atualizar(item["id"], status="erro", etapa="", erro=msg[:400], tentativas_ia=0, retomar_em=0)
        _avisar(f"✕ Fila: \"{item['titulo']}\": a IA falhou {MAX_ESPERAS_IA} vezes ({msg[:160]}). "
                "Ele ficou com o erro e a fila segue com o próximo.", "erro")
        return
    minutos = 30 if tipo == "chave" else min(60, 5 * 2 ** (n - 1))
    quando = time.time() + minutos * 60
    ESPERA_IA[0] = quando
    hora = time.strftime("%H:%M", time.localtime(quando))
    _atualizar(item["id"], status="esperando", erro="", tentativas_ia=n, retomar_em=quando,
               etapa=f"a IA pediu um tempo — tenta de novo às {hora}")
    if tipo == "chave":
        _avisar(f"Fila: a IA recusou a chave ({msg[:160]}). Confira em Conexões; a fila tenta de novo às {hora} "
                "(ou assim que você salvar os Ajustes).", "erro")
    else:
        _avisar(f"Fila: a IA pediu um tempo ({msg[:140]}). A fila tenta de novo às {hora}, sozinha; "
                "os vídeos que já estão na produção continuam.", "aviso")


def tentar_ja() -> None:
    """3.4: acaba com a espera da IA (você trocou a chave, clicou em Retomar ou salvou os Ajustes)."""
    ESPERA_IA[0] = 0.0

    def faz(d: dict) -> None:
        for x in d["itens"]:
            if x["status"] == "esperando" and x.get("retomar_em"):
                x.update(retomar_em=0, etapa="")
    _mexer(faz)


def _laco() -> None:
    F._LOCAL.fila = True                                  # o "Cancelar" da produção não mexe na fila
    F._LOCAL.cancelar_fila = _CANCELAR.is_set
    while True:
        item = _proximo()
        if item is None:
            espera = 5.0
            if ESPERA_IA[0] > time.time():
                espera = min(30.0, ESPERA_IA[0] - time.time())
            _ACORDA.wait(max(0.5, espera))
            _ACORDA.clear()
            continue
        _CANCELAR.clear()
        ATUAL.update({"id": item["id"], "titulo": item["titulo"], "etapa": "começando…"})
        try:
            _processar(item)
        except F.Cancelado:
            if _CANCELAR.is_set():
                _atualizar(item["id"], status="cancelado", etapa="", erro="cancelado por você")
                _avisar(f"Fila: \"{item['titulo']}\" cancelado.", "aviso")
            else:
                _atualizar(item["id"], status="esperando", etapa="")
        except Exception as e:  # noqa: BLE001
            msg = str(e) or e.__class__.__name__
            if "IA automática não configurada" in msg:    # sem IA nenhuma não há o que fazer: pausa e avisa
                _atualizar(item["id"], status="esperando", etapa="")
                pausar(True)
                _avisar("A fila foi pausada: ligue uma IA automática em Conexões e clique em Retomar.", "aviso")
            elif _problema_da_ia(e, msg):
                _esperar_ia(item, msg, _problema_da_ia(e, msg))   # 3.4 (item 9): espera e tenta de novo, sem pausar
            else:                                         # 3.4: erro neste item = ele fica com o erro e a fila segue
                _atualizar(item["id"], status="erro", etapa="", erro=msg[:400])
                _avisar(f"✕ Fila: \"{item['titulo']}\": {msg} — a fila segue com o próximo.", "erro")
                if not isinstance(e, (F.ErroUsuario,)) and e.__class__.__name__ not in ("ErroIA", "ErroIATemporario"):
                    try:
                        with open(F.P_CACHE / "erros.log", "a", encoding="utf-8") as f:
                            f.write(f"\n==== {time.strftime('%Y-%m-%d %H:%M:%S')} fila\n{traceback.format_exc()}")
                    except OSError:
                        pass
        finally:
            ATUAL.update({"id": "", "titulo": "", "etapa": ""})
            _CANCELAR.clear()


def _passo(item: dict) -> Callable[[str], None]:
    def passo(texto: str) -> None:
        if _CANCELAR.is_set():
            raise F.Cancelado("cancelado")
        ATUAL["etapa"] = texto
        _atualizar(item["id"], etapa=texto)
    return passo


def escolher_tema(item: dict, cfg: F.Cfg) -> str:
    """Para um item automático: uma ideia do banco ainda sem roteiro (de preferência com fonte) ou ideias novas.
    Devolve o id da ideia."""
    import fabrica_ia as IA
    modo = F.modo_valido(item.get("modo"))
    foco = (item.get("foco") or "").lower()
    d = carregar()
    reservadas = {x.get("tid") for x in d["itens"] if x["id"] != item["id"] and x.get("tid")}
    dados = IA.carregar_temas()

    def boas(lista: list[dict]) -> list[dict]:
        cands = [t for t in lista if F.modo_valido(t.get("modo")) == modo and IA.caminho_roteiro(t) is None
                 and t["id"] not in reservadas and (not foco or foco in (t["titulo"] + " " + t.get("gancho", "")).lower())]
        com_fonte = [t for t in cands if t.get("fonte")]
        sem_conferir = [t for t in cands if not t.get("conferido")]
        return com_fonte or ([] if cfg.b("ia", "usar_fontes", True) else sem_conferir or cands)
    cands = boas(dados["temas"])
    if not cands:
        _passo(item)("💡 pedindo ideias novas à IA…")
        IA.gerar_temas(cfg, 5, item.get("foco", ""), "", modo)
        cands = boas(IA.carregar_temas()["temas"])
        if not cands:
            novos = [t for t in IA.carregar_temas()["temas"] if F.modo_valido(t.get("modo")) == modo
                     and IA.caminho_roteiro(t) is None and t["id"] not in reservadas]
            if not novos:
                raise F.ErroUsuario("a IA não sugeriu nenhum tema novo. Tente de novo mais tarde.")
            cands = novos[:1]
            _avisar(f"Fila: nenhuma ideia nova tinha fonte na Wikipédia; usei \"{cands[0]['titulo']}\" "
                    "(o roteiro sai marcado para conferir).", "aviso")
    return cands[0]["id"]


def _processar(item: dict) -> None:
    import fabrica_ia as IA
    cfg = F.carregar_cfg()
    passo = _passo(item)
    if not IA.automatica(cfg):
        raise F.ErroUsuario("a fila precisa de uma IA automática (Gemini, Claude ou compatível) em Conexões. "
                            "IA automática não configurada.")
    _atualizar(item["id"], status="escrevendo", erro="")
    tid = item.get("tid", "")
    if item["tipo"] == "auto" and not tid:
        passo("💡 escolhendo o tema…")
        tid = escolher_tema(item, cfg)
        t = IA.achar_tema(IA.carregar_temas(), tid) or {}
        item["titulo"] = t.get("titulo", item["titulo"])
        _atualizar(item["id"], tid=tid, titulo=item["titulo"])
        ATUAL["titulo"] = item["titulo"]
    passo("✎ escrevendo o roteiro…")
    if tid:
        caminho = IA.gerar_roteiro(tid, cfg, passo)
    else:
        caminho = IA.gerar_roteiro_livre(item["titulo"], cfg, item.get("modo", "fatos"), passo)
    for a in IA.ULTIMA_REVISAO:
        F.msg(f"   revisão ({item['titulo']}): {a}", "fraco")
    _atualizar(item["id"], roteiro=caminho.stem, tentativas_ia=0, retomar_em=0)
    ESPERA_IA[0] = 0.0
    if _CANCELAR.is_set():
        raise F.Cancelado("cancelado")
    # 3.3 (item 38): parecido demais com um dos últimos 30 do canal = a IA já reescreve com outra história
    import fabrica_aprovar as FAP
    passo("♻ conferindo se não repete outro vídeo do canal…")
    sem = FAP.revisar_novo(caminho, cfg)
    if not sem["passou"]:
        F.msg(f"   ♻ ({item['titulo']}): ainda {sem['pct']}% parecido com \"{sem['titulo']}\"", "aviso")
    if item.get("produzir") and AO_ROTEIRO[0]:
        passo("🎬 mandando para a produção…")
        try:
            texto = AO_ROTEIRO[0](caminho, item)
        except EsperaAprovacao:                   # 3.3: espera a aprovação (a tela rápida da aba Roteiros)
            _atualizar(item["id"], status="aprovar", etapa="")
            _avisar(f"✎ Fila: roteiro \"{item['titulo']}\" pronto; ele espera a sua aprovação para virar vídeo "
                    "(Roteiros › Aprovar).", "info")
            return
        except Exception as e:  # noqa: BLE001 — o roteiro ficou pronto; só o vídeo não começou
            _atualizar(item["id"], status="erro", etapa="", erro=f"vídeo: {e}"[:400], falha="video")
            _avisar(f"Fila: o roteiro \"{item['titulo']}\" ficou pronto, mas o vídeo não começou: {e}", "erro")
            return
        _atualizar(item["id"], status="produzindo", etapa=texto or "na fila de produção")
        _avisar(f"✎ Fila: roteiro \"{item['titulo']}\" pronto; o vídeo entrou na produção.", "ok")
    else:
        _atualizar(item["id"], status="pronto", etapa="")
        _avisar(f"✎ Fila: roteiro \"{item['titulo']}\" pronto.", "ok")


def depois_da_aprovacao(roteiro: str, aprovado: bool) -> None:
    """3.3: aprovado = o item vai para a produção; descartado = o item sai da fila."""
    def mexer(d: dict) -> None:
        for x in list(d["itens"]):
            if x.get("roteiro") == roteiro and x["status"] == "aprovar":
                if aprovado:
                    x.update(status="produzindo", etapa="na fila de produção")
                else:
                    d["itens"].remove(x)
    _mexer(mexer)


def resumo(d: dict | None = None) -> dict:
    d = d or carregar()
    cont = {k: 0 for k in ESTADOS}
    for x in d["itens"]:
        cont[x["status"]] = cont.get(x["status"], 0) + 1
    return {"pausada": d["pausada"], "contagem": cont, "pendentes": cont["esperando"] + cont["escrevendo"],
            "atual": dict(ATUAL)}
