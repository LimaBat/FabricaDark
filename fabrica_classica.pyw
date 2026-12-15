#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
==================================================================
  FÁBRICA DARK — interface
  Abra pelo Fabrica.bat (sem a tela preta do cmd).
  Motor dos vídeos: fabrica.py · animações: fabrica_anim.py · IA: fabrica_ia.py
==================================================================
"""
from __future__ import annotations

import asyncio
import configparser
import importlib.util
import queue
import re
import subprocess
import sys
import threading
import time
import tkinter as tk
import traceback
import webbrowser
from pathlib import Path
from tkinter import filedialog, messagebox
from typing import Any, Callable

BASE = Path(__file__).resolve().parent
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))


def _erro_fatal(texto: str) -> None:
    try:
        (BASE / "_cache").mkdir(exist_ok=True)
        (BASE / "_cache" / "erro_interface.log").write_text(texto, encoding="utf-8")
    except Exception:
        pass
    try:
        raiz = tk.Tk()
        raiz.withdraw()
        messagebox.showerror("Fábrica Dark", texto[-1800:])
        raiz.destroy()
    except Exception:
        pass


try:
    import customtkinter as ctk
    from PIL import Image

    import fabrica as F
    import fabrica_ia as IA
except Exception:
    _erro_fatal("Não consegui abrir a Fábrica Dark:\n\n" + traceback.format_exc()
                + "\n\nFeche e abra de novo pelo Fabrica.bat (ele instala o que falta).")
    raise SystemExit(1)


# ======================================================================
#  Visual
# ======================================================================
COR = {
    "fundo": "#0b0b0f", "lateral": "#101015", "cartao": "#16161d", "cartao2": "#1f1f28", "cartao3": "#282833",
    "borda": "#2a2a36", "borda2": "#3b3b4a", "texto": "#eeeef3", "suave": "#9b9baa", "fraco": "#636372",
    "acento": "#e5383b", "acento_hover": "#c62b2e", "acento_fundo": "#2b1215",
    "amarelo": "#ffd60a", "verde": "#2dd36f", "laranja": "#f5a524", "vermelho": "#ff5c5c", "azul": "#4dabf7",
    "roxo": "#a78bfa", "rosa": "#ff6fae", "ciano": "#22d3ee",
}
PALETA_SERIE = ["#e5383b", "#4dabf7", "#a78bfa", "#2dd36f", "#f5a524", "#ff6fae", "#22d3ee", "#f97316"]
STATUS = {
    "novo": ("NOVO", COR["azul"]), "alterado": ("ALTERADO", COR["laranja"]), "pronto": ("PRONTO", COR["verde"]),
    "gerando": ("GERANDO", COR["amarelo"]), "erro": ("ERRO", COR["vermelho"]),
}
STATUS_TEMA = {"ideia": ("IDEIA", COR["suave"]), "roteiro": ("ROTEIRO", COR["azul"]),
               "video": ("VÍDEO PRONTO", COR["verde"]), "postado": ("POSTADO", COR["roxo"])}
FILTROS_TEMA = {"Todas": "", "Só ideias": "ideia", "Com roteiro": "roteiro", "Com vídeo": "video",
                "Postadas": "postado"}
# fatia da barra de progresso que cada etapa ocupa dentro de um vídeo
ETAPAS = {"voz": (0.0, 0.15), "midia": (0.15, 0.30), "cenas": (0.30, 0.62), "render": (0.62, 1.0)}
TITULO_OPCOES = {"Não mostrar": "0", "2 segundos": "2", "3 segundos": "3", "5 segundos": "5",
                 "8 segundos": "8", "O vídeo todo": "999"}
FRASE_TESTE = "Em 1999, uma cidade inteira acordou… e ninguém sabia explicar o que tinha acontecido."
INSERIR = "＋  Inserir cena"
MODELOS_CENA = {
    "Vídeo de fundo": "> video: rain city night\nNarração desta cena.\n",
    "Foto": "> foto: old abandoned house\nNarração desta cena.\n",
    "Foto histórica (wiki)": "> wiki: Nome do lugar, prédio ou evento\nNarração desta cena.\n",
    "Mapa animado": "> mapa: Cidade, UF | detalhe curto\nNarração desta cena.\n",
    "Número animado": "> numero: R$ 1,2 bilhão | legenda curta\nNarração desta cena.\n",
    "Linha do tempo": "> linha do tempo: 1913 Fato | 1950 Fato | 1999 Fato\nNarração desta cena.\n",
    "Manchete de jornal": "> jornal: MANCHETE DA ÉPOCA | linha fina | 1999\nNarração desta cena.\n",
    "Frase de impacto": "> frase: e ninguém explicou\nE ninguém explicou.\n",
    "Ilustração por IA": "> ilustracao: abandoned hospital corridor at night\nNarração desta cena.\n",
    "Tela escura": "> escuro\nNarração desta cena.\n",
    "Letreiro na tela (@)": "@ São Paulo, 1999\n",
}
AJUDA_CENAS = (
    "TIPOS DE CENA (linha começando com >)\n\n"
    "> video: termos em inglês        vídeo de fundo (Pixabay)\n"
    "> foto: termos em inglês         foto de fundo\n"
    "> wiki: nome próprio             foto real antiga (Wikimedia), com cor de arquivo\n"
    "> mapa: Lugar, UF | detalhe      mapa do Brasil com zoom e pino\n"
    "> numero: valor | legenda        número subindo na tela\n"
    "> linha do tempo: ano fato | ... marcos aparecendo um a um\n"
    "> jornal: MANCHETE | linha | ano  página de jornal girando\n"
    "> frase: texto curto             frase de impacto, palavra por palavra\n"
    "> ilustracao: descrição em inglês  desenho feito por IA (marcado na tela)\n"
    "> escuro                         tela escura\n"
    "> meu_arquivo.jpg                uma imagem/vídeo seu da pasta midias\n\n"
    "EXTRAS\n"
    "@ texto            escreve o texto na tela, digitado (não é narrado)\n"
    "*palavra*          destaca a palavra na legenda\n"
    "SERIE: nome        mostra o nome da série acima do título\n"
    "// comentário      é ignorado\n"
    "POST:              daqui para baixo é a legenda do post + #hashtags"
)


def fonte(tam: int = 13, negrito: bool = False, italico: bool = False) -> ctk.CTkFont:
    return ctk.CTkFont(size=tam, weight="bold" if negrito else "normal", slant="italic" if italico else "roman")


def sem_astral(s: str) -> str:
    """O Tk do Windows às vezes não desenha emojis fora do plano básico: troca por nada."""
    return "".join(c for c in s if ord(c) <= 0xFFFF)


def resumir(s: str, n: int) -> str:
    s = sem_astral(s).strip()
    return s if len(s) <= n else s[: n - 1].rstrip() + "…"


def misturar(c1: str, c2: str, t: float) -> str:
    """Cor entre c1 (t=0) e c2 (t=1)."""
    a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{int(x + (y - x) * t):02x}" for x, y in zip(a, b))


def botao(master: Any, texto: str, comando: Callable[[], Any], tipo: str = "normal",
          largura: int = 120, altura: int = 34) -> ctk.CTkButton:
    estilos: dict[str, dict[str, Any]] = {
        "acento": {"fg_color": COR["acento"], "hover_color": COR["acento_hover"], "text_color": "#ffffff"},
        "normal": {"fg_color": COR["cartao2"], "hover_color": COR["cartao3"], "text_color": COR["texto"]},
        "fantasma": {"fg_color": "transparent", "hover_color": COR["cartao2"], "text_color": COR["suave"],
                     "border_width": 1, "border_color": COR["borda"]},
        "texto": {"fg_color": "transparent", "hover_color": COR["cartao2"], "text_color": COR["suave"]},
    }
    return ctk.CTkButton(master, text=texto, command=comando, width=largura, height=altura, corner_radius=9,
                         font=fonte(13 if altura >= 32 else 12, tipo == "acento"), **estilos[tipo])


def cartao(master: Any, **extra: Any) -> ctk.CTkFrame:
    return ctk.CTkFrame(master, fg_color=COR["cartao"], corner_radius=14, border_width=1,
                        border_color=COR["borda"], **extra)


def chip(master: Any, texto: str, cor: str, suave: bool = True) -> ctk.CTkLabel:
    """Etiqueta pequena e arredondada."""
    if suave:
        return ctk.CTkLabel(master, text=f" {texto} ", font=fonte(10, True), text_color=cor, height=20,
                            fg_color=misturar(COR["cartao"], cor, 0.18), corner_radius=6)
    return ctk.CTkLabel(master, text=f" {texto} ", font=fonte(10, True), text_color="#111111", height=20,
                        fg_color=cor, corner_radius=6)


def titulo_pagina(master: Any, titulo: str, sub: str = "") -> tuple[ctk.CTkFrame, ctk.CTkLabel, ctk.CTkFrame]:
    """Cabeçalho padrão: título + subtítulo à esquerda, área de ações à direita."""
    topo = ctk.CTkFrame(master, fg_color="transparent")
    topo.grid_columnconfigure(0, weight=1)
    ctk.CTkLabel(topo, text=titulo, font=fonte(24, True), text_color=COR["texto"]).grid(row=0, column=0, sticky="w")
    lbl = ctk.CTkLabel(topo, text=sub, font=fonte(13), text_color=COR["suave"])
    lbl.grid(row=1, column=0, sticky="w")
    acoes = ctk.CTkFrame(topo, fg_color="transparent")
    acoes.grid(row=0, column=1, rowspan=2, sticky="e")
    return topo, lbl, acoes


def menu_popup(widget: Any, itens: list[tuple[str, Callable[[], Any]] | None]) -> None:
    m = tk.Menu(widget, tearoff=0, bg=COR["cartao2"], fg=COR["texto"], activebackground=COR["acento"],
                activeforeground="#ffffff", bd=0, relief="flat", font=("Segoe UI", 10))
    for it in itens:
        if it is None:
            m.add_separator()
        else:
            m.add_command(label=it[0], command=it[1])
    try:
        m.tk_popup(widget.winfo_rootx(), widget.winfo_rooty() + widget.winfo_height())
    finally:
        m.grab_release()


def texto_tk(caixa: Any) -> tk.Text:
    """O tkinter.Text de verdade que fica dentro do CTkTextbox (para usar marcas, busca etc.)."""
    interno = getattr(caixa, "_textbox", None)
    return interno if isinstance(interno, tk.Text) else caixa


def tocar_audio(caminho: Path) -> None:
    """Toca um mp3 dentro do próprio app (Windows MCI); se não der, abre no player padrão."""
    if F.IS_WIN:
        try:
            import ctypes
            mci = ctypes.windll.winmm.mciSendStringW  # type: ignore[attr-defined]
            mci("close fabrica_amostra", None, 0, None)
            if mci(f'open "{caminho}" type mpegvideo alias fabrica_amostra', None, 0, None) == 0:
                mci("play fabrica_amostra", None, 0, None)
                return
        except Exception:
            pass
    F.abrir(caminho)


def mostrar_na_pasta(p: Path) -> None:
    if F.IS_WIN:
        subprocess.Popen(["explorer", "/select,", str(p)])
    else:
        F.abrir(p.parent)


def _dentro(widget: Any) -> bool:
    """O mouse ainda está em cima de `widget` (ou de algo dentro dele)?"""
    try:
        x, y = widget.winfo_pointerxy()
        w = widget.winfo_containing(x, y)
    except (tk.TclError, KeyError):
        return False
    if w is None:
        return False
    alvo, nome = str(widget), str(w)
    return nome == alvo or nome.startswith(alvo + ".")


# ======================================================================
#  Barra lateral
# ======================================================================
class ItemNav(ctk.CTkFrame):
    def __init__(self, master: Any, icone: str, texto: str, ao_clicar: Callable[[], None]):
        super().__init__(master, height=44, corner_radius=10, fg_color="transparent")
        self.ao_clicar = ao_clicar
        self.ativo = False
        self.grid_propagate(False)
        self.grid_columnconfigure(2, weight=1)
        self.grid_rowconfigure(0, weight=1)
        self.marca = ctk.CTkFrame(self, width=4, height=22, corner_radius=2, fg_color="transparent")
        self.marca.grid(row=0, column=0, padx=(3, 8))
        self.icone = ctk.CTkLabel(self, text=icone, width=26, height=26, corner_radius=13, fg_color=COR["cartao2"],
                                  text_color=COR["suave"], font=fonte(12, True), cursor="hand2")
        self.icone.grid(row=0, column=1, padx=(0, 10))
        self.rotulo = ctk.CTkLabel(self, text=texto, anchor="w", font=fonte(14, True), text_color=COR["suave"],
                                   cursor="hand2")
        self.rotulo.grid(row=0, column=2, sticky="ew")
        self.badge = ctk.CTkLabel(self, text="", width=26, height=20, corner_radius=10, fg_color="transparent",
                                  text_color="#ffffff", font=fonte(11, True), cursor="hand2")
        self.badge.grid(row=0, column=3, padx=(4, 10))
        for w in (self, self.marca, self.icone, self.rotulo, self.badge):
            w.bind("<Button-1>", lambda _e: self.ao_clicar())
            w.bind("<Enter>", self._entrou)
            w.bind("<Leave>", self._saiu)

    def _entrou(self, _e: Any = None) -> None:
        if not self.ativo:
            self.configure(fg_color=COR["cartao"])

    def _saiu(self, _e: Any = None) -> None:
        if not self.ativo and not _dentro(self):
            self.configure(fg_color="transparent")

    def marcar(self, ativo: bool) -> None:
        self.ativo = ativo
        self.configure(fg_color=COR["acento_fundo"] if ativo else "transparent")
        self.marca.configure(fg_color=COR["acento"] if ativo else "transparent")
        self.icone.configure(fg_color=COR["acento"] if ativo else COR["cartao2"],
                             text_color="#ffffff" if ativo else COR["suave"])
        self.rotulo.configure(text_color=COR["texto"] if ativo else COR["suave"])

    def contar(self, n: int, cor: str = "") -> None:
        if n > 0:
            self.badge.configure(text=str(n) if n < 100 else "99+", fg_color=cor or COR["cartao3"])
        else:
            self.badge.configure(text="", fg_color="transparent")


class Lateral(ctk.CTkFrame):
    def __init__(self, app: "App"):
        super().__init__(app, width=236, corner_radius=0, fg_color=COR["lateral"])
        self.app = app
        self.grid_propagate(False)
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(10, weight=1)

        logo = ctk.CTkFrame(self, fg_color="transparent")
        logo.grid(row=0, column=0, sticky="w", padx=22, pady=(26, 0))
        ctk.CTkLabel(logo, text="FÁBRICA", font=fonte(25, True), text_color=COR["texto"]).pack(side="left")
        ctk.CTkLabel(logo, text=" DARK", font=fonte(25, True), text_color=COR["acento"]).pack(side="left")
        ctk.CTkLabel(self, text="ideia  ➜  roteiro  ➜  vídeo", font=fonte(12), text_color=COR["suave"]).grid(
            row=1, column=0, sticky="w", padx=24, pady=(0, 18))

        def secao(linha: int, texto: str) -> None:
            ctk.CTkLabel(self, text=texto, font=fonte(10, True), text_color=COR["fraco"], height=18).grid(
                row=linha, column=0, sticky="w", padx=26, pady=(8, 2))

        self.itens: dict[str, ItemNav] = {}
        secao(2, "FLUXO")
        for i, (nome, icone, rotulo) in enumerate([("ideias", "1", "Ideias"), ("roteiros", "2", "Roteiros"),
                                                   ("prontos", "3", "Vídeos prontos")]):
            it = ItemNav(self, icone, rotulo, lambda n=nome: app.mostrar(n))
            it.grid(row=3 + i, column=0, sticky="ew", padx=10, pady=1)
            self.itens[nome] = it
        secao(6, "CONFIGURAÇÃO")
        for i, (nome, icone, rotulo) in enumerate([("voz", "♪", "Voz"), ("ajustes", "⚙", "Ajustes")]):
            it = ItemNav(self, icone, rotulo, lambda n=nome: app.mostrar(n))
            it.grid(row=7 + i, column=0, sticky="ew", padx=10, pady=1)
            self.itens[nome] = it

        st = ctk.CTkFrame(self, fg_color=COR["cartao"], corner_radius=12)
        st.grid(row=11, column=0, sticky="ew", padx=12, pady=(0, 10))
        st.grid_columnconfigure(0, weight=1)
        self.lbl_ffmpeg = self._linha_status(st, 0, app.instalar_ffmpeg)
        self.lbl_fundo = self._linha_status(st, 1, lambda: app.mostrar("ajustes"))
        self.lbl_voz = self._linha_status(st, 2, lambda: app.mostrar("voz"))
        self.lbl_ia = self._linha_status(st, 3, lambda: app.mostrar("ajustes"))

        botao(self, "Abrir pasta da Fábrica", lambda: F.abrir(F.BASE), "fantasma", altura=32).grid(
            row=12, column=0, sticky="ew", padx=12, pady=(0, 8))
        ctk.CTkLabel(self, text=f"versão {F.VERSAO}  ·  só no seu PC", font=fonte(11), text_color=COR["fraco"]).grid(
            row=13, column=0, pady=(0, 14))

    @staticmethod
    def _linha_status(master: Any, linha: int, comando: Callable[[], Any]) -> ctk.CTkButton:
        b = ctk.CTkButton(master, text="", anchor="w", height=26, fg_color="transparent", hover_color=COR["cartao2"],
                          text_color=COR["suave"], font=fonte(12), command=comando)
        b.grid(row=linha, column=0, sticky="ew", padx=6, pady=(8 if linha == 0 else 0, 8 if linha == 3 else 0))
        return b

    def marcar(self, nome: str) -> None:
        for n, it in self.itens.items():
            it.marcar(n == nome)

    def atualizar_status(self) -> None:
        cfg = self.app.cfg
        if self.app.ffmpeg_ok is None:
            self.lbl_ffmpeg.configure(text="…  verificando FFmpeg", text_color=COR["suave"])
        elif self.app.ffmpeg_ok:
            self.lbl_ffmpeg.configure(text="✓  FFmpeg pronto", text_color=COR["verde"])
        else:
            self.lbl_ffmpeg.configure(text="✕  Instalar FFmpeg (clique)", text_color=COR["laranja"])
        if cfg.s("imagens", "pixabay_chave") or cfg.s("imagens", "pexels_chave"):
            self.lbl_fundo.configure(text="✓  Fundos: vídeos e fotos", text_color=COR["verde"])
        else:
            self.lbl_fundo.configure(text="●  Fundos: só fotos", text_color=COR["laranja"])
        if cfg.s("narracao", "motor", "edge").lower() == "elevenlabs":
            self.lbl_voz.configure(text="♪  Voz: ElevenLabs", text_color=COR["texto"])
        else:
            nome = re.sub(r"^[a-z]{2}-[A-Z]{2}-|Multilingual|Neural", "", cfg.s("narracao", "voz") or "Antonio")
            self.lbl_voz.configure(text=f"♪  Voz: {nome or 'Antonio'}", text_color=COR["texto"])
        if IA.automatica(cfg):
            self.lbl_ia.configure(text=f"✦  IA: {IA.PROVEDORES[IA.provedor(cfg)].split()[-1]}",
                                  text_color=COR["verde"])
        else:
            self.lbl_ia.configure(text="✦  IA: copiar e colar", text_color=COR["suave"])


# ======================================================================
#  Painel de produção (embaixo)
# ======================================================================
class Dock(ctk.CTkFrame):
    def __init__(self, master: Any, app: "App"):
        super().__init__(master, fg_color=COR["cartao"], corner_radius=14, border_width=1, border_color=COR["borda"])
        self.app = app
        self._i, self._total = 1, 1
        self._log_visivel = False
        self._ia_ativa = False
        self.grid_columnconfigure(1, weight=1)

        self.lbl_titulo = ctk.CTkLabel(self, text="Pronto para produzir", font=fonte(14, True), text_color=COR["texto"])
        self.lbl_titulo.grid(row=0, column=0, sticky="w", padx=(16, 10), pady=(12, 4))
        self.lbl_etapa = ctk.CTkLabel(self, text="Escolha ideias, escreva roteiros e gere os vídeos.", font=fonte(12),
                                      text_color=COR["suave"], anchor="w")
        self.lbl_etapa.grid(row=0, column=1, sticky="ew", pady=(12, 4))
        self.btn_log = botao(self, "Log  ▴", self.alternar_log, "fantasma", largura=84, altura=30)
        self.btn_log.grid(row=0, column=2, padx=6, pady=(12, 4))
        self.btn_cancelar = botao(self, "Cancelar", self.cancelar, "fantasma", largura=96, altura=30)
        self.btn_cancelar.grid(row=0, column=3, padx=(0, 14), pady=(12, 4))
        self.btn_cancelar.configure(state="disabled")

        self.barra = ctk.CTkProgressBar(self, height=8, corner_radius=4, progress_color=COR["acento"],
                                        fg_color=COR["cartao2"])
        self.barra.grid(row=1, column=0, columnspan=4, sticky="ew", padx=16, pady=(2, 14))
        self.barra.set(0)

        self.log = ctk.CTkTextbox(self, height=150, font=("Consolas", 12), fg_color=COR["fundo"], corner_radius=10,
                                  text_color=COR["texto"], wrap="word")
        for tag, cor in (("ok", COR["verde"]), ("aviso", COR["laranja"]), ("erro", COR["vermelho"]),
                         ("fraco", COR["suave"]), ("info", COR["azul"]), ("neg", COR["amarelo"])):
            self.log.tag_config(tag, foreground=cor)
        self.log.configure(state="disabled")

    def alternar_log(self) -> None:
        self._log_visivel = not self._log_visivel
        if self._log_visivel:
            self.log.grid(row=2, column=0, columnspan=4, sticky="ew", padx=14, pady=(0, 14))
            self.btn_log.configure(text="Log  ▾")
        else:
            self.log.grid_remove()
            self.btn_log.configure(text="Log  ▴")

    def escrever(self, texto: str, tipo: str = "") -> None:
        texto = sem_astral(texto).rstrip()
        if not texto.strip():
            return
        self.log.configure(state="normal")
        self.log.insert("end", time.strftime("%H:%M:%S  ") + texto.strip("\n") + "\n", tipo or "")
        linhas = int(self.log.index("end-1c").split(".")[0])
        if linhas > 1500:
            self.log.delete("1.0", f"{linhas - 1200}.0")
        self.log.configure(state="disabled")
        self.log.see("end")

    def aviso(self, texto: str, tipo: str = "ok") -> None:
        """Mensagem rápida na linha do painel (e no log)."""
        cor = {"ok": COR["verde"], "aviso": COR["laranja"], "erro": COR["vermelho"],
               "info": COR["azul"]}.get(tipo, COR["suave"])
        self.lbl_etapa.configure(text=sem_astral(texto), text_color=cor)
        self.escrever(texto, tipo)

    # ---- produção de vídeos
    def iniciar(self, total: int) -> None:
        self._total = max(1, total)
        self.barra.stop()
        self.barra.configure(mode="determinate")
        self.barra.set(0)
        self.btn_cancelar.configure(state="normal")
        self.lbl_etapa.configure(text="Preparando…", text_color=COR["suave"])

    def video(self, p: Path, i: int) -> None:
        self._i = i
        self.lbl_titulo.configure(text=f"Gerando {i}/{self._total}:  {resumir(p.stem, 30)}")
        self.escrever(f"▶ {p.name}", "neg")

    def progresso(self, etapa: str, pct: float | None, texto: str) -> None:
        a, b = ETAPAS.get(etapa, (0.0, 1.0))
        dentro = a + (b - a) * max(0.0, min(100.0, pct or 0.0)) / 100
        self.barra.set(((self._i - 1) + dentro) / self._total)
        self.lbl_etapa.configure(text=sem_astral(texto).strip(), text_color=COR["suave"])

    def terminar(self, texto: str, tipo: str) -> None:
        self.btn_cancelar.configure(state="disabled", text="Cancelar")
        self.lbl_titulo.configure(text="✦  IA trabalhando" if self._ia_ativa else "Pronto para produzir")
        if tipo == "ok":
            self.barra.set(1)
        if self._ia_ativa:
            self.barra.configure(mode="indeterminate")
            self.barra.start()
        self.aviso(texto, tipo)

    def cancelar(self) -> None:
        if self.app.trabalhando:
            self.btn_cancelar.configure(state="disabled", text="Cancelando…")
            F.cancelar()

    # ---- IA escrevendo (ideias/roteiros)
    def ia_iniciar(self, texto: str) -> None:
        self._ia_ativa = True
        self.escrever(f"✦ {texto}", "info")
        if not self.app.trabalhando:
            self.lbl_titulo.configure(text="✦  IA trabalhando")
            self.lbl_etapa.configure(text=sem_astral(texto), text_color=COR["azul"])
            self.barra.configure(mode="indeterminate")
            self.barra.start()

    def ia_passo(self, texto: str) -> None:
        self.escrever(f"✦ {texto}", "info")
        if not self.app.trabalhando:
            self.lbl_etapa.configure(text=sem_astral(texto), text_color=COR["azul"])

    def ia_terminar(self) -> None:
        self._ia_ativa = False
        if not self.app.trabalhando:
            self.barra.stop()
            self.barra.configure(mode="determinate")
            self.barra.set(0)
            self.lbl_titulo.configure(text="Pronto para produzir")


# ======================================================================
#  Janelas auxiliares
# ======================================================================
class Dialogo(ctk.CTkToplevel):
    """Base das janelinhas: centraliza, traz para frente e prende o foco."""

    def __init__(self, app: "App", titulo: str, tamanho: str, minimo: tuple[int, int]):
        super().__init__(app, fg_color=COR["fundo"])
        self.app = app
        self.title(titulo)
        self.geometry(tamanho)
        self.minsize(*minimo)
        self.transient(app)
        self.after(250, self._frente)

    def _frente(self) -> None:
        try:
            self.iconbitmap(str(F.criar_icone()))
        except Exception:
            pass
        self.lift()
        self.focus_force()
        try:
            self.grab_set()
        except tk.TclError:
            pass


class DialogoColar(Dialogo):
    """Modo manual: copia o pedido, a pessoa cola numa IA e depois cola a resposta aqui."""

    def __init__(self, app: "App", titulo: str, explicacao: str, montar_prompt: Callable[[str], str],
                 botao_ok: str, ao_salvar: Callable[[str], str | None], pedir_tema: str = ""):
        super().__init__(app, titulo, "780x720", (660, 600))
        self.montar_prompt = montar_prompt
        self.ao_salvar = ao_salvar
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        p1 = cartao(self)
        p1.grid(row=0, column=0, sticky="ew", padx=18, pady=(18, 10))
        p1.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(p1, text="1   Copie o pedido e cole numa IA", font=fonte(15, True),
                     text_color=COR["texto"]).grid(row=0, column=0, sticky="w", padx=16, pady=(14, 6))
        linha = 1
        self.tema: ctk.CTkEntry | None = None
        if pedir_tema:
            self.tema = ctk.CTkEntry(p1, height=38, placeholder_text=pedir_tema, fg_color=COR["fundo"],
                                     border_color=COR["borda"], font=fonte(14))
            self.tema.grid(row=linha, column=0, sticky="ew", padx=16, pady=(0, 8))
            linha += 1
        lin = ctk.CTkFrame(p1, fg_color="transparent")
        lin.grid(row=linha, column=0, sticky="ew", padx=16, pady=(4, 4))
        botao(lin, "Copiar e abrir o Claude", lambda: self.copiar("Claude"), "acento", largura=200).pack(side="left")
        botao(lin, "ChatGPT", lambda: self.copiar("ChatGPT"), "normal", largura=92).pack(side="left", padx=(8, 0))
        botao(lin, "Gemini", lambda: self.copiar("Gemini"), "normal", largura=84).pack(side="left", padx=(8, 0))
        botao(lin, "Só copiar", lambda: self.copiar(""), "fantasma", largura=96).pack(side="left", padx=(8, 0))
        self.lbl_info = ctk.CTkLabel(p1, text=explicacao, font=fonte(12), text_color=COR["suave"], wraplength=700,
                                     justify="left")
        self.lbl_info.grid(row=linha + 1, column=0, sticky="w", padx=16, pady=(6, 14))

        p2 = cartao(self)
        p2.grid(row=1, column=0, sticky="nsew", padx=18)
        p2.grid_columnconfigure(0, weight=1)
        p2.grid_rowconfigure(1, weight=1)
        cab = ctk.CTkFrame(p2, fg_color="transparent")
        cab.grid(row=0, column=0, sticky="ew", padx=16, pady=(14, 6))
        cab.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(cab, text="2   Cole aqui a resposta inteira da IA", font=fonte(15, True),
                     text_color=COR["texto"]).grid(row=0, column=0, sticky="w")
        botao(cab, "Colar", self.colar, "normal", largura=90, altura=30).grid(row=0, column=1)
        self.resposta = ctk.CTkTextbox(p2, font=("Consolas", 13), wrap="word", fg_color=COR["fundo"],
                                       text_color=COR["texto"], corner_radius=10)
        self.resposta.grid(row=1, column=0, sticky="nsew", padx=16, pady=(0, 14))

        rod = ctk.CTkFrame(self, fg_color="transparent")
        rod.grid(row=2, column=0, sticky="ew", padx=18, pady=14)
        rod.grid_columnconfigure(0, weight=1)
        self.lbl_erro = ctk.CTkLabel(rod, text="", font=fonte(12), text_color=COR["vermelho"], wraplength=440,
                                     justify="left", anchor="w")
        self.lbl_erro.grid(row=0, column=0, sticky="ew")
        botao(rod, "Cancelar", self.destroy, "fantasma", largura=100).grid(row=0, column=1, padx=8)
        botao(rod, f"3   {botao_ok}", self.salvar, "acento", largura=200).grid(row=0, column=2)
        if self.tema is not None:
            self.after(320, self.tema.focus_set)

    def copiar(self, site: str) -> None:
        tema = self.tema.get().strip() if self.tema is not None else ""
        if self.tema is not None and not tema:
            self.lbl_erro.configure(text="Escreva primeiro sobre o que é o vídeo.")
            return
        self.clipboard_clear()
        self.clipboard_append(self.montar_prompt(tema))
        self.lbl_erro.configure(text="")
        self.lbl_info.configure(text="✓ Pedido copiado! Cole no chat da IA (Ctrl+V), espere a resposta terminar, "
                                     "copie tudo e clique em Colar aqui embaixo.", text_color=COR["verde"])
        if site:
            webbrowser.open(IA.SITES_IA[site])

    def colar(self) -> None:
        try:
            texto = self.clipboard_get()
        except tk.TclError:
            texto = ""
        if texto.strip():
            self.resposta.delete("1.0", "end")
            self.resposta.insert("1.0", texto)
            self.lbl_erro.configure(text="")
        else:
            self.lbl_erro.configure(text="A área de transferência está vazia. Copie a resposta da IA primeiro.")

    def salvar(self) -> None:
        texto = self.resposta.get("1.0", "end-1c")
        if not texto.strip():
            self.lbl_erro.configure(text="Cole a resposta da IA na caixa acima.")
            return
        try:
            erro = self.ao_salvar(texto)
        except (IA.ErroIA, F.ErroUsuario) as e:
            erro = str(e)
        if erro:
            self.lbl_erro.configure(text=f"✕ {erro}")
            return
        self.destroy()


class DialogoTema(Dialogo):
    """Criar ou editar uma ideia à mão."""

    def __init__(self, app: "App", series: list[str], ao_salvar: Callable[[dict], None], t: dict | None = None):
        super().__init__(app, "Editar ideia" if t else "Nova ideia", "620x430", (560, 400))
        self.ao_salvar = ao_salvar
        self.grid_columnconfigure(0, weight=1)
        c = cartao(self)
        c.grid(row=0, column=0, sticky="nsew", padx=18, pady=18)
        c.grid_columnconfigure(1, weight=1)
        self.campos: dict[str, Any] = {}
        linhas = [("titulo", "Título", "Ex.: O túnel secreto do Ipiranga"),
                  ("gancho", "Gancho", "1ª frase do vídeo (opcional)"),
                  ("por_que", "Por que prende", "opcional")]
        for i, (chave, rotulo, dica) in enumerate(linhas):
            ctk.CTkLabel(c, text=rotulo, font=fonte(13), text_color=COR["texto"]).grid(
                row=i, column=0, sticky="w", padx=(16, 10), pady=(16 if i == 0 else 8, 0))
            e = ctk.CTkEntry(c, height=36, placeholder_text=dica, fg_color=COR["fundo"], border_color=COR["borda"],
                             font=fonte(13))
            e.grid(row=i, column=1, sticky="ew", padx=(0, 16), pady=(16 if i == 0 else 8, 0))
            if t and t.get(chave):
                e.insert(0, t[chave])
            self.campos[chave] = e
        ctk.CTkLabel(c, text="Série", font=fonte(13), text_color=COR["texto"]).grid(
            row=3, column=0, sticky="w", padx=(16, 10), pady=(8, 0))
        self.serie = ctk.CTkComboBox(c, values=[""] + series, height=36, fg_color=COR["fundo"],
                                     border_color=COR["borda"], button_color=COR["borda"],
                                     button_hover_color=COR["acento"], dropdown_fg_color=COR["cartao2"],
                                     font=fonte(13))
        self.serie.grid(row=3, column=1, sticky="ew", padx=(0, 16), pady=(8, 0))
        self.serie.set(t.get("serie", "") if t else "")
        ctk.CTkLabel(c, text="Na série você pode escrever um nome novo.", font=fonte(11),
                     text_color=COR["suave"]).grid(row=4, column=1, sticky="w", pady=(2, 0))
        rod = ctk.CTkFrame(c, fg_color="transparent")
        rod.grid(row=5, column=0, columnspan=2, sticky="e", padx=16, pady=16)
        self.lbl_erro = ctk.CTkLabel(rod, text="", text_color=COR["vermelho"], font=fonte(12))
        self.lbl_erro.pack(side="left", padx=8)
        botao(rod, "Cancelar", self.destroy, "fantasma", largura=100).pack(side="left", padx=6)
        botao(rod, "Salvar", self.salvar, "acento", largura=120).pack(side="left")
        self.after(320, self.campos["titulo"].focus_set)

    def salvar(self) -> None:
        dados = {k: e.get().strip() for k, e in self.campos.items()}
        dados["serie"] = self.serie.get().strip()
        if len(dados["titulo"]) < 4:
            self.lbl_erro.configure(text="Escreva um título.")
            return
        self.ao_salvar(dados)
        self.destroy()


class DialogoTexto(Dialogo):
    """Janelinha só para ler um texto (ajuda)."""

    def __init__(self, app: "App", titulo: str, texto: str):
        super().__init__(app, titulo, "720x560", (600, 420))
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)
        caixa = ctk.CTkTextbox(self, font=("Consolas", 13), wrap="none", fg_color=COR["cartao"],
                               text_color=COR["texto"], corner_radius=12)
        caixa.grid(row=0, column=0, sticky="nsew", padx=18, pady=(18, 8))
        caixa.insert("1.0", texto)
        caixa.configure(state="disabled")
        botao(self, "Fechar", self.destroy, "normal", largura=110).grid(row=1, column=0, sticky="e", padx=18,
                                                                        pady=(0, 16))


# ======================================================================
#  Página 1: Ideias
# ======================================================================
class DialogoDescricao(Dialogo):
    """Os textos prontos de cada rede, cada um com o seu botão de copiar."""

    def __init__(self, app: "App", video: Path):
        super().__init__(app, f"Descrição — {video.stem}", "760x760", (640, 560))
        self.video = video
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)
        self.rolagem = ctk.CTkScrollableFrame(self, fg_color="transparent", scrollbar_button_color=COR["borda"])
        self.rolagem.grid(row=0, column=0, sticky="nsew", padx=12, pady=(14, 6))
        self.rolagem.grid_columnconfigure(0, weight=1)
        rod = ctk.CTkFrame(self, fg_color="transparent")
        rod.grid(row=1, column=0, sticky="ew", padx=18, pady=(4, 16))
        rod.grid_columnconfigure(0, weight=1)
        self.lbl = ctk.CTkLabel(rod, text="", font=fonte(12), text_color=COR["suave"], anchor="w")
        self.lbl.grid(row=0, column=0, sticky="ew")
        botao(rod, "Abrir o .txt", self.abrir_txt, "fantasma", largura=110).grid(row=0, column=1, padx=6)
        self.btn_refazer = botao(rod, "Refazer descrição", self.refazer, "normal", largura=150)
        self.btn_refazer.grid(row=0, column=2, padx=6)
        botao(rod, "Fechar", self.destroy, "acento", largura=100).grid(row=0, column=3)
        self.montar()

    def montar(self) -> None:
        for w in self.rolagem.winfo_children():
            w.destroy()
        textos = F.descricoes_do_video(self.video)
        if not textos:
            ctk.CTkLabel(self.rolagem, text="Este vídeo ainda não tem descrição.\nClique em \"Refazer descrição\".",
                         font=fonte(14), text_color=COR["suave"]).grid(row=0, column=0, pady=40)
        for i, (chave, _rot) in enumerate(IA.SECOES_DESCRICAO):
            texto = textos.get(chave, "")
            if not texto:
                continue
            c = cartao(self.rolagem)
            c.grid(row=i, column=0, sticky="ew", padx=6, pady=6)
            c.grid_columnconfigure(0, weight=1)
            ctk.CTkLabel(c, text=IA.NOMES_SECAO[chave], font=fonte(14, True), text_color=COR["texto"]).grid(
                row=0, column=0, sticky="w", padx=14, pady=(12, 4))
            ctk.CTkLabel(c, text=f"{len(texto)} caracteres", font=fonte(11), text_color=COR["fraco"]).grid(
                row=0, column=1, padx=6, pady=(12, 4))
            botao(c, "Copiar", lambda t=texto, n=IA.NOMES_SECAO[chave]: self.copiar(t, n), "acento", largura=90,
                  altura=30).grid(row=0, column=2, padx=(0, 14), pady=(12, 4))
            linhas = texto.count("\n") + 1
            caixa = ctk.CTkTextbox(c, height=min(220, 28 + 20 * max(1, linhas)), font=fonte(13), wrap="word",
                                   fg_color=COR["fundo"], text_color=COR["texto"], corner_radius=8)
            caixa.grid(row=1, column=0, columnspan=3, sticky="ew", padx=14, pady=(0, 14))
            caixa.insert("1.0", sem_astral(texto))
            caixa.configure(state="disabled")

    def copiar(self, texto: str, nome: str) -> None:
        self.clipboard_clear()
        self.clipboard_append(texto)
        self.lbl.configure(text=f"✓ {nome} copiado", text_color=COR["verde"])

    def abrir_txt(self) -> None:
        p = F.arquivo_pronto(self.video.stem, "_descricao.txt")
        if p.exists():
            F.abrir(p)
        else:
            self.lbl.configure(text="Ainda não existe o .txt — clique em Refazer descrição.", text_color=COR["laranja"])

    def refazer(self) -> None:
        self.btn_refazer.configure(state="disabled", text="Escrevendo…")
        video = self.video

        def trabalho(_avisar: Callable[[str], None]) -> Any:
            return IA.refazer_descricao(video, F.carregar_cfg())

        def fim(_res: Any, erro: str | None) -> None:
            try:
                if not self.winfo_exists():
                    return
            except tk.TclError:
                return
            self.btn_refazer.configure(state="normal", text="Refazer descrição")
            if erro:
                self.lbl.configure(text=f"✕ {resumir(erro, 90)}", text_color=COR["vermelho"])
                return
            self.lbl.configure(text="✓ Descrição reescrita", text_color=COR["verde"])
            self.montar()
        self.app.tarefa_ia(f"Refazendo a descrição de {video.stem}", trabalho, fim)


class CartaoTema(ctk.CTkFrame):
    def __init__(self, master: Any, pagina: "PaginaIdeias", t: dict, status: str, marcado: bool):
        super().__init__(master, fg_color=COR["cartao"], corner_radius=14, border_width=1,
                         border_color=COR["acento"] if marcado else COR["borda"])
        self.pagina, self.t = pagina, t
        self.grid_columnconfigure(1, weight=1)
        self.var = tk.IntVar(value=1 if marcado else 0)
        ctk.CTkCheckBox(self, text="", width=24, checkbox_width=20, checkbox_height=20, corner_radius=6,
                        border_width=2, fg_color=COR["acento"], hover_color=COR["acento_hover"],
                        border_color=COR["borda2"], variable=self.var, command=self._marcou).grid(
            row=0, column=0, padx=(14, 4), pady=(14, 0), sticky="w")
        topo = ctk.CTkFrame(self, fg_color="transparent")
        topo.grid(row=0, column=1, sticky="ew", padx=(0, 12), pady=(14, 0))
        topo.grid_columnconfigure(1, weight=1)
        if t.get("serie"):
            chip(topo, t["serie"].upper(), pagina.cor_serie(t["serie"])).grid(row=0, column=0, sticky="w")
        txt, cor = STATUS_TEMA.get(status, STATUS_TEMA["ideia"])
        chip(topo, txt, cor).grid(row=0, column=2, sticky="e")

        ctk.CTkLabel(self, text=resumir(t["titulo"], 90), font=fonte(15, True), text_color=COR["texto"],
                     anchor="w", justify="left", wraplength=340).grid(
            row=1, column=0, columnspan=2, sticky="ew", padx=16, pady=(8, 0))
        if t.get("gancho"):
            ctk.CTkLabel(self, text=f"“{resumir(t['gancho'], 160)}”", font=fonte(13, italico=True),
                         text_color=COR["suave"], anchor="w", justify="left", wraplength=340).grid(
                row=2, column=0, columnspan=2, sticky="ew", padx=16, pady=(4, 0))
        if t.get("por_que"):
            ctk.CTkLabel(self, text=f"Por que prende: {resumir(t['por_que'], 130)}", font=fonte(12),
                         text_color=COR["fraco"], anchor="w", justify="left", wraplength=340).grid(
                row=3, column=0, columnspan=2, sticky="ew", padx=16, pady=(4, 0))

        acoes = ctk.CTkFrame(self, fg_color="transparent")
        acoes.grid(row=4, column=0, columnspan=2, sticky="ew", padx=12, pady=(10, 12))
        rot = IA.caminho_roteiro(t)
        if status == "ideia":
            botao(acoes, "✎  Escrever roteiro", lambda: pagina.escrever([t["id"]]), "normal", largura=150,
                  altura=30).pack(side="left")
        if rot is not None:
            video = F.arquivo_pronto(rot.stem, ".mp4")
            if status in ("video", "postado"):
                botao(acoes, "▶  Assistir", lambda: F.abrir(video), "acento", largura=110, altura=30).pack(side="left")
            else:
                botao(acoes, "▶  Gerar vídeo", lambda: pagina.app.gerar([rot]), "acento", largura=124,
                      altura=30).pack(side="left")
            botao(acoes, "Abrir roteiro", lambda: pagina.app.abrir_roteiro(rot), "normal", largura=120,
                  altura=30).pack(side="left", padx=(6, 0))
        self.btn_mais = botao(acoes, "⋯", self._menu, "texto", largura=36, altura=30)
        self.btn_mais.pack(side="right")

    def _marcou(self) -> None:
        sim = bool(self.var.get())
        self.configure(border_color=COR["acento"] if sim else COR["borda"])
        self.pagina.marcar(self.t["id"], sim)

    def _menu(self) -> None:
        itens: list[tuple[str, Callable[[], Any]] | None] = [
            ("Editar ideia", lambda: self.pagina.editar(self.t["id"])),
            ("Copiar pedido de roteiro (para colar numa IA)", lambda: self.pagina.copiar_pedido(self.t["id"])),
        ]
        if self.t.get("roteiro"):
            itens.append(("Escrever outro roteiro (novo)", lambda: self.pagina.escrever([self.t["id"]], refazer=True)))
        itens += [None, ("Apagar ideia", lambda: self.pagina.apagar({self.t["id"]}))]
        menu_popup(self.btn_mais, itens)


class PaginaIdeias(ctk.CTkFrame):
    LIMITE = 40

    def __init__(self, master: Any, app: "App"):
        super().__init__(master, fg_color="transparent")
        self.app = app
        self.dados: dict = {"series": [], "temas": []}
        self.selecionados: set[str] = set()
        self.limite = self.LIMITE
        self._job: str | None = None
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(3, weight=1)

        topo, self.lbl_resumo, acoes = titulo_pagina(
            self, "Ideias", "A IA sugere temas; marque os melhores e ela escreve os roteiros.")
        topo.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        self.btn_ia = botao(acoes, "✦ IA", lambda: app.mostrar("ajustes"), "fantasma", largura=190)
        self.btn_ia.pack(side="left", padx=4)
        botao(acoes, "+  Ideia minha", self.nova, "normal", largura=130).pack(side="left", padx=(4, 0))

        # ---- gerador
        ger = cartao(self)
        ger.grid(row=1, column=0, sticky="ew", pady=(0, 10))
        ger.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(ger, text="✦  Gerar ideias novas com IA", font=fonte(15, True), text_color=COR["texto"]).grid(
            row=0, column=0, columnspan=4, sticky="w", padx=16, pady=(14, 8))
        self.foco = ctk.CTkEntry(ger, height=38, fg_color=COR["fundo"], border_color=COR["borda"], font=fonte(13),
                                 placeholder_text="Foco (opcional) — ex.: mistérios de Minas, marcas que faliram, anos 90")
        self.foco.grid(row=1, column=0, sticky="ew", padx=(16, 8), pady=(0, 16))
        self.foco.bind("<Return>", lambda _e: self.gerar_ideias())
        self.menu_serie = ctk.CTkOptionMenu(ger, values=["Qualquer série"], width=190, height=38,
                                            fg_color=COR["cartao2"], button_color=COR["borda"],
                                            button_hover_color=COR["acento"], dropdown_fg_color=COR["cartao2"],
                                            font=fonte(13), dynamic_resizing=False)
        self.menu_serie.grid(row=1, column=1, padx=4, pady=(0, 16))
        self.qtd = ctk.CTkSegmentedButton(ger, values=["5", "10", "15"], height=38, font=fonte(13, True),
                                          selected_color=COR["acento"], selected_hover_color=COR["acento_hover"],
                                          unselected_color=COR["cartao2"], unselected_hover_color=COR["cartao3"],
                                          fg_color=COR["cartao2"])
        self.qtd.set("10")
        self.qtd.grid(row=1, column=2, padx=4, pady=(0, 16))
        self.btn_gerar_ideias = botao(ger, "✦  Gerar ideias", self.gerar_ideias, "acento", largura=150, altura=38)
        self.btn_gerar_ideias.grid(row=1, column=3, padx=(4, 16), pady=(0, 16))

        # ---- filtros
        filt = ctk.CTkFrame(self, fg_color="transparent")
        filt.grid(row=2, column=0, sticky="ew", pady=(0, 8))
        filt.grid_columnconfigure(1, weight=1)
        self.filtro = ctk.CTkSegmentedButton(filt, values=list(FILTROS_TEMA), command=lambda _v: self._filtrar(),
                                             font=fonte(12, True), height=32, selected_color=COR["cartao3"],
                                             selected_hover_color=COR["borda2"], unselected_color=COR["cartao"],
                                             unselected_hover_color=COR["cartao2"], fg_color=COR["cartao"])
        self.filtro.set("Todas")
        self.filtro.grid(row=0, column=0, sticky="w")
        self.busca = ctk.CTkEntry(filt, height=32, width=200, placeholder_text="Buscar…", fg_color=COR["cartao"],
                                  border_color=COR["borda"], font=fonte(12))
        self.busca.grid(row=0, column=2, sticky="e")
        botao(filt, "Marcar visíveis", self.marcar_visiveis, "texto", largura=120, altura=32).grid(
            row=0, column=3, padx=(6, 0))
        self.busca.bind("<KeyRelease>", lambda _e: self._filtrar(atraso=250))

        self.grade = ctk.CTkScrollableFrame(self, fg_color="transparent", scrollbar_button_color=COR["borda"],
                                            scrollbar_button_hover_color=COR["suave"])
        self.grade.grid(row=3, column=0, sticky="nsew")
        self.grade.grid_columnconfigure(0, weight=1, uniform="col")
        self.grade.grid_columnconfigure(1, weight=1, uniform="col")

        # ---- barra de seleção
        sel = cartao(self)
        sel.grid(row=4, column=0, sticky="ew", pady=(10, 0))
        sel.grid_columnconfigure(1, weight=1)
        self.lbl_sel = ctk.CTkLabel(sel, text="Nenhuma ideia marcada", font=fonte(13, True), text_color=COR["texto"])
        self.lbl_sel.grid(row=0, column=0, padx=16, pady=12, sticky="w")
        lado = ctk.CTkFrame(sel, fg_color="transparent")
        lado.grid(row=0, column=2, padx=12, pady=10, sticky="e")
        self.btn_limpar = botao(lado, "Desmarcar", self.limpar, "texto", largura=96, altura=32)
        self.btn_limpar.pack(side="left", padx=(0, 6))
        self.btn_apagar = botao(lado, "Apagar", lambda: self.apagar(set(self.selecionados)), "fantasma", largura=86,
                                altura=32)
        self.btn_apagar.pack(side="left", padx=6)
        self.sw_videos = ctk.CTkSwitch(lado, text="já gerar os vídeos", font=fonte(12), text_color=COR["texto"],
                                       progress_color=COR["acento"])
        self.sw_videos.pack(side="left", padx=10)
        self.btn_escrever = botao(lado, "✎  Escrever roteiros", lambda: self.escrever(sorted(self.selecionados)),
                                  "acento", largura=190, altura=36)
        self.btn_escrever.pack(side="left")
        self._atualizar_barra()

    # ---------- dados
    def cor_serie(self, serie: str) -> str:
        series = self.dados.get("series", [])
        i = series.index(serie) if serie in series else int(F.sha(serie), 16)
        return PALETA_SERIE[i % len(PALETA_SERIE)]

    def recarregar(self) -> None:
        self.dados = IA.carregar_temas()
        ids = {t["id"] for t in self.dados["temas"]}
        self.selecionados &= ids

    def ao_mostrar(self) -> None:
        self.recarregar()
        series = ["Qualquer série"] + list(self.dados["series"])
        atual = self.menu_serie.get()
        self.menu_serie.configure(values=series)
        self.menu_serie.set(atual if atual in series else "Qualquer série")
        cfg = self.app.cfg
        self.btn_ia.configure(text=f"✦  IA: {resumir(IA.descricao_ia(cfg), 24)}",
                              text_color=COR["verde"] if IA.automatica(cfg) else COR["suave"])
        self._render()

    def _filtrar(self, atraso: int = 0) -> None:
        if self._job:
            self.after_cancel(self._job)
            self._job = None
        self.limite = self.LIMITE
        if atraso:
            self._job = self.after(atraso, self._render)
        else:
            self._render()

    def _visiveis(self) -> list[tuple[dict, str]]:
        postados = F.ler_postados()
        filtro = FILTROS_TEMA.get(self.filtro.get(), "")
        busca = IA._norm(self.busca.get())
        saida = []
        for t in self.dados["temas"]:
            st = IA.status_tema(t, postados)
            if filtro and st != filtro:
                continue
            if busca and busca not in IA._norm(f"{t['titulo']} {t.get('gancho', '')} {t.get('serie', '')}"):
                continue
            saida.append((t, st))
        return saida

    def _render(self) -> None:
        self._job = None
        for w in self.grade.winfo_children():
            w.destroy()
        vis = self._visiveis()
        postados = F.ler_postados()
        contagem = {s: 0 for s in IA.STATUS_TEMA}
        for t in self.dados["temas"]:
            contagem[IA.status_tema(t, postados)] += 1
        self.lbl_resumo.configure(text=f"{len(self.dados['temas'])} ideias  ·  {contagem['ideia']} sem roteiro  ·  "
                                       f"{contagem['roteiro']} com roteiro  ·  "
                                       f"{contagem['video'] + contagem['postado']} viraram vídeo")
        if not vis:
            msg = ("Nenhuma ideia aqui.\n\nClique em  ✦ Gerar ideias  para a IA sugerir temas,\n"
                   "ou em  + Ideia minha  para anotar uma.") if not self.dados["temas"] else "Nada com esse filtro."
            ctk.CTkLabel(self.grade, text=msg, font=fonte(14), text_color=COR["suave"], justify="center").grid(
                row=0, column=0, columnspan=2, pady=60)
        for i, (t, st) in enumerate(vis[:self.limite]):
            CartaoTema(self.grade, self, t, st, t["id"] in self.selecionados).grid(
                row=i // 2, column=i % 2, sticky="nsew", padx=5, pady=5)
        if len(vis) > self.limite:
            botao(self.grade, f"Mostrar mais ({len(vis) - self.limite})", self._mais, "fantasma", largura=200).grid(
                row=self.limite // 2 + 1, column=0, columnspan=2, pady=12)
        self._atualizar_barra()

    def _mais(self) -> None:
        self.limite += self.LIMITE
        self._render()

    # ---------- seleção
    def marcar(self, tid: str, sim: bool) -> None:
        if sim:
            self.selecionados.add(tid)
        else:
            self.selecionados.discard(tid)
        self._atualizar_barra()

    def marcar_visiveis(self) -> None:
        self.selecionados |= {t["id"] for t, _st in self._visiveis()[:self.limite]}
        self._render()

    def limpar(self) -> None:
        self.selecionados.clear()
        self._render()

    def _atualizar_barra(self) -> None:
        n = len(self.selecionados)
        sem_rot = [t for t in self.dados["temas"] if t["id"] in self.selecionados and IA.caminho_roteiro(t) is None]
        self.lbl_sel.configure(text=(f"{n} ideia(s) marcada(s)" if n else "Marque ideias para escrever os roteiros"),
                               text_color=COR["texto"] if n else COR["suave"])
        estado = "normal" if n else "disabled"
        for b in (self.btn_limpar, self.btn_apagar):
            b.configure(state=estado)
        ocupado = self.app.ia_ocupada
        self.btn_escrever.configure(text=f"✎  Escrever roteiros ({len(sem_rot)})" if sem_rot else "✎  Escrever roteiros",
                                    state="normal" if sem_rot and not ocupado else "disabled")
        self.btn_gerar_ideias.configure(state="disabled" if ocupado else "normal")

    # ---------- ações
    def gerar_ideias(self) -> None:
        cfg = self.app.cfg
        foco = self.foco.get().strip()
        serie = "" if self.menu_serie.get() == "Qualquer série" else self.menu_serie.get()
        n = int(self.qtd.get() or "10")
        if IA.automatica(cfg):
            def trabalho(_avisar: Callable[[str], None]) -> Any:
                return IA.gerar_temas(F.carregar_cfg(), n, foco, serie)

            def fim(res: Any, erro: str | None) -> None:
                if erro:
                    self.app.dock.aviso(f"Ideias: {erro}", "erro")
                    return
                self.app.dock.aviso(f"✦ {len(res)} ideia(s) nova(s) no topo da lista.", "ok")
                self.filtro.set("Todas")
                if self.app.pagina_atual == "ideias":
                    self.ao_mostrar()
            self.app.tarefa_ia(f"Pensando em {n} ideias" + (f" sobre {foco}" if foco else "") + "…", trabalho, fim)
            return

        def importar(texto: str) -> str | None:
            novos = IA.importar_temas_colados(texto, serie)
            self.app.dock.aviso(f"{len(novos)} ideia(s) nova(s) adicionada(s).", "ok")
            self.filtro.set("Todas")
            self.ao_mostrar()
            self.app.atualizar_contadores()
            return None
        dados = IA.carregar_temas()
        DialogoColar(self.app, "Gerar ideias com IA",
                     "O pedido já leva as séries do perfil e a lista das ideias que você já tem (para a IA não "
                     "repetir). Funciona no Claude, ChatGPT ou Gemini. Dica: em Ajustes > IA dá para deixar tudo "
                     "automático.",
                     lambda _tema: IA.prompt_temas(dados, n, foco, serie), "Adicionar ideias", importar)

    def nova(self) -> None:
        def salvar(d: dict) -> None:
            dados = IA.carregar_temas()
            novos = IA.adicionar_temas(dados, [d], "manual")
            if not novos:
                self.app.dock.aviso("Já existe uma ideia com esse título.", "aviso")
                return
            IA.salvar_temas(dados)
            self.ao_mostrar()
            self.app.atualizar_contadores()
        DialogoTema(self.app, list(self.dados["series"]), salvar)

    def editar(self, tid: str) -> None:
        t = IA.achar_tema(self.dados, tid)
        if t is None:
            return

        def salvar(d: dict) -> None:
            dados = IA.carregar_temas()
            alvo = IA.achar_tema(dados, tid)
            if alvo is None:
                return
            alvo.update({k: d[k] for k in ("titulo", "gancho", "por_que", "serie")})
            if alvo["serie"] and alvo["serie"] not in dados["series"]:
                dados["series"].append(alvo["serie"])
            IA.salvar_temas(dados)
            self.ao_mostrar()
        DialogoTema(self.app, list(self.dados["series"]), salvar, t)

    def apagar(self, ids: set[str]) -> None:
        if not ids:
            return
        if not messagebox.askyesno("Apagar ideias", f"Apagar {len(ids)} ideia(s) da lista?\n"
                                   "(os roteiros e vídeos que já existem continuam nas pastas)"):
            return
        dados = IA.carregar_temas()
        n = IA.remover_temas(dados, ids)
        IA.salvar_temas(dados)
        self.selecionados -= ids
        self.app.dock.aviso(f"{n} ideia(s) apagada(s).", "ok")
        self.ao_mostrar()
        self.app.atualizar_contadores()

    def copiar_pedido(self, tid: str) -> None:
        t = IA.achar_tema(self.dados, tid)
        if t is None:
            return
        self.app.clipboard_clear()
        self.app.clipboard_append(IA.prompt_roteiro(t))
        self.app.dock.aviso("Pedido copiado: cole no Claude/ChatGPT/Gemini e depois use \"Colar resposta\" em "
                            "Roteiros > Criar com IA.", "ok")

    def escrever(self, ids: list[str], refazer: bool = False) -> None:
        temas = [t for t in self.dados["temas"] if t["id"] in ids and (refazer or IA.caminho_roteiro(t) is None)]
        if not temas:
            self.app.dock.aviso("As ideias escolhidas já têm roteiro.", "aviso")
            return
        cfg = self.app.cfg
        gerar_videos = bool(self.sw_videos.get())
        if IA.automatica(cfg):
            ids_ok = [t["id"] for t in temas]
            titulos = {t["id"]: t["titulo"] for t in temas}

            def trabalho(avisar: Callable[[str], None]) -> Any:
                feitos, erros = [], []
                for i, tid in enumerate(ids_ok, 1):
                    avisar(f"Escrevendo roteiro {i}/{len(ids_ok)}: {titulos[tid]}")
                    try:
                        feitos.append(IA.gerar_roteiro(tid, F.carregar_cfg()))
                    except IA.ErroIA as e:
                        erros.append(f"{titulos[tid]}: {e}")
                        if "limite" in str(e).lower() or "chave" in str(e).lower():
                            break
                return feitos, erros

            def fim(res: Any, erro: str | None) -> None:
                if erro:
                    self.app.dock.aviso(f"Roteiros: {erro}", "erro")
                    return
                feitos, erros = res
                for e in erros:
                    self.app.dock.escrever(f"✕ {e}", "erro")
                self._depois_de_escrever(feitos, gerar_videos, len(erros))
            self.selecionados -= set(ids_ok)
            self.app.tarefa_ia(f"Escrevendo {len(ids_ok)} roteiro(s)…", trabalho, fim)
            return

        lote = temas[:3]
        if len(temas) > 3:
            self.app.dock.aviso("No modo manual vão até 3 roteiros por vez: começando pelos 3 primeiros.", "info")

        def importar(texto: str) -> str | None:
            dados = IA.carregar_temas()
            alvo = [IA.achar_tema(dados, t["id"]) or t for t in lote]
            salvos = IA.importar_roteiros_colados(dados, alvo, texto)
            self.selecionados -= {t["id"] for t in lote}
            self._depois_de_escrever(salvos, gerar_videos, 0)
            return None
        n = len(lote)
        DialogoColar(self.app, "Escrever roteiro(s) com IA",
                     f"O pedido pede {n} roteiro(s) completo(s), com fatos verdadeiros, de 65 a 80 segundos, já no "
                     "formato da Fábrica (mapas, números, linha do tempo…). Cole a resposta inteira: a Fábrica "
                     "separa um roteiro de cada ideia sozinha.",
                     lambda _tema: IA.prompt_roteiros_lote(lote), "Salvar roteiro(s)", importar)

    def _depois_de_escrever(self, feitos: list[Path], gerar_videos: bool, n_erros: int) -> None:
        if feitos:
            extra = f" ({n_erros} com erro — veja o Log)" if n_erros else ""
            self.app.dock.aviso(f"✎ {len(feitos)} roteiro(s) pronto(s){extra}. Confira os fatos antes de postar!",
                                "ok" if not n_erros else "aviso")
        elif n_erros:
            self.app.dock.aviso("Nenhum roteiro foi escrito — abra o Log para ver o motivo.", "erro")
        self.app.atualizar_contadores()
        if self.app.pagina_atual == "ideias":
            self.ao_mostrar()
        if feitos and gerar_videos:
            self.app.gerar(feitos)
        elif len(feitos) == 1 and self.app.pagina_atual == "ideias":
            self.app.abrir_roteiro(feitos[0])


# ======================================================================
#  Página 2: Roteiros
# ======================================================================
class ItemRoteiro(ctk.CTkFrame):
    def __init__(self, master: Any, caminho: Path, titulo: str, status: str, info: str,
                 ao_clicar: Callable[[Path], None], selecionado: bool):
        super().__init__(master, corner_radius=10, border_width=1,
                         fg_color=COR["cartao2"] if selecionado else COR["cartao"],
                         border_color=COR["acento"] if selecionado else COR["cartao"])
        self.grid_columnconfigure(0, weight=1)
        tit = ctk.CTkLabel(self, text=resumir(titulo, 30), font=fonte(13, True), anchor="w",
                           text_color=COR["texto"], cursor="hand2")
        tit.grid(row=0, column=0, sticky="ew", padx=(12, 6), pady=(9, 0))
        txt, cor = STATUS.get(status, STATUS["novo"])
        ch = chip(self, txt, cor)
        ch.grid(row=0, column=1, padx=(0, 10), pady=(9, 0))
        sub = ctk.CTkLabel(self, text=info, font=fonte(11), text_color=COR["suave"], anchor="w", cursor="hand2")
        sub.grid(row=1, column=0, columnspan=2, sticky="ew", padx=12, pady=(0, 9))
        for w in (self, tit, ch, sub):
            w.bind("<Button-1>", lambda _e: ao_clicar(caminho))

    def destacar(self, sim: bool) -> None:
        self.configure(fg_color=COR["cartao2"] if sim else COR["cartao"],
                       border_color=COR["acento"] if sim else COR["cartao"])


class PaginaRoteiros(ctk.CTkFrame):
    def __init__(self, master: Any, app: "App"):
        super().__init__(master, fg_color="transparent")
        self.app = app
        self.atual: Path | None = None
        self.sujo = False
        self._carregando = False
        self._job: str | None = None
        self.itens: dict[Path, ItemRoteiro] = {}
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(1, weight=1)

        topo, self.lbl_resumo, acoes = titulo_pagina(self, "Roteiros")
        topo.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 12))
        botao(acoes, "+  Novo", self.novo, "normal", largura=96).pack(side="left", padx=4)
        botao(acoes, "✦  Criar com IA", self.criar_com_ia, "normal", largura=140).pack(side="left", padx=4)
        botao(acoes, "Pasta", lambda: F.abrir(F.P_ROTEIROS), "fantasma", largura=70).pack(side="left", padx=4)
        self.btn_pendentes = botao(acoes, "▶  Gerar novos (0)", self.gerar_pendentes, "acento", largura=170)
        self.btn_pendentes.pack(side="left", padx=(10, 0))

        self.lista = ctk.CTkScrollableFrame(self, width=300, fg_color=COR["lateral"], corner_radius=14,
                                            scrollbar_button_color=COR["borda"],
                                            scrollbar_button_hover_color=COR["suave"])
        self.lista.grid(row=1, column=0, sticky="nsw")

        ed = cartao(self)
        ed.grid(row=1, column=1, sticky="nsew", padx=(12, 0))
        ed.grid_columnconfigure(0, weight=1)
        ed.grid_rowconfigure(2, weight=1)
        cab = ctk.CTkFrame(ed, fg_color="transparent")
        cab.grid(row=0, column=0, sticky="ew", padx=16, pady=(14, 6))
        cab.grid_columnconfigure(0, weight=1)
        self.lbl_arquivo = ctk.CTkLabel(cab, text="Nenhum roteiro aberto", font=fonte(16, True),
                                        text_color=COR["texto"], anchor="w")
        self.lbl_arquivo.grid(row=0, column=0, sticky="ew")
        self.lbl_salvo = ctk.CTkLabel(cab, text="", font=fonte(12), text_color=COR["suave"])
        self.lbl_salvo.grid(row=0, column=1, padx=8)

        ferr = ctk.CTkFrame(ed, fg_color="transparent")
        ferr.grid(row=1, column=0, sticky="ew", padx=14, pady=(0, 8))
        self.menu_inserir = ctk.CTkOptionMenu(ferr, values=list(MODELOS_CENA), command=self.inserir_modelo,
                                              width=170, height=30, fg_color=COR["cartao2"],
                                              button_color=COR["cartao3"], button_hover_color=COR["acento"],
                                              dropdown_fg_color=COR["cartao2"], font=fonte(12, True),
                                              dynamic_resizing=False)
        self.menu_inserir.set(INSERIR)
        self.menu_inserir.grid(row=0, column=0)
        botao(ferr, "?  Tipos de cena", lambda: DialogoTexto(app, "Tipos de cena", AJUDA_CENAS), "texto",
              largura=130, altura=30).grid(row=0, column=1, padx=6)

        self.texto = ctk.CTkTextbox(ed, font=("Consolas", 14), wrap="word", undo=True, fg_color=COR["fundo"],
                                    text_color=COR["texto"], corner_radius=10, border_width=0)
        self.texto.grid(row=2, column=0, sticky="nsew", padx=14)
        for tag, cor in (("cena", COR["amarelo"]), ("anim", COR["roxo"]), ("ia", COR["rosa"]),
                         ("letreiro", COR["ciano"]), ("cab", COR["azul"]), ("post", "#9be9a8"),
                         ("coment", COR["fraco"])):
            self.texto.tag_config(tag, foreground=cor)
        self.texto.tag_config("enfase", foreground=COR["amarelo"], underline=True)
        self.texto.bind("<KeyRelease>", self._digitou)
        self.texto.bind("<Control-s>", self._ctrl_s)
        self.texto.bind("<Control-S>", self._ctrl_s)
        self.lbl_estimativa = ctk.CTkLabel(ed, text="", font=fonte(12, True), text_color=COR["suave"], anchor="w",
                                           height=22)
        self.lbl_estimativa.grid(row=3, column=0, sticky="ew", padx=18, pady=(6, 0))

        rod = ctk.CTkFrame(ed, fg_color="transparent")
        rod.grid(row=4, column=0, sticky="ew", padx=14, pady=(8, 14))
        rod.grid_columnconfigure(1, weight=1)
        self.btn_excluir = botao(rod, "Excluir", self.excluir, "fantasma", largura=90)
        self.btn_excluir.grid(row=0, column=0)
        self.btn_salvar = botao(rod, "Salvar", self.salvar, "normal", largura=100)
        self.btn_salvar.grid(row=0, column=2, padx=6)
        self.btn_gerar = botao(rod, "▶  Gerar este vídeo", self.gerar_este, "acento", largura=170)
        self.btn_gerar.grid(row=0, column=3)
        self._editor_ativo(False)

    # ---------- lista
    def ao_mostrar(self) -> None:
        self.atualizar_lista()

    def _info_item(self, p: Path) -> tuple[str, str]:
        try:
            texto = F.ler_texto(p)
        except OSError:
            return p.stem, p.name
        m = re.search(r"^\s*t[ií]tulo\s*:\s*(.+)$", texto, re.I | re.M)
        est = F.estimar_roteiro(texto, self.app.cfg)
        dur = f"~{est['segundos']:.0f} s" if est["segundos"] else "vazio"
        if F.achar_narracao_propria(F.Roteiro(arquivo=p, nome=p.stem)):
            dur = "sua voz"
        return (m.group(1).strip() if m else p.stem.replace("_", " ")), f"{p.name}  ·  {dur}"

    def atualizar_lista(self, selecionar: Path | None = None) -> None:
        for w in self.lista.winfo_children():
            w.destroy()
        self.itens = {}
        roteiros = F.todos_roteiros()
        alvo = selecionar or self.atual
        if alvo is not None and not alvo.exists():
            alvo = None
        if not roteiros:
            ctk.CTkLabel(self.lista, text="Nenhum roteiro ainda.\n\nEscreva a partir de uma ideia\n"
                                          "(página Ideias) ou clique em + Novo.",
                         font=fonte(13), text_color=COR["suave"], justify="center").pack(pady=40)
        for p in roteiros:
            titulo, info = self._info_item(p)
            it = ItemRoteiro(self.lista, p, titulo, self.app.status_de(p), info, self.selecionar, p == alvo)
            it.pack(fill="x", padx=6, pady=4)
            self.itens[p] = it
        pend = len([p for p in F.pendentes() if p not in self.app.gerando])
        self.lbl_resumo.configure(text=f"{len(roteiros)} roteiro(s)  ·  {pend} para gerar  ·  "
                                       "edite, confira os fatos e gere o vídeo")
        self.btn_pendentes.configure(text=f"▶  Gerar novos ({pend})",
                                     state="normal" if pend and not self.app.trabalhando else "disabled")
        if alvo is not None:
            self.selecionar(alvo, forcar=selecionar is not None)
        elif roteiros:
            self.selecionar(roteiros[0])
        else:
            self.atual = None
            self._editor_ativo(False)
        if self.atual is not None:
            self.btn_gerar.configure(state="disabled" if self.app.trabalhando else "normal")

    def selecionar(self, p: Path, forcar: bool = False) -> None:
        for q, it in self.itens.items():
            it.destacar(q == p)
        if p == self.atual and not forcar:
            self._atualizar_cabecalho()
            return
        if self.sujo:
            self.salvar(atualizar=False)
        self.atual = p
        self._carregando = True
        self.texto.configure(state="normal")
        self.texto.delete("1.0", "end")
        try:
            self.texto.insert("1.0", F.normalizar_linhas(F.ler_texto(p)))   # sem \r: o Windows põe ao salvar
        except OSError as e:
            self.texto.insert("1.0", f"// não consegui abrir o arquivo: {e}")
        try:
            texto_tk(self.texto).edit_reset()      # o Ctrl+Z não "desfaz" a abertura do arquivo
        except tk.TclError:
            pass
        self._carregando = False
        self.sujo = False
        self._editor_ativo(True)
        self._destacar()
        self._atualizar_cabecalho()

    def _atualizar_cabecalho(self) -> None:
        if self.atual is None:
            self.lbl_arquivo.configure(text="Nenhum roteiro aberto")
            self.lbl_salvo.configure(text="")
            return
        self.lbl_arquivo.configure(text=self.atual.name)
        if self.sujo:
            self.lbl_salvo.configure(text="●  não salvo", text_color=COR["laranja"])
        else:
            txt, cor = STATUS.get(self.app.status_de(self.atual), STATUS["novo"])
            self.lbl_salvo.configure(text=txt.lower(), text_color=cor)

    def _editor_ativo(self, sim: bool) -> None:
        estado = "normal" if sim else "disabled"
        for b in (self.btn_excluir, self.btn_salvar, self.btn_gerar):
            b.configure(state=estado)
        self.menu_inserir.configure(state=estado)
        if not sim:
            self.texto.configure(state="normal")
            self.texto.delete("1.0", "end")
            self.texto.configure(state="disabled")
            self.lbl_estimativa.configure(text="")
            self._atualizar_cabecalho()
        elif self.app.trabalhando:
            self.btn_gerar.configure(state="disabled")

    # ---------- editor
    def _digitou(self, _e: Any = None) -> None:
        if self._carregando or self.atual is None:
            return
        if not self.sujo:
            self.sujo = True
            self._atualizar_cabecalho()
        if self._job:
            self.after_cancel(self._job)
        self._job = self.after(300, self._destacar)

    def _ctrl_s(self, _e: Any = None) -> str:
        self.salvar()
        return "break"

    def _destacar(self) -> None:
        self._job = None
        for tag in ("cena", "anim", "ia", "letreiro", "cab", "post", "coment", "enfase"):
            self.texto.tag_remove(tag, "1.0", "end")
        conteudo = self.texto.get("1.0", "end-1c")
        em_post = False
        for i, li in enumerate(conteudo.split("\n"), 1):
            s = li.strip()
            if em_post:
                tag = "post"
            elif s.startswith("//"):
                tag = "coment"
            elif s.startswith(">"):
                tipo = F.interpretar_midia(s[1:])[0]
                tag = "anim" if tipo in F.ANIMACOES else ("ia" if tipo == "ilustracao" else "cena")
            elif s.startswith("@"):
                tag = "letreiro"
            elif re.match(r"^(post|descri[cç][aã]o)\s*:", s, re.I):
                tag, em_post = "post", True
            elif re.match(r"^(t[ií]tulo|s[eé]rie|voz|velocidade|tom|m[uú]sica)\s*:", s, re.I):
                tag = "cab"
            else:
                for m in re.finditer(r"\*[^*\n]+\*", li):
                    self.texto.tag_add("enfase", f"{i}.{m.start()}", f"{i}.{m.end()}")
                continue
            self.texto.tag_add(tag, f"{i}.0", f"{i}.end")
        self._estimar(conteudo)

    def _estimar(self, conteudo: str) -> None:
        if self.atual is None:
            return
        if F.achar_narracao_propria(F.Roteiro(arquivo=self.atual, nome=self.atual.stem)):
            self.lbl_estimativa.configure(text="♪  usa a sua gravação (o tempo vem do áudio)", text_color=COR["azul"])
            return
        est = F.estimar_roteiro(conteudo, self.app.cfg)
        seg = est["segundos"]
        if not est["palavras"]:
            self.lbl_estimativa.configure(text="")
            return
        nome, tam = F.tamanho_roteiro(self.app.cfg)
        lo, hi = tam["meta"]
        if lo <= seg <= hi:
            cor, aviso = COR["verde"], f"  ·  dentro do tamanho {nome} ({tam['segundos'][0]}–{tam['segundos'][1]} s)"
        else:
            cor = COR["laranja"] if (lo * 0.75 <= seg <= hi * 1.3) else COR["vermelho"]
            aviso = (f"  ·  {'curto' if seg < lo else 'comprido'} para o tamanho {nome} "
                     f"({tam['segundos'][0]}–{tam['segundos'][1]} s)")
            if nome == "longo" and seg < 61:
                aviso += " — o TikTok só paga acima de 1 min"
        self.lbl_estimativa.configure(text=f"⏱  ~{seg:.0f} s  ·  {est['palavras']} palavras  ·  "
                                           f"{est['cenas']} cenas{aviso}", text_color=cor)

    def inserir_modelo(self, escolha: str) -> None:
        self.menu_inserir.set(INSERIR)
        modelo = MODELOS_CENA.get(escolha)
        if not modelo or self.atual is None:
            return
        tx = texto_tk(self.texto)
        pos = tx.index("insert linestart")
        if escolha.startswith("Letreiro"):
            tx.insert(pos, modelo)
        else:
            antes = tx.get(f"{pos} -1 line linestart", pos).strip() if pos != "1.0" else ""
            tx.insert(pos, ("\n" if antes else "") + modelo + "\n")
        tx.see("insert")
        self._digitou()
        self.texto.focus_set()

    def salvar(self, atualizar: bool = True) -> None:
        if self.atual is None:
            return
        texto = F.normalizar_linhas(self.texto.get("1.0", "end-1c"))
        try:
            self.atual.write_text(texto if texto.endswith("\n") else texto + "\n", encoding="utf-8")
        except OSError as e:
            messagebox.showerror("Fábrica Dark", f"Não consegui salvar:\n{e}")
            return
        self.sujo = False
        if atualizar:
            self.atualizar_lista()
            self.app.dock.aviso(f"Salvo: {self.atual.name}", "ok")
            self.app.atualizar_contadores()

    def salvar_se_preciso(self) -> None:
        if self.sujo:
            self.salvar(atualizar=False)

    # ---------- ações
    def novo(self) -> None:
        d = ctk.CTkInputDialog(title="Novo roteiro", text="Sobre o que é o vídeo?\n(vira o nome do arquivo)",
                               button_fg_color=COR["acento"], button_hover_color=COR["acento_hover"])
        nome = (d.get_input() or "").strip()
        if not nome:
            return
        self.salvar_se_preciso()
        p = F.novo_roteiro(nome)
        self.atualizar_lista(selecionar=p)
        self.texto.focus_set()

    def criar_com_ia(self) -> None:
        cfg = self.app.cfg
        if IA.automatica(cfg):
            d = ctk.CTkInputDialog(title="Criar roteiro com IA", text="Sobre o que é o vídeo?\n"
                                   "(ex.: o caso do ET de Varginha)", button_fg_color=COR["acento"],
                                   button_hover_color=COR["acento_hover"])
            tema = (d.get_input() or "").strip()
            if not tema:
                return

            def trabalho(_avisar: Callable[[str], None]) -> Any:
                return IA.gerar_roteiro_livre(tema, F.carregar_cfg())

            def fim(res: Any, erro: str | None) -> None:
                if erro:
                    self.app.dock.aviso(f"Roteiro: {erro}", "erro")
                    return
                self.app.dock.aviso(f"✎ Roteiro pronto: {res.name}. Confira os fatos antes de postar!", "ok")
                self.app.abrir_roteiro(res)
            self.app.tarefa_ia(f"Escrevendo um roteiro sobre: {tema}", trabalho, fim)
            return

        def importar(texto: str) -> str | None:
            p = IA.salvar_roteiro_tema(IA.carregar_temas(), None, texto, "colado")
            self.app.abrir_roteiro(p)
            self.app.dock.aviso(f"Roteiro criado: {p.name}", "ok")
            return None
        DialogoColar(self.app, "Criar roteiro com IA",
                     "O pedido pede um roteiro de 65–80 s, com fatos verdadeiros, já no formato da Fábrica. "
                     "Funciona no Claude, ChatGPT ou Gemini.", F.montar_prompt_ia, "Salvar roteiro", importar,
                     pedir_tema="Sobre o que é o vídeo? Ex.: o caso do ET de Varginha")

    def excluir(self) -> None:
        if self.atual is None:
            return
        if not messagebox.askyesno("Excluir roteiro",
                                   f"Mover \"{self.atual.name}\" para a lixeira da Fábrica?\n"
                                   "(fica em _cache\\lixeira, dá para recuperar)"):
            return
        F.excluir_roteiro(self.atual)
        self.atual, self.sujo = None, False
        self.atualizar_lista()
        self.app.atualizar_contadores()

    def gerar_este(self) -> None:
        if self.atual is not None:
            self.salvar(atualizar=False)
            self.app.gerar([self.atual])

    def gerar_pendentes(self) -> None:
        self.salvar_se_preciso()
        self.app.gerar(F.pendentes())


# ======================================================================
#  Página 3: Vídeos prontos
# ======================================================================
class CartaoVideo(ctk.CTkFrame):
    def __init__(self, master: Any, app: "App", video: Path, postado: str | None, duracao: float):
        super().__init__(master, fg_color=COR["cartao"], corner_radius=14, border_width=1, border_color=COR["borda"])
        self.app, self.video = app, video
        self.grid_columnconfigure(1, weight=1)
        capa = F.arquivo_pronto(video.stem, "_capa.jpg")
        self._img: ctk.CTkImage | None = None
        if capa.exists():
            try:
                with Image.open(capa) as im:
                    copia = im.convert("RGB").copy()
                self._img = ctk.CTkImage(light_image=copia, dark_image=copia, size=(108, 192))
            except Exception:
                self._img = None
        foto = ctk.CTkLabel(self, text="" if self._img else "sem capa", image=self._img, width=108, height=192,
                            fg_color=COR["fundo"], corner_radius=10, text_color=COR["suave"], cursor="hand2")
        foto.grid(row=0, column=0, rowspan=6, padx=12, pady=12, sticky="n")
        foto.bind("<Button-1>", lambda _e: F.abrir(video))

        titulo = F.titulo_rapido(F.P_ROTEIROS / f"{video.stem}.txt") if (
            F.P_ROTEIROS / f"{video.stem}.txt").exists() else video.stem.replace("_", " ")
        ctk.CTkLabel(self, text=resumir(titulo, 70), font=fonte(14, True), text_color=COR["texto"], anchor="w",
                     justify="left", wraplength=240).grid(row=0, column=1, sticky="ew", padx=(0, 12), pady=(14, 0))
        info = (f"{duracao:.0f} s  ·  {time.strftime('%d/%m %H:%M', time.localtime(video.stat().st_mtime))}"
                f"  ·  {video.stat().st_size / 1e6:.0f} MB")
        ctk.CTkLabel(self, text=info, font=fonte(12), text_color=COR["suave"], anchor="w").grid(
            row=1, column=1, sticky="ew", padx=(0, 12))
        chips = ctk.CTkFrame(self, fg_color="transparent")
        chips.grid(row=2, column=1, sticky="w", pady=(6, 0))
        if postado:
            chip(chips, f"POSTADO {postado[:10]}", COR["roxo"]).pack(side="left")
        else:
            chip(chips, "PARA POSTAR", COR["verde"]).pack(side="left")
        if 0 < duracao < 61 and F.tamanho_roteiro(app.cfg)[0] == "longo":
            chip(chips, "MENOS DE 1 MIN", COR["laranja"]).pack(side="left", padx=(6, 0))
        if not F.arquivo_pronto(video.stem, "_descricao.txt").exists():
            chip(chips, "SEM DESCRIÇÃO", COR["suave"]).pack(side="left", padx=(6, 0))

        self.textos = F.descricoes_do_video(video)
        previa = self.textos.get("tiktok", "").replace("\n", " ")
        ctk.CTkLabel(self, text=resumir(previa, 110) or "(sem descrição — veja o menu ⋯)", font=fonte(12),
                     text_color=COR["fraco"], anchor="w", justify="left", wraplength=240).grid(
            row=3, column=1, sticky="ew", padx=(0, 12), pady=(8, 0))

        bt = ctk.CTkFrame(self, fg_color="transparent")
        bt.grid(row=4, column=1, sticky="ew", padx=(0, 12), pady=(10, 0))
        botao(bt, "▶  Assistir", lambda: F.abrir(video), "acento", largura=96, altura=30).pack(side="left")
        self.btn_copiar = botao(bt, "Copiar ▾", self._menu_copiar, "normal", largura=86, altura=30)
        self.btn_copiar.pack(side="left", padx=6)
        self.btn_mais = botao(bt, "⋯", self._menu, "texto", largura=34, altura=30)
        self.btn_mais.pack(side="left")
        self.sw = ctk.CTkSwitch(self, text="Já postei", command=self.alternar, progress_color=COR["roxo"],
                                font=fonte(12), text_color=COR["texto"])
        self.sw.grid(row=5, column=1, sticky="w", pady=(8, 12))
        if postado:
            self.sw.select()

    def _menu_copiar(self) -> None:
        itens: list[tuple[str, Callable[[], Any]] | None] = []
        for chave, _rot in IA.SECOES_DESCRICAO:
            if self.textos.get(chave):
                itens.append((f"Copiar para o {IA.NOMES_SECAO[chave]}", lambda k=chave: self.copiar(k)))
        if not itens:
            itens.append(("Escrever a descrição agora", lambda: DialogoDescricao(self.app, self.video)))
        menu_popup(self.btn_copiar, itens)

    def _menu(self) -> None:
        itens: list[tuple[str, Callable[[], Any]] | None] = [
            ("Ver a descrição completa", lambda: DialogoDescricao(self.app, self.video)),
            None,
            ("Mostrar na pasta", lambda: mostrar_na_pasta(self.video))]
        cred = F.arquivo_pronto(self.video.stem, "_creditos.txt")
        if cred.exists():
            itens.append(("Abrir créditos das imagens", lambda: F.abrir(cred)))
        capa = F.arquivo_pronto(self.video.stem, "_capa.jpg")
        if capa.exists():
            itens.append(("Abrir capa", lambda: F.abrir(capa)))
        rot = F.P_ROTEIROS / f"{self.video.stem}.txt"
        if rot.exists():
            itens.append(("Abrir roteiro", lambda: self.app.abrir_roteiro(rot)))
        menu_popup(self.btn_mais, itens)

    def copiar(self, chave: str = "tiktok") -> None:
        texto = self.textos.get(chave, "")
        self.app.clipboard_clear()
        self.app.clipboard_append(texto)
        self.app.dock.aviso(f"{IA.NOMES_SECAO.get(chave, chave)} copiado — \"{resumir(self.video.stem, 30)}\".", "ok")

    def alternar(self) -> None:
        F.marcar_postado(self.video.name, bool(self.sw.get()))
        self.app.after(150, lambda: self.app.paginas["prontos"].ao_mostrar())
        self.app.atualizar_contadores()


class PaginaProntos(ctk.CTkFrame):
    def __init__(self, master: Any, app: "App"):
        super().__init__(master, fg_color="transparent")
        self.app = app
        self._duracoes: dict[tuple[str, float], float] = {}
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(3, weight=1)
        topo, self.lbl_resumo, acoes = titulo_pagina(self, "Vídeos prontos")
        topo.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        botao(acoes, "Painel no navegador", lambda: F.abrir(F.gerar_painel()), "normal", largura=170).pack(
            side="left", padx=4)

        pasta = cartao(self)
        pasta.grid(row=1, column=0, sticky="ew", pady=(0, 10))
        pasta.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(pasta, text="Salvando em", font=fonte(12, True), text_color=COR["suave"]).grid(
            row=0, column=0, padx=(16, 10), pady=12)
        self.lbl_pasta = ctk.CTkLabel(pasta, text="", font=fonte(13), text_color=COR["texto"], anchor="w")
        self.lbl_pasta.grid(row=0, column=1, sticky="ew")
        botao(pasta, "Abrir", lambda: F.abrir(F.P_PRONTOS), "texto", largura=64, altura=30).grid(row=0, column=2)
        botao(pasta, "Trocar pasta…", app.escolher_pasta_saida, "normal", largura=124, altura=30).grid(
            row=0, column=3, padx=(6, 12))
        self.filtro = ctk.CTkSegmentedButton(self, values=["Todos", "Para postar", "Postados"],
                                             command=lambda _v: self.ao_mostrar(), font=fonte(12, True), height=32,
                                             selected_color=COR["cartao3"], selected_hover_color=COR["borda2"],
                                             unselected_color=COR["cartao"], unselected_hover_color=COR["cartao2"],
                                             fg_color=COR["cartao"])
        self.filtro.set("Todos")
        self.filtro.grid(row=2, column=0, sticky="w", pady=(0, 8))
        self.lista = ctk.CTkScrollableFrame(self, fg_color="transparent", scrollbar_button_color=COR["borda"],
                                            scrollbar_button_hover_color=COR["suave"])
        self.lista.grid(row=3, column=0, sticky="nsew")
        self.lista.grid_columnconfigure(0, weight=1, uniform="col")
        self.lista.grid_columnconfigure(1, weight=1, uniform="col")

    def _duracao(self, v: Path) -> float:
        chave = (v.name, v.stat().st_mtime)
        if chave not in self._duracoes:
            self._duracoes[chave] = F.duracao_midia(v) if self.app.ffmpeg_ok else 0.0
        return self._duracoes[chave]

    def ao_mostrar(self) -> None:
        for w in self.lista.winfo_children():
            w.destroy()
        self.lbl_pasta.configure(text=resumir(str(F.P_PRONTOS), 70)
                                 + ("   (padrão)" if F.P_PRONTOS == F.P_PRONTOS_PADRAO else ""))
        videos = sorted(F.videos_prontos(), key=lambda p: p.stat().st_mtime, reverse=True)
        postados = F.ler_postados()
        n_post = sum(1 for v in videos if F.esta_postado(v.name, postados))
        self.lbl_resumo.configure(text=f"{len(videos)} vídeo(s)  ·  {len(videos) - n_post} para postar  ·  "
                                       "suba pelo TikTok Studio / Meta Business Suite")
        filtro = self.filtro.get()
        if filtro == "Para postar":
            videos = [v for v in videos if not F.esta_postado(v.name, postados)]
        elif filtro == "Postados":
            videos = [v for v in videos if F.esta_postado(v.name, postados)]
        if not videos:
            ctk.CTkLabel(self.lista, text="Nenhum vídeo aqui ainda.\nGere um na página Roteiros.",
                         font=fonte(14), text_color=COR["suave"], justify="center").grid(
                row=0, column=0, columnspan=2, pady=60)
        for i, v in enumerate(videos[:60]):
            marca = F.redes_postadas(postados.get(v.name)) if F.esta_postado(v.name, postados) else {}
            CartaoVideo(self.lista, self.app, v, min(marca.values()) if marca else None, self._duracao(v)).grid(
                row=i // 2, column=i % 2, sticky="nsew", padx=5, pady=5)


# ======================================================================
#  Página: Voz
# ======================================================================
class PaginaVoz(ctk.CTkFrame):
    def __init__(self, master: Any, app: "App"):
        super().__init__(master, fg_color="transparent")
        self.app = app
        self._vozes_carregadas = False
        self.var_voz = tk.StringVar(value="pt-BR-AntonioNeural")
        self.grid_columnconfigure(0, weight=3)
        self.grid_columnconfigure(1, weight=2)
        self.grid_rowconfigure(1, weight=1)

        topo, _lbl, _acoes = titulo_pagina(self, "Voz da narração", "Escolha a voz, ouça e salve como padrão.")
        topo.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 12))

        esq = cartao(self)
        esq.grid(row=1, column=0, sticky="nsew", padx=(0, 12))
        esq.grid_columnconfigure(0, weight=1)
        esq.grid_rowconfigure(2, weight=1)
        self.motor = ctk.CTkSegmentedButton(esq, values=["Microsoft (grátis)", "ElevenLabs"],
                                            command=self._trocou_motor, font=fonte(13, True), height=34,
                                            selected_color=COR["acento"], selected_hover_color=COR["acento_hover"],
                                            unselected_color=COR["cartao2"], unselected_hover_color=COR["cartao3"],
                                            fg_color=COR["cartao2"])
        self.motor.grid(row=0, column=0, sticky="w", padx=16, pady=(16, 10))
        self.lbl_motor = ctk.CTkLabel(esq, text="", font=fonte(12), text_color=COR["suave"], anchor="w",
                                      wraplength=520, justify="left")
        self.lbl_motor.grid(row=1, column=0, sticky="ew", padx=16)

        # --- Microsoft
        self.f_edge = ctk.CTkFrame(esq, fg_color="transparent")
        self.f_edge.grid_columnconfigure(1, weight=1)
        self.f_edge.grid_rowconfigure(0, weight=1)
        self.lista_vozes = ctk.CTkScrollableFrame(self.f_edge, height=230, fg_color=COR["fundo"], corner_radius=10,
                                                  scrollbar_button_color=COR["borda"])
        self.lista_vozes.grid(row=0, column=0, columnspan=3, sticky="nsew", pady=(8, 10))
        ctk.CTkLabel(self.lista_vozes, text="Carregando vozes…", text_color=COR["suave"]).pack(pady=20)
        self.vel = self._slider(self.f_edge, 1, "Velocidade", -30, 30, 60, lambda v: f"{int(round(v)):+d}%")
        self.tom = self._slider(self.f_edge, 2, "Tom (grave ↔ agudo)", -12, 12, 24, lambda v: f"{int(round(v)):+d} Hz")

        # --- ElevenLabs
        self.f_el = ctk.CTkFrame(esq, fg_color="transparent")
        self.f_el.grid_columnconfigure(1, weight=1)
        self.el_chave = self._entrada(self.f_el, 0, "Chave da API", "cole aqui a chave (elevenlabs.io > API Keys)",
                                      mostrar="•")
        self.el_voz = self._entrada(self.f_el, 1, "Voice ID", "ID da voz (My Voices > abrir a voz > copiar ID)")
        self.el_modelo = self._entrada(self.f_el, 2, "Modelo", "eleven_multilingual_v2")
        ctk.CTkLabel(self.f_el, text="Atenção: o plano grátis do ElevenLabs não permite uso comercial. Para "
                                     "monetizar, precisa de um plano pago (Starter ou superior).",
                     font=fonte(12), text_color=COR["laranja"], wraplength=520, justify="left").grid(
            row=3, column=0, columnspan=2, sticky="w", pady=(10, 0))
        botao(self.f_el, "Abrir site do ElevenLabs", lambda: webbrowser.open("https://elevenlabs.io"), "fantasma",
              largura=200, altura=30).grid(row=4, column=0, columnspan=2, sticky="w", pady=(8, 0))

        # --- teste e salvar
        baixo = ctk.CTkFrame(esq, fg_color="transparent")
        baixo.grid(row=3, column=0, sticky="ew", padx=16, pady=(8, 16))
        baixo.grid_columnconfigure(0, weight=1)
        self.frase = ctk.CTkEntry(baixo, height=34, fg_color=COR["fundo"], border_color=COR["borda"], font=fonte(13))
        self.frase.insert(0, FRASE_TESTE)
        self.frase.grid(row=0, column=0, columnspan=3, sticky="ew", pady=(0, 10))
        self.lbl_teste = ctk.CTkLabel(baixo, text="", font=fonte(12), text_color=COR["suave"], anchor="w")
        self.lbl_teste.grid(row=1, column=0, sticky="ew")
        botao(baixo, "▶  Ouvir", self.ouvir_escolhida, "normal", largura=110).grid(row=1, column=1, padx=6)
        botao(baixo, "Salvar como padrão", self.salvar, "acento", largura=170).grid(row=1, column=2)

        # --- sua voz
        dir_ = cartao(self)
        dir_.grid(row=1, column=1, sticky="nsew")
        dir_.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(dir_, text="Usar a sua própria voz", font=fonte(16, True), text_color=COR["texto"]).grid(
            row=0, column=0, sticky="w", padx=16, pady=(16, 8))
        explic = ("1. Grave a narração lendo o roteiro (celular serve).\n\n"
                  "2. Salve o áudio com o MESMO nome do roteiro na pasta roteiros:\n"
                  "     mappin.txt  +  mappin.mp3\n\n"
                  "3. Gere o vídeo normalmente: a Fábrica usa o seu áudio e corta as cenas no tempo da sua fala.\n\n"
                  "Serve também para áudio pronto do ElevenLabs, CapCut ou outra IA.\n\n"
                  "Para a legenda sair exata palavra por palavra, instale o Whisper (uma vez só, ~500 MB).")
        ctk.CTkLabel(dir_, text=explic, font=fonte(13), text_color=COR["suave"], wraplength=330, justify="left").grid(
            row=1, column=0, sticky="w", padx=16)
        self.btn_whisper = botao(dir_, "Instalar Whisper", self.instalar_whisper, "normal", largura=200)
        self.btn_whisper.grid(row=2, column=0, sticky="w", padx=16, pady=(16, 6))
        botao(dir_, "Abrir pasta de roteiros", lambda: F.abrir(F.P_ROTEIROS), "fantasma", largura=200).grid(
            row=3, column=0, sticky="w", padx=16, pady=(0, 16))

    # --- construtores
    def _slider(self, master: Any, linha: int, rotulo: str, de: float, ate: float, passos: int,
                fmt: Callable[[float], str]) -> ctk.CTkSlider:
        ctk.CTkLabel(master, text=rotulo, font=fonte(13), text_color=COR["texto"]).grid(
            row=linha, column=0, sticky="w", pady=4)
        valor = ctk.CTkLabel(master, text="", width=70, font=fonte(13, True), text_color=COR["amarelo"])
        valor.grid(row=linha, column=2, sticky="e")
        s = ctk.CTkSlider(master, from_=de, to=ate, number_of_steps=passos, width=260, progress_color=COR["acento"],
                          button_color="#ffffff", button_hover_color="#dddddd",
                          command=lambda v: valor.configure(text=fmt(v)))
        s.grid(row=linha, column=1, sticky="ew", padx=10)
        s.set(0)
        valor.configure(text=fmt(0))
        setattr(s, "_rotulo_valor", (valor, fmt))
        return s

    def _entrada(self, master: Any, linha: int, rotulo: str, dica: str, mostrar: str = "") -> ctk.CTkEntry:
        ctk.CTkLabel(master, text=rotulo, font=fonte(13), text_color=COR["texto"]).grid(
            row=linha, column=0, sticky="w", pady=6, padx=(0, 10))
        if mostrar:
            e = ctk.CTkEntry(master, height=34, placeholder_text=dica, fg_color=COR["fundo"],
                             border_color=COR["borda"], show=mostrar)
        else:
            e = ctk.CTkEntry(master, height=34, placeholder_text=dica, fg_color=COR["fundo"],
                             border_color=COR["borda"])
        e.grid(row=linha, column=1, sticky="ew", pady=6)
        return e

    @staticmethod
    def _por(slider: ctk.CTkSlider, valor: float) -> None:
        slider.set(valor)
        lbl, fmt = getattr(slider, "_rotulo_valor")
        lbl.configure(text=fmt(valor))

    @staticmethod
    def _pegar(e: ctk.CTkEntry, texto: str) -> None:
        e.delete(0, "end")
        if texto:
            e.insert(0, texto)

    # --- ciclo da página
    def ao_mostrar(self) -> None:
        cfg = self.app.cfg
        eleven = cfg.s("narracao", "motor", "edge").lower() == "elevenlabs"
        self.motor.set("ElevenLabs" if eleven else "Microsoft (grátis)")
        self.var_voz.set(cfg.s("narracao", "voz", "pt-BR-AntonioNeural") or "pt-BR-AntonioNeural")
        self._por(self.vel, float(re.sub(r"[^\d+-]", "", cfg.s("narracao", "velocidade", "+6%")) or 0))
        self._por(self.tom, float(re.sub(r"[^\d+-]", "", cfg.s("narracao", "tom", "-3Hz")) or 0))
        self._pegar(self.el_chave, cfg.s("narracao", "elevenlabs_chave"))
        self._pegar(self.el_voz, cfg.s("narracao", "elevenlabs_voz_id"))
        self._pegar(self.el_modelo, cfg.s("narracao", "elevenlabs_modelo", "eleven_multilingual_v2"))
        self._trocou_motor(self.motor.get())
        tem = importlib.util.find_spec("faster_whisper") is not None
        self.btn_whisper.configure(text="✓ Whisper instalado" if tem else "Instalar Whisper",
                                   state="disabled" if tem else "normal")
        if not self._vozes_carregadas:
            self._vozes_carregadas = True
            threading.Thread(target=self._carregar_vozes, daemon=True).start()

    def _trocou_motor(self, valor: str) -> None:
        if valor == "ElevenLabs":
            self.f_edge.grid_remove()
            self.f_el.grid(row=2, column=0, sticky="nsew", padx=16, pady=(6, 0))
            self.lbl_motor.configure(text="A voz mais realista. Gasta créditos da sua conta ElevenLabs.")
        else:
            self.f_el.grid_remove()
            self.f_edge.grid(row=2, column=0, sticky="nsew", padx=16, pady=(6, 0))
            self.lbl_motor.configure(text="Vozes neurais da Microsoft: grátis e automáticas. Clique em ▶ para ouvir "
                                          "cada uma com a velocidade e o tom escolhidos.")

    def _carregar_vozes(self) -> None:
        try:
            vozes = F.vozes_edge()
        except Exception:
            vozes = list(F.VOZES_PADRAO)
        self.app.na_ui(lambda: self._montar_vozes(vozes or list(F.VOZES_PADRAO)))

    def _montar_vozes(self, vozes: list[dict]) -> None:
        for w in self.lista_vozes.winfo_children():
            w.destroy()
        atual = self.var_voz.get()
        if atual not in {v["nome"] for v in vozes}:
            vozes = [{"nome": atual, "genero": "", "local": atual[:5]}] + vozes
        for v in vozes:
            linha = ctk.CTkFrame(self.lista_vozes, fg_color="transparent")
            linha.pack(fill="x", padx=4, pady=2)
            nome = re.sub(r"^[a-z]{2}-[A-Z]{2}-", "", v["nome"]).replace("Neural", "")
            nome = nome.replace("Multilingual", " (multilíngue)")
            rotulo = f"{nome}   ·   {v['genero'] or 'voz'}   ·   {v['local']}"
            ctk.CTkRadioButton(linha, text=rotulo, variable=self.var_voz, value=v["nome"], font=fonte(13),
                               fg_color=COR["acento"], hover_color=COR["acento_hover"],
                               text_color=COR["texto"]).pack(side="left", padx=6, pady=4)
            botao(linha, "▶", lambda n=v["nome"]: self.ouvir(n), "normal", largura=38, altura=28).pack(
                side="right", padx=6)

    # --- ações
    def _valores(self) -> tuple[str, str]:
        return f"{int(round(self.vel.get())):+d}%", f"{int(round(self.tom.get())):+d}Hz"

    def ouvir_escolhida(self) -> None:
        if self.motor.get() == "ElevenLabs":
            self.salvar(silencioso=True)
            self._gerar_amostra(lambda: F.amostra_elevenlabs(self.frase.get(), F.carregar_cfg()), "ElevenLabs")
        else:
            self.ouvir(self.var_voz.get())

    def ouvir(self, voz: str) -> None:
        vel, tom = self._valores()
        frase = self.frase.get().strip() or FRASE_TESTE
        self._gerar_amostra(lambda: F.amostra_voz(voz, vel, tom, frase), voz)

    def _gerar_amostra(self, func: Callable[[], Path], nome: str) -> None:
        self.lbl_teste.configure(text=f"Gerando amostra de {resumir(nome, 30)}…", text_color=COR["suave"])

        def tarefa() -> None:
            try:
                arq = func()
                self.app.na_ui(lambda: (self.lbl_teste.configure(text="▶ tocando", text_color=COR["verde"]),
                                        tocar_audio(arq)))
            except Exception as e:  # noqa: BLE001
                erro = str(e)
                self.app.na_ui(lambda: self.lbl_teste.configure(text=f"✕ {resumir(erro, 90)}",
                                                                text_color=COR["vermelho"]))
        threading.Thread(target=tarefa, daemon=True).start()

    def salvar(self, silencioso: bool = False) -> None:
        vel, tom = self._valores()
        F.salvar_config({
            ("narracao", "motor"): "elevenlabs" if self.motor.get() == "ElevenLabs" else "edge",
            ("narracao", "voz"): self.var_voz.get(),
            ("narracao", "velocidade"): vel,
            ("narracao", "tom"): tom,
            ("narracao", "elevenlabs_chave"): self.el_chave.get().strip(),
            ("narracao", "elevenlabs_voz_id"): self.el_voz.get().strip(),
            ("narracao", "elevenlabs_modelo"): self.el_modelo.get().strip() or "eleven_multilingual_v2",
        })
        self.app.recarregar_cfg()
        if not silencioso:
            self.app.dock.aviso("Voz salva. Os próximos vídeos já saem com ela.", "ok")

    def instalar_whisper(self) -> None:
        self.btn_whisper.configure(state="disabled", text="Instalando… (alguns minutos)")
        self.app.dock.aviso("Instalando o Whisper em segundo plano…", "info")

        def tarefa() -> None:
            ok = F._pip(["faster-whisper"])
            self.app.na_ui(lambda: (self.btn_whisper.configure(
                text="✓ Whisper instalado" if ok else "Tentar de novo", state="disabled" if ok else "normal"),
                self.app.dock.aviso("Whisper instalado." if ok else "Não consegui instalar o Whisper (internet?).",
                                    "ok" if ok else "erro")))
        threading.Thread(target=tarefa, daemon=True).start()


# ======================================================================
#  Página: Ajustes
# ======================================================================
class PaginaAjustes(ctk.CTkFrame):
    def __init__(self, master: Any, app: "App"):
        super().__init__(master, fg_color="transparent")
        self.app = app
        self.campos: dict[tuple[str, str], tuple[Callable[[], str], Callable[[str], None]]] = {}
        self._job: str | None = None
        self._carregando = False
        self._img_previa: ctk.CTkImage | None = None
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        topo, self.lbl_estado, acoes = titulo_pagina(self, "Ajustes")
        topo.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 12))
        botao(acoes, "Restaurar padrão", self.restaurar, "fantasma", largura=150).pack(side="left", padx=4)
        botao(acoes, "Salvar ajustes", self.salvar, "acento", largura=150).pack(side="left", padx=(4, 0))

        self.rolagem = ctk.CTkScrollableFrame(self, fg_color="transparent", scrollbar_button_color=COR["borda"],
                                              scrollbar_button_hover_color=COR["suave"])
        self.rolagem.grid(row=1, column=0, sticky="nsew")
        self.rolagem.grid_columnconfigure(0, weight=1)

        prev = cartao(self)
        prev.grid(row=1, column=1, sticky="n", padx=(12, 0))
        ctk.CTkLabel(prev, text="Prévia do estilo", font=fonte(14, True), text_color=COR["texto"]).pack(
            padx=16, pady=(14, 8))
        self.lbl_previa = ctk.CTkLabel(prev, text="", width=270, height=480, fg_color=COR["fundo"], corner_radius=8)
        self.lbl_previa.pack(padx=16)
        ctk.CTkLabel(prev, text="(exemplo — o vídeo usa as suas imagens)", font=fonte(11),
                     text_color=COR["suave"]).pack(padx=16, pady=(6, 14))

        self._montar()

    # ---------- construtores de campo
    def _secao(self, titulo: str, sub: str = "") -> ctk.CTkFrame:
        c = cartao(self.rolagem)
        c.pack(fill="x", padx=(0, 8), pady=(0, 12))
        c.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(c, text=titulo, font=fonte(16, True), text_color=COR["texto"]).grid(
            row=0, column=0, columnspan=3, sticky="w", padx=16, pady=(14, 0 if sub else 8))
        if sub:
            ctk.CTkLabel(c, text=sub, font=fonte(12), text_color=COR["suave"], wraplength=560, justify="left").grid(
                row=1, column=0, columnspan=3, sticky="w", padx=16, pady=(0, 8))
        setattr(c, "_linha", 2)
        return c

    def _sub(self, c: ctk.CTkFrame) -> ctk.CTkFrame:
        """Pedaço de uma seção que aparece/some (ex.: campos de cada serviço de IA)."""
        linha = getattr(c, "_linha")
        setattr(c, "_linha", linha + 1)
        f = ctk.CTkFrame(c, fg_color="transparent")
        f.grid(row=linha, column=0, columnspan=3, sticky="ew")
        f.grid_columnconfigure(1, weight=1)
        setattr(f, "_linha", 0)
        return f

    def _rotulo(self, c: ctk.CTkFrame, texto: str) -> int:
        linha = getattr(c, "_linha")
        setattr(c, "_linha", linha + 1)
        ctk.CTkLabel(c, text=texto, font=fonte(13), text_color=COR["texto"], anchor="w", width=170).grid(
            row=linha, column=0, sticky="w", padx=(16, 12), pady=6)
        return linha

    def _link(self, c: ctk.CTkFrame, texto: str, url: str, largura: int = 260) -> None:
        linha = self._rotulo(c, "")
        botao(c, texto, lambda: webbrowser.open(url), "fantasma", largura=largura, altura=30).grid(
            row=linha, column=1, sticky="w")

    def _fim(self, c: ctk.CTkFrame) -> None:
        ctk.CTkFrame(c, fg_color="transparent", height=6).grid(row=getattr(c, "_linha"), column=0)

    def _mudou(self, *_: Any) -> None:
        if self._carregando:
            return
        self.lbl_estado.configure(text="●  alterações não salvas", text_color=COR["laranja"])
        if self._job:
            self.after_cancel(self._job)
        self._job = self.after(150, self._previa)

    def campo_entrada(self, c: ctk.CTkFrame, rotulo: str, chave: tuple[str, str], dica: str = "",
                      segredo: bool = False, largura: int = 300) -> ctk.CTkEntry:
        linha = self._rotulo(c, rotulo)
        if segredo:
            e = ctk.CTkEntry(c, width=largura, height=34, placeholder_text=dica, fg_color=COR["fundo"],
                             border_color=COR["borda"], show="•")
        else:
            e = ctk.CTkEntry(c, width=largura, height=34, placeholder_text=dica, fg_color=COR["fundo"],
                             border_color=COR["borda"])
        e.grid(row=linha, column=1, sticky="w", pady=6)
        e.bind("<KeyRelease>", self._mudou)

        def pegar() -> str:
            return e.get().strip()

        def por(v: str) -> None:
            e.delete(0, "end")
            if v:
                e.insert(0, v)
        self.campos[chave] = (pegar, por)
        return e

    def campo_slider(self, c: ctk.CTkFrame, rotulo: str, chave: tuple[str, str], de: float, ate: float,
                     passos: int, fmt: Callable[[float], str], para_cfg: Callable[[float], str]) -> None:
        linha = self._rotulo(c, rotulo)
        valor = ctk.CTkLabel(c, text="", width=90, font=fonte(13, True), text_color=COR["amarelo"], anchor="e")
        valor.grid(row=linha, column=2, sticky="e", padx=(0, 16))

        def mexeu(v: float) -> None:
            valor.configure(text=fmt(v))
            self._mudou()
        s = ctk.CTkSlider(c, from_=de, to=ate, number_of_steps=passos, command=mexeu, progress_color=COR["acento"],
                          button_color="#ffffff", button_hover_color="#dddddd")
        s.grid(row=linha, column=1, sticky="ew", pady=6)

        def pegar() -> str:
            return para_cfg(s.get())

        def por(v: str) -> None:
            try:
                x = float(v.replace(",", "."))
            except ValueError:
                x = de
            s.set(max(de, min(ate, x)))
            valor.configure(text=fmt(s.get()))
        self.campos[chave] = (pegar, por)

    def campo_switch(self, c: ctk.CTkFrame, rotulo: str, chave: tuple[str, str], dica: str = "") -> None:
        linha = self._rotulo(c, rotulo)
        sw = ctk.CTkSwitch(c, text=dica, command=self._mudou, progress_color=COR["acento"], font=fonte(12),
                           text_color=COR["suave"])
        sw.grid(row=linha, column=1, columnspan=2, sticky="w", pady=6)

        def pegar() -> str:
            return "sim" if sw.get() else "nao"

        def por(v: str) -> None:
            if v.strip().lower() in ("sim", "s", "yes", "true", "1", "on"):
                sw.select()
            else:
                sw.deselect()
        self.campos[chave] = (pegar, por)

    def campo_opcoes(self, c: ctk.CTkFrame, rotulo: str, chave: tuple[str, str], opcoes: dict[str, str],
                     segmentado: bool = True, ao_mudar: Callable[[str], None] | None = None) -> None:
        """opcoes: texto mostrado -> valor no config.ini"""
        linha = self._rotulo(c, rotulo)
        inverso = {v: k for k, v in opcoes.items()}

        def mudou(valor: str) -> None:
            self._mudou()
            if ao_mudar is not None:
                ao_mudar(opcoes.get(valor, ""))
        if segmentado:
            w: Any = ctk.CTkSegmentedButton(c, values=list(opcoes), command=mudou, font=fonte(12),
                                            selected_color=COR["acento"], selected_hover_color=COR["acento_hover"],
                                            unselected_color=COR["cartao2"], unselected_hover_color=COR["cartao3"],
                                            fg_color=COR["cartao2"])
        else:
            w = ctk.CTkOptionMenu(c, values=list(opcoes), command=mudou, width=220, fg_color=COR["cartao2"],
                                  button_color=COR["borda"], button_hover_color=COR["acento"],
                                  dropdown_fg_color=COR["cartao2"], font=fonte(13))
        w.grid(row=linha, column=1, columnspan=2, sticky="w", pady=6)

        def pegar() -> str:
            return opcoes.get(w.get(), next(iter(opcoes.values())))

        def por(v: str) -> None:
            v = v.strip().lower()
            achado = inverso.get(v) or next((k for k, val in opcoes.items() if val.lower() == v), None)
            w.set(achado or next(iter(opcoes)))
            if ao_mudar is not None:
                ao_mudar(opcoes.get(w.get(), ""))
        self.campos[chave] = (pegar, por)

    # ---------- montagem
    def _montar(self) -> None:
        # --- IA
        c = self._secao("✦  IA para ideias e roteiros",
                        "Com uma chave, a Fábrica escreve as ideias e os roteiros sozinha. No modo manual ela copia o "
                        "pedido e você cola no chat de qualquer IA (grátis, sem chave). Confira sempre os fatos.")
        self.campo_opcoes(c, "Quem escreve", ("ia", "provedor"),
                          {"Manual": "manual", "Gemini": "gemini", "Claude": "claude", "Outro (OpenAI)": "openai"},
                          ao_mudar=self._mostrar_ia)
        self.campo_opcoes(c, "Tamanho dos vídeos", ("roteiro", "tamanho"),
                          {"Curto 20–30 s": "curto", "Médio 35–45 s": "medio", "Longo 65–80 s": "longo"})
        self.f_gemini = self._sub(c)
        self.campo_entrada(self.f_gemini, "Chave do Gemini", ("ia", "gemini_chave"), "cole aqui a chave",
                           segredo=True)
        self._link(self.f_gemini, "Pegar chave grátis (AI Studio)", "https://aistudio.google.com/apikey")
        self.campo_entrada(self.f_gemini, "Modelo", ("ia", "gemini_modelo"), "auto (escolhe o mais novo)")
        self.f_claude = self._sub(c)
        self.campo_entrada(self.f_claude, "Chave do Claude", ("ia", "claude_chave"), "sk-ant-…", segredo=True)
        self._link(self.f_claude, "Criar chave (console.anthropic.com)", "https://console.anthropic.com/")
        self.campo_entrada(self.f_claude, "Modelo", ("ia", "claude_modelo"), "claude-sonnet-5-5")
        self.f_openai = self._sub(c)
        self.campo_entrada(self.f_openai, "Endereço (URL base)", ("ia", "openai_url"),
                           "ex.: https://api.groq.com/openai/v1")
        self.campo_entrada(self.f_openai, "Chave", ("ia", "openai_chave"), "se o serviço pedir", segredo=True)
        self.campo_entrada(self.f_openai, "Modelo", ("ia", "openai_modelo"), "nome do modelo")
        self.f_ia_comum = self._sub(c)
        self.campo_slider(self.f_ia_comum, "Criatividade", ("ia", "criatividade"), 0.2, 1.3, 11,
                          lambda v: "sóbria" if v < 0.55 else ("equilibrada" if v < 1.0 else "ousada"),
                          lambda v: f"{v:.1f}")
        linha = self._rotulo(self.f_ia_comum, "")
        self.btn_testar = botao(self.f_ia_comum, "Salvar e testar a IA", self.testar_ia, "normal", largura=180,
                                altura=30)
        self.btn_testar.grid(row=linha, column=1, sticky="w")
        linha = self._rotulo(self.f_ia_comum, "")
        self.lbl_teste_ia = ctk.CTkLabel(self.f_ia_comum, text="", font=fonte(12), text_color=COR["suave"],
                                         wraplength=300, justify="left", anchor="w")
        self.lbl_teste_ia.grid(row=linha, column=1, columnspan=2, sticky="w")
        self._fim(c)

        # --- imagens
        c = self._secao("Banco de imagens e vídeos",
                        "Com a chave grátis do Pixabay os fundos podem ser VÍDEOS. Sem chave, a Fábrica usa só fotos "
                        "(Openverse + Wikimedia). O Pexels pausou as chaves novas.")
        self.campo_entrada(c, "Chave do Pixabay", ("imagens", "pixabay_chave"), "cole aqui a sua chave", segredo=True)
        self._link(c, "Como pegar a chave (abre o site)", "https://pixabay.com/api/docs/")
        self.campo_entrada(c, "Chave do Pexels (antiga)", ("imagens", "pexels_chave"), "opcional", segredo=True)
        self.campo_slider(c, "Trocar de imagem a cada", ("imagens", "trocar_imagem_a_cada"), 0, 10, 20,
                          lambda v: "nunca" if v < 0.5 else f"{v:.1f} s".replace(".", ","), lambda v: f"{v:.1f}")
        self.campo_switch(c, "Ilustrações por IA", ("ilustracao", "ativar"), "desenhos grátis (Pollinations)")
        self.campo_entrada(c, "Chave do Pollinations", ("ilustracao", "pollinations_chave"),
                           "opcional (desenhos mais rápidos)", segredo=True)
        self._fim(c)

        # --- legendas
        c = self._secao("Legendas e título")
        self.campo_opcoes(c, "Estilo da legenda", ("estilo", "estilo_legenda"),
                          {"Caixa": "caixa", "Destaque": "destaque", "Surgindo": "surgindo", "Simples": "simples"})
        nomes = {n.capitalize(): n for n in F.CORES_DESTAQUE}
        self.campo_opcoes(c, "Cor da palavra falada", ("estilo", "cor_destaque"), nomes, segmentado=False)
        self.campo_opcoes(c, "Cor das palavras-chave", ("estilo", "cor_enfase"), nomes, segmentado=False)
        self.campo_switch(c, "Números em destaque", ("estilo", "enfase_numeros"))
        self.campo_opcoes(c, "Palavras por vez", ("estilo", "palavras_por_legenda"),
                          {"1": "1", "2": "2", "3": "3", "4": "4"})
        self.campo_slider(c, "Tamanho da legenda", ("estilo", "tamanho_legenda"), 56, 120, 64,
                          lambda v: f"{int(v)}", lambda v: str(int(round(v))))
        self.campo_slider(c, "Altura na tela", ("estilo", "posicao_legenda"), 30, 80, 50,
                          lambda v: f"{int(v)}%", lambda v: str(int(round(v))))
        self.campo_switch(c, "Tudo em MAIÚSCULAS", ("estilo", "maiusculas"))
        self.campo_opcoes(c, "Título no topo", ("estilo", "titulo_na_tela"), TITULO_OPCOES, segmentado=False)
        self.campo_slider(c, "Tamanho do título", ("estilo", "tamanho_titulo"), 40, 90, 50,
                          lambda v: f"{int(v)}", lambda v: str(int(round(v))))
        self.campo_switch(c, "Barra de progresso", ("estilo", "barra_progresso"), "linha que enche no topo")
        fontes = {"Automática (Arial Black)": "auto"}
        for f_ in sorted(list(F.P_FONTES.glob("*.ttf")) + list(F.P_FONTES.glob("*.otf"))):
            fontes[f_.stem] = f_.name
        self.campo_opcoes(c, "Fonte", ("estilo", "fonte"), fontes, segmentado=False)
        linha = self._rotulo(c, "")
        botao(c, "Abrir pasta de fontes (.ttf)", lambda: F.abrir(F.P_FONTES), "fantasma", largura=230,
              altura=30).grid(row=linha, column=1, sticky="w")
        self._fim(c)

        # --- visual e edição
        c = self._secao("Visual e edição")
        self.campo_opcoes(c, "Troca de cena", ("estilo", "transicao"),
                          {"Mista (varia)": "mista", "Escurecer": "escurecer", "Zoom": "zoom", "Glitch": "glitch",
                           "Flash": "flash", "Corte seco": "corte"}, segmentado=False)
        self.campo_switch(c, "Câmera na mão", ("imagens", "camera_na_mao"), "balanço leve nas fotos")
        self.campo_switch(c, "Zoom lento nas fotos", ("imagens", "movimento"))
        self.campo_slider(c, "Força do zoom", ("imagens", "intensidade_zoom"), 0.04, 0.25, 21,
                          lambda v: f"{v * 100:.0f}%", lambda v: f"{v:.2f}")
        self.campo_switch(c, "Visual de arquivo", ("imagens", "visual_arquivo"), "fotos antigas cor de filme")
        self.campo_switch(c, "Filtro escuro", ("estilo", "filtro_escuro"))
        self.campo_switch(c, "Vinheta (bordas escuras)", ("estilo", "vinheta"))
        self.campo_slider(c, "Granulado de filme", ("estilo", "grao"), 0, 20, 20,
                          lambda v: "sem" if int(v) == 0 else f"{int(v)}", lambda v: str(int(round(v))))
        self.campo_opcoes(c, "Fotos", ("imagens", "modo_imagem"),
                          {"Automático": "auto", "Tela cheia": "cobrir", "Inteira + fundo borrado": "desfocar"},
                          segmentado=False)
        self.campo_opcoes(c, "Vídeos deitados", ("imagens", "modo_video"),
                          {"Tela cheia": "cobrir", "Inteiro + fundo borrado": "desfocar"}, segmentado=False)
        self._fim(c)

        # --- áudio
        c = self._secao("Áudio")
        self.campo_slider(c, "Volume da música", ("audio", "volume_musica"), 0, 0.5, 50,
                          lambda v: "desligada" if v < 0.005 else f"{v * 100:.0f}%", lambda v: f"{v:.2f}")
        self.campo_switch(c, "Abaixar a música na fala", ("audio", "abaixar_musica"), "sobe sozinha nas pausas")
        self.campo_slider(c, "Volume do whoosh", ("audio", "volume_efeito"), 0, 1, 20,
                          lambda v: "desligado" if v < 0.005 else f"{v * 100:.0f}%", lambda v: f"{v:.2f}")
        self.campo_slider(c, "Efeitos das animações", ("audio", "volume_efeitos_extras"), 0, 1, 20,
                          lambda v: "desligados" if v < 0.005 else f"{v * 100:.0f}%", lambda v: f"{v:.2f}")
        self.campo_switch(c, "Impacto no início", ("audio", "impacto_inicio"), "um \"boom\" grave no gancho")
        self.campo_switch(c, "Volume padrão das redes", ("audio", "normalizar"))
        self.campo_slider(c, "Pausa entre cenas", ("narracao", "pausa_entre_cenas"), 0, 1, 20,
                          lambda v: f"{v:.2f} s".replace(".", ","), lambda v: f"{v:.2f}")
        self.campo_slider(c, "Tempo no final", ("narracao", "cauda_final"), 0, 3, 30,
                          lambda v: f"{v:.1f} s".replace(".", ","), lambda v: f"{v:.1f}")
        self._fim(c)

        # --- vídeos prontos e descrição
        c = self._secao("Vídeos prontos e descrição",
                        "Assim que cada vídeo fica pronto, a Fábrica escreve o nome_descricao.txt com o texto do "
                        "TikTok, do Instagram e do YouTube (título + descrição), no padrão dos seus modelos.")
        linha = self._rotulo(c, "Pasta dos vídeos")
        self.lbl_pasta = ctk.CTkLabel(c, text="", font=fonte(12), text_color=COR["texto"], anchor="w",
                                      wraplength=300, justify="left")
        self.lbl_pasta.grid(row=linha, column=1, columnspan=2, sticky="w", pady=6)
        linha = self._rotulo(c, "")
        bp = ctk.CTkFrame(c, fg_color="transparent")
        bp.grid(row=linha, column=1, columnspan=2, sticky="w")
        botao(bp, "Escolher pasta…", self.app.escolher_pasta_saida, "normal", largura=140, altura=30).pack(
            side="left")
        botao(bp, "Voltar ao padrão", lambda: self.app.definir_pasta_saida(None), "texto", largura=130,
              altura=30).pack(side="left", padx=6)
        self.campo_switch(c, "Descrição com IA", ("post", "descricao_com_ia"), "quando o roteiro não trouxer")
        linha = self._rotulo(c, "Modelos da descrição")
        botao(c, "Editar modelos (TikTok, Insta, YT)", self.editar_modelos, "fantasma", largura=260,
              altura=30).grid(row=linha, column=1, columnspan=2, sticky="w")
        self.campo_slider(c, "Qualidade", ("video", "qualidade"), 18, 26, 8,
                          lambda v: {18: "18 · máxima", 20: "20 · padrão", 26: "26 · leve"}.get(int(round(v)),
                                                                                             str(int(round(v)))),
                          lambda v: str(int(round(v))))
        self.campo_switch(c, "Apagar temporários", ("video", "limpar_temporarios"))
        self._fim(c)

        c = self._secao("Atalho")
        linha = self._rotulo(c, "Área de Trabalho")
        botao(c, "Criar atalho \"Fábrica Dark\"", self.criar_atalho, "normal", largura=240, altura=32).grid(
            row=linha, column=1, sticky="w")
        self._fim(c)

    def _mostrar_ia(self, prov: str) -> None:
        for nome, f in (("gemini", self.f_gemini), ("claude", self.f_claude), ("openai", self.f_openai)):
            if nome == prov:
                f.grid()
            else:
                f.grid_remove()
        if prov == "manual":
            self.f_ia_comum.grid_remove()
        else:
            self.f_ia_comum.grid()

    def editar_modelos(self) -> None:
        IA.carregar_modelos()                        # cria o arquivo com o padrão se ainda não existir
        F.abrir(IA.ARQ_MODELOS)
        self.app.dock.aviso("Modelos abertos no Bloco de Notas. Salve lá: valem a partir da próxima descrição.", "info")

    # ---------- ciclo
    def ao_mostrar(self) -> None:
        self._carregando = True
        cfg = self.app.cfg
        for (sec, ch), (_pegar, por) in self.campos.items():
            por(cfg.s(sec, ch, ""))
        self._carregando = False
        self.lbl_pasta.configure(text=str(F.P_PRONTOS) + ("  (padrão)" if F.P_PRONTOS == F.P_PRONTOS_PADRAO else ""))
        self.lbl_estado.configure(text="Tudo salvo no config.ini", text_color=COR["suave"])
        self._previa()

    def _opcoes_atuais(self) -> dict[str, Any]:
        v = {k: pegar() for k, (pegar, _p) in self.campos.items()}

        def num(sec: str, ch: str, padrao: float) -> float:
            try:
                return float(v.get((sec, ch), padrao))
            except ValueError:
                return padrao
        fonte_cfg = v.get(("estilo", "fonte"), "auto")
        cp = configparser.ConfigParser(interpolation=None)
        cp.read_dict({"estilo": {"fonte": fonte_cfg}})
        return {
            "cor_destaque": v.get(("estilo", "cor_destaque"), "amarelo"),
            "cor_enfase": v.get(("estilo", "cor_enfase"), "amarelo"),
            "estilo_legenda": v.get(("estilo", "estilo_legenda"), "caixa"),
            "palavras_por_legenda": int(num("estilo", "palavras_por_legenda", 3)),
            "tamanho_legenda": num("estilo", "tamanho_legenda", 84),
            "posicao_legenda": num("estilo", "posicao_legenda", 60),
            "maiusculas": v.get(("estilo", "maiusculas")) == "sim",
            "titulo": num("estilo", "titulo_na_tela", 3) > 0,
            "tamanho_titulo": num("estilo", "tamanho_titulo", 62),
            "barra_progresso": v.get(("estilo", "barra_progresso")) == "sim",
            "filtro_escuro": v.get(("estilo", "filtro_escuro")) == "sim",
            "vinheta": v.get(("estilo", "vinheta")) == "sim",
            "grao": num("estilo", "grao", 7),
            "fonte": F.achar_fonte(F.Cfg(cp)),
        }

    def _previa(self) -> None:
        self._job = None
        try:
            img = F.previa_estilo(self._opcoes_atuais())
        except Exception as e:  # noqa: BLE001
            self.app.dock.escrever(f"prévia: {e}", "fraco")
            return
        self._img_previa = ctk.CTkImage(light_image=img, dark_image=img, size=(270, 480))
        self.lbl_previa.configure(image=self._img_previa)

    def salvar(self) -> None:
        F.salvar_config({k: pegar() for k, (pegar, _p) in self.campos.items()})
        self.app.recarregar_cfg()
        self.lbl_estado.configure(text="✓  Ajustes salvos", text_color=COR["verde"])
        self.app.dock.aviso("Ajustes salvos. Valem a partir do próximo vídeo.", "ok")

    def testar_ia(self) -> None:
        self.salvar()
        cfg = self.app.cfg
        if IA.provedor(cfg) == "manual":
            self.lbl_teste_ia.configure(text="No modo manual não há o que testar.", text_color=COR["suave"])
            return
        self.btn_testar.configure(state="disabled")
        self.lbl_teste_ia.configure(text="testando…", text_color=COR["suave"])

        def tarefa() -> None:
            try:
                txt, cor = "✓ " + IA.testar(F.carregar_cfg()), COR["verde"]
            except Exception as e:  # noqa: BLE001
                txt, cor = f"✕ {e}", COR["vermelho"]

            def fim() -> None:
                self.btn_testar.configure(state="normal")
                self.lbl_teste_ia.configure(text=resumir(txt, 220), text_color=cor)
            self.app.na_ui(fim)
        threading.Thread(target=tarefa, daemon=True).start()

    def restaurar(self) -> None:
        if not messagebox.askyesno("Restaurar padrão", "Voltar todos os ajustes para o padrão?\n"
                                   "(as suas chaves, a IA escolhida e a voz são mantidas)"):
            return
        cfg = self.app.cfg
        manter = {(s, k): cfg.s(s, k) for s, k in (
            ("imagens", "pixabay_chave"), ("imagens", "pexels_chave"), ("narracao", "motor"), ("narracao", "voz"),
            ("narracao", "velocidade"), ("narracao", "tom"), ("narracao", "elevenlabs_chave"),
            ("narracao", "elevenlabs_voz_id"), ("narracao", "elevenlabs_modelo"), ("ia", "provedor"),
            ("ia", "gemini_chave"), ("ia", "gemini_modelo"), ("ia", "claude_chave"), ("ia", "claude_modelo"),
            ("ia", "openai_url"), ("ia", "openai_chave"), ("ia", "openai_modelo"),
            ("ilustracao", "pollinations_chave"), ("video", "pasta_saida"))}
        F.CONFIG_ARQ.write_text(F.CONFIG_PADRAO, encoding="utf-8")
        F.salvar_config(manter)
        self.app.recarregar_cfg()
        self.ao_mostrar()
        self.app.dock.aviso("Ajustes restaurados para o padrão.", "ok")

    def criar_atalho(self) -> None:
        if not F.IS_WIN:
            messagebox.showinfo("Fábrica Dark", "O atalho só funciona no Windows.")
            return
        exe = Path(sys.executable)
        pyw = exe.with_name("pythonw.exe") if exe.name.lower() == "python.exe" else exe
        ico = F.criar_icone()

        def q(s: str) -> str:
            return "'" + s.replace("'", "''") + "'"
        app_p = BASE / "fabrica_app.pyw"
        script = ("$d=[Environment]::GetFolderPath('Desktop');"
                  "$s=(New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path $d 'Fábrica Dark.lnk'));"
                  f"$s.TargetPath={q(str(pyw))};$s.Arguments={q(chr(34) + str(app_p) + chr(34))};"
                  f"$s.WorkingDirectory={q(str(BASE))};$s.IconLocation={q(str(ico))};"
                  "$s.Description='Fábrica Dark';$s.Save()")
        r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", script],
                           capture_output=True, text=True, **F.SP)
        if r.returncode == 0:
            self.app.dock.aviso("Atalho \"Fábrica Dark\" criado na Área de Trabalho.", "ok")
        else:
            self.app.dock.aviso(f"Não consegui criar o atalho: {(r.stderr or '').strip()[:160]}", "erro")


# ======================================================================
#  Janela principal
# ======================================================================
class App(ctk.CTk):
    def __init__(self, iniciais: list[Path]):
        super().__init__(fg_color=COR["fundo"])
        F.garantir_pastas()
        self.title("Fábrica Dark")
        self.geometry("1300x840")
        self.minsize(1120, 720)
        try:
            self.iconbitmap(str(F.criar_icone()))
        except Exception:
            pass
        self.cfg = F.carregar_cfg()
        self.fila: queue.Queue = queue.Queue()
        self.trabalhando = False
        self.ia_ocupada = False
        self.gerando: set[Path] = set()
        self.proximos: list[Path] = []
        self.erros: dict[str, str] = {}
        self.ffmpeg_ok: bool | None = None
        F.GANCHO_MSG = lambda texto, tipo="": self.fila.put(("msg", texto, tipo))
        F.GANCHO_PROGRESSO = lambda etapa, pct, texto: self.fila.put(("prog", etapa, pct, texto))

        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)
        self.lateral = Lateral(self)
        self.lateral.grid(row=0, column=0, rowspan=2, sticky="ns")
        self.area = ctk.CTkFrame(self, fg_color="transparent")
        self.area.grid(row=0, column=1, sticky="nsew", padx=22, pady=(20, 10))
        self.area.grid_columnconfigure(0, weight=1)
        self.area.grid_rowconfigure(0, weight=1)
        self.dock = Dock(self, self)
        self.dock.grid(row=1, column=1, sticky="ew", padx=22, pady=(0, 18))

        self.paginas: dict[str, Any] = {
            "ideias": PaginaIdeias(self.area, self),
            "roteiros": PaginaRoteiros(self.area, self),
            "prontos": PaginaProntos(self.area, self),
            "voz": PaginaVoz(self.area, self),
            "ajustes": PaginaAjustes(self.area, self),
        }
        self.pagina_atual = ""
        self.lateral.atualizar_status()
        self.mostrar("ideias")
        self.atualizar_contadores()
        self.protocol("WM_DELETE_WINDOW", self._fechar)
        self.after(60, self._ler_fila)
        threading.Thread(target=self._verificacoes_iniciais, args=(iniciais,), daemon=True).start()

    # ---------- infraestrutura
    def na_ui(self, funcao: Callable[[], Any]) -> None:
        """Agenda uma função para rodar na thread da janela (Tk não aceita mexer de outra thread)."""
        self.fila.put(("func", funcao))

    def _ler_fila(self) -> None:
        try:
            for _ in range(300):
                item = self.fila.get_nowait()
                if item[0] == "msg":
                    self.dock.escrever(item[1], item[2])
                elif item[0] == "prog":
                    self.dock.progresso(item[1], item[2], item[3])
                elif item[0] == "func":
                    try:
                        item[1]()
                    except Exception:
                        self._registrar_erro(traceback.format_exc())
        except queue.Empty:
            pass
        self.after(60, self._ler_fila)

    def report_callback_exception(self, *args: Any) -> None:  # erros dentro de botões
        self._registrar_erro("".join(traceback.format_exception(*args)))

    def _registrar_erro(self, texto: str) -> None:
        try:
            with open(F.P_CACHE / "erros.log", "a", encoding="utf-8") as f:
                f.write(f"\n==== {time.strftime('%Y-%m-%d %H:%M:%S')} (interface)\n{texto}")
        except Exception:
            pass
        self.dock.aviso("Ops, deu um erro na interface (detalhes em _cache\\erros.log).", "erro")
        self.dock.escrever(texto.strip().splitlines()[-1] if texto.strip() else "erro", "erro")

    def mostrar(self, nome: str) -> None:
        if self.pagina_atual == "roteiros" and nome != "roteiros":
            pag = self.paginas["roteiros"]
            if isinstance(pag, PaginaRoteiros):
                pag.salvar_se_preciso()
        for n, pg in self.paginas.items():
            if n != nome:
                pg.grid_remove()
        pg = self.paginas[nome]
        pg.grid(row=0, column=0, sticky="nsew")
        self.pagina_atual = nome
        self.lateral.marcar(nome)
        pg.ao_mostrar()

    def abrir_roteiro(self, p: Path) -> None:
        self.mostrar("roteiros")
        pag = self.paginas["roteiros"]
        if isinstance(pag, PaginaRoteiros):
            pag.atualizar_lista(selecionar=p)

    def status_de(self, p: Path) -> str:
        if p in self.gerando:
            return "gerando"
        if p.name in self.erros and F.status_roteiro(p) != "pronto":
            return "erro"
        return F.status_roteiro(p)

    def recarregar_cfg(self) -> None:
        self.cfg = F.carregar_cfg()
        self.lateral.atualizar_status()

    def atualizar_contadores(self) -> None:
        try:
            dados = IA.carregar_temas()
            postados = F.ler_postados()
            sem_rot = sum(1 for t in dados["temas"] if IA.status_tema(t, postados) == "ideia")
            pend = len(F.pendentes())
            videos = F.videos_prontos()
            nao_post = sum(1 for v in videos if not F.esta_postado(v.name, postados))
        except Exception:  # noqa: BLE001
            return
        self.lateral.itens["ideias"].contar(sem_rot)
        self.lateral.itens["roteiros"].contar(pend, COR["azul"] if pend else "")
        self.lateral.itens["prontos"].contar(nao_post, COR["verde"] if nao_post else "")

    def _atualizar_paginas(self) -> None:
        pag = self.paginas.get(self.pagina_atual)
        if self.pagina_atual in ("ideias", "roteiros", "prontos") and pag is not None:
            pag.ao_mostrar()
        self.atualizar_contadores()

    # ---------- pasta dos vídeos prontos
    def escolher_pasta_saida(self) -> None:
        inicial = F.P_PRONTOS if F.P_PRONTOS.exists() else Path.home()
        nova = filedialog.askdirectory(parent=self, title="Onde salvar os vídeos prontos?", initialdir=str(inicial),
                                       mustexist=False)
        if nova:
            self.definir_pasta_saida(Path(nova))

    def definir_pasta_saida(self, nova: Path | None) -> None:
        """nova=None volta para a pasta "prontos" da Fábrica."""
        if self.trabalhando:
            self.dock.aviso("Espere a produção terminar para trocar a pasta dos vídeos.", "aviso")
            return
        antiga = F.P_PRONTOS
        alvo = F.P_PRONTOS_PADRAO if nova is None else nova
        try:
            mesmo = alvo.resolve() == antiga.resolve()
        except OSError:
            mesmo = False
        if mesmo:
            self.dock.aviso(f"Os vídeos já vão para: {alvo}", "info")
            return
        try:
            alvo.mkdir(parents=True, exist_ok=True)
        except OSError as e:
            self.dock.aviso(f"Não consegui usar essa pasta: {e}", "erro")
            return
        valor = "" if alvo == F.P_PRONTOS_PADRAO else str(alvo)
        F.salvar_config({("video", "pasta_saida"): valor})
        self.recarregar_cfg()
        n = F.contar_prontos(antiga)
        if n and messagebox.askyesno(
                "Levar os vídeos que já existem?",
                f"Levar os {n} vídeo(s) que já estão em\n{antiga}\npara a pasta nova?\n\n"
                "(capa, descrição e créditos vão junto. Se não levar, a Fábrica vai achar que esses "
                "roteiros ainda não viraram vídeo.)"):
            movidos, pulados = F.mover_prontos(antiga, alvo)
            extra = f" ({pulados} arquivo(s) já existiam lá e ficaram onde estavam)" if pulados else ""
            self.dock.aviso(f"{movidos} vídeo(s) levado(s) para a pasta nova{extra}.", "ok")
        self.dock.aviso(f"Os próximos vídeos vão para: {alvo}", "ok")
        self._atualizar_paginas()
        pag = self.paginas.get("ajustes")
        if isinstance(pag, PaginaAjustes) and self.pagina_atual == "ajustes":
            pag.lbl_pasta.configure(text=str(F.P_PRONTOS) + ("  (padrão)" if F.P_PRONTOS == F.P_PRONTOS_PADRAO else ""))

    # ---------- IA em segundo plano
    def tarefa_ia(self, rotulo: str, trabalho: Callable[[Callable[[str], None]], Any],
                  ao_fim: Callable[[Any, str | None], None]) -> None:
        if self.ia_ocupada:
            self.dock.aviso("A IA já está trabalhando. Espere terminar.", "aviso")
            return
        self.ia_ocupada = True
        self.dock.ia_iniciar(rotulo)
        pag = self.paginas.get("ideias")
        if isinstance(pag, PaginaIdeias):
            pag._atualizar_barra()

        def avisar(texto: str) -> None:
            self.na_ui(lambda: self.dock.ia_passo(texto))

        def rodar() -> None:
            res: Any = None
            erro: str | None = None
            try:
                res = trabalho(avisar)
            except (IA.ErroIA, F.ErroUsuario) as e:
                erro = str(e)
            except Exception as e:  # noqa: BLE001
                erro = f"erro inesperado ({e}) — detalhes em _cache\\erros.log"
                try:
                    with open(F.P_CACHE / "erros.log", "a", encoding="utf-8") as f:
                        f.write(f"\n==== {time.strftime('%Y-%m-%d %H:%M:%S')} (IA)\n{traceback.format_exc()}")
                except Exception:
                    pass

            def fim() -> None:
                self.ia_ocupada = False
                self.dock.ia_terminar()
                try:
                    ao_fim(res, erro)
                finally:
                    p = self.paginas.get("ideias")
                    if isinstance(p, PaginaIdeias):
                        p._atualizar_barra()
                    self.atualizar_contadores()
            self.na_ui(fim)
        threading.Thread(target=rodar, daemon=True).start()

    # ---------- início
    def _verificacoes_iniciais(self, iniciais: list[Path]) -> None:
        try:
            F.garantir_dependencias()        # atualiza o edge-tts de 3 em 3 dias, em silêncio
        except Exception as e:  # noqa: BLE001
            self.fila.put(("msg", f"não consegui verificar atualizações: {e}", "fraco"))
        ok = F.usar_ffmpeg_encontrado()      # só depois libera o Gerar
        self.na_ui(lambda: self._definir_ffmpeg(ok, avisar=not ok))
        if iniciais:
            self.na_ui(lambda: self.gerar(iniciais))

    def _definir_ffmpeg(self, ok: bool, avisar: bool = False) -> None:
        self.ffmpeg_ok = ok
        self.lateral.atualizar_status()
        if ok:
            self.dock.escrever(f"FFmpeg: {F.FFMPEG}", "fraco")
        elif avisar:
            self.dock.aviso("Falta o FFmpeg (o motor que monta os vídeos). Clique em \"Instalar FFmpeg\" na "
                            "barra lateral.", "aviso")

    def instalar_ffmpeg(self) -> None:
        if self.ffmpeg_ok:
            self.dock.aviso(f"FFmpeg já está instalado: {F.FFMPEG}", "ok")
            return
        if not messagebox.askyesno("Instalar FFmpeg", "Instalar o FFmpeg agora pelo winget?\n"
                                   "Leva 1 ou 2 minutos e só precisa ser feito uma vez."):
            return
        self.dock.aviso("Instalando o FFmpeg… (pode levar uns minutos)", "info")
        self.dock.barra.configure(mode="indeterminate")
        self.dock.barra.start()

        def tarefa() -> None:
            try:
                ok = F.instalar_ffmpeg()
                erro = ""
            except Exception as e:  # noqa: BLE001
                ok, erro = False, str(e)

            def fim() -> None:
                self.dock.barra.stop()
                self.dock.barra.configure(mode="determinate")
                self.dock.barra.set(1 if ok else 0)
                self._definir_ffmpeg(ok)
                if ok:
                    self.dock.aviso("FFmpeg instalado! Já dá para gerar vídeos.", "ok")
                else:
                    self.dock.aviso(f"Não deu para instalar o FFmpeg. {erro} Veja o LEIA-ME (instalação manual).",
                                    "erro")
            self.na_ui(fim)
        threading.Thread(target=tarefa, daemon=True).start()

    # ---------- produção
    def gerar(self, lista: list[Path]) -> None:
        lista = [p for p in lista if p.exists()]
        if self.trabalhando:
            novos = [p for p in lista if p not in self.gerando and p not in self.proximos]
            self.proximos += novos
            if novos:
                self.dock.aviso(f"{len(novos)} vídeo(s) na fila: começam quando a produção atual terminar.", "info")
            return
        if not self.ffmpeg_ok:
            if self.ffmpeg_ok is None:
                self.dock.aviso("Ainda verificando o FFmpeg… tente de novo em instantes.", "aviso")
            else:
                self.instalar_ffmpeg()
            return
        if not lista:
            self.dock.aviso("Nada para gerar: todos os roteiros já estão prontos.", "aviso")
            return
        self.trabalhando = True
        self.gerando = set(lista)
        F.CANCELAR.clear()
        self.dock.iniciar(len(lista))
        if not (self.cfg.s("imagens", "pixabay_chave") or self.cfg.s("imagens", "pexels_chave")):
            self.dock.escrever("Sem chave do Pixabay: fundos só com fotos (Openverse + Wikimedia).", "fraco")
        self._atualizar_paginas()
        threading.Thread(target=self._trabalho, args=(lista,), daemon=True).start()

    def _trabalho(self, lista: list[Path]) -> None:
        cfg = F.carregar_cfg()
        ok = falhas = 0
        cancelado = False
        for i, p in enumerate(lista, 1):
            self.na_ui(lambda p=p, i=i: self.dock.video(p, i))
            try:
                F.produzir(p, cfg)
                ok += 1
                self.erros.pop(p.name, None)
            except F.Cancelado:
                cancelado = True
                break
            except (F.ErroUsuario, F.ErroFFmpeg) as e:
                falhas += 1
                self.erros[p.name] = str(e)
                self.fila.put(("msg", f"✕ {p.name}: {e}", "erro"))
            except Exception as e:  # noqa: BLE001
                falhas += 1
                self.erros[p.name] = str(e)
                try:
                    with open(F.P_CACHE / "erros.log", "a", encoding="utf-8") as f:
                        f.write(f"\n==== {time.strftime('%Y-%m-%d %H:%M:%S')} {p.name}\n{traceback.format_exc()}")
                except Exception:
                    pass
                self.fila.put(("msg", f"✕ {p.name}: erro inesperado ({e}) — detalhes em _cache\\erros.log", "erro"))
            finally:
                self.gerando.discard(p)
                self.na_ui(self._atualizar_paginas)
        try:
            F.gerar_painel()
        except Exception:
            pass
        self.na_ui(lambda: self._fim_lote(ok, falhas, cancelado))

    def _fim_lote(self, ok: int, falhas: int, cancelado: bool) -> None:
        self.trabalhando = False
        self.gerando = set()
        F.CANCELAR.clear()
        if cancelado:
            self.proximos = []
            self.dock.terminar(f"Produção cancelada. {ok} vídeo(s) ficaram prontos antes.", "aviso")
        elif falhas:
            self.dock.terminar(f"{ok} vídeo(s) pronto(s), {falhas} com erro — abra o Log para ver o motivo.", "erro")
            if not self.dock._log_visivel:
                self.dock.alternar_log()
        else:
            self.dock.terminar(f"✓ {ok} vídeo(s) pronto(s)! Veja em Vídeos prontos.", "ok")
            self.bell()
        self._atualizar_paginas()
        if self.proximos and not cancelado:
            seguintes, self.proximos = self.proximos, []
            self.after(400, lambda: self.gerar(seguintes))

    def _fechar(self) -> None:
        if self.trabalhando:
            if not messagebox.askyesno("Fechar", "Tem um vídeo sendo gerado. Cancelar e fechar?"):
                return
            F.cancelar()
        elif self.ia_ocupada:
            if not messagebox.askyesno("Fechar", "A IA ainda está escrevendo. Fechar mesmo assim?"):
                return
        pag = self.paginas.get("roteiros")
        if isinstance(pag, PaginaRoteiros):
            pag.salvar_se_preciso()
        self.destroy()


def main() -> None:
    if F.IS_WIN:
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("LimaBat.FabricaDark")  # type: ignore[attr-defined]
        except Exception:
            pass
        if sys.version_info < (3, 14) and hasattr(asyncio, "WindowsSelectorEventLoopPolicy"):
            try:
                asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())  # type: ignore[attr-defined]
            except Exception:
                pass
    ctk.set_appearance_mode("dark")
    ctk.set_default_color_theme("dark-blue")
    iniciais = [Path(a) for a in sys.argv[1:] if a.lower().endswith(".txt") and Path(a).exists()]
    App(iniciais).mainloop()


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception:
        _erro_fatal("A Fábrica Dark fechou por um erro:\n\n" + traceback.format_exc())
