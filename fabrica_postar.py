#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
==================================================================
  FÁBRICA DARK — postar sozinho (v1.9)

  YouTube (oficial, API do YouTube): o vídeo sobe como "privado com data marcada" (publishAt) e o próprio
    YouTube publica na hora do horário do Cronograma, mesmo com o computador desligado. A Fábrica só
    precisa estar aberta em algum momento antes (por padrão, nas 24 h antes do horário).
  Instagram (beta, API oficial do Instagram com Facebook Login for Business): conta profissional ligada a
    uma página do Facebook. O Instagram não deixa marcar a hora pela API: a Fábrica publica quando chega o
    horário (precisa estar aberta naquela hora; se não estiver, fica o lembrete de sempre).
  TikTok: a API pública só deixa postar vídeo PRIVADO para quem não passou pela auditoria do TikTok. Por isso
    continua o lembrete do Cronograma + o agendador do TikTok Studio (até 10 dias antes).

  3.3: cada canal tem as suas contas (Umbra = as de sempre; Minuto Periódico = "canais" > "minuto" em contas.json).
  Um vídeo animado nunca é enviado pela conta do Umbra, e vice-versa; canal sem conta ligada fica só no lembrete.

  As senhas de acesso (tokens) ficam em contas.json, na pasta da Fábrica. NÃO compartilhe esse arquivo.
  O que já foi enviado fica em postagens.json (para nunca subir o mesmo vídeo duas vezes).
