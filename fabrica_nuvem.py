"""Fábrica Dark 3.4 (item 13) — a conta do Google: os mesmos roteiros, ideias e vídeos no PC e no celular.

Depois de "Entrar com o Google" (Conexões › Conta do Google), a Fábrica guarda uma cópia da pasta de dados numa pasta
"Fábrica Dark" do seu Google Drive e, a cada poucos minutos (e logo depois de cada vídeo), manda o que mudou e baixa o
que mudou do outro lado. Gerou no celular: o vídeo fica no armazenamento do celular E aparece no PC (e o contrário).

Vai junto: roteiros, ideias (temas.json), cronograma, aprovações, registro de postagens, presets, modelos e pedidos
das IAs e (se ligado) os vídeos prontos com capa e descrição. NUNCA vão: config.ini (as suas chaves), contas.json (os
acessos às redes), a fila e o _cache. O acesso ao Drive é só o "drive.file": a Fábrica só enxerga os arquivos que ela
mesma criou, nada mais do seu Drive.
"""
from __future__ import annotations

import base64
import hashlib
import json
import re
import secrets
import shutil
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any, Callable

import fabrica as F

AUTH = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN = "https://oauth2.googleapis.com/token"
ESCOPOS = "https://www.googleapis.com/auth/drive.file openid email"
API = "https://www.googleapis.com/drive/v3"
UPLOAD = "https://www.googleapis.com/upload/drive/v3/files"
PASTA_DRIVE = "Fábrica Dark"
A_CADA = 180                      # segundos entre as sincronizações automáticas

ARQUIVOS_RAIZ = ("temas.json", "cronograma.json", "presets.json", "aprovacoes.json", "postar_aprovados.json",
                 "postagens.json", "revisoes.json", "MODELOS_DE_DESCRICAO.txt", "GUIA_DE_VIRALIZACAO.txt")
NUNCA = {"config.ini", "contas.json", "fila.json", "janela.json"}
EXT_PRONTOS = {".mp4", ".jpg", ".png", ".txt", ".srt"}

ESTADO: dict[str, Any] = {"rodando": False, "ultima": 0.0, "erro": "", "enviados": 0, "baixados": 0, "msg": ""}
_TRAVA = threading.Lock()
_ACORDA = threading.Event()
_THREAD: list = [None]
_LOGIN: dict[str, Any] = {"estado": "", "verificador": "", "porta": 0, "situacao": "", "erro": "", "ate": 0.0}
HTTP: list[Callable[..., Any]] = []          # os testes trocam a camada de rede aqui


class ErroNuvem(F.ErroUsuario):
    pass


# ---------------------------------------------------------------- a conta (contas.json, nunca no Drive)
def _conta() -> dict:
    import fabrica_postar as PO
    return dict(PO.carregar_contas().get("google_nuvem") or {})


def _mexer(**campos: Any) -> dict:
    import fabrica_postar as PO
    d = PO.carregar_contas()
    c = dict(d.get("google_nuvem") or {})
    c.update(campos)
    d["google_nuvem"] = c
    PO.salvar_contas(d)
    return c


def cliente() -> tuple[str, str]:
    """O cliente OAuth: o digitado aqui, o mesmo do YouTube (mesmo projeto do Google Cloud) ou o que veio no
    programa (google_cliente.json, dos "secrets" do GitHub)."""
    c = _conta()
    if c.get("cliente_id") and c.get("cliente_segredo"):
        return c["cliente_id"], c["cliente_segredo"]
    try:
        import fabrica_postar as PO
        yt = PO._conta("youtube", "umbra")
        if yt.get("cliente_id") and yt.get("cliente_segredo"):
            return yt["cliente_id"], yt["cliente_segredo"]
    except Exception:  # noqa: BLE001
        pass
    for base in (F.BASE, F.RAIZ):
        arq = base / "google_cliente.json"
        if arq.exists():
            try:
                d = json.loads(arq.read_text(encoding="utf-8"))
                if d.get("id") and d.get("segredo"):
                    return str(d["id"]), str(d["segredo"])
            except Exception:  # noqa: BLE001
                pass
    return "", ""


def conectada() -> bool:
    return bool(_conta().get("refresh"))


