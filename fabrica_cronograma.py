#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Cronograma de postagem (aba Cronograma).

Você define os horários fixos da semana (dias + hora + redes). A Fábrica põe os vídeos prontos que
ainda faltam postar, na ordem da fila, em cada horário dos próximos dias. Cada rede anda sozinha na
fila: se o TikTok tem dois horários por dia e o YouTube um, o TikTok avança mais rápido.

Ao marcar "Postei" (ou "Agendei"), aquele horário guarda o vídeo e o vídeo fica marcado naquela
rede em prontos/_postados.json (a mesma marcação da aba Vídeos prontos).

3.7: cada grade pode começar num dia escolhido ("Começar a postar em"): antes dele, nada é postado nem agendado.

3.3 (itens 6, 19, 33 e 37): uma GRADE para cada canal (Umbra = fatos; Minuto Periódico = E se e Ciência), cada
uma com os seus horários (2 por dia como padrão), a sua fila e as suas marcações. Um vídeo nunca aparece na grade
do outro canal. Na grade do Minuto Periódico os formatos se alternam; o 2º horário do dia puxa primeiro as
variações dos vencedores (fabrica_revisao); o "Teste de horários" alterna dois horários por 3 dias e sugere o
vencedor; a hora de pico do Studio vira a sugestão de postar 1 a 2 horas antes.

