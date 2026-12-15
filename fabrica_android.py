"""Fábrica Dark 3.4 (item 12) — a entrada do app de Android.

O app (android/) é só a janela: o FabricaService liga o Python e chama iniciar() daqui. Daí para frente é a MESMA
Fábrica do PC — o mesmo motor, a mesma tela, a mesma fila — com os dados na pasta FabricaDark do celular (ou na
pasta do app, sem a permissão de arquivos) e o FFmpeg que vem dentro do app. No PC este arquivo não é usado.
"""
from __future__ import annotations

import os
from pathlib import Path


class Ponte:
    """O que o motor pede ao Android (com.limabat.fabricadark.Ponte, em Java)."""

    def __init__(self) -> None:
        from java import jclass  # type: ignore  # noqa: PLC0415 — só existe no celular (Chaquopy)
        self._j = jclass("com.limabat.fabricadark.Ponte")
        self._galeria: dict[str, str] = {}

    def abrir_url(self, url: str) -> None:
        self._j.abrirUrl(url)

    def abrir_arquivo(self, caminho: str) -> None:
        if caminho.lower().endswith(".mp4"):
            onde = self.para_galeria(caminho, Path(caminho).name)
            if onde.startswith("content://"):
                self.abrir_url(onde)               # abre no player/galeria do celular
                return
            raise RuntimeError("O vídeo está na galeria do celular e na pasta FabricaDark/prontos.")
        raise RuntimeError(f"No celular, abra pelo gerenciador de arquivos: {caminho}")

    def para_galeria(self, caminho: str, nome: str) -> str:
        if caminho not in self._galeria:           # cada vídeo entra na galeria uma vez só
            self._galeria[caminho] = str(self._j.salvarNaGaleria(caminho, nome))
        return self._galeria[caminho]

    def notificar(self, titulo: str, texto: str, pct: int) -> None:
        self._j.notificar(titulo, texto, int(pct))

    def ocupado(self, sim: bool) -> None:
        self._j.ocupado(bool(sim))

    def avisar_atualizacao(self, titulo: str, texto: str, url: str) -> None:
        """3.4.1: a notificação "versão nova" (tocar nela baixa o FabricaDark.apk novo)."""
        self._j.avisarAtualizacao(titulo, texto, url)


def iniciar(dados: str, ffmpeg: str, ffprobe: str, temp: str) -> str:
    """Liga a Fábrica no celular e devolve o endereço da página (o WebView do app abre esse endereço)."""
    os.environ["FABRICA_DADOS"] = dados
    os.environ["FABRICA_FFMPEG"] = ffmpeg
    os.environ["FABRICA_FFPROBE"] = ffprobe
    os.environ["FABRICA_ANDROID"] = "1"
    os.environ.setdefault("TMPDIR", temp)
    Path(dados).mkdir(parents=True, exist_ok=True)
    try:
        import certifi
        os.environ.setdefault("SSL_CERT_FILE", certifi.where())
    except Exception:  # noqa: BLE001
        pass
    import fabrica_app as APP
    return APP.iniciar_android(Ponte())


def autoteste() -> None:
    """O teste automático do app (o mesmo do FabricaDark.exe), rodando no emulador do GitHub: escreve
    FabricaDark/autoteste/autoteste.log (e o vídeo de teste) na pasta de dados."""
    import threading

    import fabrica as F
    import fabrica_app as APP
    import fabrica_autoteste as AT

    def rodar() -> None:
        pasta = F.BASE / "autoteste"
        try:
            AT.rodar(APP, pasta)
        except Exception as e:  # noqa: BLE001
            pasta.mkdir(parents=True, exist_ok=True)
            (pasta / "autoteste.log").write_text(f"RESULTADO: FALHOU: {e!r}", encoding="utf-8")
    threading.Thread(target=rodar, name="autoteste", daemon=True).start()