==================================================================
"""
from __future__ import annotations

import base64
import datetime as dt
import hashlib
import json
import re
import secrets
import threading
import time
import traceback
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any, Callable

import fabrica as F

ARQ_CONTAS = F.BASE / "contas.json"
ARQ_POSTAGENS = F.BASE / "postagens.json"
_TRAVA = threading.RLock()
_TRAVA_ENVIO = threading.Lock()          # um envio por vez
AVISAR: list[Callable[[str, str], None] | None] = [None]
REDES_AUTO = ("youtube", "instagram")

YT_AUTH = "https://accounts.google.com/o/oauth2/v2/auth"
YT_TOKEN = "https://oauth2.googleapis.com/token"
YT_API = "https://www.googleapis.com/youtube/v3/"
YT_UPLOAD = "https://www.googleapis.com/upload/youtube/v3/videos"
YT_ESCOPOS = "https://www.googleapis.com/auth/youtube.upload https://www.googleapis.com/auth/youtube.readonly"
YT_ESCOPO_ANALISES = "https://www.googleapis.com/auth/yt-analytics.readonly"     # 3.3: revisão de 48 h (opcional)
YT_ANALISES = "https://youtubeanalytics.googleapis.com/v2/reports"
GRAPH = "https://graph.facebook.com/v25.0/"
PEDACO = 8 * 1024 * 1024                  # múltiplo de 256 KB (exigência do YouTube)
TIKTOK_STUDIO = "https://www.tiktok.com/tiktokstudio/upload"


class ErroPostagem(F.ErroUsuario):
    pass


def _avisar(texto: str, tipo: str = "info") -> None:
    try:
        if AVISAR[0]:
            AVISAR[0](texto, tipo)
        else:
            F.msg(texto, tipo)
    except Exception:  # noqa: BLE001
        pass


# ======================================================================
#  Arquivos
# ======================================================================
def _ler_json(arq: Path) -> dict:
    try:
        d = json.loads(arq.read_text(encoding="utf-8")) if arq.exists() else {}
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _gravar_json(arq: Path, d: dict) -> None:
    tmp = arq.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(arq)


def carregar_contas() -> dict:
    with _TRAVA:
        d = _ler_json(ARQ_CONTAS)
        d.setdefault("youtube", {})
        d.setdefault("instagram", {})
        return d


def salvar_contas(d: dict) -> None:
    with _TRAVA:
        _gravar_json(ARQ_CONTAS, d)


def _conta(rede: str, do_canal: str = "umbra", contas: dict | None = None) -> dict:
    """3.3: a conta de uma rede num canal (o Umbra usa as de sempre; os outros ficam em "canais")."""
    c = contas if contas is not None else carregar_contas()
    if do_canal == "umbra" or do_canal not in F.CANAIS:
        return c.get(rede) or {}
    return ((c.get("canais") or {}).get(do_canal) or {}).get(rede) or {}


def _mexer_contas(rede: str, do_canal: str = "umbra", **campos: Any) -> dict:
    with _TRAVA:
        d = carregar_contas()
        if do_canal == "umbra" or do_canal not in F.CANAIS:
            alvo = d[rede]
        else:
            alvo = d.setdefault("canais", {}).setdefault(do_canal, {}).setdefault(rede, {})
        alvo.update(campos)
        salvar_contas(d)
        return alvo


def canal_do_video(video: Path) -> str:
    """3.3: o canal do vídeo (pelo modo): a conta usada para enviar é sempre a desse canal."""
    return F.canal_do_modo(F.modo_do_arquivo(video))


def carregar_postagens() -> dict:
    with _TRAVA:
        return _ler_json(ARQ_POSTAGENS)


def registrar(video: str, rede: str, **campos: Any) -> dict:
    with _TRAVA:
        d = carregar_postagens()
        reg = d.setdefault(video, {}).setdefault(rede, {})
        reg.update(campos)
        reg["atualizado"] = time.strftime("%Y-%m-%d %H:%M")
        _gravar_json(ARQ_POSTAGENS, d)
        return reg


def _mascara(v: str) -> str:
    return (v[:4] + "…" + v[-4:]) if len(v) > 12 else ("•" * len(v) if v else "")


# ======================================================================
#  HTTP
# ======================================================================
class _Sem308(urllib.request.HTTPRedirectHandler):
    """O YouTube responde 308 ("Resume Incomplete") no meio do envio: não é um redirecionamento."""
    def http_error_308(self, req, fp, code, msg, headers):  # noqa: ANN001, ANN201
        return None


_ABRIR = urllib.request.build_opener(_Sem308)


def _pedido(url: str, metodo: str = "GET", dados: bytes | None = None, cab: dict | None = None,
            timeout: int = 60) -> tuple[int, dict, bytes]:
    req = urllib.request.Request(url, data=dados, method=metodo, headers={"User-Agent": F.UA, **(cab or {})})
    with _ABRIR.open(req, timeout=timeout) as r:
        return r.status, dict(r.headers), r.read()


def _json_ou_erro(e: urllib.error.HTTPError) -> dict:
    try:
        return json.loads(e.read().decode("utf-8", "replace"))
    except Exception:  # noqa: BLE001
        return {}


def _form(url: str, campos: dict) -> dict:
    try:
        _, _, corpo = _pedido(url, "POST", urllib.parse.urlencode(campos).encode(),
                              {"Content-Type": "application/x-www-form-urlencoded"})
        return json.loads(corpo)
    except urllib.error.HTTPError as e:
        j = _json_ou_erro(e)
        j.setdefault("_codigo", e.code)
        return j


# ======================================================================
#  YouTube: entrar com o Google (OAuth para apps de computador, com PKCE)
# ======================================================================
_LOGIN: dict[str, Any] = {"estado": "", "verificador": "", "porta": 0, "servidor": None, "ate": 0.0,
                          "situacao": "", "erro": "", "canal": "umbra"}


def _pkce() -> tuple[str, str]:
    v = secrets.token_urlsafe(64)[:96]
    c = base64.urlsafe_b64encode(hashlib.sha256(v.encode()).digest()).rstrip(b"=").decode()
    return v, c


PAGINA_RETORNO = """<!doctype html><meta charset="utf-8"><title>Fábrica Dark</title>
<body style="font-family:Segoe UI,system-ui,sans-serif;background:#0b0a0f;color:#f3eef5;display:grid;place-items:center;height:100vh;margin:0">
<div style="text-align:center;max-width:460px"><div style="font-size:54px">{icone}</div><h2>{titulo}</h2>
<p style="color:#b9aebd;line-height:1.5">{texto}</p></div></body>"""


class _Retorno(BaseHTTPRequestHandler):
    def do_GET(self) -> None:  # noqa: N802
        q = {k: v[0] for k, v in urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query).items()}
        if "code" not in q and "error" not in q:
            self._responder(404, "", "", "")
            return
        if q.get("state") != _LOGIN["estado"]:
            self._responder(400, "⚠", "Pedido inválido", "Volte para a Fábrica e clique em Entrar com o Google de novo.")
            return
        if "error" in q:
            _LOGIN.update({"situacao": "erro", "erro": "você cancelou o login no Google" if q["error"] == "access_denied"
                           else f"o Google recusou ({q['error']})"})
            self._responder(200, "✕", "Login cancelado", "Pode fechar esta aba e voltar para a Fábrica.")
        else:
            try:
                _terminar_login_youtube(q["code"], f"http://127.0.0.1:{_LOGIN['porta']}/")
                self._responder(200, "✓", "YouTube conectado!",
                                "Pode fechar esta aba e voltar para a Fábrica Dark.")
            except Exception as e:  # noqa: BLE001
                _LOGIN.update({"situacao": "erro", "erro": str(e)})
                self._responder(200, "✕", "Não deu certo", str(e))
        threading.Thread(target=self.server.shutdown, daemon=True).start()

    def _responder(self, cod: int, icone: str, titulo: str, texto: str) -> None:
        corpo = PAGINA_RETORNO.format(icone=icone, titulo=titulo, texto=texto).encode("utf-8") if titulo else b""
        self.send_response(cod)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(corpo)))
        self.end_headers()
        self.wfile.write(corpo)

    def log_message(self, *a: Any) -> None:  # noqa: D401
        pass


def iniciar_login_youtube(cliente_id: str, cliente_segredo: str, do_canal: str = "umbra") -> str:
    """Guarda o cliente OAuth, abre um servidorzinho em 127.0.0.1 para receber a resposta do Google e devolve
    o endereço de login (a interface abre no navegador). 3.3: `do_canal` = de qual canal é a conta (o cliente do
    Google Cloud pode ser o mesmo dos dois canais)."""
    do_canal = do_canal if do_canal in F.CANAIS else "umbra"
    cliente_id, cliente_segredo = cliente_id.strip(), cliente_segredo.strip()
    conta = _conta("youtube", do_canal)
    base = _conta("youtube", "umbra")
    cliente_id = cliente_id or conta.get("cliente_id", "") or base.get("cliente_id", "")
    cliente_segredo = cliente_segredo or conta.get("cliente_segredo", "") or base.get("cliente_segredo", "")
    if not re.fullmatch(r"[\w.-]+\.apps\.googleusercontent\.com", cliente_id):
        raise ErroPostagem("O \"ID do cliente\" termina em .apps.googleusercontent.com. Copie de novo em "
                           "Google Cloud › Credenciais (tipo \"App para computador\").")
    if len(cliente_segredo) < 10:
        raise ErroPostagem("Cole também a \"Chave secreta do cliente\" (começa com GOCSPX-).")
    _mexer_contas("youtube", do_canal, cliente_id=cliente_id, cliente_segredo=cliente_segredo)
    srv = HTTPServer(("127.0.0.1", 0), _Retorno)       # (um login anterior para sozinho: o servidor dele saiu de _LOGIN)
    verificador, desafio = _pkce()
    _LOGIN.update({"estado": secrets.token_urlsafe(24), "verificador": verificador, "porta": srv.server_address[1],
                   "servidor": srv, "ate": time.time() + 600, "situacao": "esperando", "erro": "",
                   "canal": do_canal})

    def rodar() -> None:
        srv.timeout = 5
        while _LOGIN["servidor"] is srv and _LOGIN["situacao"] == "esperando" and time.time() < _LOGIN["ate"]:
            srv.handle_request()
        if _LOGIN["situacao"] == "esperando":
            _LOGIN.update({"situacao": "erro", "erro": "o tempo para entrar acabou (10 minutos). Tente de novo."})
        try:
            srv.server_close()
        except Exception:  # noqa: BLE001
            pass
    srv.shutdown = lambda: _LOGIN.update({"ate": 0})                     # type: ignore[method-assign]
    threading.Thread(target=rodar, daemon=True, name="login-youtube").start()
    return YT_AUTH + "?" + urllib.parse.urlencode({
        "client_id": cliente_id, "redirect_uri": f"http://127.0.0.1:{_LOGIN['porta']}/", "response_type": "code",
        "scope": YT_ESCOPOS + (" " + YT_ESCOPO_ANALISES if F.carregar_cfg().b("postagem", "ler_analises", False) else ""),
        "code_challenge": desafio, "code_challenge_method": "S256", "state": _LOGIN["estado"],
        "access_type": "offline", "prompt": "consent"})


def _terminar_login_youtube(codigo: str, redirect: str) -> None:
    do_canal = _LOGIN.get("canal") or "umbra"
    conta = _conta("youtube", do_canal)
    r = _form(YT_TOKEN, {"code": codigo, "client_id": conta.get("cliente_id", ""),
                         "client_secret": conta.get("cliente_segredo", ""), "redirect_uri": redirect,
                         "grant_type": "authorization_code", "code_verifier": _LOGIN["verificador"]})
    if not r.get("access_token"):
        desc = r.get("error_description") or r.get("error") or "resposta inesperada"
        if r.get("error") == "invalid_client":
            desc = "o ID ou a chave secreta do cliente não conferem (copie os dois do mesmo cliente)"
        raise ErroPostagem(f"O Google não liberou o acesso: {desc}")
    if not r.get("refresh_token"):
        raise ErroPostagem("O Google não mandou a autorização permanente. Remova o acesso em "
                           "myaccount.google.com/permissions e entre de novo.")
    _mexer_contas("youtube", do_canal, refresh=r["refresh_token"], acesso=r["access_token"],
                  expira=time.time() + int(r.get("expires_in") or 3600) - 60,
                  conectado_em=time.strftime("%Y-%m-%d %H:%M"), erro="", escopos=str(r.get("scope") or ""))
    try:
        canal = canal_youtube(do_canal)
    except Exception:  # noqa: BLE001
        canal = {}
    # 3.3 (passo 7, itens 5 e 6): a conta de um canal nunca pode ser o canal do outro (senão o vídeo iria para o canal errado)
    for c in F.CANAIS:
        if c != do_canal and canal.get("id") and (_conta("youtube", c).get("canal") or {}).get("id") == canal["id"]:
            _mexer_contas("youtube", do_canal, refresh="", acesso="", canal={},
                          erro=f"Você entrou com o canal do {F.CANAIS[c]['rotulo']}. Clique em Entrar com o Google de "
                               f"novo e escolha o canal do {F.CANAIS[do_canal]['rotulo']} na lista do Google.")
            raise ErroPostagem(f"esse é o canal do {F.CANAIS[c]['rotulo']}: entre de novo e escolha o canal do "
                               f"{F.CANAIS[do_canal]['rotulo']}.")
    _mexer_contas("youtube", do_canal, canal=canal)
    _LOGIN.update({"situacao": "ok", "erro": ""})


def situacao_login() -> dict:
    return {"situacao": _LOGIN["situacao"], "erro": _LOGIN["erro"]}


def token_youtube(do_canal: str = "umbra") -> str:
    conta = _conta("youtube", do_canal)
    if not conta.get("refresh"):
        raise ErroPostagem("O YouTube" + ("" if do_canal == "umbra" else f" do {F.CANAIS[do_canal]['rotulo']}")
                           + " não está conectado (Conexões › Postar sozinho).")
    if conta.get("acesso") and time.time() < float(conta.get("expira") or 0):
        return conta["acesso"]
    r = _form(YT_TOKEN, {"client_id": conta.get("cliente_id", ""), "client_secret": conta.get("cliente_segredo", ""),
                         "refresh_token": conta["refresh"], "grant_type": "refresh_token"})
    if not r.get("access_token"):
        if r.get("error") in ("invalid_grant", "unauthorized_client"):
            msg = ("A conexão com o YouTube expirou. Entre com o Google de novo em Conexões. (Se acontece toda "
                   "semana: no Google Cloud, em Tela de consentimento OAuth, clique em PUBLICAR APP.)")
            _mexer_contas("youtube", do_canal, refresh="", acesso="", erro=msg)
            raise ErroPostagem(msg)
        raise ErroPostagem(f"O Google não renovou o acesso: {r.get('error_description') or r.get('error') or r}")
    _mexer_contas("youtube", do_canal, acesso=r["access_token"], expira=time.time() + int(r.get("expires_in") or 3600) - 60)
    return r["access_token"]


def _yt_get(caminho: str, params: dict, do_canal: str = "umbra") -> dict:
    tok = token_youtube(do_canal)
    try:
        _, _, corpo = _pedido(YT_API + caminho + "?" + urllib.parse.urlencode(params),
                              cab={"Authorization": f"Bearer {tok}"}, timeout=30)
        return json.loads(corpo)
    except urllib.error.HTTPError as e:
        raise ErroPostagem(_erro_youtube(e.code, _json_ou_erro(e))) from None


def analises_youtube(video_id: str, inicio: str, fim: str, canal: str = "") -> dict:
    """3.3 (item 32): views e duração média de um vídeo entre duas datas (AAAA-MM-DD), pela API de análises do
    YouTube. Precisa da permissão de leitura das análises ([postagem] ler_analises e entrar de novo).
    "Quantos continuaram assistindo" e o segundo da queda não existem na API: esses a pessoa digita."""
    conta = _conta("youtube", canal or "umbra")
    if "yt-analytics" not in str(conta.get("escopos") or ""):
        raise ErroPostagem("a Fábrica ainda não pode ler as análises do YouTube: em Conexões, ligue \"Ler as análises "
                           "(revisão de 48 h)\" e entre com o Google de novo (no Google Cloud, ative também a "
                           "YouTube Analytics API). Enquanto isso, digite os números do Studio.")
    tok = token_youtube(canal or "umbra")
    url = YT_ANALISES + "?" + urllib.parse.urlencode({
        "ids": "channel==MINE", "startDate": inicio, "endDate": fim, "filters": f"video=={video_id}",
        "metrics": "views,averageViewDuration,averageViewPercentage"})
    try:
        _, _, corpo = _pedido(url, cab={"Authorization": f"Bearer {tok}"}, timeout=30)
        dados = json.loads(corpo)
    except urllib.error.HTTPError as e:
        j = _json_ou_erro(e)
        if e.code == 403 and "accessNotConfigured" in json.dumps(j):
            raise ErroPostagem("a YouTube Analytics API não está ativada no projeto do Google Cloud (ative e tente de "
                               "novo).") from None
        raise ErroPostagem(_erro_youtube(e.code, j)) from None
    linhas = dados.get("rows") or []
    if not linhas:
        return {"views": 0, "media": None, "porcentagem": None}
    v, m, pct = (linhas[0] + [None, None, None])[:3]
    return {"views": int(v or 0), "media": float(m) if m is not None else None,
            "porcentagem": float(pct) if pct is not None else None}


def canal_youtube(do_canal: str = "umbra") -> dict:
    d = _yt_get("channels", {"part": "snippet", "mine": "true"}, do_canal)
    if not d.get("items"):
        return {"id": "", "titulo": "(esta conta ainda não tem canal no YouTube)", "foto": ""}
    it = d["items"][0]
    sn = it.get("snippet", {})
    return {"id": it["id"], "titulo": sn.get("title", ""), "foto": ((sn.get("thumbnails") or {}).get("default") or {}).get("url", "")}


_ULTIMO_CANAL: dict[str, tuple[float, Any]] = {}       # 3.10: canal -> (lido em, último publicado/agendado)


def ultimo_no_canal(do_canal: str = "umbra", cache_s: int = 600) -> dt.datetime | None:
    """3.10: o horário do último vídeo do canal no YouTube (publicado, ou privado com publicação agendada),
    na hora local. Olha os 15 envios mais recentes. None = o canal ainda não tem vídeo."""
    agora = time.time()
    c = _ULTIMO_CANAL.get(do_canal)
    if c and agora - c[0] < cache_s:
        return c[1]
    ch = _yt_get("channels", {"part": "contentDetails", "mine": "true"}, do_canal)
    itens = ch.get("items") or []
    uploads = (((itens[0].get("contentDetails") or {}).get("relatedPlaylists") or {}).get("uploads")) if itens else ""
    melhor: dt.datetime | None = None
    if uploads:
        pl = _yt_get("playlistItems", {"part": "contentDetails", "playlistId": uploads, "maxResults": "15"}, do_canal)
        ids = [(it.get("contentDetails") or {}).get("videoId") for it in pl.get("items") or []]
        ids = [i for i in ids if i]
        if ids:
            vs = _yt_get("videos", {"part": "status,snippet", "id": ",".join(ids)}, do_canal)
            for v in vs.get("items") or []:
                st, sn = v.get("status") or {}, v.get("snippet") or {}
                if st.get("privacyStatus") == "private" and st.get("publishAt"):
                    quando = st["publishAt"]                   # agendado
                elif st.get("privacyStatus") == "public":
                    quando = sn.get("publishedAt") or ""
                else:
                    continue                                    # privado sem data ou não listado: não conta
                try:
                    d = dt.datetime.fromisoformat(str(quando).replace("Z", "+00:00")).astimezone().replace(tzinfo=None)
                except ValueError:
                    continue
                melhor = d if melhor is None or d > melhor else melhor
    _ULTIMO_CANAL[do_canal] = (agora, melhor)
    return melhor


def _erro_youtube(codigo: int, j: dict) -> str:
    err = j.get("error") if isinstance(j.get("error"), dict) else {}
    motivos = {str(x.get("reason") or "") for x in (err.get("errors") or [])}
    msg = str(err.get("message") or j.get("error_description") or "")
    if "uploadLimitExceeded" in motivos:
        return "o YouTube diz que o canal atingiu o limite de envios de hoje. Tenta de novo amanhã."
    if motivos & {"quotaExceeded", "dailyLimitExceeded"}:
        return "a cota grátis da API do YouTube de hoje acabou (renova umas 5 h da manhã)."
    if motivos & {"youtubeSignupRequired"}:
        return "essa conta do Google ainda não tem canal no YouTube."
    if "accessNotConfigured" in motivos or "has not been used" in msg or "is disabled" in msg:
        return "a API do YouTube não está ativada no projeto do Google Cloud (passo 1 em Conexões)."
    if codigo == 401:
        return "o acesso ao YouTube expirou: entre com o Google de novo em Conexões."
    if motivos & {"invalidTitle"}:
        return "o título foi recusado pelo YouTube (sem < > e até 100 letras)."
    if motivos & {"invalidPublishAt"}:
        return "a data de publicação foi recusada (precisa ser no futuro)."
    return f"o YouTube respondeu {codigo}" + (f": {msg[:200]}" if msg else "")


# ======================================================================
#  YouTube: enviar
# ======================================================================
def _limpar_yt(t: str, maximo: int) -> str:
    t = re.sub(r"[<>]", "", t or "").strip()
    return t[:maximo].rstrip()


def textos_do_video(video: Path) -> dict:
    """Título, descrição e hashtags de cada rede (do _descricao.txt do vídeo)."""
    d = F.descricoes_do_video(video)
    titulo_padrao = video.stem.replace("_", " ").strip().capitalize()
    try:
        rot = F.P_ROTEIROS / f"{video.stem}.txt"
        if rot.exists():
            titulo_padrao = F.titulo_rapido(rot) or titulo_padrao
    except Exception:  # noqa: BLE001
        pass
    yt_desc = d.get("youtube_descricao") or d.get("instagram") or d.get("tiktok") or ""
    return {"youtube_titulo": d.get("youtube_titulo") or titulo_padrao, "youtube_descricao": yt_desc,
            "instagram": d.get("instagram") or d.get("tiktok") or titulo_padrao, "tiktok": d.get("tiktok", "")}


def _tags(*textos: str) -> list[str]:
    vistos, tags = set(), []
    for t in textos:
        for h in re.findall(r"#([\wÀ-ú]+)", t or ""):
            if h.lower() not in vistos and h.lower() not in ("shorts", "short"):
                vistos.add(h.lower())
                tags.append(h)
    out, total = [], 0
    for t in tags:
        if total + len(t) + 1 > 450:
            break
        out.append(t)
        total += len(t) + 1
    return out


def _sintetico(video: Path, cfg: F.Cfg) -> bool:
    modo = F.sem_acento(cfg.s("postagem", "youtube_sintetico", "auto")).lower()
    if modo in ("sim", "s", "true", "1"):
        return True
    if modo in ("nao", "n", "false", "0"):
        return False
    cred = F.arquivo_pronto(video.stem, "_creditos.txt")
    try:
        return cred.exists() and "gerada por IA" in F.ler_texto(cred)
    except Exception:  # noqa: BLE001
        return False


def corpo_youtube(video: Path, quando: dt.datetime | None, cfg: F.Cfg) -> dict:
    t = textos_do_video(video)
    try:                                       # 3.3: o título dentro das regras (até 50, sem #, sem "Você sabia")
        import fabrica_ia as IA
        import fabrica_direto as FD
        if FD.ligado(cfg):                     # 3.4.2: vídeo feito antes: o título sai sem a frase antes dos dois pontos
            prim = re.split(r"(?<=[.!?…])\s+", (t.get("youtube_descricao") or "").strip(), maxsplit=1)[0]
            t["youtube_titulo"] = FD.sem_prefixo(t["youtube_titulo"], prim) or t["youtube_titulo"]
        t["youtube_titulo"] = IA.validar_titulo(t["youtube_titulo"], None, usar_ia=False) or t["youtube_titulo"]
    except Exception:  # noqa: BLE001
        pass
    titulo = _limpar_yt(t["youtube_titulo"], 100) or video.stem[:100]
    corpo: dict[str, Any] = {
        "snippet": {"title": titulo, "description": _limpar_yt(t["youtube_descricao"], 4900),
                    "tags": _tags(t["youtube_descricao"], t["youtube_titulo"], t["instagram"]),
                    "categoryId": cfg.s("postagem", "youtube_categoria", "27") or "27",
                    "defaultLanguage": "pt-BR", "defaultAudioLanguage": "pt-BR"},
        "status": {"privacyStatus": "public", "selfDeclaredMadeForKids": False,
                   "containsSyntheticMedia": _sintetico(video, cfg)}}
    if quando is not None:
        utc = quando.astimezone(dt.timezone.utc) if quando.tzinfo is None else quando.astimezone(dt.timezone.utc)
        corpo["status"]["privacyStatus"] = "private"
        corpo["status"]["publishAt"] = utc.strftime("%Y-%m-%dT%H:%M:%S.000Z")
    return corpo


def _offset_atual(sessao: str, tam: int) -> int | None:
    """Pergunta ao YouTube quanto do arquivo já chegou (None = já terminou)."""
    try:
        _pedido(sessao, "PUT", b"", {"Content-Length": "0", "Content-Range": f"bytes */{tam}"}, timeout=60)
        return None
    except urllib.error.HTTPError as e:
        if e.code == 308:
            rng = e.headers.get("Range") or ""
            m = re.search(r"bytes=0-(\d+)", rng)
            return int(m.group(1)) + 1 if m else 0
        raise


def enviar_youtube(video: Path, quando: dt.datetime | None, cfg: F.Cfg | None = None,
                   passo: Callable[[str], None] | None = None) -> dict:
    """Sobe o vídeo, privado com publicação marcada. 3.3: nunca público na hora (o YouTube processa o HD antes);
    sem horário ou em cima da hora, a publicação fica para daqui a 20 minutos."""
    cfg = cfg or F.carregar_cfg()
    if quando is None or quando - dt.datetime.now(quando.tzinfo) < dt.timedelta(minutes=15):
        quando = (dt.datetime.now() + dt.timedelta(minutes=20)).replace(second=0, microsecond=0)
    corpo = corpo_youtube(video, quando, cfg)
    tam = video.stat().st_size
    tok = token_youtube(canal_do_video(video))            # 3.3: sempre a conta do canal do vídeo
    url = YT_UPLOAD + "?" + urllib.parse.urlencode({"uploadType": "resumable", "part": "snippet,status",
                                                     "notifySubscribers": "true"})
    try:
        _, cab, _ = _pedido(url, "POST", json.dumps(corpo, ensure_ascii=False).encode("utf-8"),
                            {"Authorization": f"Bearer {tok}", "Content-Type": "application/json; charset=UTF-8",
                             "X-Upload-Content-Length": str(tam), "X-Upload-Content-Type": "video/mp4"})
    except urllib.error.HTTPError as e:
        raise ErroPostagem(_erro_youtube(e.code, _json_ou_erro(e))) from None
    sessao = next((v for k, v in cab.items() if k.lower() == "location"), "")
    if not sessao:
        raise ErroPostagem("o YouTube não abriu o envio (sem endereço de upload).")
    pos, falhas, parado = 0, 0, 0
    resultado: dict = {}
    while True:
        if pos >= tam or parado >= 3:          # o YouTube diz que falta, mas não há mais nada a mandar
            raise ErroPostagem("o YouTube não confirmou o fim do envio. Confira no YouTube Studio antes de "
                               "tentar de novo.")
        fim = min(pos + PEDACO, tam) - 1
        with open(video, "rb") as f:
            f.seek(pos)
            dados = f.read(fim - pos + 1)
        if passo:
            passo(f"enviando para o YouTube… {int(100 * pos / max(1, tam))}%")
        try:
            _, _, resp = _pedido(sessao, "PUT", dados, {"Content-Length": str(len(dados)), "Content-Type": "video/mp4",
                                                         "Content-Range": f"bytes {pos}-{fim}/{tam}"}, timeout=600)
            resultado = json.loads(resp)
            break
        except urllib.error.HTTPError as e:
            if e.code == 308:
                rng = e.headers.get("Range") or ""
                m = re.search(r"bytes=0-(\d+)", rng)
                novo_pos = int(m.group(1)) + 1 if m else 0
                parado = parado + 1 if novo_pos <= pos else 0
                pos, falhas = novo_pos, 0
                continue
            if e.code in (500, 502, 503, 504) and falhas < 5:
                falhas += 1
                time.sleep(2 ** falhas)
                atual = _offset_atual(sessao, tam)
                if atual is None:
                    raise ErroPostagem("o envio terminou, mas o YouTube não confirmou o vídeo. Confira no YouTube "
                                       "Studio antes de tentar de novo.") from None
                pos = atual
                continue
            raise ErroPostagem(_erro_youtube(e.code, _json_ou_erro(e))) from None
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            if falhas >= 5:
                raise ErroPostagem(f"a internet caiu no meio do envio ({e}).") from None
            falhas += 1
            time.sleep(2 ** falhas)
            try:
                atual = _offset_atual(sessao, tam)
            except Exception:  # noqa: BLE001
                atual = pos
            if atual is None:
                raise ErroPostagem("o envio terminou, mas o YouTube não confirmou o vídeo. Confira no YouTube "
                                   "Studio antes de tentar de novo.") from None
            pos = atual
    vid = resultado.get("id", "")
    if not vid:
        raise ErroPostagem("o YouTube não devolveu o vídeo enviado.")
    st = resultado.get("status") or {}
    return {"id": vid, "url": f"https://youtube.com/shorts/{vid}", "studio": f"https://studio.youtube.com/video/{vid}/edit",
            "publica_em": st.get("publishAt", ""), "privacidade": st.get("privacyStatus", corpo["status"]["privacyStatus"])}


# ======================================================================
#  Instagram (beta): Facebook Login for Business
# ======================================================================
def _graph(caminho: str, params: dict | None = None, metodo: str = "GET", token: str = "") -> dict:
    params = dict(params or {})
    if token:
        params["access_token"] = token
    url = GRAPH + caminho.lstrip("/")
    try:
        if metodo == "GET":
            _, _, corpo = _pedido(url + "?" + urllib.parse.urlencode(params), timeout=60)
        else:
            _, _, corpo = _pedido(url, "POST", urllib.parse.urlencode(params).encode(),
                                  {"Content-Type": "application/x-www-form-urlencoded"}, timeout=60)
        return json.loads(corpo)
    except urllib.error.HTTPError as e:
        raise ErroPostagem(_erro_graph(_json_ou_erro(e), e.code)) from None
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise ErroPostagem(f"não consegui falar com o Instagram (sem internet?): {e}") from None


def _erro_graph(j: dict, codigo: int = 0) -> str:
    err = j.get("error") if isinstance(j.get("error"), dict) else {}
    cod, sub = err.get("code"), err.get("error_subcode")
    msg = str(err.get("error_user_msg") or err.get("message") or "")
    if cod == 190:
        return ("o acesso ao Instagram expirou ou foi trocado (ele dura ~60 dias). Gere um token novo e conecte "
                "de novo em Conexões.")
    if cod in (10, 200) or "permission" in msg.lower():
        return ("falta permissão no token. No Graph API Explorer marque instagram_basic, "
                "instagram_content_publish, pages_show_list e pages_read_engagement e gere de novo.")
    if cod == 9 or sub == 2207042:
        return "o Instagram diz que você chegou no limite de posts pela API nas últimas 24 h."
    if cod == 4 or cod == 17:
        return "o Instagram pediu para esperar um pouco (muitas chamadas). Tenta de novo mais tarde."
    return f"o Instagram respondeu {codigo or cod}: {msg[:220] or j}"


def conectar_instagram(app_id: str, app_segredo: str, token_curto: str, do_canal: str = "umbra") -> dict:
    """Troca o token do Graph API Explorer por um de ~60 dias e acha a conta profissional do Instagram."""
    do_canal = do_canal if do_canal in F.CANAIS else "umbra"
    conta = _conta("instagram", do_canal)
    base = _conta("instagram", "umbra")                  # 3.3: o mesmo app da Meta serve para os dois canais
    app_id = (app_id or conta.get("app_id", "") or base.get("app_id", "")).strip()
    app_segredo = (app_segredo or conta.get("app_segredo", "") or base.get("app_segredo", "")).strip()
    token_curto = (token_curto or "").strip()
    if not re.fullmatch(r"\d{6,20}", app_id):
        raise ErroPostagem("O ID do app (App ID) são só números: copie em developers.facebook.com › Meus apps.")
    if len(app_segredo) < 16:
        raise ErroPostagem("Cole também a Chave secreta do app (App Secret: Configurações do app › Básico).")
    if len(token_curto) < 40:
        raise ErroPostagem("Cole o token gerado no Graph API Explorer (um texto bem comprido que começa com EAA).")
    r = _graph("oauth/access_token", {"grant_type": "fb_exchange_token", "client_id": app_id,
                                      "client_secret": app_segredo, "fb_exchange_token": token_curto})
    longo = r.get("access_token")
    if not longo:
        raise ErroPostagem(f"o Facebook não trocou o token: {r}")
    expira = time.time() + int(r.get("expires_in") or 60 * 86400)
    pags = _graph("me/accounts", {"fields": "name,instagram_business_account{id,username}"}, token=longo)
    com_ig = [p for p in pags.get("data", []) if p.get("instagram_business_account")]
    if not com_ig:
        raise ErroPostagem("Não achei uma conta PROFISSIONAL do Instagram ligada a uma página do Facebook nesse login. "
                           "No Instagram: Configurações › Tipo de conta › mudar para profissional e ligar à página; "
                           "e no Explorer, marque a página quando ele perguntar.")
    # 3.3 (passo 7, itens 5 e 6): cada canal com a sua conta: nunca a conta que já é do outro canal
    dos_outros = {_conta("instagram", c).get("ig_id") for c in F.CANAIS if c != do_canal} - {None, ""}
    livres = [p for p in com_ig if p["instagram_business_account"].get("id") not in dos_outros]
    if not livres:
        outro = next((F.CANAIS[c]["rotulo"] for c in F.CANAIS if c != do_canal
                      and _conta("instagram", c).get("ig_id")), "outro canal")
        raise ErroPostagem(f"Esse token só dá acesso à conta que já está ligada ao {outro}. No Graph API Explorer, "
                           f"gere o token marcando a página do {F.CANAIS[do_canal]['rotulo']}.")
    marcas = {F.sem_acento(str(F.CANAIS[do_canal].get(k) or "")).lower().replace(" ", "")
              for k in ("perfil", "marca", "nome")} - {""}

    def combina(p: dict) -> bool:
        txt = F.sem_acento(str(p["instagram_business_account"].get("username") or "") + " "
                           + str(p.get("name") or "")).lower().replace(" ", "")
        return any(m in txt for m in marcas)
    alvo = next((p for p in livres if combina(p)), livres[0])
    ig = alvo["instagram_business_account"]
    _mexer_contas("instagram", do_canal, app_id=app_id, app_segredo=app_segredo, token=longo, expira=expira,
                  ig_id=ig["id"], usuario=ig.get("username", ""), pagina=alvo.get("name", ""),
                  conectado_em=time.strftime("%Y-%m-%d %H:%M"), erro="")
    return {"usuario": ig.get("username", ""), "pagina": alvo.get("name", ""),
            "expira": time.strftime("%d/%m/%Y", time.localtime(expira))}


def _token_instagram(do_canal: str = "umbra") -> tuple[str, str]:
    c = _conta("instagram", do_canal)
    if not c.get("token") or not c.get("ig_id"):
        raise ErroPostagem("O Instagram" + ("" if do_canal == "umbra" else f" do {F.CANAIS[do_canal]['rotulo']}")
                           + " não está conectado (Conexões › Postar sozinho).")
    if float(c.get("expira") or 0) < time.time():
        raise ErroPostagem("O acesso ao Instagram venceu (dura ~60 dias). Gere um token novo e conecte de novo.")
    return c["token"], c["ig_id"]


def enviar_instagram(video: Path, cfg: F.Cfg | None = None, passo: Callable[[str], None] | None = None,
                     espera_max: int = 600) -> dict:
    """Publica o Reels agora: cria o envio, manda o arquivo, espera o Instagram processar e publica."""
    cfg = cfg or F.carregar_cfg()
    tok, ig = _token_instagram(canal_do_video(video))      # 3.3: sempre a conta do canal do vídeo
    legenda = textos_do_video(video)["instagram"][:2200]
    campos = {"media_type": "REELS", "upload_type": "resumable", "caption": legenda,
              "share_to_feed": "true" if cfg.b("postagem", "instagram_no_feed", True) else "false"}
    if _sintetico(video, cfg):              # rótulo "Informações de IA" (vídeo com desenho feito por IA)
        campos["is_ai_generated"] = "true"
    teste = (cfg.s("postagem", "instagram_teste", "nao") or "nao").lower()
    if teste in ("manual", "automatico"):   # 3.4 (item 14): reel de teste, só para quem não te segue
        campos["trial_params"] = json.dumps({"graduation_strategy": "MANUAL" if teste == "manual" else "SS_PERFORMANCE"})
    r = _graph(f"{ig}/media", campos, "POST", tok)
    cont, uri = r.get("id"), r.get("uri")
    if not cont or not uri:
        raise ErroPostagem(f"o Instagram não abriu o envio: {r}")
    if passo:
        passo("enviando para o Instagram…")
    tam = video.stat().st_size
    with open(video, "rb") as f:
        dados = f.read()
    try:
        _, _, corpo = _pedido(uri, "POST", dados, {"Authorization": f"OAuth {tok}", "offset": "0",
                                                   "file_size": str(tam), "Content-Type": "application/octet-stream"},
                              timeout=900)
        j = json.loads(corpo or b"{}")
        if j.get("success") is False:
            raise ErroPostagem(f"o Instagram recusou o arquivo: {j}")
    except urllib.error.HTTPError as e:
        raise ErroPostagem(_erro_graph(_json_ou_erro(e), e.code)) from None
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise ErroPostagem(f"a internet caiu no meio do envio para o Instagram ({e}).") from None
    t0 = time.time()
    while True:
        st = _graph(cont, {"fields": "status_code,status"}, token=tok)
        cod = st.get("status_code", "")
        if cod == "FINISHED":
            break
        if cod in ("ERROR", "EXPIRED"):
            raise ErroPostagem(f"o Instagram não conseguiu processar o vídeo ({st.get('status') or cod}).")
        if time.time() - t0 > espera_max:
            raise ErroPostagem("o Instagram demorou demais para processar o vídeo. Tente de novo mais tarde.")
        if passo:
            passo("o Instagram está processando o vídeo…")
        time.sleep(5)
    pub = _graph(f"{ig}/media_publish", {"creation_id": cont}, "POST", tok)
    mid = pub.get("id", "")
    if not mid:
        raise ErroPostagem(f"o Instagram não confirmou a publicação: {pub}")
    link = ""
    try:
        link = _graph(mid, {"fields": "permalink"}, token=tok).get("permalink", "")
    except ErroPostagem:
        pass
    res = {"id": mid, "url": link or "https://www.instagram.com/"}
    if "CAPTION_NOT_ATTACHED" in str(pub.get("config_issue") or ""):     # publicou, mas a legenda ficou de fora
        res["aviso"] = "a legenda não foi junto: abra o post no app e cole o texto do Instagram (Vídeos prontos)."
    return res


# ======================================================================
#  Estado (para a interface: nunca manda as senhas)
# ======================================================================
def conectado(rede: str, contas: dict | None = None, do_canal: str = "umbra") -> bool:
    c = _conta(rede, do_canal, contas)
    if rede == "youtube":
        return bool(c.get("refresh"))
    if rede == "instagram":
        return bool(c.get("token") and c.get("ig_id")) and float(c.get("expira") or 0) > time.time()
    return False


def _estado_canal(c: dict, cfg: F.Cfg, do_canal: str) -> dict:
    yt, ig = _conta("youtube", do_canal, c), _conta("instagram", do_canal, c)
    dias_ig = int((float(ig.get("expira") or 0) - time.time()) // 86400) if ig.get("expira") else 0
    return {
        "youtube": {"conectado": conectado("youtube", c, do_canal), "canal": (yt.get("canal") or {}).get("titulo", ""),
                    "foto": (yt.get("canal") or {}).get("foto", ""), "erro": yt.get("erro", ""),
                    "cliente": _mascara(yt.get("cliente_id", "")),
                    "tem_cliente": bool(yt.get("cliente_id") or _conta("youtube", "umbra", c).get("cliente_id")),
                    "automatico": cfg.b("postagem", "youtube_automatico", False),
                    "antecedencia": cfg.i("postagem", "youtube_antecedencia", 24),
                    "ler_analises": cfg.b("postagem", "ler_analises", False),                  # 3.3
                    "tem_analises": "yt-analytics" in str(yt.get("escopos") or ""),
                    "login": situacao_login() if _LOGIN.get("canal", "umbra") == do_canal else {"situacao": ""}},
        "instagram": {"conectado": conectado("instagram", c, do_canal), "usuario": ig.get("usuario", ""),
                      "pagina": ig.get("pagina", ""), "erro": ig.get("erro", ""), "dias": dias_ig,
                      "tem_app": bool(ig.get("app_id") or _conta("instagram", "umbra", c).get("app_id")),
                      "app": ig.get("app_id", ""),
                      "automatico": cfg.b("postagem", "instagram_automatico", False)},
    }


def estado(cfg: F.Cfg | None = None) -> dict:
    """O estado das contas (para a interface: nunca manda as senhas). 3.3: as do Umbra no topo (como antes) e as
    de cada canal em "canais"."""
    cfg = cfg or F.carregar_cfg()
    c = carregar_contas()
    umbra = _estado_canal(c, cfg, "umbra")
    return {
        **umbra,
        "canais": {k: {"rotulo": F.CANAIS[k]["rotulo"], **_estado_canal(c, cfg, k)} for k in F.CANAIS},
        "tiktok": {"studio": TIKTOK_STUDIO},
        "historico": historico(12),
        "ultima_rodada": dict(_RODADA),
    }


def historico(n: int = 20) -> list[dict]:
    d = carregar_postagens()
    itens = []
    for video, redes in d.items():
        for rede, reg in redes.items():
            if isinstance(reg, dict):
                itens.append({"video": video, "rede": rede, **{k: reg.get(k, "") for k in
                              ("status", "url", "studio", "publica_em", "quando", "erro", "atualizado")}})
    itens.sort(key=lambda x: x.get("atualizado", ""), reverse=True)
    return itens[:n]


def desconectar(rede: str, do_canal: str = "umbra") -> None:
    if rede not in REDES_AUTO:
        raise ErroPostagem("rede desconhecida")
    do_canal = do_canal if do_canal in F.CANAIS else "umbra"
    with _TRAVA:
        d = carregar_contas()
        atual = _conta(rede, do_canal, d)
        guardar = {k: v for k, v in atual.items() if k in ("cliente_id", "cliente_segredo", "app_id", "app_segredo")}
        if do_canal == "umbra":
            d[rede] = guardar              # o cliente/app fica (para entrar de novo sem colar tudo)
        else:
            d.setdefault("canais", {}).setdefault(do_canal, {})[rede] = guardar
        salvar_contas(d)
    if do_canal == "umbra":                # 3.3: desligar o automático só quando sai a conta principal
        if rede == "youtube":
            F.salvar_config({("postagem", "youtube_automatico"): "nao"})
        else:
            F.salvar_config({("postagem", "instagram_automatico"): "nao"})


# ======================================================================
#  Postar um vídeo (manual ou pelo agendador)
# ======================================================================
def _video(nome: str) -> Path:
    nome = Path(str(nome)).name
    stem = nome[:-4] if nome.lower().endswith(".mp4") else nome
    v = F.arquivo_pronto(stem, ".mp4")
    if not v.exists():
        raise ErroPostagem(f"não achei o vídeo {stem}.mp4 na pasta dos prontos.")
    return v


def postar(nome: str, rede: str, quando: dt.datetime | None = None, chave_horario: str = "",
           passo: Callable[[str], None] | None = None) -> dict:
    """Envia um vídeo para uma rede (um envio por vez). Registra em postagens.json e marca no Cronograma."""
    if rede not in REDES_AUTO:
        raise ErroPostagem("essa rede não aceita postagem automática (o TikTok só deixa postar como privado).")
    v = _video(nome)
    do_canal = canal_do_video(v)                 # 3.3: a conta do canal do vídeo (nunca a do outro canal)
    if not conectado(rede, None, do_canal):
        raise ErroPostagem(f"o {F.NOMES_REDES.get(rede, rede)} do {F.CANAIS[do_canal]['rotulo']} não está conectado "
                           "(Conexões › Postar sozinho): este vídeo fica só no lembrete.")
    if rede == "youtube":
        # 3.3 (item 36): o YouTube sempre recebe o vídeo agendado (processa o HD antes de publicar); nunca na hora.
        # Horário que já passou (ou "postar agora"): fica marcado para daqui a 30 minutos.
        minimo = dt.datetime.now() + dt.timedelta(minutes=30)
        if quando is None or quando.replace(tzinfo=None) < minimo:
            quando = minimo.replace(second=0, microsecond=0)
    with _TRAVA_ENVIO:
        ja = carregar_postagens().get(v.name, {}).get(rede, {})
        if ja.get("id") and ja.get("status") in ("agendado", "publicado"):
            res = {k: ja.get(k, "") for k in ("id", "url", "studio", "publica_em")}
            res["repetido"] = True
        else:
            registrar(v.name, rede, status="enviando", erro="", quando=quando.isoformat(timespec="minutes") if quando else "")
            try:
                res = enviar_youtube(v, quando, passo=passo) if rede == "youtube" else enviar_instagram(v, passo=passo)
            except Exception as e:
                reg = carregar_postagens().get(v.name, {}).get(rede, {})
                registrar(v.name, rede, status="erro", erro=str(e)[:400], tentativas=int(reg.get("tentativas") or 0) + 1,
                          ultima_tentativa=time.time())
                raise
            if rede == "youtube":
                _ULTIMO_CANAL.pop(do_canal, None)          # 3.10: o último do canal mudou
            agendado = rede == "youtube" and bool(res.get("publica_em"))
            registrar(v.name, rede, status="agendado" if agendado else "publicado", erro="", tentativas=0, **res)
    # marca como postado (no Cronograma, se veio de um horário; senão só em Vídeos prontos)
    try:
        if chave_horario:
            import fabrica_cronograma as CR
            CR.marcar(chave_horario, [rede], v.stem)
        else:
            marca = quando.strftime("%Y-%m-%d %H:%M") if quando else time.strftime("%Y-%m-%d %H:%M")
            F.marcar_postado(v.name, True, [rede], quando=marca)
    except Exception:  # noqa: BLE001
        pass
    return res


# ======================================================================
#  Agendador: olha o Cronograma a cada minuto
# ======================================================================
_RODADA: dict[str, Any] = {"t": 0.0, "feitos": 0, "erro": ""}
_THREAD: list[threading.Thread | None] = [None]
_PARAR = threading.Event()


# ---------------------------------------------------------------- 3.4 (item 14): "Vídeos de hoje"
def _arq_aprovados() -> Path:
    return F.BASE / "postar_aprovados.json"


def aprovados_para_postar() -> dict:
    """{nome do vídeo: {"aprovado": bool, "quando": "AAAA-MM-DD HH:MM"}} (fica na pasta de dados: a sincronização
    leva para o celular, e o que você aprova lá vale aqui)."""
    d = _ler_json(_arq_aprovados())
    return d if isinstance(d, dict) else {}


def aprovado_para_postar(nome: str, cfg: F.Cfg | None = None) -> bool:
    cfg = cfg or F.carregar_cfg()
    if not cfg.b("postagem", "aprovar_antes_de_postar", True):
        return True
    return bool((aprovados_para_postar().get(Path(nome).stem) or {}).get("aprovado"))


def aprovar_para_postar(nomes: list[str], aprovado: bool = True) -> int:
    d = aprovados_para_postar()
    for n in nomes:
        d[Path(str(n)).stem] = {"aprovado": bool(aprovado), "quando": time.strftime("%Y-%m-%d %H:%M")}
    _gravar_json(_arq_aprovados(), d)
    return len(nomes)


def esperando_aprovacao(horas: int = 24, cfg: F.Cfg | None = None) -> list[dict]:
    """Os vídeos marcados para as próximas `horas` (em todas as grades) que ainda esperam a sua aprovação."""
    import fabrica_cronograma as CR
    cfg = cfg or F.carregar_cfg()
    if not cfg.b("postagem", "aprovar_antes_de_postar", True):
        return []
    agora = dt.datetime.now()
    vistos, saida = set(), []
    for canal in CR.grades():
        ag = CR.agenda(2, agora, canal=canal)
        for dia in ag["dias"]:
            for it in dia["itens"]:
                quando = dt.datetime.fromtimestamp(it["ts"])
                if quando - agora > dt.timedelta(hours=horas):
                    continue
                for g in it["grupos"]:
                    v = g.get("video")
                    if not v or v in vistos or g["estado"] not in ("proximo", "atrasado"):
                        continue
                    vistos.add(v)
                    if not aprovado_para_postar(v, cfg):
                        saida.append({"video": v, "quando": quando.strftime("%d/%m %H:%M"), "canal": canal,
                                      "titulo": (ag["videos"].get(v) or {}).get("titulo", v)})
    return saida


_LEMBROU_APROVAR: list[str] = [""]


def lembrar_aprovacao() -> None:
    """Uma vez por dia (a partir das 7h): avisa quantos vídeos de hoje esperam a sua aprovação."""
    hoje = time.strftime("%Y-%m-%d")
    if _LEMBROU_APROVAR[0] == hoje or time.localtime().tm_hour < 7:
        return
    try:
        lista = esperando_aprovacao(18)
    except Exception:  # noqa: BLE001
        return
    _LEMBROU_APROVAR[0] = hoje
    if lista:
        _avisar(f"🗓 {len(lista)} vídeo(s) de hoje esperam a sua aprovação para postar sozinhos (Cronograma › Vídeos "
                "de hoje).", "aviso")


def pendencias(agora: dt.datetime | None = None, cfg: F.Cfg | None = None) -> list[dict]:
    """O que o agendador vai enviar agora: [{"chave", "quando", "rede", "video", "canal"}].
    3.3: olha a grade de cada canal e só envia pela conta daquele canal (grade sem conta conectada = só lembrete)."""
    import fabrica_cronograma as CR
    cfg = cfg or F.carregar_cfg()
    agora = agora or dt.datetime.now()
    contas = carregar_contas()
    auto_yt = cfg.b("postagem", "youtube_automatico", False)
    auto_ig = cfg.b("postagem", "instagram_automatico", False)
    if not (auto_yt or auto_ig):
        return []
    antes = dt.timedelta(hours=max(1, min(24 * 7, cfg.i("postagem", "youtube_antecedencia", 24))))
    feitos = carregar_postagens()
    saida = []
    seguir = cfg.b("postagem", "seguir_ultimo_do_canal", True)
    for canal in CR.grades():
        yt = auto_yt and conectado("youtube", contas, canal)
        ig = auto_ig and conectado("instagram", contas, canal)
        if not (yt or ig):
            continue                                  # sem conta deste canal: fica só o lembrete
        ultimo = None
        if yt and seguir:                             # 3.10: o último vídeo do canal manda na grade
            try:
                ultimo = ultimo_no_canal(canal)
            except Exception:  # noqa: BLE001 — sem conseguir ler, segue só a grade da Fábrica
                ultimo = None
        ag = CR.agenda(8, agora, canal=canal)
        for dia in ag["dias"]:
            for it in dia["itens"]:
                quando = dt.datetime.fromtimestamp(it["ts"])
                for g in it["grupos"]:
                    if g["estado"] not in ("proximo", "atrasado") or not g["video"]:
                        continue
                    nome_mp4 = g["video"] + ".mp4"
                    try:
                        if canal_do_video(F.arquivo_pronto(g["video"], ".mp4")) != canal:
                            continue                  # nunca manda um vídeo pela conta do outro canal
                    except Exception:  # noqa: BLE001
                        continue
                    if not aprovado_para_postar(g["video"], cfg):
                        continue                      # 3.4 (item 14): espera a sua aprovação (Vídeos de hoje)
                    for rede in g["redes"]:
                        if rede == "youtube" and yt:
                            if ultimo is not None and quando <= ultimo:
                                try:                  # 3.10: esse horário já tem vídeo no canal: a fila anda
                                    CR.pular(it["chave"], ["youtube"])
                                except Exception:  # noqa: BLE001
                                    pass
                                continue
                            if not (-dt.timedelta(minutes=30) <= quando - agora <= antes):
                                continue
                        elif rede == "instagram" and ig:
                            if not (dt.timedelta(0) <= agora - quando <= dt.timedelta(hours=2)):
                                continue
                        else:
                            continue
                        reg = feitos.get(nome_mp4, {}).get(rede, {})
                        if reg.get("status") == "erro":
                            n = int(reg.get("tentativas") or 0)
                            if n >= 3 or time.time() - float(reg.get("ultima_tentativa") or 0) < 15 * 60 * n:
                                continue              # já tentou: espera (15, 30 min) e desiste depois de 3
                        if reg.get("status") == "enviando" and time.time() - _ts(reg.get("atualizado")) < 30 * 60:
                            continue
                        saida.append({"chave": it["chave"], "quando": quando, "rede": rede, "video": g["video"],
                                      "canal": canal})
    return saida


def _ts(texto: object) -> float:
    try:
        return dt.datetime.strptime(str(texto), "%Y-%m-%d %H:%M").timestamp()
    except ValueError:
        return 0.0


def rodar_uma_vez(agora: dt.datetime | None = None) -> int:
    feitos = 0
    try:
        lista = pendencias(agora)
    except Exception as e:  # noqa: BLE001
        _RODADA.update({"t": time.time(), "erro": str(e)})
        return 0
    for p in lista:
        if _PARAR.is_set():
            break
        rede = F.NOMES_REDES.get(p["rede"], p["rede"])
        quando = p["quando"] if p["rede"] == "youtube" and p["quando"] > (agora or dt.datetime.now()) else None
        try:
            res = postar(p["video"], p["rede"], quando, p["chave"])
            feitos += 1
            if res.get("publica_em"):
                _avisar(f"▶ {rede}: \"{p['video']}\" enviado e marcado para {p['quando'].strftime('%d/%m %H:%M')}.", "ok")
            elif res.get("aviso"):
                _avisar(f"✓ {rede}: \"{p['video']}\" publicado, mas {res['aviso']}", "aviso")
            else:
                _avisar(f"✓ {rede}: \"{p['video']}\" publicado.", "ok")
        except Exception as e:  # noqa: BLE001
            _avisar(f"✕ {rede}: não consegui postar \"{p['video']}\": {e}", "erro")
            if not isinstance(e, F.ErroUsuario):
                try:
                    with open(F.P_CACHE / "erros.log", "a", encoding="utf-8") as f:
                        f.write(f"\n==== {time.strftime('%Y-%m-%d %H:%M:%S')} postar\n{traceback.format_exc()}")
                except OSError:
                    pass
    _RODADA.update({"t": time.time(), "feitos": feitos, "erro": ""})
    return feitos


def iniciar(intervalo: int = 60) -> None:
    if _THREAD[0] is not None and _THREAD[0].is_alive():
        return

    def laco() -> None:
        time.sleep(20)                           # deixa a Fábrica abrir primeiro
        while not _PARAR.is_set():
            rodar_uma_vez()
            try:
                lembrar_aprovacao()              # 3.4: "Vídeos de hoje" esperando aprovação
            except Exception:  # noqa: BLE001
                pass
            _PARAR.wait(intervalo)
    _THREAD[0] = threading.Thread(target=laco, name="postar-sozinho", daemon=True)
    _THREAD[0].start()