Os dados ficam em cronograma.json, na pasta da Fábrica (versão 2: {"grades": {"umbra": {...}, "minuto": {...}}}).
"""
from __future__ import annotations

import datetime as dt
import json
import re
import secrets
import threading
import time
from pathlib import Path

import fabrica as F

ARQ = F.BASE / "cronograma.json"
DIAS = ("Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom")
DIAS_ICS = ("MO", "TU", "WE", "TH", "FR", "SA", "SU")
TODOS_OS_DIAS = list(range(7))
DIAS_NOMES = ["Segunda", "Terça", "Quarta", "Quinta", "Sexta", "Sábado", "Domingo"]
MODELOS = {   # "Sugestão": no Brasil o uso das redes cresce no fim do dia (pico à noite)
    "1": {"nome": "1 vídeo por dia", "horarios": [{"dias": TODOS_OS_DIAS, "hora": "19:00", "redes": list(F.REDES_POST)}]},
    "2": {"nome": "2 vídeos por dia", "horarios": [{"dias": TODOS_OS_DIAS, "hora": "12:00", "redes": list(F.REDES_POST)},
                                                   {"dias": TODOS_OS_DIAS, "hora": "19:00", "redes": list(F.REDES_POST)}]},
}
# 3.3: os horários padrão de cada grade (2 por dia: um no fim da tarde e outro longe dele)
PADRAO_GRADE = {"umbra": ("12:00", "18:00"), "minuto": ("06:00", "18:00"),     # 3.10: Minuto e Histórias às 6h e 18h
                "historias": ("06:00", "18:00")}          # 3.3 (item 42): a grade das Histórias
DIAS_TESTE = 3                     # o Teste de horários alterna os dois horários por 3 dias
PULADO = "-"
_TRAVA = threading.RLock()
_MEMO: dict = {"mt": None, "dados": None}


# ======================================================================
#  Dados
# ======================================================================
def _hora(x: object) -> str | None:
    m = re.match(r"^\s*(\d{1,2})\s*[:hH]\s*(\d{2})?\s*$", str(x or ""))
    if not m:
        return None
    h, mi = int(m.group(1)), int(m.group(2) or 0)
    if h > 23 or mi > 59:
        return None
    return f"{h:02d}:{mi:02d}"


def normalizar_horario(h: object) -> dict | None:
    if not isinstance(h, dict):
        return None
    hora = _hora(h.get("hora"))
    dias: set[int] = set()
    for x in h.get("dias") or []:
        try:
            n = int(x)
        except (TypeError, ValueError):
            continue
        if 0 <= n <= 6:
            dias.add(n)
    redes = [r for r in F.REDES_POST if r in (h.get("redes") or [])]
    if not hora or not dias or not redes:
        return None
    hid = re.sub(r"[^a-z0-9]", "", str(h.get("id") or "").lower())[:12] or secrets.token_hex(4)
    return {"id": hid, "dias": sorted(dias), "hora": hora, "redes": redes}


def _inteiro(v: object, padrao: int, minimo: int, maximo: int) -> int:
    try:
        return max(minimo, min(maximo, int(v)))  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return padrao


def grades() -> tuple[str, ...]:
    """Os canais que têm grade (3.3: Umbra, Minuto Periódico e Histórias)."""
    return tuple(F.CANAIS)


def _horarios_padrao(canal: str) -> list[dict]:
    # ids fixos (ex.: "min1100"): a grade padrão tem as mesmas chaves mesmo antes de ser gravada
    return [{"id": f"{canal[:3]}{h.replace(':', '')}", "dias": list(TODOS_OS_DIAS), "hora": h,
             "redes": list(F.REDES_POST)}
            for h in PADRAO_GRADE.get(canal, ("12:00", "18:00"))]


def _canal_do_nome(nome: str) -> str:
    try:
        return F.canal_do_modo(F.modo_do_pronto(nome) or "fatos")
    except Exception:  # noqa: BLE001
        return "umbra"


def _normalizar_grade(g: object, canal: str) -> dict:
    g = g if isinstance(g, dict) else {}
    horarios = [x for x in (normalizar_horario(h) for h in g.get("horarios") or []) if x]
    vistos: set[str] = set()
    for h in horarios:
        while h["id"] in vistos:
            h["id"] = secrets.token_hex(4)
        vistos.add(h["id"])
    horarios.sort(key=lambda h: (h["hora"], h["dias"][0], h["id"]))
    feitos: dict[str, dict[str, str]] = {}
    for k, v in (g.get("feitos") or {}).items():
        if isinstance(v, dict):
            vv = {r: str(n) for r, n in v.items() if r in F.REDES_POST and isinstance(n, str) and n}
            if vv:
                feitos[str(k)] = vv
    ordem, fora = [], []
    for x in g.get("ordem") or []:
        if isinstance(x, str) and x and x not in ordem:
            ordem.append(x)
    for x in g.get("fora") or []:
        if isinstance(x, str) and x and x not in fora:
            fora.append(x)
    teste = g.get("teste") if isinstance(g.get("teste"), dict) else {}
    if teste:
        horas = [_hora(x) for x in teste.get("horas") or []]
        teste = {"hid": str(teste.get("hid") or ""), "horas": [h for h in horas if h][:2],
                 "inicio": str(teste.get("inicio") or "")[:10], "dias": _inteiro(teste.get("dias"), DIAS_TESTE, 1, 14),
                 "formato": str(teste.get("formato") or "")}
        if len(teste["horas"]) != 2 or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", teste["inicio"]):
            teste = {}
    inicio = str(g.get("inicio") or "")[:10]                  # 3.7: o dia em que a grade começa a postar
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", inicio) or _data(inicio) is None:
        inicio = ""
    return {"horarios": horarios, "ordem": ordem[:3000], "fora": fora[:3000], "feitos": feitos, "teste": teste,
            "pico": _hora(g.get("pico")) or "", "inicio": inicio}


def _data(x: object) -> dt.date | None:
    try:
        return dt.date.fromisoformat(str(x or "")[:10])
    except ValueError:
        return None


def _normalizar(d: object) -> dict:
    d = d if isinstance(d, dict) else {}
    brutas = d.get("grades") if isinstance(d.get("grades"), dict) else None
    if brutas is None:
        # 3.3: o cronograma.json antigo (uma grade só): os horários de hoje viram a grade do Umbra e a do Minuto
        # Periódico nasce com o padrão; a fila e o "fora da fila" vão para o canal de cada vídeo; nenhuma marcação
        # se perde (ficam na grade do Umbra, onde estavam os horários). Arquivo novo: as duas com o padrão.
        antigo = any(d.get(k) for k in ("horarios", "ordem", "fora", "feitos"))
        brutas = {c: {} for c in grades()}
        if antigo:
            brutas["umbra"] = {"horarios": d.get("horarios") or [], "feitos": d.get("feitos") or {},
                               "ordem": [], "fora": []}
            for chave in ("ordem", "fora"):
                for n in d.get(chave) or []:
                    if isinstance(n, str) and n:
                        brutas.setdefault(_canal_do_nome(n), {}).setdefault(chave, []).append(n)
        for c in grades():
            if c != "umbra" or not antigo:
                brutas[c] = {**brutas.get(c, {}), "horarios": _horarios_padrao(c)}
    gr = {c: _normalizar_grade(brutas.get(c), c) for c in grades()}
    return {"versao": 2, "grades": gr, "lembrete": bool(d.get("lembrete", True)),
            "antes": _inteiro(d.get("antes", 10), 10, 0, 120)}


def grade(d: dict, canal: str) -> dict:
    """A grade de um canal (dentro dos dados)."""
    return d["grades"].get(canal) or d["grades"]["umbra"]


def canal_da_chave(d: dict, chave: str) -> str:
    """De qual grade é um horário ("AAAA-MM-DDTHH:MM|id"): pelo id do horário ou por onde ele já foi marcado."""
    hid = chave.split("|", 1)[1] if "|" in chave else ""
    for c, g in d["grades"].items():
        if any(h["id"] == hid for h in g["horarios"]) or chave in g["feitos"]:
            return c
    return "umbra"


def _dados() -> dict:
    """Os dados atuais (não altere: use carregar() para uma cópia)."""
    with _TRAVA:
        try:
            mt = ARQ.stat().st_mtime_ns
        except OSError:
            mt = None
        if _MEMO["dados"] is not None and _MEMO["mt"] == mt:
            return _MEMO["dados"]
        bruto: object = {}
        if mt is not None:
            try:
                bruto = json.loads(ARQ.read_text(encoding="utf-8"))
            except Exception:  # noqa: BLE001 — estragado: guarda uma cópia e começa de novo
                try:
                    ARQ.replace(ARQ.with_name(f"cronograma_estragado_{time.strftime('%Y%m%d_%H%M%S')}.json"))
                except OSError:
                    pass
                bruto, mt = {}, None
        dados = _normalizar(bruto)
        _MEMO.update(mt=mt, dados=dados)
        return dados


def carregar() -> dict:
    return json.loads(json.dumps(_dados()))


def salvar(d: dict) -> dict:
    with _TRAVA:
        dados = _normalizar(d)
        limite = (dt.date.today() - dt.timedelta(days=45)).isoformat()
        for g in dados["grades"].values():
            g["feitos"] = {k: v for k, v in g["feitos"].items() if k[:10] >= limite}
        tmp = ARQ.with_suffix(".tmp")
        tmp.write_text(json.dumps(dados, ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(ARQ)
        _MEMO.update(mt=None, dados=None)
        return dados


def redes_usadas(d: dict | None = None, canal: str | None = None) -> tuple[str, ...]:
    """As redes dos horários (de uma grade, ou de todas)."""
    d = d or _dados()
    gs = [grade(d, canal)] if canal else list(d["grades"].values())
    usadas = {r for g in gs for h in g["horarios"] for r in h["redes"]}
    return tuple(r for r in F.REDES_POST if r in usadas)


# ======================================================================
#  Horários, fila e agenda
# ======================================================================
def hora_no_teste(g: dict, h: dict, dia: dt.date) -> str:
    """3.3 (item 37): no Teste de horários, o horário testado alterna entre as duas horas (um dia cada)."""
    t = g.get("teste") or {}
    if not t or t.get("hid") != h["id"]:
        return h["hora"]
    try:
        ini = dt.date.fromisoformat(t["inicio"])
    except ValueError:
        return h["hora"]
    k = (dia - ini).days
    if 0 <= k < int(t.get("dias") or DIAS_TESTE) * 2:
        return t["horas"][k % 2]
    return h["hora"]


def instancias(d: dict, inicio: dt.datetime, fim: dt.datetime, canal: str = "umbra") -> list[dict]:
    """Cada horário da semana (da grade do canal) vira um compromisso com data entre `inicio` e `fim`."""
    g = grade(d, canal)
    out = []
    dia = inicio.date()
    comeco = _data(g.get("inicio"))                  # 3.7: antes do dia escolhido, a grade não tem horário
    if comeco and comeco > dia:
        dia = comeco
    while dt.datetime.combine(dia, dt.time()) <= fim:
        for h in g["horarios"]:
            if dia.weekday() not in h["dias"]:
                continue
            hora = hora_no_teste(g, h, dia)
            hh, mm = (int(x) for x in hora.split(":"))
            quando = dt.datetime.combine(dia, dt.time(hh, mm))
            if inicio <= quando <= fim:
                out.append({"chave": f"{dia.isoformat()}T{hora}|{h['id']}", "quando": quando,
                            "hid": h["id"], "redes": list(h["redes"]), "canal": canal,
                            "teste": hora != h["hora"] or bool((g.get("teste") or {}).get("hid") == h["id"])})
        dia += dt.timedelta(days=1)
    out.sort(key=lambda i: (i["quando"], i["hid"]))
    return out


def quando_da_chave(chave: str) -> dt.datetime | None:
    m = re.match(r"^(\d{4}-\d{2}-\d{2})T(\d{2}:\d{2})\|", chave or "")
    if not m:
        return None
    try:
        return dt.datetime.fromisoformat(f"{m.group(1)}T{m.group(2)}")
    except ValueError:
        return None


def _videos() -> dict[str, Path]:
    return {v.stem: v for v in F.videos_prontos()}


def fila(d: dict | None = None, postados: dict | None = None, videos: dict[str, Path] | None = None,
         canal: str = "umbra") -> list[str]:
    """Os vídeos do canal que ainda faltam postar em alguma rede da grade, na ordem da fila
    (a ordem que você escolheu; os novos entram no fim, do mais antigo para o mais novo).
    3.3: só os vídeos do canal da grade (um vídeo nunca aparece na grade do outro canal)."""
    d = d or _dados()
    g = grade(d, canal)
    postados = F.ler_postados() if postados is None else postados
    videos = _videos() if videos is None else videos
    redes = redes_usadas(d, canal) or F.REDES_POST
    fora = set(g["fora"])
    pend = [n for n, v in videos.items()
            if n not in fora and F.canal_do_modo(F.modo_do_arquivo(v)) == canal
            and not all(r in F.redes_postadas(postados.get(v.name)) for r in redes)]
    pos = {n: i for i, n in enumerate(g["ordem"])}

    def chave(n: str) -> tuple:
        try:
            mt = videos[n].stat().st_mtime
        except OSError:
            mt = 0.0
        return (pos.get(n, 10 ** 6), mt, n)
    pend.sort(key=chave)
    return pend


def formato_do_video(nome: str, v: Path | None = None) -> str:
    """O formato do vídeo para a alternância da grade: o FORMATO: do roteiro ou o modo (E se x Ciência).
    3.3: sempre a chave do formato (e_se, ciencia, construir, quem_ganha, sobrevivencia; fatos nos fatos)."""
    import fabrica_formatos as FFMT
    rot = F.P_ROTEIROS / f"{nome}.txt"
    modo = ""
    try:
        modo = F.modo_do_arquivo(v) if v is not None else (F.modo_do_pronto(nome) or "")
    except Exception:  # noqa: BLE001
        modo = ""
    try:
        if rot.exists():
            topo = F.ler_texto(rot)[:2000]
            m = re.search(r"^\s*formato\s*:\s*(.+)$", topo, re.I | re.M)
            mm = re.search(r"^\s*modo\s*:\s*(.+)$", topo, re.I | re.M)
            modo = F.modo_valido(mm.group(1)) if mm else modo
            if m and F.tem_elenco(modo):
                return FFMT.formato_valido(m.group(1), modo) or F.sem_acento(m.group(1).strip()).lower()
    except OSError:
        pass
    if F.tem_elenco(modo):
        return FFMT.formato_valido("", modo)
    return F.modo_valido(modo) if modo else ""


def momento_do_video(nome: str) -> str:
    """3.3 (item 44): o assunto do momento do roteiro (a linha MOMENTO:), se houver."""
    rot = F.P_ROTEIROS / f"{nome}.txt"
    try:
        if rot.exists():
            m = re.search(r"^\s*momento\s*:\s*(.+)$", F.ler_texto(rot)[:2000], re.I | re.M)
            return m.group(1).strip() if m else ""
    except OSError:
        pass
    return ""


def _temas_por_video() -> dict[str, dict]:
    try:
        import fabrica_ia as IA
        return {str(t.get("roteiro"))[:-4]: t for t in IA.carregar_temas().get("temas", [])
                if str(t.get("roteiro") or "").endswith(".txt")}
    except Exception:  # noqa: BLE001
        return {}


def escolher(pend: list[str], ultimo_formato: str, segundo: bool, temas: dict[str, dict],
             formatos: dict[str, str], alternar: bool, formato_teste: str = "") -> str | None:
    """O próximo vídeo para um horário. 3.3: o 2º horário do dia puxa primeiro as variações dos vencedores (e o
    "assunto do momento" fora do formato não entra nele); na grade que alterna formatos, não sai dois iguais
    seguidos (se só houver um formato pronto, ele entra); no Teste de horários, o mesmo formato."""
    if not pend:
        return None
    cands = list(pend)
    if formato_teste:
        mesmo = [n for n in cands if formatos.get(n) == formato_teste]
        cands = mesmo or cands
    if segundo:
        sem_momento = [n for n in cands if not (temas.get(n) or {}).get("momento")]
        var = [n for n in sem_momento if (temas.get(n) or {}).get("variacao_de")]
        if var:
            return var[0]
        cands = sem_momento or cands
    if alternar and ultimo_formato:
        outro = [n for n in cands if formatos.get(n) and formatos.get(n) != ultimo_formato]
        if outro:
            return outro[0]
    return cands[0]


def _rotulo_dia(dia: dt.date, hoje: dt.date) -> str:
    if dia == hoje:
        return "Hoje"
    if dia == hoje + dt.timedelta(days=1):
        return "Amanhã"
    return f"{DIAS[dia.weekday()]} {dia.day:02d}/{dia.month:02d}"


def _modo_do_video(v: Path | None) -> str:
    """3.4: a parte do vídeo pela pasta onde ele está (prontos/<parte>/videos)."""
    if v is None:
        return ""
    partes = {x.lower() for x in v.parts}
    for m, info in F.MODOS.items():
        if str(info.get("pasta", "")).lower() in partes:
            return m
    return ""


def info_video(nome: str, v: Path | None) -> dict:
    rot = F.P_ROTEIROS / f"{nome}.txt"
    titulo = ""
    try:
        if rot.exists():
            titulo = F.titulo_rapido(rot)
    except Exception:  # noqa: BLE001
        titulo = ""
    capa = F.arquivo_pronto(nome, "_capa.jpg")
    try:                                   # 3.3 (item 36): o que fazer à mão depois de agendar (a API não faz)
        import fabrica_pacote as FPAC
        tarefas = FPAC.tarefas(nome)
    except Exception:  # noqa: BLE001
        tarefas = []
    return {"nome": nome, "titulo": titulo or nome.replace("_", " "), "existe": bool(v and v.exists()),
            "capa": capa.exists(), "mcapa": int(capa.stat().st_mtime) if capa.exists() else 0, "tarefas": tarefas}


def agenda(dias: int = 14, agora: dt.datetime | None = None, canal: str = "umbra") -> dict:
    """O que vai em cada horário da grade do canal, de hoje até `dias` dias à frente, a fila e um resumo.
    3.3: também o resumo das outras grades (vídeos prontos e para quantos dias dão), o teste de horários e a
    sugestão da hora de pico."""
    d = _dados()
    canal = canal if canal in d["grades"] else "umbra"
    g = grade(d, canal)
    agora = (agora or dt.datetime.now()).replace(second=0, microsecond=0)
    hoje = agora.date()
    inicio = dt.datetime.combine(hoje, dt.time())
    fim = inicio + dt.timedelta(days=max(1, dias)) - dt.timedelta(minutes=1)
    comeco = _data(g.get("inicio"))                  # 3.7: a grade só começa no dia escolhido: mostra a partir dele
    if comeco and comeco > hoje:
        fim = dt.datetime.combine(comeco, dt.time()) + dt.timedelta(days=max(1, dias)) - dt.timedelta(minutes=1)
    semana = inicio + dt.timedelta(days=7)
    postados = F.ler_postados()
    videos = _videos()
    nomes_fila = fila(d, postados, videos, canal)
    redes = redes_usadas(d, canal)
    insts = instancias(d, inicio, fim, canal)
    temas = _temas_por_video()
    for n in nomes_fila:                             # 3.3: o assunto do momento também vem do roteiro (MOMENTO:)
        mom = momento_do_video(n)
        if mom:
            temas[n] = dict(temas.get(n) or {}, momento=mom)
    formatos = {n: formato_do_video(n, videos.get(n)) for n in nomes_fila}
    alternar = canal != "umbra"                      # o Minuto Periódico alterna E se e Ciência (e os formatos)
    teste = g.get("teste") or {}
    # o 2º horário do dia (na ordem do dia, nesta grade)
    ordem_no_dia: dict[str, int] = {}
    cont: dict[str, int] = {}
    for i in insts:
        k = i["quando"].date().isoformat()
        ordem_no_dia[i["chave"]] = cont.get(k, 0)
        cont[k] = cont.get(k, 0) + 1
    atrib: dict[str, dict[str, dict]] = {i["chave"]: {} for i in insts}
    faltam: dict[str, int] = {}
    cobre: dict[str, dt.datetime] = {}
    for rede in redes:
        pend = [n for n in nomes_fila if rede not in F.redes_postadas(postados.get(videos[n].name))]
        usados: set[str] = set()
        ultimo = ""
        precisa = tem = 0
        for i in insts:
            if rede not in i["redes"]:
                continue
            reg = g["feitos"].get(i["chave"], {}).get(rede)
            if reg:
                atrib[i["chave"]][rede] = {"video": "" if reg == PULADO else reg,
                                           "estado": "pulado" if reg == PULADO else "feito"}
                if reg != PULADO:
                    ultimo = formato_do_video(reg, videos.get(reg))
                continue
            livres = [n for n in pend if n not in usados]
            no_teste = bool(teste) and i["hid"] == teste.get("hid")
            nome = escolher(livres, ultimo, ordem_no_dia.get(i["chave"], 0) >= 1, temas, formatos, alternar,
                            teste.get("formato", "") if no_teste else "")
            if nome:
                usados.add(nome)
                ultimo = formatos.get(nome, ultimo)
            passou = i["quando"] < agora
            estado = ("atrasado" if passou else "proximo") if nome else ("passou" if passou else "vazio")
            atrib[i["chave"]][rede] = {"video": nome or "", "estado": estado}
            if not passou and i["quando"] < semana:
                precisa += 1
                tem += 1 if nome else 0
            if nome:
                cobre[rede] = i["quando"]
        faltam[rede] = precisa - tem

    citados: set[str] = set(nomes_fila)
    lista_dias: list[dict] = []
    proxima = None
    hoje_pend = 0
    for i in insts:
        por_rede = atrib[i["chave"]]
        grupos: list[dict] = []
        for rede in i["redes"]:
            a = por_rede.get(rede)
            if not a:
                continue
            if a["video"]:
                citados.add(a["video"])
            gr = next((x for x in grupos if x["video"] == a["video"] and x["estado"] == a["estado"]), None)
            if gr:
                gr["redes"].append(rede)
            else:
                grupos.append({"video": a["video"], "estado": a["estado"], "redes": [rede]})
        item = {"chave": i["chave"], "hora": i["quando"].strftime("%H:%M"), "data": i["quando"].date().isoformat(),
                "ts": int(i["quando"].timestamp()), "passou": i["quando"] < agora, "redes": i["redes"],
                "grupos": grupos, "teste": i.get("teste", False), "segundo": ordem_no_dia.get(i["chave"], 0) >= 1}
        if proxima is None and any(x["estado"] in ("proximo", "atrasado") for x in grupos):
            gx = next(x for x in grupos if x["estado"] in ("proximo", "atrasado"))
            proxima = {"chave": i["chave"], "dia": _rotulo_dia(i["quando"].date(), hoje), "hora": item["hora"],
                       "ts": item["ts"], "video": gx["video"], "redes": gx["redes"], "estado": gx["estado"]}
        if i["quando"].date() == hoje:
            hoje_pend += sum(1 for x in grupos if x["estado"] in ("proximo", "atrasado"))
        dia = i["quando"].date().isoformat()
        if not lista_dias or lista_dias[-1]["data"] != dia:
            lista_dias.append({"data": dia, "rotulo": _rotulo_dia(i["quando"].date(), hoje),
                               "semana": DIAS[i["quando"].weekday()], "itens": []})
        lista_dias[-1]["itens"].append(item)

    citados |= set(g["fora"]) & set(videos)
    infos = {n: info_video(n, videos.get(n)) for n in citados}
    try:
        import fabrica_postar as PO
        aprovados = PO.aprovados_para_postar()
        aprovar_postar = F.carregar_cfg().b("postagem", "aprovar_antes_de_postar", True)
    except Exception:  # noqa: BLE001
        aprovados, aprovar_postar = {}, False
    for n in infos:
        infos[n]["variacao"] = bool((temas.get(n) or {}).get("variacao_de"))
        infos[n]["formato"] = formatos.get(n) or formato_do_video(n, videos.get(n))
        infos[n]["modo"] = _modo_do_video(videos.get(n))         # 3.4 (item 2): a parte do vídeo (filtro da tela)
        infos[n]["aprovado_postar"] = bool((aprovados.get(n) or {}).get("aprovado"))   # 3.4 (item 14)
    ate = min(cobre.values()) if cobre and len(cobre) == len(redes) else None
    return {
        "canal": canal, "grades": resumo_grades(d, postados, videos),
        "horarios": g["horarios"], "lembrete": d["lembrete"], "antes": d["antes"], "redes": list(redes),
        "dias": lista_dias, "videos": infos,
        "canais_modos": {m: F.canal_do_modo(m) for m in F.MODOS},          # 3.4 (item 2): a grade de cada parte
        "aprovar_postar": aprovar_postar,                                    # 3.4 (item 14): Vídeos de hoje
        "fila": [{"nome": n, "falta": [r for r in (redes or F.REDES_POST)
                                       if r not in F.redes_postadas(postados.get(videos[n].name))]}
                 for n in nomes_fila],
        "fora": [n for n in g["fora"] if n in videos],
        "teste": estado_teste(d, canal, agora), "pico": g.get("pico", ""), "sugestao_pico": sugestao_pico(g),
        "inicio": g.get("inicio", "") if (_data(g.get("inicio")) or hoje) > hoje else "",          # 3.7
        "resumo": {"proxima": proxima, "faltam": max(faltam.values()) if faltam else 0, "faltam_redes": faltam,
                   "cobre": (_rotulo_dia(ate.date(), hoje).lower() if ate else ""), "hoje": hoje_pend,
                   "na_fila": len(nomes_fila),
                   "horarios_semana": sum(1 for i in insts if agora <= i["quando"] < semana),
                   "postagens_semana": sum(len(i["redes"]) for i in insts if agora <= i["quando"] < semana)},
        "agora": agora.isoformat(timespec="minutes"),
    }


def resumo_grades(d: dict | None = None, postados: dict | None = None, videos: dict[str, Path] | None = None
                  ) -> list[dict]:
    """3.3 (item 6): cada canal com os vídeos prontos e para quantos dias eles dão (ex.: "Umbra: 5 prontos,
    2,5 dias"), e se a conta do canal está ligada para postar sozinho."""
    d = d or _dados()
    postados = F.ler_postados() if postados is None else postados
    videos = _videos() if videos is None else videos
    out = []
    try:
        import fabrica_postar as FPO
        contas = FPO.carregar_contas()
    except Exception:  # noqa: BLE001
        FPO, contas = None, {}
    for c in d["grades"]:
        g = grade(d, c)
        n = len(fila(d, postados, videos, c))
        por_dia = sum(len(h["dias"]) for h in g["horarios"]) / 7 if g["horarios"] else 0
        conta = {}
        if FPO is not None:
            conta = {r: FPO.conectado(r, contas, c) for r in FPO.REDES_AUTO}
        out.append({"canal": c, "rotulo": F.CANAIS[c]["rotulo"], "prontos": n, "por_dia": round(por_dia, 2),
                    "dias": round(n / por_dia, 1) if por_dia else 0, "horarios": len(g["horarios"]),
                    "conta": conta})
    return out


# ======================================================================
#  3.3 (item 37): Teste de horários e hora de pico
# ======================================================================
def iniciar_teste(canal: str, hid: str, hora_b: str, inicio: dt.date | None = None) -> dict:
    """Alterna um horário da grade entre a hora dele e `hora_b`, um dia cada, por 3 dias de cada."""
    hb = _hora(hora_b)
    if not hb:
        raise F.ErroUsuario("hora inválida para o teste")
    with _TRAVA:
        d = carregar()
        g = grade(d, canal)
        h = next((x for x in g["horarios"] if x["id"] == hid), None)
        if h is None:
            raise F.ErroUsuario("escolha um dos horários da grade para testar")
        if hb == h["hora"]:
            raise F.ErroUsuario("escolha uma hora diferente da que o horário já tem")
        nomes = fila(d, canal=canal)
        formato = formato_do_video(nomes[0]) if nomes else ""
        g["teste"] = {"hid": hid, "horas": [h["hora"], hb], "inicio": (inicio or dt.date.today()).isoformat(),
                      "dias": DIAS_TESTE, "formato": formato}
        return salvar(d)


def parar_teste(canal: str, manter: str = "") -> dict:
    """Termina o teste; com `manter`, o horário testado fica fixo nessa hora."""
    with _TRAVA:
        d = carregar()
        g = grade(d, canal)
        t = g.get("teste") or {}
        hm = _hora(manter)
        if hm and t:
            for h in g["horarios"]:
                if h["id"] == t.get("hid"):
                    h["hora"] = hm
        g["teste"] = {}
        return salvar(d)


def estado_teste(d: dict, canal: str, agora: dt.datetime | None = None) -> dict:
    """O teste da grade: as duas horas, os vídeos de cada uma (com as views de 48 horas da revisão) e, quando
    acabar, a hora vencedora."""
    g = grade(d, canal)
    t = g.get("teste") or {}
    if not t:
        return {}
    agora = agora or dt.datetime.now()
    try:
        ini = dt.date.fromisoformat(t["inicio"])
    except ValueError:
        return {}
    try:
        import fabrica_revisao as RV
        revs = RV.carregar()["videos"]
    except Exception:  # noqa: BLE001
        revs = {}
    por_hora: dict[str, list] = {t["horas"][0]: [], t["horas"][1]: []}
    total = int(t.get("dias") or DIAS_TESTE) * 2
    for k in range(total):
        dia = ini + dt.timedelta(days=k)
        hora = t["horas"][k % 2]
        chave = f"{dia.isoformat()}T{hora}|{t['hid']}"
        reg = g["feitos"].get(chave, {})
        video = next((v for v in reg.values() if v and v != PULADO), "")
        r = revs.get(video) or {}
        por_hora[hora].append({"dia": dia.isoformat(), "video": video, "views": r.get("views"),
                               "continuaram": r.get("continuaram")})
    fim = ini + dt.timedelta(days=total)
    medias = {}
    for hora, itens in por_hora.items():
        vs = [x["views"] for x in itens if isinstance(x.get("views"), (int, float))]
        medias[hora] = round(sum(vs) / len(vs), 1) if vs else None
    completo = all(medias.values()) and all(
        sum(1 for x in itens if isinstance(x.get("views"), (int, float))) >= max(1, len(itens) - 1)
        for itens in por_hora.values())
    vencedor = ""
    if completo and agora.date() >= fim:
        vencedor = max(medias, key=lambda h: medias[h] or 0)
    return {"hid": t["hid"], "horas": t["horas"], "inicio": t["inicio"], "fim": fim.isoformat(),
            "formato": t.get("formato", ""), "dias": total, "por_hora": por_hora, "medias": medias,
            "acabou": agora.date() >= fim, "vencedor": vencedor}


def definir_inicio(canal: str, data: str) -> dict:
    """3.7: o dia em que a grade começa a postar (vazio = a partir de hoje). Antes dele, nada é postado nem agendado."""
    data = str(data or "").strip()[:10]
    if data and _data(data) is None:
        raise F.ErroUsuario("data inválida (use AAAA-MM-DD)")
    if data and _data(data) <= dt.date.today():
        data = ""                                       # hoje ou antes = a partir de hoje
    with _TRAVA:
        d = carregar()
        grade(d, canal)["inicio"] = data
        return salvar(d)


def definir_pico(canal: str, hora: str) -> dict:
    """A hora de pico do Studio ("Quando seus espectadores estão no YouTube")."""
    with _TRAVA:
        d = carregar()
        grade(d, canal)["pico"] = _hora(hora) or ""
        return salvar(d)


def sugestao_pico(g: dict) -> dict:
    """Postar 1 a 2 horas antes da hora de pico."""
    p = _hora(g.get("pico"))
    if not p:
        return {}
    hh, mm = (int(x) for x in p.split(":"))
    base = dt.datetime(2000, 1, 1, hh, mm)
    de, ate = (base - dt.timedelta(hours=2)).strftime("%H:%M"), (base - dt.timedelta(hours=1)).strftime("%H:%M")
    meio = (base - dt.timedelta(minutes=90)).strftime("%H:%M")
    return {"de": de, "ate": ate, "hora": meio}


# ======================================================================
#  Ações
# ======================================================================
MAX_POR_DIA = 2          # 3.3 (item 38): cada canal posta no máximo 2 vídeos por dia (nada de produção em massa)


def salvar_horarios(horarios: list, lembrete: bool | None = None, antes: int | None = None,
                    canal: str = "umbra") -> dict:
    d = carregar()
    norm = [h for h in (normalizar_horario(x) for x in horarios or []) if h]
    for k in TODOS_OS_DIAS:
        if sum(1 for h in norm if k in h["dias"]) > MAX_POR_DIA:
            raise F.ErroUsuario(f"{DIAS_NOMES[k]} ficaria com mais de {MAX_POR_DIA} horários: cada canal posta no "
                                f"máximo {MAX_POR_DIA} vídeos por dia.")
    grade(d, canal)["horarios"] = horarios
    if lembrete is not None:
        d["lembrete"] = bool(lembrete)
    if antes is not None:
        d["antes"] = antes
    return salvar(d)


def aplicar_modelo(qual: str, canal: str = "umbra") -> dict:
    """1 ou 2 vídeos por dia na grade aberta. 3.3: o de 2 por dia usa as horas padrão do canal."""
    if qual not in MODELOS:
        raise F.ErroUsuario("modelo de horários desconhecido")
    if qual == "2":
        return salvar_horarios(_horarios_padrao(canal), canal=canal)
    return salvar_horarios([dict(h) for h in MODELOS[qual]["horarios"]], canal=canal)


def _nome_arquivo(video: str) -> str:
    v = _videos().get(video)
    return v.name if v else f"{video}.mp4"


def marcar(chave: str, redes: list[str], video: str, feito: bool = True) -> None:
    """Postei/Agendei (feito=True) ou desfazer (feito=False) um horário em algumas redes."""
    quando = quando_da_chave(chave)
    if quando is None:
        raise F.ErroUsuario("horário inválido")
    redes = [r for r in F.REDES_POST if r in (redes or [])]
    if not redes:
        raise F.ErroUsuario("escolha pelo menos uma rede")
    video = Path(str(video or "")).name
    with _TRAVA:
        d = carregar()
        g = grade(d, canal_da_chave(d, chave))
        rec = g["feitos"].setdefault(chave, {})
        if feito:
            if not video:
                raise F.ErroUsuario("esse horário não tem vídeo")
            for r in redes:
                rec[r] = video
            agora = dt.datetime.now()
            marca = (quando if quando > agora else agora).strftime("%Y-%m-%d %H:%M")
            F.marcar_postado(_nome_arquivo(video), True, redes, quando=marca)
        else:
            for r in redes:
                antigo = rec.pop(r, None)
                if antigo and antigo != PULADO:
                    F.marcar_postado(_nome_arquivo(antigo), False, [r])
            if not rec:
                g["feitos"].pop(chave, None)
        salvar(d)


def pular(chave: str, redes: list[str], pular_: bool = True) -> None:
    """Deixa um horário sem vídeo (a fila anda para o próximo)."""
    if quando_da_chave(chave) is None:
        raise F.ErroUsuario("horário inválido")
    redes = [r for r in F.REDES_POST if r in (redes or [])]
    with _TRAVA:
        d = carregar()
        g = grade(d, canal_da_chave(d, chave))
        rec = g["feitos"].setdefault(chave, {})
        for r in redes:
            if pular_:
                rec[r] = PULADO
            elif rec.get(r) == PULADO:
                rec.pop(r)
        if not rec:
            g["feitos"].pop(chave, None)
        salvar(d)


def esquecer_video(video: str) -> None:
    """O vídeo voltou a "para postar" (aba Vídeos prontos): apaga os horários que o guardavam."""
    with _TRAVA:
        d = carregar()
        mudou = False
        for g in d["grades"].values():
            for chave in list(g["feitos"]):
                rec = g["feitos"][chave]
                for r in [r for r, n in rec.items() if n == video]:
                    rec.pop(r)
                    mudou = True
                if not rec:
                    g["feitos"].pop(chave)
        if mudou:
            salvar(d)


def definir_ordem(nomes: list[str], canal: str | None = None) -> None:
    with _TRAVA:
        d = carregar()
        novos = [Path(str(n)).name for n in nomes or [] if str(n).strip()]
        canal = canal or (_canal_do_nome(novos[0]) if novos else "umbra")
        g = grade(d, canal)
        resto = [n for n in g["ordem"] if n not in novos]
        g["ordem"] = novos + resto
        salvar(d)


def tirar_da_fila(video: str, tirar: bool = True) -> None:
    video = Path(str(video or "")).name
    with _TRAVA:
        d = carregar()
        g = grade(d, _canal_do_nome(video))
        if tirar and video not in g["fora"]:
            g["fora"].append(video)
        if not tirar:
            for gx in d["grades"].values():
                gx["fora"] = [n for n in gx["fora"] if n != video]
        salvar(d)


# ======================================================================
#  Calendário do celular (.ics)
# ======================================================================
def _esc(t: str) -> str:
    return str(t).replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\r", "").replace("\n", "\\n")


def _dobrar(linha: str) -> str:
    """Linhas de no máximo 75 bytes (regra do formato iCalendar)."""
    b = linha.encode("utf-8")
    if len(b) <= 75:
        return linha
    partes, atual = [], b""
    for ch in linha:
        cb = ch.encode("utf-8")
        if len(atual) + len(cb) > (75 if not partes else 74):
            partes.append(atual.decode("utf-8"))
            atual = b""
        atual += cb
    partes.append(atual.decode("utf-8"))
    return "\r\n ".join(partes)


def _lista_redes(redes: list[str]) -> str:
    nomes = [F.NOMES_REDES.get(r, r) for r in redes]
    return nomes[0] if len(nomes) == 1 else ", ".join(nomes[:-1]) + " e " + nomes[-1]


def _calendario(eventos: list[list[str]], nome: str) -> str:
    linhas = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//LimaBat//Fabrica Dark//PT-BR", "CALSCALE:GREGORIAN",
              "METHOD:PUBLISH", f"X-WR-CALNAME:{_esc(nome)}"]
    for ev in eventos:
        linhas += ev
    linhas.append("END:VCALENDAR")
    return "\r\n".join(_dobrar(x) for x in linhas) + "\r\n"