def estado() -> dict:
    c = _conta()
    cid, _ = cliente()
    return {"conectada": bool(c.get("refresh")), "email": c.get("email", ""), "tem_cliente": bool(cid),
            "cliente_proprio": bool(c.get("cliente_id")), "ultima": ESTADO["ultima"], "erro": ESTADO["erro"] or c.get("erro", ""),
            "rodando": ESTADO["rodando"], "msg": ESTADO["msg"], "videos": F.carregar_cfg().b("nuvem", "videos", True),
            "login": dict(situacao=_LOGIN["situacao"], erro=_LOGIN["erro"])}


# ---------------------------------------------------------------- entrar com o Google (PKCE + 127.0.0.1)
class _Retorno(BaseHTTPRequestHandler):
    def do_GET(self) -> None:  # noqa: N802
        q = {k: v[0] for k, v in urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query).items()}
        if "code" not in q and "error" not in q:
            return self._resp(404, "")
        if q.get("state") != _LOGIN["estado"]:
            return self._resp(400, "Pedido inválido. Volte para a Fábrica e entre de novo.")
        if "error" in q:
            _LOGIN.update(situacao="erro", erro="você cancelou o login no Google")
            self._resp(200, "Login cancelado. Pode fechar esta aba.")
        else:
            try:
                _terminar_login(q["code"], f"http://127.0.0.1:{_LOGIN['porta']}/")
                self._resp(200, "✓ Conta do Google conectada! Pode fechar esta aba e voltar para a Fábrica.")
            except Exception as e:  # noqa: BLE001
                _LOGIN.update(situacao="erro", erro=str(e))
                self._resp(200, f"Não deu certo: {e}")
        _LOGIN["ate"] = 0

    def _resp(self, cod: int, texto: str) -> None:
        corpo = (f'<!doctype html><meta charset="utf-8"><body style="font-family:system-ui;background:#0b0a0f;'
                 f'color:#f3eef5;display:grid;place-items:center;height:100vh;margin:0"><h2 style="max-width:460px;'
                 f'text-align:center">{texto}</h2></body>').encode("utf-8") if texto else b""
        self.send_response(cod)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(corpo)))
        self.end_headers()
        self.wfile.write(corpo)

    def log_message(self, *a: Any) -> None:
        pass


def iniciar_login(cliente_id: str = "", cliente_segredo: str = "") -> str:
    """Devolve o endereço de login do Google (a tela abre no navegador; no celular, no navegador do celular)."""
    if cliente_id.strip() or cliente_segredo.strip():
        if not re.fullmatch(r"[\w.-]+\.apps\.googleusercontent\.com", cliente_id.strip()):
            raise ErroNuvem("O \"ID do cliente\" termina em .apps.googleusercontent.com (Google Cloud › Credenciais, "
                            "tipo \"App para computador\").")
        if len(cliente_segredo.strip()) < 10:
            raise ErroNuvem("Cole também a \"Chave secreta do cliente\" (começa com GOCSPX-).")
        _mexer(cliente_id=cliente_id.strip(), cliente_segredo=cliente_segredo.strip())
    cid, _seg = cliente()
    if not cid:
        raise ErroNuvem("Falta o cliente do Google: cole o ID e a chave secreta (veja os passos no card).")
    srv = HTTPServer(("127.0.0.1", 0), _Retorno)
    v = secrets.token_urlsafe(64)[:96]
    desafio = base64.urlsafe_b64encode(hashlib.sha256(v.encode()).digest()).rstrip(b"=").decode()
    _LOGIN.update(estado=secrets.token_urlsafe(24), verificador=v, porta=srv.server_address[1], situacao="esperando",
                  erro="", ate=time.time() + 600)

    def rodar() -> None:
        srv.timeout = 3
        while _LOGIN["situacao"] == "esperando" and time.time() < _LOGIN["ate"]:
            srv.handle_request()
        if _LOGIN["situacao"] == "esperando":
            _LOGIN.update(situacao="erro", erro="o tempo para entrar acabou (10 minutos). Tente de novo.")
        srv.server_close()
    threading.Thread(target=rodar, daemon=True, name="login-google").start()
    return AUTH + "?" + urllib.parse.urlencode({
        "client_id": cid, "redirect_uri": f"http://127.0.0.1:{_LOGIN['porta']}/", "response_type": "code",
        "scope": ESCOPOS, "code_challenge": desafio, "code_challenge_method": "S256", "state": _LOGIN["estado"],
        "access_type": "offline", "prompt": "consent"})


