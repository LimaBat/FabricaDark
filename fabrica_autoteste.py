"""Fábrica Dark 3.4 — autoteste do programa empacotado (FabricaDark.exe e app de Android).

Roda no GitHub a cada versão nova: abre o programa numa pasta de dados vazia, confere se tudo o que vem dentro dele
está lá (interface, bonecos, músicas, fontes, módulos, edge-tts, FFmpeg), liga o servidor da janela, pede a página e
gera um vídeo curto de Ciência do começo ao fim. O resultado vai para autoteste.log (e o vídeo, autoteste.mp4).
"""
from __future__ import annotations

import importlib
import json
import shutil
import threading
import time
import traceback
import urllib.request
from pathlib import Path
from typing import Any

import fabrica as F

MODULOS = ["fabrica_ia", "fabrica_previa", "fabrica_thumb", "fabrica_presets", "fabrica_cronograma", "fabrica_fila",
           "fabrica_referencias", "fabrica_postar", "fabrica_revisao", "fabrica_aprovar", "fabrica_anim",
           "fabrica_elenco", "fabrica_cenas", "fabrica_bonecos", "fabrica_programa", "fabrica_formatos",
           "fabrica_historias", "fabrica_medidor", "fabrica_pacotes"]

ROTEIRO = """TITULO: REMELA no olho: do que ela é feita?
MODO: ciencia
BONECOS: P E
PALAVRA: REMELA

> lab: P surpreso, E desanimado
P: Remela no olho: do que ela é *feita*, afinal?

> lousa: LÁGRIMA | gota + olho | 3 camadas
E: A lágrima tem três camadas: água, *gordura* e um muco grudento.

> cena: noite; gota some; olho
P: De noite a lágrima junta no *canto* do olho e a água evapora.

> lab: P feliz, E surpreso
E: Resumindo: remela é a sujeira que o olho tirou enquanto você *dormia*.

POST:
GANCHO: Remela no olho: do que ela é feita?
EXPLICACAO: É lágrima que secou no canto do olho.
PERGUNTA: Você também acorda com remela?
TITULOS: REMELA no olho: do que ela é feita?
AREA: corpohumano
ASSUNTOS: remela, olho, lagrima
"""


def rodar(app: Any, pasta: Path, com_video: bool = True) -> int:
    pasta.mkdir(parents=True, exist_ok=True)
    linhas: list[str] = [f"Fábrica Dark {F.VERSAO} — autoteste ({time.strftime('%Y-%m-%d %H:%M:%S')})",
                         f"código: {F.RAIZ}", f"dados: {F.BASE}"]
    falhas: list[str] = []

    def conf(nome: str, cond: bool, det: str = "") -> bool:
        linhas.append(("  ok  " if cond else "  XX  ") + nome + (f" — {det}" if det else ""))
        if not cond:
            falhas.append(nome)
        return cond

    def passo(nome: str, func) -> Any:
        try:
            return func()
        except Exception as e:  # noqa: BLE001
            conf(nome, False, f"{e.__class__.__name__}: {e}")
            linhas.append(traceback.format_exc())
            return None

    passo("pastas", F.garantir_pastas)
    conf("interface", (F.RAIZ / "interface" / "index.html").exists())
    conf("bonecos", (F.RAIZ / "bonecos" / "proton.png").exists())
    conf("músicas copiadas para a pasta de dados", any(F.P_MUSICAS.rglob("*.mp3")))
    conf("efeitos", any(F.P_EFEITOS.glob("*.mp3")))
    conf("fontes", any(F.P_FONTES.glob("*.ttf")))
    conf("config.ini criado", F.CONFIG_ARQ.exists())
    for m in MODULOS:
        passo(f"módulo {m}", lambda m=m: importlib.import_module(m))
    passo("componentes", F.garantir_dependencias)
    v = passo("edge-tts", lambda: __import__("fabrica_pacotes").versao_embutida())
    conf("edge-tts dentro do programa", bool(v and v != "0"), str(v))
    passo("pillow", lambda: __import__("PIL.Image"))
    ff = passo("FFmpeg", lambda: (F.garantir_ffmpeg(), F.FFMPEG)[1])
    conf("FFmpeg encontrado", bool(ff), str(ff))
    if ff:                                    # no celular: o Android deixa rodar o FFmpeg que vem no app?
        import subprocess
        r = passo("FFmpeg roda", lambda: subprocess.run([str(ff), "-hide_banner", "-version"], capture_output=True,
                                                         text=True, timeout=60, **F.SP))
        if r is not None:
            conf("FFmpeg roda", r.returncode == 0, (r.stdout or r.stderr or "").splitlines()[0][:80] if (r.stdout or r.stderr) else "")

    def servidor() -> None:
        srv = app.Servidor(("127.0.0.1", 0), app.Handler)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        porta = srv.server_address[1]
        with urllib.request.urlopen(f"http://127.0.0.1:{porta}/?t={app.TOKEN}", timeout=20) as r:
            html = r.read().decode("utf-8", "replace")
        conf("página da janela", r.status == 200 and "Fábrica" in html, f"{len(html)} bytes")
        req = urllib.request.Request(f"http://127.0.0.1:{porta}/api/estado?log=0&av=0",
                                     headers={"X-T": app.TOKEN, "Host": "127.0.0.1"})
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                d = json.loads(r.read().decode("utf-8"))
            conf("estado do programa", d.get("versao") == F.VERSAO, str(d.get("versao")))
        except Exception as e:  # noqa: BLE001
            linhas.append(f"  (estado: {e})")
        srv.shutdown()
    passo("servidor da janela", servidor)
    # 3.4: a 1ª fase (tudo menos o vídeo) já fica registrada — no emulador o vídeo pode demorar
    (pasta / "autoteste.log").write_text("\n".join(linhas + [f"FASE 1: {'OK' if not falhas else 'FALHOU'}",
                                                              "(gerando o vídeo de teste…)"]), encoding="utf-8")

    if com_video and ff:
        def video() -> None:
            F.salvar_config({("roteiro", "aprovar_antes"): "nao", ("video", "uso_do_pc"): "maximo",
                             ("elenco", "voz_p"): "pt-BR-AntonioNeural", ("elenco", "voz_e"): "pt-BR-FranciscaNeural"})
            cfg = F.carregar_cfg()
            arq = F.P_ROTEIROS / "autoteste_remela.txt"
            arq.write_text(ROTEIRO, encoding="utf-8")
            t0 = time.time()
            saida = F.produzir(arq, cfg)
            dur = F.duracao_midia(saida) if hasattr(F, "duracao_midia") else 0.0
            conf("vídeo de Ciência gerado", saida.exists() and saida.stat().st_size > 100_000,
                 f"{saida.name}, {saida.stat().st_size // 1024} KB, {dur:.1f} s, {time.time() - t0:.0f} s para gerar")
            shutil.copy2(saida, pasta / "autoteste.mp4")
            textos = sorted(p.name for p in F.P_PRONTOS.rglob("*") if p.is_file())
            linhas.append("  arquivos prontos: " + ", ".join(textos))
        passo("vídeo de Ciência", video)

    linhas.append(f"RESULTADO: {'OK' if not falhas else 'FALHOU: ' + '; '.join(falhas)}")
    (pasta / "autoteste.log").write_text("\n".join(linhas), encoding="utf-8")
    return 0 if not falhas else 1
