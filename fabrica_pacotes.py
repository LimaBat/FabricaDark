"""Fábrica Dark 3.4 — o edge-tts mais novo sem pip (no FabricaDark.exe e no celular).

A Microsoft muda o serviço das vozes de vez em quando, e o edge-tts sai logo com a correção. Pelo Fabrica.bat o pip
atualiza o edge-tts a cada 3 dias. No FabricaDark.exe e no app do celular não existe pip: aqui a Fábrica baixa do PyPI a
"roda" da versão nova (um .whl, que é um zip só com código Python) para _cache/pacotes e põe esse arquivo na frente do
caminho de importação. Sem internet (ou se a versão nova não abrir), fica a que veio dentro do programa.
"""
from __future__ import annotations

import json
import re
import shutil
import sys
import time
import urllib.request
import zipfile
from pathlib import Path

import fabrica as F

URL = "https://pypi.org/pypi/edge-tts/json"
A_CADA = 3 * 86400            # verifica a cada 3 dias (igual ao Fabrica.bat)


def _pasta() -> Path:
    return F.P_CACHE / "pacotes"


def _versao(v: str) -> tuple:
    return tuple(int(x) for x in re.findall(r"\d+", v)[:4]) or (0,)


def _versao_da_roda(arq: Path) -> str:
    partes = arq.name.split("-")
    return partes[1] if len(partes) > 2 else "0"


def versao_embutida() -> str:
    try:
        from importlib.metadata import version
        return version("edge-tts")
    except Exception:  # noqa: BLE001
        return "0"


def roda_baixada() -> Path | None:
    rodas = sorted(_pasta().glob("edge_tts-*-py3-none-any.whl"), key=lambda p: _versao(_versao_da_roda(p)))
    return rodas[-1] if rodas else None


def _esquecer_edge_tts() -> None:
    for m in [k for k in sys.modules if k == "edge_tts" or k.startswith("edge_tts.")]:
        del sys.modules[m]


def usar_edge_tts_novo() -> str:
    """Põe a versão baixada na frente (se for mais nova que a embutida e abrir direito). Devolve a versão em uso."""
    roda = roda_baixada()
    if roda is None or _versao(_versao_da_roda(roda)) <= _versao(versao_embutida()) or not zipfile.is_zipfile(roda):
        return versao_embutida()
    caminho = str(roda)
    if caminho not in sys.path:
        sys.path.insert(0, caminho)
    _esquecer_edge_tts()
    try:
        import edge_tts  # noqa: F401
        return _versao_da_roda(roda)
    except Exception as e:  # noqa: BLE001 — a nova pede algo que não veio no programa: volta para a embutida
        if caminho in sys.path:
            sys.path.remove(caminho)
        _esquecer_edge_tts()
        F.registrar_falha(f"edge-tts {_versao_da_roda(roda)} (baixado)", e)
        return versao_embutida()


def atualizar_edge_tts(forcar: bool = False) -> str:
    """Baixa a versão nova do edge-tts (vale na próxima vez que a Fábrica abrir). Devolve a versão baixada ou ""."""
    pasta = _pasta()
    marca = pasta / "ultima_verificacao.txt"
    if not forcar and marca.exists() and time.time() - marca.stat().st_mtime < A_CADA:
        return ""
    try:
        pasta.mkdir(parents=True, exist_ok=True)
        req = urllib.request.Request(URL, headers={"User-Agent": F.UA})
        with urllib.request.urlopen(req, timeout=20) as r:
            dados = json.loads(r.read().decode("utf-8"))
        nova = str(dados["info"]["version"])
        atual = roda_baixada()
        ja_tem = max(_versao(versao_embutida()), _versao(_versao_da_roda(atual)) if atual else (0,))
        if _versao(nova) <= ja_tem:
            marca.write_text(nova, encoding="utf-8")
            return ""
        url = next(u["url"] for u in dados.get("urls", []) if str(u.get("filename", "")).endswith("py3-none-any.whl"))
        destino = pasta / f"edge_tts-{nova}-py3-none-any.whl"
        tmp = destino.with_name(destino.name + ".part")
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": F.UA}), timeout=60) as r, \
                open(tmp, "wb") as f:
            shutil.copyfileobj(r, f)
        if not zipfile.is_zipfile(tmp):
            tmp.unlink(missing_ok=True)
            return ""
        tmp.replace(destino)
        for velha in pasta.glob("edge_tts-*.whl"):
            if velha != destino:
                velha.unlink(missing_ok=True)
        marca.write_text(nova, encoding="utf-8")
        F.msg(f"edge-tts {nova} baixado (vale na próxima vez que a Fábrica abrir).", "fraco")
        return nova
    except Exception:  # noqa: BLE001 — sem internet: tenta de novo outro dia
        return ""