def _form(url: str, campos: dict) -> dict:
    if HTTP:
        return HTTP[0]("FORM", url, campos)
    req = urllib.request.Request(url, data=urllib.parse.urlencode(campos).encode(), method="POST",
                                 headers={"Content-Type": "application/x-www-form-urlencoded"})
    try:
        with urllib.request.urlopen(req, timeout=40) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        try:
            return json.loads(e.read().decode("utf-8", "replace"))
        except Exception:  # noqa: BLE001
            return {"error": f"HTTP {e.code}"}


def _terminar_login(codigo: str, redirect: str) -> None:
    cid, seg = cliente()
    r = _form(TOKEN, {"code": codigo, "client_id": cid, "client_secret": seg, "redirect_uri": redirect,
                      "grant_type": "authorization_code", "code_verifier": _LOGIN["verificador"]})
    if not r.get("refresh_token"):
        raise ErroNuvem("o Google não liberou o acesso: " + str(r.get("error_description") or r.get("error") or r))
    email = ""
    try:                                              # o e-mail da conta (só para mostrar qual está conectada)
        corpo = str(r.get("id_token", "")).split(".")[1]
        email = json.loads(base64.urlsafe_b64decode(corpo + "=" * (-len(corpo) % 4))).get("email", "")
    except Exception:  # noqa: BLE001
        pass
    _mexer(refresh=r["refresh_token"], acesso=r.get("access_token", ""), expira=time.time() + 3000, email=email,
           erro="", conectada_em=time.strftime("%Y-%m-%d %H:%M"))
    _LOGIN.update(situacao="ok", erro="")
    agendar()


def desconectar() -> None:
    _mexer(refresh="", acesso="", expira=0, email="")
    ESTADO.update(erro="", msg="")


def _token() -> str:
    c = _conta()
    if not c.get("refresh"):
        raise ErroNuvem("a conta do Google não está conectada (Conexões › Conta do Google).")
    if c.get("acesso") and time.time() < float(c.get("expira") or 0):
        return c["acesso"]
    cid, seg = cliente()
    r = _form(TOKEN, {"client_id": cid, "client_secret": seg, "refresh_token": c["refresh"],
                      "grant_type": "refresh_token"})
    if not r.get("access_token"):
        if r.get("error") in ("invalid_grant", "unauthorized_client"):
            _mexer(refresh="", acesso="", erro="A conexão com o Google expirou: entre de novo em Conexões. (Se acontece "
                                                "toda semana: Google Cloud › Tela de consentimento OAuth › PUBLICAR APP.)")
        raise ErroNuvem("o Google não renovou o acesso: " + str(r.get("error_description") or r.get("error") or r))
    _mexer(acesso=r["access_token"], expira=time.time() + int(r.get("expires_in") or 3600) - 60)
    return r["access_token"]


# ---------------------------------------------------------------- Drive (só drive.file)
def _drive(metodo: str, url: str, dados: bytes | None = None, cab: dict | None = None, bruto: bool = False) -> Any:
    if HTTP:
        return HTTP[0](metodo, url, dados, cab or {}, bruto)
    req = urllib.request.Request(url, data=dados, method=metodo,
                                 headers={"Authorization": f"Bearer {_token()}", **(cab or {})})
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            corpo = r.read()
            if bruto:
                return corpo, dict(r.headers)
            return json.loads(corpo.decode("utf-8")) if corpo else {}
    except urllib.error.HTTPError as e:
        texto = e.read().decode("utf-8", "replace")[:300]
        raise ErroNuvem(f"o Google Drive respondeu {e.code}: {texto}") from e