def _evento(uid: str, inicio: dt.datetime, titulo: str, descricao: str, antes: int, rrule: str = "") -> list[str]:
    carimbo = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    ev = ["BEGIN:VEVENT", f"UID:{uid}", f"DTSTAMP:{carimbo}", f"DTSTART:{inicio.strftime('%Y%m%dT%H%M%S')}",
          "DURATION:PT15M", f"SUMMARY:{_esc(titulo)}", f"DESCRIPTION:{_esc(descricao)}", "TRANSP:TRANSPARENT"]
    if rrule:
        ev.append(rrule)
    ev += ["BEGIN:VALARM", "ACTION:DISPLAY", f"DESCRIPTION:{_esc(titulo)}", f"TRIGGER:-PT{max(0, antes)}M",
           "END:VALARM", "END:VEVENT"]
    return ev


def ics_semanal(d: dict | None = None) -> str:
    """Um lembrete para cada horário, repetindo toda semana (importa uma vez só). 3.3: de todas as grades, com o
    nome do canal em cada evento."""
    d = d or _dados()
    hoje = dt.date.today()
    eventos = []
    for canal, g in d["grades"].items():
        rot = F.CANAIS[canal]["rotulo"]
        for h in g["horarios"]:
            dia = next(hoje + dt.timedelta(days=k) for k in range(7) if (hoje + dt.timedelta(days=k)).weekday() in h["dias"])
            hh, mm = (int(x) for x in h["hora"].split(":"))
            regra = "RRULE:FREQ=WEEKLY;BYDAY=" + ",".join(DIAS_ICS[x] for x in h["dias"])
            eventos.append(_evento(f"fabrica-dark-{h['id']}@limabat", dt.datetime.combine(dia, dt.time(hh, mm)),
                                   f"{rot} — postar vídeo: {_lista_redes(h['redes'])}",
                                   f"Abra a Fábrica Dark, aba Cronograma (grade {rot}), para ver qual vídeo vai neste "
                                   "horário e copiar o texto do post.", d["antes"], regra))
    return _calendario(eventos, "Fábrica Dark — horários de postar")


