#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
==================================================================
  FÁBRICA DARK — interface (v1.8)
  Abra pelo Fabrica.bat. A janela é uma página local (mesmo visual do Baixador):
  um servidorzinho em 127.0.0.1 + o Edge em modo aplicativo (ou o pywebview, se existir).
  Se nada disso abrir, cai na interface antiga (fabrica_classica.pyw).
  Motor dos vídeos: fabrica.py · animações: fabrica_anim.py · IA: fabrica_ia.py
==================================================================
"""
from __future__ import annotations

import asyncio
import base64
import json
import mimetypes
import os
import re
import secrets
import shutil
import socket
import subprocess
import sys
import threading
import time
import traceback
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable

if "--autoteste" in sys.argv:         # 3.4: o teste do programa empacotado, numa pasta de dados só dele
    _i = sys.argv.index("--autoteste")
    os.environ["FABRICA_DADOS"] = (sys.argv[_i + 1] if len(sys.argv) > _i + 1
                                   else str(Path.cwd() / "autoteste_fabrica"))
    Path(os.environ["FABRICA_DADOS"]).mkdir(parents=True, exist_ok=True)
# 3.4: RAIZ = o código e os arquivos que vêm com o programa; BASE = a pasta dos seus dados (ver fabrica.py)
RAIZ = Path(os.environ.get("FABRICA_RAIZ") or getattr(sys, "_MEIPASS", "") or Path(__file__).resolve().parent)
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))
BASE = Path(os.environ.get("FABRICA_DADOS")
            or (Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else RAIZ))
PASTA_UI = RAIZ / "interface"


def _erro_fatal(texto: str) -> None:
    try:
        (BASE / "_cache").mkdir(exist_ok=True)
        (BASE / "_cache" / "erro_interface.log").write_text(texto, encoding="utf-8")
    except Exception:
        pass
    try:
        import tkinter as tk
        from tkinter import messagebox
        raiz = tk.Tk()
        raiz.withdraw()
        messagebox.showerror("Fábrica Dark", texto[-1800:])
        raiz.destroy()
    except Exception:
        pass


try:
    import fabrica as F
    import fabrica_ia as IA
    import fabrica_previa as PV
    import fabrica_thumb as TH
    import fabrica_presets as PR
    import fabrica_cronograma as CR
    import fabrica_fila as FL
    import fabrica_referencias as RF
    import fabrica_postar as PO
    import fabrica_revisao as RV        # 3.3: revisão de 48 horas e vencedores
    import fabrica_aprovar as FAP       # 3.3: aprovar roteiro antes de renderizar e checar a semelhança
except Exception:
    _erro_fatal("Não consegui abrir a Fábrica Dark:\n\n" + traceback.format_exc()
                + ("\n\nBaixe o FabricaDark.exe de novo (limabat.github.io/FabricaDark)." if getattr(sys, "frozen", False)
                   else "\n\nFeche e abra de novo pelo Fabrica.bat (ele instala o que falta)."))
    raise SystemExit(1)

sys.modules.setdefault("fabrica_app", sys.modules[__name__])
TOKEN = secrets.token_urlsafe(18)
PORTA_PREFERIDA = 47815
ARQ_INSTANCIA = F.P_CACHE / "janela.json"
ULTIMO_PING = [time.time()]
FECHANDO = [0.0]
TRAVA = threading.RLock()


# ======================================================================
#  Estado compartilhado (a página lê tudo por /api/estado)
# ======================================================================
class Diario:
    """Lista que só cresce (com número de série): a página pede "o que veio depois do nº X"."""

    def __init__(self, maximo: int = 600):
        self.itens: list[dict] = []
        self.seq = 0
        self.maximo = maximo
        self.lock = threading.Lock()

    def add(self, texto: str, tipo: str = "") -> None:
        with self.lock:
            self.seq += 1
            self.itens.append({"id": self.seq, "t": time.strftime("%H:%M:%S"), "texto": str(texto), "tipo": tipo})
            del self.itens[:-self.maximo]

    def desde(self, n: int) -> list[dict]:
        with self.lock:
            return [x for x in self.itens if x["id"] > n]


LOG = Diario()
AVISOS = Diario(80)
INICIO: dict[str, Any] = {"pronto": False, "ffmpeg": None, "msg": "Preparando a Fábrica…"}
PROD: dict[str, Any] = {"ativa": False, "fila": [], "proximos": [], "i": 0, "n": 0, "atual": "", "titulo": "",
                        "etapa": "", "pct": 0.0, "texto": "", "inicio": 0.0, "erros": {}, "gerando": [],
                        "resumo": None}
TAREFA: dict[str, Any] = {"ativa": False, "rotulo": "", "passo": "", "seq": 0, "fim": None, "tipo": ""}
MELHORIAS: dict[str, dict] = {}      # 3.3 (item 44): o antes e depois do "Melhorar" (até o Samuel escolher)
ETAPAS = {"voz": (0.0, 0.15), "midia": (0.15, 0.30), "cenas": (0.30, 0.62), "render": (0.62, 1.0)}


def avisar(texto: str, tipo: str = "info") -> None:
    AVISOS.add(texto, tipo)
    LOG.add(texto, tipo if tipo != "info" else "")


def _registrar_erro(onde: str) -> None:
    try:
        with open(F.P_CACHE / "erros.log", "a", encoding="utf-8") as f:
            f.write(f"\n==== {time.strftime('%Y-%m-%d %H:%M:%S')} {onde}\n{traceback.format_exc()}")
    except Exception:
        pass


def _gancho_msg(texto: str, tipo: str = "") -> None:
    LOG.add(texto.strip("\n"), tipo)


_ULTIMA_NOTIF = [0.0]


def _notificar_celular(texto: str, pct: float | None) -> None:
    """3.4: no celular, o andamento aparece na notificação da Fábrica (no máximo 1 vez a cada 2 s)."""
    if PONTE[0] is None or time.time() - _ULTIMA_NOTIF[0] < 2:
        return
    _ULTIMA_NOTIF[0] = time.time()
    try:
        with TRAVA:
            titulo = PROD.get("titulo") or "Fábrica Dark"
            total = (((max(1, PROD["i"]) - 1) + (pct or 0) / 100) / max(1, PROD["n"])) * 100 if PROD["n"] else -1
        PONTE[0].notificar(f"Gerando: {titulo}"[:80], texto[:120], int(total))
    except Exception:  # noqa: BLE001
        pass


def _gancho_progresso(etapa: str, pct: float | None, texto: str) -> None:
    with TRAVA:
        PROD["etapa"] = etapa
        if pct is not None:
            PROD["pct"] = float(pct)
        PROD["texto"] = texto.strip()
    if PONTE[0] is not None:
        _notificar_celular(texto.strip(), pct)


F.GANCHO_MSG = _gancho_msg
F.GANCHO_PROGRESSO = _gancho_progresso


def _fila_produzir(caminho: Path, item: dict) -> str:
    if FAP.ligada(cfg()) and not FAP.aprovado(caminho):       # 3.3: espera a aprovação na tela rápida
        raise FL.EsperaAprovacao(caminho.stem)
    return produzir([caminho.stem])


FL.AO_ROTEIRO[0] = _fila_produzir
FL.AVISAR[0] = lambda texto, tipo="info": avisar(texto, tipo)
PO.AVISAR[0] = lambda texto, tipo="info": avisar(texto, tipo)


def canal_postar(d: dict) -> str:
    """3.3 (item 7): o canal de uma conta de postar ("umbra" = a de sempre; "minuto" = a do Minuto Periódico)."""
    c = str(d.get("canal") or "umbra")
    return c if c in F.CANAIS else "umbra"


def cfg() -> F.Cfg:
    return F.carregar_cfg()


def _cp_com(sec: str, opcao: str, valor: str) -> Any:
    """Um configparser só com uma opção (para ler um valor digitado do mesmo jeito que o config.ini)."""
    import configparser
    cp = configparser.ConfigParser(interpolation=None)
    cp.add_section(sec)
    cp.set(sec, opcao, valor.replace("\n", ", "))
    return cp


# ======================================================================
#  Dados para a página
# ======================================================================
_MODO_ROT: dict[str, tuple[float, str]] = {}


def _modo_rot(p: Path) -> str:
    """O modo de um roteiro (guardado pela data do arquivo: os contadores rodam a cada segundo)."""
    try:
        mt = p.stat().st_mtime
    except OSError:
        return F.MODO_PADRAO
    v = _MODO_ROT.get(str(p))
    if v and v[0] == mt:
        return v[1]
    try:
        modo = F.modo_do_texto(F.ler_texto(p))
    except Exception:  # noqa: BLE001
        modo = F.MODO_PADRAO
    _MODO_ROT[str(p)] = (mt, modo)
    return modo


def contadores() -> dict[str, int]:
    """Os números da barra lateral (só da parte aberta: Curiosidades ou E se...?)."""
    try:
        atual = F.modo_valido(cfg().s("modos", "atual", "fatos"))
        dados = IA.carregar_temas()
        postados = F.ler_postados()
        ideias = sum(1 for t in dados["temas"] if IA.status_tema(t, postados) == "ideia"
                     and F.modo_valido(t.get("modo")) == atual)
        pend = sum(1 for p in F.pendentes() if _modo_rot(p) == atual)
        videos = [v for v in F.videos_prontos() if F.modo_do_arquivo(v) == atual]
        nao_post = sum(1 for v in videos if not F.esta_postado(v.name, postados))
        return {"ideias": ideias, "roteiros": pend, "prontos": nao_post}
    except Exception:  # noqa: BLE001
        return {"ideias": 0, "roteiros": 0, "prontos": 0}


def _mascara(v: str) -> str:
    v = (v or "").strip()
    return ("••••" + v[-4:]) if len(v) > 8 else ("••••" if v else "")


SERVICOS = {   # chaves das contas: onde ficam no config.ini e como testar
    "pixabay": ("imagens", "pixabay_chave"), "pexels": ("imagens", "pexels_chave"),
    "gemini": ("ia", "gemini_chave"), "claude": ("ia", "claude_chave"), "openai": ("ia", "openai_chave"),
    "elevenlabs": ("narracao", "elevenlabs_chave"), "pollinations": ("ilustracao", "pollinations_chave"),
    "cloudflare": ("ilustracao", "cloudflare_chave"), "youtube": ("referencias", "youtube_chave"),
    # 3.4 (item 10): as chaves reserva do ElevenLabs (a Fábrica passa para a próxima quando uma acaba)
    "elevenlabs2": ("narracao", "elevenlabs_chave_2"), "elevenlabs3": ("narracao", "elevenlabs_chave_3"),
    "elevenlabs4": ("narracao", "elevenlabs_chave_4"), "elevenlabs5": ("narracao", "elevenlabs_chave_5"),
}
EXTRAS_SERVICO = {"cloudflare": ("ilustracao", "cloudflare_conta")}     # 2º campo (ID da conta)


def estado_chaves(c: F.Cfg | None = None) -> dict[str, dict]:
    c = c or cfg()
    out = {}
    for nome, (sec, ch) in SERVICOS.items():
        v = c.s(sec, ch)
        out[nome] = {"tem": bool(v), "mascara": _mascara(v)}
    out["openai"]["url"] = c.s("ia", "openai_url")
    for nome, (sec, ch) in EXTRAS_SERVICO.items():
        out[nome]["extra"] = c.s(sec, ch)
    out["provedor"] = {"valor": IA.provedor(c), "automatica": IA.automatica(c),
                       "reservas": [IA.nome_curto(q, c) for q in IA.reservas(c)]}
    return out


def resumo_voz(c: F.Cfg | None = None) -> dict:
    """Para a barra lateral: a voz atual (ou "aleatória entre N")."""
    c = c or cfg()
    try:
        if c.b("narracao", "voz_aleatoria", False):
            pool, origem = F.pool_aleatorio(c)
            return {"aleatoria": True, "n": len(pool), "origem": origem}
        motor = (c.s("narracao", "motor", "edge") or "edge").lower()
        ref = ("eleven:" + c.s("narracao", "elevenlabs_voz_id")) if motor == "elevenlabs" else \
            (c.s("narracao", "voz", "pt-BR-AntonioNeural") or "pt-BR-AntonioNeural")
        return {"aleatoria": False, "nome": F.nome_voz(ref)}
    except Exception:  # noqa: BLE001
        return {"aleatoria": False, "nome": ""}


def _resumo_atualizacao() -> dict:
    try:
        import fabrica_atualizar as ATU
        return ATU.resumo()
    except Exception:  # noqa: BLE001
        return {"nova": False}


def info_estado(log_desde: int, av_desde: int) -> dict:
    with TRAVA:
        prod = {k: PROD[k] for k in ("ativa", "i", "n", "atual", "titulo", "etapa", "texto", "inicio", "resumo")}
        a, b = ETAPAS.get(PROD["etapa"], (0.0, 1.0))
        frac_video = a + (b - a) * max(0.0, min(100.0, PROD["pct"])) / 100
        prod["pct_video"] = round(frac_video * 100, 1)
        prod["pct_total"] = round(((max(1, PROD["i"]) - 1 + frac_video) / max(1, PROD["n"])) * 100, 1) \
            if PROD["n"] else 0.0
        prod["fila"] = list(PROD["proximos"])
        prod["gerando"] = list(PROD["gerando"])
        tarefa = dict(TAREFA)
    return {"inicio": dict(INICIO), "prod": prod, "tarefa": tarefa, "log": LOG.desde(log_desde),
            "avisos": AVISOS.desde(av_desde), "contadores": contadores(), "versao": F.VERSAO,
            "atualizacao": _resumo_atualizacao(),                      # 3.4.1: versão nova
            "chaves": estado_chaves(), "pasta": str(F.P_PRONTOS), "padrao": F.P_PRONTOS == F.P_PRONTOS_PADRAO,
            "voz": resumo_voz(), "fila": FL.resumo(), "modo": F.modo_valido(cfg().s("modos", "atual", "fatos"))}


def lista_fila() -> dict:
    """A fila com o andamento de cada vídeo (o item "produzindo" vira "pronto" quando o vídeo aparece)."""
    d = FL.carregar()
    mudou = False
    with TRAVA:
        erros, gerando, proximos = dict(PROD["erros"]), set(PROD["gerando"]), set(PROD["proximos"])
        proximos |= set(RETOMANDO)
    for x in d["itens"]:
        if x["status"] != "produzindo" or not x.get("roteiro"):
            continue
        nome_txt = x["roteiro"] + ".txt"
        if nome_txt in gerando or nome_txt in proximos:
            x["etapa"] = "produzindo o vídeo agora" if PROD.get("atual") == x["roteiro"] else "na fila de produção"
        elif F.arquivo_pronto(x["roteiro"], ".mp4").exists():
            x.update({"status": "pronto", "etapa": ""})
            mudou = True
        elif nome_txt in erros:
            x.update({"status": "erro", "erro": "vídeo: " + erros[nome_txt][:300], "etapa": "", "falha": "video"})
            mudou = True
        else:       # a produção foi cancelada (ou o programa fechou no meio): o roteiro continua salvo
            x.update({"status": "cancelado", "etapa": "", "falha": "video",
                      "erro": "o vídeo não foi feito (produção cancelada). O roteiro está salvo: clique em Tentar de novo."})
            mudou = True
    if mudou:
        FL.salvar(d)
    return {**d, **FL.resumo(d), "automatica": IA.automatica(cfg())}


def lista_temas() -> dict:
    dados = IA.carregar_temas()
    postados = F.ler_postados()
    temas = []
    for t in dados["temas"]:
        p = IA.caminho_roteiro(t)
        temas.append({**{k: t.get(k, "") for k in ("id", "titulo", "serie", "gancho", "por_que", "origem", "criado",
                                                     "wiki", "fonte", "modo", "conferido")},
                      "status": IA.status_tema(t, postados), "roteiro": p.stem if p else ""})
    c = cfg()
    return {"temas": temas, "series": list(dados.get("series", [])), "automatica": IA.automatica(c),
            "provedor": IA.provedor(c), "nome_provedor": IA.PROVEDORES.get(IA.provedor(c), "")}


def _status_roteiro(p: Path) -> str:
    with TRAVA:
        if p.name in PROD["gerando"]:
            return "gerando"
        if p.name in PROD["erros"] and F.status_roteiro(p) != "pronto":
            return "erro"
    return F.status_roteiro(p)


def lista_roteiros() -> dict:
    c = cfg()
    itens = []
    aprovar_lig = FAP.ligada(c)
    for p in F.todos_roteiros():
        modo = F.MODO_PADRAO
        try:
            texto = F.ler_texto(p)
            est = F.estimar_roteiro(texto, c)
            modo = F.modo_do_texto(texto)
        except Exception:  # noqa: BLE001
            est = {"segundos": 0, "palavras": 0, "cenas": 0}
        itens.append({"nome": p.stem, "titulo": F.titulo_rapido(p), "status": _status_roteiro(p), "modo": modo,
                      "segundos": round(est.get("segundos", 0)), "cenas": est.get("cenas", 0),
                      "propria": bool(F.achar_narracao_propria(F.Roteiro(arquivo=p, nome=p.stem))),
                      "mtime": p.stat().st_mtime, "erro": PROD["erros"].get(p.name, "")})
        # 3.3 (item 38): o roteiro novo (ou mudado) que ainda não foi aprovado
        itens[-1]["aprovar"] = bool(aprovar_lig and itens[-1]["status"] in ("novo", "alterado", "erro")
                                    and not FAP.aprovado(p))
    itens.sort(key=lambda x: -x["mtime"])
    return {"itens": itens, "pendentes": len(F.pendentes()), "aprovar": sum(1 for x in itens if x["aprovar"])}


def lista_aprovacao() -> dict:
    """3.3 (item 38): os roteiros que esperam a aprovação, com a semelhança com os últimos 30 do canal."""
    c = cfg()
    itens = []
    for p in FAP.esperando(c):
        with TRAVA:
            if p.name in PROD["gerando"]:
                continue
        try:
            itens.append(FAP.info(p, c))
        except Exception:  # noqa: BLE001
            continue
    return {"ligada": FAP.ligada(c), "itens": itens, "ia": IA.automatica(c)}


def _arq_roteiro(nome: str) -> Path:
    nome = Path(str(nome)).name
    if not nome.lower().endswith(".txt"):
        nome += ".txt"
    p = F.P_ROTEIROS / nome
    if p.parent.resolve() != F.P_ROTEIROS.resolve():
        raise F.ErroUsuario("nome de roteiro inválido")
    return p


def estimativa(texto: str, nome: str = "") -> dict:
    c = cfg()
    est = F.estimar_roteiro(texto, c)
    tam_nome, tam = F.tamanho_roteiro(c)
    propria = False
    if nome:
        p = _arq_roteiro(nome)
        propria = bool(F.achar_narracao_propria(F.Roteiro(arquivo=p, nome=p.stem)))
    try:
        import fabrica_retencao
        ret = fabrica_retencao.analisar(texto, c, nome or "roteiro")
    except Exception:  # noqa: BLE001 — a nota nunca impede de editar
        ret = None
    return {"segundos": round(est["segundos"]), "palavras": est["palavras"], "cenas": est["cenas"],
            "tamanho": tam_nome, "meta": list(tam["meta"]), "faixa": list(tam["segundos"]), "propria": propria,
            "retencao": ret}


def lista_prontos() -> dict:
    postados = F.ler_postados()
    itens = []
    for v in sorted(F.videos_prontos(), key=lambda x: -x.stat().st_mtime):
        st = v.stat()
        rot = F.P_ROTEIROS / f"{v.stem}.txt"
        capa = F.arquivo_pronto(v.stem, "_capa.jpg")
        itens.append({"nome": v.stem, "modo": F.modo_do_arquivo(v),
                      "titulo": F.titulo_rapido(rot) if rot.exists() else v.stem.replace("_", " "),
                      "mb": round(st.st_size / 1e6, 1), "data": time.strftime("%d/%m %H:%M", time.localtime(st.st_mtime)),
                      "mtime": st.st_mtime, "postado": F.esta_postado(v.name, postados),
                      "redes": sorted(F.redes_postadas(postados.get(v.name))),
                      "capa": capa.exists(), "mcapa": int(capa.stat().st_mtime) if capa.exists() else 0,
                      "descricao": F.arquivo_pronto(v.stem, "_descricao.txt").exists()})
    padrao = F.P_PRONTOS == F.P_PRONTOS_PADRAO
    return {"itens": itens, "pasta": str(F.P_PRONTOS), "padrao": padrao}


def lista_thumbs() -> dict:
    itens = []
    for v in sorted(F.videos_prontos(), key=lambda x: -x.stat().st_mtime):
        capa = F.arquivo_pronto(v.stem, "_capa.jpg")
        yt = F.arquivo_pronto(v.stem, TH.SUFIXO["youtube"])
        itens.append({"nome": v.stem, "modo": F.modo_do_arquivo(v), "titulo": TH.meta_do_video(v.stem).get("titulo") or v.stem,
                      "capa": capa.exists(), "youtube": yt.exists(),
                      "m": int(max(capa.stat().st_mtime if capa.exists() else 0, yt.stat().st_mtime if yt.exists() else 0))})
    return {"itens": itens}


def _video(nome: str) -> Path:
    nome = Path(str(nome)).name
    if not nome or nome in (".", ".."):
        raise F.ErroUsuario("vídeo inválido")
    v = F.arquivo_pronto(nome, ".mp4")
    permitidas = {F.P_PRONTOS.resolve(), (F.P_PRONTOS / "videos").resolve()} | \
        {F.pasta_pronto("videos", None, m).resolve() for m in F.MODOS}
    if v.parent.resolve() not in permitidas:
        raise F.ErroUsuario("vídeo inválido")
    if not v.exists():
        raise F.ErroUsuario("esse vídeo não está mais na pasta dos prontos")
    return v


def duracao_video(v: Path) -> float:
    try:
        return round(F.duracao_midia(v), 1)
    except Exception:  # noqa: BLE001
        return 0.0


# ---------------------------------------------------------------- configuração
CAMPOS_CONFIG = [   # (seção, chave) que a página de Ajustes pode ler e gravar
    ("ia", "provedor"), ("ia", "reserva"), ("ia", "gemini_modelo"), ("ia", "claude_modelo"), ("ia", "openai_url"),
    ("ia", "openai_modelo"), ("ia", "criatividade"), ("roteiro", "tamanho"),
    ("roteiro", "aprovar_antes"), ("roteiro", "semelhanca_maxima"), ("estilo", "selo_canal"),   # 3.3 (item 38)
    ("video", "uso_do_pc"),                                                                      # 3.4 (item 7)
    ("madrugada", "ligado"), ("madrugada", "hora"), ("madrugada", "fatos"), ("madrugada", "hipoteticos"),  # 3.4 (14)
    ("madrugada", "ciencia"), ("madrugada", "historias"), ("postagem", "aprovar_antes_de_postar"),
    ("postagem", "instagram_teste"), ("roteiro", "regras_gancho"),
    ("profundidade", "fatos"), ("profundidade", "hipoteticos"), ("profundidade", "ciencia"),        # 3.4 (item 11)
    ("profundidade", "historias"), ("profundidade", "intensidade"),
    ("nuvem", "ligada"), ("nuvem", "videos"),                                                    # 3.4 (item 13)
    ("atualizar", "avisar"),                                                                     # 3.4.1
    ("roteiro", "direto"), ("modos", "preset_ciencia"), ("modos", "preset_historias"),             # 3.4.2
    ("roteiro", "comeco"), ("roteiro", "linguagem_simples"), ("elenco", "nomes_nos_desenhos"),       # 3.6
    ("elenco", "cenas_animadas"), ("elenco", "acoes_entre_coisas"), ("elenco", "pessoas_desenhadas"),  # 3.7
    ("elenco", "lugar_continuo"), ("historias", "voz_narrador"), ("historias", "tom_narrador"),
    ("elenco", "encaixe_logico"), ("elenco", "transicao_suave"),                                     # 3.8
    ("historias", "estilo"), ("historias", "detalhes"), ("historias", "iris"),                        # 3.9
    ("historias", "mapa_lugar"),                                                                      # 3.9.1
    ("modos", "musica_ciencia"),
    ("modos", "musica_historias"), ("historias", "velocidade_voz"), ("postagem", "grade_historias"),   # 3.3 (42)
    ("imagens", "trocar_imagem_a_cada"), ("imagens", "modo_imagem"), ("imagens", "modo_video"),
    ("imagens", "movimento"), ("imagens", "intensidade_zoom"), ("imagens", "camera_na_mao"),
    ("imagens", "visual_arquivo"), ("imagens", "soco_na_palavra_chave"),
    ("ilustracao", "ativar"), ("ilustracao", "quando_faltar_foto"),
    ("estilo", "estilo_legenda"), ("estilo", "cor_destaque"), ("estilo", "cor_enfase"), ("estilo", "enfase_numeros"),
    ("estilo", "palavras_por_legenda"), ("estilo", "tamanho_legenda"), ("estilo", "posicao_legenda"),
    ("estilo", "maiusculas"), ("estilo", "palavra_chave_sozinha"), ("estilo", "legenda_animada"),
    ("estilo", "legenda_fixa"), ("estilo", "altura_legenda_fixa"), ("estilo", "palavra_falada_destaque"),
    ("estilo", "palavras_chave_destaque"), ("estilo", "cor_legenda"), ("estilo", "contorno_legenda"),
    ("estilo", "sombra_legenda"), ("estilo", "fundo_legenda"), ("estilo", "texto_nome"), ("estilo", "tamanho_nome"),
    ("estilo", "cor_nome"), ("estilo", "bolinha_nome"), ("estilo", "tamanho_bolinha"), ("estilo", "contorno_nome"),
    ("estilo", "sombra_nome"),
    ("estilo", "fundo_nome"), ("estilo", "distancia_nome"),
    ("estilo", "titulo_na_tela"), ("estilo", "tamanho_titulo"), ("estilo", "barra_progresso"), ("estilo", "fonte"),
    ("estilo", "transicao"), ("estilo", "filtro_escuro"), ("estilo", "vinheta"), ("estilo", "grao"),
    ("audio", "volume_musica"), ("audio", "abaixar_musica"), ("audio", "volume_efeito"),
    ("audio", "volume_efeitos_extras"), ("audio", "impacto_inicio"), ("audio", "normalizar"),
    ("narracao", "pausa_entre_cenas"), ("narracao", "cauda_final"), ("narracao", "cortar_silencios"),
    ("narracao", "numeros_simples"),
    ("narracao", "motor"), ("narracao", "voz"), ("narracao", "velocidade"), ("narracao", "tom"),
    ("narracao", "favoritas"), ("narracao", "voz_aleatoria"),
    ("narracao", "elevenlabs_voz_id"), ("narracao", "elevenlabs_modelo"), ("narracao", "whisper_modelo"),
    ("post", "descricao_com_ia"), ("video", "qualidade"), ("video", "limpar_temporarios"),
    # 1.8
    ("estilo", "layout"), ("estilo", "fundo_layout"), ("retencao", "cta"), ("retencao", "cta_texto"),
    ("retencao", "final_em_loop"),
    ("ia", "usar_fontes"), ("ia", "checar_fatos"), ("imagens", "conferir_com_ia"), ("ilustracao", "servico"),
    ("ilustracao", "maximo_por_video"), ("post", "marca"),
    # 2.0
    ("modos", "atual"), ("modos", "preset_fatos"), ("modos", "preset_hipoteticos"),
    ("bonecos", "nome_a"), ("bonecos", "nome_b"), ("bonecos", "cor_a"), ("bonecos", "cor_b"), ("bonecos", "voz_a"),
    ("bonecos", "voz_b"), ("bonecos", "tom_a"), ("bonecos", "tom_b"), ("bonecos", "velocidade"),
    # 2.1
    ("ilustracao", "aviso_na_tela"), ("modos", "musica_fatos"), ("modos", "musica_hipoteticos"), ("bonecos", "etiqueta"),
    # 2.2: o elenco (Pedron, Elinton, Neytron)
    ("elenco", "dupla"), ("elenco", "voz_p"), ("elenco", "voz_e"), ("elenco", "voz_n"), ("elenco", "tom_p"),
    ("elenco", "tom_e"), ("elenco", "tom_n"), ("elenco", "velocidade_p"), ("elenco", "velocidade_e"),
    ("elenco", "velocidade_n"), ("elenco", "cor_por_personagem"), ("elenco", "nome_na_cena"),
    ("elenco", "titulo_no_comeco"),
    # 2.3: a abertura do programa (a apresentação depois do gancho e a lousa)
    ("programa", "nome"), ("programa", "apresentacao"), ("programa", "fala_1"), ("programa", "fala_2"),
    ("programa", "lousa_na_abertura"),
    # 3.0: só os dois falam (a lousa de perto), sem memes e a tela final pedindo para seguir
    ("elenco", "so_apresentadores"), ("elenco", "memes"), ("programa", "pedido_seguir"), ("programa", "fala_seguir"),
    ("elenco", "lousa_zoom"), ("elenco", "lousa_mao"),
    ("elenco", "mapa_desenho"), ("elenco", "mapa_nomes"), ("elenco", "desenhos_lab"), ("elenco", "selo_numero"),
    ("elenco", "cena_completa"),
    # 2.2: o começo dos vídeos de Curiosidades
    ("abertura", "cortes_rapidos"), ("abertura", "cartela"), ("abertura", "desenho_na_cartela"),
    ("abertura", "som_da_cartela"),
    # 1.9
    ("postagem", "youtube_automatico"), ("postagem", "youtube_antecedencia"), ("postagem", "youtube_categoria"),
    ("postagem", "youtube_sintetico"), ("postagem", "instagram_automatico"), ("postagem", "instagram_no_feed"),
    # 3.3
    ("narracao", "legenda_por_extenso"), ("ia", "explicar_termos"), ("elenco", "camera_nas_cenas"),
    ("elenco", "close_no_comeco"), ("elenco", "close_reacao"), ("elenco", "rosto_nas_cenas"),
    ("audio", "musica_nas_pausas"), ("audio", "subida_nas_pausas"), ("imagens", "cortes_no_ritmo"), ("imagens", "infografico_sem_foto"),
    ("imagens", "primeira_cheia"), ("imagens", "preferir_video"), ("audio", "pular_intro_musica"),
    ("retencao", "final_emendado"), ("retencao", "medidor"), ("retencao", "meta_mudancas_fatos"),
    ("retencao", "meta_mudancas_animados"), ("retencao", "meta_rosto"), ("retencao", "queda_max_db"),
    ("retencao", "pedido_fim"), ("retencao", "pedido_fim_animados"), ("retencao", "fala_comentar"),
    ("retencao", "fala_seguir"), ("post", "perfil"), ("post", "nome_canal"), ("post", "frase_canal"),
    ("post", "perfil_animados"), ("post", "marca_animados"), ("post", "frase_canal_animados"),
    ("post", "repetir_pedido"), ("post", "pacote"), ("postagem", "ler_analises"),
    ("post", "capas_extras"), ("post", "thumb_youtube"), ("post", "creditos"), ("post", "cabecalho_descricao"),  # 3.4
]


def valores_config() -> dict:
    c = cfg()
    vals = {f"{s}.{k}": c.s(s, k) for s, k in CAMPOS_CONFIG}
    fontes = ["auto", "anton", "poppins", "arial black", "impact"]
    if F.P_FONTES.exists():
        embut = set(F.FONTES_EMBUTIDAS.values())
        fontes += sorted(p.name for p in list(F.P_FONTES.glob("*.ttf")) + list(F.P_FONTES.glob("*.otf"))
                         if p.name not in embut)
    pool, origem = F.pool_aleatorio(c)
    partes: dict[str, Any] = {"proprios_por_modo": {}}
    with F.Quieto():                                  # 2.1: o visual que os vídeos animados usam de verdade
        for m in F.PARTES_ANIMADAS:                   # 3.4.2: o de cada parte (E se...?, Ciência e Histórias)
            efetivo = F.cfg_do_modo(c, m)
            partes[m] = {k: efetivo.s(*k.split(".", 1)) for k in F.CAMPOS_POR_PARTE}
            partes["proprios_por_modo"][m] = sorted(F.ajustes_da_parte(c, m))
    partes["proprios"] = partes["proprios_por_modo"]["hipoteticos"]
    return {"valores": vals, "partes": partes, "fontes": fontes, "chaves": estado_chaves(c), "pasta": str(F.P_PRONTOS),
            "padrao": F.P_PRONTOS == F.P_PRONTOS_PADRAO, "tem_whisper": _tem_whisper(),
            "ffmpeg": str(F.FFMPEG or ""), "cores": list(F.CORES_DESTAQUE),
            "eleven_nomes": F.nomes_eleven(),
            "sorteio": {"n": len(pool), "origem": origem, "nomes": [F.nome_voz(x) for x in pool][:30]}}


# 3.4.2: o prefixo das opções de cada parte animada em Ajustes (h: E se...?, c: Ciência, s: Histórias)
PREFIXO_PARTE = {"h:": "hipoteticos", "c:": "ciencia", "s:": "historias"}


def salvar_valores(valores: dict) -> None:
    permitidos = {f"{s}.{k}" for s, k in CAMPOS_CONFIG}
    mud = {}
    for chave, v in (valores or {}).items():
        parte = PREFIXO_PARTE.get(chave[:2])                     # 2.1: só para uma parte animada (3.4.2: cada uma)
        if parte and chave[2:] in F.CAMPOS_POR_PARTE:
            mud[(F.secao_da_parte(parte), chave[2:])] = ("sim" if v else "nao") if isinstance(v, bool) else str(v)
            continue
        if chave not in permitidos:
            continue
        s, k = chave.split(".", 1)
        if isinstance(v, bool):
            v = "sim" if v else "nao"
        mud[(s, k)] = str(v)
    if mud:
        F.salvar_config(mud)
        try:
            FL.tentar_ja()                     # 3.4: trocou algo nos Ajustes = a fila tenta a IA de novo agora
        except Exception:  # noqa: BLE001
            pass


def _tem_whisper() -> bool:
    import importlib.util
    try:
        return importlib.util.find_spec("faster_whisper") is not None
    except Exception:  # noqa: BLE001
        return False


def previa_png(op: dict) -> bytes:
    import io
    c = cfg()
    base = {"estilo_legenda": c.s("estilo", "estilo_legenda", "caixa"), "cor_destaque": c.s("estilo", "cor_destaque"),
            "cor_enfase": c.s("estilo", "cor_enfase"), "palavras_por_legenda": c.i("estilo", "palavras_por_legenda", 3),
            "tamanho_legenda": c.i("estilo", "tamanho_legenda", 84), "posicao_legenda": c.i("estilo", "posicao_legenda", 60),
            "maiusculas": c.b("estilo", "maiusculas", True), "titulo": c.f("estilo", "titulo_na_tela", 3) > 0,
            "tamanho_titulo": c.i("estilo", "tamanho_titulo", 62), "barra_progresso": c.b("estilo", "barra_progresso", True),
            "filtro_escuro": c.b("estilo", "filtro_escuro", True), "vinheta": c.b("estilo", "vinheta", True),
            "grao": c.i("estilo", "grao", 7), "fonte_nome": c.s("estilo", "fonte", "auto")}
    for k, v in (op or {}).items():
        base[k] = v
    nome_fonte = str(base.pop("fonte_nome", "auto"))
    c.cp.set("estilo", "fonte", nome_fonte)
    base["fonte"] = F.achar_fonte(c)
    im = F.previa_estilo(base, 360)
    buf = io.BytesIO()
    im.save(buf, "PNG")
    return buf.getvalue()


# ======================================================================
#  Contas e chaves (assistente "Conexões")
# ======================================================================
def _get_json(url: str, cab: dict | None = None, timeout: int = 25) -> Any:
    req = urllib.request.Request(url, headers={"User-Agent": F.UA, **(cab or {})})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "replace") or "{}")


def testar_chave(servico: str, chave: str, extra: dict | None = None) -> tuple[bool, str]:
    """Testa uma chave direto no serviço. Nunca grava nada nem mostra a chave."""
    chave = (chave or "").strip()
    if not chave and servico != "openai":
        return False, "Cole a chave primeiro."
    try:
        if servico == "pixabay":
            d = _get_json("https://pixabay.com/api/?" + urllib.parse.urlencode(
                {"key": chave, "q": "forest", "per_page": 3, "image_type": "photo"}))
            n = d.get("totalHits", 0)
            return True, f"Funcionou! O Pixabay achou {n:,} fotos de teste.".replace(",", ".")
        if servico == "pexels":
            d = _get_json("https://api.pexels.com/v1/search?query=forest&per_page=1", {"Authorization": chave})
            return True, f"Funcionou! O Pexels respondeu ({d.get('total_results', 0)} fotos de teste)."
        if servico == "gemini":
            nomes = IA.modelos_gemini(chave)
            melhor = IA.escolher_modelo_gemini(nomes) if nomes else ""
            return (True, f"Funcionou! Vou usar o modelo {melhor.split('/')[-1]}.") if nomes else \
                (False, "A chave não listou modelos.")
        if servico == "claude":
            d = _get_json("https://api.anthropic.com/v1/models", {"x-api-key": chave, "anthropic-version": "2023-06-01"})
            return True, f"Funcionou! {len(d.get('data', []))} modelos disponíveis."
        if servico == "openai":
            url = ((extra or {}).get("url") or cfg().s("ia", "openai_url")).rstrip("/")
            if not url:
                return False, "Preencha o endereço (URL base) do serviço."
            cab = {"Authorization": f"Bearer {chave}"} if chave else {}
            d = _get_json(url + "/models", cab)
            ids = [str(x.get("id")) for x in (d.get("data") or []) if isinstance(x, dict) and x.get("id")]
            fixo = cfg().s("ia", "openai_modelo").strip()
            auto = next((m for m in IA.PREFERIDOS_OPENAI if m in ids), "") or \
                next((m for m in ids if not any(r in m.lower() for r in IA._NAO_CONVERSA)), "")
            usa = fixo or auto
            return True, (f"Funcionou! {len(ids)} modelos no serviço. A Fábrica vai usar: {usa}."
                          if usa else f"Funcionou! {len(ids)} modelos no serviço.")
        if servico == "cloudflare":
            conta = str((extra or {}).get("conta") or cfg().s("ilustracao", "cloudflare_conta")).strip()
            if not re.fullmatch(r"[0-9a-fA-F]{32}", conta):
                return False, ("Cole também o ID da conta (Account ID): são 32 letras e números, que aparecem no "
                               "painel do Cloudflare, em Workers AI ou na página inicial da conta.")
            ativo = False
            for url in ("https://api.cloudflare.com/client/v4/user/tokens/verify",
                        f"https://api.cloudflare.com/client/v4/accounts/{conta}/tokens/verify"):
                try:
                    d = _get_json(url, {"Authorization": f"Bearer {chave}"})
                except urllib.error.HTTPError:
                    continue
                if (d.get("result") or {}).get("status") == "active":
                    ativo = True
                    break
            if not ativo:
                return False, "O Cloudflare não aceitou o token. Crie um com o modelo \"Workers AI\" e cole de novo."
            # token válido não basta: ele precisa da permissão Workers AI nessa conta (um token feito para publicar
            # um site ou um Worker, por exemplo, passa no teste acima mas não desenha)
            try:
                d = _get_json(f"https://api.cloudflare.com/client/v4/accounts/{conta}/ai/models/search?per_page=1",
                              {"Authorization": f"Bearer {chave}"})
            except urllib.error.HTTPError as e:
                if e.code in (401, 403, 404):
                    return False, ("A chave é válida, mas não pode usar o Workers AI nessa conta. Confira se o ID da "
                                   "conta é o mesmo da chave e se a chave tem a permissão Conta › Workers AI › Ler "
                                   "(My Profile › API Tokens › Editar) — ou crie uma com o modelo \"Workers AI\".")
                raise
            if isinstance(d, dict) and d.get("success") is False:
                return False, "A chave é válida, mas o Workers AI recusou: " + \
                    "; ".join(str(x.get("message", x)) for x in (d.get("errors") or [])[:2] if isinstance(x, dict))
            return True, "Funcionou! As ilustrações vão ser feitas no Cloudflare (FLUX), de graça."
        if servico == "youtube":
            return RF.testar_chave(chave)
        if servico == "pollinations":
            d = _get_json("https://gen.pollinations.ai/account/balance", {"Authorization": f"Bearer {chave}"})
            saldo = d.get("balance", d.get("pollen", "")) if isinstance(d, dict) else ""
            return True, "Funcionou! As ilustrações vão usar a sua conta (mais rápidas)." + \
                (f" Saldo: {saldo} pollen." if saldo != "" else "")
        if servico.startswith("elevenlabs"):          # 3.4: a principal e as reservas
            try:
                d = _get_json("https://api.elevenlabs.io/v1/user/subscription", {"xi-api-key": chave})
                usados, lim = d.get("character_count", 0), d.get("character_limit", 0)
                return True, f"Funcionou! Plano {d.get('tier', '?')}: {usados:,} de {lim:,} caracteres usados." \
                    .replace(",", ".")
            except urllib.error.HTTPError as e:
                if e.code != 401 or b"missing_permissions" not in e.read()[:2000]:
                    raise
                _get_json("https://api.elevenlabs.io/v1/voices", {"xi-api-key": chave})
                return True, "Funcionou! (a chave tem acesso às vozes)"
    except urllib.error.HTTPError as e:
        corpo = ""
        try:
            corpo = e.read().decode("utf-8", "replace")[:300]
        except Exception:  # noqa: BLE001
            pass
        if e.code in (400, 401, 403):
            return False, f"O serviço recusou a chave (erro {e.code}). Confira se copiou ela inteira, sem espaços."
        if e.code == 429:
            return True, "A chave existe, mas o serviço pediu um tempo (limite por minuto). Pode salvar."
        return False, f"O serviço respondeu com erro {e.code}. {re.sub(r'<[^>]+>', '', corpo)[:120]}"
    except IA.ErroIA as e:
        cod = getattr(e, "codigo", 0)
        if cod in (400, 401, 403):
            return False, f"O serviço recusou a chave (erro {cod}). Confira se copiou ela inteira, sem espaços."
        return False, str(e)
    except (urllib.error.URLError, socket.timeout, TimeoutError) as e:
        return False, f"Sem conexão com o serviço ({getattr(e, 'reason', e)}). Confira a internet."
    except Exception as e:  # noqa: BLE001
        return False, f"Não deu para testar: {e}"
    return False, "Serviço desconhecido."


# ======================================================================
#  Produção e tarefas em segundo plano
# ======================================================================
def produzir(nomes: list[str], aprovar: bool = False, esperando: list[str] | None = None) -> str:
    """Manda produzir os roteiros. 3.3 (item 38): com "Aprovar roteiro antes de renderizar", só os aprovados vão
    (aprovar=True aprova antes: o "Gerar vídeo" do editor, com o roteiro aberto, e o "Aprovar" da tela rápida);
    os outros ficam em `esperando` para a tela de aprovação."""
    lista, modelos = [], []
    for n in nomes:
        try:
            p = _arq_roteiro(n)
        except F.ErroUsuario:
            continue
        if not p.exists():
            continue
        try:
            if F.roteiro_ainda_e_modelo(F.ler_roteiro(p)):
                modelos.append(p.name)
                continue
        except Exception:  # noqa: BLE001
            pass
        lista.append(p)
    if modelos:
        aviso_modelo = (f"'{modelos[0]}' ainda tem o texto de exemplo do modelo (as instruções seriam narradas). "
                        "Escreva a narração das cenas ou gere o roteiro com a IA.")
        if not lista:
            raise F.ErroUsuario(aviso_modelo)
        avisar(aviso_modelo + f" Pulei {len(modelos)} roteiro(s) assim.", "aviso")
    if FAP.ligada(cfg()):                         # 3.3 (item 38): aprovar antes de renderizar
        if aprovar:
            for p in lista:
                if not FAP.aprovado(p):
                    # parecido demais com outro do canal: não aprova sozinho (a tela mostra o aviso e as saídas)
                    if not FAP.checar(p, cfg())["passou"] and not FAP.aprovado_ciente(p):
                        continue
                    FAP.aprovar(p)
                FL.depois_da_aprovacao(p.stem, True)
        faltam = [p for p in lista if not FAP.aprovado(p)]
        if faltam:
            lista = [p for p in lista if p not in faltam]
            if esperando is not None:
                esperando.extend(p.stem for p in faltam)
            if not lista:
                return (f"{len(faltam)} roteiro(s) esperando a sua aprovação antes de virar vídeo." if len(faltam) > 1
                        else f"\"{F.titulo_rapido(faltam[0])}\" espera a sua aprovação antes de virar vídeo.")
    with TRAVA:
        if PROD["ativa"]:
            novos = [p.name for p in lista if p.name not in PROD["gerando"] and p.name not in PROD["proximos"]]
            PROD["proximos"] += novos
            return f"{len(novos)} vídeo(s) na fila: começam quando o atual terminar." if novos else "Já estão na fila."
    if INICIO["ffmpeg"] is None:
        raise F.ErroUsuario("Ainda verificando o FFmpeg… tente de novo em instantes.")
    if not INICIO["ffmpeg"]:
        raise F.ErroUsuario("Falta o FFmpeg (o motor que monta os vídeos). Clique em \"Instalar FFmpeg\".")
    if not lista:
        raise F.ErroUsuario("Nada para gerar: todos os roteiros já estão prontos.")
    with TRAVA:
        PROD.update({"ativa": True, "fila": [p.name for p in lista], "gerando": [p.name for p in lista], "i": 0,
                     "n": len(lista), "atual": "", "titulo": "", "etapa": "", "pct": 0.0, "texto": "Começando…",
                     "inicio": time.time(), "resumo": None})
    F.CANCELAR.clear()
    c = cfg()
    if not (c.s("imagens", "pixabay_chave") or c.s("imagens", "pexels_chave")):
        LOG.add("Sem chave do Pixabay: fundos só com fotos (Openverse + Wikimedia). Veja em Conexões.", "fraco")
    threading.Thread(target=_trabalho, args=(lista,), daemon=True).start()
    return f"Produzindo {len(lista)} vídeo(s)…"


def _produzir_com_nova_tentativa(p: Path, c: F.Cfg) -> None:
    """3.4 (item 9): se o FFmpeg cair no meio (falta de memória, PC sobrecarregado), a Fábrica tenta o mesmo vídeo
    mais uma vez, com o PC no modo leve (menos núcleos), antes de desistir e passar para o próximo."""
    try:
        F.produzir(p, c)
        return
    except F.ErroFFmpeg as e:
        if F.CANCELAR.is_set():
            raise
        F.registrar_falha(p.name + " (1ª tentativa)", e)
        LOG.add(f"↻ {p.name}: o FFmpeg falhou ({str(e).splitlines()[0][:120]}). Tentando de novo com o PC mais leve…",
                "aviso")
    F._LOCAL.uso_do_pc = "leve"
    try:
        F.produzir(p, c)
    finally:
        F._LOCAL.uso_do_pc = ""


def _celular_ocupado(sim: bool) -> None:
    if PONTE[0] is not None:
        try:
            PONTE[0].ocupado(sim)
            if not sim:
                PONTE[0].notificar("Fábrica Dark ligada", "Toque para abrir", -1)
        except Exception:  # noqa: BLE001
            pass


def _para_galeria(p: Path) -> None:
    """3.4: no celular, o vídeo pronto aparece na galeria (Filmes/FabricaDark)."""
    if PONTE[0] is None:
        return
    try:
        mp4 = F.arquivo_pronto(p.stem, ".mp4")
        if mp4.exists():
            PONTE[0].para_galeria(str(mp4), mp4.name)
    except Exception as e:  # noqa: BLE001
        F.registrar_falha("galeria do celular", e)


def _trabalho(lista: list[Path]) -> None:
    c = cfg()
    ok = falhas = 0
    cancelado = False
    _celular_ocupado(True)
    for i, p in enumerate(lista, 1):
        with TRAVA:
            PROD.update({"i": i, "atual": p.stem, "titulo": F.titulo_rapido(p), "etapa": "voz", "pct": 0.0,
                         "texto": "🎙  narração…"})
        try:
            _produzir_com_nova_tentativa(p, c)
            ok += 1
            with TRAVA:
                PROD["erros"].pop(p.name, None)
            _para_galeria(p)
            try:                                      # 3.4 (item 13): o vídeo novo vai já para o outro aparelho
                import fabrica_nuvem as NV
                if NV.conectada():
                    NV.agendar()
            except Exception:  # noqa: BLE001
                pass
        except F.Cancelado:
            cancelado = True
            break
        except (F.ErroUsuario, F.ErroFFmpeg) as e:
            falhas += 1
            with TRAVA:
                PROD["erros"][p.name] = str(e)
            F.registrar_falha(p.name, e)                 # 2.2: o motivo (e os detalhes técnicos) fica no erros.log
            LOG.add(f"✕ {p.name}: {e}", "erro")
        except Exception as e:  # noqa: BLE001
            falhas += 1
            with TRAVA:
                PROD["erros"][p.name] = str(e)
            _registrar_erro(p.name)
            LOG.add(f"✕ {p.name}: erro inesperado ({e}) — detalhes em _cache\\erros.log", "erro")
        finally:
            with TRAVA:
                if p.name in PROD["gerando"]:
                    PROD["gerando"].remove(p.name)
    F.prioridade_normal()                         # 3.4: a Fábrica volta à prioridade normal entre as produções
    _celular_ocupado(False)
    try:
        F.gerar_painel()
    except Exception:  # noqa: BLE001
        pass
    with TRAVA:
        seguintes = [] if cancelado else list(PROD["proximos"])
        PROD.update({"ativa": False, "gerando": [], "proximos": [], "atual": "", "etapa": "", "pct": 0.0,
                     "resumo": {"ok": ok, "falhas": falhas, "cancelado": cancelado, "t": time.time()}})
    F.CANCELAR.clear()
    if cancelado:
        avisar(f"Produção cancelada. {ok} vídeo(s) ficaram prontos antes.", "aviso")
    elif falhas:
        avisar(f"{ok} vídeo(s) pronto(s), {falhas} com erro — veja o motivo no registro.", "erro")
    else:
        avisar(f"✓ {ok} vídeo(s) pronto(s)! Veja em Vídeos prontos.", "ok")
    if seguintes:
        time.sleep(0.4)
        try:
            produzir([Path(n).stem for n in seguintes])
        except Exception as e:  # noqa: BLE001
            avisar(str(e), "erro")


PREVIA_ANIM: dict = {"ativa": False, "erro": "", "pronto": False, "seq": 0, "t": 0.0, "avisos": []}


def iniciar_previa_anim(dupla: str = "", modo: str = "hipoteticos") -> None:
    """2.1: monta a prévia em vídeo dos bonecos (Ajustes > Vídeos animados) numa thread silenciosa.
    2.2: com a dupla escolhida (vazio = a próxima do rodízio). 3.4.2: com o visual da aba (E se...? ou Ciência).
    3.5: na aba Histórias, uma história curta com os personagens da biblioteca."""
    with TRAVA:
        if PREVIA_ANIM["ativa"]:
            return
        PREVIA_ANIM.update({"ativa": True, "erro": "", "pronto": False, "t": time.time(), "avisos": []})

    def rodar() -> None:
        erro = ""
        try:
            import fabrica_bonecos as FB
            F.garantir_ffmpeg()
            F.AVISOS_VOZ.clear()
            FB.previa_video(cfg(), dupla, modo)
        except (F.ErroUsuario, IA.ErroIA) as e:
            erro = str(e)
            F.registrar_falha("prévia dos vídeos animados", e)
        except Exception as e:  # noqa: BLE001
            _registrar_erro("prévia dos bonecos")
            erro = f"erro inesperado ({e}) — detalhes em _cache\\erros.log"
        with TRAVA:
            PREVIA_ANIM.update({"ativa": False, "erro": erro, "pronto": not erro, "seq": PREVIA_ANIM["seq"] + 1,
                                "t": time.time() - PREVIA_ANIM["t"], "avisos": list(F.AVISOS_VOZ)})
    threading.Thread(target=rodar, daemon=True).start()


FRASES_TESTE = {"P": "Que demais! Essa é a voz do Pedron.", "E": "Ótimo. Essa é a voz do Elinton.",
                "N": "Calma. Essa é a voz do Neytron.", "": "E essa é a voz do narrador."}


def testar_vozes_elenco() -> list[dict]:
    """2.2: narra uma frase curta com a voz de cada personagem e diz qual funciona (e por que não)."""
    import fabrica_elenco as FE
    c0 = F.cfg_do_modo(cfg(), "hipoteticos")
    motor = (c0.s("narracao", "motor", "edge") or "edge").lower()
    r = F.Roteiro(arquivo=F.P_CACHE / "teste_vozes.txt", nome="teste_vozes", modo="hipoteticos")
    out = []
    contas: dict | None = None
    for q in FE.LETRAS:                                  # 3.0: só os três (os vídeos animados não têm mais narrador)
        cena = F.Cena(num=1, midia="lab:", texto=FRASES_TESTE[q], falante=q, narrador=not q)
        motor_q, r_q, cfg_q = F.voz_do_falante(cena, motor, r, c0)
        m, v, vel, tom = F._voz_de(motor_q, r_q, cfg_q)
        item = {"letra": q or "narrador", "nome": FE.NOME.get(q, "Narrador"), "voz": F.descrever_voz(m, v, vel, tom),
                "ok": False, "erro": ""}
        if m == "elevenlabs" and v:                      # 3.0: voz que não é do Brasil puxa o sotaque de Portugal
            try:
                if contas is None:
                    contas = {x["id"]: x for x in F.vozes_elevenlabs(c0.s("narracao", "elevenlabs_chave"))}
                info = contas.get(v)
                if info is not None and not info.get("br"):
                    item["aviso"] = ("essa voz do ElevenLabs não é marcada como português do Brasil: o sotaque pode "
                                     "sair de Portugal. Para o sotaque brasileiro, escolha uma voz do Brasil (a "
                                     "biblioteca de vozes da Fábrica agora mostra só as do Brasil).")
            except Exception:  # noqa: BLE001
                pass
        elif m != "elevenlabs" and re.match(r"^pt-(?!BR)", v or "", re.I):   # 3.0: voz da Microsoft de Portugal
            item["aviso"] = ("essa voz da Microsoft é de Portugal: o sotaque sai de lá. Para o sotaque brasileiro, "
                             "escolha uma voz pt-BR (Antonio, Francisca, Thalita...).")
        t0 = time.time()
        try:
            with F.Quieto():
                mp3, _pals = F.narrar(cena.texto, motor_q, r_q, cfg_q)
            F.P_AMOSTRAS.mkdir(parents=True, exist_ok=True)
            copia = F.P_AMOSTRAS / f"teste_elenco_{q or 'narrador'}.mp3"
            shutil.copyfile(mp3, copia)
            item.update(ok=True, segundos=round(F.duracao_midia(mp3), 1),
                        url=f"/api/arquivo?tipo=amostra&nome={urllib.parse.quote(copia.name)}&t={TOKEN}&n={int(time.time())}")
        except Exception as e:  # noqa: BLE001
            item["erro"] = str(e)
            F.registrar_falha(f"teste da voz do {FE.NOME.get(q, 'narrador')}", e)
        item["t"] = round(time.time() - t0, 1)
        out.append(item)
    return out


def tarefa(rotulo: str, tipo: str, trabalho: Callable[[Callable[[str], None]], Any],
           ao_fim: Callable[[Any], tuple[str, str]] | None = None) -> None:
    """Roda um trabalho da IA em segundo plano (um por vez)."""
    with TRAVA:
        if TAREFA["ativa"]:
            raise F.ErroUsuario("A IA já está trabalhando. Espere terminar.")
        TAREFA.update({"ativa": True, "rotulo": rotulo, "passo": "", "tipo": tipo, "fim": None, "abrir": "",
                       "comparar": ""})

    def passo(texto: str) -> None:
        with TRAVA:
            TAREFA["passo"] = texto

    def rodar() -> None:
        res: Any = None
        erro = ""
        try:
            res = trabalho(passo)
        except (IA.ErroIA, F.ErroUsuario) as e:
            erro = str(e)
        except Exception as e:  # noqa: BLE001
            _registrar_erro(rotulo)
            erro = f"erro inesperado ({e}) — detalhes em _cache\\erros.log"
        texto, tipo_av = (f"{rotulo.rstrip('…')}: {erro}", "erro") if erro else \
            (ao_fim(res) if ao_fim else ("Pronto.", "ok"))
        with TRAVA:
            TAREFA.update({"ativa": False, "passo": "", "seq": TAREFA["seq"] + 1,
                           "fim": {"tipo": tipo, "ok": not erro, "texto": texto}})
        if texto:
            avisar(texto, tipo_av)
    threading.Thread(target=rodar, daemon=True).start()


def escrever_roteiros(ids: list[str], refazer: bool, gerar_videos: bool) -> str:
    """1.9: as ideias escolhidas entram na fila de roteiros (dá para mandar mais enquanto ela trabalha)."""
    dados = IA.carregar_temas()
    temas = [t for t in dados["temas"] if t["id"] in ids and (refazer or IA.caminho_roteiro(t) is None)]
    if not temas:
        raise F.ErroUsuario("As ideias escolhidas já têm roteiro.")
    if not IA.automatica(cfg()):
        raise F.ErroUsuario("Escolha uma IA automática em Conexões (ou use o modo copiar e colar).")
    n = FL.adicionar_ideias([t["id"] for t in temas], gerar_videos, refazer)
    if not n:
        return "Essas ideias já estão na fila."
    return f"{n} roteiro(s) na fila" + (" (cada um vira vídeo assim que ficar pronto)" if gerar_videos else "") + "."


def verificacoes_iniciais() -> None:
    try:
        INICIO["msg"] = "Verificando componentes…"
        F.garantir_dependencias()
    except Exception as e:  # noqa: BLE001
        LOG.add(f"não consegui verificar atualizações: {e}", "fraco")
    INICIO["msg"] = "Procurando o FFmpeg…"
    ok = False
    try:
        ok = F.usar_ffmpeg_encontrado()
    except Exception:  # noqa: BLE001
        ok = False
    INICIO.update({"ffmpeg": ok, "pronto": True, "msg": ""})
    if ok:
        LOG.add(f"FFmpeg: {F.FFMPEG}", "fraco")
        if F.PAINEL_DESATUALIZADO[0]:          # a pasta prontos foi organizada: o painel aponta para as subpastas
            try:
                F.gerar_painel()
                F.PAINEL_DESATUALIZADO[0] = False
            except Exception:  # noqa: BLE001
                pass
    else:
        avisar("Falta o FFmpeg (o motor que monta os vídeos). Clique em \"Instalar FFmpeg\" na barra lateral.", "aviso")


RETOMAR_ESPERA = 600       # meio segundo cada: até 5 minutos esperando a verificação do FFmpeg
RETOMANDO: set[str] = set()  # 3.4: roteiros da fila que voltam para a produção assim que o programa termina de abrir


def preparar_retomada() -> list[str]:
    """3.4 (item 9): a fila nunca para. Quando o programa fechou no meio da produção, os vídeos que estavam na fila
    de produção voltam para ela ao abrir (antes viravam "cancelado"). E, sem a aprovação antes de renderizar, os
    roteiros que esperavam aprovação também vão para a produção."""
    d = FL.carregar()
    aprovar_lig = FAP.ligada(cfg())
    nomes: list[str] = []
    mudou = False
    for x in d["itens"]:
        rot = str(x.get("roteiro") or "")
        if not rot or not (F.P_ROTEIROS / (rot + ".txt")).exists():
            continue
        if x["status"] == "produzindo" and not F.arquivo_pronto(rot, ".mp4").exists():
            nomes.append(rot)
        elif x["status"] == "aprovar" and not aprovar_lig:
            x.update(status="produzindo", etapa="na fila de produção")
            nomes.append(rot)
            mudou = True
    if mudou:
        FL.salvar(d)
    with TRAVA:
        RETOMANDO.update(n + ".txt" for n in nomes)
    return nomes


def _retomar_producao(nomes: list[str]) -> None:
    for _ in range(RETOMAR_ESPERA):
        if INICIO["pronto"]:
            break
        time.sleep(0.5)
    try:
        if nomes:
            LOG.add(f"↻ Fila: {len(nomes)} vídeo(s) que estavam na produção quando o programa fechou voltaram para "
                    "a produção.", "info")
            produzir(nomes)
    except Exception as e:  # noqa: BLE001
        avisar(f"Fila: não consegui retomar a produção ({e}).", "erro")
    finally:
        with TRAVA:
            RETOMANDO.clear()


def _iniciais() -> list[str]:
    return [Path(a).stem for a in sys.argv[1:] if a.lower().endswith(".txt") and Path(a).exists()]


def _aguardar_e_produzir(nomes: list[str]) -> None:
    for _ in range(600):
        if INICIO["pronto"]:
            break
        time.sleep(0.5)
    try:
        produzir(nomes)
    except Exception as e:  # noqa: BLE001
        avisar(str(e), "erro")


# ======================================================================
#  Coisas do Windows (abrir pasta, escolher pasta, atalho)
# ======================================================================
def abrir_no_sistema(p: Path | str) -> None:
    alvo = str(p)
    if F.IS_WIN:
        os.startfile(alvo)  # type: ignore[attr-defined]  # noqa: S606
    elif sys.platform == "darwin":
        subprocess.Popen(["open", alvo])
    else:
        subprocess.Popen(["xdg-open", alvo])


def mostrar_na_pasta(p: Path) -> None:
    if F.IS_WIN and p.exists():
        subprocess.Popen(["explorer", "/select,", str(p)])
    else:
        abrir_no_sistema(p.parent if p.is_file() else p)


def escolher_pasta(inicial: Path) -> str:
    """Janela do Windows para escolher uma pasta (roda numa thread própria do Tk)."""
    resultado = [""]

    def rodar() -> None:
        try:
            import tkinter as tk
            from tkinter import filedialog
            raiz = tk.Tk()
            raiz.withdraw()
            raiz.attributes("-topmost", True)
            resultado[0] = filedialog.askdirectory(parent=raiz, title="Onde salvar os vídeos prontos?",
                                                   initialdir=str(inicial), mustexist=False) or ""
            raiz.destroy()
        except Exception:  # noqa: BLE001
            resultado[0] = ""
    t = threading.Thread(target=rodar, daemon=True)
    t.start()
    t.join(600)
    return resultado[0]


def criar_atalho() -> str:
    if not F.IS_WIN:
        raise F.ErroUsuario("O atalho na Área de Trabalho é só para Windows.")
    icone = BASE / "fabrica.ico"
    if not icone.exists():
        icone = F.criar_icone()
    alvo = Path(sys.executable) if F.CONGELADO else BASE / "Fabrica.bat"     # 3.4: o FabricaDark.exe
    ps = ("$d=[Environment]::GetFolderPath('Desktop');"
          "$s=(New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path $d 'Fábrica Dark.lnk'));"
          f"$s.TargetPath='{alvo}';$s.WorkingDirectory='{BASE}';$s.IconLocation='{icone}';"
          "$s.WindowStyle=7;$s.Description='Fábrica Dark — vídeos curtos no automático';$s.Save()")
    r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps],
                       capture_output=True, text=True, timeout=60, **F.SP)
    if r.returncode != 0:
        raise F.ErroUsuario("não consegui criar o atalho: " + (r.stderr or r.stdout)[-200:])
    return "Atalho \"Fábrica Dark\" criado na Área de Trabalho."


# ======================================================================
#  Servidor local
# ======================================================================
class Servidor(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = os.name != "nt"

    def server_bind(self) -> None:
        if os.name == "nt" and hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            try:
                self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)  # type: ignore[attr-defined]
            except OSError:
                pass
        super().server_bind()


class ErroAPI(Exception):
    pass


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "FabricaDark"

    def log_message(self, *a: Any) -> None:
        pass

    # ---------- respostas
    def _enviar(self, codigo: int, corpo: bytes | str, tipo: str = "application/json; charset=utf-8",
                extra: dict | None = None) -> None:
        if isinstance(corpo, str):
            corpo = corpo.encode("utf-8")
        self.send_response(codigo)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(corpo)))
        self.send_header("Cache-Control", "no-store")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        try:
            self.wfile.write(corpo)
        except Exception:  # noqa: BLE001
            pass

    def _json(self, obj: Any, codigo: int = 200) -> None:
        self._enviar(codigo, json.dumps(obj, ensure_ascii=False))

    def _host_ok(self) -> bool:
        h = (self.headers.get("Host") or "").split(":")[0]
        return h in ("127.0.0.1", "localhost")

    def _token_ok(self, qs: dict) -> bool:
        return self.headers.get("X-T") == TOKEN or (qs.get("t") or [""])[0] == TOKEN

    def _corpo(self) -> dict:
        n = int(self.headers.get("Content-Length") or 0)
        if not n:
            return {}
        try:
            return json.loads(self.rfile.read(n).decode("utf-8"))
        except Exception:  # noqa: BLE001
            return {}

    def _arquivo(self, p: Path, tipo: str | None = None, cache: bool = False) -> None:
        if not p.exists() or not p.is_file():
            return self._enviar(404, "")
        tipo = tipo or mimetypes.guess_type(p.name)[0] or "application/octet-stream"
        tam = p.stat().st_size
        faixa = self.headers.get("Range")
        extra = {"Accept-Ranges": "bytes"}
        if cache:
            extra["Cache-Control"] = "max-age=3600"
        ini, fim = 0, tam - 1
        codigo = 200
        if faixa:
            m = re.match(r"bytes=(\d*)-(\d*)", faixa)
            if m:
                if m.group(1):
                    ini = int(m.group(1))
                    fim = int(m.group(2)) if m.group(2) else tam - 1
                elif m.group(2):
                    ini = max(0, tam - int(m.group(2)))
                fim = min(fim, tam - 1)
                if ini > fim:
                    self.send_response(416)
                    self.send_header("Content-Range", f"bytes */{tam}")
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return None
                codigo = 206
                extra["Content-Range"] = f"bytes {ini}-{fim}/{tam}"
        n = fim - ini + 1
        self.send_response(codigo)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(n))
        for k, v in extra.items():
            self.send_header(k, v)
        if not cache:
            self.send_header("Cache-Control", "no-store")
        self.end_headers()
        try:
            with open(p, "rb") as f:
                f.seek(ini)
                falta = n
                while falta > 0:
                    bloco = f.read(min(256 * 1024, falta))
                    if not bloco:
                        break
                    self.wfile.write(bloco)
                    falta -= len(bloco)
        except (ConnectionError, OSError):
            pass
        return None

    # ---------- GET
    def do_GET(self) -> None:  # noqa: N802
        if not self._host_ok():
            return self._enviar(403, "{}")
        u = urllib.parse.urlsplit(self.path)
        p, qs = u.path, urllib.parse.parse_qs(u.query)
        if p == "/":
            pagina = (PASTA_UI / "index.html").read_text(encoding="utf-8")
            return self._enviar(200, pagina.replace("__TOKEN__", TOKEN).replace("__VERSAO__", F.VERSAO),
                                "text/html; charset=utf-8")
        if p in ("/logo.svg", "/favicon.svg"):
            return self._arquivo(PASTA_UI / "logo.svg", "image/svg+xml", cache=True)
        if p == "/favicon.ico":
            ico = BASE / "fabrica.ico"
            return self._arquivo(ico if ico.exists() else F.criar_icone(), "image/x-icon", cache=True)
        if p == "/icone.png":
            return self._arquivo(PASTA_UI / "icone-192.png", "image/png", cache=True)
        if p.startswith("/ui/"):
            arq = PASTA_UI / Path(p[4:]).name
            return self._arquivo(arq, cache=True)
        if p == "/api/ping" and (qs.get("inst") or [""])[0]:
            return self._json({"app": "fabrica-dark", "versao": F.VERSAO})
        if not p.startswith("/api/") or not self._token_ok(qs):
            return self._enviar(403, "{}")
        ULTIMO_PING[0] = time.time()
        q = {k: v[0] for k, v in qs.items()}
        try:
            return self._get(p, q)
        except (F.ErroUsuario, IA.ErroIA, ErroAPI) as e:
            return self._json({"erro": str(e)}, 400)
        except Exception as e:  # noqa: BLE001
            _registrar_erro("GET " + p)
            return self._json({"erro": f"falha interna ({e})"}, 500)

    def _get(self, p: str, q: dict) -> None:
        if p == "/api/ping":
            return self._json({"ok": True})
        if p == "/api/estado":
            return self._json(info_estado(int(q.get("log") or 0), int(q.get("av") or 0)))
        if p == "/api/temas":
            return self._json(lista_temas())
        if p == "/api/pedido/temas":
            dados = IA.carregar_temas()
            return self._json({"texto": IA.prompt_temas(dados, int(q.get("n") or 10), q.get("foco", ""),
                                                        q.get("serie", ""), q.get("modo", "fatos"))})
        if p == "/api/pedido/roteiros":
            dados = IA.carregar_temas()
            ids = [x for x in (q.get("ids") or "").split(",") if x]
            temas = [t for t in dados["temas"] if t["id"] in ids][:3]
            if not temas:
                raise ErroAPI("escolha pelo menos uma ideia")
            return self._json({"texto": IA.prompt_roteiros_lote(temas), "ids": [t["id"] for t in temas]})
        if p == "/api/pedido/livre":                       # 3.3: com o formato, o trio e o assunto do momento
            modo_l = F.modo_valido(q.get("modo", ""))
            return self._json({"texto": F.montar_prompt_ia(q.get("tema", ""), cfg(), modo_l,
                                                           IA.dupla_do_pedido(modo_l, cfg(), q.get("elenco", "")),
                                                           q.get("formato", ""), q.get("momento", ""))})
        if p == "/api/roteiros":
            return self._json(lista_roteiros())
        if p == "/api/roteiro":
            arq = _arq_roteiro(q.get("nome", ""))
            if not arq.exists():
                raise ErroAPI("esse roteiro não existe mais")
            texto = F.normalizar_linhas(F.ler_texto(arq))
            gravacao = F.achar_narracao_propria(F.Roteiro(arquivo=arq, nome=arq.stem))
            return self._json({"nome": arq.stem, "texto": texto, "est": estimativa(texto, arq.stem),
                               "audio": gravacao.name if gravacao else "",
                               "status": _status_roteiro(arq), "erro": PROD["erros"].get(arq.name, "")})
        if p == "/api/roteiro/narrar":                 # 3.10: só as falas, para gravar no ElevenLabs
            arq = _arq_roteiro(q.get("nome", ""))
            if not arq.exists():
                raise ErroAPI("esse roteiro não existe mais")
            r = F.ler_roteiro(arq, F.normalizar_linhas(F.ler_texto(arq)))
            return self._json({"texto": F.texto_para_narrar(r), "titulo": r.titulo})
        if p == "/api/pastas/tipo":                    # 3.10: a pasta de cada tipo de vídeo e de arquivo
            linhas = []
            for m, info in F.MODOS.items():
                linhas.append({"modo": m, "rotulo": info.get("curto") or info["rotulo"],
                               "pastas": {t: str(F.PASTAS_TIPO.get((m, t)) or "") for t in ("videos", "thumbs", "textos")},
                               "padrao": {t: str(F.pasta_modo(m) / t) for t in ("videos", "thumbs", "textos")}})
            return self._json({"linhas": linhas})
        if p == "/api/prontos":
            return self._json(lista_prontos())
        if p == "/api/video":
            v = _video(q.get("nome", ""))
            postados = F.ler_postados()
            return self._json({"nome": v.stem, "dur": duracao_video(v), "descricao": F.descricoes_do_video(v),
                               "postado": F.esta_postado(v.name, postados),
                               "redes": sorted(F.redes_postadas(postados.get(v.name))),
                               "voz": F.nome_voz(F.voz_usada(v.stem)),
                               "tem_creditos": F.arquivo_pronto(v.stem, "_creditos.txt").exists(),
                               "tem_pacote": F.arquivo_pronto(v.stem, "_pacote.txt").exists()})     # 3.3
        if p == "/api/arquivo":
            tipo = q.get("tipo", "")
            if tipo == "capa":
                v = _video(q.get("nome", ""))
                return self._arquivo(F.arquivo_pronto(v.stem, "_capa.jpg"), "image/jpeg")
            if tipo == "video":
                return self._arquivo(_video(q.get("nome", "")), "video/mp4")
            if tipo == "thumb_youtube":
                v = _video(q.get("nome", ""))
                return self._arquivo(F.arquivo_pronto(v.stem, TH.SUFIXO["youtube"]), "image/jpeg")
            if tipo == "amostra":
                arq = F.P_AMOSTRAS / Path(q.get("nome", "")).name
                return self._arquivo(arq, "audio/mpeg")
            return self._enviar(404, "")
        if p == "/api/config":
            return self._json(valores_config())
        if p == "/api/previa/arquivo":
            arq = PV.arquivo(q.get("f", ""))
            return self._arquivo(arq, cache=True) if arq else self._enviar(404, "")
        if p == "/api/previa/fonte":
            arq = PV.arquivo_fonte(q.get("q", "principal"), cfg())
            if not arq or not arq.exists():
                return self._enviar(404, "")
            return self._arquivo(arq, "font/otf" if arq.suffix.lower() == ".otf" else "font/ttf", cache=True)
        if p == "/api/thumbs":
            return self._json(lista_thumbs())
        if p == "/api/thumb/abrir":
            v = _video(q.get("nome", ""))
            formato = q.get("formato", "vertical")
            op, fundos, meta = TH.op_inicial(v.stem, v, formato if formato in TH.FORMATOS else "vertical")
            return self._json({"nome": v.stem, "op": op, "fundos": fundos, "meta": meta,
                               "sugestoes": TH.sugestoes_automaticas(meta), "ia": IA.automatica(cfg()),
                               "salvas": {f: F.arquivo_pronto(v.stem, suf).exists() for f, suf in TH.SUFIXO.items()},
                               "cores": list(F.CORES_DESTAQUE), "fontes": valores_config()["fontes"]})
        if p == "/api/thumb/fundo":
            v = _video(q.get("nome", ""))
            arq = TH.miniatura(v.stem, q.get("id", "")) if q.get("mini") else TH.arquivo_fundo(v.stem, q.get("id", ""))
            return self._arquivo(arq, "image/jpeg", cache=True) if arq else self._enviar(404, "")
        if p == "/api/thumb/previa":
            import io
            v = _video(q.get("nome", ""))
            try:
                op = json.loads(q.get("op") or "{}")
            except ValueError:
                op = {}
            o = TH.normalizar(op)
            fundo = TH.arquivo_fundo(v.stem, o["fundo"]) if o["fundo"] else None
            escala = 1.0 if q.get("grande") else (0.5 if o["formato"] == "vertical" else 0.75)
            im = TH.desenhar(o, fundo, escala=escala, cfg=cfg())
            buf = io.BytesIO()
            im.save(buf, "JPEG", quality=88)
            return self._enviar(200, buf.getvalue(), "image/jpeg")
        if p == "/api/previa":
            try:
                op = json.loads(q.get("op") or "{}")
            except ValueError:
                op = {}
            return self._enviar(200, previa_png(op), "image/png")
        if p == "/api/vozes":
            try:
                vozes = F.vozes_edge()
            except Exception as e:  # noqa: BLE001
                return self._json({"vozes": [], "erro": f"não consegui listar as vozes ({e})"})
            return self._json({"vozes": vozes})
        if p == "/api/eleven/vozes":
            chave = cfg().s("narracao", "elevenlabs_chave")
            if not chave:
                return self._json({"vozes": [], "erro": "Cole a chave do ElevenLabs em Conexões para ver as vozes."})
            try:
                return self._json({"vozes": F.vozes_elevenlabs(chave), "plano": F.plano_elevenlabs(chave)})
            except F.ErroUsuario as e:
                return self._json({"vozes": [], "erro": str(e)})
            except Exception as e:  # noqa: BLE001
                return self._json({"vozes": [], "erro": f"não consegui falar com o ElevenLabs ({e})"})
        if p == "/api/pasta/contar":
            return self._json({"n": F.contar_prontos(F.P_PRONTOS)})
        if p == "/api/drive":
            pastas = F.pastas_google_drive()
            try:
                atual = F.P_PRONTOS.resolve()
            except OSError:
                atual = F.P_PRONTOS
            no_drive = any(atual == d or d in atual.parents for d in pastas)
            return self._json({"pastas": [str(x) for x in pastas],
                               "sugestao": str(pastas[0] / "Fabrica Dark") if pastas else "",
                               "atual": str(F.P_PRONTOS), "no_drive": no_drive,
                               "padrao": F.P_PRONTOS == F.P_PRONTOS_PADRAO, "n": F.contar_prontos(F.P_PRONTOS)})
        if p == "/api/fila":
            return self._json(lista_fila())
        if p == "/api/postar":
            return self._json(PO.estado())
        if p == "/api/musicas":                       # 2.1: a lista de músicas (com a escolhida de cada parte)
            c = cfg()
            return self._json({"musicas": F.listar_musicas(),
                               "escolhas": {m: c.s("modos", f"musica_{F.parte_visual(m)}", "auto") or "auto"
                                            for m in F.MODOS}})
        if p == "/api/musica":
            arq = F._musica_valida(q.get("nome", ""))
            return self._arquivo(arq, None, cache=True) if arq else self._enviar(404, "")
        if p == "/api/eleven/biblioteca":
            chave = cfg().s("narracao", "elevenlabs_chave")
            if not chave:
                return self._json({"vozes": [], "erro": "Cole a chave do ElevenLabs em Conexões para ver as vozes."})
            try:
                pag = max(0, min(50, int(q.get("pagina") or 0)))
                return self._json(F.biblioteca_elevenlabs(chave, q.get("q", ""), q.get("genero", ""), q.get("idade", ""),
                                                          pag))
            except F.ErroUsuario as e:
                return self._json({"vozes": [], "erro": str(e)})
            except Exception as e:  # noqa: BLE001
                return self._json({"vozes": [], "erro": f"não consegui falar com o ElevenLabs ({e})"})
        if p == "/api/bonecos/previa_video":
            with TRAVA:
                return self._json(dict(PREVIA_ANIM))
        if p in ("/api/profundidade/previa_normal.mp4", "/api/profundidade/previa_25d.mp4",
                 "/api/profundidade/previa_3d.mp4"):         # 3.4 (item 11)
            return self._arquivo(F.P_CACHE / "previa_3d" / p.rsplit("/", 1)[1], "video/mp4")
        if p == "/api/bonecos/previa.mp4":
            import fabrica_bonecos as FB
            return self._arquivo(F.P_CACHE / "previa_bonecos" / FB.ARQ_PREVIA, "video/mp4")
        if p == "/api/cenas/icones.png":
            import fabrica_cenas as FC
            destino = F.P_CACHE / "cenas_icones.png"
            F.P_CACHE.mkdir(parents=True, exist_ok=True)
            FC.folha_icones(destino, F.achar_fonte(cfg()))
            return self._arquivo(destino, "image/png")
        if p == "/api/abertura/cartelas.png":                  # 2.2: a cartela do gancho (Curiosidades)
            import fabrica_abertura as FAB
            from PIL import Image
            fonte = F.achar_fonte(cfg()) or (F.P_FONTES / "Anton-Regular.ttf")
            destaque = F.cor_rgb(cfg().s("estilo", "cor_destaque", "amarelo"))
            destino = F.P_CACHE / f"cartelas_{F.sha(str(fonte) + str(destaque) + FAB.__file__)[:10]}.png"
            if not destino.exists():                       # a fonte e a cor mudam a folha: fica guardada por elas
                F.P_CACHE.mkdir(parents=True, exist_ok=True)
                amostra = RAIZ / "interface" / "amostra_1.jpg"
                fundo = Image.open(amostra) if amostra.exists() else Image.new("RGB", (1080, 1920), (30, 20, 26))
                FAB.folha(destino, fundo, str(fonte), [("FALIU", ""), ("1,2 BILHÃO", "dinheiro"), ("SUMIU", "lua"),
                                                       ("PROIBIDO", "")], destaque=destaque)
            return self._arquivo(destino, "image/png")
        if p == "/api/programa/lousa.png":                     # 2.3: a lousa da abertura do programa
            import fabrica_programa as FP
            c = cfg()
            fonte = F.achar_fonte(c) or (F.P_FONTES / "Anton-Regular.ttf")
            destino = F.P_CACHE / "lousa_abertura.png"
            F.P_CACHE.mkdir(parents=True, exist_ok=True)
            FP.previa(destino, "E se a Lua sumisse?", F.proxima_dupla(c), str(fonte), FP.nome_programa(c))
            return self._arquivo(destino, "image/png")
        if p == "/api/programa/lousa_perto.png":               # 3.0: a lousa de perto (explicação e tela final)
            import fabrica_lousa as FLS
            c = cfg()
            fonte = F.achar_fonte(c) or (F.P_FONTES / "Anton-Regular.ttf")
            destino = F.P_CACHE / "lousa_perto.png"
            F.P_CACHE.mkdir(parents=True, exist_ok=True)
            import fabrica_programa as FP
            FLS.previa(destino, F.proxima_dupla(c), fonte, FP.nome_programa(c))
            return self._arquivo(destino, "image/png")
        if p == "/api/experimentos.png":                       # 2.2: os experimentos da bancada
            import fabrica_anim as FA
            import fabrica_experimentos as FX
            destino = F.P_CACHE / "experimentos.png"
            F.P_CACHE.mkdir(parents=True, exist_ok=True)
            fonte = F.achar_fonte(cfg())
            FX.folha(destino, lambda tam: FA.fonte(fonte, tam))
            return self._arquivo(destino, "image/png")
        if p == "/api/bonecos/previa.png":
            import fabrica_bonecos as FB
            destino = F.P_CACHE / "bonecos_previa.png"
            F.P_CACHE.mkdir(parents=True, exist_ok=True)
            FB.previa_png(cfg(), destino)
            return self._arquivo(destino, "image/png")
        if p == "/api/referencias":
            return self._json(RF.dados(str(q.get("periodo") or "sempre"),
                                       str(q.get("shorts", "1")).lower() not in ("0", "nao", "não", "false")))
        if p == "/api/presets":
            return self._json({"presets": PR.listar(cfg())})
        if p == "/api/cronograma":
            canal_q = q.get("canal") if q.get("canal") in F.CANAIS else "umbra"     # 3.3: uma grade por canal
            return self._json(CR.agenda(max(1, min(31, int(q.get("dias") or 14))), canal=canal_q))
        if p == "/api/melhoria":                        # 3.3 (item 44): o antes e depois de "Melhorar"
            with TRAVA:
                m = dict(MELHORIAS.get(Path(q.get("nome", "")).stem) or {})
            if not m:
                raise ErroAPI("essa comparação não existe mais")
            return self._json(m)
        if p == "/api/aprovacao":                       # 3.3 (item 38): os roteiros esperando a aprovação
            return self._json(lista_aprovacao())
        if p == "/api/revisao":                         # 3.3: revisão de 48 horas e vencedores
            return self._json({"pendentes": RV.pendentes(), **RV.resumo(),
                               "ia": IA.automatica(cfg()), "analises": cfg().b("postagem", "ler_analises", False)})
        return self._enviar(404, "{}")

    # ---------- POST
    def do_POST(self) -> None:  # noqa: N802
        if not self._host_ok():
            return self._enviar(403, "{}")
        u = urllib.parse.urlsplit(self.path)
        p, qs = u.path, urllib.parse.parse_qs(u.query)
        if not self._token_ok(qs):
            return self._enviar(403, "{}")
        d = self._corpo()
        ULTIMO_PING[0] = time.time()
        try:
            return self._post(p, d)
        except (F.ErroUsuario, IA.ErroIA, ErroAPI) as e:
            return self._json({"erro": str(e)}, 400)
        except Exception as e:  # noqa: BLE001
            _registrar_erro("POST " + p)
            return self._json({"erro": f"falha interna ({e})"}, 500)

    def _post(self, p: str, d: dict) -> None:
        ok = lambda **x: self._json({"ok": True, **x})  # noqa: E731
        if p == "/api/fechar":
            FECHANDO[0] = time.time()
            return ok()
        # ---------------- ideias
        if p == "/api/temas/gerar":
            n, foco, serie = int(d.get("n") or 10), str(d.get("foco") or ""), str(d.get("serie") or "")
            modo = str(d.get("modo") or "fatos")
            if not IA.automatica(cfg()):
                raise ErroAPI("Escolha uma IA automática em Conexões (ou use o modo copiar e colar).")

            def trabalho_temas(_passo: Callable[[str], None]) -> Any:
                return IA.gerar_temas(cfg(), n, foco, serie, modo)
            tarefa(f"Pensando em {n} ideias" + (f" sobre {foco}" if foco else "") + "…", "temas", trabalho_temas,
                   lambda res: (f"✦ {len(res)} ideia(s) nova(s) no topo da lista.", "ok"))
            return ok()
        if p == "/api/fila/adicionar":
            modo, prod = str(d.get("modo") or "fatos"), bool(d.get("produzir", True))
            textos = [x for x in (d.get("temas") or []) if str(x).strip()]
            if isinstance(d.get("texto"), str):
                textos += [li.strip(" -•\t") for li in d["texto"].splitlines() if li.strip(" -•\t")]
            if not textos:
                raise ErroAPI("escreva pelo menos um tema (um por linha)")
            if not IA.automatica(cfg()):
                raise ErroAPI("a fila precisa de uma IA automática: conecte o Gemini (grátis) em Conexões")
            n = FL.adicionar_temas(textos[:50], modo, prod)
            return ok(msg=f"{n} tema(s) na fila.", fila=lista_fila())
        if p == "/api/fila/auto":
            if not IA.automatica(cfg()):
                raise ErroAPI("o modo automático precisa de uma IA: conecte o Gemini (grátis) em Conexões")
            if INICIO.get("ffmpeg") is False and d.get("produzir", True):
                raise ErroAPI("falta o FFmpeg para montar os vídeos: clique em \"Instalar FFmpeg\" na barra lateral")
            n = FL.adicionar_auto(int(d.get("n") or 1), str(d.get("modo") or "fatos"), str(d.get("foco") or ""),
                                  bool(d.get("produzir", True)))
            return ok(msg=f"No automático: {n} vídeo(s) na fila. A IA escolhe o tema, escreve e produz.",
                      fila=lista_fila())
        if p == "/api/fila/remover":
            FL.remover(str(d.get("id") or ""))
            return ok(fila=lista_fila())
        if p == "/api/fila/mover":
            FL.mover(str(d.get("id") or ""), int(d.get("dir") or 1))
            return ok(fila=lista_fila())
        if p == "/api/fila/pausar":
            FL.pausar(bool(d.get("pausar")))
            return ok(fila=lista_fila())
        if p == "/api/fila/limpar":
            n = FL.limpar_concluidos()
            return ok(msg=f"{n} item(ns) tirados da fila.", fila=lista_fila())
        if p == "/api/fila/cancelar":
            return ok(cancelou=FL.cancelar_atual(), fila=lista_fila())
        if p == "/api/fila/tentar":
            FL.tentar_de_novo(str(d.get("id") or ""))
            return ok(fila=lista_fila())
        # ---------------- postar sozinho (1.9)
        if p == "/api/postar/youtube/login":
            # 3.3 (item 7): "canal" = de qual canal é a conta (Umbra = a de sempre; Minuto Periódico = a 2ª)
            url = PO.iniciar_login_youtube(str(d.get("cliente_id") or ""), str(d.get("cliente_segredo") or ""),
                                           do_canal=canal_postar(d))
            try:
                webbrowser.open(url)
            except Exception:  # noqa: BLE001
                pass
            return ok(url=url)
        if p == "/api/postar/instagram/conectar":
            res = PO.conectar_instagram(str(d.get("app_id") or ""), str(d.get("app_segredo") or ""),
                                        str(d.get("token") or ""), do_canal=canal_postar(d))
            return ok(**res, estado=PO.estado())
        if p == "/api/postar/desconectar":
            PO.desconectar(str(d.get("rede") or ""), canal_postar(d))
            return ok(estado=PO.estado())
        if p == "/api/postar/agora":
            nome, rede = str(d.get("video") or ""), str(d.get("rede") or "")
            if rede not in PO.REDES_AUTO:
                raise ErroAPI("o TikTok não deixa programas postarem público sem auditoria: use o TikTok Studio")
            try:                                  # 3.3: a conta do canal do vídeo
                canal_v = PO.canal_do_video(F.arquivo_pronto(nome[:-4] if nome.endswith(".mp4") else nome, ".mp4"))
            except Exception:  # noqa: BLE001
                canal_v = "umbra"
            if not PO.conectado(rede, None, canal_v):
                raise ErroAPI(f"conecte o {F.NOMES_REDES.get(rede, rede)} do {F.CANAIS[canal_v]['rotulo']} "
                              "em Conexões › Postar sozinho")
            quando = None
            if d.get("quando"):
                try:
                    quando = __import__("datetime").datetime.fromisoformat(str(d["quando"]))
                except ValueError:
                    raise ErroAPI("data inválida") from None

            def trabalho_post(passo: Callable[[str], None]) -> Any:
                return PO.postar(nome, rede, quando, passo=passo)

            def fim_post(res: Any) -> tuple[str, str]:
                rotulo = F.NOMES_REDES.get(rede, rede)
                if res.get("repetido"):
                    return (f"{rotulo}: esse vídeo já tinha sido enviado ({res.get('url', '')}).", "aviso")
                if res.get("publica_em"):
                    return (f"▶ {rotulo}: enviado e marcado para publicar na hora escolhida.", "ok")
                if res.get("aviso"):
                    return (f"✓ {rotulo}: publicado, mas {res['aviso']} {res.get('url', '')}", "aviso")
                return (f"✓ {rotulo}: publicado! {res.get('url', '')}", "ok")
            tarefa(f"Postando no {F.NOMES_REDES.get(rede, rede)}…", "postar", trabalho_post, fim_post)
            return ok()
        if p == "/api/postar/rodar":
            n = PO.rodar_uma_vez()
            return ok(n=n, estado=PO.estado())
        # ---------------- mais vistos (1.9)
        if p == "/api/referencias/atualizar":
            periodo, curtos, forcar = str(d.get("periodo") or "sempre"), bool(d.get("shorts", True)), bool(d.get("forcar"))

            def trabalho_ref(passo: Callable[[str], None]) -> Any:
                return RF.buscar(periodo, curtos, forcar, cfg(), passo)

            def fim_ref(res: Any) -> tuple[str, str]:
                if res["erros"]:
                    e = res["erros"][0]
                    return (f"Mais vistos: {e['erro']}", "erro" if not res["ok"] else "aviso")
                return (f"✓ Mais vistos: {res['ok']} canal(is) atualizado(s).", "ok")
            tarefa("Buscando os vídeos mais vistos…", "referencias", trabalho_ref, fim_ref)
            return ok()
        if p == "/api/referencias/canais":
            texto = str(d.get("texto") or "")
            canais = RF.ler_canais(F.Cfg(_cp_com("referencias", "canais", texto)))
            if not canais:
                raise ErroAPI("escreva pelo menos um canal (o @ do canal, o link ou o ID que começa com UC)")
            F.salvar_config({("referencias", "canais"): RF.texto_canais(canais)})
            return ok(dados=RF.dados(str(d.get("periodo") or "sempre"), bool(d.get("shorts", True))))
        if p == "/api/referencias/analisar":
            periodo, curtos, modo = str(d.get("periodo") or "sempre"), bool(d.get("shorts", True)), str(d.get("modo") or "fatos")
            if not IA.automatica(cfg()):
                raise ErroAPI("a análise precisa de uma IA automática: conecte o Gemini (grátis) em Conexões")

            def trabalho_an(passo: Callable[[str], None]) -> Any:
                return RF.analisar_com_ia(periodo, curtos, modo, cfg(), passo)
            tarefa("A IA está estudando os vídeos campeões…", "referencias", trabalho_an,
                   lambda r: (f"✦ Análise pronta: {len(r['ideias'])} ideia(s) inspiradas nos campeões.", "ok"))
            return ok()
        if p == "/api/referencias/adicionar":
            entraram = RF.adicionar_ideias([x for x in (d.get("ideias") or []) if isinstance(x, dict)], cfg())
            return ok(n=len(entraram), msg=(f"{len(entraram)} ideia(s) na aba Ideias." if entraram
                                           else "Essas ideias já estavam na aba Ideias."))
        if p == "/api/temas/conferir":
            def trabalho_conf(passo: Callable[[str], None]) -> Any:
                return IA.conferir_todas(cfg(), passo)

            def fim_conf(res: Any) -> tuple[str, str]:
                n, sem = res
                if not n:
                    return "Todas as ideias já tinham sido conferidas.", "ok"
                return (f"{n} ideia(s) conferidas na Wikipédia: {n - sem} com fonte, {sem} sem fonte "
                        "(as sem fonte podem ser inventadas: confira antes de usar).", "aviso" if sem else "ok")
            tarefa("Conferindo as ideias na Wikipédia…", "temas", trabalho_conf, fim_conf)
            return ok()
        if p == "/api/temas/importar":
            novos = IA.importar_temas_colados(str(d.get("texto") or ""), str(d.get("serie") or ""),
                                              str(d.get("modo") or ""))
            return ok(novos=len(novos))
        if p == "/api/temas/salvar":
            dados = IA.carregar_temas()
            campos = {k: str(d.get(k) or "").strip() for k in ("titulo", "serie", "gancho", "por_que")}
            if not campos["titulo"]:
                raise ErroAPI("escreva o título da ideia")
            if d.get("id"):
                alvo = IA.achar_tema(dados, str(d["id"]))
                if alvo is None:
                    raise ErroAPI("essa ideia não existe mais")
                alvo.update(campos)
                if campos["serie"] and campos["serie"] not in dados["series"]:
                    dados["series"].append(campos["serie"])
            else:
                if not IA.adicionar_temas(dados, [campos], "manual"):
                    raise ErroAPI("já existe uma ideia com esse título")
            IA.salvar_temas(dados)
            return ok()
        if p == "/api/temas/apagar":
            dados = IA.carregar_temas()
            n = IA.remover_temas(dados, set(d.get("ids") or []))
            IA.salvar_temas(dados)
            return ok(n=n)
        # ---------------- roteiros
        if p == "/api/roteiros/escrever":
            texto = escrever_roteiros(list(d.get("ids") or []), bool(d.get("refazer")), bool(d.get("gerar_videos")))
            return ok(msg=texto)
        if p == "/api/roteiros/importar":
            dados = IA.carregar_temas()
            ids = list(d.get("ids") or [])
            temas = [t for t in dados["temas"] if t["id"] in ids]
            if temas:
                salvos = IA.importar_roteiros_colados(dados, temas, str(d.get("texto") or ""))
            else:
                modo = F.modo_valido(d.get("modo"))
                import fabrica_formatos as FFMT
                fmt = FFMT.formato_valido(d.get("formato"), modo) if F.tem_elenco(modo) else ""
                mom = str(d.get("momento") or "").strip()
                t_livre = {"titulo": "", "modo": modo, "wiki": "", "serie": "", "formato": fmt, "momento": mom,
                           "elenco": "trio" if str(d.get("elenco") or "") == "trio" else ""} \
                    if (modo != F.MODO_PADRAO or mom) else None      # 3.3: o formato, o trio e o momento
                salvos = [IA.salvar_roteiro_tema(dados, t_livre, str(d.get("texto") or ""), "colado")]
            for a in IA.ULTIMA_REVISAO:
                LOG.add(f"   revisão: {a}", "fraco")
            if d.get("gerar_videos") and salvos:
                produzir([s.stem for s in salvos])
            return ok(nomes=[s.stem for s in salvos], revisao=list(IA.ULTIMA_REVISAO))
        if p == "/api/roteiros/livre":
            tema = str(d.get("tema") or "").strip()
            if not tema:
                raise ErroAPI("escreva o assunto do vídeo")
            if not IA.automatica(cfg()):
                raise ErroAPI("Escolha uma IA automática em Conexões (ou use o modo copiar e colar).")

            modo_livre = str(d.get("modo") or "fatos")
            fmt_l, mom_l, ele_l = str(d.get("formato") or ""), str(d.get("momento") or ""), str(d.get("elenco") or "")

            def trabalho_livre(_passo: Callable[[str], None]) -> Any:
                return IA.gerar_roteiro_livre(tema, cfg(), modo_livre, None, fmt_l, mom_l, ele_l)

            def fim(res: Any) -> tuple[str, str]:
                with TRAVA:
                    TAREFA["abrir"] = res.stem
                return f"✎ Roteiro \"{F.titulo_rapido(res)}\" pronto. Confira os fatos!", "ok"
            tarefa(f"Escrevendo um roteiro sobre {tema}…", "livre", trabalho_livre, fim)
            return ok()
        # ---------------- 3.3 (item 44): tema ou rascunho para a IA
        if p == "/api/pedido/base":                       # modo copiar e colar: o pedido completo
            modo_b = F.modo_valido(str(d.get("modo") or "fatos"))
            dupla_b = IA.dupla_do_pedido(modo_b, cfg(), str(d.get("elenco") or ""))    # 3.3: a dupla ou o trio
            return self._json({"texto": IA.pedido_com_base(str(d.get("tema") or ""), str(d.get("base") or ""),
                                                           modo_b, cfg(), str(d.get("acao") or "base"), dupla_b,
                                                           str(d.get("formato") or ""),
                                                           str(d.get("momento") or ""))})
        if p in ("/api/roteiros/base", "/api/roteiro/melhorar"):
            if not IA.automatica(cfg()):
                raise ErroAPI("Escolha uma IA automática em Conexões (ou use o modo copiar e colar).")
            destino_b = None
            if p == "/api/roteiro/melhorar":              # "Melhorar com IA" num roteiro salvo
                destino_b = _arq_roteiro(d.get("nome", ""))
                if not destino_b.exists():
                    raise ErroAPI("esse roteiro não existe mais")
                base_b, acao_b = F.ler_texto(destino_b), "melhorar"
                modo_b = F.modo_do_texto(base_b)
                tema_b = F.titulo_rapido(destino_b)
            else:
                base_b, acao_b = str(d.get("base") or ""), str(d.get("acao") or "base")
                modo_b, tema_b = str(d.get("modo") or "fatos"), str(d.get("tema") or "").strip()
                if acao_b == "zero" and not tema_b:
                    raise ErroAPI("escreva o tema do vídeo")
                if acao_b != "zero" and not base_b.strip():
                    raise ErroAPI("cole a base do roteiro (ideias, tópicos, um texto ou o roteiro antigo)")
            formato_b = str(d.get("formato") or "")
            momento_b, elenco_b = str(d.get("momento") or ""), str(d.get("elenco") or "")

            def trabalho_base(passo: Callable[[str], None]) -> Any:
                return IA.escrever_com_base(tema_b, base_b, cfg(), modo_b, acao_b, formato_b, passo, destino_b,
                                            momento_b, elenco_b)

            def fim_base(res: Any) -> tuple[str, str]:
                with TRAVA:
                    MELHORIAS[res["arquivo"].stem] = {k: res[k] for k in ("antes", "depois", "nota_antes",
                                                                          "nota_depois", "titulo")}
                    MELHORIAS[res["arquivo"].stem]["pendente"] = destino_b is not None
                    if destino_b is None:
                        TAREFA["abrir"] = res["arquivo"].stem
                    if acao_b == "melhorar":
                        TAREFA["comparar"] = res["arquivo"].stem
                if destino_b is not None:
                    return f"✎ Versão melhorada de \"{res['titulo']}\" pronta: compare e escolha.", "ok"
                return f"✎ Roteiro \"{res['titulo']}\" pronto. Confira os fatos!", "ok"
            rot = {"zero": "Escrevendo do zero", "base": "Escrevendo a partir da base",
                   "melhorar": "Melhorando o roteiro"}.get(acao_b, "Escrevendo")
            tarefa(f"{rot}: {tema_b or IA.titulo_da_base(base_b) or 'roteiro'}…", "base", trabalho_base, fim_base)
            return ok()
        if p == "/api/roteiro/melhoria/aplicar":
            arq = _arq_roteiro(d.get("nome", ""))
            IA.aplicar_melhoria(arq)
            with TRAVA:
                MELHORIAS.pop(arq.stem, None)
            return ok(msg="Pronto: o roteiro agora é a versão melhorada (a anterior ficou em roteiros\\_versoes).")
        if p == "/api/roteiro/melhoria/descartar":
            arq = _arq_roteiro(d.get("nome", ""))
            (F.P_CACHE / "melhorias" / arq.name).unlink(missing_ok=True)
            with TRAVA:
                MELHORIAS.pop(arq.stem, None)
            return ok(msg="Ficou a versão de antes.")
        if p == "/api/roteiro/salvar":
            arq = _arq_roteiro(d.get("nome", ""))
            texto = F.normalizar_linhas(str(d.get("texto") or ""))
            if d.get("versao") and arq.exists():          # 3.3 (item 44): a versão anterior fica guardada
                versoes = F.P_ROTEIROS / "_versoes"
                versoes.mkdir(parents=True, exist_ok=True)
                (versoes / f"{arq.stem}_{time.strftime('%Y%m%d_%H%M%S')}.txt").write_text(F.ler_texto(arq),
                                                                                         encoding="utf-8")
            arq.write_text(texto if texto.endswith("\n") else texto + "\n", encoding="utf-8")
            return ok(est=estimativa(texto, arq.stem), status=_status_roteiro(arq))
        if p == "/api/roteiro/estimar":
            return ok(est=estimativa(str(d.get("texto") or ""), str(d.get("nome") or "")))
        if p == "/api/roteiro/audio":                   # 3.10: a narração gravada (ElevenLabs, CapCut, sua voz)
            arq = _arq_roteiro(d.get("nome", ""))
            if not arq.exists():
                raise ErroAPI("salve o roteiro antes de mandar o áudio")
            ext = "." + str(d.get("ext") or "mp3").lower().lstrip(".")
            if ext not in F.EXT_AUD:
                raise ErroAPI("use um áudio MP3, WAV, M4A, OGG, FLAC, AAC ou OPUS")
            bruto = base64.b64decode(re.sub(r"^data:[^,]*,", "", str(d.get("dados") or "")), validate=False)
            if not bruto:
                raise ErroAPI("o áudio veio vazio")
            if len(bruto) > 200 * 1024 * 1024:
                raise ErroAPI("áudio grande demais (máximo 200 MB)")
            for velho in F.EXT_AUD:                       # só uma gravação por roteiro
                for alvo in (arq.with_suffix(velho), arq.with_suffix(velho.upper())):
                    if alvo.exists():
                        alvo.unlink()
            (arq.with_suffix(ext)).write_bytes(bruto)
            return ok(audio=arq.with_suffix(ext).name,
                      msg="Áudio guardado: este roteiro vai usar a sua narração (o tempo das legendas vem do áudio).")
        if p == "/api/roteiro/audio/remover":
            arq = _arq_roteiro(d.get("nome", ""))
            for velho in F.EXT_AUD:
                for alvo in (arq.with_suffix(velho), arq.with_suffix(velho.upper())):
                    if alvo.exists():
                        alvo.unlink()
            return ok(msg="Pronto: o roteiro volta a usar a voz dos Ajustes.")
        if p == "/api/pastas/tipo/definir":             # 3.10: escolher (ou voltar ao padrão) a pasta de um tipo
            modo, tipo = F.modo_valido(str(d.get("modo") or "")), str(d.get("tipo") or "")
            if tipo not in ("videos", "thumbs", "textos"):
                raise ErroAPI("tipo de pasta inválido")
            with TRAVA:
                if PROD["ativa"]:
                    raise ErroAPI("Espere a produção terminar para trocar a pasta.")
            caminho = str(d.get("caminho") or "").strip()
            if caminho:
                alvo = Path(caminho)
                if not alvo.is_absolute():
                    raise ErroAPI("escolha uma pasta do computador")
                alvo.mkdir(parents=True, exist_ok=True)
            F.salvar_config({("pastas", f"{modo}_{tipo}"): caminho})
            F.carregar_cfg()
            return ok(msg=f"Os próximos arquivos vão para: {caminho}" if caminho else "Voltou para a pasta padrão.")
        if p == "/api/roteiro/novo":
            nome = str(d.get("nome") or "").strip()
            if not nome:
                raise ErroAPI("dê um nome ao roteiro")
            return ok(nome=F.novo_roteiro(nome, str(d.get("modo") or "")).stem)
        if p == "/api/roteiro/excluir":
            arq = _arq_roteiro(d.get("nome", ""))
            F.excluir_roteiro(arq)
            return ok()
        if p == "/api/roteiro/revisar":
            texto, avisos = F.revisar_roteiro(str(d.get("texto") or ""))
            return ok(texto=texto, avisos=avisos)
        # ---------------- produção
        if p == "/api/produzir":
            nomes = [x.stem for x in F.pendentes()] if d.get("pendentes") else list(d.get("nomes") or [])
            esperando: list[str] = []
            texto = produzir(nomes, aprovar=bool(d.get("aprovar")), esperando=esperando)
            return ok(msg=texto, aprovar=esperando)
        # ---------------- 3.3 (item 38): aprovar roteiro antes de renderizar
        if p == "/api/aprovacao/aprovar":
            arq = _arq_roteiro(d.get("nome", ""))
            if not arq.exists():
                raise ErroAPI("esse roteiro não existe mais")
            texto = d.get("texto")
            FAP.aprovar(arq, str(texto) if isinstance(texto, str) else None, ciente=bool(d.get("ciente")))
            msg_prod = produzir([arq.stem], aprovar=True) if d.get("produzir", True) else "Aprovado."
            return ok(msg=msg_prod, **lista_aprovacao())
        if p == "/api/aprovacao/descartar":
            arq = _arq_roteiro(d.get("nome", ""))
            if arq.exists():
                FAP.descartar(arq)
            FL.depois_da_aprovacao(arq.stem, False)
            return ok(msg="Roteiro descartado (ficou na lixeira, _cache\\lixeira).", **lista_aprovacao())
        if p == "/api/aprovacao/reescrever":
            arq = _arq_roteiro(d.get("nome", ""))
            if not IA.automatica(cfg()):
                raise ErroAPI("reescrever com outra história precisa de uma IA automática (Conexões)")

            def trabalho_re(passo: Callable[[str], None]) -> Any:
                return IA.reescrever_outra_historia(arq, FAP.checar(arq, cfg()), cfg(), passo)

            def fim_re(res: Any) -> tuple[str, str]:
                return f"♻ Roteiro reescrito com outra história: \"{F.titulo_rapido(res)}\". Confira e aprove.", "ok"
            tarefa("Reescrevendo com outra história…", "reescrever", trabalho_re, fim_re)
            return ok()
        if p == "/api/cancelar":
            with TRAVA:
                PROD["proximos"] = []
            F.cancelar()
            return ok()
        # ---------------- vídeos prontos
        if p == "/api/prontos/postado":
            v = _video(d.get("nome", ""))
            F.marcar_postado(v.name, bool(d.get("valor")))
            if not d.get("valor"):
                CR.esquecer_video(v.stem)
            return ok(postado=F.esta_postado(v.name))
        if p == "/api/prontos/abrir":
            v = _video(d.get("nome", ""))
            oque = d.get("oque", "video")
            alvo = {"video": v, "descricao": F.arquivo_pronto(v.stem, "_descricao.txt"),
                    "creditos": F.arquivo_pronto(v.stem, "_creditos.txt"), "capa": F.arquivo_pronto(v.stem, "_capa.jpg"),
                    "pacote": F.arquivo_pronto(v.stem, "_pacote.txt")}              # 3.3: o pacote de postagem
            if oque == "pasta":
                mostrar_na_pasta(v)
            elif oque in alvo and alvo[oque].exists():
                abrir_no_sistema(alvo[oque])
            else:
                raise ErroAPI("arquivo não encontrado")
            return ok()
        if p == "/api/prontos/refazer_descricao":
            v = _video(d.get("nome", ""))
            IA.refazer_descricao(v, cfg())
            return ok(descricao=F.descricoes_do_video(v))
        if p == "/api/previa/cena":
            try:
                return self._json(PV.montar(d.get("valores") or {}))
            except F.Cancelado:
                raise ErroAPI("a prévia foi interrompida; tente de novo")
        if p == "/api/previa/fotos":
            if not PV.trocar_fotos():
                raise ErroAPI("ainda não há fotos suficientes no cache (produza um vídeo primeiro)")
            return ok()
        if p == "/api/thumb/salvar":
            v = _video(d.get("nome", ""))
            destino = TH.salvar(v.stem, d.get("op") or {})
            return ok(arquivo=destino.name, formato=TH.normalizar(d.get("op") or {})["formato"])
        if p == "/api/thumb/sugerir":
            v = _video(d.get("nome", ""))
            meta = TH.meta_do_video(v.stem)
            c = cfg()
            if IA.automatica(c):
                try:
                    lista = TH.sugestoes_ia(meta, c)
                    if lista:
                        return ok(sugestoes=lista, ia=True)
                except IA.ErroIA as e:
                    return ok(sugestoes=TH.sugestoes_automaticas(meta), ia=False, aviso=str(e))
            return ok(sugestoes=TH.sugestoes_automaticas(meta), ia=False,
                      aviso="" if IA.automatica(c) else "Sem IA automática (Ajustes > IA): sugestões feitas pelo título.")
        if p == "/api/thumb/enviar":
            v = _video(d.get("nome", ""))
            fid = TH.guardar_upload(v.stem, str(d.get("dados") or ""))
            return ok(id=fid, fundos=TH.fundos(v.stem, v))
        if p == "/api/thumb/mostrar":
            v = _video(d.get("nome", ""))
            alvo = F.arquivo_pronto(v.stem, TH.SUFIXO.get(d.get("formato", "vertical"), "_capa.jpg"))
            mostrar_na_pasta(alvo if alvo.exists() else v)
            return ok()
        if p == "/api/prontos/abrir_pasta":
            qual, modo = str(d.get("qual") or ""), str(d.get("modo") or "")
            if qual in F.SUBPASTAS_PRONTOS:
                alvo = F.pasta_pronto(qual, None, modo or None)
            else:
                alvo = F.pasta_modo(modo) if modo else F.P_PRONTOS
            alvo.mkdir(parents=True, exist_ok=True)
            abrir_no_sistema(alvo)
            return ok()
        if p == "/api/pasta/escolher":
            with TRAVA:
                if PROD["ativa"]:
                    raise ErroAPI("Espere a produção terminar para trocar a pasta dos vídeos.")
            inicial = F.P_PRONTOS if F.P_PRONTOS.exists() else Path.home()
            return ok(caminho=escolher_pasta(inicial), n=F.contar_prontos(F.P_PRONTOS))
        if p == "/api/pasta/definir":
            with TRAVA:
                if PROD["ativa"]:
                    raise ErroAPI("Espere a produção terminar para trocar a pasta dos vídeos.")
            antiga = F.P_PRONTOS
            alvo = F.P_PRONTOS_PADRAO if not d.get("caminho") else Path(str(d["caminho"]))
            alvo.mkdir(parents=True, exist_ok=True)
            valor = "" if alvo == F.P_PRONTOS_PADRAO else str(alvo)
            F.salvar_config({("video", "pasta_saida"): valor})
            F.carregar_cfg()
            msg_ = f"Os próximos vídeos vão para: {alvo}"
            if d.get("mover"):
                try:
                    mesmo = alvo.resolve() == antiga.resolve()
                except OSError:
                    mesmo = False
                if not mesmo:
                    movidos, pulados = F.mover_prontos(antiga, alvo)
                    extra = f" ({pulados} já existiam lá e ficaram onde estavam)" if pulados else ""
                    msg_ = f"{movidos} vídeo(s) levado(s) para a pasta nova{extra}. " + msg_
            return ok(msg=msg_, pasta=str(F.P_PRONTOS), padrao=F.P_PRONTOS == F.P_PRONTOS_PADRAO)
        # ---------------- voz
        if p == "/api/voz/favorita":
            ref = str(d.get("ref") or "").strip()
            if not (ref.startswith("eleven:") and len(ref) > 7 or F._RE_VOZ_EDGE.match(ref)):
                raise ErroAPI("voz inválida")
            with TRAVA:
                lista = F.favoritas(cfg())
                if d.get("valor") and ref not in lista:
                    lista.append(ref)
                if not d.get("valor"):
                    lista = [x for x in lista if x != ref]
                F.salvar_config({("narracao", "favoritas"): ", ".join(lista)})
            c = cfg()
            pool, origem = F.pool_aleatorio(c)
            return ok(favoritas=F.favoritas(c), sorteio={"n": len(pool), "origem": origem,
                                                        "nomes": [F.nome_voz(x) for x in pool][:30]})
        if p == "/api/voz/amostra":
            frase = str(d.get("frase") or "").strip() or \
                "Em 1999, a loja mais famosa de São Paulo apagou as luzes. E ninguém explicou por quê."
            if d.get("motor") == "elevenlabs":
                arq = F.amostra_elevenlabs(frase, cfg())
            else:
                arq = F.amostra_voz(str(d.get("voz") or "pt-BR-AntonioNeural"), str(d.get("velocidade") or "+0%"),
                                    str(d.get("tom") or "+0Hz"), frase)
            return ok(url=f"/api/arquivo?tipo=amostra&nome={urllib.parse.quote(arq.name)}&t={TOKEN}")
        if p == "/api/whisper/instalar":
            def trabalho_whisper(passo: Callable[[str], None]) -> Any:
                passo("Instalando o Whisper (uns minutos)…")
                F.instalar_whisper()
            tarefa("Instalando o Whisper…", "whisper", trabalho_whisper,
                   lambda _r: ("Whisper instalado: suas narrações gravadas ganham legenda sincronizada.", "ok"))
            return ok()
        # ---------------- presets de edição
        if p == "/api/presets/salvar":
            PR.salvar(str(d.get("nome") or ""), bool(d.get("voz")), cfg(), bool(d.get("substituir")))
            return ok(presets=PR.listar(cfg()))
        if p == "/api/presets/aplicar":
            r = PR.aplicar(str(d.get("nome") or ""))
            return ok(nome=r["nome"], antes=r["antes"], config=valores_config(), presets=PR.listar(cfg()))
        if p == "/api/presets/atualizar":
            PR.atualizar(str(d.get("nome") or ""), cfg())
            return ok(presets=PR.listar(cfg()))
        if p == "/api/presets/renomear":
            novo = PR.renomear(str(d.get("nome") or ""), str(d.get("novo") or ""))
            return ok(nome=novo, presets=PR.listar(cfg()))
        if p == "/api/presets/apagar":
            PR.apagar(str(d.get("nome") or ""))
            return ok(presets=PR.listar(cfg()))
        # ---------------- cronograma
        canal_cr = str(d.get("canal") or "umbra") if p.startswith("/api/cronograma/") else "umbra"
        if canal_cr not in F.CANAIS:
            canal_cr = "umbra"
        if p == "/api/cronograma/horarios":
            antes = d.get("antes")
            CR.salvar_horarios(list(d.get("horarios") or []), d.get("lembrete"),
                               int(antes) if isinstance(antes, (int, float, str)) and str(antes).isdigit() else None,
                               canal=canal_cr)
            return ok(agenda=CR.agenda(canal=canal_cr))
        if p == "/api/cronograma/modelo":
            CR.aplicar_modelo(str(d.get("qual") or ""), canal_cr)
            return ok(agenda=CR.agenda(canal=canal_cr))
        if p == "/api/cronograma/marcar":
            CR.marcar(str(d.get("chave") or ""), list(d.get("redes") or []), str(d.get("video") or ""),
                      bool(d.get("feito", True)))
            return ok(agenda=CR.agenda(canal=canal_cr))
        if p == "/api/cronograma/pular":
            CR.pular(str(d.get("chave") or ""), list(d.get("redes") or []), bool(d.get("pular", True)))
            return ok(agenda=CR.agenda(canal=canal_cr))
        if p == "/api/cronograma/ordem":
            CR.definir_ordem([str(x) for x in d.get("nomes") or []], canal_cr)
            return ok(agenda=CR.agenda(canal=canal_cr))
        if p == "/api/cronograma/fora":
            CR.tirar_da_fila(str(d.get("nome") or ""), bool(d.get("tirar", True)))
            return ok(agenda=CR.agenda(canal=canal_cr))
        if p == "/api/cronograma/teste":            # 3.3 (item 37): teste de horários
            acao = str(d.get("acao") or "")
            if acao == "iniciar":
                CR.iniciar_teste(canal_cr, str(d.get("hid") or ""), str(d.get("hora") or ""))
            else:
                CR.parar_teste(canal_cr, str(d.get("manter") or ""))
            return ok(agenda=CR.agenda(canal=canal_cr))
        if p == "/api/cronograma/pico":
            CR.definir_pico(canal_cr, str(d.get("hora") or ""))
            return ok(agenda=CR.agenda(canal=canal_cr))
        if p == "/api/cronograma/inicio":           # 3.7: o dia em que a grade começa a postar
            CR.definir_inicio(canal_cr, str(d.get("data") or ""))
            return ok(agenda=CR.agenda(canal=canal_cr))
        # ---------------- 3.3: revisão de 48 horas e vencedores (itens 32 e 33)
        if p == "/api/revisao/salvar":
            res = RV.registrar(str(d.get("nome") or ""), d.get("continuaram"), d.get("media"), d.get("queda"),
                               d.get("views"))
            return ok(resultado=res, **RV.resumo(), pendentes=RV.pendentes())
        if p == "/api/revisao/youtube":
            try:
                return ok(numeros=RV.numeros_do_youtube(str(d.get("nome") or "")))
            except PO.ErroPostagem as e:
                raise ErroAPI(str(e))
        if p == "/api/revisao/variacoes":
            nome = str(d.get("nome") or "")
            if not IA.automatica(cfg()):              # sem IA automática: o pedido para copiar e colar
                return ok(pedido=RV.prompt_variacoes(nome))

            def trabalho_var(passo: Callable[[str], None]) -> Any:
                passo("Pedindo 5 variações do vencedor à IA…")
                return RV.gerar_variacoes(nome, cfg())
            tarefa("Gerando 5 variações do vencedor…", "temas", trabalho_var,
                   lambda res: (f"{len(res)} variação(ões) no banco de ideias (o 2º horário do dia puxa primeiro "
                                "estas).", "ok"))
            return ok()
        if p == "/api/revisao/variacoes/colar":
            entraram = RV.guardar_variacoes(str(d.get("nome") or ""), str(d.get("texto") or ""))
            if not entraram:
                raise ErroAPI("não achei temas novos no texto colado (ou eram repetidos)")
            return ok(n=len(entraram))
        if p == "/api/cronograma/ics":
            destino = CR.exportar_ics("agenda" if d.get("tipo") == "agenda" else "semanal")
            try:
                mostrar_na_pasta(destino)
            except Exception:  # noqa: BLE001
                pass
            return ok(arquivo=destino.name, pasta=str(destino.parent))
        # ---------------- ajustes e contas
        if p == "/api/config/salvar":
            salvar_valores(d.get("valores") or {})
            return ok(config=valores_config())
        if p == "/api/ajustes/parte/limpar":           # 2.1: vídeos animados voltam ao visual do preset da parte
            F.limpar_secao(F.secao_da_parte(str(d.get("modo") or "hipoteticos")))
            return ok(config=valores_config())
        if p == "/api/eleven/adicionar":
            chave = cfg().s("narracao", "elevenlabs_chave")
            if not chave:
                raise ErroAPI("cole a chave do ElevenLabs em Conexões primeiro")
            if d.get("na_conta"):
                return ok(id=str(d.get("id") or ""), nome=str(d.get("nome") or ""))
            r = F.adicionar_voz_biblioteca(chave, str(d.get("dono") or ""), str(d.get("id") or ""), str(d.get("nome") or ""))
            return ok(id=r["id"], nome=r["nome"])
        if p == "/api/bonecos/previa_video":
            modo_p = F.modo_valido(d.get("modo"))                 # 3.5: também a prévia das Histórias
            iniciar_previa_anim(str(d.get("dupla") or "")[:4],
                                modo_p if modo_p in ("ciencia", "historias") else "hipoteticos")
            return ok()
        if p == "/api/elenco/testar":                       # 2.2: confere a voz de cada personagem
            return ok(vozes=testar_vozes_elenco())
        if p == "/api/chave/testar":
            servico = str(d.get("servico") or "")
            if servico not in SERVICOS:
                raise ErroAPI("serviço desconhecido")
            chave = str(d.get("chave") or "").strip()
            if not chave:
                sec, ch = SERVICOS[servico]
                chave = cfg().s(sec, ch)
            certo, texto = testar_chave(servico, chave, {"url": d.get("url"), "conta": d.get("extra")})
            if certo and d.get("salvar") and (str(d.get("chave") or "").strip() or d.get("extra")):
                sec, ch = SERVICOS[servico]
                mud = {(sec, ch): chave}
                if servico in EXTRAS_SERVICO and str(d.get("extra") or "").strip():
                    mud[EXTRAS_SERVICO[servico]] = str(d["extra"]).strip()
                if servico == "openai" and d.get("url"):
                    mud[("ia", "openai_url")] = str(d["url"]).strip()
                if servico in ("gemini", "claude", "openai") and d.get("usar_como_ia"):
                    mud[("ia", "provedor")] = servico
                F.salvar_config(mud)
                try:
                    FL.tentar_ja()             # 3.4: chave nova = a fila tenta a IA de novo agora
                except Exception:  # noqa: BLE001
                    pass
            return self._json({"ok": certo, "msg": texto, "chaves": estado_chaves()})
        if p == "/api/chave/apagar":
            servico = str(d.get("servico") or "")
            if servico not in SERVICOS:
                raise ErroAPI("serviço desconhecido")
            sec, ch = SERVICOS[servico]
            mud = {(sec, ch): ""}
            if servico in EXTRAS_SERVICO:
                mud[EXTRAS_SERVICO[servico]] = ""
            if servico in ("gemini", "claude", "openai") and IA.provedor(cfg()) == servico:
                mud[("ia", "provedor")] = "manual"
            F.salvar_config(mud)
            return ok(chaves=estado_chaves())
        if p == "/api/ia/testar":
            return ok(msg=IA.testar(cfg()))
        if p == "/api/abrir/site":
            url = str(d.get("url") or "")
            if not re.match(r"^https://[\w.-]+(/[\w\-./?=&%#+:~,!'()*]*)?$", url):     # 3.3: aceita a busca do YouTube
                raise ErroAPI("endereço inválido")
            webbrowser.open(url)
            return ok()
        if p == "/api/abrir/arquivo":
            qual = str(d.get("qual") or "")
            alvos = {"prompt": BASE / "PROMPT_PARA_IA.txt", "modelos": IA.ARQ_MODELOS, "config": F.CONFIG_ARQ,
                     "leiame": BASE / "LEIA-ME.txt", "pasta": BASE, "erros": F.P_CACHE / "erros.log",
                     "musicas": F.P_MUSICAS, "fontes": F.P_FONTES, "midias": F.P_MIDIAS, "roteiros": F.P_ROTEIROS}
            alvo = alvos.get(qual)
            if alvo is None:
                raise ErroAPI("arquivo desconhecido")
            if qual == "modelos" and not alvo.exists():
                IA.carregar_modelos()
            if qual == "prompt" and not alvo.exists():
                alvo.write_text(F.PROMPT_PADRAO, encoding="utf-8")
            if not alvo.exists():
                raise ErroAPI("esse arquivo ainda não existe")
            abrir_no_sistema(alvo)
            return ok()
        if p == "/api/ffmpeg/instalar":
            if INICIO["ffmpeg"]:
                return ok(msg=f"O FFmpeg já está instalado: {F.FFMPEG}")

            def trabalho_ffmpeg(passo: Callable[[str], None]) -> Any:
                passo("Instalando o FFmpeg pelo winget (1 ou 2 minutos)…")
                certo = F.instalar_ffmpeg()
                INICIO["ffmpeg"] = bool(certo)
                if not certo:
                    raise F.ErroUsuario("não deu para instalar o FFmpeg. Veja o LEIA-ME (instalação manual).")
            tarefa("Instalando o FFmpeg…", "ffmpeg", trabalho_ffmpeg,
                   lambda _r: ("FFmpeg instalado! Já dá para gerar vídeos.", "ok"))
            return ok()
        if p == "/api/componentes/atualizar":
            def trabalho_comp(passo: Callable[[str], None]) -> Any:
                passo("Atualizando o edge-tts e a Pillow…")
                F._pip(["edge-tts", "pillow"])
            tarefa("Atualizando componentes…", "componentes", trabalho_comp,
                   lambda _r: ("Componentes atualizados. Feche e abra a Fábrica para usar a versão nova.", "ok"))
            return ok()
        if p == "/api/postar/aprovar":             # 3.4 (item 14): Vídeos de hoje
            n = PO.aprovar_para_postar([str(x) for x in (d.get("nomes") or [])][:200], bool(d.get("aprovado", True)))
            return ok(n=n)
        if p == "/api/postar/hoje":
            return ok(lista=PO.esperando_aprovacao(int(d.get("horas") or 24)))
        if p == "/api/atualizar/verificar":        # 3.4.1: procurar versão nova agora
            import fabrica_atualizar as ATU
            ATU.verificar()
            r = {k: v for k, v in ATU.resumo().items() if k != "erro"}
            if ATU.ESTADO["erro"]:
                return ok(msg="Não consegui ver a última versão agora (sem internet ou o GitHub fora do ar).", **r)
            if not r["nova"]:
                return ok(msg=f"Você já está na versão mais nova ({F.VERSAO}).", **r)
            return ok(msg=f"Saiu a versão {r['versao']}!", **r)
        if p == "/api/atualizar/reabrir":          # 3.8.3: a versão nova já está na pasta: fecha e abre de novo
            import fabrica_atualizar as ATU
            with TRAVA:
                ocupada = bool(PROD.get("ativa"))
            if ocupada:
                return ok(msg="Espere o vídeo que está sendo feito terminar e clique de novo.")
            return ok(msg=ATU.reabrir())
        if p == "/api/atualizar/agora":
            import fabrica_atualizar as ATU

            def rodar() -> None:
                try:
                    LOG.add("🚀 " + ATU.atualizar(PONTE[0]), "ok")
                except Exception as e:  # noqa: BLE001
                    avisar(f"Não consegui atualizar: {e}", "erro")
            threading.Thread(target=rodar, name="atualizando", daemon=True).start()
            return ok(msg="Atualizando…")
        if p == "/api/nuvem/estado":               # 3.4 (item 13): a conta do Google
            import fabrica_nuvem as NV
            return ok(**NV.estado())
        if p == "/api/nuvem/entrar":
            import fabrica_nuvem as NV
            url = NV.iniciar_login(str(d.get("id") or ""), str(d.get("segredo") or ""))
            webbrowser.open(url)
            return ok(url=url)
        if p == "/api/nuvem/sincronizar":
            import fabrica_nuvem as NV
            r = NV.sincronizar()
            return ok(msg=NV.ESTADO["msg"] or "Tudo igual nos dois lados.", **r)
        if p == "/api/nuvem/sair":
            import fabrica_nuvem as NV
            NV.desconectar()
            return ok()
        if p == "/api/profundidade/previa":        # 3.4 (item 11): a prévia dos estilos 3D e 2,5D
            previa_profundidade()
            return ok()
        if p == "/api/madrugada/agora":            # 3.4 (item 14): o turno da madrugada agora
            n = rodar_madrugada()
            return ok(msg=f"Turno da madrugada: {n} vídeo(s) na fila." if n else
                      "Nenhuma parte com vídeos no turno (ajuste as quantidades).")
        if p == "/api/madrugada/agendar":
            return ok(msg=agendar_madrugada_windows(bool(d.get("ligar", True))))
        if p == "/api/prontos/limpar_extras":      # 3.4 (itens 3, 4 e 8)
            n = F.limpar_extras_prontos(cfg())
            return ok(msg=f"{n} arquivo(s) extra(s) foram para a lixeira da Fábrica." if n
                      else "Nenhum arquivo extra para mover.")
        if p == "/api/atalho":
            return ok(msg=criar_atalho())
        return self._enviar(404, "{}")


# ======================================================================
#  Janela
# ======================================================================
def _instancia_viva() -> dict | None:
    try:
        info = json.loads(ARQ_INSTANCIA.read_text(encoding="utf-8"))
        with urllib.request.urlopen(f"http://127.0.0.1:{info['porta']}/api/ping?inst=1", timeout=2) as r:
            if json.loads(r.read().decode()).get("app") == "fabrica-dark":
                return info
    except Exception:  # noqa: BLE001
        return None
    return None


def achar_edge() -> str | None:
    if not F.IS_WIN:
        for nome in ("microsoft-edge", "google-chrome", "chromium", "chromium-browser"):
            caminho = __import__("shutil").which(nome)
            if caminho:
                return caminho
        return None
    cands = [os.path.expandvars(r"%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe"),
             os.path.expandvars(r"%ProgramFiles%\Microsoft\Edge\Application\msedge.exe"),
             os.path.expandvars(r"%LocalAppData%\Microsoft\Edge\Application\msedge.exe")]
    return next((c for c in cands if os.path.exists(c)), None)


def abrir_janela_edge(url: str) -> bool:
    exe = achar_edge()
    if not exe:
        return False
    try:
        subprocess.Popen([exe, f"--app={url}", "--start-maximized", "--no-first-run", "--no-default-browser-check",
                          f"--user-data-dir={F.P_CACHE / 'janela'}", "--disable-features=Translate",
                          "--disable-background-timer-throttling", "--disable-renderer-backgrounding"],
                         creationflags=F.SP.get("creationflags", 0))
        return True
    except Exception:  # noqa: BLE001
        return False


def abrir_janela_webview(url: str) -> bool:
    """Janela própria (pywebview + WebView2), se o pywebview estiver instalado. Bloqueia até fechar."""
    try:
        import webview  # type: ignore
    except Exception:  # noqa: BLE001
        return False
    try:
        webview.create_window("Fábrica Dark", url, width=1360, height=880, min_size=(1040, 680),
                              background_color="#08080F")
        icone = RAIZ / "fabrica.ico"
        try:
            webview.start(private_mode=False, storage_path=str(F.P_CACHE / "janela_webview"),
                          icon=str(icone) if icone.exists() else None)
        except TypeError:
            webview.start()
        return True
    except Exception:  # noqa: BLE001
        return False


def guarda_fechamento() -> None:
    """Fecha o programa quando a janela some (e nada estiver sendo produzido)."""
    while True:
        time.sleep(2)
        agora = time.time()
        with TRAVA:
            ocupado = PROD["ativa"] or TAREFA["ativa"]
        if ocupado:
            continue
        if FECHANDO[0] and agora - FECHANDO[0] > 6 and ULTIMO_PING[0] < FECHANDO[0] + 0.5:
            os._exit(0)
        if agora - ULTIMO_PING[0] > 150:       # janela minimizada: o Edge só "acorda" a página 1 vez por minuto
            os._exit(0)


def interface_classica() -> None:
    import runpy
    runpy.run_path(str(RAIZ / "fabrica_classica.pyw"), run_name="__main__")


def ligar_servicos(srv: Servidor) -> None:
    """O que liga junto com a tela, no PC e no celular: o servidor, as verificações, a fila, a produção que ficou
    no meio, a postagem automática e (3.4) a sincronização com a conta do Google."""
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    threading.Thread(target=verificacoes_iniciais, daemon=True).start()
    try:
        if FL.resumo()["pendentes"]:
            FL.iniciar()                       # a fila continua de onde parou
    except Exception:  # noqa: BLE001
        pass
    try:                                       # 3.4: e a produção também (o que estava no meio quando fechou)
        retomar = preparar_retomada()
        if retomar:
            threading.Thread(target=_retomar_producao, args=(retomar,), daemon=True).start()
    except Exception:  # noqa: BLE001
        pass
    try:
        PO.iniciar()                           # posta sozinho nos horários do Cronograma (se ligado)
    except Exception:  # noqa: BLE001
        pass
    try:                                       # 3.4.1: o aviso de versão nova (igual aos outros programas)
        import fabrica_atualizar as ATU
        ATU.AVISAR.append(lambda titulo, texto: avisar(f"🚀 {titulo}. {texto}", "info"))
        if PONTE[0] is not None:
            ATU.AVISAR.append(lambda titulo, texto: PONTE[0].avisar_atualizacao(
                titulo, texto, ATU.ESTADO["url_apk"] or ATU.ESTADO["pagina"]))
        ATU.iniciar()
    except Exception as e:  # noqa: BLE001
        F.registrar_falha("aviso de versão nova", e)
    threading.Thread(target=_laco_madrugada, name="madrugada", daemon=True).start()     # 3.4 (item 14)
    if "--madrugada" in sys.argv:              # aberta pelo Agendador do Windows: o turno começa já
        threading.Thread(target=lambda: (time.sleep(30), rodar_madrugada()), daemon=True).start()
    try:
        import fabrica_nuvem as NV             # 3.4 (item 13): roteiros, ideias e vídeos iguais no PC e no celular
        NV.iniciar()
    except Exception as e:  # noqa: BLE001
        F.registrar_falha("sincronização", e)


def previa_profundidade() -> None:
    """3 s de uma cena de exemplo (a amostra da interface) em Normal, 2,5D e 3D, para a aba 3D e 2,5D."""
    pasta = F.P_CACHE / "previa_3d"
    pasta.mkdir(parents=True, exist_ok=True)
    F.garantir_ffmpeg()
    c = cfg()
    base = pasta / "previa_normal.mp4"
    amostra = RAIZ / "interface" / "amostra_1.jpg"
    F.rodar([F.FFMPEG, "-y", "-loop", "1", "-i", amostra, "-vf",
             f"scale={F.W}:{F.H}:force_original_aspect_ratio=increase,crop={F.W}:{F.H},"
             f"zoompan=z='1+0.0008*on':d=90:s={F.W}x{F.H}:fps=30,format=yuv420p",
             "-frames:v", "90", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-an", base])
    for est in ("25d", "3d"):
        alvo = pasta / f"previa_{est}.mp4"
        shutil.copy2(base, alvo)
        F.aplicar_profundidade(alvo, est, c, pasta)


# ---------------------------------------------------------------- 3.4 (item 14): o turno da madrugada
TAREFA_WINDOWS = "Fabrica Dark - turno da madrugada"


def _hora_madrugada(c: F.Cfg) -> tuple[int, int]:
    m = re.match(r"^\s*(\d{1,2})\s*[:hH]?\s*(\d{2})?", c.s("madrugada", "hora", "03:00") or "03:00")
    return (int(m.group(1)) % 24, int(m.group(2) or 0)) if m else (3, 0)


def rodar_madrugada() -> int:
    """Põe na fila as ideias novas de cada parte (a IA escolhe o tema, escreve o roteiro e o vídeo sai sozinho). De
    manhã os vídeos estão prontos, esperando a sua aprovação para postar (Cronograma › Vídeos de hoje)."""
    c = cfg()
    total = 0
    for m in F.MODOS:
        n = max(0, min(10, c.i("madrugada", m, 0)))
        if n:
            total += FL.adicionar_auto(n, m, produzir=True)
    try:
        (F.P_CACHE / "madrugada.txt").write_text(time.strftime("%Y-%m-%d"), encoding="utf-8")
    except OSError:
        pass
    if total:
        LOG.add(f"🌙 Turno da madrugada: {total} vídeo(s) na fila (tema, roteiro e vídeo, sozinhos).", "info")
    return total


def _laco_madrugada() -> None:
    while True:
        time.sleep(60)
        try:
            c = cfg()
            if not c.b("madrugada", "ligado", False):
                continue
            h, mi = _hora_madrugada(c)
            agora = time.localtime()
            inicio = time.mktime((agora.tm_year, agora.tm_mon, agora.tm_mday, h, mi, 0, 0, 0, -1))
            if not (inicio <= time.time() < inicio + 8 * 3600):     # o turno vale das HH:MM até 8 horas depois
                continue
            marca = F.P_CACHE / "madrugada.txt"
            if marca.exists() and marca.read_text(encoding="utf-8").strip() == time.strftime("%Y-%m-%d"):
                continue
            rodar_madrugada()
        except Exception as e:  # noqa: BLE001
            F.registrar_falha("turno da madrugada", e)


def agendar_madrugada_windows(ligar: bool) -> str:
    """Cria (ou tira) a tarefa do Agendador do Windows que abre a Fábrica sozinha, sem janela, 5 minutos antes do
    turno. O PC precisa estar ligado (não em suspensão) nesse horário."""
    if not F.IS_WIN:
        raise F.ErroUsuario("Isso é só no Windows. No celular, deixe o app da Fábrica aberto em segundo plano.")
    if not ligar:
        r = subprocess.run(["schtasks", "/Delete", "/TN", TAREFA_WINDOWS, "/F"], capture_output=True, text=True,
                           **F.SP)
        return "Tirei a Fábrica do Agendador do Windows." if r.returncode == 0 else "Não havia nada agendado."
    h, mi = _hora_madrugada(cfg())
    ini = (h * 60 + mi - 5) % 1440
    if F.CONGELADO:
        alvo = f'"{sys.executable}" --madrugada'
    else:
        pyw = Path(sys.executable).with_name("pythonw.exe")
        alvo = f'"{pyw if pyw.exists() else sys.executable}" "{RAIZ / "fabrica_app.pyw"}" --madrugada'
    r = subprocess.run(["schtasks", "/Create", "/TN", TAREFA_WINDOWS, "/TR", alvo, "/SC", "DAILY",
                        "/ST", f"{ini // 60:02d}:{ini % 60:02d}", "/F"], capture_output=True, text=True, **F.SP)
    if r.returncode != 0:
        raise F.ErroUsuario("o Windows não deixou agendar: " + (r.stderr or r.stdout).strip()[-200:])
    return (f"Agendado: todo dia às {ini // 60:02d}:{ini % 60:02d} a Fábrica abre sozinha (sem janela) e às "
            f"{h:02d}:{mi:02d} começa o turno. Deixe o PC ligado (sem suspender) nesse horário.")


PONTE: list = [None]       # 3.4: no celular, a ponte com o Android (fabrica_android.py); no PC, None


def iniciar_android(ponte: Any) -> str:
    """3.4 (item 12): no celular não existe a janela do Edge — o app mostra esta mesma página num WebView. Liga tudo
    e devolve o endereço da página. Quem chama é o fabrica_android.py (pelo FabricaService do app)."""
    global abrir_no_sistema
    PONTE[0] = ponte
    webbrowser.open = lambda url, *a, **k: (ponte.abrir_url(str(url)), True)[1]       # type: ignore[assignment]

    def abrir_android(p: Path | str) -> None:
        alvo = Path(str(p))
        if alvo.is_dir():
            raise F.ErroUsuario(f"No celular, abra a pasta pelo gerenciador de arquivos: {alvo}")
        ponte.abrir_arquivo(str(alvo))
    abrir_no_sistema = abrir_android
    F.garantir_pastas()
    srv = None
    for tentativa in (PORTA_PREFERIDA, 0):
        try:
            srv = Servidor(("127.0.0.1", tentativa), Handler)
            break
        except OSError:
            continue
    if srv is None:
        srv = Servidor(("127.0.0.1", 0), Handler)
    ligar_servicos(srv)
    try:
        ARQ_INSTANCIA.write_text(json.dumps({"porta": srv.server_address[1], "token": TOKEN, "pid": os.getpid()}),
                                 encoding="utf-8")
    except OSError:
        pass
    return f"http://127.0.0.1:{srv.server_address[1]}/?t={TOKEN}"


def main() -> None:
    if F.IS_WIN:
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("LimaBat.FabricaDark")  # type: ignore
        except Exception:  # noqa: BLE001
            pass
        if sys.version_info < (3, 14) and hasattr(asyncio, "WindowsSelectorEventLoopPolicy"):
            try:
                asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())  # type: ignore[attr-defined]
            except Exception:  # noqa: BLE001
                pass
    if "--autoteste" in sys.argv:
        import fabrica_autoteste as AT
        codigo = AT.rodar(sys.modules[__name__], F.BASE, "--sem-video" not in sys.argv)
        os._exit(codigo)
    if "--classica" in sys.argv or not (PASTA_UI / "index.html").exists():
        return interface_classica()
    F.garantir_pastas()
    viva = _instancia_viva()
    if viva and "--madrugada" in sys.argv:     # 3.4: já está aberta: ela mesma faz o turno
        try:
            req = urllib.request.Request(f"http://127.0.0.1:{viva['porta']}/api/madrugada/agora", data=b"{}",
                                         headers={"X-T": viva["token"], "Content-Type": "application/json"})
            urllib.request.urlopen(req, timeout=10).read()
        except Exception:  # noqa: BLE001
            pass
        return None
    if viva:                                   # já está aberta: só abre outra janela para ela
        url = f"http://127.0.0.1:{viva['porta']}/?t={viva['token']}"
        if not abrir_janela_edge(url):
            webbrowser.open(url)
        return None
    srv = None
    for tentativa in (PORTA_PREFERIDA, 0):
        # porta fixa: o endereço da janela fica igual em toda abertura, e assim o Edge lembra
        # a permissão de notificação (lembretes do Cronograma); ocupada -> qualquer uma livre
        try:
            srv = Servidor(("127.0.0.1", tentativa), Handler)
            break
        except OSError:
            continue
    if srv is None:
        srv = Servidor(("127.0.0.1", 0), Handler)
    porta = srv.server_address[1]
    try:
        ARQ_INSTANCIA.write_text(json.dumps({"porta": porta, "token": TOKEN, "pid": os.getpid()}), encoding="utf-8")
    except OSError:
        pass
    ligar_servicos(srv)
    iniciais = _iniciais()
    if iniciais:
        threading.Thread(target=_aguardar_e_produzir, args=(iniciais,), daemon=True).start()
    url = f"http://127.0.0.1:{porta}/?t={TOKEN}"
    sem_janela = "--sem-janela" in sys.argv or "--madrugada" in sys.argv
    if not sem_janela and abrir_janela_webview(url):
        os._exit(0)
    if not sem_janela and not abrir_janela_edge(url):
        if F.IS_WIN and (RAIZ / "fabrica_classica.pyw").exists():
            srv.shutdown()
            return interface_classica()
        webbrowser.open(url)
    ULTIMO_PING[0] = time.time() + 30          # dá tempo de a janela abrir
    if sem_janela:
        while True:
            time.sleep(3600)
    guarda_fechamento()
    return None


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception:
        _erro_fatal("A Fábrica Dark fechou por um erro:\n\n" + traceback.format_exc())