def _q(consulta: str, campos: str = "files(id,name,md5Checksum,modifiedTime,size,appProperties,parents)") -> list:
    itens, pagina = [], ""
    while True:
        url = f"{API}/files?" + urllib.parse.urlencode({"q": consulta, "fields": f"nextPageToken,{campos}",
                                                         "pageSize": 1000, "spaces": "drive",
                                                         **({"pageToken": pagina} if pagina else {})})
        d = _drive("GET", url)
        itens += d.get("files", [])
        pagina = d.get("nextPageToken", "")
        if not pagina:
            return itens


def _pasta(nome: str, pai: str, cache: dict) -> str:
    chave = f"{pai}/{nome}"
    if cache.get(chave):
        return cache[chave]
    achadas = _q(f"name = '{nome.replace(chr(39), chr(92) + chr(39))}' and '{pai}' in parents and "
                 f"mimeType = 'application/vnd.google-apps.folder' and trashed = false", "files(id)") if pai else \
        _q("appProperties has { key='fabrica' and value='raiz' } and trashed = false", "files(id)")
    if achadas:
        cache[chave] = achadas[0]["id"]
        return cache[chave]
    meta = {"name": nome, "mimeType": "application/vnd.google-apps.folder"}
    meta.update({"parents": [pai]} if pai else {"appProperties": {"fabrica": "raiz"}})
    cache[chave] = _drive("POST", f"{API}/files?fields=id", json.dumps(meta).encode(),
                          {"Content-Type": "application/json"})["id"]
    return cache[chave]


def _pasta_de(caminho: str, cache: dict) -> str:
    pai = _pasta(PASTA_DRIVE, "", cache)
    for parte in caminho.split("/")[:-1]:
        pai = _pasta(parte, pai, cache)
    return pai


def _enviar(arq: Path, caminho: str, fid: str, cache: dict) -> dict:
    meta: dict[str, Any] = {"name": arq.name, "appProperties": {"fabrica_caminho": caminho}}
    if not fid:
        meta["parents"] = [_pasta_de(caminho, cache)]
    url = (f"{UPLOAD}/{fid}" if fid else UPLOAD) + "?uploadType=resumable&fields=id,md5Checksum,modifiedTime"
    _c, cab = _drive("PATCH" if fid else "POST", url, json.dumps(meta).encode(),
                     {"Content-Type": "application/json; charset=UTF-8", "X-Upload-Content-Length": str(arq.stat().st_size)},
                     bruto=True)
    local = cab.get("Location") or cab.get("location")
    if not local:
        raise ErroNuvem("o Google Drive não abriu o envio")
    return _drive("PUT", local, arq.read_bytes(), {"Content-Type": "application/octet-stream"})


def _baixar(fid: str, destino: Path) -> None:
    corpo, _cab = _drive("GET", f"{API}/files/{fid}?alt=media", bruto=True)
    destino.parent.mkdir(parents=True, exist_ok=True)
    tmp = destino.with_name(destino.name + ".nuvem")
    tmp.write_bytes(corpo)
    tmp.replace(destino)


# ---------------------------------------------------------------- o que vai junto
def _md5(p: Path) -> str:
    h = hashlib.md5()                                    # noqa: S324 — o mesmo resumo que o Drive mostra
    with open(p, "rb") as f:
        for bloco in iter(lambda: f.read(1 << 20), b""):
            h.update(bloco)
    return h.hexdigest()


def arquivos_locais(cfg: F.Cfg) -> dict[str, Path]:
    base = F.BASE
    saida: dict[str, Path] = {}
    for nome in ARQUIVOS_RAIZ:
        if (base / nome).is_file():
            saida[nome] = base / nome
    for p in base.glob("PROMPT_*.txt"):
        saida[p.name] = p
    for p in F.P_ROTEIROS.rglob("*.txt"):
        if p.is_file():
            saida["roteiros/" + p.relative_to(F.P_ROTEIROS).as_posix()] = p
    if cfg.b("nuvem", "videos", True):
        for p in F.P_PRONTOS.rglob("*"):
            if p.is_file() and p.suffix.lower() in EXT_PRONTOS and "_cache" not in p.parts:
                saida["prontos/" + p.relative_to(F.P_PRONTOS).as_posix()] = p
    return {k: v for k, v in saida.items() if Path(k).name not in NUNCA and not k.endswith((".part", ".nuvem", ".tmp"))}