def ics_agenda(dias: int = 14) -> str:
    """Os próximos dias com o nome de cada vídeo, de todas as grades (refaça quando a fila mudar)."""
    eventos = []
    for canal in _dados()["grades"]:
        ag = agenda(dias, canal=canal)
        rot = F.CANAIS[canal]["rotulo"]
        for dia in ag["dias"]:
            for it in dia["itens"]:
                for g in it["grupos"]:
                    if g["estado"] != "proximo" or not g["video"]:
                        continue
                    titulo = ag["videos"].get(g["video"], {}).get("titulo") or g["video"]
                    quando = dt.datetime.fromisoformat(f"{it['data']}T{it['hora']}")
                    uid = f"fabrica-dark-{F.sha(it['chave'] + '|' + ','.join(g['redes']))}@limabat"
                    tarefas = ag["videos"].get(g["video"], {}).get("tarefas") or []
                    extra = ("\nDepois de agendar (a Fábrica não faz):\n" + "\n".join(f"- {t}" for t in tarefas)) \
                        if tarefas else ""
                    eventos.append(_evento(uid, quando, f"{rot} — postar: {titulo}",
                                           f"Canal {rot}. Redes: {_lista_redes(g['redes'])}. O texto pronto está na "
                                           "Fábrica Dark (aba Cronograma, botão Copiar)." + extra, ag["antes"]))
    return _calendario(eventos, "Fábrica Dark — agenda de postagens")


def pasta_para_ics() -> Path:
    baixados = Path.home() / "Downloads"
    return baixados if baixados.is_dir() else F.BASE


def exportar_ics(tipo: str = "semanal") -> Path:
    if not any(g["horarios"] for g in _dados()["grades"].values()):
        raise F.ErroUsuario("crie pelo menos um horário antes de exportar")
    texto = ics_semanal() if tipo == "semanal" else ics_agenda()
    nome = "Fabrica_Dark_horarios.ics" if tipo == "semanal" else "Fabrica_Dark_agenda.ics"
    destino = pasta_para_ics() / nome
    destino.write_text(texto, encoding="utf-8", newline="")
    return destino
