"""Fábrica Dark 3.4.1 — o aviso de versão nova (igual ao Páginas, ao Investe.AI e ao Baixador).

A cada 6 horas (e uns segundos depois de abrir) a Fábrica olha a última versão publicada em
github.com/LimaBat/FabricaDark/releases. Saiu uma mais nova: aparece o aviso na tela (no celular, também uma
notificação; no Windows, um aviso do sistema) com "O que mudou" e "Atualizar agora":
  - FabricaDark.exe: baixa o .exe novo, fecha, troca o arquivo e abre de novo sozinho;
  - Fabrica.bat (o código em Python): baixa o código da versão nova, guarda os arquivos que vão mudar em
    _antes_da_<versão> e abre de novo pelo Fabrica.bat;
  - celular: abre o download do FabricaDark.apk (o Android pede para confirmar a instalação).
Os seus dados (config.ini, contas.json, roteiros, prontos, _cache...) nunca são mexidos.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import urllib.request
import zipfile
from pathlib import Path
from typing import Any, Callable

import fabrica as F

REPO = "LimaBat/FabricaDark"
API = f"https://api.github.com/repos/{REPO}/releases/latest"
SITE = "https://limabat.github.io/FabricaDark/"
VERSOES = f"https://github.com/{REPO}/releases"
ARQ_EXE = "FabricaDark.exe"
ARQ_APK = "FabricaDark.apk"
A_CADA = 6 * 3600

ESTADO: dict[str, Any] = {"nova": False, "versao": "", "notas": "", "pagina": VERSOES, "url_exe": "", "url_apk": "",
                          "url_zip": "", "tam_exe": 0, "sha_exe": "", "ultima": 0.0, "erro": "", "baixando": False,
                          "pct": 0, "etapa": ""}
AVISAR: list[Callable[[str, str], None]] = []       # a tela registra aqui como mostrar o aviso
_THREAD: list = [None]


def _v(s: str) -> tuple:
    return tuple(int(x) for x in re.findall(r"\d+", s or "")[:4]) or (0,)


def mais_nova(versao: str, atual: str = "") -> bool:
    return _v(versao) > _v(atual or F.VERSAO)


def _baixar_json(url: str) -> Any:
    req = urllib.request.Request(url, headers={"User-Agent": f"FabricaDark/{F.VERSAO}",
                                               "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=25) as r:
        return json.loads(r.read().decode("utf-8"))


def verificar() -> dict:
    """Olha a última versão publicada. Devolve o ESTADO (com "nova" = True se for mais nova que esta)."""
    try:
        d = _baixar_json(API)
    except Exception as e:  # noqa: BLE001 — sem internet ou o GitHub fora do ar: tenta na próxima
        ESTADO.update(erro=f"não consegui ver a última versão ({e})", ultima=time.time())
        return dict(ESTADO)
    versao = re.sub(r"^[vV]", "", str(d.get("tag_name") or ""))
    ativos = {a.get("name"): a for a in d.get("assets", []) if isinstance(a, dict)}
    exe = ativos.get(ARQ_EXE) or {}
    apk = ativos.get(ARQ_APK) or {}
    # só avisa quando o arquivo deste aparelho já foi publicado (o .exe e o .apk saem uns minutos depois da versão)
    precisa = ARQ_APK if F.ANDROID else (ARQ_EXE if F.CONGELADO else "")
    pronta = not precisa or bool((ativos.get(precisa) or {}).get("browser_download_url"))
    ESTADO.update(nova=bool(versao) and mais_nova(versao) and pronta, versao=versao,
                  notas=str(d.get("body") or "")[:4000],
                  pagina=str(d.get("html_url") or VERSOES), url_exe=str(exe.get("browser_download_url") or ""),
                  tam_exe=int(exe.get("size") or 0), sha_exe=str(exe.get("digest") or "").replace("sha256:", ""),
                  url_apk=str(apk.get("browser_download_url") or ""), url_zip=str(d.get("zipball_url") or ""),
                  ultima=time.time(), erro="")
    return dict(ESTADO)


def _avisar_uma_vez() -> None:
    """Uma vez por versão nova: o aviso na tela, a notificação do celular e (no Windows) o aviso do sistema."""
    marca = F.P_CACHE / "atualizacao_avisada.txt"
    try:
        if marca.exists() and marca.read_text(encoding="utf-8").strip() == ESTADO["versao"]:
            return
        marca.write_text(ESTADO["versao"], encoding="utf-8")
    except OSError:
        pass
    titulo = f"Fábrica Dark {ESTADO['versao']} saiu"
    texto = "Abra a Fábrica e clique em Atualizar agora." if not F.ANDROID else "Toque para baixar a versão nova."
    for f in AVISAR:
        try:
            f(titulo, texto)
        except Exception:  # noqa: BLE001
            pass
    if F.IS_WIN:
        _aviso_windows(titulo, texto)


def _aviso_windows(titulo: str, texto: str) -> None:
    """O aviso do canto da tela do Windows (mesmo com a janela da Fábrica fechada)."""
    esc = lambda s: s.replace("'", "''").replace("<", "").replace(">", "")  # noqa: E731
    ps = ("[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime]"
          " > $null; $x = [Windows.UI.Notifications.ToastNotificationManager]::GetTemplateContent("
          "[Windows.UI.Notifications.ToastTemplateType]::ToastText02); $t = $x.GetElementsByTagName('text'); "
          f"$t.Item(0).AppendChild($x.CreateTextNode('{esc(titulo)}')) > $null; "
          f"$t.Item(1).AppendChild($x.CreateTextNode('{esc(texto)}')) > $null; "
          "$app = '{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}\\WindowsPowerShell\\v1.0\\powershell.exe'; "
          "[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier($app).Show("
          "[Windows.UI.Notifications.ToastNotification]::new($x))")
    try:
        subprocess.Popen(["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", ps], **F.SP)
    except Exception:  # noqa: BLE001
        pass


def iniciar() -> None:
    """Liga a verificação automática (uns segundos depois de abrir e a cada 6 horas)."""
    if _THREAD[0] is not None and _THREAD[0].is_alive():
        return

    def laco() -> None:
        time.sleep(40)
        while True:
            try:
                if F.carregar_cfg().b("atualizar", "avisar", True):
                    verificar()
                    if ESTADO["nova"]:
                        _avisar_uma_vez()
            except Exception as e:  # noqa: BLE001
                F.registrar_falha("aviso de versão nova", e)
            time.sleep(A_CADA)
    _THREAD[0] = threading.Thread(target=laco, name="atualizar", daemon=True)
    _THREAD[0].start()


# ---------------------------------------------------------------- atualizar agora
def _baixar(url: str, destino: Path, tam: int = 0) -> None:
    req = urllib.request.Request(url, headers={"User-Agent": f"FabricaDark/{F.VERSAO}"})
    tmp = destino.with_name(destino.name + ".part")
    with urllib.request.urlopen(req, timeout=60) as r, open(tmp, "wb") as f:
        total = tam or int(r.headers.get("Content-Length") or 0)
        feito = 0
        while True:
            bloco = r.read(1 << 18)
            if not bloco:
                break
            f.write(bloco)
            feito += len(bloco)
            if total:
                ESTADO["pct"] = min(99, int(feito * 100 / total))
    tmp.replace(destino)


def _abrir_depois(comando: list[str]) -> None:
    """Roda o ajudante desligado da Fábrica (ele espera a Fábrica fechar) e fecha a Fábrica."""
    if F.IS_WIN:      # sem janela, num grupo próprio (não fecha junto com a Fábrica)
        subprocess.Popen(comando, creationflags=0x00000200 | 0x08000000, close_fds=True)
    else:
        subprocess.Popen(comando, close_fds=True, start_new_session=True)
    threading.Thread(target=lambda: (time.sleep(1.5), os._exit(0)), daemon=True).start()


def _atualizar_exe() -> str:
    exe = Path(sys.executable).resolve()
    novo = exe.with_name(exe.stem + ".novo.exe")
    ESTADO["etapa"] = "baixando o FabricaDark.exe novo"
    _baixar(ESTADO["url_exe"], novo, ESTADO["tam_exe"])
    if ESTADO["tam_exe"] and novo.stat().st_size != ESTADO["tam_exe"]:
        novo.unlink(missing_ok=True)
        raise F.ErroUsuario("o download veio incompleto; tente de novo")
    if ESTADO["sha_exe"]:
        h = hashlib.sha256(novo.read_bytes()).hexdigest()
        if h.lower() != ESTADO["sha_exe"].lower():
            novo.unlink(missing_ok=True)
            raise F.ErroUsuario("o arquivo baixado não confere com o publicado; tente de novo")
    ajudante = F.P_CACHE / "atualizar_exe.cmd"
    ajudante.write_text(
        "@echo off\r\nchcp 65001 >nul\r\nset /a n=0\r\n:tenta\r\n"
        "move /y \"%~1\" \"%~1.antigo\" >nul 2>&1 && goto troca\r\n"
        "set /a n+=1\r\nif %n% GEQ 90 goto fim\r\nping -n 2 127.0.0.1 >nul\r\ngoto tenta\r\n"
        ":troca\r\nmove /y \"%~2\" \"%~1\" >nul\r\nstart \"\" \"%~1\"\r\n"
        "ping -n 6 127.0.0.1 >nul\r\ndel \"%~1.antigo\" >nul 2>&1\r\n:fim\r\n", encoding="utf-8")
    _abrir_depois(["cmd", "/c", str(ajudante), str(exe), str(novo)])
    return f"Baixei a versão {ESTADO['versao']}: a Fábrica vai fechar e abrir de novo sozinha."


CODIGO = re.compile(r"^(fabrica[\w]*\.pyw?|Fabrica\.bat|LEIA-ME\.txt|fabrica\.ico|interface/.+|bonecos/.+)$")
SO_SE_FALTAR = re.compile(r"^(musicas|efeitos|fontes)/.+$")


def _atualizar_codigo() -> str:
    """Pelo Fabrica.bat: troca os arquivos do programa pelos da versão nova (com cópia dos antigos)."""
    ESTADO["etapa"] = "baixando o código da versão nova"
    zarq = F.P_CACHE / "atualizacao.zip"
    _baixar(ESTADO["url_zip"], zarq)
    backup = F.BASE / f"_antes_da_{ESTADO['versao']}"
    trocados = 0
    with zipfile.ZipFile(zarq) as z:
        for nome in z.namelist():
            rel = nome.split("/", 1)[1] if "/" in nome else ""
            if not rel or nome.endswith("/") or ".." in rel.split("/"):
                continue
            destino = F.BASE / rel
            if CODIGO.match(rel):
                dados = z.read(nome)
                if destino.exists():
                    if destino.read_bytes() == dados:
                        continue
                    (backup / rel).parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(destino, backup / rel)
                destino.parent.mkdir(parents=True, exist_ok=True)
                destino.write_bytes(dados)
                trocados += 1
            elif SO_SE_FALTAR.match(rel) and not destino.exists():
                destino.parent.mkdir(parents=True, exist_ok=True)
                destino.write_bytes(z.read(nome))
    zarq.unlink(missing_ok=True)
    bat = F.BASE / "Fabrica.bat"
    if F.IS_WIN and bat.exists():
        ajudante = F.P_CACHE / "reabrir.cmd"
        ajudante.write_text("@echo off\r\nping -n 4 127.0.0.1 >nul\r\ncd /d \"%~dp1\"\r\ncall \"%~1\"\r\n",
                            encoding="utf-8")
        _abrir_depois(["cmd", "/c", str(ajudante), str(bat)])
        return (f"Versão {ESTADO['versao']} instalada ({trocados} arquivo(s); os antigos estão em {backup.name}). "
                "A Fábrica vai fechar e abrir de novo sozinha.")
    return f"Versão {ESTADO['versao']} instalada ({trocados} arquivo(s)). Feche e abra a Fábrica de novo."


def atualizar(ponte: Any = None) -> str:
    """O botão "Atualizar agora"."""
    if not ESTADO["versao"]:
        verificar()
    if not ESTADO["nova"]:
        return f"Você já está na versão mais nova ({F.VERSAO})."
    if ESTADO["baixando"]:
        return "Já estou baixando a versão nova…"
    ESTADO.update(baixando=True, pct=0, erro="")
    try:
        if F.ANDROID:
            url = ESTADO["url_apk"] or ESTADO["pagina"]
            if ponte is not None:
                ponte.abrir_url(url)
            return "Abri o download do FabricaDark.apk: quando terminar, toque nele para instalar por cima."
        if F.CONGELADO and ESTADO["url_exe"]:
            return _atualizar_exe()
        if ESTADO["url_zip"]:
            return _atualizar_codigo()
        raise F.ErroUsuario("a versão nova ainda não tem os arquivos publicados; tente daqui a pouco")
    except Exception as e:
        ESTADO["erro"] = str(e)
        raise
    finally:
        ESTADO.update(baixando=False, etapa="")


_DISCO: list = [0.0, ""]


def versao_no_disco() -> str:
    """3.8.3: a versão do fabrica.py que está na pasta agora. Quando alguém instala os arquivos novos com a Fábrica
    aberta, ela continua rodando a versão antiga (que já estava na memória) até fechar e abrir de novo."""
    if F.CONGELADO or F.ANDROID:
        return ""
    arq = Path(F.BASE) / "fabrica.py"
    try:
        mt = arq.stat().st_mtime
        if mt != _DISCO[0]:
            _DISCO[0], _DISCO[1] = mt, ""
            with open(arq, encoding="utf-8") as f:
                for _ in range(120):
                    m = re.match(r'VERSAO\s*=\s*"([^"]+)"', f.readline())
                    if m:
                        _DISCO[1] = m.group(1)
                        break
    except OSError:
        return ""
    return _DISCO[1] if _DISCO[1] and _DISCO[1] != F.VERSAO else ""


def reabrir() -> str:
    """3.8.3: fecha a Fábrica e abre de novo pelo Fabrica.bat (para usar a versão que já está na pasta)."""
    bat = Path(F.BASE) / "Fabrica.bat"
    if not (F.IS_WIN and bat.exists()):
        raise F.ErroUsuario("feche a Fábrica e abra de novo para usar a versão nova")
    ajudante = F.P_CACHE / "reabrir.cmd"
    ajudante.write_text("@echo off\r\nping -n 4 127.0.0.1 >nul\r\ncd /d \"%~dp1\"\r\ncall \"%~1\"\r\n",
                        encoding="utf-8")
    _abrir_depois(["cmd", "/c", str(ajudante), str(bat)])
    return "A Fábrica vai fechar e abrir de novo sozinha, já na versão nova."


def resumo() -> dict:
    """O que a tela precisa (vai junto do /api/estado). 3.8.3: `no_disco` = a versão já instalada na pasta, quando
    ela é diferente da que está aberta (falta fechar e abrir de novo)."""
    r = {k: ESTADO[k] for k in ("nova", "versao", "notas", "pagina", "baixando", "pct", "etapa", "erro")}
    r["no_disco"] = versao_no_disco()
    return r