def _local_de(caminho: str) -> Path:
    if caminho.startswith("roteiros/"):
        return F.P_ROTEIROS / caminho[len("roteiros/"):]
    if caminho.startswith("prontos/"):
        return F.P_PRONTOS / caminho[len("prontos/"):]
    return F.BASE / caminho


def _seguro(caminho: str) -> bool:
    partes = caminho.split("/")
    return bool(caminho) and ".." not in partes and not caminho.startswith("/") and partes[-1] not in NUNCA \
        and (len(partes) == 1 or partes[0] in ("roteiros", "prontos"))


# ---------------------------------------------------------------- juntar os dois lados (sem perder nada)
def _mesclar_json(nome: str, meu: Any, deles: Any) -> Any:
    """Os arquivos de "banco de dados" mudados dos dois lados: junta os dois (o item mais novo de cada um vale)."""
    if nome == "temas.json" and isinstance(meu, dict) and isinstance(deles, dict):
        por_id = {t.get("id"): t for t in deles.get("temas", []) if isinstance(t, dict)}
        for t in meu.get("temas", []):
            if isinstance(t, dict):
                o = por_id.get(t.get("id"))
                if o is None or str(t.get("atualizado") or t.get("criado") or "") >= str(o.get("atualizado") or o.get("criado") or ""):
                    por_id[t.get("id")] = t
        series = list(dict.fromkeys(list(deles.get("series", [])) + list(meu.get("series", []))))
        return {**deles, **meu, "temas": list(por_id.values()), "series": series}
    if isinstance(meu, dict) and isinstance(deles, dict):
        junto = dict(deles)
        for k, v in meu.items():
            o = junto.get(k)
            if isinstance(v, dict) and isinstance(o, dict):
                quando_v = str(v.get("quando") or v.get("atualizado") or "")
                quando_o = str(o.get("quando") or o.get("atualizado") or "")
                junto[k] = v if quando_v >= quando_o else o
                if not quando_v and not quando_o:
                    junto[k] = {**o, **v}
            else:
                junto[k] = v
        return junto
    return meu


def _conflito(arq: Path, caminho: str, remoto: dict) -> None:
    """Mudou dos dois lados: o JSON é juntado; o resto fica com as duas versões (a do outro aparelho vira cópia)."""
    if caminho.endswith(".json"):
        tmp = arq.with_name(arq.name + ".deles")
        _baixar(remoto["id"], tmp)
        try:
            meu = json.loads(arq.read_text(encoding="utf-8"))
            deles = json.loads(tmp.read_text(encoding="utf-8"))
            arq.write_text(json.dumps(_mesclar_json(arq.name, meu, deles), ensure_ascii=False, indent=1),
                           encoding="utf-8")
        finally:
            tmp.unlink(missing_ok=True)
        return
    copia = arq.with_name(f"{arq.stem} (do outro aparelho){arq.suffix}")
    _baixar(remoto["id"], copia)


