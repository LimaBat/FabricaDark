#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
==================================================================
  FÁBRICA DARK — aba "Mais vistos" (v1.9)
  Os vídeos que mais deram certo em canais de referência (Você Sabia?, Ciência Todo Dia...) e o que eles têm
  em comum (duração, jeito do título, palavras, dia da semana). A IA transforma os padrões em ideias novas.

  Dois jeitos de buscar:
  - com a chave da API do YouTube (grátis, 10.000 unidades por dia; cada canal gasta ~101 por atualização):
    os mais vistos de verdade, com filtros de período e "só Shorts";
  - sem chave: o feed público de cada canal (os 15 vídeos/Shorts mais recentes, com as views).
  Tudo fica guardado por 24 h em _cache/referencias (não gasta a cota toda vez que a aba abre).
==================================================================
"""
from __future__ import annotations

import datetime as dt
import html
import json
import re
import statistics
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path
from typing import Any

import fabrica as F

API = "https://www.googleapis.com/youtube/v3/"
PASTA = F.P_CACHE / "referencias"
VALIDADE = 24 * 3600
PERIODOS = {"sempre": 0, "ano": 365, "90": 90, "30": 30}
NOMES_PERIODO = {"sempre": "de todos os tempos", "ano": "do último ano", "90": "dos últimos 90 dias",
                 "30": "dos últimos 30 dias"}
CANAIS_PADRAO = ("Você Sabia? = UCj0O6W8yDuLg3iraAXKgCrQ, Ciência Todo Dia = UCn9Erjy00mpnWeLnRqhsA1g, "
                 "Fatos Desconhecidos = UCbAiIkPobUFy71zlmwVw3jw, Nerdologia = @nerdologia")
LINK_ATIVAR = "https://console.cloud.google.com/apis/library/youtube.googleapis.com"
LINK_CREDENCIAIS = "https://console.cloud.google.com/apis/credentials"
BRT = dt.timezone(dt.timedelta(hours=-3))
DIAS_SEMANA = ["segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo"]


class ErroYT(F.ErroUsuario):
    def __init__(self, msg: str, link: str = "", tipo: str = "") -> None:
        super().__init__(msg)
        self.link, self.tipo = link, tipo


# ---------------------------------------------------------------- canais
def ler_canais(cfg: F.Cfg) -> list[dict]:
    """'Nome = alvo, Nome2 = @handle' (vírgula ou linha) -> [{"nome", "alvo"}]. O alvo pode ser @handle,
    o ID do canal (UC...) ou o link do canal."""
    texto = cfg.s("referencias", "canais") or CANAIS_PADRAO
    saida, vistos = [], set()
    for parte in re.split(r"[,\n;]+", texto):
        parte = parte.strip()
        if not parte:
            continue
        if "=" in parte:
            nome, alvo = (x.strip() for x in parte.split("=", 1))
        else:
            nome, alvo = "", parte
        tipo, valor = tipo_alvo(alvo)
        if not valor or valor.lower() in vistos:
            continue
        vistos.add(valor.lower())
        saida.append({"nome": nome or (valor if tipo != "id" else alvo), "alvo": valor, "tipo": tipo})
    return saida[:12]


def tipo_alvo(texto: str) -> tuple[str, str]:
    """-> ("id", "UC...") | ("handle", "@x") | ("busca", "nome do canal")"""
    t = (texto or "").strip().strip("/")
    m = re.search(r"youtube\.com/channel/(UC[\w-]{22})", t)
    if m:
        return "id", m.group(1)
    m = re.search(r"youtube\.com/(@[\w.\-·]+)", t)
    if m:
        return "handle", urllib.parse.unquote(m.group(1))
    if re.fullmatch(r"UC[\w-]{22}", t):
        return "id", t
    if t.startswith("@") and len(t) > 1:
        return "handle", t
    return "busca", t


def texto_canais(canais: list[dict]) -> str:
    return ", ".join(f"{c['nome']} = {c['alvo']}" if c["nome"] != c["alvo"] else c["alvo"] for c in canais)


# ---------------------------------------------------------------- cache
def _arq(nome: str) -> Path:
    PASTA.mkdir(parents=True, exist_ok=True)
    return PASTA / (re.sub(r"[^\w.-]", "_", nome) + ".json")


def _ler(nome: str) -> dict | None:
    a = _arq(nome)
    try:
        return json.loads(a.read_text(encoding="utf-8")) if a.exists() else None
    except (OSError, ValueError):
        return None


def _gravar(nome: str, dados: dict) -> None:
    a = _arq(nome)
    tmp = a.with_suffix(".tmp")
    tmp.write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")
    tmp.replace(a)


# ---------------------------------------------------------------- API do YouTube
def chave(cfg: F.Cfg) -> str:
    return cfg.s("referencias", "youtube_chave").strip()


def explicar_erro(codigo: int, corpo: bytes | str) -> ErroYT:
    """Transforma a resposta de erro do Google numa explicação com o que fazer."""
    try:
        d = json.loads(corpo if isinstance(corpo, str) else corpo.decode("utf-8", "replace"))
        err = d.get("error") or {}
    except ValueError:
        err = {}
    motivos = {str(e.get("reason") or "") for e in (err.get("errors") or [])}
    motivos |= {str(x.get("reason") or "") for x in (err.get("details") or []) if isinstance(x, dict)}
    msg = str(err.get("message") or "")
    if motivos & {"accessNotConfigured", "SERVICE_DISABLED"} or "has not been used" in msg or "is disabled" in msg:
        return ErroYT("A API do YouTube ainda não está ligada no projeto dessa chave. Abra o link, confira se é o "
                      "mesmo projeto da chave, clique em ATIVAR e tente de novo (leva 1 minuto para valer).",
                      LINK_ATIVAR, "desligada")
    if motivos & {"API_KEY_SERVICE_BLOCKED"} or "are blocked" in msg:
        return ErroYT("Essa chave está limitada a outra API (a chave do Gemini não serve para o YouTube). "
                      "Crie uma chave nova em Credenciais e cole em Conexões › YouTube.", LINK_CREDENCIAIS, "bloqueada")
    if motivos & {"quotaExceeded", "dailyLimitExceeded", "rateLimitExceeded", "RATE_LIMIT_EXCEEDED"}:
        return ErroYT("A cota grátis do YouTube de hoje acabou (renova à meia-noite do horário do Pacífico, "
                      "umas 5 h da manhã aqui). Enquanto isso, mostro o que já estava salvo.", "", "cota")
    if motivos & {"API_KEY_INVALID", "keyInvalid"} or "API key not valid" in msg or "API key expired" in msg:
        return ErroYT("A chave do YouTube não é válida (copiou inteira?). Confira em Conexões › YouTube.",
                      LINK_CREDENCIAIS, "invalida")
    if codigo == 404 or motivos & {"channelNotFound", "notFound"}:
        return ErroYT("O YouTube não achou esse canal.", "", "nao_achou")
    return ErroYT(f"O YouTube respondeu com erro {codigo}" + (f": {msg[:160]}" if msg else "."), "", "outro")


def _get(caminho: str, params: dict, cfg: F.Cfg, k: str = "") -> dict:
    k = k or chave(cfg)
    if not k:
        raise ErroYT("Falta a chave da API do YouTube (grátis). Veja o passo a passo em Conexões › YouTube.",
                     LINK_CREDENCIAIS, "sem_chave")
    url = API + caminho + "?" + urllib.parse.urlencode({**params, "key": k})
    try:
        return F.http_json(url, timeout=25)
    except urllib.error.HTTPError as e:
        try:
            corpo = e.read()
        except Exception:  # noqa: BLE001
            corpo = b""
        raise explicar_erro(e.code, corpo) from None
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise ErroYT(f"Não consegui falar com o YouTube (sem internet?): {e}", "", "rede") from None


def testar_chave(k: str) -> tuple[bool, str]:
    """1 unidade da cota: procura o próprio canal do YouTube."""
    try:
        d = _get("channels", {"part": "snippet", "forHandle": "@YouTube"}, F.carregar_cfg(), k)
    except ErroYT as e:
        return False, str(e)
    if d.get("items"):
        return True, "Funcionou! A aba Mais vistos já pode buscar os vídeos (grátis: 10.000 unidades por dia)."
    return True, "A chave respondeu. A aba Mais vistos já pode buscar."


def segundos_iso(dur: str) -> int:
    """PT1M5S -> 65; P1DT2H -> 93600."""
    m = re.fullmatch(r"P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+(?:\.\d+)?)S)?)?", dur or "")
    if not m:
        return 0
    d, h, mi, s = (float(x) if x else 0.0 for x in m.groups())
    return int(d * 86400 + h * 3600 + mi * 60 + s)


def resolver_canal(canal: dict, cfg: F.Cfg) -> dict:
    """-> {"id", "titulo", "handle", "foto", "inscritos", "videos"} (guardado para sempre; inscritos por 7 dias)."""
    cache = _ler("canais") or {}
    chave_cache = canal["alvo"].lower()
    c = cache.get(chave_cache)
    com_chave = bool(chave(cfg))
    if c and time.time() - c.get("t", 0) < 7 * 86400 and (c.get("via") == "api" or not com_chave):
        return c                                      # (o que veio sem chave não tem inscritos: com chave, refaz)
    tipo, valor = tipo_alvo(canal["alvo"])
    partes = "snippet,statistics"
    try:
        if com_chave:
            d: dict = {}
            if tipo == "id":
                d = _get("channels", {"part": partes, "id": valor}, cfg)
            elif tipo == "handle":
                d = _get("channels", {"part": partes, "forHandle": valor}, cfg)
            if not d.get("items"):                    # nome do canal (ou @ que mudou): busca (100 unidades)
                s = _get("search", {"part": "snippet", "type": "channel", "maxResults": 1,
                                    "q": canal["nome"] if tipo != "busca" else valor}, cfg)
                ids = [it["id"]["channelId"] for it in s.get("items", []) if it.get("id", {}).get("channelId")]
                if not ids:
                    raise ErroYT(f"Não achei o canal \"{canal['nome']}\" no YouTube.", "", "nao_achou")
                d = _get("channels", {"part": partes, "id": ids[0]}, cfg)
            if not d.get("items"):
                raise ErroYT(f"Não achei o canal \"{canal['nome']}\" no YouTube.", "", "nao_achou")
            it = d["items"][0]
            sn, st = it.get("snippet", {}), it.get("statistics", {})
            c = {"id": it["id"], "titulo": sn.get("title") or canal["nome"], "handle": sn.get("customUrl", ""),
                 "foto": ((sn.get("thumbnails") or {}).get("default") or {}).get("url", ""),
                 "inscritos": int(st.get("subscriberCount") or 0), "videos": int(st.get("videoCount") or 0)}
        else:
            c = _resolver_sem_chave(canal, tipo, valor)
    except ErroYT:
        if c:                                         # sem cota / sem internet: usa o que já sabia
            return c
        raise
    c["t"] = time.time()
    c["via"] = "api" if com_chave else "pagina"
    cache[chave_cache] = c
    _gravar("canais", cache)
    return c


NAVEGADOR = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
             "Chrome/131.0.0.0 Safari/537.36")


def _baixar_texto(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": NAVEGADOR, "Accept-Language": "pt-BR,pt;q=0.9",
                                               "Cookie": "CONSENT=YES+1"})
    try:
        with urllib.request.urlopen(req, timeout=25) as r:
            return r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        raise ErroYT(f"O YouTube respondeu com erro {e.code}.", "", "outro") from None
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise ErroYT(f"Não consegui falar com o YouTube (sem internet?): {e}", "", "rede") from None


def _resolver_sem_chave(canal: dict, tipo: str, valor: str) -> dict:
    if tipo == "id":
        return {"id": valor, "titulo": canal["nome"], "handle": "", "foto": "", "inscritos": 0, "videos": 0}
    if tipo != "handle":
        raise ErroYT(f"Sem a chave do YouTube só dá para usar o @ ou o link do canal (\"{canal['nome']}\").",
                     LINK_CREDENCIAIS, "sem_chave")
    html = _baixar_texto("https://www.youtube.com/" + urllib.parse.quote(valor, safe="@._-"))
    m = (re.search(r'<link rel="canonical" href="https://www\.youtube\.com/channel/(UC[\w-]{22})"', html)
         or re.search(r'"externalId":"(UC[\w-]{22})"', html) or re.search(r'"channelId":"(UC[\w-]{22})"', html))
    if not m:
        raise ErroYT(f"Não achei o canal {valor} no YouTube.", "", "nao_achou")
    t = re.search(r'<meta property="og:title" content="([^"]+)"', html)
    return {"id": m.group(1), "titulo": (t.group(1) if t else canal["nome"]), "handle": valor, "foto": "",
            "inscritos": 0, "videos": 0}


def _video(it: dict, canal: dict) -> dict:
    sn, st, cd = it.get("snippet", {}), it.get("statistics", {}), it.get("contentDetails", {})
    seg = segundos_iso(cd.get("duration", ""))
    vid = it["id"] if isinstance(it.get("id"), str) else it.get("id", {}).get("videoId", "")
    curto = 0 < seg <= 180
    thumbs = sn.get("thumbnails") or {}
    return {"id": vid, "titulo": html.unescape(sn.get("title", "")),
            "publicado": sn.get("publishedAt", ""), "views": int(st.get("viewCount") or 0),
            "likes": int(st.get("likeCount") or 0), "comentarios": int(st.get("commentCount") or 0),
            "duracao": seg, "short": curto, "canal": canal.get("titulo", ""), "canal_id": canal.get("id", ""),
            "thumb": (thumbs.get("medium") or thumbs.get("high") or {}).get("url")
            or f"https://i.ytimg.com/vi/{vid}/mqdefault.jpg",
            "url": (f"https://www.youtube.com/shorts/{vid}" if curto else f"https://www.youtube.com/watch?v={vid}")}


def mais_vistos_api(canal: dict, periodo: str, so_shorts: bool, cfg: F.Cfg) -> list[dict]:
    """search.list (100 unidades) + videos.list (1 unidade)."""
    params: dict[str, Any] = {"part": "snippet", "channelId": canal["id"], "order": "viewCount", "type": "video",
                              "maxResults": 25}
    if so_shorts:
        params["videoDuration"] = "short"             # menos de 4 minutos (os Shorts têm até 3)
    dias = PERIODOS.get(periodo, 0)
    if dias:
        params["publishedAfter"] = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=dias)).strftime(
            "%Y-%m-%dT%H:%M:%SZ")
    s = _get("search", params, cfg)
    ids = [it["id"]["videoId"] for it in s.get("items", []) if (it.get("id") or {}).get("videoId")]
    if not ids:
        return []
    v = _get("videos", {"part": "snippet,statistics,contentDetails", "id": ",".join(ids)}, cfg)
    vids = [_video(it, canal) for it in v.get("items", [])]
    if so_shorts:
        vids = [x for x in vids if x["short"]] or vids
    return sorted(vids, key=lambda x: -x["views"])


NS = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015",
      "media": "http://search.yahoo.com/mrss/"}


def ler_feed(xml: str, canal: dict, so_shorts: bool) -> list[dict]:
    raiz = ET.fromstring(xml)
    vids = []
    for e in raiz.findall("a:entry", NS):
        vid = (e.findtext("yt:videoId", "", NS) or "").strip()
        if not vid:
            continue
        g = e.find("media:group", NS)
        stats = g.find("media:community/media:statistics", NS) if g is not None else None
        nota = g.find("media:community/media:starRating", NS) if g is not None else None
        link = (e.find("a:link", NS).get("href", "") if e.find("a:link", NS) is not None else "")
        curto = so_shorts or "/shorts/" in link
        vids.append({"id": vid, "titulo": e.findtext("a:title", "", NS), "publicado": e.findtext("a:published", "", NS),
                     "views": int((stats.get("views") if stats is not None else 0) or 0),
                     "likes": int((nota.get("count") if nota is not None else 0) or 0), "comentarios": 0,
                     "duracao": 0, "short": curto, "canal": canal.get("titulo", ""), "canal_id": canal.get("id", ""),
                     "thumb": f"https://i.ytimg.com/vi/{vid}/mqdefault.jpg",
                     "url": f"https://www.youtube.com/shorts/{vid}" if curto else f"https://www.youtube.com/watch?v={vid}"})
    return sorted(vids, key=lambda x: -x["views"])


def recentes_sem_chave(canal: dict, so_shorts: bool) -> list[dict]:
    """O feed público: os 15 mais recentes (a playlist UUSH… são só os Shorts do canal)."""
    base = "https://www.youtube.com/feeds/videos.xml?"
    if so_shorts:
        try:
            vids = ler_feed(_baixar_texto(base + "playlist_id=UUSH" + canal["id"][2:]), canal, True)
            if vids:
                return vids
        except (ErroYT, ET.ParseError):
            pass
    return ler_feed(_baixar_texto(base + "channel_id=" + canal["id"]), canal, False)


def buscar(periodo: str = "sempre", so_shorts: bool = True, forcar: bool = False, cfg: F.Cfg | None = None,
           passo: Any = None) -> dict:
    """Atualiza os canais (respeitando o cache de 24 h). Devolve {"ok": n, "erros": [...]}."""
    cfg = cfg or F.carregar_cfg()
    periodo = periodo if periodo in PERIODOS else "sempre"
    com_chave = bool(chave(cfg))
    erros: list[dict] = []
    ok = 0
    canais = ler_canais(cfg)
    for i, c in enumerate(canais, 1):
        if passo:
            passo(f"{c['nome']} ({i}/{len(canais)})…")
        nome = _nome_cache(c, periodo, so_shorts, com_chave)
        antigo = _ler(nome)
        if antigo and not forcar and time.time() - antigo.get("t", 0) < VALIDADE:
            ok += 1
            continue
        try:
            info = resolver_canal(c, cfg)
            vids = mais_vistos_api(info, periodo, so_shorts, cfg) if com_chave else recentes_sem_chave(info, so_shorts)
            _gravar(nome, {"t": time.time(), "canal": info, "videos": vids, "fonte": "api" if com_chave else "feed"})
            ok += 1
        except ErroYT as e:
            erros.append({"canal": c["nome"], "erro": str(e), "link": e.link, "tipo": e.tipo})
            if e.tipo in ("cota", "desligada", "bloqueada", "invalida", "sem_chave", "rede"):
                break                                 # o mesmo erro vai se repetir nos outros canais
    _gravar("ultima_busca", {"t": time.time(), "erros": erros, "com_chave": com_chave})
    return {"ok": ok, "erros": erros}


def _nome_cache(c: dict, periodo: str, so_shorts: bool, com_chave: bool) -> str:
    if not com_chave:
        return f"feed_{c['alvo']}_{'s' if so_shorts else 't'}"
    return f"api_{c['alvo']}_{periodo}_{'s' if so_shorts else 't'}"


def dados(periodo: str = "sempre", so_shorts: bool = True, cfg: F.Cfg | None = None) -> dict:
    """O que a aba mostra (só do cache: não usa a internet)."""
    cfg = cfg or F.carregar_cfg()
    periodo = periodo if periodo in PERIODOS else "sempre"
    com_chave = bool(chave(cfg))
    canais = []
    todos: list[dict] = []
    falta = False
    for c in ler_canais(cfg):
        d = _ler(_nome_cache(c, periodo, so_shorts, com_chave))
        if not d:
            falta = True
            canais.append({"nome": c["nome"], "alvo": c["alvo"], "videos": [], "info": None, "quando": 0})
            continue
        if time.time() - d.get("t", 0) >= VALIDADE:
            falta = True
        canais.append({"nome": c["nome"], "alvo": c["alvo"], "info": d.get("canal"), "videos": d.get("videos", []),
                       "quando": d.get("t", 0), "fonte": d.get("fonte", "")})
        todos += d.get("videos", [])
    ub = _ler("ultima_busca") or {}
    erros = ub.get("erros", []) if time.time() - ub.get("t", 0) < 3600 and ub.get("com_chave") == com_chave else []
    return {"com_chave": com_chave, "periodo": periodo, "so_shorts": so_shorts, "canais": canais, "erros": erros,
            "texto_canais": texto_canais(ler_canais(cfg)), "precisa_atualizar": falta,
            "analise": analisar(todos), "ia": _ler("analise_ia") or {},
            "links": {"ativar": LINK_ATIVAR, "credenciais": LINK_CREDENCIAIS}}


# ---------------------------------------------------------------- o que os mais vistos têm em comum
PARADAS = set("""a à ao aos as às até com como da das de do dos e é ela ele eles elas em entre era essa esse esta este eu
foi há isso isto já lhe mais mas me mesmo meu minha muito na nas não nem no nos num numa o os ou para pela pelo
pelos pelas por porque pra pro qual quando que quem se sem ser seu sua são só também te tem tinha um uma uns umas
você vocês vai ver veja ter sobre aqui ali assim depois antes ainda onde nunca sempre todo toda todos todas the of
and to in is on for with shorts short shortsvideo viral fyp parte part vs x""".split())
EMOJI = re.compile("[\U0001F300-\U0001FAFF☀-➿]")


def _palavras(titulo: str) -> list[str]:
    t = re.sub(r"#\w+", " ", titulo)
    return [w for w in re.findall(r"[a-zà-ú0-9]+", t.lower()) if len(w) >= 4 and w not in PARADAS
            and not w.isdigit()]


def analisar(videos: list[dict]) -> dict:
    """Números simples sobre os mais vistos (sem IA)."""
    vids = [v for v in videos if v.get("views")]
    if len(vids) < 3:
        return {}
    vids.sort(key=lambda v: -v["views"])
    topo = vids[:max(10, len(vids) // 2)]               # a metade de cima (pelo menos 10)
    n = len(topo)
    pct = lambda cond: round(100 * sum(1 for v in topo if cond(v)) / n)  # noqa: E731
    durs = [v["duracao"] for v in topo if v.get("duracao")]
    pal = Counter(w for v in topo for w in set(_palavras(v["titulo"])))
    aberturas = Counter(" ".join(re.findall(r"[a-zà-ú]+", re.sub(r"#\w+", "", v["titulo"]).lower())[:2])
                        for v in topo)
    dias: Counter = Counter()
    horas: Counter = Counter()
    for v in topo:
        try:
            quando = dt.datetime.fromisoformat(v["publicado"].replace("Z", "+00:00")).astimezone(BRT)
        except (ValueError, AttributeError):
            continue
        dias[DIAS_SEMANA[quando.weekday()]] += 1
        horas[quando.hour] += 1
    eng = [v["likes"] / v["views"] for v in topo if v.get("likes") and v["views"] > 1000]
    r: dict[str, Any] = {
        "n": len(vids), "base": n,
        "mediana_views": int(statistics.median([v["views"] for v in topo])),
        "duracao": int(statistics.median(durs)) if durs else 0,
        "shorts": pct(lambda v: v.get("short")),
        "pergunta": pct(lambda v: "?" in v["titulo"]),
        "numero": pct(lambda v: bool(re.search(r"\d", re.sub(r"#\w+", "", v["titulo"])))),
        "maiusculas": pct(lambda v: bool(re.search(r"\b[A-ZÀ-Ú]{4,}\b", v["titulo"]))),
        "emoji": pct(lambda v: bool(EMOJI.search(v["titulo"]))),
        "voce": pct(lambda v: bool(re.search(r"\bvoc[eê]s?\b", v["titulo"], re.I))),
        "tamanho": int(statistics.median([len(re.sub(r"#\w+", "", v["titulo"]).strip()) for v in topo])),
        "palavras": [[w, c] for w, c in pal.most_common(14) if c >= 2],
        "aberturas": [[a, c] for a, c in aberturas.most_common(6) if c >= 2 and a],
        "dias": [[d, c] for d, c in dias.most_common(3)],
        "horas": [[h, c] for h, c in horas.most_common(3)],
        "curtidas": round(100 * statistics.median(eng), 1) if eng else 0,
    }
    dicas = []
    if r["duracao"]:
        dicas.append(f"A duração típica dos que mais deram certo é {r['duracao']} s.")
    if r["pergunta"] >= 30:
        dicas.append(f"{r['pergunta']}% dos títulos são perguntas: a pessoa entra para saber a resposta.")
    if r["voce"] >= 25:
        dicas.append(f"{r['voce']}% falam direto com quem assiste (\"você\").")
    if r["numero"] >= 30:
        dicas.append(f"{r['numero']}% têm um número no título (anos, quantidades, recordes).")
    if r["maiusculas"] >= 30:
        dicas.append(f"{r['maiusculas']}% destacam uma palavra em MAIÚSCULAS.")
    if r["tamanho"]:
        dicas.append(f"Títulos curtos: ~{r['tamanho']} letras na metade de cima.")
    if r["dias"]:
        dicas.append(f"Dia que mais aparece entre os campeões: {r['dias'][0][0]}.")
    r["dicas"] = dicas
    return r


# ---------------------------------------------------------------- a IA olha os padrões
def prompt_padroes(videos: list[dict], modo: str = "fatos", n: int = 8, existentes: list[str] | None = None) -> str:
    modo = F.modo_valido(modo)
    vids = sorted([v for v in videos if v.get("views")], key=lambda v: -v["views"])[:60]
    linhas = "\n".join(f"- {v['titulo']} | {v['views']:,} views".replace(",", ".")
                       + (f" | {v['duracao']} s" if v.get("duracao") else "") + f" | {v.get('canal', '')}"
                       for v in vids)
    if modo == "ciencia":                         # 3.3 (item 24)
        alvo = ('a parte "Ciência" do perfil: curiosidades científicas reais do dia a dia (corpo, mente, química, '
                "física, animais e espaço), explicadas com humor por dois bonecos num laboratório")
    elif modo == "hipoteticos":
        alvo = ('a parte "E se...?" do perfil: situações hipotéticas e curiosas explicadas com ciência de verdade, '
                "com humor, memes e dois bonecos conversando")
    else:
        alvo = ("um perfil \"dark\" (sem mostrar o rosto) de curiosidades sombrias, mistérios reais, lugares "
                "abandonados, história e jogos, sempre com fatos verdadeiros e documentados")
    ja = "\n".join(f"- {t}" for t in (existentes or [])[:80]) or "- (nenhuma)"
    return (
        "Você é estrategista de vídeos curtos (YouTube Shorts, TikTok e Reels) no Brasil.\n"
        "Estes são os vídeos MAIS VISTOS de canais grandes de curiosidades (título | views | duração | canal):\n"
        f"{linhas}\n\n"
        "Tarefa:\n"
        "1) padroes: 5 a 7 frases curtas sobre o que esses campeões têm em comum (tema, promessa do título, "
        "emoção, formato, duração). Seja específico, nada genérico.\n"
        "2) modelos: 5 modelos de título que se repetem, com lacunas entre colchetes "
        "(ex.: \"O que acontece se você [ação extrema]?\").\n"
        f"3) ideias: {n} ideias NOVAS para {alvo}, aplicando esses padrões SEM copiar os temas dos vídeos acima.\n"
        "   - titulo: até 45 caracteres; gancho: a 1ª frase falada (até 15 palavras); por_que: qual padrão usa;\n"
        "   - wiki: o título EXATO de um artigo da Wikipédia que comprova o assunto (fatos reais, nada inventado).\n"
        "   - Não repita estas ideias, que já existem:\n"
        f"{ja}\n\n"
        "Responda SOMENTE com JSON válido, neste formato:\n"
        '{"padroes": ["..."], "modelos": ["..."], "ideias": [{"titulo": "...", "gancho": "...", "por_que": "...", '
        '"wiki": "..."}]}\n')


def analisar_com_ia(periodo: str, so_shorts: bool, modo: str, cfg: F.Cfg, passo: Any = None) -> dict:
    import fabrica_ia as IA
    d = dados(periodo, so_shorts, cfg)
    videos = [v for c in d["canais"] for v in c["videos"]]
    if len(videos) < 5:
        raise F.ErroUsuario("Busque os vídeos primeiro (botão Atualizar): ainda não tenho vídeos para analisar.")
    if passo:
        passo("a IA está olhando os títulos campeões…")
    existentes = [t["titulo"] for t in IA.carregar_temas()["temas"]]
    texto = IA.chamar_ia(prompt_padroes(videos, modo, 8, existentes), cfg, json_saida=True, max_tokens=4096)
    j = IA._bloco_json(texto)
    if not isinstance(j, dict):
        raise F.ErroUsuario("A IA não respondeu no formato esperado. Tente de novo.")
    ideias = [x for x in IA.interpretar_temas(json.dumps({"ideias": j.get("ideias") or []}, ensure_ascii=False))
              if x.get("titulo")]
    for x in ideias:
        x["modo"] = F.modo_valido(modo)
    r = {"t": time.time(), "modo": F.modo_valido(modo), "periodo": periodo, "so_shorts": so_shorts,
         "padroes": [str(x) for x in (j.get("padroes") or []) if str(x).strip()][:8],
         "modelos": [str(x) for x in (j.get("modelos") or []) if str(x).strip()][:6], "ideias": ideias[:12]}
    _gravar("analise_ia", r)
    return r


def adicionar_ideias(ideias: list[dict], cfg: F.Cfg, conferir: bool = True) -> list[dict]:
    """As ideias que você escolheu entram na aba Ideias (com a fonte conferida na Wikipédia)."""
    import fabrica_ia as IA
    novos = [{k: str(x.get(k) or "") for k in ("titulo", "gancho", "por_que", "wiki", "modo", "serie")}
             for x in ideias if str(x.get("titulo") or "").strip()]
    if not novos:
        raise F.ErroUsuario("Escolha pelo menos uma ideia.")
    if conferir:
        try:
            IA.conferir_fontes(novos, cfg)
        except Exception:  # noqa: BLE001 — sem internet: entram sem a marca de fonte
            pass
    banco = IA.carregar_temas()
    entraram = IA.adicionar_temas(banco, novos, "referencias")
    for t in entraram:
        orig = next((x for x in novos if x["titulo"].strip().lower() == t["titulo"].strip().lower()), None)
        if orig:
            t["fonte"], t["conferido"] = orig.get("fonte", ""), orig.get("conferido", "")
            t["wiki"] = orig.get("wiki", t.get("wiki", ""))
    IA.salvar_temas(banco)
    # tira da lista da análise as que já foram
    r = _ler("analise_ia")
    if r:
        tits = {t["titulo"].strip().lower() for t in entraram} | {x["titulo"].strip().lower() for x in novos}
        r["ideias"] = [x for x in r.get("ideias", []) if x.get("titulo", "").strip().lower() not in tits]
        _gravar("analise_ia", r)
    return entraram