# ---------------------------------------------------------------- a sincronização
def _indice() -> dict:
    try:
        return json.loads((F.P_CACHE / "nuvem.json").read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return {"arquivos": {}, "pastas": {}}


def _gravar_indice(d: dict) -> None:
    F.P_CACHE.mkdir(parents=True, exist_ok=True)
    tmp = F.P_CACHE / "nuvem.json.tmp"
    tmp.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    tmp.replace(F.P_CACHE / "nuvem.json")


def sincronizar() -> dict:
    """Uma rodada: manda o que mudou aqui, baixa o que mudou lá, junta os conflitos. Devolve um resumo."""
    if not conectada():
        raise ErroNuvem("a conta do Google não está conectada.")
    with _TRAVA:
        ESTADO.update(rodando=True, erro="")
        try:
            return _sincronizar()
        except Exception as e:
            ESTADO["erro"] = str(e)
            raise
        finally:
            ESTADO.update(rodando=False, ultima=time.time())


def _sincronizar() -> dict:
    cfg = F.carregar_cfg()
    ind = _indice()
    vistos, pastas = ind.setdefault("arquivos", {}), ind.setdefault("pastas", {})
    _pasta(PASTA_DRIVE, "", pastas)
    remotos = {}
    # com o acesso "drive.file" a busca só enxerga os arquivos que a própria Fábrica criou
    for f in _q("trashed = false and mimeType != 'application/vnd.google-apps.folder'"):
        c = (f.get("appProperties") or {}).get("fabrica_caminho", "")
        if c and _seguro(c):
            if c not in remotos or str(f.get("modifiedTime", "")) > str(remotos[c].get("modifiedTime", "")):
                remotos[c] = f
    locais = arquivos_locais(cfg)
    enviados = baixados = apagados = conflitos = 0
    for c in sorted(set(locais) | set(remotos) | set(vistos)):
        arq = locais.get(c) or _local_de(c)
        rem = remotos.get(c)
        ant = vistos.get(c)
        md5_l = ""
        if arq.exists():
            st = arq.stat()
            md5_l = ant["md5"] if ant and ant.get("tam") == st.st_size and ant.get("mtime") == int(st.st_mtime) \
                else _md5(arq)
        try:
            if md5_l and rem:
                md5_r = rem.get("md5Checksum", "")
                if md5_l == md5_r:
                    pass
                elif ant and md5_r == ant.get("md5_r") and md5_l != ant.get("md5"):
                    rem = _enviar(arq, c, rem["id"], pastas) | {"id": rem["id"]}
                    enviados += 1
                elif ant and md5_l == ant.get("md5") and md5_r != ant.get("md5_r"):
                    _baixar(rem["id"], arq)
                    baixados += 1
                else:                                     # mudou dos dois lados (ou 1ª vez nos dois)
                    _conflito(arq, c, rem)
                    rem = _enviar(arq, c, rem["id"], pastas) | {"id": rem["id"]}
                    conflitos += 1
            elif md5_l and not rem:
                if ant and ant.get("id"):                 # apagado no outro aparelho: vai para a lixeira daqui
                    F._para_lixeira(arq)
                    vistos.pop(c, None)
                    apagados += 1
                    continue
                rem = _enviar(arq, c, "", pastas)
                enviados += 1
            elif rem and not md5_l:
                if ant:                                   # apagado aqui: vai para a lixeira do Drive
                    _drive("PATCH", f"{API}/files/{rem['id']}", json.dumps({"trashed": True}).encode(),
                           {"Content-Type": "application/json"})
                    vistos.pop(c, None)
                    apagados += 1
                    continue
                _baixar(rem["id"], arq)
                baixados += 1
            else:
                vistos.pop(c, None)
                continue
        except ErroNuvem:
            raise
        except OSError as e:
            F.registrar_falha(f"sincronização ({c})", e)
            continue
        if arq.exists() and rem:
            st = arq.stat()
            vistos[c] = {"id": rem.get("id", ""), "md5": _md5(arq), "tam": st.st_size, "mtime": int(st.st_mtime),
                         "md5_r": rem.get("md5Checksum") or _md5(arq)}
        _gravar_indice(ind)
    _gravar_indice(ind)
    ESTADO.update(enviados=enviados, baixados=baixados,
                  msg=f"{enviados} enviado(s), {baixados} baixado(s)" + (f", {apagados} apagado(s)" if apagados else "")
                  + (f", {conflitos} juntado(s)" if conflitos else ""))
    return {"enviados": enviados, "baixados": baixados, "apagados": apagados, "conflitos": conflitos}


def agendar() -> None:
    """Sincroniza logo (depois de um vídeo pronto, de entrar com o Google...)."""
    _ACORDA.set()
    iniciar()


def iniciar() -> None:
    """Liga a sincronização automática (só faz algo com a conta conectada)."""
    if _THREAD[0] is not None and _THREAD[0].is_alive():
        return

    def laco() -> None:
        time.sleep(15)
        while True:
            try:
                if conectada() and F.carregar_cfg().b("nuvem", "ligada", True):
                    sincronizar()
            except Exception as e:  # noqa: BLE001
                ESTADO["erro"] = str(e)
            _ACORDA.wait(A_CADA)
            _ACORDA.clear()
    _THREAD[0] = threading.Thread(target=laco, name="nuvem", daemon=True)
    _THREAD[0].start()
