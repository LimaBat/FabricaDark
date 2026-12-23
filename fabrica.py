#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
==================================================================
  FÁBRICA DARK  —  roteiro .txt  ➜  vídeo vertical pronto
  TikTok · Instagram Reels · YouTube Shorts
==================================================================
  1. Escreva (ou peça para uma IA escrever) roteiros na pasta "roteiros".
  2. Rode o Fabrica.bat.
  3. Pegue os vídeos prontos (com capa e legenda do post) na pasta "prontos".

  Veja o LEIA-ME.txt para o formato do roteiro e as configurações.
"""

from __future__ import annotations

import asyncio
import base64
import configparser
import difflib
import errno
import hashlib
import html
import importlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import traceback
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import wave
from dataclasses import dataclass, field, replace
from typing import Any
from pathlib import Path

VERSAO = "3.10"  # 3.10: narração gravada pela tela (texto para o ElevenLabs + enviar o áudio), pastas por tipo de vídeo, PDF com título e descrição, a grade segue o último vídeo do canal no YouTube (Minuto e Histórias às 6h e 18h)
#                    verdade (o cenário cresce junto), a coisa na mão fica pelo ponto de segurar (a bandeira pelo
#                    mastro), a árvore e o sol pela janela, a sala de aula completa, o mapa do lugar citado e o tom de
#                    ficção no começo do pedido; no laboratório, nada um em cima do outro (a dor no órgão).
#                  3.9: Histórias de fantasia (11 lugares surreais, tom de ficção), sempre em ação (detalhe das
#                    mãos, pés e olhos, entra e sai andando, íris, efeitos), todos os tipos de onda e, no "E se", nada
#                    surgindo por cima (multidão em fila no chão, sem repetir o que o cenário já tem).
#                    3.8.4: no laboratório, os nomes dos desenhos ficam acima do "FULANO ESTÁ DIZENDO" (o zoom da câmera
#                    não os leva mais para a legenda) e a linha de baixo da grade põe o nome em cima do desenho.
#                    3.8.3: nas Histórias, o que a cena explica vai num balão de quem fala ou pensa (nada solto ou um em
#                    cima do outro), o copo tem desenho e o som sai dele; no laboratório, os nomes dos desenhos não se
#                    cobrem mais e a cena sem fala no fim do roteiro sai.
#                    3.8.2: nas Histórias a câmera fica parada (o cenário e os personagens não se mexem um em relação ao
#                    outro; o close também parado). 3.8.1: o que a pessoa segura fica na frente dela (com a mão por cima), movimentos mais suaves e
#                    "da" (de + a) não é mais lido como "dá". 3.8: encaixe lógico das coisas (o fogo embaixo da panela, a lanterna na mão), transição suave entre as falas e
#                  os objetos das Histórias no lugar certo (na mão, na parede, na mesa, em cima da cabeça, sem repetir o cenário)
if __name__ == "__main__":          # quem fizer "import fabrica" (IA, animações) recebe ESTE módulo, não uma cópia
    sys.modules.setdefault("fabrica", sys.modules[__name__])

# 3.4 (itens 6 e 12): o mesmo código roda pelo Fabrica.bat (como sempre), como um arquivo só (FabricaDark.exe) e no
# celular. RAIZ = onde ficam o código e os arquivos que vêm com o programa (no .exe, a pasta temporária de onde ele se
# abre; no celular, a pasta do app) — só leitura. BASE = a pasta dos SEUS dados (config.ini, roteiros, prontos,
# _cache…): a do Fabrica.bat, a do FabricaDark.exe ou a FabricaDark do celular. Pelo Fabrica.bat as duas são a mesma.
CONGELADO = bool(getattr(sys, "frozen", False))
ANDROID = sys.platform == "android" or bool(os.environ.get("FABRICA_ANDROID"))
RAIZ = Path(os.environ.get("FABRICA_RAIZ") or getattr(sys, "_MEIPASS", "") or Path(__file__).resolve().parent)
BASE = Path(os.environ.get("FABRICA_DADOS") or (Path(sys.executable).resolve().parent if CONGELADO else RAIZ))
P_ROTEIROS = BASE / "roteiros"
P_MIDIAS = BASE / "midias"
P_MUSICAS = BASE / "musicas"
P_EFEITOS = BASE / "efeitos"
P_FONTES = BASE / "fontes"
P_PRONTOS_PADRAO = BASE / "prontos"
P_PRONTOS = P_PRONTOS_PADRAO          # muda se o usuário escolher outra pasta (Ajustes / Vídeos prontos)
# 3.10: pastas escolhidas para cada tipo de vídeo e cada tipo de arquivo ([pastas] historias_videos = D:\...).
# (modo, "videos" | "thumbs" | "textos") -> pasta. O que não foi escolhido fica em prontos/<modo>/<tipo>.
PASTAS_TIPO: dict = {}
P_CACHE = BASE / "_cache"
P_AMOSTRAS = BASE / "amostras_de_voz"
CONFIG_ARQ = BASE / "config.ini"

W, H = 1080, 1920          # vídeo vertical 9:16
SUPER = 2                  # fotos preparadas em 2x para o zoom ficar suave
TAXA = 44100               # taxa de amostragem do áudio

EXT_IMG = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}
EXT_VID = {".mp4", ".mov", ".webm", ".mkv", ".m4v", ".avi"}
EXT_AUD = {".mp3", ".wav", ".m4a", ".ogg", ".flac", ".aac", ".opus", ".wma"}

UA = "FabricaDark/1.0 (ferramenta pessoal de criacao de videos; Python-urllib)"
IS_WIN = os.name == "nt"

FFMPEG = "ffmpeg"
FFPROBE = "ffprobe"

CORES_DESTAQUE = {           # RGB
    "amarelo": (255, 214, 0), "vermelho": (235, 40, 40), "verde": (60, 220, 90),
    "ciano": (0, 220, 255), "laranja": (255, 140, 0), "rosa": (255, 80, 180),
    "branco": (255, 255, 255), "roxo": (170, 90, 255),
}
ACENTO = (229, 56, 59)        # vermelho da marca (animações, barra de progresso, série)
ANIMACOES = ("mapa", "numero", "linha", "jornal", "frase", "infografico")     # 3.3: + infográfico (item 40)
TIPOS_FORMATO = ("passo", "construir", "rodada")       # 3.3: as cenas próprias dos formatos (Sobrevivência...)
ACENTO_MODO = {"hipoteticos": (168, 85, 247), "ciencia": (168, 85, 247),   # 2.0: o palco dos bonecos é roxo
               "historias": (245, 158, 11)}                                # 3.3: as histórias, âmbar (tom quente)
SEQ_MISTA = ["chicote", "zoom", "escurecer", "luz", "glitch", "chicote", "flash", "zoom", "luz", "escurecer"]
TRANSICOES = ("mista", "chicote", "zoom", "escurecer", "luz", "flash", "glitch", "corte")
ESTILO_ILUSTRACAO = ("dark cinematic illustration, dramatic low-key lighting, muted colors, "
                     "film grain, highly detailed")


class ErroUsuario(Exception):
    """Erro com mensagem amigável (sem traceback). 2.2: `detalhes` guarda o lado técnico (vai para o erros.log)."""

    def __init__(self, msg: str = "", detalhes: str = ""):
        super().__init__(msg)
        self.detalhes = detalhes


class ErroFFmpeg(Exception):
    """3.4: `codigo` = o código de saída do FFmpeg; `sem_motivo` = ele fechou sem escrever o motivo (caiu)."""

    def __init__(self, msg: str = "", codigo: int = 0, sem_motivo: bool = False):
        super().__init__(msg)
        self.codigo = codigo
        self.sem_motivo = sem_motivo


class Cancelado(Exception):
    """O usuário clicou em Cancelar na interface."""


# ---- ganchos usados pela interface (fabrica_app.pyw); no modo texto ficam None
GANCHO_MSG = None          # função(texto, tipo)
GANCHO_PROGRESSO = None    # função(etapa, porcentagem|None, texto)  etapa: voz | midia | cenas | render
CANCELAR = threading.Event()
_PROC_ATUAL = None
# trabalhos "de bastidor" (prévia animada, thumbs) rodam numa thread marcada como quieta: não escrevem no
# registro nem na barra de produção e não são afetados pelo botão Cancelar da produção
_LOCAL = threading.local()


def quieto() -> bool:
    return bool(getattr(_LOCAL, "quieto", False))


class Quieto:
    """with Quieto(): ...  — tudo dentro roda em silêncio (sem mensagens nem barra de progresso)."""

    def __enter__(self):
        self.antes = quieto()
        _LOCAL.quieto = True
        return self

    def __exit__(self, *a):
        _LOCAL.quieto = self.antes
        return False
# no Windows, não abre uma janela preta a cada ffmpeg/pip chamado pela interface
SP: dict = {"creationflags": 0x08000000} if IS_WIN else {}


def cancelar() -> None:
    CANCELAR.set()
    proc = _PROC_ATUAL
    if proc is not None and proc.poll() is None:
        try:
            proc.terminate()
        except Exception:
            pass


def checar_cancelamento() -> None:
    # a fila de roteiros (fabrica_fila) tem o próprio botão de cancelar: o "Cancelar" da produção não a afeta
    if CANCELAR.is_set() and not quieto() and not getattr(_LOCAL, "fila", False):
        raise Cancelado("cancelado")
    if getattr(_LOCAL, "fila", False):
        teste = getattr(_LOCAL, "cancelar_fila", None)
        if teste is not None and teste():
            raise Cancelado("cancelado")


# ======================================================================
#  Console
# ======================================================================
def _cfg_console():
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(errors="replace")
        except Exception:
            pass
    if IS_WIN:
        os.system("")  # liga as cores ANSI no console do Windows


_COR = {"ok": "\033[92m", "aviso": "\033[93m", "erro": "\033[91m", "info": "\033[96m",
        "neg": "\033[1m", "fraco": "\033[90m", "": ""}


def msg(texto: str, tipo: str = "") -> None:
    if quieto():
        return
    if GANCHO_MSG is not None:
        GANCHO_MSG(texto, tipo)
        return
    cor = _COR.get(tipo, "")
    print(f"{cor}{texto}\033[0m" if cor else texto, flush=True)


def barra(pct: int) -> str:
    cheio = max(0, min(20, pct // 5))
    return "█" * cheio + "░" * (20 - cheio)


def progresso(etapa: str, pct: float | None, texto: str, fim: bool = False) -> None:
    """Mostra o andamento: na interface vai para a barra; no modo texto, uma linha que se atualiza."""
    if quieto():
        return
    if GANCHO_PROGRESSO is not None:
        GANCHO_PROGRESSO(etapa, pct, texto)
        return
    b = f" {barra(int(pct))}" if (pct is not None and etapa in ("cenas", "render")) else ""
    print(f"\r   {texto}{b}      ", end="\n" if fim else "", flush=True)


def perguntar(texto: str) -> str:
    try:
        return input(texto)
    except EOFError:
        return ""


# ======================================================================
#  Configuração
# ======================================================================
CONFIG_PADRAO = r"""; formato 1.5
; =====================================================================
;  CONFIGURAÇÕES DA FÁBRICA DARK
;  Linhas que começam com ; são comentários. Salve o arquivo e rode de novo.
; =====================================================================

[narracao]
; motor = edge        -> vozes neurais da Microsoft, grátis e automático (padrão)
; motor = elevenlabs  -> voz mais realista (precisa de chave; plano pago p/ monetizar)
; Para usar a SUA voz (ou um áudio pronto do ElevenLabs/CapCut): salve o áudio
; com o MESMO nome do roteiro, ex.: roteiros\mappin.txt + roteiros\mappin.mp3
motor = edge

; Voz do edge (ouça as opções no menu "Ouvir vozes"):
;   pt-BR-AntonioNeural (masculina) | pt-BR-FranciscaNeural (feminina)
;   pt-BR-ThalitaMultilingualNeural (feminina)
voz = pt-BR-AntonioNeural
; velocidade: de -30% a +30%    |    tom: ex. -4Hz deixa a voz mais grave
velocidade = +6%
tom = -3Hz
; vozes favoritas (marque com a estrela na aba Voz), separadas por vírgula.
; As do ElevenLabs começam com eleven: (ex.: eleven:pNInz6obpgDQGcFmaJgB)
favoritas =
; sim = cada vídeo sai com uma voz sorteada entre as favoritas (passa por todas antes de repetir)
voz_aleatoria = nao

; ElevenLabs (opcional) - chave em elevenlabs.io > Developers > API Keys
; voz_id: abra a voz em "My Voices" e copie o Voice ID
elevenlabs_chave =
; 3.4 (item 10): chaves reserva do ElevenLabs (cole em Conexões). Quando os créditos de uma chave acabam (ou não dão
; para o próximo vídeo), a Fábrica passa sozinha para a próxima; no mês seguinte volta para a primeira
elevenlabs_chave_2 =
elevenlabs_chave_3 =
elevenlabs_chave_4 =
elevenlabs_chave_5 =
elevenlabs_voz_id =
elevenlabs_modelo = eleven_multilingual_v2

; pausa (segundos) entre uma cena e outra
pausa_entre_cenas = 0.20
; corta o silêncio que sobra no começo e no fim de cada fala (deixa o ritmo mais rápido)
cortar_silencios = sim
; 3.1: números longos arredondados e ditos de um jeito simples, na fala e na legenda (1.670 km/h -> quase 1.700
; km/h; 5.778 graus -> quase 6 mil graus; 149.600.000 km -> quase 150 milhões de km). Anos e datas ficam iguais.
numeros_simples = sim
; 3.3: a legenda mostra o número do jeito que a voz fala ("2000" vira "dois mil", "3x" vira "três vezes")
legenda_por_extenso = sim
; tempo que a última imagem fica na tela depois da última fala
cauda_final = 1.0
; modelo do Whisper p/ sincronizar legendas quando a narração é sua: tiny, base, small, medium
whisper_modelo = small

[imagens]
; Banco GRÁTIS de vídeos e fotos: Pixabay. Crie uma conta em pixabay.com, abra
; https://pixabay.com/api/docs/ (logado) e copie a sua chave, que aparece no item "key".
pixabay_chave =
; Pexels: a emissão de chaves novas está pausada. Só preencha se já tiver uma antiga.
pexels_chave =
; Sem nenhuma chave a Fábrica funciona igual, mas só com FOTOS (Openverse + Wikimedia).
; ordem de busca quando a cena não diz o tipo:
ordem_busca = pexels_video, pixabay_video, pexels_foto, pixabay_foto, openverse, wikimedia
; encaixe das fotos: auto (deitadas flutuam sobre o próprio fundo borrado; em pé ocupam a tela)
;   cobrir (sempre tela cheia, corta as laterais) | desfocar (sempre a foto inteira + fundo borrado)
modo_imagem = auto
; encaixe dos vídeos deitados (16:9): cobrir (tela cheia, corta as laterais) | desfocar
modo_video = cobrir
; a IA olha as fotos e vídeos achados e descarta os que não mostram o que a frase fala (precisa de chave
; do Gemini em Conexões; deixa a produção ~1 min mais lenta)
conferir_com_ia = sim
; zoom/pan lento nas fotos (efeito Ken Burns)
movimento = sim
intensidade_zoom = 0.12
; "câmera na mão": um balanço leve e contínuo nas fotos
camera_na_mao = sim
; cenas compridas trocam de imagem no meio (a cada X segundos). 0 = nunca troca
trocar_imagem_a_cada = 3
; zoom rápido com uma tremidinha na palavra-chave de cada cena (a palavra *entre asteriscos*)
soco_na_palavra_chave = sim
; fotos antigas (cenas "wiki:") ganham cor de filme velho / arquivo
visual_arquivo = sim
; 3.3: nos fatos, um corte a cada ~1,6 s, no ritmo das palavras (troca de enquadramento ou de imagem)
cortes_no_ritmo = sim
; 3.3: a 1ª cena enche a tela mesmo com foto deitada (o 1º quadro funciona como capa no feed)
primeira_cheia = sim
; 3.3: nos fatos, a cena "foto:" tenta antes um vídeo curto com os mesmos termos (só se ele combinar com a frase)
preferir_video = sim
; 3.3: cena de fatos sem foto boa vira um infográfico desenhado pela Fábrica (fundo escuro, desenho chapado,
; quebra-cabeça para causas, setas para processos, globo, nuvem de poeira). Desligado: a ilustração por IA
infografico_sem_foto = sim

[ilustracao]
; Cenas "> ilustracao: ..." pedem um desenho a uma IA de imagens (Pollinations, grátis).
; Sem chave é lento (1 desenho a cada ~16 s) e pode sair com uma marquinha. Se falhar,
; a cena usa uma foto comum. O vídeo continua marcado como IA no YouTube e no Instagram (veja [postagem]).
ativar = sim
pollinations_chave =
; quando nenhuma foto for encontrada, pede uma ilustração à IA (no máximo 2 por vídeo)
quando_faltar_foto = sim
; estilo acrescentado a todos os desenhos (em inglês funciona melhor)
estilo = dark cinematic illustration, dramatic low-key lighting, muted colors, film grain, highly detailed
; quem desenha: auto (Cloudflare se tiver a conta, senão Pollinations) | cloudflare | pollinations
;   | gemini (pago: ~US$ 0,03 por imagem, usa a chave do Gemini com faturamento ativo)
servico = auto
; Cloudflare Workers AI (grátis: ~170 desenhos por dia). Veja o passo a passo em Conexões.
cloudflare_conta =
cloudflare_chave =
; máximo de ilustrações por vídeo quando faltar foto (as cenas "ilustracao:" e "3d:" não contam)
maximo_por_video = 3
; escrever "ILUSTRAÇÃO FEITA POR IA" em cima dos desenhos, no vídeo (sim | nao)
aviso_na_tela = nao

[estilo]
; jeito da tela: tela_cheia (imagem na tela toda) | cartao (imagem num cartão de cantos redondos e a legenda
;   embaixo, no estilo dos vídeos de referência; mapa e jornal continuam em tela cheia)
;   | dividida (imagem em cima e um vídeo seu de fundo embaixo: coloque os vídeos em midias\tela_dividida)
layout = tela_cheia
; fundo do cartão: preto | grade (quadriculado escuro) | desfocado (a própria imagem borrada)
fundo_layout = preto
filtro_escuro = sim
vinheta = sim
; granulado de filme: 0 (sem) a 20 (muito)
grao = 7
; transição entre cenas: mista (varia) | chicote | zoom | escurecer | luz | flash | glitch | corte
transicao = mista
; fonte: auto (Archivo Black, que vem na pasta "fontes") | anton | poppins | arial black | impact
;   ou o nome de um .ttf/.otf que você puser na pasta "fontes"
fonte = auto
tamanho_legenda = 84
palavras_por_legenda = 3
; estilo da legenda: caixa (palavra falada dentro de uma caixa colorida)
;   destaque (palavra falada colorida) | surgindo (palavras surgem uma a uma) | simples
;   | previa (a frase aparece em cinza e cada palavra acende em branco quando é falada)
estilo_legenda = caixa
; a palavra-chave (*entre asteriscos*) aparece sozinha, grande, com uma pancada
palavra_chave_sozinha = sim
; animação das legendas (entrada com pulo, caixa deslizando). nao = legendas paradas
legenda_animada = sim
; 3.1: a legenda fica parada e sempre no mesmo lugar, embaixo, em todas as cenas: sem pulo, sem tremida e sem
; trocar de lugar entre o laboratório, a lousa e as cenas animadas (nao = como era antes)
legenda_fixa = sim
; a altura da legenda parada, em % da tela (72 = logo acima da descrição e dos botões do app; maior = mais embaixo)
altura_legenda_fixa = 72
; 3.1: palavra falada em destaque: a caixa (ou a cor) que acompanha a voz, palavra por palavra (nao = sem)
palavra_falada_destaque = sim
; 3.1: palavras-chave em destaque: a *palavra* do roteiro (e as palavras em MAIÚSCULAS) maior e colorida
; (nao = fica igual às outras)
palavras_chave_destaque = sim
; cor do texto da legenda: branco, amarelo, vermelho, verde, ciano, laranja, rosa, roxo
cor_legenda = branco
; contorno das letras: nenhum | fino | medio | grosso
contorno_legenda = medio
; sombra embaixo das letras (sim | nao)
sombra_legenda = sim
; fundo atrás da legenda: nenhum | caixa (uma caixa escura de cantos redondos atrás das palavras)
fundo_legenda = nenhum
; o nome de quem fala, acima da legenda (vídeos animados; ligar/desligar: [elenco] nome_na_cena)
; o texto: {nome} = o nome, {particula} = próton, elétron ou nêutron
texto_nome = {nome} está dizendo
; o tamanho, em % do tamanho da legenda
tamanho_nome = 50
; a cor: legenda (a mesma do texto da legenda) | personagem (a cor de quem fala) | branco, amarelo, ...
cor_nome = legenda
; a bolinha com o sinal (+ − 0) na frente do nome (sim | nao)
bolinha_nome = sim
; 3.2.1: o tamanho da bolinha, em % do tamanho das letras do nome (130 = um pouco maior que as letras)
tamanho_bolinha = 130
; contorno das letras do nome: nenhum | fino | medio | grosso
contorno_nome = nenhum
; sombra embaixo das letras do nome (sim | nao)
sombra_nome = sim
; fundo atrás do nome: nenhum | caixa (plaquinha escura) | borda (plaquinha com a borda na cor de quem fala)
fundo_nome = nenhum
; o espaço entre o nome e a legenda: pequeno | medio | grande
distancia_nome = medio
; cor da palavra falada (ou da caixa): amarelo, vermelho, verde, ciano, laranja, rosa, roxo, branco
cor_destaque = amarelo
; palavras importantes ficam nesta cor: números e palavras *entre asteriscos* ou em MAIÚSCULAS no roteiro
cor_enfase = amarelo
enfase_numeros = sim
maiusculas = sim
; altura da legenda na tela em % (0 = topo, 100 = rodapé), quando a legenda parada está desligada
posicao_legenda = 60
; segundos que o título aparece no topo (0 = não mostra, 999 = o vídeo todo). 3.3: o padrão é 0 (o vídeo começa
; direto no assunto, com as duas palavras fortes do gancho)
titulo_na_tela = 0
tamanho_titulo = 62
; barrinha de progresso no topo do vídeo (ajuda a pessoa a assistir até o fim)
barra_progresso = sim
; 3.3: o selo do Umbra (lua + nome do canal) pequeno no canto de cima, o vídeo todo (a marca do canal sem rosto)
selo_canal = sim

[roteiro]
; tamanho dos vídeos que a IA escreve (e a meta da estimativa no editor):
;   curto = 20 a 30 s (a faixa que mais viraliza em Shorts, Reels e TikTok)
;   medio = 35 a 45 s
;   longo = 65 a 80 s (o TikTok só paga, no programa Recompensas, vídeos com mais de 1 minuto)
tamanho = curto
; 3.3: "Aprovar roteiro antes de renderizar": cada roteiro novo espera a sua aprovação (aprovar, editar ou
; descartar) antes de virar vídeo. Clicar em "Gerar vídeo" com o roteiro aberto no editor também aprova.
; 3.4: desligado por padrão — a fila nunca para; a aprovação fica para antes de postar ([postagem])
aprovar_antes = nao
; 3.4 (item 14): as regras do gancho (1ª fala em até 12 palavras, assunto nas 2 primeiras, lacuna que fecha no fim)
regras_gancho = sim
; 3.4.2: título e começo diretos, sem gancho: nada de frase antes dos dois pontos no título ("Gelo PROIBIDO: e se a
; água nunca congelasse?" vira "E se a água nunca congelasse?"), nenhuma palavra em MAIÚSCULAS (só siglas) e a 1ª fala
; é o próprio título. Ligado, as regras do gancho acima ficam de fora (sim | nao)
direto = sim
; 3.6: como o vídeo começa. explicando = já começa explicando o tema, sem gancho: quem assiste vai percebendo do
; que se trata e a última fala recapitula com o tema do vídeo (o título aparece desenhado nessa hora). gancho = a
; pergunta do título logo na 1ª fala (como na 3.4.2). Não vale para as Histórias (explicando | gancho)
comeco = explicando
; 3.6: explicações com palavras simples: a IA troca os termos técnicos por palavras do dia a dia e as falas que
; ainda ficarem difíceis são reescritas (só elas) antes de gravar (sim | nao)
linguagem_simples = sim
; 3.3: nada de produção em massa: roteiro mais parecido que isto (em %) com um dos últimos 30 do mesmo canal é
; barrado (com IA automática, ela reescreve com outra história). 0 desliga a checagem
semelhanca_maxima = 60

[retencao]
; 3.3: o pedido no fim do vídeo, curto e falado, logo depois da revelação (antes da última frase):
;   palavra  = "Se você curtiu, comenta *mãe* aí embaixo!" (a palavra vem da história; sem uma boa, a Fábrica
;              sorteia uma curta, sem repetir as dos últimos 30 vídeos) — a palavra aparece grande na tela
;   seguir   = "Curtiu? Deixa o like e segue o Umbra pra mais fatos assim!" (com o botão de seguir e o coração)
;   alternar = um vídeo de cada | nao = sem pedido
; pedido_fim vale para o Umbra (fatos) e pedido_fim_animados para o Minuto Periódico (E se...? e Ciência)
pedido_fim = palavra
pedido_fim_animados = palavra
; as falas ({palavra} = a palavra do vídeo; {canal} = o nome falado do canal; *palavra* = a palavra-chave)
fala_comentar = Se você curtiu, comenta *{palavra}* aí embaixo!
fala_seguir = Curtiu? Deixa o like e segue o *{canal}* pra mais fatos assim!
; a caixa de comentário ou o botão de seguir na tela, junto com o pedido (nao = os fatos ficam sem pedido)
cta = sim
; texto do botão (curto)
cta_texto = SEGUIR
; o fim do vídeo emenda no começo (sem tela escura no final): mais gente assiste de novo
final_em_loop = sim
; 3.3: o último quadro repete a composição do primeiro (o vídeo recomeça sem a pessoa notar)
final_emendado = sim
; 3.3: o medidor confere cada vídeo pronto (ritmo, rosto, som e emenda) e mostra no registro e na revisão de 48 h
medidor = sim
; metas do medidor: mudanças na tela a cada 10 s, parte do tempo com rosto grande (animados) e queda máxima do som
meta_mudancas_fatos = 10
meta_mudancas_animados = 10
meta_rosto = 0.33
queda_max_db = 6

[abertura]
; 2.2: o começo dos vídeos de Curiosidades no estilo dos reels que prendem nos 3 primeiros segundos
; cortes rápidos com zoom no gancho, no ritmo das palavras (sim | nao)
cortes_rapidos = sim
; a palavra-chave do gancho (*entre asteriscos*) vira uma cartela animada na tela toda (sim | nao)
cartela = sim
; o desenho da palavra entra girando na cartela quando existir (dinheiro, foguete, lua...) (sim | nao)
desenho_na_cartela = sim
; um "whoosh" na entrada da cartela e um impacto quando a palavra bate (sim | nao)
som_da_cartela = sim

[audio]
; volume da música de fundo (0.0 a 1.0). Arquivos da pasta "musicas" (um é sorteado)
volume_musica = 0.20
; abaixa a música sozinho enquanto a voz fala e sobe nas pausas
abaixar_musica = sim
; volume do som de transição (efeitos\transicao.mp3). 0 = desliga
volume_efeito = 0.35
; volume dos efeitos das animações e letreiros (impacto, glitch, digitação). 0 = desliga
volume_efeitos_extras = 0.45
; um "impacto" grave logo no começo do vídeo (reforça o gancho)
impacto_inicio = sim
; deixa o volume final no padrão das redes (-14 LUFS)
normalizar = sim
; 3.3: nos intervalos entre as falas a música sobe um pouco (o som nunca "cai" no meio do vídeo); quanto sobe, em dB
musica_nas_pausas = sim
subida_nas_pausas = 4.5
; 3.3: a música começa no volume dela (pula o "fade in" do começo da faixa, que deixava o 1º segundo sem som)
pular_intro_musica = sim

[video]
fps = 30
; qualidade: 18 (melhor, arquivo maior) a 26 (pior, arquivo menor)
qualidade = 20
preset = veryfast
; 3.4: quanto do PC a produção usa: leve (o PC fica livre para outras coisas; o vídeo demora mais) |
;   equilibrado (padrão: sobra um pouco do PC) | maximo (o mais rápido; o PC pode ficar lento enquanto gera)
uso_do_pc = equilibrado
; apaga os arquivos temporários depois de cada vídeo
limpar_temporarios = sim
; pasta onde ficam os vídeos prontos (vazio = pasta "prontos" da Fábrica)
pasta_saida =

[post]
; Depois de cada vídeo a Fábrica escreve nome_descricao.txt com o texto pronto do TikTok, do
; Instagram e do YouTube (título + descrição), no padrão do arquivo MODELOS_DE_DESCRICAO.txt.
; descricao_com_ia = sim -> se o roteiro não trouxer GANCHO/EXPLICACAO/PERGUNTA no POST, a IA escreve
; (precisa de uma IA automática em [ia]; sem ela, a Fábrica monta a partir do próprio roteiro)
descricao_com_ia = sim
; 3.3: cada canal com o seu perfil, a sua marca (hashtag, sem o #), o nome falado e a frase do canal.
; Sem sufixo: o Umbra (fatos). Com _animados: o Minuto Periódico (o nome falado é o de [programa] nome).
perfil = umbra.fatos
marca = umbrafatos
nome_canal = Umbra
frase_canal = pra ver o que ficou na sombra
perfil_animados = minutoperiodico
marca_animados = minutoperiodico
frase_canal_animados = pra ver mais ciência, hipóteses e experimentos malucos
; a descrição repete o pedido do fim com a mesma palavra ("💬 Comenta MÃE aqui embaixo!")
repetir_pedido = sim
; o pacote de postagem: 3 títulos e 3 capas para testar, a legenda .srt, o comentário fixado e o vídeo relacionado
; 3.4: desligado — cada vídeo sai só com o vídeo, a descrição (textos\nome_descricao.txt) e UMA capa vertical
pacote = nao
; 3.4 (itens 3, 4 e 8): o que mais sai junto com cada vídeo (tudo desligado = só vídeo, descrição e 1 capa vertical)
;   capas_extras = capa2 e capa3 · thumb_youtube = a capa horizontal do YouTube (os Shorts não usam)
;   creditos = textos\nome_creditos.txt (os créditos das fotos) · cabecalho_descricao = o título e o modelo no topo
capas_extras = nao
thumb_youtube = nao
creditos = nao
cabecalho_descricao = nao
; 3.10: textos\nome_titulo.pdf = um PDF só com o título e a descrição do YouTube (sim | nao)
pdf_titulo = sim
; (antigo) usadas só quando não houver descrição
hashtags_padrao = #curiosidades #historia #misterio

[ia]
; Quem escreve as ideias e os roteiros na aba "Ideias":
;   manual -> o programa copia o pedido; você cola no Claude/ChatGPT/Gemini e cola a resposta de volta
;   gemini -> automático e grátis com uma chave do Google AI Studio (aistudio.google.com/apikey)
;   claude -> automático com uma chave da API da Anthropic (console.anthropic.com)
;   openai -> qualquer serviço compatível com a API da OpenAI (Groq, OpenRouter, um servidor seu...)
provedor = manual
gemini_chave =
; auto = escolhe sozinho o modelo "flash" mais novo disponível
gemini_modelo = auto
claude_chave =
claude_modelo = claude-sonnet-5-5
; endereço base, ex.: https://api.groq.com/openai/v1  ou  http://localhost:8000/v1
openai_url =
openai_chave =
openai_modelo =
; criatividade (temperatura): 0.2 (sóbrio) a 1.3 (ousado)
criatividade = 0.9
; procura o tema na Wikipédia e a IA escreve SÓ com os fatos de lá (grátis, sem chave)
usar_fontes = sim
; depois de escrever, a IA confere cada fato com a fonte e corrige o que não estiver lá
checar_fatos = sim
; 3.3: depois de escrever, pede à IA para explicar na mesma fala os termos difíceis que ficaram sem explicação
explicar_termos = sim

[referencias]
; aba "Mais vistos": canais de referência, separados por vírgula (Nome = @do_canal, o ID UC... ou o link)
canais = Você Sabia? = UCj0O6W8yDuLg3iraAXKgCrQ, Ciência Todo Dia = UCn9Erjy00mpnWeLnRqhsA1g, Fatos Desconhecidos = UCbAiIkPobUFy71zlmwVw3jw, Nerdologia = @nerdologia
; chave da API do YouTube (grátis: veja o passo a passo em Conexões > YouTube). Sem ela, a aba mostra só os
; 15 vídeos mais recentes de cada canal (com as views)
youtube_chave =

[modos]
; a parte da Fábrica que abre: fatos (Fatos e curiosidades) | hipoteticos (E se...?)
atual = fatos
; preset de edição de cada parte (o nome de um preset de Ajustes; vazio = o visual de Ajustes)
preset_fatos =
preset_hipoteticos = Bonecos (E se...?)
; 3.4.2: a Ciência e as Histórias têm o preset delas (antes usavam o do E se...?)
preset_ciencia = Bonecos (E se...?)
preset_historias = Bonecos (E se...?)
; música de cada parte: auto (sorteia: Curiosidades usa as da pasta musicas, E se...? as da pasta
;   musicas\animacao) | nenhuma | o nome do arquivo (ex.: animacao/curiosidade.mp3)
musica_fatos = auto
musica_hipoteticos = auto
; 3.4.2: a música da Ciência (auto = sorteia da pasta musicas\animacao)
musica_ciencia = auto
; 3.3: a música das Histórias animadas (auto = sorteia da pasta musicas\\historias)
musica_historias = auto

[bonecos]
; (até a versão 2.1) os dois bonecos antigos da parte E se...? (Tico e Nina). Desde a 2.2 os vídeos animados usam
; o elenco novo (veja [elenco], mais abaixo); estas opções ficam só para os roteiros muito antigos
nome_a = Tico
nome_b = Nina
; cores: laranja, azul, roxo, verde, rosa, amarelo, vermelho
cor_a = laranja
cor_b = azul
; a voz de cada um (as mesmas da aba Voz; eleven:ID para uma voz do ElevenLabs; vazio = a voz da narração)
voz_a = pt-BR-AntonioNeural
voz_b = pt-BR-FranciscaNeural
; o tom de cada um, em Hz (um pouco mais agudo deixa com cara de desenho animado)
tom_a = 14
tom_b = 4
; velocidade da conversa, em % (8 = 8% mais rápido que o normal)
velocidade = 8
; escrever a palavra-chave da fala numa etiqueta no quadro animado (sim | nao)
etiqueta = sim
; o estilo dos desenhos que aparecem no quadro em cima deles
estilo_quadro = colorful cartoon illustration, clean bold outlines, flat bright colors, simple background, educational explainer style

[elenco]
; 2.2: os personagens dos vídeos animados (parte E se...?), com a personalidade da carga de cada um:
;   P = Pedron (o próton, +, o otimista) | E = Elinton (o elétron, -, o pessimista) | N = Neytron (o nêutron, 0, o estoico)
; só dois aparecem em cada vídeo. A dupla: rodizio (P+E, depois E+N, depois N+P...) | PE | EN | NP (sempre a mesma)
dupla = rodizio
; a voz de cada um (as mesmas da aba Voz; eleven:ID para uma voz do ElevenLabs; vazio = a voz da narração)
voz_p = pt-BR-AntonioNeural
voz_e = pt-BR-AntonioNeural
voz_n = pt-BR-AntonioNeural
; o tom de cada um, em Hz (mais agudo = mais animado; mais grave = mais desanimado)
tom_p = 16
tom_e = -12
tom_n = 0
; a velocidade de cada um, em % (10 = 10% mais rápido)
velocidade_p = 10
velocidade_e = -2
velocidade_n = -10
; a palavra que está sendo falada fica na cor de quem fala (Pedron vermelho, Elinton azul, Neytron verde-água)
cor_por_personagem = sim
; o nome de quem está falando aparece logo acima da legenda ("NEYTRON ESTÁ DIZENDO"), em todas as cenas (sim | nao)
nome_na_cena = sim
; 3.0: só os dois apresentadores falam: a fala sem dono (o antigo narrador) vai para um deles e, quando é uma
; explicação, vira a lousa de perto (zoom na lousa, a explicação escrita a giz e a mão de quem fala apontando)
so_apresentadores = sim
; 3.0: os memes ("> meme:") viram uma reação no laboratório (sim = mostra os memes como antes)
memes = nao
; 3.1: a lousa de perto: o zoom entrando e saindo da lousa (nao = corte seco) e a mão de quem fala apontando
lousa_zoom = sim
lousa_mao = sim
; 3.2: o mapa no estilo do desenho: a câmera vai até o lugar (ou um globo gira até ele) e as coisas da fala aparecem
; desenhadas em cima do mapa, na hora em que são ditas (nao = o mapa escuro dos vídeos antigos)
mapa_desenho = sim
; o nome dos lugares no mapa (sim | nao)
mapa_nomes = sim
; 3.2: na conversa do laboratório, o que a fala cita aparece desenhado a giz na lousa do fundo (sim | nao)
desenhos_lab = sim
; 3.6: o nome de cada coisa (a palavra da fala: "gás", "lágrimas") numa plaquinha embaixo do desenho, nas
; cenas animadas na tela toda (sim | nao)
nomes_nos_desenhos = sim
; 3.7: as cenas viram animação: cada coisa entra do jeito dela (a pessoa e os bichos andando, o carro chegando, o
; pássaro voando, o objeto caindo e quicando, a árvore brotando do chão), fica no chão do lugar e se mexe parada
cenas_animadas = sim
; 3.7: as coisas fazem o que a fala diz umas com as outras: a cebola solta o gás, o gás sobe até o olho, o meteoro
; bate na Terra, o gelo vira água (nao = só as setas de antes) (sim | nao)
acoes_entre_coisas = sim
; 3.7: a "pessoa" das cenas (e o médico, a enfermeira, o cachorro, o gato) vira um personagem de verdade, com a cara
; e a pose da fala (sim | nao)
pessoas_desenhadas = sim
; 3.7: a cena que não diz o lugar continua no lugar da cena de antes (o fundo liso só quando o vídeo ainda não disse
; nenhum lugar) (sim | nao)
lugar_continuo = sim
; 3.8: as coisas se encaixam como na vida: o fogo embaixo da panela, o medidor e o vapor em cima dela, o ovo dentro da
; tigela, a lanterna na mão da pessoa, a dúvida em cima da cabeça (sim | nao)
encaixe_logico = sim
; 3.8: quando a fala seguinte continua no mesmo lugar, a montagem continua: o que fica desliza para o lugar novo, o
; que sai vai embora aos poucos e só o que é novo entra (nao = cada fala monta tudo de novo) (sim | nao)
transicao_suave = sim
; 3.2: o número que a fala diz aparece num selo amarelo nas cenas animadas e no mapa (sim | nao)
selo_numero = sim
; 3.2: a cena animada ganha as coisas que a fala cita e que a cena esqueceu (até 4 desenhos) (sim | nao)
cena_completa = sim
; o título aparece no começo do vídeo, no estilo do desenho, com os apresentadores embaixo (sim | nao)
; (só quando a lousa da abertura, em [programa], está desligada)
titulo_no_comeco = sim
; 3.3: o vídeo abre num close de quem diz o gancho, já reagindo, com o título em cima (o 1º quadro vira a capa)
close_no_comeco = sim
; 3.3: um close rápido em quem fala na palavra forte da fala
close_reacao = sim
; 3.3: nas cenas animadas a câmera chega perto do que está sendo falado (zoom e deslize leves)
camera_nas_cenas = sim
; 3.3: nas cenas em tela cheia, quem fala aparece num círculo no canto (o rosto fica na tela 1/3 do tempo)
rosto_nas_cenas = sim

[programa]
; 2.3: a abertura dos vídeos com o elenco. Primeiro o gancho (o tema do vídeo, escrito pela IA); depois cada um
; se apresenta; enquanto isso, a lousa mostra a logo, o título do vídeo e os apresentadores.
; o nome do programa (dito na apresentação; sem a logo, ele vai escrito na lousa)
nome = Minuto Periódico
; a apresentação depois do gancho (sim | nao)
apresentacao = sim
; as falas: {nome} = quem fala, {particula} = o próton, o elétron ou o nêutron, {programa} = o nome acima,
; *palavra* = a palavra-chave da legenda. A 1ª é de quem disse o gancho e a 2ª, do outro. Vazia = sem a fala.
fala_1 = Eu sou o *{nome}*, o {particula}!
fala_2 = E eu sou o {nome}, o {particula}, e você está no *{programa}*!
; a logo, o título e os apresentadores na lousa do laboratório durante o gancho e a apresentação; saem com a
; transição para a cena seguinte. A logo é o arquivo bonecos\logo_programa.png (troque por outra, de fundo
; transparente, se quiser) (sim | nao)
lousa_na_abertura = sim
; 3.0: a tela final: um dos dois pede para seguir o programa na lousa e aperta o botão de seguir (o pedido
; saiu do meio do vídeo) (sim | nao)
pedido_seguir = sim
; a fala do pedido ({programa} = o nome do programa; *palavra* = a palavra-chave da legenda)
fala_seguir = Curtiu? Então segue o *{programa}* pra não perder o próximo!

[profundidade]
; 3.4 (item 11): 3D e 2,5D em cada parte: normal | 25d (2,5D: o centro da cena salta para a frente, o fundo fica
; para trás, desfocado) | 3d (a cena vira um painel que gira no espaço, com sombra, na frente do fundo desfocado)
fatos = normal
hipoteticos = normal
ciencia = normal
historias = normal
; 0,5 = de leve · 1 = padrão · 1,5 = forte
intensidade = 1.0

[nuvem]
; 3.4 (item 13): a conta do Google (Conexões › Conta do Google): roteiros, ideias, cronograma e vídeos iguais no PC e no
; celular. ligada = sincroniza sozinha a cada 3 minutos · videos = leva também os vídeos prontos (capa e descrição)
ligada = sim
videos = sim

[atualizar]
; 3.4.1: avisa quando sair uma versão nova (github.com/LimaBat/FabricaDark) e atualiza com um clique
avisar = sim

[madrugada]
; 3.4 (item 14): TURNO DA MADRUGADA — no horário, a Fábrica põe sozinha na fila ideias novas de cada parte (tema,
; roteiro e vídeo) e de manhã os vídeos estão prontos, esperando a sua aprovação para postar.
; A Fábrica precisa estar aberta (ou agendada no Windows: Ajustes › Geral › Turno da madrugada)
ligado = nao
hora = 03:00
fatos = 1
hipoteticos = 1
ciencia = 1
historias = 0

[postagem]
; 3.4 (item 14): "Vídeos de hoje": cada vídeo só é postado sozinho depois que você aprova (no Cronograma ou no celular)
aprovar_antes_de_postar = sim
; 3.4 (item 14): Instagram — postar como "reel de teste" (só para quem NÃO te segue): nao | manual (você decide se vai
; para os seguidores) | automatico (o Instagram mostra para os seguidores se for bem com quem não segue)
instagram_teste = nao
; POSTAR SOZINHO nos horários do Cronograma (conecte as contas em Conexões > Postar sozinho)
; YouTube: o vídeo sobe antes, como privado com data marcada, e o próprio YouTube publica na hora certa
youtube_automatico = nao
; quantas horas antes do horário o vídeo sobe (a Fábrica precisa estar aberta em algum momento desse intervalo)
youtube_antecedencia = 24
; 3.10: segue o último vídeo do canal: antes de postar, a Fábrica olha no YouTube o último vídeo publicado ou
; agendado e só usa os horários da grade DEPOIS dele (ex.: o último saiu dia 10 às 6h -> o próximo vai dia 10 às
; 18h). Vale também para o que você postou por fora da Fábrica (sim | nao)
seguir_ultimo_do_canal = sim
; categoria no YouTube: 27 = Educação | 24 = Entretenimento | 22 = Pessoas e blogs
youtube_categoria = 27
; aviso de "conteúdo alterado ou sintético": auto (só quando o vídeo tem ilustração feita por IA) | sim | nao
youtube_sintetico = auto
; Instagram (beta): publica quando chega o horário (a Fábrica precisa estar aberta na hora)
instagram_automatico = nao
; o Reels também aparece na grade do perfil
instagram_no_feed = sim
; 3.3: ler as análises do YouTube (views e duração média) para a revisão de 48 horas (precisa entrar de novo)
ler_analises = nao
; 3.3: em qual grade as Histórias animadas entram: historias (a grade delas; o canal ainda não existe) | umbra |
;   minuto (até você criar o canal das histórias, elas podem ir para o Umbra ou para o Minuto Periódico)
grade_historias = historias

[historias]
; 3.3: as Histórias animadas com narrador (100% desenho, sem laboratório)
; a voz do narrador nas histórias, mais calma (velocidade da fala: -8% = um pouco mais devagar)
velocidade_voz = -8%
; 3.7: a voz do narrador das histórias (vazio = a mesma voz da narração, da aba Voz). Escolha em Ajustes > Histórias.
; Ex.: pt-BR-AntonioNeural (Microsoft, grátis) ou eleven:ID_DA_VOZ (ElevenLabs)
voz_narrador =
; 3.7: o tom da voz do narrador das histórias (ex.: -3Hz = um pouco mais grave; vazio = o tom da narração)
tom_narrador =
; 3.9: o tom das histórias que a IA escreve. fantasia = ficção com mundos surreais (portais, reino dos doces, castelo
;   nas nuvens, planeta alienígena...), mistério e virada no fim; dia_a_dia = histórias do cotidiano, como antes
estilo = fantasia
; 3.9: a câmera chega perto da ação (as mãos pegando ou passando o objeto, os pés correndo, os olhos no susto), quem
;   chega entra andando, quem sai vai embora andando e cada ação tem o seu efeito (poeira, vapor, suor) (sim | nao)
detalhes = sim
; 3.9: a íris do desenho animado (o círculo que fecha e abre) quando a história muda de lugar (sim | nao)
iris = sim
; 3.9.1: quando a narração cita um lugar de verdade (cidade, estado, país), o mapa mostra onde ele fica (sim | nao)
mapa_lugar = sim
"""


class Cfg:
    def __init__(self, cp: configparser.ConfigParser):
        self.cp = cp

    def s(self, sec, chave, padrao=""):
        try:
            v = self.cp.get(sec, chave, fallback=padrao)
        except Exception:
            v = padrao
        return (v if v is not None else padrao).strip()

    def f(self, sec, chave, padrao):
        try:
            return float(self.s(sec, chave, str(padrao)).replace(",", "."))
        except ValueError:
            return padrao

    def i(self, sec, chave, padrao):
        return int(round(self.f(sec, chave, padrao)))

    def b(self, sec, chave, padrao):
        v = self.s(sec, chave, "").lower()
        if not v:
            return padrao
        return v in ("sim", "s", "yes", "y", "true", "1", "on", "verdadeiro")


def carregar_cfg() -> Cfg:
    cp = configparser.ConfigParser(interpolation=None, inline_comment_prefixes=None,
                                   comment_prefixes=(";", "#"), strict=False)
    cp.read_string(CONFIG_PADRAO)
    if CONFIG_ARQ.exists():
        try:
            cp.read_string(ler_texto(CONFIG_ARQ))
        except configparser.Error as e:
            msg(f"⚠ Erro no config.ini ({e}). Usando o padrão.", "aviso")
    cfg = Cfg(cp)
    definir_pasta_saida(cfg)
    return cfg


def pasta_saida_de(valor: str) -> Path:
    """Texto do config.ini -> pasta dos vídeos prontos (vazio = a pasta "prontos" da Fábrica)."""
    v = os.path.expandvars(os.path.expanduser((valor or "").strip().strip('"')))
    if not v:
        return P_PRONTOS_PADRAO
    p = Path(v)
    return p if p.is_absolute() else BASE / p


def definir_pasta_saida(cfg: "Cfg") -> Path:
    global P_PRONTOS
    P_PRONTOS = pasta_saida_de(cfg.s("video", "pasta_saida", ""))
    PASTAS_TIPO.clear()
    for modo in MODOS:                       # 3.10: as pastas separadas por tipo de vídeo e de arquivo
        for tipo in ("videos", "thumbs", "textos"):
            v = os.path.expandvars(os.path.expanduser(cfg.s("pastas", f"{modo}_{tipo}", "").strip().strip('"')))
            if v and Path(v).is_absolute():
                PASTAS_TIPO[(modo, tipo)] = Path(v)
    return P_PRONTOS


TAMANHOS = {   # palavras, segundos e cenas pedidos à IA; "meta" = faixa verde da estimativa no editor
    "curto": {"rotulo": "Curto (20–30 s)", "palavras": (55, 75), "segundos": (20, 30), "cenas": (6, 8),
              "meta": (18, 36)},
    "medio": {"rotulo": "Médio (35–45 s)", "palavras": (95, 120), "segundos": (35, 45), "cenas": (8, 10),
              "meta": (32, 50)},
    "longo": {"rotulo": "Longo (65–80 s)", "palavras": (180, 220), "segundos": (65, 80), "cenas": (10, 14),
              "meta": (61, 95)},
}


LAYOUTS = ("tela_cheia", "cartao", "dividida")
CARTAO = {"x": 22, "y": 110, "w": 1036, "h": 1180, "raio": 46}     # o cartão de cantos redondos (layout "cartao")


def layout_video(cfg: "Cfg | None" = None) -> str:
    """tela_cheia (imagem na tela toda) | cartao (imagem num cartão de cantos redondos, legenda embaixo, como
    os vídeos de referência) | dividida (imagem em cima e o vídeo de fundo embaixo)."""
    v = sem_acento((cfg or carregar_cfg()).s("estilo", "layout", "tela_cheia")).lower().replace(" ", "_")
    v = {"cartão": "cartao", "card": "cartao", "split": "dividida", "tela_dividida": "dividida"}.get(v, v)
    return v if v in LAYOUTS else "tela_cheia"


# 2.0: duas partes na Fábrica, cada uma com as próprias pastas de vídeos, thumbs e textos
MODOS = {"fatos": {"rotulo": "Fatos e curiosidades", "curto": "Curiosidades", "pasta": "curiosidades"},
         "hipoteticos": {"rotulo": "E se...? (situações hipotéticas)", "curto": "E se...?", "pasta": "hipoteticos"},
         # 3.3 (item 24): curiosidades científicas animadas, com os mesmos apresentadores do E se...?
         "ciencia": {"rotulo": "Ciência animada", "curto": "Ciência", "pasta": "ciencia"},
         # 3.3 (item 42): histórias 100% animadas, com um narrador e tom emocional (sem laboratório)
         "historias": {"rotulo": "Histórias animadas", "curto": "Histórias", "pasta": "historias"}}
MODO_PADRAO = "fatos"
MODOS_ELENCO = ("hipoteticos", "ciencia")                   # 3.3: os modos com os apresentadores (lab, lousa...)
MODOS_ANIMADOS = ("hipoteticos", "ciencia", "historias")    # 3.3: os modos 100% desenho (sem foto nem vídeo)


def modo_valido(m: object) -> str:
    """'hipotetico', 'Hipotéticos', 'e se' -> 'hipoteticos'; 'ciência', 'ciencia animada' -> 'ciencia' (3.3);
    qualquer outra coisa -> 'fatos'."""
    v = re.sub(r"[^a-z ]", "", sem_acento(str(m or "")).lower()).strip()
    if v.startswith("hipot") or v in ("e se", "ese", "situacoes hipoteticas"):
        return "hipoteticos"
    if v.startswith("ciencia"):
        return "ciencia"
    if v.startswith("histori"):
        return "historias"
    return MODO_PADRAO


def tem_elenco(m: object) -> bool:
    """3.3 (item 42): o modo tem os apresentadores (E se...? e Ciência): laboratório, lousa, cenas e o elenco."""
    return modo_valido(m) in MODOS_ELENCO


def e_animado(m: object) -> bool:
    """3.3 (itens 24 e 42): o modo é 100% desenho (E se...?, Ciência e Histórias): nada de foto ou vídeo."""
    return modo_valido(m) in MODOS_ANIMADOS


def e_historia(m: object) -> bool:
    """3.3 (item 42): as histórias animadas com narrador."""
    return modo_valido(m) == "historias"


def parte_do_modo(m: object) -> str:
    """3.3: a "parte" de Ajustes (preset, visual, música) de um modo: a Ciência e as Histórias usam a do E se...?
    (são desenho); a pasta de música das Histórias é a delas (musicas\\historias)."""
    return "hipoteticos" if e_animado(m) else MODO_PADRAO


# 3.3 (itens 5, 6 e 42): os canais. Cada canal tem o seu perfil, a sua marca, o nome falado, a frase do canal e o
# pedido do fim. As opções do Umbra (fatos) não têm sufixo; as do Minuto Periódico (E se...? e Ciência) terminam em
# "_animados" ([post] perfil_animados, [retencao] pedido_fim_animados...).
CANAIS = {
    "umbra": {"rotulo": "Umbra", "sufixo": "", "modos": ("fatos",), "nome": "Umbra", "perfil": "umbra.fatos",
              "marca": "umbrafatos", "frase": "pra ver o que ficou na sombra", "emoji": "🌑",
              "coisa": "fatos"},
    "minuto": {"rotulo": "Minuto Periódico", "sufixo": "_animados", "modos": ("hipoteticos", "ciencia"),
               "nome": "Minuto Periódico", "perfil": "minutoperiodico", "marca": "minutoperiodico",
               "frase": "pra ver mais ciência, hipóteses e experimentos malucos", "emoji": "🧪", "coisa": "experimentos"},
    # 3.3 (item 42) / 3.10: o canal das histórias é o Prefácio Animado (o @ fica em [post] perfil_historias)
    "historias": {"rotulo": "Prefácio Animado", "sufixo": "_historias", "modos": ("historias",), "nome": "Prefácio Animado",
                  "perfil": "", "marca": "PrefacioAnimado", "frase": "pra não perder a próxima história", "emoji": "📖",
                  "coisa": "histórias"},
}
GRADES_HISTORIAS = ("historias", "umbra", "minuto")      # 3.3: para onde vão as histórias ([postagem] grade_historias)


def canal_do_modo(modo: object, cfg: "Cfg | None" = None) -> str:
    """3.3: "fatos" -> "umbra"; "hipoteticos" e "ciencia" -> "minuto"; "historias" -> a grade das Histórias (ou
    a do Umbra ou a do Minuto Periódico, como os Ajustes mandarem até o canal existir)."""
    if e_historia(modo):
        try:
            g = sem_acento((cfg or carregar_cfg()).s("postagem", "grade_historias", "historias") or "").lower()
        except Exception:  # noqa: BLE001
            g = "historias"
        g = "minuto" if g.startswith("minuto") else ("umbra" if g.startswith("umbra") else "historias")
        return g
    m = re.sub(r"[^a-z]", "", sem_acento(str(modo or "")).lower())
    for k, info in CANAIS.items():
        if m in info["modos"]:
            return k
    return "minuto" if tem_elenco(modo) else "umbra"


def opcao_canal(cfg: "Cfg", secao: str, chave: str, canal: str, padrao: str = "") -> str:
    """3.3: a opção do canal: [post] perfil (Umbra) ou perfil_animados (Minuto Periódico). Vazia = o padrão do canal."""
    suf = CANAIS.get(canal, CANAIS["umbra"])["sufixo"]
    v = (cfg.s(secao, chave + suf, "") or "").strip()
    return v or padrao


def dados_canal(canal: str, cfg: "Cfg | None" = None) -> dict:
    """3.3: {canal, rotulo, nome (o nome falado), perfil, marca, frase, emoji, coisa} do canal, com os Ajustes."""
    cfg = cfg or carregar_cfg()
    canal = canal if canal in CANAIS else "umbra"
    base = CANAIS[canal]
    if canal == "minuto":
        import fabrica_programa as FP
        nome = FP.nome_programa(cfg)
    else:
        nome = opcao_canal(cfg, "post", "nome_canal", canal, base["nome"])
    perfil = re.sub(r"\s+", "", opcao_canal(cfg, "post", "perfil", canal, base["perfil"])).lstrip("@")
    marca = re.sub(r"[^a-z0-9_]", "", sem_acento(opcao_canal(cfg, "post", "marca", canal, base["marca"]).lstrip("#")
                                                 ).lower()) or base["marca"]
    if canal == "historias" and not nome:       # 3.3: sem o canal criado, o nome falado é o do Ajuste (ou nenhum)
        nome = ""
    return {"canal": canal, "rotulo": base["rotulo"], "nome": nome, "perfil": perfil or base["perfil"],
            "marca": marca, "frase": opcao_canal(cfg, "post", "frase_canal", canal, base["frase"]),
            "emoji": base["emoji"], "coisa": base["coisa"]}


def tamanho_roteiro(cfg: "Cfg | None" = None) -> tuple[str, dict]:
    nome = sem_acento((cfg or carregar_cfg()).s("roteiro", "tamanho", "curto")).lower()
    return (nome, TAMANHOS[nome]) if nome in TAMANHOS else ("curto", TAMANHOS["curto"])


# ======================================================================
#  Utilidades de texto
# ======================================================================
def ler_texto(p: Path) -> str:
    dados = p.read_bytes()
    for enc in ("utf-8-sig", "cp1252"):
        try:
            return dados.decode(enc)
        except UnicodeDecodeError:
            continue
    return dados.decode("latin-1", errors="replace")


def normalizar_linhas(s: str) -> str:
    """Quebras de linha do Windows/Mac/Linux -> \\n. Conserta também o \\r duplicado das versões antigas."""
    return re.sub(r"\r+\n", "\n", s).replace("\r", "\n")


def sem_acento(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def remover_emojis(s: str) -> str:
    out = []
    for ch in s:
        o = ord(ch)
        if 0x1F000 <= o <= 0x1FAFF or 0x2600 <= o <= 0x27BF or o in (0x200D, 0xFE0F, 0xFE0E):
            continue
        if unicodedata.category(ch) in ("So", "Cs", "Co") and ch not in "°℃℉":   # 3.0: "200 °C" fica na legenda
            continue
        out.append(ch)
    return "".join(out)


def tokens(texto: str) -> list[str]:
    return [t for t in re.split(r"\s+", remover_emojis(texto).strip()) if t]


def limpar_palavra(w: str) -> str:
    w = remover_emojis(w).replace("*", "").strip()
    w = w.strip(" \t\"'“”‘’«»()[]{}_")
    w = re.sub(r"[.,;:…]+$", "", w)
    w = w.strip("-–—")
    return w


def _norm_pal(w: str) -> str:
    return re.sub(r"[^a-z0-9]", "", sem_acento(limpar_palavra(w)).lower())


def sha(s: str) -> str:
    return hashlib.sha1(s.encode("utf-8")).hexdigest()[:16]


def slug(s: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "_", sem_acento(s).lower()).strip("_")
    return s[:60] or "video"


def norm_pct(v: str, padrao: str = "+0%") -> str:
    v = (v or "").strip().replace(" ", "")
    m = re.match(r"^([+-]?)(\d+)%?$", v)
    return f"{m.group(1) or '+'}{m.group(2)}%" if m else padrao


def norm_hz(v: str, padrao: str = "+0Hz") -> str:
    v = (v or "").strip().replace(" ", "")
    m = re.match(r"^([+-]?)(\d+)(hz)?$", v, re.I)
    return f"{m.group(1) or '+'}{m.group(2)}Hz" if m else padrao


_UNID = ("zero um dois três quatro cinco seis sete oito nove dez onze doze treze quatorze quinze dezesseis "
         "dezessete dezoito dezenove").split()
_DEZ = "_ _ vinte trinta quarenta cinquenta sessenta setenta oitenta noventa".split()
_CEN = "_ cento duzentos trezentos quatrocentos quinhentos seiscentos setecentos oitocentos novecentos".split()


def por_extenso(n: int) -> str:
    """Número inteiro por extenso (só para estimar quanto tempo a voz leva para falar um número)."""
    if n < 0:
        return "menos " + por_extenso(-n)
    if n < 20:
        return _UNID[n]
    if n < 100:
        d, u = divmod(n, 10)
        return _DEZ[d] + ("" if u == 0 else " e " + _UNID[u])
    if n == 100:
        return "cem"
    if n < 1000:
        c, r = divmod(n, 100)
        return _CEN[c] + ("" if r == 0 else " e " + por_extenso(r))
    for valor, sing, plur in ((10 ** 12, "trilhão", "trilhões"), (10 ** 9, "bilhão", "bilhões"),
                              (10 ** 6, "milhão", "milhões"), (1000, "mil", "mil")):
        if n >= valor:
            q, r = divmod(n, valor)
            cab = "mil" if (valor == 1000 and q == 1) else por_extenso(q) + " " + (sing if q == 1 else plur)
            return cab + ("" if r == 0 else (" e " if (r < 100 or r % 100 == 0) else " ") + por_extenso(r))
    return str(n)


_FEM_SEMPRE = {"vez", "vezes", "pessoa", "pessoas", "hora", "horas", "semana", "semanas", "tonelada", "toneladas",
               "libra", "libras", "caloria", "calorias", "celula", "celulas", "estrela", "estrelas", "lua", "luas",
               "galaxia", "galaxias", "especie", "especies", "crianca", "criancas", "casa", "casas", "cidade",
               "cidades", "bacteria", "bacterias", "gota", "gotas", "moeda", "moedas", "pagina", "paginas", "volta",
               "voltas", "arvore", "arvores", "mulher", "mulheres", "noite", "noites", "parte", "partes", "camada",
               "camadas", "onda", "ondas", "polegada", "polegadas", "milha", "milhas", "geracao", "geracoes", "rodada",
               "rodadas", "temporada", "temporadas", "faixa", "faixas", "tarde", "tardes", "manha", "manhas",
               "pata", "patas", "perna", "pernas", "asa", "asas", "batida", "batidas", "letra", "letras", "dose",
               "doses", "febre", "chance", "chances", "fase", "fases", "rede", "redes", "torre", "torres", "ponte",
               "pontes", "nave", "naves", "chave", "chaves", "cor", "cores", "dor", "dores", "lei", "leis",
               "palavra", "palavras", "copa", "copas", "medalha", "medalhas", "vitoria", "vitorias", "derrota",
               "derrotas", "unidade", "unidades", "mao", "maos", "garrafa", "garrafas", "bola", "bolas", "laranja",
               "laranjas", "banana", "bananas", "molecula", "moleculas", "particula", "particulas", "colher",
               "colheres", "xicara", "xicaras", "fatia", "fatias", "folha", "folhas", "pedra", "pedras"}
_MASC_A = {"dia", "dias", "mapa", "mapas", "planeta", "planetas", "sistema", "sistemas", "problema", "problemas",
           "clima", "climas", "tema", "temas", "cometa", "cometas", "idioma", "idiomas", "programa", "programas",
           "grama", "gramas", "astronauta", "astronautas", "atleta", "atletas", "telefonema", "esquema", "esquemas",
           "poema", "poemas", "diploma", "diplomas", "drama", "dramas", "fantasma", "fantasmas", "gorila", "gorilas",
           "panda", "pandas", "sofa", "sofas", "guarda", "guardas", "jesuita", "pirata", "piratas", "nauta"}


def _feminino(palavra: str) -> bool:
    """O número concorda com a palavra seguinte ("duas pessoas", "duzentas toneladas", "dois dias")."""
    w = re.sub(r"[^a-z]", "", sem_acento((palavra or "").lower()))
    if not w or w in _MASC_A:
        return False
    if w in _FEM_SEMPRE:
        return True
    return w.endswith(("a", "as", "cao", "coes", "dade", "dades", "gem", "gens", "ice", "ices"))


def por_extenso_genero(n: int, fem: bool = False) -> str:
    """Como por_extenso, mas concordando com a palavra seguinte: "duas mil e duzentas pessoas", "um milhão e
    uma pessoas" (milhão, bilhão e trilhão são sempre masculinos)."""
    if not fem or n < 0:
        return por_extenso(n)
    if n < 1000:
        if n == 1:
            return "uma"
        if n == 2:
            return "duas"
        if n < 20:
            return _UNID[n]
        if n < 100:
            d, u = divmod(n, 10)
            return _DEZ[d] + ("" if u == 0 else " e " + por_extenso_genero(u, True))
        if n == 100:
            return "cem"
        c, r = divmod(n, 100)
        cab = "cento" if c == 1 else _CEN[c][:-2] + "as"
        return cab + ("" if r == 0 else " e " + por_extenso_genero(r, True))
    for valor, sing, plur in ((10 ** 12, "trilhão", "trilhões"), (10 ** 9, "bilhão", "bilhões"),
                              (10 ** 6, "milhão", "milhões")):
        if n >= valor:
            q, r = divmod(n, valor)
            cab = por_extenso(q) + " " + (sing if q == 1 else plur)
            return cab + ("" if r == 0 else (" e " if (r < 100 or r % 100 == 0) else " ") + por_extenso_genero(r, True))
    q, r = divmod(n, 1000)
    cab = "mil" if q == 1 else por_extenso_genero(q, True) + " mil"
    return cab + ("" if r == 0 else (" e " if (r < 100 or r % 100 == 0) else " ") + por_extenso_genero(r, True))


# ---------------------------------------------------------------------- 3.3: das palavras para os algarismos
# (a fala agora vem por extenso; o selo do número, o mapa e a capa ainda precisam do número em algarismos)
_PAL_NUM: dict[str, int] = {}
for _i, _w in enumerate(_UNID):
    _PAL_NUM[sem_acento(_w)] = _i
_PAL_NUM.update({"catorze": 14, "uma": 1, "duas": 2, "dezesete": 17})
for _i, _w in enumerate(_DEZ):
    if _w != "_":
        _PAL_NUM[sem_acento(_w)] = _i * 10
for _i, _w in enumerate(_CEN):
    if _w != "_":
        _PAL_NUM[sem_acento(_w)] = _i * 100
        _PAL_NUM[sem_acento(_w[:-2] + "as")] = _i * 100
_PAL_NUM.update({"cem": 100, "cento": 100})
_ESCALA_PAL = {"mil": 1000, "milhao": 10 ** 6, "milhoes": 10 ** 6, "bilhao": 10 ** 9, "bilhoes": 10 ** 9,
               "trilhao": 10 ** 12, "trilhoes": 10 ** 12}
_RE_PAL = re.compile(r"[A-Za-zÀ-ú]+|\d+(?:[.,]\d+)?")


def extenso_para_numeros(texto: str) -> str:
    """3.3: "mil e seiscentos quilômetros" -> "1.600 quilômetros"; "dois vírgula cinco metros" -> "2,5 metros";
    "três milhões" -> "3 milhões". O resto do texto fica igual. (Usado no selo do número, no mapa e na capa.)"""
    if not texto:
        return texto
    toks = list(_RE_PAL.finditer(texto))
    out, pos, i = [], 0, 0
    while i < len(toks):
        w = sem_acento(toks[i].group(0).lower())
        if w not in _PAL_NUM and w not in _ESCALA_PAL:
            i += 1
            continue
        if w in ("um", "uma") and not (i + 1 < len(toks) and sem_acento(toks[i + 1].group(0).lower()) in _ESCALA_PAL):
            i += 1                                          # "um" sozinho é artigo ("um planeta")
            continue
        total, parcial, j, fim = 0, 0, i, i
        usado = False
        while j < len(toks):
            wj = sem_acento(toks[j].group(0).lower())
            entre = texto[toks[j - 1].end():toks[j].start()] if j > i else ""
            if j > i and entre.strip() not in ("",):
                break
            if wj in _PAL_NUM:
                parcial += _PAL_NUM[wj]
                usado, fim = True, j
            elif wj in _ESCALA_PAL:
                esc = _ESCALA_PAL[wj]
                if esc == 1000:
                    total += max(1, parcial) * 1000
                    parcial = 0
                else:
                    total += max(1, parcial) * esc
                    parcial = 0
                usado, fim = True, j
            elif wj == "e" and usado and j + 1 < len(toks) and sem_acento(toks[j + 1].group(0).lower()) in _PAL_NUM:
                pass
            else:
                break
            j += 1
        if not usado:
            i += 1
            continue
        valor = total + parcial
        # "três vírgula cinco"
        dec = ""
        k = fim + 1
        if k + 1 < len(toks) and sem_acento(toks[k].group(0).lower()) == "virgula" and \
                sem_acento(toks[k + 1].group(0).lower()) in _PAL_NUM:
            dec = "," + str(_PAL_NUM[sem_acento(toks[k + 1].group(0).lower())])
            fim = k + 1
        ult = sem_acento(toks[fim].group(0).lower())
        if ult in ("milhao", "milhoes", "bilhao", "bilhoes", "trilhao", "trilhoes") and not dec:
            esc = _ESCALA_PAL[ult]
            q = valor / esc
            num_txt = (f"{q:.1f}".replace(".", ",").replace(",0", "") if q != int(q) else str(int(q))) + " " + \
                toks[fim].group(0)
        else:
            num_txt = (str(valor) if valor < 10000 else f"{valor:,}".replace(",", ".")) + dec   # 1999 = ano
        out.append(texto[pos:toks[i].start()])
        out.append(num_txt)
        pos = toks[fim].end()
        i = fim + 1
    out.append(texto[pos:])
    return "".join(out)


_ORDINAIS = {1: ("primeiro", "primeira"), 2: ("segundo", "segunda"), 3: ("terceiro", "terceira"),
             4: ("quarto", "quarta"), 5: ("quinto", "quinta"), 6: ("sexto", "sexta"), 7: ("sétimo", "sétima"),
             8: ("oitavo", "oitava"), 9: ("nono", "nona"), 10: ("décimo", "décima")}


def numeros_falados(t: str) -> str:
    """3.1: todo número vira palavra antes de ir para a voz (com muitos números seguidos algumas vozes
    embolavam, liam em inglês ou pulavam pedaços): "1700 quilômetros" -> "mil e setecentos quilômetros",
    "2 horas" -> "duas horas", "1 vírgula 4" -> "um vírgula quatro", "3º" -> "terceiro"."""
    def ordinal(m: re.Match) -> str:
        n = int(m.group(1))
        if n in _ORDINAIS:
            return _ORDINAIS[n][1 if m.group(2) == "ª" else 0]
        return m.group(0)
    t = re.sub(r"(?<![\d.,])(\d{1,3}(?:\.\d{3})+)(?![\d]|[.,]\d)", lambda m: m.group(1).replace(".", ""), t)
    t = re.sub(r"(?<![\w])(\d{1,2})\s?([ºª])(?!\w)", ordinal, t)

    def decimal(m: re.Match) -> str:
        inteiro, frac = m.group(1), m.group(2)
        zeros = len(frac) - len(frac.lstrip("0"))
        resto = frac.lstrip("0")
        partes = ["zero"] * zeros + ([por_extenso(int(resto))] if resto else [])
        return f"{por_extenso(int(inteiro))} vírgula {' '.join(partes) or 'zero'}"
    t = re.sub(r"(?<![\w.,])(\d{1,15}) vírgula (\d{1,6})(?![\w])", decimal, t)

    def inteiro(m: re.Match) -> str:
        bruto = m.group(1)
        if len(bruto) > 15:
            return " ".join(_UNID[int(c)] for c in bruto)        # um código comprido: dígito por dígito
        n = int(bruto)
        seg = re.match(r"\s+(mil\s+)?([A-Za-zÀ-ú]+)", t[m.end():m.end() + 40])
        fem = False
        if seg:
            prox = seg.group(2).lower()
            fem = prox not in ("milhão", "milhões", "milhao", "milhoes", "bilhão", "bilhões", "bilhao", "bilhoes",
                               "trilhão", "trilhões", "trilhao", "trilhoes") and _feminino(prox)
        if bruto.startswith("0") and len(bruto) > 1:
            return " ".join(_UNID[int(c)] for c in bruto)        # 007, 0800: dígito por dígito
        return por_extenso_genero(n, fem)
    return re.sub(r"(?<![\w])(\d+)(?![\w])", inteiro, t)


def peso_fala(t: str) -> int:
    """Quantas letras a voz fala nessa palavra: "1928" vira "mil novecentos e vinte e oito" (25 letras),
    não 4. Assim um número ganha o tempo que ele realmente leva na narração."""
    w = limpar_palavra(t)
    if re.search(r"\d", w):
        def ext(m: re.Match) -> str:
            try:
                return por_extenso(int(re.sub(r"\D", "", m.group(0).split(",")[0])[:15] or 0))
            except Exception:  # noqa: BLE001
                return m.group(0)
        w = re.sub(r"\d[\d.,]*", ext, w)
        w = re.sub(r"\s", "", w)
    return min(60, len(w)) + 1


def distribuir(a: float, b: float, toks: list[str]) -> list[tuple[float, float]]:
    """Divide o intervalo [a, b] entre as palavras, proporcional ao que a voz fala (+ pausas na pontuação)."""
    if not toks:
        return []
    pesos, pausas = [], []
    for t in toks:
        pesos.append(peso_fala(t))
        pausas.append(4 if re.search(r"[.!?…]$", t) else (2 if re.search(r"[,;:]$", t) else 0))
    pausas[-1] = 0
    tot = sum(pesos) + sum(pausas)
    u = (b - a) / tot if tot > 0 else 0
    out, cur = [], a
    for p, q in zip(pesos, pausas):
        out.append((cur, cur + u * p))
        cur += u * (p + q)
    return out


def alinhar(script: list[str], cronometradas: list[tuple[float, float, str]],
            ini: float, fim: float) -> list[tuple[float, float]]:
    """Dá a cada palavra do roteiro o tempo da palavra correspondente que a IA/Whisper falou."""
    n = len(script)
    if n == 0:
        return []
    if not cronometradas:
        return distribuir(ini, fim, script)
    a = [_norm_pal(t) for t in script]
    b = [_norm_pal(x[2]) for x in cronometradas]
    tempos: list = [None] * n
    sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
    for blk in sm.get_matching_blocks():
        for j in range(blk.size):
            if a[blk.a + j]:
                tempos[blk.a + j] = (cronometradas[blk.b + j][0], cronometradas[blk.b + j][1])
    i = 0
    while i < n:
        if tempos[i] is not None:
            i += 1
            continue
        j = i
        while j < n and tempos[j] is None:
            j += 1
        t0 = tempos[i - 1][1] if i > 0 else ini
        t1 = tempos[j][0] if j < n else max(fim, t0)
        if t1 - t0 < 0.06 * (j - i):
            t1 = t0 + 0.06 * (j - i)
        for k, par in enumerate(distribuir(t0, t1, script[i:j])):
            tempos[i + k] = par
        i = j
    # garante ordem crescente
    ult = 0.0
    for k in range(n):
        x, y = tempos[k]
        x = max(x, ult)
        y = max(y, x + 0.04)
        tempos[k] = (x, y)
        ult = x
    return tempos


# ======================================================================
#  Roteiro
# ======================================================================
ROTULO_IA = "ILUSTRAÇÃO FEITA POR IA"      # aviso opcional em cima dos desenhos ([ilustracao] aviso_na_tela)


@dataclass
class Cena:
    num: int
    midia: str
    texto: str = ""
    inicio: float = 0.0
    duracao: float = 0.0
    quadros: int = 0
    palavras: list = field(default_factory=list)   # [(ini, fim, palavra)] em tempo global
    arquivo_midia: Path | None = None
    tipo_midia: str = ""                           # "img" | "vid" | "anim"
    clip: Path | None = None                       # primeiro pedaço (usado na capa)
    clips: list = field(default_factory=list)      # todos os pedaços renderizados, em ordem
    anim: str = ""                                 # mapa | numero | linha | jornal | frase
    anim_dados: str = ""
    letreiros: list = field(default_factory=list)  # linhas "@ texto" que aparecem digitadas na tela
    extras: list = field(default_factory=list)     # outras imagens/vídeos para trocar no meio da cena
    ref: tuple | None = None                       # mídia da cena anterior (fundo das animações)
    rotulo: str = ""                               # ex.: ROTULO_IA ("ILUSTRAÇÃO FEITA POR IA")
    antigo: bool = False                           # foto histórica: visual de arquivo
    transicao: str = ""                            # escolhida na hora de montar
    sem_legenda: bool = False
    repetida: bool = False                         # nada achado: reaproveita a mídia anterior com outro recorte
    sfx: list = field(default_factory=list)        # [(tipo, segundo_global, duracao|None, ganho)]
    falante: str = ""                              # 2.2: "P" | "E" | "N" (o elenco do E se...?) | "" narrador
    narrador: bool = False                         # 2.2: a fala começa com "Narrador:" (ninguém do elenco)
    exprs: Any = None                              # 2.2: a expressão de cada um da dupla nesta cena
    cor_legenda: Any = None                        # 2.2: a cor da palavra falada (a de quem fala)
    y_legenda: Any = None                          # 2.2: altura da legenda nesta cena (laboratório: na lousa)
    experimento: Any = None                        # 2.2: fabrica_experimentos.Experimento
    plano_anterior: str = ""
    sfx_bonecos: list = field(default_factory=list)
    ilustracao: Path | None = None                 # 2.0: o desenho no quadro em cima dos bonecos (ou do meme)
    quadro_novo: bool = True
    cena2d: Any = None                             # 2.1: o quadro animado da parte E se...? (fabrica_cenas.Cena2D)
    expr_meme: str = "surpreso"
    balao: str = ""
    gancho: bool = False                           # 2.2: cena do gancho com cortes rápidos (Curiosidades)
    cartela: Any = None                            # 2.2: fabrica_abertura.Cartela (a palavra-chave na tela toda)
    apresentacao: bool = False                     # 2.3: "Eu sou ..." (posta pela Fábrica depois do gancho)
    recapitulacao: bool = False                    # 3.6: a última fala recapitula com o tema (o título aparece nela)
    lousa_abertura: bool = False                   # 2.3: a lousa mostra a logo, o título e os apresentadores
    pedido_seguir: bool = False                    # 3.0: a tela final (um dos dois pede para seguir, na lousa)
    plano_seguinte: str = ""                       # 3.0: lab | cena | lousa... (a lousa volta com zoom para o lab)
    cta_rel: Any = None                            # 3.0: quando o botão de seguir aparece na tela final (s na cena)
    lousa_tiques: list = field(default_factory=list)
    acoes_tiradas: bool = False                    # 3.3: a fala tinha ação escrita ("Pedron aponta"), que saiu
    gesto: str = ""                                # 3.3: "aponta" (a ação que saiu da fala vira o gesto)
    pedido_fim: str = ""                           # 3.3: "palavra" | "seguir" (o pedido no fim do vídeo)
    palavra_comentario: str = ""                   # 3.3: a palavra que o pedido manda comentar
    rosto_inicio: float = 0.0                      # 3.3: fração da altura que o rosto ocupa no 1º quadro (medidor)
    reacao: Any = None                             # 3.3: (início, fim, zoom) do close de reação na palavra forte
    rosto_cena: float = 0.0                        # 3.3: o rosto de quem fala no canto da cena (fração da altura)


@dataclass
class Roteiro:
    arquivo: Path
    nome: str
    titulo: str = ""
    voz: str = ""
    velocidade: str = ""
    tom: str = ""
    musica: str = ""
    serie: str = ""
    post: str = ""
    cenas: list = field(default_factory=list)
    pico: str = ""                                 # cena da revelação mais forte (pedido de seguir/curtir)
    modo: str = ""                                 # fatos | hipoteticos
    bonecos: str = ""                              # 2.2: "BONECOS: P E" (a dupla do vídeo)
    dupla: Any = None                              # 2.2: ("P", "E") depois de ler/escolher
    palavra: str = ""                              # 3.3: "PALAVRA: MÃE" (a palavra da história para comentar)
    formato: str = ""                              # 3.3: e_se | ciencia | construir | quem_ganha | sobrevivencia...
    elenco_qtd: str = ""                           # 3.3: "ELENCO: trio" (os três apresentadores)
    estilo: str = ""                               # 3.3 (item 40): "ESTILO: infografico" (o vídeo todo em infográfico)
    passos: str = ""                               # 3.3: "PASSOS: Teste do som | Apoio de três pontos" (Sobrevivência)
    prazo: str = ""                                # 3.3: "PRAZO: 10 segundos" (o relógio da Sobrevivência)
    perigo: str = ""                               # 3.3: "PERIGO: real | hipotese"
    emergencia: str = ""                           # 3.3: "EMERGENCIA: 193" (o selo do número certo)
    lados: str = ""                                # 3.3: "LADOS: Presos | Cadeia" (o placar do Quem ganha?)
    momento: str = ""                              # 3.3 (item 44): "MOMENTO: GTA 6" (o assunto do momento)
    personagens: str = ""                          # 3.3 (item 42): "PERSONAGENS: Lucas = menino | Rosa = avó"
    historia: str = ""                             # 3.3 (item 42): "HISTORIA: real" ou "inventada"


# 3.3: as linhas do topo do roteiro (o resto é narração)
CHAVES_CAB = ("titulo", "voz", "velocidade", "tom", "musica", "serie", "pico", "modo", "bonecos", "elenco", "dupla",
              "palavra", "formato", "estilo", "passos", "prazo", "perigo", "emergencia", "lados", "momento",
              "personagens", "historia")


RE_CAB = re.compile(r"^\s*([A-Za-zÀ-ÿ]+)\s*:\s*(.*)$")


def ler_roteiro_texto(texto: str, nome: str = "roteiro") -> Roteiro:
    """Lê um roteiro que ainda está no editor (não precisa estar salvo)."""
    return ler_roteiro(P_ROTEIROS / f"{slug(nome) or 'roteiro'}.txt", texto)


def ler_roteiro(p: Path, texto: str | None = None) -> Roteiro:
    r = Roteiro(arquivo=p, nome=p.stem)
    import fabrica_texto as FTX            # 3.3: espaços especiais, aspas curvas, "‑" e "℃" viram o que as fontes têm
    linhas = normalizar_linhas(FTX.limpar_roteiro(ler_texto(p) if texto is None else texto)).split("\n")
    modo = "cab"
    cena = None
    paragrafos: list[str] = []
    atual: list[str] = []
    post: list[str] = []
    for bruta in linhas:
        linha = bruta.strip()
        if modo == "post":
            post.append(bruta.rstrip())
            continue
        if linha.startswith("//"):
            continue
        m = RE_CAB.match(linha)
        chave = sem_acento(m.group(1)).lower() if m else ""
        if m and chave in ("post", "descricao"):
            modo = "post"
            if m.group(2).strip():
                post.append(m.group(2).strip())
            continue
        if linha.startswith(">"):
            modo = "cenas"
            cena = Cena(num=len(r.cenas) + 1, midia=linha[1:].strip())
            r.cenas.append(cena)
            continue
        if linha.startswith("@") and cena is not None and modo == "cenas":
            if linha[1:].strip():
                cena.letreiros.append(linha[1:].strip())    # texto escrito na tela (não é narrado)
            continue
        if modo == "cab":
            if m and chave in CHAVES_CAB:
                setattr(r, {"elenco": "bonecos", "dupla": "bonecos"}.get(chave, chave), m.group(2).strip())
                continue
            if linha:
                atual.append(linha)
            elif atual:
                paragrafos.append(" ".join(atual))
                atual = []
            continue
        if linha and cena is not None:
            cena.texto = (cena.texto + " " + linha).strip()
    if atual:
        paragrafos.append(" ".join(atual))
    if not r.cenas and paragrafos:
        # roteiro sem "> ": cada parágrafo vira uma cena, imagens buscadas pelo título
        for t in paragrafos:
            r.cenas.append(Cena(num=len(r.cenas) + 1, midia="@titulo", texto=t))
    elif r.cenas and paragrafos:
        # texto solto antes da primeira cena: vira uma cena de abertura
        r.cenas.insert(0, Cena(num=0, midia="@titulo", texto=" ".join(paragrafos)))
        for i, c in enumerate(r.cenas, 1):
            c.num = i
    while post and not post[-1].strip():
        post.pop()
    while post and not post[0].strip():
        post.pop(0)
    r.post = "\n".join(post)
    if not r.titulo:
        r.titulo = r.nome.replace("_", " ").replace("-", " ").strip()
    r.modo = modo_valido(r.modo)
    if not r.cenas:
        raise ErroUsuario("o roteiro não tem nenhuma cena (linhas começando com '>' + o texto da narração).")
    import fabrica_elenco as FE
    for c in r.cenas:                    # 2.2: "P: fala" / "E: fala" / "N: fala" = quem está falando ("A:"/"B:" antigos)
        quem, resto = FE.fala_do_texto(c.texto)
        if quem is not None and (tem_elenco(r.modo) or RE_MIDIA_ELENCO.match(c.midia)):
            c.texto = resto
            c.falante = quem
            c.narrador = quem == ""
    vazias = []
    for c in r.cenas:                    # 3.3: ações nunca são lidas ("Pedron aponta o céu", "(rindo)")
        limpo, dicas = tirar_acoes(c.texto)
        if limpo != c.texto:
            c.texto = limpo
            c.acoes_tiradas = True
            _aplicar_dicas(c, dicas)
            if not limpo and RE_MIDIA_ELENCO.match(c.midia or "") and not re.match(r"(?i)^\s*(lousa|giz|experiment)",
                                                                                 c.midia or ""):
                vazias.append(c)        # a cena só tinha a ação: sai (senão vira um silêncio no vídeo)
    if vazias and len(vazias) < len(r.cenas):
        r.cenas[:] = [c for c in r.cenas if c not in vazias]
        for i, c in enumerate(r.cenas, 1):
            c.num = i
    # 3.8.3: a cena sem fala no fim (a resposta da IA cortada no meio: "> mapa: mundo | ...") sai; senão ela vira
    # uma imagem muda depois do pedido do fim
    while len(r.cenas) > 1 and not (r.cenas[-1].texto or "").strip() and not r.cenas[-1].letreiros and \
            (interpretar_midia(r.cenas[-1].midia)[0] if r.cenas[-1].midia else "") != "pausa":
        r.cenas.pop()
    r.dupla = FE.ler_dupla(r.bonecos) or _dupla_do_roteiro(r)
    if r.dupla:
        aplicar_dupla(r, r.dupla)
    if tem_elenco(r.modo):                # 2.1: E se...? (e a Ciência) é só animação (a voz é a do boneco)
        for c in r.cenas:
            c.midia = midia_animada(c.midia, c.falante)
    juntar_pausas(r)                      # 3.3 (item 42): "> pausa: 1.5" vira uma pausa no fim da cena anterior
    if e_historia(r.modo):                # 3.3 (item 42): as Histórias são só desenho, com o narrador
        for c in r.cenas:
            c.midia = midia_historia(c.midia)
    return r


def juntar_pausas(r: Roteiro) -> None:
    """3.3 (item 42): a cena "> pausa: 1.5" (sem fala) vira uma pausa dramática no fim da cena de antes: a imagem
    continua, a voz espera e a música cobre."""
    novas: list = []
    for c in r.cenas:
        tipo, termos, _ = interpretar_midia(c.midia) if c.midia else ("", "", 1)
        if tipo == "pausa" and novas:
            m = re.search(r"\d+(?:[.,]\d+)?", termos or "")
            seg = min(3.0, max(0.4, float(m.group(0).replace(",", ".")) if m else 1.2))
            novas[-1].pausa = getattr(novas[-1], "pausa", 0.0) + seg
            if c.texto.strip():                       # a pausa com fala: a fala fica (numa cena igual à anterior)
                c.midia = ""
                novas.append(c)
            continue
        novas.append(c)
    if len(novas) != len(r.cenas):
        r.cenas = novas
        for i, c in enumerate(r.cenas, 1):
            c.num = i


def midia_historia(midia: str) -> str:
    """3.3 (item 42): nas Histórias, cena de foto, vídeo, desenho de IA ou 3D vira uma cena desenhada da história
    (cenário + personagens). Mapa, número, frase, linha do tempo, jornal e infográfico continuam."""
    if not midia or midia.strip() == "@titulo":
        return midia
    tipo, termos, _ = interpretar_midia(midia)
    if tipo in ANIMACOES or tipo in ("cena", "close", "detalhe"):      # 3.9: o detalhe (mãos, pés, olhos) também
        return midia
    return f"cena: {termos}" if termos else ""


RE_MIDIA_ELENCO = re.compile(r"^\s*(boneco|bonecos|meme|lab|laborat[oó]rio|conversa|experimento|experi[eê]ncia|lousa|giz|"
                             r"passo|constru[iç][rã]o?|rodada)\s*:",
                             re.I)

# 3.3: ações escritas na fala ("Pedron aponta o céu", "(rindo)") nunca vão para a voz nem para a legenda
_VERBOS_ACAO = {
    "aponta": "aponta", "apontando": "aponta", "ri": "rindo", "rindo": "rindo", "gargalha": "rindo",
    "gargalhando": "rindo", "sorri": "feliz", "sorrindo": "feliz", "olha": "", "olhando": "", "pega": "", "pegando": "",
    "mostra": "aponta", "mostrando": "aponta", "pula": "feliz", "pulando": "feliz", "suspira": "desanimado",
    "suspirando": "desanimado", "acena": "feliz", "acenando": "feliz", "cruza": "bravo", "coça": "pensativo",
    "coçando": "pensativo", "pensa": "pensativo", "pensando": "pensativo", "arregala": "surpreso", "assusta": "assustado",
    "assustado": "assustado", "assustada": "assustado", "grita": "assustado", "gritando": "assustado",
    "franze": "confuso", "encolhe": "desanimado", "balança": "", "levanta": "", "abaixa": "", "vira": "",
    "segura": "", "bate": "", "chora": "triste", "chorando": "triste", "fica": "", "faz": "", "dá": "",
    "boceja": "desanimado", "treme": "assustado", "tremendo": "assustado", "sussurra": "", "cochicha": "",
    "comemora": "feliz", "comemorando": "feliz", "piscando": "feliz", "pisca": "feliz", "corre": "assustado",
    "se": "",                                   # "Elinton se assusta", "Pedron se aproxima"
}
_NOMES_ACAO = r"(?:o\s+|a\s+)?(?:pedron|elinton|neytron|pr[oó]ton|el[eé]tron|n[eê]utron|ambos|os dois|todos)"
_RE_ACAO_NOME = re.compile(rf"(?i)^\s*\*?{_NOMES_ACAO}\*?\s+(\w+)\b")
_RE_ACAO_LETRA = re.compile(r"^\s*([PEN])\s+(\w+)\b")
_RE_PARENTESES = re.compile(r"\s*[(\[]([^()\[\]]{1,80})[)\]]\s*")


def _dica_da_acao(trecho: str) -> str:
    """O que a ação vira na cena: a expressão (rindo, surpreso...) ou o gesto de apontar ("aponta")."""
    for w in re.findall(r"[a-zà-ú]+", (trecho or "").lower()):
        if w in _VERBOS_ACAO and _VERBOS_ACAO[w]:
            return _VERBOS_ACAO[w]
        ex = {"feliz": "feliz", "triste": "triste", "bravo": "bravo", "brava": "bravo", "surpreso": "surpreso",
              "surpresa": "surpreso", "confuso": "confuso", "animado": "feliz", "animada": "feliz",
              "desanimado": "desanimado", "pensativo": "pensativo", "chocado": "surpreso"}.get(w)
        if ex:
            return ex
    return ""


def tirar_acoes(texto: str) -> tuple[str, list[str]]:
    """3.3: tira da fala o que é ação (texto entre parênteses ou colchetes e frases como "Pedron aponta o céu.").
    Devolve (fala limpa, [dicas para a cena])."""
    if not texto:
        return texto, []
    dicas: list[str] = []

    def par(m: re.Match) -> str:
        d = _dica_da_acao(m.group(1))
        if d:
            dicas.append(d)
        return " "
    t = _RE_PARENTESES.sub(par, texto)
    frases = re.split(r"(?<=[.!?…])\s+", t.strip())
    sobra = []
    for fr in frases:
        limpa = fr.replace("*", "").strip()
        m = _RE_ACAO_NOME.match(limpa)
        acao = False
        if m and m.group(1).lower() in _VERBOS_ACAO and not re.match(rf"(?i)^\s*{_NOMES_ACAO}\s*,", limpa):
            acao = len(re.findall(r"\w+", limpa)) <= 12 and not limpa.endswith(("?", "!"))
        else:
            ml = _RE_ACAO_LETRA.match(limpa)
            if ml and ml.group(2).lower() in _VERBOS_ACAO and ml.group(2).lower() not in ("olha", "se", "fica", "faz",
                                                                                       "dá", "vira", "mostra"):
                acao = len(re.findall(r"\w+", limpa)) <= 4 and not limpa.endswith(("?", "!"))
        if acao:
            d = _dica_da_acao(limpa)
            if d:
                dicas.append(d)
            continue
        sobra.append(fr)
    limpo = re.sub(r"\s{2,}", " ", " ".join(sobra)).strip()
    limpo = re.sub(r"\s+([,.!?;:…])", r"\1", limpo)
    return limpo, dicas


def _aplicar_dicas(c: "Cena", dicas: list[str]) -> None:
    """A expressão vai para quem fala na cena do laboratório; "aponta" vira o gesto de apontar."""
    if not dicas:
        return
    if "aponta" in dicas:
        c.gesto = "aponta"
    ex = next((d for d in dicas if d != "aponta"), "")
    m = re.match(r"^\s*(lab|boneco|bonecos|conversa|laborat[oó]rio)\s*:(.*)$", c.midia or "", re.I | re.S)
    if ex and m:
        principal = m.group(2).split("|")[0]
        quem = c.falante or ""
        tem_expr = bool(re.search(r"(?i)\b(neutro|feliz|rindo|surpres[oa]|assustad[oa]|brav[oa]|triste|pensativ[oa]|"
                                  r"confus[oa]|desanimad[oa])\b", principal))
        if not tem_expr:
            extra = f" {quem} {ex}" if quem else f" {ex}"
            partes = m.group(2).split("|", 1)
            partes[0] = partes[0].rstrip() + ("," if partes[0].strip() else "") + extra
            c.midia = f"{m.group(1)}:" + "|".join(partes)


def _dupla_do_roteiro(r: Roteiro) -> tuple[str, str] | None:
    """2.2: sem "BONECOS:", a dupla vem de quem aparece no roteiro (P, E, N). Só "A:"/"B:" (roteiro antigo) ou
    ninguém: None (a dupla é escolhida pelo rodízio na hora de produzir)."""
    import fabrica_elenco as FE
    vistos: list[str] = []
    for c in r.cenas:
        cand = [c.falante] if c.falante in FE.LETRAS else []
        if RE_MIDIA_ELENCO.match(c.midia or ""):
            cand += [q for q in (FE.letra(t) for t in re.split(r"[\s,;|:]+", c.midia)) if q in FE.LETRAS]
        for q in cand:
            if q not in vistos:
                vistos.append(q)
    if len(vistos) >= 2:
        return vistos[0], vistos[1]
    if len(vistos) == 1:
        return FE.completar_dupla(vistos[0])
    return None


def aplicar_dupla(r: Roteiro, dupla: tuple[str, str]) -> None:
    """Os "A"/"B" dos roteiros antigos viram o 1º/2º da dupla."""
    r.dupla = tuple(dupla)
    for c in r.cenas:
        if c.falante == "A":
            c.falante = dupla[0]
        elif c.falante == "B":
            c.falante = dupla[1]


def proxima_dupla(cfg: "Cfg | None" = None) -> tuple[str, str]:
    """2.2: a dupla do próximo vídeo (a fixa de Ajustes ou a seguinte do rodízio)."""
    import fabrica_elenco as FE
    cfg = cfg or carregar_cfg()
    fixa = FE.ler_dupla(cfg.s("elenco", "dupla", "rodizio"))
    if fixa:
        return fixa
    est = _ler_json_cache("elenco.json", {})
    ultima = FE.ler_dupla(est.get("ultima", "")) if isinstance(est, dict) else None
    i = FE.dupla_do_rodizio(ultima)
    return FE.DUPLAS[(i + 1) % len(FE.DUPLAS)] if i >= 0 else FE.DUPLAS[0]


def registrar_dupla(dupla: tuple[str, str]) -> None:
    _gravar_json_cache("elenco.json", {"ultima": "".join(dupla), "quando": time.strftime("%Y-%m-%d %H:%M")})


def reservar_dupla(cfg: "Cfg | None" = None) -> tuple[str, str]:
    """A dupla do próximo roteiro escrito pela IA (o rodízio anda)."""
    par = proxima_dupla(cfg)
    registrar_dupla(par)
    return par


def garantir_dupla(r: Roteiro, cfg: Cfg, arq: Path | None = None, previa: bool = False) -> None:
    """Na hora de produzir: roteiro sem dupla ganha a do rodízio (e a linha BONECOS: no arquivo, para sair
    igual se for produzido de novo); roteiro com a dupla que o rodízio esperava faz o rodízio andar."""
    import fabrica_elenco as FE
    usa = tem_elenco(r.modo) or any(RE_MIDIA_ELENCO.match(c.midia or "") or c.falante for c in r.cenas)
    if not usa:
        return
    if r.dupla:
        if not previa and FE.dupla_do_rodizio(r.dupla) == FE.dupla_do_rodizio(proxima_dupla(cfg)):
            registrar_dupla(r.dupla)
        return
    par = proxima_dupla(cfg)
    aplicar_dupla(r, par)
    if previa:
        return
    registrar_dupla(par)
    if arq is not None and arq.exists():
        try:
            texto = ler_texto(arq)
            linha = f"BONECOS: {par[0]} {par[1]}"
            m = re.search(r"^MODO:.*$", texto, re.M | re.I) or re.search(r"^TITULO:.*$", texto, re.M | re.I)
            novo = (texto[:m.end()] + "\n" + linha + texto[m.end():]) if m else (linha + "\n" + texto)
            arq.write_text(novo, encoding="utf-8")
        except OSError:
            pass


def midia_animada(midia: str, falante: str = "") -> str:
    """Parte E se...?: cena de foto/vídeo/desenho de IA/3D vira uma cena animada na tela toda (2.2).
    '> foto: moon disappearing' -> '> cena: moon disappearing'. Animações e o elenco ficam como estão."""
    spec = (midia or "").strip()
    tipo, termos, _ = interpretar_midia(spec) if spec not in ("", "@titulo") else ("", "", 1)
    if tipo in ANIMACOES or tipo in ("boneco", "lab", "meme", "escuro", "cena", "experimento", "lousa") + TIPOS_FORMATO:
        return midia
    if spec in ("", "@titulo") and falante:
        return "lab:"                                   # só a fala de alguém do elenco: os dois no laboratório
    termos = re.sub(r"\s*\|\s*", " ", termos or "").strip()
    return f"cena: {termos or 'auto'}"


RE_FALANTE = re.compile(r"^\s*([AaBb])\s*[:\-–—]\s+(.+)$", re.S)


TIPOS_CENA = {
    "video": "video", "foto": "foto", "imagem": "foto", "wiki": "wiki", "wikimedia": "wiki",
    "arquivo": "arquivo", "escuro": "escuro", "preto": "escuro",
    "ilustracao": "ilustracao", "ia": "ilustracao", "desenho": "ilustracao",
    "mapa": "mapa", "numero": "numero", "contador": "numero",
    "linha do tempo": "linha", "linha": "linha", "jornal": "jornal", "manchete": "jornal",
    "frase": "frase", "texto": "frase",
    "jogo": "jogo", "game": "jogo", "games": "jogo",
    "3d": "3d", "meme": "meme", "boneco": "boneco", "bonecos": "boneco",
    "lab": "lab", "laboratorio": "lab", "conversa": "lab", "cena": "cena", "experimento": "experimento",
    "experiencia": "experimento", "lousa": "lousa", "giz": "lousa",
    "infografico": "infografico", "explicador": "infografico", "infograficos": "infografico",   # 3.3 (item 40)
    "passo": "passo", "construir": "construir", "construcao": "construir", "obra": "construir",  # 3.3: os formatos
    "rodada": "rodada", "round": "rodada",
    "close": "close", "closeup": "close", "pausa": "pausa",              # 3.3 (item 42): as Histórias
    "pause": "pausa", "silencio": "pausa", "close-up": "close",         # 3.5: a IA às vezes escreve em inglês
    "detalhe": "detalhe", "detalhes": "detalhe", "detail": "detalhe",   # 3.9: a câmera perto das mãos, pés, olhos
}


def interpretar_midia(spec: str) -> tuple[str, str, int]:
    """'> tipo: termos #N'  ->  (tipo, termos, N). Tipos de animação não usam o #N."""
    s = spec.strip()
    tipo = ""
    m = re.match(r"^([A-Za-zÀ-ÿ0-9]+(?:\s+do\s+tempo)?)\s*:\s*(.*)$", s, re.I)
    chave = re.sub(r"\s+", " ", sem_acento(m.group(1)).lower()) if m else ""
    if m and chave in TIPOS_CENA:
        tipo = TIPOS_CENA[chave]
        s = m.group(2).strip()
    elif sem_acento(s).lower() in ("escuro", "preto", "fundo escuro"):
        return "escuro", "", 1
    idx = 1
    if tipo not in ANIMACOES and tipo not in ("boneco", "meme", "lousa"):
        m = re.search(r"#\s*(\d+)\s*$", s)
        if m:
            idx = max(1, int(m.group(1)))
            s = s[:m.start()].strip()
    return tipo, s, idx


# ======================================================================
#  FFmpeg
# ======================================================================
_RE_SEGREDO = re.compile(r"(?i)((?:xi-api-key|api[_-]?key|key|token|chave|authorization|bearer)[\"']?\s*[:=]\s*[\"']?)"
                        r"([A-Za-z0-9_\-.]{12,})")


def _sem_segredos(texto: str) -> str:
    """Tira chaves e tokens de um texto antes de ir para o erros.log."""
    return _RE_SEGREDO.sub(lambda m: m.group(1) + "***", str(texto or ""))


def registrar_falha(onde: str, erro: BaseException | str, extra: str = "") -> None:
    """2.2: guarda no _cache/erros.log o motivo de uma falha (também as "amigáveis"), com os detalhes técnicos."""
    try:
        P_CACHE.mkdir(parents=True, exist_ok=True)
        linhas = [f"\n==== {time.strftime('%Y-%m-%d %H:%M:%S')} {onde}", f"motivo: {erro}"]
        det = getattr(erro, "detalhes", "") if isinstance(erro, BaseException) else ""
        if det:
            linhas.append(f"detalhes: {det}")
        if extra:
            linhas.append(extra)
        if isinstance(erro, BaseException) and not isinstance(erro, ErroUsuario) and erro.__traceback__ is not None:
            linhas.append("".join(traceback.format_exception(type(erro), erro, erro.__traceback__))[-3000:])
        with open(P_CACHE / "erros.log", "a", encoding="utf-8") as f:
            f.write(_sem_segredos("\n".join(linhas)) + "\n")
    except Exception:  # noqa: BLE001
        pass


# 3.4 (item 7): quanto do PC a produção usa. (classe de prioridade do FFmpeg, da própria Fábrica) no Windows:
# 0x40 = ociosa, 0x4000 = abaixo do normal, 0x20 = normal. ARGS_X264 = "-threads N" do codificador de vídeo.
ARGS_X264: list[str] = []
_PRIORIDADES = {"leve": (0x00000040, 0x00004000), "equilibrado": (0x00004000, 0x00004000),
                "maximo": (0x00000020, 0x00000020)}
_SEM_JANELA = 0x08000000


def modo_uso_do_pc(cfg: "Cfg") -> str:
    v = sem_acento((cfg.s("video", "uso_do_pc", "equilibrado") or "equilibrado").lower())
    return v if v in _PRIORIDADES else "equilibrado"


def threads_do_uso(modo: str, nucleos: int | None = None) -> int:
    """Quantos núcleos o codificador usa (0 = todos). Equilibrado deixa uns 25% do PC livres; leve, 2/3."""
    n = nucleos or os.cpu_count() or 4
    if modo == "maximo":
        return 0
    if modo == "leve":
        return max(1, n // 3)
    return max(1, n - max(1, n // 4) - 1)


def aplicar_uso_do_pc(cfg: "Cfg", modo: str = "") -> str:
    """3.4 (item 7): antes, o FFmpeg usava todos os núcleos com a prioridade normal e o PC travava enquanto um
    vídeo era gerado. Agora o FFmpeg e a própria Fábrica rodam com prioridade mais baixa (o Windows dá a vez para
    o que você estiver usando) e o codificador deixa núcleos livres."""
    modo = modo or modo_uso_do_pc(cfg)
    n = threads_do_uso(modo)
    ARGS_X264[:] = ["-threads", str(n)] if n else []
    try:
        import fabrica_anim as FA
        FA.ARGS_X264[:] = ARGS_X264
    except Exception:  # noqa: BLE001
        pass
    if IS_WIN:
        ff, proprio = _PRIORIDADES[modo]
        SP["creationflags"] = _SEM_JANELA | ff           # o mesmo dicionário que todos os FFmpeg usam
        try:
            import ctypes
            k32 = ctypes.windll.kernel32                 # type: ignore[attr-defined]
            k32.SetPriorityClass(k32.GetCurrentProcess(), proprio)
        except Exception:  # noqa: BLE001
            pass
    return modo


def prioridade_normal() -> None:
    """3.4: quando a produção termina, a Fábrica volta à prioridade normal (a tela fica rápida de novo)."""
    ARGS_X264[:] = []
    try:
        import fabrica_anim as FA
        FA.ARGS_X264[:] = []
    except Exception:  # noqa: BLE001
        pass
    if IS_WIN:
        SP["creationflags"] = _SEM_JANELA
        try:
            import ctypes
            k32 = ctypes.windll.kernel32                 # type: ignore[attr-defined]
            k32.SetPriorityClass(k32.GetCurrentProcess(), 0x00000020)
        except Exception:  # noqa: BLE001
            pass


def _com_threads(cmd: list[str]) -> list[str]:
    """Põe o "-threads N" logo depois do codificador libx264 (se o uso do PC pedir)."""
    if ARGS_X264 and "libx264" in cmd and "-threads" not in cmd:
        i = cmd.index("libx264") + 1
        return cmd[:i] + ARGS_X264 + cmd[i:]
    return cmd


_QUEDAS = {3221225477: "o FFmpeg travou (erro de memória do Windows)",
           -1073741819: "o FFmpeg travou (erro de memória do Windows)",
           3221225495: "faltou memória para o FFmpeg", -1073741801: "faltou memória para o FFmpeg",
           3221226505: "o FFmpeg travou", -1073740791: "o FFmpeg travou"}


def explicar_queda(rc: int) -> str:
    """3.4: o FFmpeg fechou sem dizer o motivo (o log ficava vazio e o erro saía em branco)."""
    base = _QUEDAS.get(rc, f"o FFmpeg fechou sem dizer o motivo (código {rc})")
    return (base + ". Isso costuma ser falta de memória: feche programas pesados ou ponha "
            "Ajustes › Geral › Vídeos › Uso do PC em \"leve\".")


def rodar(cmd: list, cwd: Path | None = None, total: float | None = None, rotulo: str = "") -> None:
    cmd = _com_threads([str(x) for x in cmd])
    base = [cmd[0], "-hide_banner", "-loglevel", "error", "-nostdin"]
    if total:
        base += ["-progress", "pipe:1", "-nostats"]
    cmd = base + cmd[1:]
    P_CACHE.mkdir(parents=True, exist_ok=True)
    log = P_CACHE / "ultimo_ffmpeg.log"
    global _PROC_ATUAL
    checar_cancelamento()
    calado = quieto()
    if calado:                     # a prévia não mexe no registro do último FFmpeg da produção
        log = P_CACHE / "ultimo_ffmpeg_previa.log"
    with open(log, "w", encoding="utf-8", errors="replace") as ferr:
        p = subprocess.Popen(cmd, cwd=str(cwd) if cwd else None,
                             stdout=subprocess.PIPE if total else subprocess.DEVNULL,
                             stderr=ferr, text=True, encoding="utf-8", errors="replace", **SP)
        if not calado:
            _PROC_ATUAL = p
        try:
            if total and p.stdout is not None:
                ult = -1
                for linha in p.stdout:
                    if CANCELAR.is_set() and not calado:
                        p.terminate()
                        break
                    linha = linha.strip()
                    if linha.startswith(("out_time_us=", "out_time_ms=")):
                        try:
                            t = int(linha.split("=", 1)[1]) / 1e6
                        except ValueError:
                            continue
                        pct = int(max(0, min(99, t / total * 100)))
                        if pct != ult:
                            progresso("render", pct, f"{rotulo} {pct:3d}%")
                            ult = pct
            rc = p.wait()
        finally:
            if not calado:
                _PROC_ATUAL = None
        checar_cancelamento()
        if total and rc == 0:
            progresso("render", 100, f"{rotulo} 100%", fim=True)
    if rc != 0:
        linhas = log.read_text(encoding="utf-8", errors="replace").strip().splitlines()[-12:]
        if not linhas:                                    # 3.4: caiu sem escrever nada
            raise ErroFFmpeg(explicar_queda(rc), codigo=rc, sem_motivo=True)
        raise ErroFFmpeg("o FFmpeg falhou:\n      " + "\n      ".join(linhas), codigo=rc)


def duracao_midia(p: Path) -> float:
    try:
        r = subprocess.run([FFPROBE, "-v", "error", "-show_entries", "format=duration",
                            "-of", "default=nw=1:nk=1", str(p)],
                           capture_output=True, text=True, timeout=60, **SP)
        return float(r.stdout.strip().splitlines()[0])
    except Exception:
        return 0.0


def para_wav(src: Path, dst: Path) -> None:
    rodar([FFMPEG, "-y", "-i", src, "-vn", "-ac", "2", "-ar", str(TAXA), "-c:a", "pcm_s16le", dst])


def wav_amostras(p: Path) -> int:
    with wave.open(str(p), "rb") as w:
        return w.getnframes()


def escrever_narracao(partes: list, destino: Path) -> None:
    """Junta os áudios das cenas, cada um cortado/completado com silêncio até o tamanho exato.

    Cada parte é (wav ou None, nº de amostras) ou (wav, nº de amostras, amostras a pular no começo)."""
    with wave.open(str(destino), "wb") as out:
        out.setnchannels(2)
        out.setsampwidth(2)
        out.setframerate(TAXA)
        for parte in partes:
            wavp, alvo = parte[0], parte[1]
            pular = parte[2] if len(parte) > 2 else 0
            escritos = 0
            if wavp is not None:
                with wave.open(str(wavp), "rb") as w:
                    if pular > 0:
                        w.setpos(min(pular, max(0, w.getnframes() - 1)))
                    while escritos < alvo:
                        dados = w.readframes(min(TAXA, alvo - escritos))
                        if not dados:
                            break
                        out.writeframes(dados)
                        escritos += len(dados) // 4
            while escritos < alvo:
                n = min(TAXA, alvo - escritos)
                out.writeframes(b"\x00\x00\x00\x00" * n)
                escritos += n


def limites_fala(wav: Path, dur: float) -> tuple[float, float]:
    """Acha onde a fala começa e termina (ignora silêncio no começo/fim)."""
    try:
        r = subprocess.run([FFMPEG, "-hide_banner", "-nostdin", "-i", str(wav), "-af",
                            "silencedetect=noise=-38dB:d=0.25", "-f", "null", "-"],
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300, **SP)
        ini_s = [float(x) for x in re.findall(r"silence_start:\s*([\d.]+)", r.stderr)]
        fim_s = [float(x) for x in re.findall(r"silence_end:\s*([\d.]+)", r.stderr)]
        ini, fim = 0.0, dur
        if ini_s and ini_s[0] <= 0.05 and fim_s:
            ini = fim_s[0]
        if ini_s and len(ini_s) > len(fim_s):
            fim = ini_s[-1]
        if fim - ini < 0.5:
            return 0.0, dur
        return ini, fim
    except Exception:
        return 0.0, dur


def achar_ffmpeg():
    exe = ".exe" if IS_WIN else ""
    if os.environ.get("FABRICA_FFMPEG") and Path(os.environ["FABRICA_FFMPEG"]).exists():   # 3.4: o do celular
        return str(os.environ["FABRICA_FFMPEG"]), str(os.environ.get("FABRICA_FFPROBE") or "ffprobe")
    cands: list[Path] = [BASE / "ffmpeg" / "bin" / f"ffmpeg{exe}", BASE / "ffmpeg" / f"ffmpeg{exe}"]
    if (BASE / "ffmpeg").exists():
        cands += sorted((BASE / "ffmpeg").glob(f"*/bin/ffmpeg{exe}"))
    w = shutil.which("ffmpeg")
    if w:
        cands.append(Path(w))
    if IS_WIN:
        la = Path(os.environ.get("LOCALAPPDATA", r"C:\Users\Default\AppData\Local"))
        cands.append(la / "Microsoft" / "WinGet" / "Links" / "ffmpeg.exe")
        pk = la / "Microsoft" / "WinGet" / "Packages"
        if pk.exists():
            cands += sorted(pk.glob("*FFmpeg*/*/bin/ffmpeg.exe"), reverse=True)
        cands += [Path(r"C:\ffmpeg\bin\ffmpeg.exe"),
                  Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "ffmpeg" / "bin" / "ffmpeg.exe"]
    for c in cands:
        try:
            if c.exists():
                pr = c.with_name("ffprobe" + exe)
                if pr.exists():
                    return str(c), str(pr)
                pw = shutil.which("ffprobe")
                if pw:
                    return str(c), pw
        except OSError:
            continue
    return None


def garantir_ffmpeg() -> None:
    global FFMPEG, FFPROBE
    achado = achar_ffmpeg()
    if not achado and IS_WIN and shutil.which("winget"):
        msg("\nO FFmpeg (o motor que monta os vídeos) não está instalado.", "aviso")
        if perguntar("Instalar agora automaticamente pelo winget? [S/n] ").strip().lower() in ("", "s", "sim", "y"):
            subprocess.run(["winget", "install", "-e", "--id", "Gyan.FFmpeg",
                            "--accept-source-agreements", "--accept-package-agreements"])
            achado = achar_ffmpeg()
    if not achado:
        raise ErroUsuario(
            "FFmpeg não encontrado.\n"
            "   Opção 1: no PowerShell rode:  winget install -e --id Gyan.FFmpeg\n"
            "   Opção 2: baixe o 'ffmpeg-release-essentials.zip' em https://www.gyan.dev/ffmpeg/builds/\n"
            "            e extraia dentro da pasta 'ffmpeg' ao lado do Fabrica.bat.")
    FFMPEG, FFPROBE = achado


def ffmpeg_tem_legendas() -> bool:
    try:
        r = subprocess.run([FFMPEG, "-hide_banner", "-filters"], capture_output=True, text=True, timeout=30, **SP)
        return re.search(r"\ssubtitles\s", r.stdout) is not None
    except Exception:
        return False


# ======================================================================
#  Dependências Python
# ======================================================================
def _pip(pacotes: list[str], silencioso: bool = False) -> bool:
    cmd = [sys.executable, "-m", "pip", "install", "--upgrade", "--disable-pip-version-check"]
    if silencioso:
        cmd += ["-q", "--retries", "1", "--timeout", "8"]     # sem internet, desiste rápido
    r = subprocess.run(cmd + pacotes, **SP)
    if r.returncode != 0:
        r = subprocess.run(cmd + ["--user"] + pacotes, **SP)
    try:
        import site
        site.addsitedir(site.getusersitepackages())
    except Exception:
        pass
    importlib.invalidate_caches()
    return r.returncode == 0


def garantir_dependencias() -> None:
    if CONGELADO or ANDROID:          # 3.4: tudo já vem dentro do programa; o edge-tts se atualiza sozinho
        try:
            import fabrica_pacotes as FPK
            FPK.usar_edge_tts_novo()
            threading.Thread(target=FPK.atualizar_edge_tts, daemon=True).start()
        except Exception as e:  # noqa: BLE001
            registrar_falha("atualizar edge-tts", e)
        return
    faltam = []
    for mod, pac in (("PIL", "pillow"), ("edge_tts", "edge-tts")):
        try:
            importlib.import_module(mod)
        except ImportError:
            faltam.append(pac)
    if faltam:
        msg(f"Instalando componentes (só na primeira vez): {', '.join(faltam)} ...", "info")
        try:
            importlib.import_module("pip")
        except ImportError:
            subprocess.run([sys.executable, "-m", "ensurepip", "--upgrade"], **SP)
        if not _pip(faltam):
            raise ErroUsuario("não consegui instalar " + ", ".join(faltam) + ". Verifique a internet e tente de novo.")
        (P_CACHE / "ultima_atualizacao.txt").write_text(time.strftime("%Y-%m-%d"), encoding="utf-8")
        return
    marca = P_CACHE / "ultima_atualizacao.txt"
    if not marca.exists() or time.time() - marca.stat().st_mtime > 3 * 86400:
        msg("Verificando atualização do edge-tts (a Microsoft muda o serviço às vezes)...", "fraco")
        _pip(["edge-tts"], silencioso=True)
        marca.write_text(time.strftime("%Y-%m-%d"), encoding="utf-8")


# ======================================================================
#  Rede
# ======================================================================
def http_json(url: str, headers: dict | None = None, dados: bytes | None = None, timeout: int = 40):
    req = urllib.request.Request(url, data=dados, headers={"User-Agent": UA, **(headers or {})})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def baixar(url: str, destino: Path, headers: dict | None = None, tentativas: int = 3) -> Path:
    if destino.exists() and destino.stat().st_size > 0:
        return destino
    destino.parent.mkdir(parents=True, exist_ok=True)
    tmp = destino.with_name(destino.name + ".part")
    erro = None
    for t in range(tentativas):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, **(headers or {})})
            with urllib.request.urlopen(req, timeout=90) as r, open(tmp, "wb") as f:
                shutil.copyfileobj(r, f, 1024 * 256)
            tmp.replace(destino)
            return destino
        except Exception as e:  # noqa: BLE001
            erro = e
            time.sleep(1.5 * (t + 1))
    raise RuntimeError(f"falha ao baixar ({erro})")


# ======================================================================
#  Narração
# ======================================================================
_UFS = {"AC": "Acre", "AL": "Alagoas", "AP": "Amapá", "AM": "Amazonas", "BA": "Bahia", "CE": "Ceará",
        "DF": "Distrito Federal", "ES": "Espírito Santo", "GO": "Goiás", "MA": "Maranhão", "MT": "Mato Grosso",
        "MS": "Mato Grosso do Sul", "MG": "Minas Gerais", "PA": "Pará", "PB": "Paraíba", "PR": "Paraná",
        "PE": "Pernambuco", "PI": "Piauí", "RJ": "Rio de Janeiro", "RN": "Rio Grande do Norte",
        "RS": "Rio Grande do Sul", "RO": "Rondônia", "RR": "Roraima", "SC": "Santa Catarina", "SP": "São Paulo",
        "SE": "Sergipe", "TO": "Tocantins"}
_ROMANOS = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100}
_ORD_M = ["", "primeiro", "segundo", "terceiro", "quarto", "quinto", "sexto", "sétimo", "oitavo", "nono", "décimo",
          "décimo primeiro", "décimo segundo", "décimo terceiro", "décimo quarto", "décimo quinto", "décimo sexto"]
_NOMES_FEM = {"elizabeth", "elisabeth", "isabel", "maria", "catarina", "vitoria", "ana", "leopoldina", "joana",
              "margarida", "beatriz", "cristina", "carlota", "amelia", "teresa", "luisa", "rainha", "princesa"}
_MOEDAS = {"US$": ("dólar", "dólares"), "R$": ("real", "reais"), "€": ("euro", "euros"), "£": ("libra", "libras")}


def _romano(s: str) -> int:
    tot = 0
    for i, ch in enumerate(s):
        v = _ROMANOS.get(ch, 0)
        tot += -v if i + 1 < len(s) and _ROMANOS.get(s[i + 1], 0) > v else v
    return tot


_SOBRE = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁻⁺", "0123456789-+")
_SUB = str.maketrans("₀₁₂₃₄₅₆₇₈₉", "0123456789")
_LETRA_FALADA = {"A": "á", "B": "bê", "C": "cê", "D": "dê", "E": "é", "F": "éfe", "G": "gê", "H": "agá", "I": "i",
                 "J": "jota", "K": "cá", "L": "éle", "M": "ême", "N": "êne", "O": "ó", "P": "pê", "Q": "quê", "R": "érre",
                 "S": "ésse", "T": "tê", "U": "u", "V": "vê", "W": "dáblio", "X": "xis", "Y": "ípsilon", "Z": "zê"}
_ELEMENTOS = set("H He Li Be B C N O F Ne Na Mg Al Si P S Cl Ar K Ca Ti Cr Mn Fe Co Ni Cu Zn Br Kr Ag Sn I Xe Pt Au Hg "
                 "Pb Rn Ra U Pu".split())
# unidade -> (singular, plural); só depois de um número (ou de "mil", "milhões"...)
_UNIDADES_CIENCIA = [
    (r"km²|km2", ("quilômetro quadrado", "quilômetros quadrados")),
    (r"cm²|cm2", ("centímetro quadrado", "centímetros quadrados")),
    (r"m²|m2", ("metro quadrado", "metros quadrados")),
    (r"m/s²|m/s2", ("metro por segundo ao quadrado", "metros por segundo ao quadrado")),
    (r"km/s", ("quilômetro por segundo", "quilômetros por segundo")),
    (r"m/s", ("metro por segundo", "metros por segundo")),
    (r"cm³|cm3", ("centímetro cúbico", "centímetros cúbicos")),
    (r"km³", ("quilômetro cúbico", "quilômetros cúbicos")),
    (r"m³|m3", ("metro cúbico", "metros cúbicos")),
    (r"kWh", ("quilowatt-hora", "quilowatts-hora")),
    (r"GHz", ("gigahertz", "gigahertz")), (r"MHz", ("megahertz", "megahertz")), (r"kHz", ("quilohertz", "quilohertz")),
    (r"Hz", ("hertz", "hertz")),
    (r"GW", ("gigawatt", "gigawatts")), (r"MW", ("megawatt", "megawatts")), (r"kW", ("quilowatt", "quilowatts")),
    (r"W", ("watt", "watts")), (r"kV", ("quilovolt", "quilovolts")), (r"V", ("volt", "volts")),
    (r"kJ", ("quilojoule", "quilojoules")), (r"J", ("joule", "joules")), (r"N", ("newton", "newtons")),
    (r"mg", ("miligrama", "miligramas")), (r"g", ("grama", "gramas")), (r"ml|mL", ("mililitro", "mililitros")),
    (r"L", ("litro", "litros")), (r"ms", ("milissegundo", "milissegundos")), (r"min", ("minuto", "minutos")),
    (r"h", ("hora", "horas")), (r"s", ("segundo", "segundos")), (r"UA", ("unidade astronômica", "unidades astronômicas")),
    (r"nm", ("nanômetro", "nanômetros")), (r"µm|μm", ("micrômetro", "micrômetros")), (r"m", ("metro", "metros")),
]


def _soletrar_formula(tok: str) -> str | None:
    """"H₂O" / "CO2" -> "agá 2 ó" / "cê ó 2" (só quando o pedaço é mesmo uma fórmula química)."""
    t = tok.translate(_SUB)
    partes = re.findall(r"([A-Z][a-z]?)(\d*)", t)
    if not partes or "".join(a + b for a, b in partes) != t or not any(b for _a, b in partes):
        return None
    if any(a not in _ELEMENTOS for a, _b in partes) or (len(partes) < 2 and t not in ("O2", "N2", "H2", "O3")):
        return None
    out = []
    for sim, n in partes:
        out.append(" ".join(_LETRA_FALADA.get(ch.upper(), ch) for ch in sim))
        if n:
            out.append(n)
    return " ".join(out)


def _expoente(e: str) -> str:
    e = e.translate(_SOBRE).replace("−", "-").strip()
    if e.startswith("-"):
        return "menos " + e[1:].lstrip()
    return e.lstrip("+")


# ---------------------------------------------------------------- 3.1: números simples
_ESCALAS = ((10 ** 33, "decilhão", "decilhões"), (10 ** 30, "nonilhão", "nonilhões"),
            (10 ** 27, "octilhão", "octilhões"), (10 ** 24, "septilhão", "septilhões"),
            (10 ** 21, "sextilhão", "sextilhões"), (10 ** 18, "quintilhão", "quintilhões"),
            (10 ** 15, "quatrilhão", "quatrilhões"), (10 ** 12, "trilhão", "trilhões"),
            (10 ** 9, "bilhão", "bilhões"), (10 ** 6, "milhão", "milhões"))
_SUP_NUM = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁻", "0123456789-")
_RE_QUALIF = re.compile(r"(quase|cerca de|mais de|menos de|uns|umas|aproximadamente|por volta de|perto de|em torno de|"
                        r"até|acima de|abaixo de|pouco mais de|pouco menos de)\s*$", re.I)


def _arredondar(v: float, sentido: str = "") -> tuple[float, str]:
    """Arredonda para 1 algarismo (se o erro for pequeno) ou 2: (valor, "quase" | "mais de" | "").
    sentido: "baixo" (para "mais de ...") ou "cima" (para "quase ...") quando o texto já diz isso."""
    if v <= 0:
        return v, ""
    e = math.floor(math.log10(v))
    r = v
    for sig in (1, 2):
        passo = 10 ** (e - sig + 1)
        if sentido == "baixo":
            r = math.floor(v / passo) * passo
        elif sentido == "cima":
            r = math.ceil(v / passo) * passo
        else:
            r = round(v / passo) * passo
        if r > 0 and abs(r - v) / v <= (0.08 if sig == 1 else 0.05):
            break
    if abs(r - v) < 1e-9 * v:
        return v, ""
    return r, ("quase" if r > v else "mais de")


def _fmt_num(x: float) -> str:
    """1700 -> "1.700"; 1.5 -> "1,5"; 300 -> "300"."""
    if abs(x - round(x)) < 1e-9:
        return f"{int(round(x)):,}".replace(",", ".")
    return f"{x:.1f}".replace(".", ",")


def _falar_grande(r: float) -> tuple[str, bool]:
    """O número arredondado escrito do jeito simples: (texto, usa_escala) — "1.700", "6 mil", "300 mil",
    "150 milhões", "1,4 nonilhão". usa_escala: milhão para cima (pede "de" antes de um nome)."""
    for base, um, varios in _ESCALAS:
        if r >= base:
            m = r / base
            return f"{_fmt_num(m)} {um if m < 2 else varios}", True
    if r >= 10_000 or (r >= 1000 and r % 1000 == 0):
        return f"{_fmt_num(r / 1000)} mil", False
    return _fmt_num(r), False


def simplificar_roteiro(r: "Roteiro") -> int:
    """Aplica simplificar_numeros nas falas e no que a lousa escreve (título e destaque). Devolve quantas mudaram."""
    n = 0
    for c in r.cenas:
        novo = simplificar_numeros(c.texto)
        if novo != c.texto:
            c.texto, n = novo, n + 1
        m = re.match(r"^(\s*(?:lousa|giz)\s*:)(.*)$", c.midia or "", re.I | re.S)
        if m and "|" in m.group(2):
            partes = m.group(2).split("|")
            for i in (0, 2):
                if i < len(partes):
                    partes[i] = simplificar_numeros(partes[i])
            c.midia = m.group(1) + "|".join(partes)
    return n


def simplificar_numeros(texto: str) -> str:
    """3.1: números longos arredondados e ditos de um jeito simples, na fala e na legenda:
    1.670 km/h -> quase 1.700 km/h · 5.778 graus -> quase 6 mil graus · 149.600.000 km -> quase 150 milhões de km
    · 1,4 x 10^30 kg -> 1,4 nonilhão de kg. Anos (1999), datas, números pequenos e os já redondos ficam iguais."""
    t = texto or ""

    def troca(m: re.Match, valor: float, ini: int) -> str:
        antes = t[max(0, ini - 24):ini]
        q_antes = _RE_QUALIF.search(antes)
        sentido = ""
        if q_antes:
            w = q_antes.group(1).lower()
            sentido = "baixo" if w.startswith(("mais", "acima", "pouco mais")) else (
                "cima" if w.startswith(("quase", "menos", "abaixo", "até", "pouco menos")) else "")
        r, q = _arredondar(valor, sentido)
        txt, escala = _falar_grande(r)
        moeda = m.group("moeda") or ""
        ast, ast2 = m.group("ast") or "", m.group("ast2") or ""
        num = f"{ast}{moeda}{' ' if moeda and not moeda.endswith(' ') else ''}{txt}{ast2}" if moeda else \
            f"{ast}{txt}{ast2}"
        depois = t[m.end():m.end() + 12]
        if escala and re.match(r"\s+(?!de\b|d[aoe]s?\b|e\b|ou\b|a\b)[A-Za-zÀ-ú°ºµ]", depois):
            num += " de"                                      # "150 milhões de km", "1,4 nonilhão de kg"
        return f"{q} {num}" if (q and not q_antes) else num

    def cientifica(m: re.Match) -> str:
        try:
            mant = float(m.group("m").replace(".", "").replace(",", "."))
            exp = int(m.group("e").translate(_SUP_NUM).replace("−", "-").replace(" ", ""))
        except ValueError:
            return m.group(0)
        if exp < 4 or exp > 35 or mant <= 0:
            return m.group(0)
        return troca(m, mant * 10 ** exp, m.start())

    t = re.sub(r"(?P<ast>\*)?(?P<moeda>(?:R\$|US\$|€|£)\s?)?(?<![\w.,])(?P<m>\d+(?:,\d+)?)\s*[x×*·]\s*10\s*"
               r"(?:\^\s*\(?(?P<e>[-−]?\d+)\)?|(?P<e2>[⁰¹²³⁴⁵⁶⁷⁸⁹⁻]+))(?P<ast2>\*(?!\w))?",
               lambda m: cientifica(_com_e(m)), t)

    def inteiro(m: re.Match) -> str:
        bruto = m.group("n")
        if bruto.startswith("0"):
            return m.group(0)
        if "." not in bruto and 1000 <= int(bruto.split(",")[0]) <= 2100 and "," not in bruto:
            return m.group(0)                                 # um ano (1999, 2026)
        v = float(bruto.replace(".", "").replace(",", "."))
        if v < 1000:
            return m.group(0)
        return troca(m, v, m.start())

    t = re.sub(r"(?P<ast>\*)?(?P<moeda>(?:R\$|US\$|€|£)\s?)?(?<![\w.,/:-])(?P<n>\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d{4,}(?:,\d+)?)"
               r"(?![\w/:-]|[.,]\d)(?P<ast2>\*(?!\w))?", inteiro, t)
    return t


def _com_e(m: re.Match) -> re.Match:
    """(o expoente pode vir como ^30 ou ³⁰: o grupo "e" fica sempre preenchido)"""
    class _M:
        def __init__(self, m: re.Match) -> None:
            self._m = m

        def group(self, k: Any = 0) -> Any:
            if k == "e":
                return self._m.group("e") or self._m.group("e2")
            return self._m.group(k)

        def start(self, *a: Any) -> int:
            return self._m.start(*a)

        def end(self, *a: Any) -> int:
            return self._m.end(*a)
    return _M(m)  # type: ignore[return-value]


def _falar_ciencia(t: str) -> str:
    """3.0: notação científica, expoentes, temperatura, unidades e fórmulas do jeito que se fala no Brasil
    ("1,4×10³⁰" -> "1,4 vezes 10 elevado a 30"; "200 °C" -> "200 graus Celsius"; "H₂O" -> "agá 2 ó").
    Roda antes de tirar os símbolos (o "°" e o "×" sumiam ou viravam "multiplicação" e "sobrescrito")."""
    t = t.replace("−", "-").replace("·", "×").replace("⋅", "×")
    t = re.sub(r"(^|[\s(])[‐‑‒–](?=\d)", r"\1-", t)            # "‑200 °C" (hífen sem quebra/traço como sinal de menos)
    t = re.sub(r"\bE\s?=\s?mc(?:²|\^2|2)", "é igual a ême cê ao quadrado", t)
    sup = "⁰¹²³⁴⁵⁶⁷⁸⁹⁻⁺"
    exp = rf"(?:\^\s?\(?([-+]?\s?\d+)\)?|\*\*\s?([-+]?\d+)|([{sup}]+))"
    # 1,4 × 10³⁰  |  3x10^8  |  6,02 * 10^23
    t = re.sub(rf"(\d[\d.,]*)\s?[×xX*]\s?10\s?{exp}",
               lambda m: f"{m.group(1)} vezes 10 elevado a {_expoente(m.group(2) or m.group(3) or m.group(4))}", t)
    def _dez(m: re.Match) -> str:                    # 3.3: 10² = "dez ao quadrado", 10³ = "dez ao cubo"
        e = _expoente(m.group(1) or m.group(2) or m.group(3))
        return {"2": "10 ao quadrado", "3": "10 ao cubo"}.get(e.strip(), f"10 elevado a {e}")
    t = re.sub(rf"\b10\s?{exp}", _dez, t)
    # temperatura (antes de o "°" sumir junto com os emojis)
    escalas = {"C": "", "F": " Fahrenheit"}          # 3.3: "50 °C" = "cinquenta graus" (o Celsius fica subentendido)
    t = re.sub(r"(\d)\s?(?:[°º˚]\s?([CF])\b|([℃℉]))",
               lambda m: f"{m.group(1)} graus" + (escalas[m.group(2)] if m.group(2) else
                                                  ("" if m.group(3) == "℃" else " Fahrenheit")), t)
    t = re.sub(r"\b(\d{1,2})\s?°(?=\s+(?:lugar|colocad|andar|ano|dia|vez|turno|tempo|m[eê]s|semestre|bimestre|"
               r"trimestre|s[eé]rie|per[ií]odo|etapa|fase|rodada|edi[cç][aã]o|volume|cap[ií]tulo|grau|ato)\w*)",
               r"\1º", t, flags=re.I)                                  # "1° lugar" escrito com o grau: é "primeiro"
    t = re.sub(r"(\d)\s?[°˚](?![\w])", r"\1 graus", t)          # 90° (o "º" de 1º lugar fica: é "primeiro")
    t = re.sub(r"(^|(?<![\d,.])\s|\()-(?=\d)", r"\1menos ", t)       # -40 -> menos 40 (1939-1945 fica)
    t = re.sub(r"(\d)\s?±\s?(?=\d)", r"\1 mais ou menos ", t)
    t = re.sub(r"(^|\s)[~≈]\s?(?=\d)", r"\1cerca de ", t)
    t = re.sub(r"√\s?(\d[\d.,]*)", r"raiz de \1", t)
    # unidades com expoente e outras unidades da ciência (as de uma letra só com espaço: "10 s", não "anos 90s")
    num = r"((?<![\d.,])\d[\d.,]*|\bmil|\b(?:milh|bilh|trilh)(?:ões|ão))"
    for un, (sing, plur) in _UNIDADES_CIENCIA:
        def _u(m, sing=sing, plur=plur, curta=len(un.split("|")[0]) == 1):
            if curta and not m.group(2):
                return m.group(0)
            um = m.group(1) == "1" and "de" not in m.group(2)
            return m.group(1) + " " + (sing if um else plur)
        t = re.sub(num + r"(\s?(?:de\s)?)(?:" + un + r")(?![\w²³/])", _u, t)
    # x², 2³, 5⁴ (o que sobrou de expoente)
    t = re.sub(r"([A-Za-z0-9)])([²³])(?![⁰¹²³⁴⁵⁶⁷⁸⁹])", lambda m: m.group(1) + (" ao quadrado" if m.group(2) == "²"
                                                                                else " ao cubo"), t)
    t = re.sub(rf"([A-Za-z0-9)])([{sup}]+)", lambda m: f"{m.group(1)} elevado a {_expoente(m.group(2))}", t)
    # fórmulas químicas
    t = re.sub(r"\b[A-Z][A-Za-z0-9₀-₉]{0,11}\b", lambda m: _soletrar_formula(m.group(0)) or m.group(0), t)
    t = t.translate(_SUB)
    # contas
    t = re.sub(r"(\d)\s?[×xX]\s?(\d)", r"\1 vezes \2", t)
    t = re.sub(r"(\d)\s?÷\s?(\d)", r"\1 dividido por \2", t)
    t = re.sub(r"(\d)\s?\+\s?(\d)", r"\1 mais \2", t)
    t = re.sub(r"(\d|\w)\s?=\s?(?=[\w(])", r"\1 igual a ", t)
    for fr, nome in (("1/2", "um meio"), ("1/3", "um terço"), ("2/3", "dois terços"), ("1/4", "um quarto"),
                     ("3/4", "três quartos"), ("1/10", "um décimo")):
        t = re.sub(rf"(?<![\d/]){re.escape(fr)}(?![\d/])", nome, t)
    t = re.sub(r"(?<![\d/.,])(\d{1,2})/(\d{1,2})/(\d{2,4})(?![\d/])", _data, t)  # 3.3: 12/05/1999
    t = re.sub(r"(?<![\d/.,])(\d{1,3})/(\d{1,4})(?![\d/])", _fracao, t)      # 3.3: 1/6, 5/8, 1/100...
    t = re.sub(r"(\d)\s?[x×]\s+(?=[A-Za-zÀ-ú])", r"\1 vezes ", t)               # 3.3: "3 x maior", "3 × maior"
    t = re.sub(r"(?<![\w:])(\d{1,2})\s?h\s?(\d{2})(?:\s?min)?\b", _hora, t)        # 3.3: 14h30, 9h15
    t = re.sub(r"(?<![\w:])(\d{1,2})\s?h\b(?!\d)", _hora, t)                      # 3.3: 7h, 14h
    t = re.sub(r"(?<![\w:])([01]?\d|2[0-3]):([0-5]\d)\s?h?\b", _hora, t)            # 3.3: 14:30
    return t


_DENOM = {2: ("meio", "meios"), 3: ("terço", "terços"), 4: ("quarto", "quartos"), 5: ("quinto", "quintos"),
          6: ("sexto", "sextos"), 7: ("sétimo", "sétimos"), 8: ("oitavo", "oitavos"), 9: ("nono", "nonos"),
          10: ("décimo", "décimos"), 100: ("centésimo", "centésimos"), 1000: ("milésimo", "milésimos")}


_MESES = ("", "janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro",
          "novembro", "dezembro")


def _data(m: re.Match) -> str:
    """3.3: 12/05/1999 = "doze de maio de mil novecentos e noventa e nove"."""
    d, mes, ano = int(m.group(1)), int(m.group(2)), m.group(3)
    if not (1 <= d <= 31 and 1 <= mes <= 12):
        return m.group(0)
    a = int(ano) + (2000 if len(ano) == 2 and int(ano) < 50 else 1900 if len(ano) == 2 else 0)
    return f"{'primeiro' if d == 1 else d} de {_MESES[mes]} de {a}"


def _fracao(m: re.Match) -> str:
    """3.3: "1/6" = "um sexto"; "5/8" = "cinco oitavos"; 11/12... = "onze doze avos". "12/05" (data) = "doze de
    maio"; "24/7" = "24 por 7"."""
    a, b = int(m.group(1)), int(m.group(2))
    if not 0 < a < b:
        if 1 <= a <= 31 and 1 <= b <= 12:
            return f"{'primeiro' if a == 1 else a} de {_MESES[b]}"
        return f"{a} por {b}"
    if b in _DENOM:
        sing, plur = _DENOM[b]
        return f"{por_extenso(a)} {sing if a == 1 else plur}"
    if 11 <= b <= 20:
        return f"{por_extenso(a)} {por_extenso(b)} avos"
    return m.group(0)


def _hora(m: re.Match) -> str:
    """3.3: 14h30 = "catorze e trinta"; 7h = "sete horas"; 0h = "meia-noite"; 12h = "meio-dia"."""
    h = int(m.group(1))
    mi = int(m.group(2)) if m.lastindex and m.lastindex >= 2 and m.group(2) else 0
    if h > 24 or mi > 59:
        return m.group(0)
    if mi == 0:
        if h in (0, 24):
            return "meia-noite"
        if h == 12:
            return "meio-dia"
        return f"{por_extenso_genero(h, 'horas')} {'hora' if h == 1 else 'horas'}"
    return f"{por_extenso_genero(h, 'horas')} e {por_extenso(mi)}"


def texto_para_fala(texto: str) -> str:
    """Deixa o texto do jeito que a voz lê bem (a legenda continua mostrando o texto original)."""
    t = _falar_ciencia(texto.replace("*", ""))           # *ênfase* é só para a legenda
    t = remover_emojis(t)
    t = re.sub(r"\s+", " ", t).strip()
    mult = r"(?:\s?(milhões|milhão|milhoes|milhao|bilhões|bilhão|bilhoes|bilhao|trilhões|trilhão|mil)\b)?"

    def moeda(m):
        sing, plur = _MOEDAS[m.group(1)]
        num, grande = m.group(2), m.group(3)
        if grande:
            return f"{num} {grande} {plur}" if grande == "mil" else f"{num} {grande} de {plur}"
        return f"{num} {sing if num in ('1', '1,00') else plur}"
    t = re.sub(r"(US\$|R\$|€|£)\s?(\d[\d.,]*\d|\d)" + mult, moeda, t)
    q = r"(\d|\bmil|ões|ão)"                         # "10 km", "10 mil km", "2 milhões de km"
    for un, nome in ((r"km²|km2", "quilômetros quadrados"), (r"m²|m2", "metros quadrados"),
                     (r"km/h", "quilômetros por hora"), (r"km", "quilômetros"), (r"kg", "quilos"),
                     (r"cm", "centímetros"), (r"mm", "milímetros")):
        t = re.sub(q + r"(\s?(?:de\s)?)(?:" + un + r")(?![\w²/])", lambda m, n=nome: m.group(1) + m.group(2).rstrip()
                   + (" " if not m.group(2).strip() else " ") + n, t)
    t = re.sub(r"(\d)\s?[º°]\s?C\b", r"\1 graus", t)
    t = re.sub(r"(\d)\s?%", r"\1 por cento", t)
    t = re.sub(r"\b(\d{3,4})\s?[-–—]\s?(\d{2,4})\b", r"\1 a \2", t)          # 1939-1945
    t = re.sub(r"(?<![\d,])(\d+(?: vírgula \d+|,\d+)?)\s?[–—]\s?(?=\d)", r"\1 a ", t)  # 3.0: "10–20 km" (com traço)
    t = re.sub(r"\b(\d+)x\b", r"\1 vezes", t)
    t = re.sub(r"\bn[º°]\s?", "número ", t, flags=re.I)
    t = re.sub(r"\ba\.\s?C\.", "antes de Cristo", t)
    t = re.sub(r"\bd\.\s?C\.", "depois de Cristo", t)
    t = re.sub(r"\bE\.?T\.?(?=\W|$)", "é tê", t)
    t = re.sub(r"\bEUA\b", "Estados Unidos", t)
    t = re.sub(r"\bDr\.\s", "doutor ", t)
    t = re.sub(r"\bDra\.\s", "doutora ", t)
    t = re.sub(r"\bSr\.\s", "senhor ", t)
    t = re.sub(r"\bSra\.\s", "senhora ", t)
    t = re.sub(r"\b(I{1,3})\s+Guerra\s+Mundial", lambda m: ("Primeira", "Segunda", "Terceira")[len(m.group(1)) - 1]
               + " Guerra Mundial", t)
    t = re.sub(r"\b([Ss]éculo|[Ss]éc\.|[Ss]ec\.)\s*([IVXLC]+)\b", lambda m: f"século {_romano(m.group(2))}", t)

    def rei(m):
        n = _romano(m.group(2))
        if not 0 < n < len(_ORD_M):
            return m.group(0)
        o = _ORD_M[n]
        if sem_acento(m.group(1)).lower() in _NOMES_FEM:
            o = " ".join(x[:-1] + "a" if x.endswith("o") else x for x in o.split())
        return f"{m.group(1)} {o}"
    t = re.sub(r"\b([A-ZÁÉÍÓÚÂÊÔÃÕ][a-záéíóúâêôãõç]+)\s+(I{1,3}|IV|VI{0,3}|IX|XI{0,3}|XIV|XV|XVI)\b(?![\w-])", rei, t)
    t = re.sub(r",\s*(" + "|".join(_UFS) + r")\b(?![\w-])", lambda m: ", " + _UFS[m.group(1)], t)
    t = t.replace(" & ", " e ").replace("e/ou", "e ou")
    t = re.sub(r"(^|\s)\+\s?(?=\d|de\b)", r"\1mais ", t)
    # 3.0: números sem ambiguidade para qualquer voz (algumas liam "5.500" como "cinco ponto quinhentos"): o ponto
    # de milhar sai e a vírgula decimal vira "vírgula" (a voz continua concordando "duas pessoas", "duzentas...")
    t = re.sub(r"(?<![\d.,])(\d{1,3}(?:\.\d{3})+),(\d+)(?![\d]|[.,]\d)",
               lambda m: m.group(1).replace(".", "") + " vírgula " + m.group(2), t)          # 12.345,6
    t = re.sub(r"(?<![\d.,])(\d{1,3}(?:\.\d{3})+)(?![\d]|[.,]\d)", lambda m: m.group(1).replace(".", ""), t)
    t = re.sub(r"(?<![\d.,])(\d+),(\d+)(?![\d]|[.,]\d)", r"\1 vírgula \2", t)
    t = numeros_falados(t)                     # 3.1: a voz recebe os números já por extenso (sem embolar)
    return re.sub(r"\s+", " ", t).strip()


_texto_tts = texto_para_fala      # nome antigo (usado pela prévia de vozes)


def fala_por_extenso(texto: str) -> str:
    """3.3: a fala com os números e símbolos de número escritos como a voz lê ("2000" vira "dois mil", "3x" vira
    "três vezes", "1/6" vira "um sexto"), para a legenda mostrar o mesmo que a voz fala. Só os trechos com número
    mudam (fórmula, sigla e nome ficam como estão), e o *destaque* sai de número (nunca um número longo por extenso)."""
    if not texto or not re.search(r"\d", texto):
        return texto
    t0 = re.sub(r"\*([^*\n]*\d[^*\n]*)\*", r"\1", texto)
    orig = t0.split()
    fal = texto_para_fala(t0).split()
    if not fal:
        return t0

    def nrm(w: str) -> str:
        return _norm_pal(re.sub(r"[*_]", "", w))
    sm = difflib.SequenceMatcher(None, [nrm(w) for w in orig], [nrm(w) for w in fal], autojunk=False)
    out: list[str] = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        seg_o = orig[i1:i2]
        if tag == "equal" or not any(re.search(r"\d", w) for w in seg_o) or j2 <= j1:
            out += seg_o
            continue
        seg_f = list(fal[j1:j2])
        fim_o = re.search(r"[.,;:!?…)\]\"']+$", seg_o[-1]) if seg_o else None
        if fim_o and not seg_f[-1].endswith(fim_o.group(0)):
            seg_f[-1] = re.sub(r"[.,;:!?…]+$", "", seg_f[-1]) + fim_o.group(0)
        ini_o = re.match(r"^[(\[\"'¿¡]+", seg_o[0]) if seg_o else None
        if ini_o and not seg_f[0].startswith(ini_o.group(0)):
            seg_f[0] = ini_o.group(0) + seg_f[0]
        if seg_o and seg_o[0][:1].isupper() and seg_f[0][:1].islower():
            seg_f[0] = seg_f[0][:1].upper() + seg_f[0][1:]
        out += seg_f
    return " ".join(out)


def fala_roteiro_por_extenso(r: "Roteiro") -> int:
    """3.3: passa fala_por_extenso em todas as falas (não mexe nas linhas de tela: "> numero:", lousa, mapa, "@").
    Devolve quantas falas mudaram."""
    n = 0
    for c in r.cenas:
        novo = fala_por_extenso(c.texto)
        if novo != c.texto:
            c.texto, n = novo, n + 1
    return n


def tts_edge(texto: str, voz: str, vel: str, tom: str, destino: Path) -> list[tuple[float, float, str]]:
    import edge_tts

    async def _rodar():
        try:
            com = edge_tts.Communicate(texto, voz, rate=vel, pitch=tom, boundary="WordBoundary")
        except TypeError:   # versões antigas não têm "boundary"
            com = edge_tts.Communicate(texto, voz, rate=vel, pitch=tom)
        marcas = []
        with open(destino, "wb") as f:
            async for ch in com.stream():
                tp = ch.get("type")
                if tp == "audio":
                    f.write(ch["data"])
                elif tp in ("WordBoundary", "SentenceBoundary"):
                    a = ch["offset"] / 1e7
                    marcas.append((a, a + ch["duration"] / 1e7, ch.get("text", "")))
        return marcas

    marcas = asyncio.run(_rodar())
    if not destino.exists() or destino.stat().st_size == 0:
        raise RuntimeError("o edge-tts não devolveu áudio")
    pals = []
    for a, b, txt in sorted(marcas):
        tk = tokens(txt)
        if len(tk) == 1:
            pals.append((a, b, tk[0]))
        elif tk:
            pals.extend((x, y, t) for (x, y), t in zip(distribuir(a, b, tk), tk))
    return pals


def problema_no_audio(mp3: Path, pals: list, texto: str) -> str:
    """Confere se a narração veio inteira. Devolve o problema encontrado ("" = está tudo certo).

    A conexão com o serviço de voz às vezes cai no meio e o edge-tts entrega só o começo do áudio
    (as marcas das palavras chegam, mas o som não). Isso deixava a cena com 1 segundo e a fala cortada."""
    if not mp3.exists() or mp3.stat().st_size < 600:
        return "veio sem áudio"
    dur = duracao_midia(mp3)
    if dur <= 0.05:
        return "o áudio não abre"
    falar = [w for w in (limpar_palavra(x) for x in tokens(texto)) if re.search(r"\w", w)]
    n = len(falar)
    if pals:
        fim_marcas = max(float(b) for _a, b, _t in pals)
        if dur + 0.25 < fim_marcas:
            return f"o áudio parou em {dur:.1f}s, mas a fala ia até {fim_marcas:.1f}s"
        if n >= 4 and len(pals) < 0.75 * n:
            return f"faltaram palavras ({len(pals)} de {n})"
    if n >= 3 and dur < 0.12 * n:
        return f"áudio curto demais ({dur:.1f}s para {n} palavras)"
    return ""


def _partes_fala(t: str) -> list[str]:
    """Quebra o texto em frases (e frases longas nas vírgulas) para narrar aos pedaços."""
    frases = [x.strip() for x in re.split(r"(?<=[.!?…;])\s+", t) if x.strip()]
    out = []
    for f in frases:
        if len(f.split()) > 14 and "," in f:
            out += [x.strip() for x in re.split(r"(?<=,)\s+", f) if x.strip()]
        else:
            out.append(f)
    return out or [t]


def _juntar_mp3(partes: list[tuple[Path, list]], destino: Path, pausa: float = 0.12) -> list:
    """Junta vários mp3 (com uma pausa curta entre eles) e corrige o tempo das palavras."""
    lista = destino.with_suffix(".lista.txt")
    sil = destino.with_name(destino.stem + "_sil.mp3")
    rodar([FFMPEG, "-y", "-f", "lavfi", "-i", f"anullsrc=r=24000:cl=mono", "-t", f"{pausa:.2f}",
           "-c:a", "libmp3lame", "-b:a", "48k", sil])
    pals, desloc, linhas = [], 0.0, []
    for k, (mp3, ps) in enumerate(partes):
        if k:
            linhas.append(f"file '{sil.resolve().as_posix()}'")
            desloc += duracao_midia(sil)
        linhas.append(f"file '{mp3.resolve().as_posix()}'")
        pals += [(a + desloc, b + desloc, w) for a, b, w in ps]
        desloc += duracao_midia(mp3)
    lista.write_text("\n".join(linhas) + "\n", encoding="utf-8")
    rodar([FFMPEG, "-y", "-f", "concat", "-safe", "0", "-i", lista, "-c:a", "libmp3lame", "-b:a", "64k", destino])
    lista.unlink(missing_ok=True)
    sil.unlink(missing_ok=True)
    return pals


def motivo_elevenlabs(codigo: int, corpo: str) -> str:
    """2.2: a recusa do ElevenLabs explicada em português (o texto técnico vai para o erros.log)."""
    status, mensagem = "", ""
    try:
        d = json.loads(corpo)
        det = d.get("detail") if isinstance(d, dict) else None
        if isinstance(det, dict):
            status, mensagem = str(det.get("status") or ""), str(det.get("message") or "")
        elif isinstance(det, str):
            mensagem = det
    except Exception:  # noqa: BLE001
        mensagem = corpo[:200]
    s = (status + " " + mensagem).lower()
    if "quota" in s or "credits" in s:
        return f"os créditos do ElevenLabs deste mês acabaram ({mensagem[:140]})"
    if "unusual_activity" in s or "unusual activity" in s:
        return ("o ElevenLabs bloqueou o plano grátis desta conta por \"atividade incomum\" (acontece com VPN ou com "
                "várias contas grátis); só volta a funcionar com um plano pago")
    if "library" in s or "paid_plan" in s or "payment_required" in s or codigo == 402:
        return ("essa voz da biblioteca do ElevenLabs só pode ser usada pelo programa nos planos pagos "
                "(no plano grátis, escolha uma voz da Microsoft ou uma das vozes prontas do ElevenLabs)")
    if "voice_not_found" in s or "not found" in s or codigo == 404:
        return "essa voz não existe mais na sua conta do ElevenLabs (escolha outra em Ajustes)"
    if "invalid_api_key" in s or "api key" in s:
        return "o ElevenLabs recusou a chave (confira em Conexões)"
    if codigo == 429 or "too_many" in s or "busy" in s:
        return "o ElevenLabs está ocupado agora (muitos pedidos); tente de novo em alguns minutos"
    return f"o ElevenLabs recusou o pedido (HTTP {codigo}){': ' + mensagem[:160] if mensagem else ''}"


def explicar_erro_voz(e: BaseException) -> str:
    """2.2: o erro do serviço de voz da Microsoft (edge-tts) em português."""
    nome, txt = e.__class__.__name__, str(e)
    s = (nome + " " + txt).lower()
    if "noaudio" in s or "no audio" in s or "não devolveu áudio" in s:
        return "o serviço de voz da Microsoft não devolveu áudio"
    if "connect" in s or "timeout" in s or "getaddrinfo" in s or "network" in s or "ssl" in s:
        return "sem conexão com o serviço de voz da Microsoft (confira a internet)"
    if "403" in s or "forbidden" in s:
        return "o serviço de voz da Microsoft recusou o pedido (use \"Atualizar componentes\" em Ajustes)"
    if "voice" in s and ("invalid" in s or "not found" in s or "unknown" in s):
        return "esse nome de voz não existe no serviço da Microsoft"
    return f"{txt or nome}"


_SEM_IDIOMA: set[str] = set()        # modelos do ElevenLabs que recusaram o language_code


class VozOcupada(Exception):
    """3.0: falha passageira do serviço de voz (ocupado, instável, sem resposta): vale tentar de novo com a mesma voz."""

    def __init__(self, motivo: str, detalhes: str = ""):
        super().__init__(motivo)
        self.detalhes = detalhes


# ---------------------------------------------------------------- 3.4 (item 10): fila de chaves do ElevenLabs
CHAVES_ELEVEN = ("elevenlabs_chave", "elevenlabs_chave_2", "elevenlabs_chave_3", "elevenlabs_chave_4",
                 "elevenlabs_chave_5")
_SALDO_ELEVEN: dict[str, tuple[int, float, float]] = {}      # sha(chave) -> (créditos que restam, zera em, lido em)
_TRAVA_ELEVEN = threading.Lock()


def chaves_elevenlabs(cfg: Cfg) -> list[str]:
    """A chave principal e as reservas, na ordem (sem repetidas)."""
    out: list[str] = []
    for op in CHAVES_ELEVEN:
        k = cfg.s("narracao", op)
        if k and k not in out:
            out.append(k)
    return out


def _sem_saldo() -> dict:
    try:
        return json.loads((P_CACHE / "eleven_sem_saldo.json").read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return {}


def _marcar_sem_saldo(chave: str, zera: float = 0.0) -> None:
    """A chave acabou: fica de lado até os créditos voltarem (o dia em que o plano renova; sem saber, 6 horas)."""
    with _TRAVA_ELEVEN:
        d = {k: v for k, v in _sem_saldo().items() if float(v) > time.time()}
        d[sha(chave)] = zera if zera > time.time() else time.time() + 6 * 3600
        try:
            P_CACHE.mkdir(parents=True, exist_ok=True)
            (P_CACHE / "eleven_sem_saldo.json").write_text(json.dumps(d), encoding="utf-8")
        except OSError:
            pass
        _SALDO_ELEVEN.pop(sha(chave), None)


def saldo_elevenlabs(chave: str, fresco: bool = False) -> tuple[int, float] | None:
    """(créditos que restam, quando o plano renova), guardado por 10 minutos. None = não deu para saber (chave sem
    permissão de ler a assinatura, sem internet...)."""
    k = sha(chave)
    memo = _SALDO_ELEVEN.get(k)
    if memo and not fresco and time.time() - memo[2] < 600:
        return memo[0], memo[1]
    try:
        d = http_json("https://api.elevenlabs.io/v1/user/subscription", {"xi-api-key": chave, "Accept": "application/json"},
                      timeout=20) or {}
        resta = int(d.get("character_limit") or 0) - int(d.get("character_count") or 0)
        zera = float(d.get("next_character_count_reset_unix") or 0)
    except Exception:  # noqa: BLE001
        return None
    _SALDO_ELEVEN[k] = (resta, zera, time.time())
    return resta, zera


def _gastou_eleven(chave: str, n: int) -> None:
    memo = _SALDO_ELEVEN.get(sha(chave))
    if memo:
        _SALDO_ELEVEN[sha(chave)] = (memo[0] - n, memo[1], memo[2])


def ordem_chaves_eleven(cfg: Cfg, precisa: int) -> list[str]:
    """3.4 (item 10): as chaves na ordem de uso. Fica de fora a que acabou (até renovar) e a que está acabando
    (o saldo não dá para este pedaço da narração); a primeira com saldo vai na frente."""
    fora = _sem_saldo()
    vivas = [c for c in chaves_elevenlabs(cfg) if float(fora.get(sha(c), 0)) <= time.time()]
    boas, incertas = [], []
    for c in vivas:
        s = saldo_elevenlabs(c) if len(vivas) > 1 else None
        if s is None:
            incertas.append(c)
        elif s[0] >= precisa:
            boas.append(c)
        else:
            _marcar_sem_saldo(c, s[1])           # está acabando: passa para a próxima já
    return boas + incertas


def _ler_cache_json(nome: str) -> dict:
    try:
        d = json.loads((P_CACHE / nome).read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except Exception:  # noqa: BLE001
        return {}


def _gravar_cache_json(nome: str, d: dict) -> None:
    try:
        P_CACHE.mkdir(parents=True, exist_ok=True)
        (P_CACHE / nome).write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    except OSError:
        pass


def _voz_na_conta(chave: str, voz_id: str) -> str:
    """O id da voz na conta desta chave (uma voz da biblioteca ganha outro id quando entra em outra conta)."""
    return str(_ler_cache_json("eleven_ids.json").get(sha(chave), {}).get(voz_id) or voz_id)


def _trazer_voz(chave: str, voz_id: str) -> str:
    """3.4: põe na conta desta chave a mesma voz da biblioteca (se a Fábrica sabe de quem ela é). "" = não deu."""
    dono = str(_ler_cache_json("eleven_donos.json").get(voz_id) or "")
    if not dono:
        return ""
    try:
        nomes = _ler_cache_json("eleven_nomes.json").get("nomes") or {}
        nome = str(nomes.get(voz_id) or "") if isinstance(nomes, dict) else ""
        novo = adicionar_voz_biblioteca(chave, dono, voz_id, nome or "Voz da Fábrica")["id"]
    except Exception:  # noqa: BLE001
        return ""
    ids = _ler_cache_json("eleven_ids.json")
    ids.setdefault(sha(chave), {})[voz_id] = novo
    _gravar_cache_json("eleven_ids.json", ids)
    msg("   🔑 a voz escolhida foi adicionada também à conta da chave reserva do ElevenLabs.", "fraco")
    return novo


def _cota_ou_chave(e: ErroUsuario) -> bool:
    s = (str(e) + " " + str(getattr(e, "detalhes", ""))).lower()
    return any(k in s for k in ("quota", "créditos do elevenlabs", "credits", "invalid_api_key", "recusou a chave",
                                "unusual_activity", "atividade incomum", "http 401"))


def tts_elevenlabs(texto: str, cfg: Cfg, voz_id: str, destino: Path) -> list[tuple[float, float, str]]:
    """3.4 (item 10): tenta as chaves na ordem; quando uma acaba no meio, passa para a próxima sem parar o vídeo."""
    todas = chaves_elevenlabs(cfg)
    if not todas:
        raise ErroUsuario("para narrar com o ElevenLabs, cole a chave em Conexões (ou volte para a voz da "
                          "Microsoft na aba Voz).")
    ordem = ordem_chaves_eleven(cfg, len(texto) + 50)
    if not ordem:
        raise ErroUsuario(f"os créditos de todas as {len(todas)} chave(s) do ElevenLabs acabaram (voltam quando o "
                          "plano renovar)")
    ultimo: ErroUsuario | None = None
    for n, chave in enumerate(ordem):
        try:
            try:
                pals = _tts_elevenlabs_chave(texto, cfg, _voz_na_conta(chave, voz_id), destino, chave)
            except ErroUsuario as e:
                # a voz da biblioteca está só na conta da 1ª chave: a Fábrica põe a mesma voz nesta conta
                novo = _trazer_voz(chave, voz_id) if "não existe mais na sua conta" in str(e) else ""
                if not novo:
                    raise
                pals = _tts_elevenlabs_chave(texto, cfg, novo, destino, chave)
            _gastou_eleven(chave, len(texto))
            if n and len(todas) > 1:
                msg(f"   🔑 ElevenLabs: usando a chave reserva {todas.index(chave) + 1}.", "fraco")
            return pals
        except ErroUsuario as e:
            ultimo = e
            if not _cota_ou_chave(e):
                raise
            s = saldo_elevenlabs(chave, fresco=True)
            _marcar_sem_saldo(chave, s[1] if s else 0.0)
            if n + 1 < len(ordem):
                msg(f"   🔑 a chave {todas.index(chave) + 1} do ElevenLabs acabou ({e}); passando para a próxima…",
                    "aviso")
    raise ultimo or ErroUsuario("os créditos do ElevenLabs acabaram")


def _tts_elevenlabs_chave(texto: str, cfg: Cfg, voz_id: str, destino: Path,
                          chave: str) -> list[tuple[float, float, str]]:
    modelo = cfg.s("narracao", "elevenlabs_modelo", "eleven_multilingual_v2") or "eleven_multilingual_v2"
    if not chave:
        raise ErroUsuario("para narrar com o ElevenLabs, cole a chave em Conexões (ou volte para a voz da "
                          "Microsoft na aba Voz).")
    if not voz_id:
        raise ErroUsuario("escolha a voz do ElevenLabs na aba Voz (ou volte para a voz da Microsoft).")
    url = (f"https://api.elevenlabs.io/v1/text-to-speech/{urllib.parse.quote(voz_id)}"
           f"/with-timestamps?output_format=mp3_44100_128")
    pedido = {"text": texto, "model_id": modelo}
    if modelo not in _SEM_IDIOMA:
        pedido["language_code"] = "pt"          # 3.0: português (os modelos que não usam ignoram)
    corpo = json.dumps(pedido).encode("utf-8")
    try:
        dados = http_json(url, {"xi-api-key": chave, "Content-Type": "application/json",
                                "Accept": "application/json"}, dados=corpo, timeout=180)
    except urllib.error.HTTPError as e:
        detalhe = e.read().decode("utf-8", errors="replace")[:600]
        if e.code in (400, 422) and "language" in detalhe.lower() and "language_code" in pedido:
            _SEM_IDIOMA.add(modelo)               # este modelo não aceita o idioma: pede de novo sem ele
            return _tts_elevenlabs_chave(texto, cfg, voz_id, destino, chave)
        if e.code in (429, 500, 502, 503, 504) or "too_many" in detalhe or "busy" in detalhe.lower():
            # 3.0: ocupado ou instável: o narrar() tenta de novo com a MESMA voz (antes trocava a voz na hora)
            raise VozOcupada(motivo_elevenlabs(e.code, detalhe), f"HTTP {e.code} voz={voz_id}: {detalhe}") from e
        raise ErroUsuario(motivo_elevenlabs(e.code, detalhe), detalhes=f"HTTP {e.code} voz={voz_id}: {detalhe}")
    except urllib.error.URLError as e:
        raise VozOcupada("sem conexão com o ElevenLabs (confira a internet)", str(e)) from e
    except (TimeoutError, ConnectionError, OSError) as e:
        raise VozOcupada("o ElevenLabs demorou para responder", f"{e.__class__.__name__}: {e}") from e
    destino.write_bytes(base64.b64decode(dados["audio_base64"]))
    al = dados.get("alignment") or dados.get("normalized_alignment") or {}
    chars = al.get("characters") or []
    ini = al.get("character_start_times_seconds") or []
    fim = al.get("character_end_times_seconds") or []
    pals, atual, a0, b0 = [], "", None, None
    for c, x, y in zip(chars, ini, fim):
        if c.isspace():
            if atual:
                pals.append((a0, b0, atual))
            atual, a0 = "", None
            continue
        if a0 is None:
            a0 = x
        atual += c
        b0 = y
    if atual:
        pals.append((a0, b0, atual))
    return pals


def vozes_elevenlabs(chave: str) -> list[dict]:
    """Vozes da conta do ElevenLabs: [{id, nome, desc, previa, tipo, pt}]."""
    try:
        d = http_json("https://api.elevenlabs.io/v1/voices", {"xi-api-key": chave, "Accept": "application/json"}, timeout=25)
    except urllib.error.HTTPError as e:
        if e.code in (401, 403):
            raise ErroUsuario("o ElevenLabs recusou a chave (confira em Conexões).")
        raise
    out = []
    for v in (d or {}).get("voices", []):
        lab = {str(k).lower(): str(x) for k, x in (v.get("labels") or {}).items() if x}
        desc = ", ".join(x for x in (lab.get("gender"), lab.get("age"), lab.get("accent"),
                                     lab.get("descriptive") or lab.get("description"), lab.get("use_case")) if x)
        texto = " ".join([desc, v.get("name") or "", json.dumps(v.get("verified_languages") or [])]).lower()
        ver = [x for x in (v.get("verified_languages") or []) if isinstance(x, dict)]
        br = any(sotaque_brasil(x) for x in ver) or any(x in texto for x in ("brazil", "brasil", "pt-br"))
        out.append({"id": v.get("voice_id") or "", "nome": v.get("name") or "?", "desc": desc,
                    "previa": v.get("preview_url") or "", "tipo": v.get("category") or "",
                    "pt": any(x in texto for x in ("portug", "brazil", "brasil", "pt-br", '"pt"')), "br": br})
    out = [v for v in out if v["id"]]
    try:
        _guardar_nomes_eleven(out)
    except Exception:  # noqa: BLE001
        pass
    return out


_PLANO_ELEVEN: dict = {}


def plano_elevenlabs(chave: str) -> str:
    """O plano da conta do ElevenLabs ("free", "starter"...), guardado por 1 hora. "" se não deu para saber."""
    k = sha(chave)
    memo = _PLANO_ELEVEN.get(k)
    if memo and time.time() - memo[1] < 3600:
        return memo[0]
    try:
        d = http_json("https://api.elevenlabs.io/v1/user/subscription", {"xi-api-key": chave, "Accept": "application/json"},
                      timeout=20)
        plano = str((d or {}).get("tier") or "")
    except Exception:  # noqa: BLE001 — chave sem a permissão de ler a assinatura: só não mostra o aviso
        plano = ""
    _PLANO_ELEVEN[k] = (plano, time.time())
    return plano


def sotaque_brasil(info: dict) -> bool:
    """3.0: a voz (ou o idioma verificado dela) é do português do Brasil?"""
    txt = " ".join(str(info.get(k) or "") for k in ("locale", "accent", "language")).lower()
    return "pt-br" in txt or "brazil" in txt or "brasil" in txt


def biblioteca_elevenlabs(chave: str, busca: str = "", genero: str = "", idade: str = "", pagina: int = 0) -> dict:
    """2.1: vozes em português da biblioteca do ElevenLabs (as que a comunidade compartilha)."""
    q = {"page_size": 30, "page": max(0, int(pagina)), "language": "pt", "sort": "usage_character_count_1y",
         "include_custom_rates": "false"}
    if busca.strip():
        q["search"] = busca.strip()[:60]
    if genero in ("male", "female", "neutral"):
        q["gender"] = genero
    if idade in ("young", "middle_aged", "old"):
        q["age"] = idade

    def buscar(qq: dict) -> dict:
        try:
            return http_json("https://api.elevenlabs.io/v1/shared-voices?" + urllib.parse.urlencode(qq),
                             {"xi-api-key": chave, "Accept": "application/json"}, timeout=25) or {}
        except urllib.error.HTTPError as e:
            if e.code in (401, 403):
                raise ErroUsuario("o ElevenLabs recusou a chave (confira em Conexões).")
            raise
    # 3.0: só vozes com sotaque do Brasil (o sotaque vem da voz: uma voz de Portugal fala "de lá" no vídeo)
    d = buscar({**q, "locale": "pt-BR"})
    if not (d.get("voices") or []) and int(q["page"]) == 0:
        d = buscar(q)                          # o filtro não devolveu nada: mostra as de português, marcadas
    out = []
    for v in (d or {}).get("voices") or []:
        if not v.get("voice_id") or not v.get("public_owner_id"):
            continue
        ver = [x for x in (v.get("verified_languages") or []) if isinstance(x, dict) and str(x.get("language", "")) == "pt"]
        if ver and not any(sotaque_brasil(x) for x in ver):
            continue                           # 3.0: português de Portugal (ou de outro lugar): fica de fora
        previa = next((x.get("preview_url") for x in ver if x.get("preview_url")), "") or v.get("preview_url") or ""
        sotaque = next((x.get("accent") or x.get("locale") for x in ver if x.get("accent") or x.get("locale")), "") or \
            v.get("accent") or v.get("locale") or ""
        gen = {"male": "masculina", "female": "feminina", "neutral": "neutra"}.get(str(v.get("gender") or ""), "")
        desc = ", ".join(x for x in (gen, str(v.get("age") or "").replace("_", " "), str(sotaque),
                                     str(v.get("descriptive") or ""), str(v.get("use_case") or "").replace("_", " ")) if x)
        out.append({"dono": v["public_owner_id"], "id": v["voice_id"], "nome": v.get("name") or "?", "desc": desc,
                    "sobre": (v.get("description") or "")[:200], "previa": previa,
                    "gratis": bool(v.get("free_users_allowed", True)), "na_conta": bool(v.get("is_added_by_user")),
                    "usos": int(v.get("cloned_by_count") or 0)})
    return {"vozes": out, "mais": bool((d or {}).get("has_more")), "total": int((d or {}).get("total_count") or 0)}


def adicionar_voz_biblioteca(chave: str, dono: str, voz_id: str, nome: str) -> dict:
    """Põe uma voz da biblioteca na conta (precisa estar na conta para narrar). Devolve {id, nome}."""
    if not re.fullmatch(r"[A-Za-z0-9]{6,80}", dono or "") or not re.fullmatch(r"[A-Za-z0-9]{6,40}", voz_id or ""):
        raise ErroUsuario("voz inválida.")
    nome = re.sub(r"\s+", " ", nome or "").strip()[:40] or "Voz da biblioteca"
    url = f"https://api.elevenlabs.io/v1/voices/add/{dono}/{voz_id}"
    try:
        d = http_json(url, {"xi-api-key": chave, "Content-Type": "application/json", "Accept": "application/json"},
                      dados=json.dumps({"new_name": nome}).encode("utf-8"), timeout=30)
    except urllib.error.HTTPError as e:
        corpo = e.read().decode("utf-8", errors="replace")[:600]
        if e.code in (401, 403) and "permission" not in corpo.lower():
            raise ErroUsuario("o ElevenLabs recusou a chave (confira em Conexões).")
        if "limit" in corpo.lower() or "slots" in corpo.lower():
            raise ErroUsuario("a sua conta do ElevenLabs chegou no limite de vozes. Apague uma voz que você não usa "
                              "em elevenlabs.io > My Voices e tente de novo.")
        if "free" in corpo.lower() or "subscription" in corpo.lower() or "tier" in corpo.lower():
            raise ErroUsuario("essa voz não está liberada no seu plano do ElevenLabs. Escolha outra.")
        raise ErroUsuario(f"o ElevenLabs não deixou adicionar a voz (HTTP {e.code}): {corpo[:160]}")
    novo = str((d or {}).get("voice_id") or voz_id)
    try:
        _guardar_nomes_eleven([{"id": novo, "nome": nome, "pt": True}])
    except Exception:  # noqa: BLE001
        pass
    donos = _ler_cache_json("eleven_donos.json")        # 3.4: para pôr a mesma voz nas contas das chaves reserva
    donos[voz_id] = dono
    donos[novo] = dono
    _gravar_cache_json("eleven_donos.json", donos)
    return {"id": novo, "nome": nome}


def voz_elevenlabs_padrao(cfg: Cfg) -> str:
    """Sem voz escolhida: usa uma voz da conta (de preferência em português) e avisa no registro."""
    chave = cfg.s("narracao", "elevenlabs_chave")
    if not chave:
        return ""
    memo = P_CACHE / "eleven_voz.json"
    try:
        d = json.loads(memo.read_text(encoding="utf-8"))
        if d.get("chave") == sha(chave) and d.get("id"):
            return d["id"]
    except Exception:  # noqa: BLE001
        pass
    vozes = vozes_elevenlabs(chave)
    if not vozes:
        return ""
    v = next((x for x in vozes if x["pt"]), None) or next((x for x in vozes if x["tipo"] == "premade"), vozes[0])
    msg(f"   ℹ nenhuma voz do ElevenLabs escolhida; usando \"{v['nome']}\" (troque na aba Voz).", "fraco")
    memo.parent.mkdir(parents=True, exist_ok=True)
    memo.write_text(json.dumps({"chave": sha(chave), "id": v["id"], "nome": v["nome"]}), encoding="utf-8")
    return v["id"]


# ---------------------------------------------------------------- vozes favoritas e voz aleatória (1.7)
_RE_VOZ_EDGE = re.compile(r"^[a-z]{2,3}-[A-Za-z]{2,4}-\w+$")


def _ler_json_cache(nome: str, padrao):
    try:
        return json.loads((P_CACHE / nome).read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return padrao


def _gravar_json_cache(nome: str, dados) -> None:
    alvo = P_CACHE / nome
    alvo.parent.mkdir(parents=True, exist_ok=True)
    tmp = alvo.with_suffix(".tmp")
    tmp.write_text(json.dumps(dados, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(alvo)


def _guardar_nomes_eleven(vozes: list[dict]) -> None:
    """Guarda id -> nome das vozes do ElevenLabs (para mostrar as favoritas e o nome da voz sorteada)."""
    d = _ler_json_cache("eleven_nomes.json", {})
    if not isinstance(d, dict):
        d = {}
    nomes = d.get("nomes") if isinstance(d.get("nomes"), dict) else {}
    pt = set(d.get("pt") or [])
    for v in vozes:
        nomes[v["id"]] = v["nome"]
        (pt.add if v.get("pt") else pt.discard)(v["id"])
    conta = [v["id"] for v in vozes] if len(vozes) > 1 else sorted(set(d.get("conta") or []) | {v["id"] for v in vozes})
    _gravar_json_cache("eleven_nomes.json", {"nomes": nomes, "pt": sorted(pt), "conta": conta})


def nomes_eleven() -> dict[str, str]:
    d = _ler_json_cache("eleven_nomes.json", {})
    return dict(d.get("nomes") or {}) if isinstance(d, dict) else {}


def nome_voz(ref: str) -> str:
    """"pt-BR-AntonioNeural" -> "Antonio";  "eleven:ID" -> o nome da voz na sua conta."""
    ref = (ref or "").strip()
    if not ref:
        return ""
    if ref == "propria":
        return "sua narração"
    if ref.startswith("eleven:"):
        vid = ref[7:]
        return (nomes_eleven().get(vid) or (f"voz {vid[:6]}…" if vid else "voz padrão")) + " (ElevenLabs)"
    curto = re.sub(r"^[a-z]{2,3}-[A-Za-z]{2,4}-", "", ref).replace("Neural", "")
    return curto.replace("Multilingual", " (multilíngue)").strip() or ref


def favoritas(cfg: Cfg) -> list[str]:
    """Vozes marcadas com a estrela: "pt-BR-AntonioNeural" (Microsoft) ou "eleven:<id>" (ElevenLabs)."""
    out: list[str] = []
    for x in re.split(r"[,;\s]+", cfg.s("narracao", "favoritas", "")):
        x = x.strip()
        if x and (x.startswith("eleven:") and len(x) > 7 or _RE_VOZ_EDGE.match(x)) and x not in out:
            out.append(x)
    return out


def _vozes_edge_ptbr() -> list[str]:
    lista = _ler_json_cache("vozes_edge.json", {}).get("vozes") or VOZES_PADRAO
    return [v["nome"] for v in lista if str(v.get("local", "")).startswith("pt-BR")] or \
        [v["nome"] for v in VOZES_PADRAO]


def pool_aleatorio(cfg: Cfg) -> tuple[list[str], str]:
    """Vozes que podem ser sorteadas e de onde vieram ("favoritas" | "todas")."""
    tem_eleven = bool(chaves_elevenlabs(cfg))                       # 3.4: a principal ou uma reserva
    favs = [x for x in favoritas(cfg) if not x.startswith("eleven:") or tem_eleven]
    if len(favs) >= 2:
        return favs, "favoritas"
    if (cfg.s("narracao", "motor", "edge") or "edge").lower() == "elevenlabs":
        if not tem_eleven:
            return [], "todas"
        d = _ler_json_cache("eleven_nomes.json", {})
        ids = [i for i in (d.get("pt") or []) if i in (d.get("conta") or [])] or list(d.get("conta") or [])
        return [f"eleven:{i}" for i in ids], "todas"
    return _vozes_edge_ptbr(), "todas"


def sortear_voz(cfg: Cfg) -> str | None:
    """Sorteia a voz do próximo vídeo. Funciona como uma sacola: passa por todas antes de repetir
    e nunca repete a do vídeo anterior."""
    import random
    pool, _origem = pool_aleatorio(cfg)
    if len(pool) < 2:
        return None
    marca = sha("|".join(sorted(pool)))
    d = _ler_json_cache("sorteio_vozes.json", {})
    d = d if isinstance(d, dict) else {}
    ultima = str(d.get("ultima") or "")
    restantes = [x for x in (d.get("restantes") or []) if x in pool] if d.get("pool") == marca else []
    if not restantes:
        restantes = list(pool)
        random.shuffle(restantes)
        if restantes[0] == ultima:
            restantes.append(restantes.pop(0))
    escolha = restantes.pop(0)
    try:
        _gravar_json_cache("sorteio_vozes.json", {"pool": marca, "restantes": restantes, "ultima": escolha})
    except OSError:
        pass
    return escolha


def copiar_cfg(cfg: Cfg) -> Cfg:
    cp = configparser.ConfigParser(interpolation=None, inline_comment_prefixes=None,
                                   comment_prefixes=(";", "#"), strict=False)
    cp.read_dict({sec: dict(cfg.cp.items(sec, raw=True)) for sec in cfg.cp.sections()})
    return Cfg(cp)


def cfg_com_voz(cfg: Cfg, ref: str) -> Cfg:
    """Cópia da configuração narrando com a voz `ref` (o config.ini não muda)."""
    novo = copiar_cfg(cfg)
    if not novo.cp.has_section("narracao"):
        novo.cp.add_section("narracao")
    if ref.startswith("eleven:"):
        novo.cp.set("narracao", "motor", "elevenlabs")
        novo.cp.set("narracao", "elevenlabs_voz_id", ref[7:])
    else:
        novo.cp.set("narracao", "motor", "edge")
        novo.cp.set("narracao", "voz", ref)
    return novo


def voz_do_video(r: Roteiro, cfg: Cfg) -> str:
    """A voz que vai narrar este roteiro (no formato das favoritas)."""
    if achar_narracao_propria(r):
        return "propria"
    voz_edge = bool(_RE_VOZ_EDGE.match(r.voz or ""))
    if (cfg.s("narracao", "motor", "edge") or "edge").lower() == "elevenlabs":
        vid = (r.voz if r.voz and not voz_edge else "") or cfg.s("narracao", "elevenlabs_voz_id") or \
            str(_ler_json_cache("eleven_voz.json", {}).get("id") or "")
        return f"eleven:{vid}"
    return (r.voz if voz_edge else "") or cfg.s("narracao", "voz", "pt-BR-AntonioNeural") or "pt-BR-AntonioNeural"


# 2.1: o que dá para ajustar só para os vídeos animados (aba "Vídeos animados" de Ajustes). Fica no config.ini,
# seção [visual_hipoteticos], como "estilo.cor_destaque = verde", e vale por cima do preset da parte.
CAMPOS_POR_PARTE = ("estilo.estilo_legenda", "estilo.fonte", "estilo.cor_destaque", "estilo.cor_enfase",
                    "estilo.palavras_por_legenda", "estilo.tamanho_legenda", "estilo.maiusculas",
                    "estilo.palavra_chave_sozinha", "estilo.legenda_animada", "estilo.legenda_fixa", "estilo.enfase_numeros",
                    "estilo.altura_legenda_fixa", "estilo.palavra_falada_destaque", "estilo.palavras_chave_destaque",
                    "estilo.cor_legenda", "estilo.contorno_legenda", "estilo.sombra_legenda", "estilo.fundo_legenda",
                    "estilo.texto_nome", "estilo.tamanho_nome", "estilo.cor_nome", "estilo.bolinha_nome",
                    "estilo.tamanho_bolinha", "estilo.contorno_nome", "estilo.sombra_nome", "estilo.fundo_nome",
                    "estilo.distancia_nome",
                    "estilo.barra_progresso", "audio.volume_musica", "audio.volume_efeitos_extras",
                    "audio.abaixar_musica")          # 3.4 (item 5): a música na fala pode ser diferente nos animados


PARTES_ANIMADAS = ("hipoteticos", "ciencia", "historias")     # 3.4.2: cada uma com a sua aba em Ajustes


def parte_visual(modo: object) -> str:
    """3.4.2: a parte de Ajustes do visual (preset, ajustes próprios e música): fatos, hipoteticos, ciencia ou
    historias — cada parte animada tem os seus (antes a Ciência e as Histórias usavam os do E se...?)."""
    return modo_valido(modo)


def secao_da_parte(modo: str) -> str:
    return f"visual_{parte_visual(modo)}"           # 3.4.2: [visual_hipoteticos], [visual_ciencia], [visual_historias]


def ajustes_da_parte(cfg: Cfg, modo: str) -> dict[str, str]:
    """Os ajustes guardados só para a parte (por cima do preset dela)."""
    sec = secao_da_parte(modo)
    if not cfg.cp.has_section(sec):
        return {}
    return {k: v for k, v in cfg.cp.items(sec) if k in CAMPOS_POR_PARTE}


def cfg_do_modo(cfg: Cfg, modo: str) -> Cfg:
    """2.0: cada parte pode ter o seu preset de edição ([modos] preset_fatos / preset_hipoteticos).
    Devolve uma cópia da configuração com o visual daquele preset (o config.ini não muda).
    2.1: e, por cima, os ajustes feitos só para a parte (aba "Vídeos animados").
    3.4.2: cada parte animada tem a sua aba (E se...?, Ciência e Histórias), com o preset e os ajustes dela."""
    proprio = ajustes_da_parte(cfg, modo)
    base = _cfg_preset_do_modo(cfg, modo)
    if not proprio:
        return base
    novo = copiar_cfg(base) if base is cfg else base
    for k, v in proprio.items():
        sec, ch = k.split(".", 1)
        if not novo.cp.has_section(sec):
            novo.cp.add_section(sec)
        novo.cp.set(sec, ch, str(v))
    return novo


def _cfg_preset_do_modo(cfg: Cfg, modo: str) -> Cfg:
    parte = parte_visual(modo)                                           # 3.4.2: o preset de cada parte
    chave = f"preset_{parte}" if cfg.cp.has_option("modos", f"preset_{parte}") else f"preset_{parte_do_modo(modo)}"
    nome = cfg.s("modos", chave, "")
    if not nome:
        return cfg
    try:
        import fabrica_presets
        vals = fabrica_presets.valores_de(nome)
    except Exception:  # noqa: BLE001
        vals = None
    if not vals:
        msg(f"   ℹ o preset \"{nome}\" desta parte não existe mais: usei o visual de Ajustes.", "fraco")
        return cfg
    novo = copiar_cfg(cfg)
    for k, v in vals.items():
        sec, ch = k.split(".", 1)
        if not novo.cp.has_section(sec):
            novo.cp.add_section(sec)
        novo.cp.set(sec, ch, str(v))
    msg(f"   🎨 preset da parte {MODOS[parte_visual(modo)]['curto']}: {nome}", "fraco")
    return novo


def aplicar_opcoes_cenas(cfg: Cfg) -> None:
    """3.6/3.7: as chaves das cenas animadas (o motor das cenas lê antes de montar e de desenhar)."""
    try:
        import fabrica_cenas as FC
        FC.ROTULOS[0] = cfg.b("elenco", "nomes_nos_desenhos", True)
        FC.ACOES_VIVAS[0] = cfg.b("elenco", "acoes_entre_coisas", True)
        FC.PESSOAS_VIVAS[0] = cfg.b("elenco", "pessoas_desenhadas", True)
        FC.ANIMAR[0] = cfg.b("elenco", "cenas_animadas", True)
        FC.ENCAIXAR[0] = cfg.b("elenco", "encaixe_logico", True)                 # 3.8
        FC.TRANSICAO_SUAVE[0] = cfg.b("elenco", "transicao_suave", True)
    except Exception:  # noqa: BLE001
        pass


def cfg_do_video(r: Roteiro, cfg: Cfg) -> Cfg:
    """Com a voz aleatória ligada, cada vídeo sai com uma voz sorteada (roteiro com VOZ: no topo
    ou com narração gravada por você continua igual). 2.0: e com o preset da parte (modo) do roteiro.
    3.7: nas Histórias, o narrador escolhido em Ajustes > Histórias (vazio = a voz da narração)."""
    cfg = cfg_do_modo(cfg, r.modo)
    aplicar_opcoes_cenas(cfg)
    narrador = cfg.s("historias", "voz_narrador", "") if e_historia(r.modo) else ""
    if narrador and not r.voz and not achar_narracao_propria(r):       # 3.7: o narrador das histórias
        cfg = cfg_com_voz(cfg, narrador)
        tom = cfg.s("historias", "tom_narrador", "")
        if tom:
            cfg.cp.set("narracao", "tom", tom)
        msg(f"   🎙 narrador das histórias: {nome_voz(narrador)}", "fraco")
    if e_historia(r.modo) and not r.velocidade:          # 3.3 (item 42): nas Histórias, a voz mais calma
        vel = (cfg.s("historias", "velocidade_voz", "-8%") or "").strip()
        if vel:
            cfg = copiar_cfg(cfg)
            if not cfg.cp.has_section("narracao"):
                cfg.cp.add_section("narracao")
            cfg.cp.set("narracao", "velocidade", vel)
    if not cfg.b("narracao", "voz_aleatoria", False) or r.voz or achar_narracao_propria(r) or narrador:
        return cfg
    ref = sortear_voz(cfg)
    if not ref:
        msg("   ℹ voz aleatória ligada, mas há menos de 2 vozes para sortear (marque favoritas na aba Voz).",
            "fraco")
        return cfg
    msg(f"   🎲 voz sorteada: {nome_voz(ref)}", "fraco")
    return cfg_com_voz(cfg, ref)


def registrar_voz_usada(nome_video: str, ref: str) -> None:
    d = _ler_json_cache("vozes_usadas.json", {})
    d = d if isinstance(d, dict) else {}
    d.pop(nome_video, None)
    d[nome_video] = {"voz": ref, "quando": time.strftime("%Y-%m-%d %H:%M")}
    for velho in list(d)[:-600]:
        d.pop(velho, None)
    _gravar_json_cache("vozes_usadas.json", d)


def voz_usada(nome_video: str) -> str:
    d = _ler_json_cache("vozes_usadas.json", {})
    item = d.get(nome_video) if isinstance(d, dict) else None
    return str(item.get("voz") or "") if isinstance(item, dict) else ""


def descrever_voz(motor: str, voz: str, vel: str = "", tom: str = "") -> str:
    """2.2: "Antonio da Microsoft (tom +16Hz, velocidade +10%)" | "Rafael (ElevenLabs)"."""
    if motor == "elevenlabs":
        return nome_voz("eleven:" + voz) if voz else "do ElevenLabs"
    extra = ", ".join(x for x in ((f"tom {tom}" if tom and tom not in ("+0Hz", "0Hz") else ""),
                                  (f"velocidade {vel}" if vel and vel not in ("+0%", "0%") else "")) if x)
    return f"{nome_voz(voz) or voz} da Microsoft" + (f" ({extra})" if extra else "")


def narrar(texto: str, motor: str, r: Roteiro, cfg: Cfg) -> tuple[Path, list]:
    t = texto_para_fala(texto)
    voz_edge = bool(re.match(r"^[a-z]{2,3}-[A-Za-z]{2,4}-\w+", r.voz or ""))   # ex.: pt-BR-AntonioNeural
    if motor == "elevenlabs":
        voz = (r.voz if r.voz and not voz_edge else "") or cfg.s("narracao", "elevenlabs_voz_id") \
            or voz_elevenlabs_padrao(cfg)
        chave = f"el|{voz}|{cfg.s('narracao', 'elevenlabs_modelo')}|{t}"
        vel = tom = ""
    else:
        voz = (r.voz if voz_edge else "") or cfg.s("narracao", "voz", "pt-BR-AntonioNeural") or "pt-BR-AntonioNeural"
        vel = norm_pct(r.velocidade or cfg.s("narracao", "velocidade", "+0%"))
        tom = norm_hz(r.tom or cfg.s("narracao", "tom", "+0Hz"))
        chave = f"edge|{voz}|{vel}|{tom}|{t}"
    base = P_CACHE / "voz" / sha(chave)
    base.parent.mkdir(parents=True, exist_ok=True)
    mp3, js = base.with_suffix(".mp3"), base.with_suffix(".json")
    if mp3.exists() and js.exists() and mp3.stat().st_size > 0:
        try:
            pals = [tuple(x) for x in json.loads(js.read_text(encoding="utf-8"))]
            if not problema_no_audio(mp3, pals, t):
                return mp3, pals
        except Exception:  # noqa: BLE001
            pass
        mp3.unlink(missing_ok=True)          # narração antiga cortada: faz de novo
        js.unlink(missing_ok=True)

    def gerar(texto_: str, destino: Path) -> list:
        if motor == "elevenlabs":
            return tts_elevenlabs(texto_, cfg, voz, destino)
        return tts_edge(texto_, voz, vel, tom, destino)

    def tentar(texto_: str, destino: Path, vezes: int) -> list | None:
        nonlocal ultimo
        for tentativa in range(vezes):
            checar_cancelamento()
            try:
                pals_ = gerar(texto_, destino)
                ultimo = problema_no_audio(destino, pals_, texto_)
                if not ultimo:
                    return pals_
            except ErroUsuario:
                raise
            except Exception as e:  # noqa: BLE001
                ultimo = explicar_erro_voz(e) if motor != "elevenlabs" else (str(e) or e.__class__.__name__)
                brutos.append(f"{e.__class__.__name__}: {e} {getattr(e, 'detalhes', '')}".strip())
            destino.unlink(missing_ok=True)
            if not quieto():
                time.sleep((3.0 if motor == "elevenlabs" else 1.5) * (tentativa + 1))
            else:
                time.sleep(0.6)
        return None

    ultimo = ""
    brutos: list[str] = []
    calado = quieto()                  # prévia: duas tentativas (não deixa a tela esperando muito)
    pals = tentar(t, mp3, 2 if calado else 4)       # 3.0: o ElevenLabs também tenta 4 vezes (a mesma voz)
    if pals is None and motor != "elevenlabs" and len(t.split()) > 3 and not calado:
        # plano B: narra frase por frase e junta (pedaços menores quase nunca falham)
        pedacos = []
        for i, parte in enumerate(_partes_fala(t)):
            dst = base.with_name(f"{base.name}_p{i}.mp3")
            ps = tentar(parte, dst, 3)
            if ps is None:
                pedacos = []
                break
            pedacos.append((dst, ps))
        if pedacos:
            try:
                pals = _juntar_mp3(pedacos, mp3)
                if problema_no_audio(mp3, pals, t):
                    pals = None
            except Exception as e:  # noqa: BLE001
                ultimo, pals = str(e), None
        for dst, _ps in pedacos:
            dst.unlink(missing_ok=True)
    if pals is None:
        mp3.unlink(missing_ok=True)
        tecnico = f"voz={voz} motor={motor} rate={vel or '-'} pitch={tom or '-'} texto={t[:80]!r} " + " | ".join(brutos[-3:])
        if motor == "elevenlabs":
            raise ErroUsuario(f"a narração do ElevenLabs ({nome_voz('eleven:' + voz)}) falhou ({ultimo}).",
                              detalhes=tecnico)
        raise ErroUsuario(f"a voz {descrever_voz('edge', voz, vel, tom)} não respondeu direito ({ultimo}). Isso acontece "
                          "quando a internet oscila ou o serviço de voz da Microsoft está instável: espere 1 minuto e "
                          "tente de novo. Se continuar, use \"Atualizar componentes\" em Ajustes.", detalhes=tecnico)
    js.write_text(json.dumps(pals, ensure_ascii=False), encoding="utf-8")
    return mp3, pals


def texto_para_narrar(r: Roteiro) -> str:
    """3.10: só o que é falado no roteiro (para colar no ElevenLabs ou em outra IA de voz e gravar a narração).
    Uma fala por linha, sem as linhas de cena (>), os letreiros (@) e os comentários. O ElevenLabs cobra cada letra,
    espaço e quebra de linha: sem linha vazia, sem espaço duplo, sem tags ([laughs], <break/>) e sem quebra no fim."""
    falas = []
    for c in r.cenas:
        t = re.sub(r"\*([^*]+)\*", r"\1", str(c.texto or ""))
        t = re.sub(r"\[[^\]]{1,30}\]|<break[^>]*>", "", t)
        t = re.sub(r"\s+", " ", t).strip()
        if t and not c.sem_legenda:
            falas.append(t)
    return "\n".join(falas)


def _pdf_quebrar(texto: str, tamanho: float, largura: float) -> list[str]:
    """Quebra o texto em linhas que cabem na largura (Helvetica: ~0,52 do tamanho por letra, em média)."""
    por_linha = max(10, int(largura / (tamanho * 0.52)))
    linhas: list[str] = []
    for par in str(texto).replace("\r", "").split("\n"):
        if not par.strip():
            linhas.append("")
            continue
        atual = ""
        for pal in par.split():
            if atual and len(atual) + 1 + len(pal) > por_linha:
                linhas.append(atual)
                atual = pal
            else:
                atual = f"{atual} {pal}".strip()
        linhas.append(atual)
    return linhas


def escrever_pdf_titulo(titulo: str, descricao: str, destino: Path) -> Path:
    """3.10: um PDF simples (A4) só com o título e a descrição — sem programa extra (PDF escrito à mão).
    Os emojis saem (as fontes padrão do PDF não têm); os acentos ficam."""
    def limpo(t: str) -> str:
        return str(t or "").encode("cp1252", "ignore").decode("cp1252")

    def esc(t: str) -> bytes:
        b = t.encode("cp1252", "ignore")
        return b.replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)")

    larg, alt, margem = 595.0, 842.0, 56.0
    blocos: list[tuple[str, float, str]] = []           # (fonte, tamanho, linha)
    for li in _pdf_quebrar(limpo(titulo).strip(), 20, larg - 2 * margem):
        blocos.append(("F2", 20, li))
    blocos.append(("F1", 11, ""))
    for li in _pdf_quebrar(limpo(descricao).strip(), 11, larg - 2 * margem):
        blocos.append(("F1", 11, li))
    paginas: list[bytes] = []
    y, atual = alt - margem, []
    for fonte, tam, li in blocos:
        passo = tam * 1.45
        if y - passo < margem:
            paginas.append(b"\n".join(atual)); atual, y = [], alt - margem
        y -= passo
        if li:
            atual.append(b"BT /" + fonte.encode() + b" " + str(tam).encode() + b" Tf " +
                         f"{margem:.0f} {y:.1f}".encode() + b" Td (" + esc(li) + b") Tj ET")
    paginas.append(b"\n".join(atual))
    objs: list[bytes] = []
    n_pag = len(paginas)
    kids = " ".join(f"{5 + 2 * i} 0 R" for i in range(n_pag))
    objs.append(b"<< /Type /Catalog /Pages 2 0 R >>")
    objs.append(f"<< /Type /Pages /Kids [{kids}] /Count {n_pag} >>".encode())
    objs.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>")
    objs.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>")
    for i, cont in enumerate(paginas):
        objs.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {larg:.0f} {alt:.0f}] "
                    f"/Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> /Contents {6 + 2 * i} 0 R >>".encode())
        objs.append(b"<< /Length " + str(len(cont)).encode() + b" >>\nstream\n" + cont + b"\nendstream")
    saida = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    posicoes = []
    for i, o in enumerate(objs, 1):
        posicoes.append(len(saida))
        saida += f"{i} 0 obj\n".encode() + o + b"\nendobj\n"
    xref = len(saida)
    saida += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode()
    for pos in posicoes:
        saida += f"{pos:010d} 00000 n \n".encode()
    saida += f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_bytes(bytes(saida))
    return destino


def achar_narracao_propria(r: Roteiro) -> Path | None:
    for ext in sorted(EXT_AUD):
        for nome in (r.nome + ext, r.nome + ext.upper()):
            p = r.arquivo.with_name(nome)
            if p.exists():
                return p
    return None


def palavras_whisper(audio: Path, cfg: Cfg) -> list | None:
    try:
        from faster_whisper import WhisperModel  # type: ignore
    except ImportError:
        return None
    st = audio.stat()
    modelo = cfg.s("narracao", "whisper_modelo", "small") or "small"
    cache = P_CACHE / "whisper" / (sha(f"{audio.name}|{st.st_size}|{int(st.st_mtime)}|{modelo}") + ".json")
    if cache.exists():
        return [tuple(x) for x in json.loads(cache.read_text(encoding="utf-8"))]
    msg(f"   🎧 Whisper ({modelo}) ouvindo sua narração para sincronizar as legendas...", "fraco")
    m = WhisperModel(modelo, device="cpu", compute_type="int8")
    segs, _info = m.transcribe(str(audio), language="pt", word_timestamps=True, vad_filter=True)
    out = []
    for s in segs:
        for w in (s.words or []):
            out.append((float(w.start), float(w.end), w.word.strip()))
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    return out


def voz_do_falante(c: Cena, motor: str, r: Roteiro, cfg: Cfg) -> tuple[str, Roteiro, Cfg]:
    """2.2: cada personagem fala com a sua voz ([elenco] voz_p / voz_e / voz_n, tom_x, velocidade_x)."""
    if not c.falante and not c.narrador and (tem_elenco(r.modo) or RE_MIDIA_ELENCO.match(c.midia or "")):
        import fabrica_bonecos
        c.falante = fabrica_bonecos.falante_padrao(c, r)
    if c.falante not in ("P", "E", "N"):
        return motor, r, cfg
    q = c.falante.lower()
    ref = cfg.s("elenco", f"voz_{q}", "")
    tom = cfg.s("elenco", f"tom_{q}", "")
    vel = cfg.s("elenco", f"velocidade_{q}", "")
    if ref.startswith("eleven:"):
        return "elevenlabs", replace(r, voz=""), cfg_com_voz(cfg, ref)
    if not ref and not tom and not vel:
        return motor, r, cfg
    return ("edge" if ref else motor), replace(r, voz=ref or r.voz, tom=tom or r.tom, velocidade=vel or r.velocidade), cfg


def _voz_de(motor: str, r: Roteiro, cfg: Cfg) -> tuple[str, str, str, str]:
    """(motor, voz, velocidade, tom) que o narrar() vai usar com estes ajustes."""
    voz_edge = bool(re.match(r"^[a-z]{2,3}-[A-Za-z]{2,4}-\w+", r.voz or ""))
    if motor == "elevenlabs":
        voz = (r.voz if r.voz and not voz_edge else "") or cfg.s("narracao", "elevenlabs_voz_id") or ""
        return motor, voz, "", ""
    voz = (r.voz if voz_edge else "") or cfg.s("narracao", "voz", "pt-BR-AntonioNeural") or "pt-BR-AntonioNeural"
    return motor, voz, norm_pct(r.velocidade or cfg.s("narracao", "velocidade", "+0%")), \
        norm_hz(r.tom or cfg.s("narracao", "tom", "+0Hz"))


AVISOS_VOZ: list[str] = []          # 2.2: vozes trocadas na última produção (a prévia mostra embaixo do vídeo)


def narrar_cena(c: Cena, motor_c: str, r_c: Roteiro, cfg_c: Cfg, motor: str, r: Roteiro, cfg: Cfg, avisos: list,
                reservas: dict) -> tuple[Path, list]:
    """2.2: narra a fala da cena. Se a voz escolhida para um personagem falhar (ElevenLabs sem créditos, voz da
    biblioteca no plano grátis, Microsoft instável...), tenta outra voz, avisa no registro e segue o vídeo; só para
    se nenhuma voz funcionar, dizendo a cena, quem fala, a voz e o motivo."""
    import fabrica_elenco as FE
    quem = FE.NOME.get(c.falante, "")
    rotulo = f"cena {c.num} ({quem or 'narrador'})"
    if c.falante in reservas:                         # a voz dele já falhou neste vídeo: usa direto a que funcionou
        motor_c, r_c, cfg_c = reservas[c.falante]
    try:
        return narrar(c.texto, motor_c, r_c, cfg_c)
    except ErroUsuario as e:
        primeiro = e
    if not quem:
        # 2.2: no E se...? o narrador é coadjuvante: se a voz dele falhar, entra o Antonio (e o registro avisa).
        # Nas Curiosidades a voz do narrador é a do canal: aí o vídeo para, com o motivo.
        m0, v0, vel0, tom0 = _voz_de(motor_c, r_c, cfg_c)
        if tem_elenco(getattr(r, "modo", "")) and (m0, v0) != ("edge", "pt-BR-AntonioNeural"):
            r1, cfg1 = replace(r_c, voz="pt-BR-AntonioNeural"), cfg_com_voz(cfg_c, "pt-BR-AntonioNeural")
            try:
                res = narrar(c.texto, "edge", r1, cfg1)
            except ErroUsuario:
                res = None
            if res is not None:
                reservas[c.falante] = ("edge", r1, cfg1)
                nova = descrever_voz(*_voz_de("edge", r1, cfg1))
                aviso = (f"{rotulo}: a voz da narração ({descrever_voz(m0, v0, vel0, tom0)}) falhou: {primeiro}. "
                         f"Usei {nova} no lugar (troque a voz da narração na aba Voz).")
                if aviso not in avisos:
                    avisos.append(aviso)
                    AVISOS_VOZ.append(aviso)
                registrar_falha(rotulo + " — voz trocada", primeiro, f"voz que entrou: {nova}")
                return res
        registrar_falha(rotulo, primeiro)
        raise ErroUsuario(f"{rotulo}: {primeiro}", detalhes=getattr(primeiro, "detalhes", "")) from primeiro
    m0, v0, vel0, tom0 = _voz_de(motor_c, r_c, cfg_c)
    desc0 = descrever_voz(m0, v0, vel0, tom0)
    k = c.falante.lower()
    tom_p = cfg.s("elenco", f"tom_{k}", "")
    vel_p = cfg.s("elenco", f"velocidade_{k}", "")
    candidatos = [("edge", replace(r, voz="pt-BR-AntonioNeural", tom=tom_p or r.tom, velocidade=vel_p or r.velocidade),
                   cfg_com_voz(cfg, "pt-BR-AntonioNeural")),
                  (motor, r, cfg),
                  ("edge", replace(r, voz="pt-BR-AntonioNeural", tom="", velocidade=""),
                   cfg_com_voz(cfg, "pt-BR-AntonioNeural"))]
    tentadas = {(m0, v0, vel0, tom0)}
    erros = [f"{desc0}: {primeiro}"]
    for m1, r1, cfg1 in candidatos:
        chave = _voz_de(m1, r1, cfg1)
        if chave in tentadas:
            continue
        tentadas.add(chave)
        try:
            res = narrar(c.texto, m1, r1, cfg1)
        except ErroUsuario as e2:
            erros.append(f"{descrever_voz(*chave)}: {e2}")
            continue
        reservas[c.falante] = (m1, r1, cfg1)
        aviso = (f"{rotulo}: a voz escolhida para o {quem} ({desc0}) falhou: {primeiro}. "
                 f"Usei {descrever_voz(*chave)} no lugar (troque em Ajustes > Vídeos animados > Personagens).")
        if aviso not in avisos:
            avisos.append(aviso)                      # aparece no registro no fim da produção
            AVISOS_VOZ.append(aviso)
        registrar_falha(rotulo + " — voz trocada", primeiro, f"voz que entrou: {descrever_voz(*chave)}")
        return res
    motivo = str(primeiro) if desc0 in str(primeiro) else f"A voz do {quem} ({desc0}) falhou: {primeiro}"
    falha = ErroUsuario(f"{rotulo}: nenhuma voz funcionou. {motivo[:1].upper() + motivo[1:]}",
                        detalhes=" || ".join(erros) + " || " + getattr(primeiro, "detalhes", ""))
    registrar_falha(rotulo, falha)
    raise falha


def preparar_narracao(r: Roteiro, cfg: Cfg, trab: Path, avisos: list) -> float:
    """Gera/organiza a narração, define o tempo de cada cena e de cada palavra. Devolve a duração total."""
    fps = cfg.i("video", "fps", 30)
    spf = TAXA / fps
    import fabrica_retencao
    cauda = fabrica_retencao.cauda_final(cfg)
    propria = achar_narracao_propria(r)
    if propria:
        return _narracao_arquivo(r, cfg, trab, avisos, propria, fps, spf, cauda)

    motor = (cfg.s("narracao", "motor", "edge") or "edge").lower()
    if motor not in ("edge", "elevenlabs"):
        avisos.append(f"motor '{motor}' desconhecido; usando edge")
        motor = "edge"
    pausa = max(0.0, cfg.f("narracao", "pausa_entre_cenas", 0.2))
    enxugar = cfg.b("narracao", "cortar_silencios", True)
    reservas: dict[str, tuple] = {}            # 2.2: personagem cuja voz falhou -> a voz que entrou no lugar
    partes, F = _passada_narracao(r, cfg, trab, avisos, motor, pausa, enxugar, cauda, fps, spf, reservas)
    if reservas:
        # 3.0: a voz de alguém falhou no meio do vídeo: as falas de antes dele são refeitas com a mesma voz que
        # entrou no lugar (antes o personagem trocava de voz no meio do vídeo)
        partes, F = _passada_narracao(r, cfg, trab, avisos, motor, pausa, enxugar, cauda, fps, spf, dict(reservas))
    progresso("voz", 100, f"🎙  narração pronta ({len(r.cenas)} cenas, {F / fps:.1f}s)", fim=True)
    escrever_narracao(partes, trab / "narracao.wav")
    return F / fps


def _passada_narracao(r: Roteiro, cfg: Cfg, trab: Path, avisos: list, motor: str, pausa: float, enxugar: bool,
                      cauda: float, fps: int, spf: float, reservas: dict) -> tuple[list, int]:
    partes, F = [], 0
    for k, c in enumerate(r.cenas):
        ultima = k == len(r.cenas) - 1
        checar_cancelamento()
        progresso("voz", k / len(r.cenas) * 100, f"🎙  narração {k + 1}/{len(r.cenas)}")
        wavp, pular = None, 0
        if c.texto.strip():
            motor_c, r_c, cfg_c = voz_do_falante(c, motor, r, cfg)
            mp3, cron = narrar_cena(c, motor_c, r_c, cfg_c, motor, r, cfg, avisos, reservas)
            wavp = trab / f"voz_{c.num:03d}.wav"
            para_wav(mp3, wavp)
            dur = wav_amostras(wavp) / TAXA
            if getattr(c, "pedido_fim", "") in ("palavra", "seguir"):
                # 3.3 (item 30): o pedido do fim dura até 2,5 s (se a voz passar, acelera um pouco)
                import fabrica_pedido as FPED
                fala_dur = (max(float(b) for _a, b, _w in cron) - float(cron[0][0])) if cron else dur
                fator = FPED.acelerar_se_preciso(wavp, fala_dur)
                if fator != 1.0:
                    cron = [(a / fator, b / fator, w) for a, b, w in cron]
                    dur = wav_amostras(wavp) / TAXA
            toks = tokens(c.texto)
            corte_ini, corte_fim = 0.0, dur
            if cron and enxugar:
                corte_ini = max(0.0, min(float(cron[0][0]) - 0.06, 0.6))
                corte_fim = min(dur, max(float(b) for _a, b, _w in cron) + 0.2)
                if corte_fim - corte_ini < 0.3:
                    corte_ini, corte_fim = 0.0, dur
            cron_rel = [(a - corte_ini, b - corte_ini, w) for a, b, w in cron]
            dur = corte_fim - corte_ini
            pular = int(round(corte_ini * TAXA))
            rel = alinhar(toks, cron_rel, 0.05, max(0.1, dur - 0.05))
            pals_rel = [(a, b, t) for (a, b), t in zip(rel, toks)]
        else:
            dur, pals_rel = 1.5, []
        drama = max(0.0, float(getattr(c, "pausa", 0.0) or 0.0))      # 3.3 (item 42): a pausa dramática
        n = max(1, math.ceil((dur + (cauda if ultima else pausa) + drama) * fps - 1e-6))
        c.inicio, c.quadros, c.duracao = F / fps, n, n / fps
        c.palavras = [(c.inicio + a, c.inicio + b, t) for a, b, t in pals_rel]
        partes.append((wavp, round((F + n) * spf) - round(F * spf), pular))
        F += n
    return partes, F


def _narracao_arquivo(r, cfg, trab, avisos, audio, fps, spf, cauda) -> float:
    msg(f"   🎙  usando sua narração: {audio.name}", "info")
    wavp = trab / "voz_propria.wav"
    para_wav(audio, wavp)
    dur = wav_amostras(wavp) / TAXA
    por_cena = [tokens(c.texto) for c in r.cenas]
    todos = [t for ts in por_cena for t in ts]
    ini, fim = limites_fala(wavp, dur)
    cron = None
    try:
        cron = palavras_whisper(audio, cfg)
    except Exception as e:  # noqa: BLE001
        avisos.append(f"Whisper falhou ({e}); legendas por estimativa")
    if cron is None:
        avisos.append("legendas sincronizadas por ESTIMATIVA. Para ficarem exatas, instale o Whisper (menu, opção 6).")
    tempos = alinhar(todos, cron or [], ini, fim)
    i = 0
    for c, ts in zip(r.cenas, por_cena):
        c.palavras = [(a, b, t) for (a, b), t in zip(tempos[i:i + len(ts)], ts)]
        i += len(ts)
    # onde cada cena começa
    inicios = [0.0]
    for k in range(1, len(r.cenas)):
        ant = r.cenas[k - 1].palavras
        fim_ant = ant[-1][1] if ant else inicios[-1] + 1.0
        atual = r.cenas[k].palavras
        if atual:
            corte = atual[0][0] - 0.12
        else:
            # cena sem fala: ganha ~0,8 s antes da próxima fala (a narração gravada não tem pausa para ela)
            corte = fim_ant + 0.2
            prox = next((c.palavras[0][0] for c in r.cenas[k + 1:] if c.palavras), None)
            if prox is not None:
                corte = min(corte, prox - 0.12 - 0.8)
        corte = max(corte, inicios[-1] + 0.4)
        inicios.append(corte)
    ult_fala = max([c.palavras[-1][1] for c in r.cenas if c.palavras] + [dur])
    total_q = math.ceil((max(dur, ult_fala) + cauda) * fps)
    qs = []
    for t in inicios:
        q = int(round(t * fps))
        if qs:
            q = max(q, qs[-1] + 1)
        qs.append(min(q, total_q - (len(inicios) - len(qs))))
    qs.append(total_q)
    for k, c in enumerate(r.cenas):
        c.inicio, c.quadros = qs[k] / fps, qs[k + 1] - qs[k]
        c.duracao = c.quadros / fps
    escrever_narracao([(wavp, round(total_q * spf))], trab / "narracao.wav")
    return total_q / fps


# ======================================================================
#  Imagens e vídeos de fundo
# ======================================================================
class Contexto:
    def __init__(self):
        self.usados: set[str] = set()
        self.anterior: tuple[Path, str] | None = None
        self.avisos: list[str] = []
        self.creditos: list[str] = []
        self.ilustracoes_ia = 0
        self.conferir = False                      # a IA confere se as fotos mostram o que a frase fala
        self.conferidas = 0
        self.descartadas = 0
        self.modo = "fatos"                        # parte do vídeo (fatos ou hipoteticos): muda a cor das animações
        self.bonecos_entraram = False              # os bonecos já fizeram a entrada (só na primeira cena deles)
        self.quadro_bonecos: str | None = None     # o último desenho do quadro (para não repetir sem motivo)
        self.cena2d_anterior: Any = None           # 2.1: a última cena animada do quadro (continuidade)
        self.lugar_anterior = ""                   # 3.7: o último lugar dito (a cena sem lugar fica nele)
        self.dupla: Any = None                     # 2.2: os dois do elenco neste vídeo
        self.plano_anterior = ""                   # 2.2: lab | cena | experimento | meme (continuidade)
        self.titulo = ""                           # 2.2: o título (vai no começo dos vídeos do E se...?)
        self.lousa_abertura = False                # 2.3: a abertura tem a lousa com a logo, o título e a dupla
        self.explicando = False                    # 3.6: começa explicando: o título só aparece na recapitulação
        self.lousa: Any = None                     # 2.3: fabrica_programa.Lousa (montada na 1ª cena que usa)
        self.nome_programa = ""
        self.lousa_giz: dict = {}                  # 3.0: a lousa de perto (o que ficou escrito, onde a mão parou)


def _cache_busca(fonte: str, termos: str, func, horas: float = 720):
    arq = P_CACHE / "buscas" / (sha(f"{fonte}|{termos.lower()}") + ".json")
    if arq.exists() and time.time() - arq.stat().st_mtime < horas * 3600:
        try:
            return json.loads(arq.read_text(encoding="utf-8"))
        except Exception:
            pass
    itens = func()
    arq.parent.mkdir(parents=True, exist_ok=True)
    arq.write_text(json.dumps(itens, ensure_ascii=False), encoding="utf-8")
    return itens


def buscar_pexels_video(termos: str, chave: str) -> list[dict]:
    url = "https://api.pexels.com/videos/search?" + urllib.parse.urlencode(
        {"query": termos, "orientation": "portrait", "per_page": 15, "size": "medium"})
    dados = http_json(url, {"Authorization": chave})
    itens = []
    for v in dados.get("videos", []):
        arqs = [f for f in v.get("video_files", [])
                if f.get("link") and "mp4" in (f.get("file_type") or "")]
        if not arqs or (v.get("duration") or 0) < 2:
            continue
        melhor = sorted(arqs, key=lambda f: (0 if (f.get("height") or 0) >= 1280 else 1,
                                              abs((f.get("height") or 0) - 1920)))[0]
        autor = (v.get("user") or {}).get("name", "?")
        itens.append({"id": f"pexels-v-{v.get('id')}", "url": melhor["link"], "tipo": "vid", "previa": v.get("image") or "",
                      "credito": f"Vídeo: {autor} (Pexels) — {v.get('url', '')}"})
    return itens


def buscar_pexels_foto(termos: str, chave: str) -> list[dict]:
    url = "https://api.pexels.com/v1/search?" + urllib.parse.urlencode(
        {"query": termos, "orientation": "portrait", "per_page": 15})
    dados = http_json(url, {"Authorization": chave})
    itens = []
    for f in dados.get("photos", []):
        src = f.get("src") or {}
        orig = src.get("original")
        link = (orig.split("?")[0] + "?auto=compress&cs=tinysrgb&h=2400") if orig else src.get("large2x")
        if not link:
            continue
        itens.append({"id": f"pexels-f-{f.get('id')}", "url": link, "tipo": "img", "previa": src.get("medium") or "",
                      "credito": f"Foto: {f.get('photographer', '?')} (Pexels) — {f.get('url', '')}"})
    return itens


def _lang(termos: str) -> str:
    return "pt" if re.search(r"[ãõçáéíóúâêôà]", termos.lower()) else "en"


def buscar_pixabay_video(termos: str, chave: str) -> list[dict]:
    url = "https://pixabay.com/api/videos/?" + urllib.parse.urlencode(
        {"key": chave, "q": termos[:100], "lang": _lang(termos), "video_type": "film",
         "safesearch": "true", "per_page": 20})
    dados = http_json(url)
    itens = []
    for h in dados.get("hits", []):
        vids = h.get("videos") or {}
        cands = [vids.get(k) or {} for k in ("medium", "large", "small")]   # medium = 1080p na maioria
        escolha = (next((v for v in cands if v.get("url") and (v.get("height") or 0) >= 720), None)
                   or next((v for v in cands if v.get("url")), None))
        if not escolha or (h.get("duration") or 3) < 2:
            continue
        previa = next((v.get("thumbnail") for v in cands if v.get("thumbnail")), "")
        itens.append({"id": f"pixabay-v-{h.get('id')}", "url": escolha["url"], "tipo": "vid", "previa": previa,
                      "credito": f"Vídeo: {h.get('user', '?')} (Pixabay) — {h.get('pageURL', '')}"})
    return itens


def buscar_pixabay_foto(termos: str, chave: str) -> list[dict]:
    def consulta(orientacao: str) -> list[dict]:
        url = "https://pixabay.com/api/?" + urllib.parse.urlencode(
            {"key": chave, "q": termos[:100], "lang": _lang(termos), "image_type": "photo",
             "orientation": orientacao, "safesearch": "true", "per_page": 20})
        return http_json(url).get("hits", [])

    hits = consulta("vertical")
    if len(hits) < 3:                                    # poucas em pé? completa com as deitadas
        ids = {h.get("id") for h in hits}
        hits += [h for h in consulta("all") if h.get("id") not in ids]
    itens = []
    for h in hits:
        link = h.get("largeImageURL") or h.get("webformatURL")
        if not link:
            continue
        itens.append({"id": f"pixabay-f-{h.get('id')}", "url": link, "tipo": "img",
                      "previa": h.get("webformatURL") or h.get("previewURL") or "",
                      "credito": f"Foto: {h.get('user', '?')} (Pixabay) — {h.get('pageURL', '')}"})
    return itens


def buscar_openverse(termos: str) -> list[dict]:
    """Fotos com licença livre (Flickr, museus etc.) — não precisa de chave."""
    time.sleep(1.1)   # o acesso anônimo aceita ~1 pedido por segundo
    url = "https://api.openverse.org/v1/images/?" + urllib.parse.urlencode(
        {"q": termos, "license": "cc0,pdm,by,by-sa", "mature": "false", "page_size": 20})
    dados = http_json(url)
    itens = []
    for res in dados.get("results", []):
        w, h = res.get("width") or 0, res.get("height") or 0
        if (w and w < 600) or (h and h < 450):
            continue
        ext = (res.get("filetype") or "").lower()
        if ext and ext not in ("jpg", "jpeg", "png", "webp"):
            continue
        if not res.get("url"):
            continue
        lic = (res.get("license") or "").lower()
        nome_lic = {"cc0": "CC0 (domínio público)", "pdm": "Domínio público"}.get(
            lic, f"CC {lic.upper()} {res.get('license_version') or ''}".strip())
        titulo = (res.get("title") or "sem título")[:80]
        itens.append({"id": f"openverse-{res.get('id')}", "url": res["url"], "tipo": "img", "previa": res.get("thumbnail") or "",
                      "credito": f"Imagem: \"{titulo}\" — {res.get('creator') or 'autor desconhecido'} — "
                                 f"{nome_lic} — {res.get('provider') or res.get('source') or ''} via Openverse — "
                                 f"{res.get('foreign_landing_url') or ''}"})
    return itens


_RUIM_WIKI = re.compile(r"\b(logo|logotipo|map|mapa|flag|bandeira|coat of arms|bras[aã]o|icon|[ií]cone|"
                        r"diagram|diagrama|chart|gr[aá]fico|signature|assinatura|plan|planta|seal|selo)\b", re.I)


def buscar_wikimedia(termos: str) -> list[dict]:
    params = {"action": "query", "format": "json", "generator": "search",
              "gsrsearch": f"{termos} filetype:bitmap", "gsrnamespace": "6", "gsrlimit": "30",
              "prop": "imageinfo", "iiprop": "url|size|mime|extmetadata", "iiurlwidth": "1920",
              "iiextmetadatafilter": "Artist|LicenseShortName"}
    dados = http_json("https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode(params))
    paginas = sorted((dados.get("query") or {}).get("pages", {}).values(), key=lambda p: p.get("index", 999))
    itens = []
    for pg in paginas:
        ii = (pg.get("imageinfo") or [{}])[0]
        if ii.get("mime") not in ("image/jpeg", "image/png", "image/webp"):
            continue
        if (ii.get("width") or 0) < 600 or (ii.get("height") or 0) < 450:
            continue
        titulo = pg.get("title", "").replace("File:", "").replace("Arquivo:", "")
        if _RUIM_WIKI.search(titulo):
            continue
        meta = ii.get("extmetadata") or {}
        autor = re.sub(r"<[^>]+>", "", (meta.get("Artist") or {}).get("value", "")).strip() or "autor desconhecido"
        autor = html.unescape(re.sub(r"\s+", " ", autor))[:80]
        lic = (meta.get("LicenseShortName") or {}).get("value", "licença na página")
        link = ii.get("thumburl") or ii.get("url")
        if not link:
            continue
        previa = re.sub(r"/\d+px-", "/480px-", link) if "/thumb/" in link else link
        itens.append({"id": f"wiki-{pg.get('pageid')}", "url": link, "tipo": "img", "previa": previa,
                      "credito": f"Imagem: \"{titulo}\" — {autor} — {lic} — Wikimedia Commons — "
                                 f"{ii.get('descriptionurl', '')}"})
    return itens


def _ext_de(url: str, tipo: str) -> str:
    ext = Path(urllib.parse.urlparse(url).path).suffix.lower()
    if tipo == "vid":
        return ext if ext in EXT_VID else ".mp4"
    return ext if ext in EXT_IMG else ".jpg"


def midia_valida(p: Path, tipo: str) -> bool:
    try:
        if tipo == "img":
            from PIL import Image
            with Image.open(p) as im:
                im.load()
                return im.width >= 300 and im.height >= 300
        return duracao_midia(p) >= 0.5
    except Exception:
        return False


FONTES = {
    # nome: (chave de API no config.ini ou None, função de busca, validade do cache em horas)
    "pexels_video": ("pexels_chave", lambda t, k: buscar_pexels_video(t, k), 720),
    "pexels_foto": ("pexels_chave", lambda t, k: buscar_pexels_foto(t, k), 720),
    "pixabay_video": ("pixabay_chave", lambda t, k: buscar_pixabay_video(t, k), 23),   # regra do Pixabay: 24 h
    "pixabay_foto": ("pixabay_chave", lambda t, k: buscar_pixabay_foto(t, k), 23),
    "openverse": (None, lambda t, k: buscar_openverse(t), 720),
    "wikimedia": (None, lambda t, k: buscar_wikimedia(t), 720),
    "steam": (None, lambda t, k: __import__("fabrica_imagens").buscar_steam(t), 336),
    "wikipedia_capa": (None, lambda t, k: buscar_capa_wikipedia(t), 720),
}


def buscar_capa_wikipedia(termos: str) -> list[dict]:
    """A imagem principal do artigo da Wikipédia (capa do jogo, foto do lugar...). Serve de plano B do "jogo:"."""
    nome = termos.split("|")[0].strip()
    itens = []
    for lingua in ("en", "pt"):
        params = {"action": "query", "format": "json", "prop": "pageimages", "piprop": "original",
                  "pilicense": "any", "titles": nome, "redirects": "1"}
        try:
            d = http_json(f"https://{lingua}.wikipedia.org/w/api.php?" + urllib.parse.urlencode(params), timeout=25)
        except Exception:  # noqa: BLE001
            continue
        for pg in ((d or {}).get("query") or {}).get("pages", {}).values():
            orig = (pg.get("original") or {}).get("source")
            if orig and not orig.lower().endswith(".svg"):
                itens.append({"id": f"wpcapa-{lingua}-{pg.get('pageid')}", "url": orig, "tipo": "img", "previa": orig,
                              "credito": f"Imagem do artigo \"{pg.get('title', nome)}\" da Wikipédia ({lingua}) — "
                                         "ver a licença na página do arquivo"})
        if itens:
            break
    return itens


def obter_item(fonte: str, termos: str, idx: int, cfg: Cfg, ctx: Contexto) -> dict | None:
    if fonte not in FONTES:
        return None
    campo, func, horas = FONTES[fonte]
    chave = cfg.s("imagens", campo) if campo else ""
    if campo and not chave:
        return None
    itens = _cache_busca(fonte, termos, lambda: func(termos, chave), horas)
    livres = [it for it in itens if it["id"] not in ctx.usados]
    if not livres:
        return None
    pos = min(idx, len(livres)) - 1
    for it in livres[pos:] + livres[:pos]:
        destino = P_CACHE / "midias" / (sha(it["id"]) + _ext_de(it["url"], it["tipo"]))
        try:
            baixar(it["url"], destino)
        except Exception:
            continue
        if midia_valida(destino, it["tipo"]):
            return {**it, "arquivo": destino}
        destino.unlink(missing_ok=True)
    return None


def achar_arquivo_local(nome: str, r: Roteiro) -> Path | None:
    if not nome:
        return None
    p = Path(nome)
    cands = [p] if p.is_absolute() else [P_MIDIAS / nome, r.arquivo.parent / nome, P_MIDIAS / r.nome / nome]
    for c in cands:
        if c.exists() and c.suffix.lower() in EXT_IMG | EXT_VID:
            return c
    return None


def fundo_escuro() -> Path:
    destino = P_CACHE / "fundo_escuro.jpg"
    if destino.exists():
        return destino
    from PIL import Image, ImageOps
    g = Image.radial_gradient("L").resize((W // 2, H // 2), Image.BICUBIC)
    g = ImageOps.invert(g).point(lambda v: int(v * 0.34))
    im = ImageOps.colorize(g, black=(4, 4, 6), white=(70, 66, 80))
    ruido = Image.effect_noise((W // 2, H // 2), 18).convert("RGB")
    im = Image.blend(im, ruido, 0.06).resize((W * SUPER, H * SUPER), Image.BICUBIC)
    destino.parent.mkdir(parents=True, exist_ok=True)
    im.save(destino, quality=92)
    return destino


def _ordem_fontes(tipo: str, cfg: Cfg) -> list[str]:
    base = [x.strip().lower() for x in cfg.s("imagens", "ordem_busca", "").split(",") if x.strip()]
    base = base or ["pexels_video", "pixabay_video", "pexels_foto", "pixabay_foto", "openverse", "wikimedia"]
    if tipo == "jogo":                               # prints do jogo; sem eles, a capa do artigo
        return ["steam", "wikipedia_capa"]
    pref = {"video": ["pexels_video", "pixabay_video"],
            "foto": ["pexels_foto", "pixabay_foto", "openverse", "wikimedia"],
            "wiki": ["wikimedia", "openverse", "pexels_foto", "pixabay_foto"]}.get(tipo, [])
    ordem = pref + [b for b in base if b not in pref]
    ordem += [f for f in ("openverse", "wikimedia") if f not in ordem]     # fontes sem chave = rede de segurança
    return ordem


def tomadas_desejadas(duracao: float, cfg: Cfg) -> int:
    """Quantas imagens diferentes uma cena desse tamanho merece (troca a cada ~X segundos)."""
    a_cada = cfg.f("imagens", "trocar_imagem_a_cada", 5)
    if a_cada <= 0 or duracao <= 0:
        return 1
    return int(max(1, min(4, math.ceil(duracao / a_cada - 0.25))))


def _buscar_extras(c: Cena, ordem: list[str], termos: str, idx: int, cfg: Cfg, ctx: Contexto) -> None:
    falta = tomadas_desejadas(c.duracao, cfg) - 1
    for fonte in ordem:
        while falta > 0:
            checar_cancelamento()
            try:
                it = obter_item(fonte, termos, idx, cfg, ctx)
            except Exception:  # noqa: BLE001
                break
            if not it:
                break
            ctx.usados.add(it["id"])
            ctx.creditos.append(f"Cena {c.num}: {it['credito']}")
            c.extras.append((it["arquivo"], it["tipo"]))
            falta -= 1
        if falta <= 0:
            break
    if c.extras:
        ctx.anterior = c.extras[-1]


_ULTIMA_ILUSTRACAO = [0.0]


ESTILO_3D = ("3D cartoon render, soft studio lighting, vibrant colors, clay-like materials, cute stylized "
             "characters, depth of field")
ESTILO_MEME = "funny cartoon reaction image, expressive face, bold simple shapes, bright flat colors, meme style"


def gerar_ilustracao(termos: str, idx: int, cfg: Cfg, num: int, estilo: str = "") -> dict | None:
    """Pede um desenho à IA (Cloudflare/FLUX, Pollinations ou Gemini, conforme Ajustes > Ilustrações)."""
    import fabrica_imagens as FI
    if not estilo:
        estilo = cfg.s("ilustracao", "estilo", ESTILO_ILUSTRACAO) or ESTILO_ILUSTRACAO
    prompt = re.sub(r"\s+", " ", f"{termos}, {estilo}, vertical composition, no text, no watermark").strip()
    semente = int(sha(termos), 16) % 99991 + idx
    servico = FI.servico_ilustracao(cfg)
    destino = P_CACHE / "ilustracoes" / (sha(f"{prompt}|{semente}|{servico}") + ".jpg")
    feito_por = servico
    if not (destino.exists() and midia_valida(destino, "img")):
        destino.unlink(missing_ok=True)
        msg(f"   🎨 a IA está desenhando a ilustração da cena {num} (até 1 minuto)...", "fraco")
        try:
            feito_por = FI.gerar(prompt, semente, destino, cfg)
        except Cancelado:
            raise
        except Exception as e:  # noqa: BLE001
            msg(f"   ⚠ a ilustração da cena {num} falhou ({str(e)[:160]})", "aviso")
            return None
    return {"id": f"ia-{sha(prompt)}", "arquivo": destino, "tipo": "img",
            "credito": f"Ilustração gerada por IA ({FI.NOMES_SERVICO.get(feito_por, feito_por)}) — pedido: \"{termos}\""}


_PALAVRAS_VAGAS = {"eerie", "dark", "creepy", "mysterious", "old", "vintage", "abandoned", "ancient", "scary",
                   "spooky", "night", "foggy", "misty", "dramatic", "cinematic", "beautiful", "huge", "giant",
                   "empty", "strange", "weird", "haunted", "forgotten", "historic", "historical", "black", "white",
                   "dense", "aerial", "closeup", "close", "up", "view", "of", "the", "a", "an", "in", "on", "at"}


_GENERICOS_WIKI = {"edifício", "edificio", "igreja", "rua", "praça", "praca", "museu", "palácio", "palacio", "castelo",
                   "cidade", "rio", "ponte", "estação", "estacao", "teatro", "theatro", "hospital", "prédio",
                   "predio", "estátua", "estatua", "monumento", "parque", "catedral", "de", "da", "do", "das",
                   "dos", "e", "são", "sao", "santa", "santo", "paulo", "rio", "janeiro"}


def termos_alternativos(termos: str, tipo: str) -> list[str]:
    """Buscas mais simples quando a original não acha nada.

    "eerie abandoned jungle path" -> "jungle path", "jungle"
    "Edifício Mappin São Paulo"   -> "Edifício Mappin", "Mappin"   (nomes próprios)"""
    pal = [p for p in re.split(r"[\s,]+", termos.strip()) if p]
    if len(pal) < 2:
        return []
    alts: list[str] = []

    def add(ws: list[str]) -> None:
        x = " ".join(ws).strip()
        if x and x.lower() != termos.lower() and x.lower() not in (a.lower() for a in alts):
            alts.append(x)
    if tipo == "wiki":
        if len(pal) < 3:               # "Henry Ford" não vira "Henry"
            return []
        add(pal[:2])
        espec = [p for p in pal if p.lower() not in _GENERICOS_WIKI and len(p) > 2]
        if espec:
            add([max(espec, key=len)])
    else:
        uteis = [p for p in pal if p.lower() not in _PALAVRAS_VAGAS]
        add(uteis)
        if len(uteis) > 2:
            add(uteis[:2])
            add(uteis[-2:])
        if uteis:
            add([max(uteis, key=len)])
    return alts[:3]


def _itens_livres(fonte: str, termos: str, cfg: Cfg, ctx: Contexto) -> list[dict]:
    if fonte not in FONTES:
        return []
    campo, func, horas = FONTES[fonte]
    chave = cfg.s("imagens", campo) if campo else ""
    if campo and not chave:
        return []
    itens = _cache_busca(fonte, termos, lambda: func(termos, chave), horas)
    return [it for it in itens if it["id"] not in ctx.usados]


def _baixar_item(it: dict) -> dict | None:
    destino = P_CACHE / "midias" / (sha(it["id"]) + _ext_de(it["url"], it["tipo"]))
    try:
        baixar(it["url"], destino)
    except Exception:  # noqa: BLE001
        return None
    if midia_valida(destino, it["tipo"]):
        return {**it, "arquivo": destino}
    destino.unlink(missing_ok=True)
    return None


_GENERICAS_IMG = {"abstract", "background", "backgrounds", "texture", "textures", "pattern", "patterns",
                  "wallpaper", "bokeh", "blur", "blurred", "gradient", "copyspace", "mockup", "template", "banner",
                  "frame", "border", "vector", "clipart", "icon", "icons", "illustration", "render", "fundo",
                  "textura", "padrao", "abstrato"}
_RUIDO_IMG = {"foto", "video", "videos", "photo", "photos", "pexels", "pixabay", "https", "http", "www", "com", "org",
              "imagem", "openverse", "wikimedia", "commons", "file", "arquivo", "jpg", "jpeg", "png", "webp",
              "cc0", "dominio", "publico", "autor", "desconhecido", "via", "the", "and", "with", "for", "from"}


def _palavras_busca(texto: str) -> list[str]:
    ws = re.findall(r"[a-z]{3,}", sem_acento(str(texto or "")).lower())
    return [w[:-1] if len(w) > 4 and w.endswith("s") else w for w in ws if w not in _RUIDO_IMG]


def notas_por_texto(itens: list[dict], termos: str, fala: str = "") -> list[tuple[dict, float]]:
    """3.3 (item 43): nota de relevância de cada opção pelos textos dela (título, tags e o endereço da página, que
    vêm no crédito): cada palavra da busca que aparece vale 1, cada palavra da fala vale 0,5, e cada palavra de
    imagem genérica ("abstract", "background", "texture"...) tira 2. Devolve na ordem da nota (empate: a ordem
    do banco de imagens)."""
    alvo = set(_palavras_busca(termos))
    fala_p = {w for w in _palavras_busca(fala) if len(w) >= 5} - alvo
    out = []
    for i, it in enumerate(itens):
        txt = set(_palavras_busca(" ".join(str(it.get(k) or "") for k in ("credito", "titulo", "tags", "texto"))))
        nota = len(alvo & txt) + 0.5 * len(fala_p & txt) - 2 * min(2, len(_GENERICAS_IMG & txt))
        out.append((i, it, nota))
    out.sort(key=lambda x: (-x[2], x[0]))
    return [(it, nota) for _i, it, nota in out]


def _ranquear(itens: list[dict], c: Cena, termos: str, cfg: Cfg, ctx: Contexto) -> list[dict] | None:
    """A IA dá nota (0 a 10) para as 4 primeiras opções: elas mostram o que a frase fala?
    Devolve as opções em ordem de nota (com "nota"), ou None se não deu para conferir."""
    import fabrica_imagens as FI
    if not ctx.conferir or not FI.conferencia_ativa(cfg):
        return None
    cands, previas = [], []
    for it in itens[:4]:
        url = it.get("previa") or (it["url"] if it["tipo"] == "img" else "")
        if not url:
            continue
        dest = P_CACHE / "previas" / (sha(url) + ".jpg")
        try:
            baixar(url, dest, tentativas=2)
        except Exception:  # noqa: BLE001
            continue
        if midia_valida(dest, "img"):
            cands.append(it)
            previas.append(dest)
    if not cands:
        return None
    notas = FI.notas_relevancia(previas, c.texto.replace("*", ""), termos, cfg)
    if notas is None:
        return None
    ctx.conferidas += 1
    return [{**it, "nota": n} for it, n in sorted(zip(cands, notas), key=lambda x: -x[1])]


def _extras_de(c: Cena, restantes: list[dict], ctx: Contexto, cfg: Cfg) -> None:
    """Outras imagens para trocar no meio da cena, tiradas das opções que a IA aprovou."""
    falta = tomadas_desejadas(c.duracao, cfg) - 1
    for it in restantes:
        if falta <= 0:
            break
        if it["id"] in ctx.usados:
            continue
        b = _baixar_item(it)
        if b:
            ctx.usados.add(b["id"])
            ctx.creditos.append(f"Cena {c.num}: {b['credito']}")
            c.extras.append((b["arquivo"], b["tipo"]))
            falta -= 1
    if c.extras:
        ctx.anterior = c.extras[-1]


NOTA_MINIMA = 5


def resolver_midia(c: Cena, r: Roteiro, cfg: Cfg, ctx: Contexto) -> None:
    spec = c.midia.strip()

    def usar(arq: Path, tipo: str):
        c.arquivo_midia, c.tipo_midia = arq, tipo
        ctx.anterior = (arq, tipo)

    def ilustrar(termos_ia: str, estilo: str = "", aviso: str = "") -> bool:
        if not (cfg.b("ilustracao", "ativar", True) and termos_ia):
            return False
        try:
            it = gerar_ilustracao(termos_ia, idx, cfg, c.num, estilo)
        except Cancelado:
            raise
        except Exception as e:  # noqa: BLE001
            ctx.avisos.append(f"cena {c.num}: a ilustração por IA falhou ({e})")
            it = None
        if not it:
            return False
        c.rotulo = ROTULO_IA
        ctx.ilustracoes_ia += 1
        ctx.creditos.append(f"Cena {c.num}: {it['credito']}")
        if aviso:
            ctx.avisos.append(aviso)
        usar(it["arquivo"], "img")
        return True

    if e_historia(getattr(r, "modo", "")):
        # 3.3 (item 42): as Histórias: o cenário e os personagens da biblioteca (sempre iguais), o close no rosto
        t_h, termos_h, _ = interpretar_midia(spec) if spec not in ("", "@titulo") else ("", "", 1)
        if estilo_infografico(r) and t_h in ("", "cena"):
            virar_infografico(c, "@" + (termos_h or ""), ctx)
            return
        if t_h not in ANIMACOES:
            import fabrica_historias as FH
            elenco = FH.tipos_do_roteiro(r)
            anterior = getattr(ctx, "historia_anterior", None)
            if t_h == "cena" and termos_h:              # 3.9.1: "> cena: detalhe; Vó mãos..." (a IA às vezes escreve)
                primeiro_, _sep, resto_ = termos_h.partition(";")
                p_ = sem_acento(primeiro_).strip().lower()
                if p_ in ("detalhe", "detalhes", "zoom", "close", "close-up", "closeup") and resto_.strip():
                    t_h, termos_h = ("close" if p_.startswith("close") else "detalhe"), resto_.strip()
            if t_h in ("cena", "close", "detalhe") and termos_h:
                ch = FH.interpretar(termos_h, elenco, close=(t_h == "close"))
                if "onda" in ch.objetos or any("onda" in v for v in ch.explica.values()):
                    import fabrica_cenas as FC_                # 3.9: a onda do assunto (som, luz...), não sempre a do mar
                    certo = FC_.onda_certa(termos_h + " " + (c.texto or ""))
                    ch.objetos = [certo if o == "onda" else o for o in ch.objetos]
                    ch.explica = {k: [certo if o == "onda" else o for o in v] for k, v in ch.explica.items()}
                if anterior is not None and ch.cenario == "fundo" and not re.search(r"\bfundo\b", termos_h):
                    ch.cenario, ch.noite = anterior.cenario, anterior.noite or ch.noite   # o mesmo lugar de antes
                if ch.cenario == "fundo" and not re.search(r"\bfundo\b", termos_h):   # 3.5: os objetos dizem
                    ch.cenario = FH.lugar_dos_objetos(ch.objetos) or "fundo"
                if not ch.figuras and not ch.objetos and t_h == "cena" and elenco:      # 3.5: cena vazia não
                    nome0 = next(iter(elenco))
                    ch.figuras = [FH.Figura(nome=nome0, tipo=elenco[nome0], expr="neutro", pose="parado",
                                            variante=FH.variantes(elenco).get(nome0, 0))]
                if not ch.figuras and anterior is not None and t_h == "close":
                    ch.figuras = list(anterior.figuras)
                    ch.close = ch.figuras[0].nome if ch.figuras else ""
                if t_h == "detalhe":                      # 3.9: a cena inteira é o detalhe (mãos, pés ou olhos)
                    if not ch.figuras and anterior is not None:
                        ch.figuras = list(anterior.figuras)
                    if not ch.mao and anterior is not None:
                        ch.mao = dict(anterior.mao)
                    if ch.figuras:
                        FH.marcar_detalhe(ch, termos_h)
                if t_h in ("close", "detalhe") and anterior is not None and ch.figuras and \
                        ch.cenario == anterior.cenario:   # 3.9.1: a câmera chega perto da MESMA cena (mesmo lugar)
                    alvo_ = ch.close or (ch.detalhe[1] if ch.detalhe else ch.figuras[0].nome)
                    if any(g.nome == alvo_ for g in anterior.figuras):
                        novos_ = {f.nome: f for f in ch.figuras}
                        antes_ = [novos_.get(g.nome, g) for g in anterior.figuras
                                  if getattr(g, "mov", "") != "sai" or g.nome in novos_]
                        ch.figuras = (antes_ + [f for f in ch.figuras if f.nome not in {g.nome for g in antes_}])[:4]
                        if not ch.objetos:
                            ch.objetos = list(anterior.objetos)
                        for k_, v_ in anterior.mao.items():
                            if v_ not in ch.mao.values():
                                ch.mao.setdefault(k_, v_)
                if t_h == "cena" and ch.figuras and len(ch.figuras) < 4:   # 3.9.1: quem fala na narração aparece
                    for nome_f in FH.quem_fala(c.texto or "", elenco):
                        if len(ch.figuras) < 4 and not any(f.nome == nome_f for f in ch.figuras):
                            ch.figuras.append(FH.Figura(nome=nome_f, tipo=elenco[nome_f], expr="neutro",
                                                        pose="parado", variante=FH.variantes(elenco).get(nome_f, 0)))
                            if nome_f not in ch.fala_de and nome_f not in ch.pensa:
                                ch.fala_de.append(nome_f)
                for nome_p, obs_p in list(ch.pensa.items()):    # 3.9.1: a nuvem de quem pensa: o que a fala cita
                    if not obs_p:
                        ch.pensa[nome_p] = FH.icones_da_fala(c.texto or "", set(FH.JA_NO_CENARIO.get(ch.cenario, ())))[:2]
                if anterior is not None and not ch.noite and ch.cenario == anterior.cenario and anterior.noite and \
                        not re.search(r"\b(dia|manha|amanhece|amanheceu|amanhecer|sol)\b", sem_acento(termos_h).lower()):
                    ch.noite = True                       # 3.9: no mesmo lugar, a noite continua
            else:                                     # sem cena (o pedido do fim, a fala que segue): a anterior
                ch = anterior if anterior is not None else FH.interpretar(r.titulo, elenco)
                if anterior is not None:                  # 3.9.1: a continuação não repete o que já aconteceu
                    import dataclasses
                    mao_ = dict(anterior.mao)
                    if len(anterior.entrega) == 3:        # a entrega já foi: a coisa está na mão de quem recebeu
                        if mao_.get(anterior.entrega[1]) == anterior.entrega[0]:
                            mao_.pop(anterior.entrega[1], None)
                        mao_[anterior.entrega[2]] = anterior.entrega[0]
                    ch = dataclasses.replace(
                        anterior, entrega=(), mao=mao_,
                        detalhe=anterior.detalhe if anterior.detalhe_cena else (),
                        figuras=[f for f in anterior.figuras if getattr(f, "mov", "") != "sai"] or list(anterior.figuras))
                pedido = bool(getattr(c, "pedido_fim", ""))
                if ch.close or pedido:                    # 3.8.3: no pedido do fim, sem balão (a caixa de comentário
                    ch = FH.CenaHistoria(cenario=ch.cenario, noite=ch.noite, figuras=list(ch.figuras),  # fica no alto)
                                         objetos=list(ch.objetos), mao=dict(ch.mao), perto=dict(ch.perto),
                                         sem_balao=pedido)
            c.mapa_inserto = None
            if t_h == "cena" and anterior is not None and cfg.b("historias", "mapa_lugar", True) and \
                    len(getattr(ctx, "mapas_feitos", ()) or ()) < 2:   # 3.9.1: o mapa mostrando onde fica o lugar
                achado = FH.lugar_citado(c.texto or "", elenco)
                if achado and achado[0] not in (getattr(ctx, "mapas_feitos", ()) or ()):
                    dur_c_ = float(getattr(c, "duracao", 0.0) or 0.0)
                    t0_ = next((a - c.inicio for a, _b, w in (c.palavras or [])
                                if sem_acento(str(w)).lower().strip(".,;:!?") ==
                                sem_acento(achado[1]).lower()), dur_c_ * 0.3)
                    t0_ = max(0.4, t0_ - 0.15)
                    t1_ = min(t0_ + 2.4, dur_c_ - 0.5)
                    if t1_ - t0_ >= 1.6 and not ch.detalhe_cena:
                        c.mapa_inserto = (achado[0], t0_, t1_)
                        ctx.mapas_feitos = list(getattr(ctx, "mapas_feitos", ()) or ()) + [achado[0]]
            if t_h == "cena" and not c.mapa_inserto and cfg.b("historias", "detalhes", True) and \
                    anterior is not None and getattr(ctx, "desde_detalhe", 9) >= 2:   # 3.9: o mapa vem antes
                FH.detalhe_automatico(ch, termos_h, c.texto or "", float(getattr(c, "duracao", 0.0) or 0.0),
                                      [(a - c.inicio, b - c.inicio, w) for a, b, w in (c.palavras or [])])
            c.historia = ch
            c.historia_antes = anterior                  # 3.8: o que já estava no mesmo lugar não pula de novo
            ctx.desde_detalhe = 0 if ch.detalhe else getattr(ctx, "desde_detalhe", 9) + 1   # 3.9
            c.anim, c.anim_dados, c.tipo_midia = "historia", termos_h, "anim"
            ctx.historia_anterior = ch
            ctx.plano_anterior, ctx.cena2d_anterior = "historia", None
            return
    if tem_elenco(getattr(r, "modo", "")):
        # 2.2: a parte E se...? é só animação: cena de foto, vídeo, desenho de IA ou 3D vira uma cena animada na
        # tela toda (cenário + ícones), montada a partir do que a cena pedia e da fala
        t_h, termos_h, _ = interpretar_midia(spec) if spec not in ("", "@titulo") else ("", "", 1)
        if estilo_infografico(r) and t_h in ("", "cena", "foto", "video", "wiki", "ilustracao", "3d", "jogo"):
            virar_infografico(c, "@" + (termos_h or ""), ctx)   # 3.3 (item 40): o vídeo todo no estilo infográfico
            return
        if t_h not in ANIMACOES and t_h not in ("boneco", "lab", "meme", "escuro", "cena", "experimento", "lousa") + \
                TIPOS_FORMATO:
            import fabrica_bonecos as FB
            FB.resolver_cena(c, "cena", termos_h or "auto", r, cfg, ctx)
            return
        if t_h == "mapa" and cfg.b("elenco", "mapa_desenho", True):   # 3.2: o mapa no estilo do desenho
            import fabrica_bonecos as FB
            FB.resolver_cena(c, "mapa", termos_h or "mundo", r, cfg, ctx)
            return
    if spec == "":
        if ctx.anterior:
            usar(*ctx.anterior)
            return
        tipo, termos, idx = "", r.titulo, 1
    elif spec == "@titulo":
        tipo, termos, idx = "", r.titulo, c.num
    else:
        tipo, termos, idx = interpretar_midia(spec)

    if estilo_infografico(r) and tipo in ("", "foto", "video", "wiki", "ilustracao", "3d"):
        virar_infografico(c, "@" + termos, ctx)              # 3.3 (item 40): "ESTILO: infografico" no roteiro
        return
    if tipo in ANIMACOES:
        c.anim, c.anim_dados, c.tipo_midia = tipo, termos, "anim"
        c.ref = ctx.anterior               # a foto anterior vira o fundo/foto da animação
        c.plano_anterior = ctx.plano_anterior
        ctx.plano_anterior, ctx.cena2d_anterior = tipo, None    # 3.0: a lousa seguinte não "volta" do laboratório
        return
    if tipo in ("boneco", "lab", "meme", "cena", "experimento", "lousa") + TIPOS_FORMATO:   # 2.2: o elenco (3.3: formatos)
        import fabrica_bonecos as FB
        FB.resolver_cena(c, tipo, termos, r, cfg, ctx)
        return
    if tipo == "escuro":
        usar(fundo_escuro(), "img")
        return
    local = achar_arquivo_local(termos, r)
    if local:
        usar(local, "vid" if local.suffix.lower() in EXT_VID else "img")
        return
    if tipo == "ilustracao":
        if ilustrar(termos):
            return
        ctx.avisos.append(f"cena {c.num}: a ilustração por IA falhou; usei uma foto no lugar")
        tipo = "foto"
    if tipo == "3d":
        if ilustrar(termos, ESTILO_3D):
            return
        tipo = "foto"
    if tipo == "arquivo" or Path(termos).suffix.lower() in EXT_IMG | EXT_VID:
        ctx.avisos.append(f"cena {c.num}: arquivo '{termos}' não encontrado na pasta 'midias'")
    else:
        ordem = _ordem_fontes(tipo, cfg)
        # 3.3 (item 43): nos fatos, prefira vídeo curto a foto parada: a cena "foto:" tenta antes um vídeo com os
        # mesmos termos (só entra se ele mostrar mesmo o que a frase fala)
        video_antes = tipo == "foto" and not e_animado(r.modo) and cfg.b("imagens", "preferir_video", True)
        if video_antes:
            ordem = [f for f in ("pexels_video", "pixabay_video") if f in FONTES] + \
                [f for f in ordem if f not in ("pexels_video", "pixabay_video")]
        recusou = False
        buscas = [termos] + termos_alternativos(termos, tipo)
        if tipo == "jogo" and "|" in termos:               # o que mostrar do jogo: a IA escolhe o print certo
            buscas = [termos]
        for busca in buscas:
            for fonte in ordem:
                checar_cancelamento()
                try:
                    itens = _itens_livres(fonte, busca, cfg, ctx)
                except Exception as e:  # noqa: BLE001
                    if busca == termos:
                        ctx.avisos.append(f"cena {c.num}: erro ao buscar '{termos}' em {fonte}: {e}")
                    continue
                if not itens:
                    continue
                pos = min(idx, len(itens)) - 1
                itens = itens[pos:] + itens[:pos]
                ranque = _ranquear(itens, c, termos if tipo != "jogo" else termos.replace("|", " —"), cfg, ctx)
                e_video_extra = video_antes and fonte in ("pexels_video", "pixabay_video")
                if ranque is not None:
                    bons = [it for it in ranque if it["nota"] >= (NOTA_MINIMA + 1 if e_video_extra else NOTA_MINIMA)]
                    if not bons:
                        if not e_video_extra:
                            ctx.descartadas += len(ranque)
                            recusou = True
                        continue                           # nada mostra a frase: tenta a próxima fonte
                    itens = bons
                elif tipo != "jogo":
                    # 3.3 (item 43): sem a conferência por imagem (Gemini), a nota vem dos textos de cada opção
                    # (título, tags, endereço da página): a genérica ("abstract", "background"...) vai para o fim
                    notas_txt = notas_por_texto(itens, busca, c.texto)
                    if e_video_extra:                      # vídeo no lugar da foto: só se combinar de verdade
                        precisa = max(2, int(len(_palavras_busca(busca)) * 0.6 + 0.5))
                        itens = [it for it, nt in notas_txt if nt >= precisa]
                        if not itens:
                            continue
                    else:
                        itens = [it for it, nt in notas_txt if nt >= 0] or [it for it, _nt in notas_txt]
                escolhido, k = None, 0
                for k, cand in enumerate(itens[:6]):
                    escolhido = _baixar_item(cand)
                    if escolhido:
                        break
                if not escolhido:
                    continue
                ctx.usados.add(escolhido["id"])
                ctx.creditos.append(f"Cena {c.num}: {escolhido['credito']}")
                usar(escolhido["arquivo"], escolhido["tipo"])
                if tipo == "wiki" and escolhido["tipo"] == "img" and cfg.b("imagens", "visual_arquivo", True):
                    c.antigo = True
                if ranque is not None:
                    _extras_de(c, itens[k + 1:], ctx, cfg)
                else:
                    _buscar_extras(c, [fonte] + [f for f in ordem if f != fonte], busca, idx, cfg, ctx)
                return
        if tipo in ("foto", "video", "", "wiki") and cfg.b("imagens", "infografico_sem_foto", True):
            # 3.3 (item 40): sem foto boa, a cena vira um infográfico desenhado pela Fábrica (no estilo dos
            # explicadores), em vez de repetir a imagem anterior ou pedir uma ilustração à IA
            motivo = "nenhuma imagem mostrava o que a frase fala" if recusou else f"nenhuma foto para '{termos}'"
            ctx.avisos.append(f"cena {c.num}: {motivo}; virou um infográfico")
            virar_infografico(c, "@" + termos, ctx)
            return
        maximo = max(0, cfg.i("ilustracao", "maximo_por_video", 3))
        if tipo in ("foto", "video", "", "wiki", "jogo") and cfg.b("ilustracao", "quando_faltar_foto", True) \
                and ctx.ilustracoes_ia < maximo and termos and tipo != "jogo":
            motivo = "nenhuma imagem mostrava o que a frase fala" if recusou else f"nenhuma foto para '{termos}'"
            if ilustrar(termos, "", f"cena {c.num}: {motivo}; usei uma ilustração feita por IA"):
                return
        ctx.avisos.append(f"cena {c.num}: nada encontrado para '{termos}' (repeti a imagem anterior "
                          "com outro enquadramento)")
    if ctx.anterior:
        usar(*ctx.anterior)
        c.repetida = True
    else:
        usar(fundo_escuro(), "img")


def estilo_infografico(r: "Roteiro") -> bool:
    """3.3 (item 40): o roteiro pediu o vídeo todo no estilo infográfico ("ESTILO: infografico")."""
    return sem_acento(str(getattr(r, "estilo", "") or "")).lower().strip() in ("infografico", "infograficos",
                                                                                "explicador")


def virar_infografico(c: "Cena", dados: str, ctx: "Contexto") -> None:
    """3.3 (item 40): a cena vira um infográfico. dados com "@" na frente = só dicas para os ícones (ex.: os termos
    em inglês da busca de foto, que nunca aparecem escritos na tela)."""
    c.anim, c.anim_dados, c.tipo_midia = "infografico", dados, "anim"
    c.ref = ctx.anterior
    c.plano_anterior = ctx.plano_anterior
    ctx.plano_anterior, ctx.cena2d_anterior = "infografico", None


def preparar_imagem(src: Path, dst: Path, modo: str) -> None:
    from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageOps
    Image.MAX_IMAGE_PIXELS = None
    with Image.open(src) as im0:
        im = ImageOps.exif_transpose(im0)
        if im.mode in ("RGBA", "LA", "P", "PA"):
            im = im.convert("RGBA")
            fundo = Image.new("RGBA", im.size, (0, 0, 0, 255))
            fundo.alpha_composite(im)
            im = fundo
        im = im.convert("RGB")
    WW, HH = W * SUPER, H * SUPER
    if modo not in ("cobrir", "desfocar"):
        modo = "desfocar" if im.width / im.height > 0.95 else "cobrir"
    if modo == "cobrir":
        out = ImageOps.fit(im, (WW, HH), Image.LANCZOS, centering=(0.5, 0.42))
    else:
        bg = ImageOps.fit(im, (WW // 8, HH // 8), Image.BILINEAR).filter(ImageFilter.GaussianBlur(7))
        bg = ImageEnhance.Brightness(bg.resize((WW, HH), Image.BICUBIC)).enhance(0.40)
        esc = WW / im.width
        if im.height * esc > HH * 0.86:
            esc = HH * 0.86 / im.height
        nw, nh = max(1, int(im.width * esc)), max(1, int(im.height * esc))
        x0, y0 = (WW - nw) // 2, (HH - nh) // 2
        sombra = Image.new("L", (WW, HH), 0)                      # sombra suave: dá profundidade
        ImageDraw.Draw(sombra).rectangle([x0 - 10, y0 + 24, x0 + nw + 10, y0 + nh + 44], fill=200)
        sombra = sombra.filter(ImageFilter.GaussianBlur(34))
        bg.paste(Image.new("RGB", (WW, HH), (0, 0, 0)), (0, 0), sombra)
        bg.paste(im.resize((nw, nh), Image.LANCZOS), (x0, y0))
        out = bg
    out.save(dst, "JPEG", quality=93)


Y_FOTO = 0.45          # altura do centro da foto "flutuando" (fotos deitadas)


def preparar_camadas(src: Path, fundo_dst: Path, frente_dst: Path) -> None:
    """Foto deitada em 2 camadas: fundo (a própria foto, borrada) + frente (a foto inteira, cantos
    arredondados e sombra). Cada camada se mexe num ritmo diferente: dá profundidade (efeito parallax)."""
    from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageOps
    Image.MAX_IMAGE_PIXELS = None
    with Image.open(src) as im0:
        im = ImageOps.exif_transpose(im0)
        if im.mode in ("RGBA", "LA", "P", "PA"):
            im = im.convert("RGBA")
            fundo = Image.new("RGBA", im.size, (0, 0, 0, 255))
            fundo.alpha_composite(im)
            im = fundo
        im = im.convert("RGB")
    WW, HH = W * SUPER, H * SUPER
    bg = ImageOps.fit(im, (W // 8, H // 8), Image.BILINEAR).filter(ImageFilter.GaussianBlur(4))
    bg = bg.resize((W, H), Image.BICUBIC)
    bg = ImageEnhance.Brightness(ImageEnhance.Color(bg).enhance(1.3)).enhance(0.64)
    bg.save(fundo_dst, "JPEG", quality=90)
    larg = int(WW * 0.86)
    alt = int(im.height * larg / im.width)
    if alt > HH * 0.60:
        alt = int(HH * 0.60)
        larg = int(im.width * alt / im.height)
    foto = im.resize((max(1, larg), max(1, alt)), Image.LANCZOS)
    tela = Image.new("RGBA", (WW, HH), (0, 0, 0, 0))
    x0, y0 = (WW - larg) // 2, int(HH * Y_FOTO - alt / 2)
    raio = int(14 * SUPER)
    sombra = Image.new("L", (WW, HH), 0)
    ImageDraw.Draw(sombra).rounded_rectangle([x0 - 4, y0 + 26, x0 + larg + 4, y0 + alt + 46], radius=raio * 2,
                                             fill=215)
    sombra = sombra.filter(ImageFilter.GaussianBlur(38))
    tela.paste((0, 0, 0, 255), (0, 0, WW, HH), sombra)
    mascara = Image.new("L", (larg, alt), 0)
    ImageDraw.Draw(mascara).rounded_rectangle([0, 0, larg - 1, alt - 1], radius=raio, fill=255)
    tela.paste(foto, (x0, y0), mascara)
    ImageDraw.Draw(tela).rounded_rectangle([x0, y0, x0 + larg - 1, y0 + alt - 1], radius=raio,
                                           outline=(255, 255, 255, 60), width=3)
    tela.save(frente_dst, "PNG", compress_level=1)


def usar_camadas(arq: Path, modo: str) -> bool:
    """Fotos deitadas viram 2 camadas (modo auto ou desfocar); em pé ocupam a tela toda."""
    if modo == "cobrir":
        return False
    if modo == "desfocar":
        return True
    larg, alt = _dimensoes(arq)
    return bool(larg and alt and larg / alt > 0.95)


def momentos_chave(c: Cena, fps: int) -> list[int]:
    """Quadros (contados do começo da cena) em que começa uma palavra-chave (*entre asteriscos*)."""
    out, dentro = [], False
    for a, _b, orig in c.palavras:
        o = remover_emojis(orig).strip()
        abre = o.lstrip("\"'“‘(«¿¡").startswith("*")
        fecha = o.rstrip("\"'”’)».,;:!?…").endswith("*")
        if abre and not dentro:
            out.append(int(round((a - c.inicio) * fps)))
        if abre and not fecha:
            dentro = True
        if fecha:
            dentro = False
    return out


def _socos(pulsos: list[int], var: str = "on", forca: float = 0.07) -> str:
    """Zoom rápido na palavra-chave: sobe em 4 quadros e assenta em 40% do soco (fica mais perto)."""
    return "+".join(f"if(gte({var},{q}),if(lt({var},{q + 4}),{forca:.3f}*({var}-{q})/4,"
                    f"{forca * 0.4:.3f}+{forca * 0.6:.3f}*max(0,1-({var}-{q + 4})/10)),0)" for q in pulsos)


def _tremor(pulsos: list[int], var: str = "on") -> str:
    """Balanço curto (9 quadros) junto do soco."""
    return "+".join(f"if(between({var},{q},{q + 9}),sin({var}*2.9)*(1-({var}-{q})/9),0)" for q in pulsos)


def _movimento(k: int, n: int, cfg: Cfg, fps: int = 30, punch: float = 0.0, fechado: bool = False,
               pulsos: list[int] | None = None, chicote: tuple[bool, bool] = (False, False)) -> str:
    """Expressões do zoompan: zoom/pan suave (com aceleração), balanço de câmera e "soco" de zoom."""
    mov = cfg.b("imagens", "movimento", True)
    zi = max(0.02, min(0.4, cfg.f("imagens", "intensidade_zoom", 0.12))) if mov else 0.0
    N = max(n - 1, 1)
    e = f"(0.5-0.5*cos(PI*on/{N}))"                 # 0 -> 1, devagar no começo e no fim
    mx, my = "(iw-iw/zoom)", "(ih-ih/zoom)"
    if fechado:                                     # mesma foto, recorte mais fechado (parece outra câmera)
        z0, zf = 1.30, zi * 0.6
        tipos = [(f"{z0:.3f}+{zf:.4f}*{e}", f"{mx}*0.30", f"{my}*0.38"),
                 (f"{z0:.3f}+{zf:.4f}*{e}", f"{mx}*0.70", f"{my}*0.42"),
                 (f"{z0 + zf:.4f}-{zf:.4f}*{e}", f"{mx}*0.50", f"{my}*0.30")]
    else:
        z1 = 1 + zi
        tipos = [
            (f"1+{zi:.4f}*{e}", f"{mx}/2", f"{my}/2"),                  # aproxima
            (f"{z1:.4f}-{zi:.4f}*{e}", f"{mx}/2", f"{my}/2"),           # afasta
            (f"{z1:.4f}", f"{mx}*{e}", f"{my}/2"),                       # desliza p/ direita
            (f"1+{zi:.4f}*{e}", f"{mx}/2", f"{my}*0.35"),               # aproxima (alto)
            (f"{z1:.4f}", f"{mx}*(1-{e})", f"{my}/2"),                   # desliza p/ esquerda
            (f"{z1:.4f}", f"{mx}/2", f"{my}*(1-{e})"),                   # sobe
        ]
    z, x, y = tipos[(k - 1) % len(tipos)]
    if mov and cfg.b("imagens", "camera_na_mao", True):
        f1 = 1.1 + (k % 3) * 0.17
        x = f"{x}+{mx}*(0.10*sin(on/{fps}*{f1:.2f}+{k % 7})+0.05*sin(on/{fps}*{f1 * 2.1:.2f}+{(2 * k) % 7}))"
        y = f"{y}+{my}*(0.06*sin(on/{fps}*{f1 * 0.8:.2f}+{(k + 1) % 7})+0.03*sin(on/{fps}*{f1 * 1.9:.2f}+{(3 * k) % 7}))"
    if punch > 0:
        z = f"({z})*(1+{punch:.3f}*max(0,1-on/7))"
    pulsos = [q for q in (pulsos or []) if 0 <= q < n - 2]
    if pulsos and mov:
        z = f"({z})*(1+{_socos(pulsos)})"
        x = f"{x}+iw*0.007*({_tremor(pulsos)})"
    z, x = _chicote_zx(z, x, mx, n, chicote)
    return f"z='{z}':x='max(0,min({mx},{x}))':y='max(0,min({my},{y}))'"


def _chicote_zx(z: str, x: str, mx: str, n: int, chicote: tuple[bool, bool], var: str = "on") -> tuple[str, str]:
    """Transição "chicote" (whip): a câmera dá um giro rápido para o lado no fim da cena (saída)
    e chega girando na cena seguinte (entrada), com zoom e borrão de movimento."""
    entra, sai = chicote
    if entra:
        z = f"if(lt({var},5),(1.32-0.32*{var}/5)*({z}),{z})"
        x = f"if(lt({var},5),({x})*{var}/5,{x})"
    if sai and n > 10:
        q = n - 5
        z = f"if(gte({var},{q}),(1+0.32*({var}-{q})/5)*({z}),{z})"
        x = f"if(gte({var},{q}),({x})+({mx}-({x}))*({var}-{q})/5,{x})"
    return z, x


def _borrao_chicote(n: int, chicote: tuple[bool, bool]) -> str:
    entra, sai = chicote
    janelas = []
    if entra:
        janelas.append("lt(n,4)")
    if sai and n > 10:
        janelas.append(f"gte(n,{n - 4})")
    if not janelas:
        return ""
    return f",avgblur=sizeX=42:sizeY=2:enable='{'+'.join(janelas)}'"


def _movimento_fundo(k: int, n: int, fps: int = 30) -> str:
    """Camada de trás (foto borrada): afasta devagar e escorrega para o lado oposto da frente."""
    N = max(n - 1, 1)
    e = f"(0.5-0.5*cos(PI*on/{N}))"
    lado = 1 if k % 2 else -1
    return (f"z='1.14-0.08*{e}':x='(iw-iw/zoom)*(0.5+{0.35 * lado:.2f}*({e}-0.5))'"
            f":y='(ih-ih/zoom)/2'")


def _movimento_frente(k: int, n: int, cfg: Cfg, fps: int = 30, punch: float = 0.0, fechado: bool = False,
                      pulsos: list[int] | None = None, chicote: tuple[bool, bool] = (False, False)) -> str:
    """Camada da frente (a foto inteira): aproxima com aceleração suave, deriva um pouco e soca nas
    palavras-chave. A foto fica parada no centro (Y_FOTO) enquanto cresce."""
    mov = cfg.b("imagens", "movimento", True)
    zi = max(0.06, min(0.4, cfg.f("imagens", "intensidade_zoom", 0.12) * 1.25)) if mov else 0.0
    N = max(n - 1, 1)
    e = f"(0.5-0.5*cos(PI*on/{N}))"
    lado = -1 if k % 2 else 1
    if fechado:                                  # mesma foto de novo: bem mais perto, em outro canto
        z = f"1.55+{zi * 0.5:.4f}*{e}"
        cx = 0.32 if k % 2 else 0.68
    else:
        z = f"1+{zi:.4f}*{e}" if k % 3 != 1 else f"{1 + zi:.4f}-{zi * 0.6:.4f}*{e}"
        cx = 0.5
    x = f"iw*{cx:.2f}-iw/zoom*{cx:.2f}+iw*0.012*{lado}*({e}-0.5)"
    y = f"ih*{Y_FOTO:.3f}-ih/zoom*{Y_FOTO:.3f}"
    if mov and cfg.b("imagens", "camera_na_mao", True):
        f1 = 1.1 + (k % 3) * 0.17
        x = f"{x}+iw*0.0025*sin(on/{fps}*{f1:.2f}+{k % 7})"
        y = f"{y}+ih*0.0018*sin(on/{fps}*{f1 * 0.8:.2f}+{(k + 1) % 7})"
    if punch > 0:
        z = f"({z})*(1+{punch:.3f}*max(0,1-on/7))"
    pulsos = [q for q in (pulsos or []) if 0 <= q < n - 2]
    if pulsos and mov:
        z = f"({z})*(1+{_socos(pulsos, forca=0.08)})"
        x = f"{x}+iw*0.006*({_tremor(pulsos)})"
    mx = "(iw-iw/zoom)"
    z, x = _chicote_zx(z, x, mx, n, chicote)
    return f"z='{z}':x='max(0,min({mx},{x}))':y='max(0,min((ih-ih/zoom),{y}))'"


VF_ANTIGO = (",hue=s=0.25,colorbalance=rs=0.10:gs=0.04:bs=-0.09:rm=0.05:bm=-0.05,"
             "eq=contrast=1.05:brightness='0.028*sin(t*41)*sin(t*13)':eval=frame")

# Todo clipe sai com o MESMO formato de cor (BT.709, faixa de TV). Antes, a foto (JPEG, faixa "cheia") e o
# vídeo do Pexels (faixa de TV) saíam diferentes, e o FFmpeg novo reinicia os filtros em cada troca dessas
# no meio da montagem — o que fazia o áudio perder pedaços e a voz sair na frente das legendas.
VF_COR = (",scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,"
          "setparams=range=tv:colorspace=bt709:color_primaries=bt709:color_trc=bt709")
ENC_COR = ["-color_range", "tv", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709"]


def escolher_transicao(k: int, cfg: Cfg, c: Cena) -> str:
    modo = sem_acento(cfg.s("estilo", "transicao", "mista")).lower()
    if modo.startswith("cort"):
        return "corte"
    if k > 1 and continua_abertura(c):
        return "corte"                             # 2.3: o gancho e a apresentação seguem sem tranco (a lousa fica)
    if k > 1 and c.anim == "lousa" and getattr(c, "plano_anterior", "") in ("lab", "lousa"):
        return "corte"                             # 3.0: o zoom na lousa (e o apagador) são desenhados na cena
    if k > 1 and c.anim == "boneco" and getattr(c, "plano_anterior", "") == "lousa":
        return "corte"                             # 3.0: a lousa termina com o zoom voltando para o laboratório
    if k > 1 and c.anim == "cena" and getattr(c, "continua_cena", False):
        return "corte"                             # 3.8: a montagem continua da fala de antes (sem flash nem deslize)
    if k > 1 and c.anim == "historia":             # 3.8: a história continua no mesmo lugar: sem flash
        h, ha = getattr(c, "historia", None), getattr(c, "historia_antes", None)
        if h is not None and ha is not None and h.cenario == ha.cenario and not h.close and not ha.close:
            return "corte"
        # 3.8.3: desenho animado não tem clarão, chicote nem glitch: o close entra num corte seco e a troca de
        # lugar escurece rapidinho
        if h is not None and ha is not None and (h.close or ha.close or h.cenario == ha.cenario):
            return "corte"
        if cfg.b("historias", "iris", True):        # 3.9: a íris fechou no fim da cena de antes e abre nesta
            return "corte"
        return "escurecer"
    if k == 1:                                     # abertura: "soco" de zoom, sem tela preta
        return "zoom" if c.tipo_midia != "anim" else "corte"
    if modo in TRANSICOES and modo != "mista":
        t = modo
    else:
        t = SEQ_MISTA[(k - 2) % len(SEQ_MISTA)]
    if c.tipo_midia == "anim" and t == "zoom":
        t = "flash"
    return t


def continua_abertura(c: Cena) -> bool:
    """2.3: a cena continua a abertura do programa (a apresentação, ou a lousa da abertura que já estava na tela)."""
    return bool(getattr(c, "apresentacao", False) or getattr(c, "lousa_abertura", False))


def _vf_transicao(t: str) -> str:
    if t == "escurecer":
        return ",fade=t=in:st=0:d=0.18"
    if t == "flash":
        return ",fade=t=in:st=0:d=0.18:color=white"
    if t == "luz":                    # clarão quente (luz vazando na lente) que some em 0,4 s
        f = "max(0,1-t/0.4)"
        return (f",eq=brightness='0.16*{f}':saturation='1+0.35*{f}':gamma_r='1+0.5*{f}':"
                f"gamma_g='1+0.12*{f}':gamma_b='1-0.22*{f}':eval=frame")
    if t == "glitch":
        return (",rgbashift=rh=-24:bh=24:rv=6:bv=-6:enable='lt(t,0.24)'"
                ",noise=alls=50:allf=t:enable='lt(t,0.24)'"
                ",eq=brightness=0.14:contrast=1.5:enable='between(t,0.07,0.13)'")
    return ""


def _cortes(c: Cena, partes: int, fps: int, minimo_s: float = 1.4) -> list[int]:
    """Quadros onde a imagem troca dentro da cena — logo antes de uma palavra começar."""
    n = c.quadros
    if partes <= 1:
        return []
    inicios = [int(round((a - c.inicio) * fps)) - 2 for a, _b, _w in c.palavras]
    minimo = int(fps * minimo_s)
    out, ult = [], 0
    for j in range(1, partes):
        alvo = n * j / partes
        perto = [s for s in inicios if abs(s - alvo) <= fps * 1.0]
        q = min(perto, key=lambda s: abs(s - alvo)) if perto else int(round(alvo))
        if q - ult >= minimo and n - q >= minimo:
            out.append(q)
            ult = q
    return out


ANIM_ELENCO = ("boneco", "meme", "cena", "experimento", "lousa", "mapa_desenho", "construir", "rodada")   # 3.3


DUR_TITULO_DESENHO = 3.2      # 2.2: quanto tempo o título do E se...? fica no começo


def titulo_desenhado(modo: str, cfg: Cfg, titulo: str) -> bool:
    """2.2: nos vídeos do E se...? o título do começo é desenhado no estilo do desenho (com os apresentadores)."""
    return tem_elenco(modo) and bool(titulo) and cfg.b("elenco", "titulo_no_comeco", True)


def _lousa_do_video(ctx: Contexto, cfg: Cfg, dupla: tuple) -> Any:
    """2.3: a lousa da abertura (montada uma vez por vídeo). Se der erro, o vídeo sai com a lousa normal."""
    if ctx.lousa is None:
        import fabrica_programa as FP
        try:                                     # 3.6: começando explicando, a lousa não entrega o tema
            ctx.lousa = FP.montar("" if getattr(ctx, "explicando", False) else ctx.titulo,
                                  tuple(str(q) for q in tuple(dupla)[:3]), str(achar_fonte(cfg) or ""),
                                  ctx.nome_programa or FP.nome_programa(cfg))
        except Exception as e:  # noqa: BLE001
            ctx.lousa = False
            ctx.avisos.append(f"não consegui desenhar a lousa da abertura ({e}); o vídeo saiu sem ela")
            registrar_falha("lousa da abertura", e)
    return ctx.lousa or None


def _render_anim(c: Cena, k: int, n: int, saida: Path, efeitos: str, cfg: Cfg, trab: Path,
                 ctx: Contexto | None) -> None:
    import fabrica_anim as FA
    fps = cfg.i("video", "fps", 30)
    if c.anim == "historia":                         # 3.3 (item 42): as Histórias (cenário + personagens + close)
        import fabrica_historias as FH
        ca = FA.Ctx(ffmpeg=FFMPEG, fps=fps, fonte=achar_fonte(cfg), fonte_serif=achar_fonte_serif() or achar_fonte(cfg),
                    fonte_corpo=achar_fonte_corpo() or achar_fonte(cfg), acento=ACENTO_MODO.get("historias", ACENTO),
                    destaque=cor_rgb(cfg.s("estilo", "cor_destaque", "amarelo")), cache=P_CACHE / "geo",
                    http_json=http_json, imagem_ref=None, sp=SP, semente=k)
        ch = getattr(c, "historia", None) or FH.CenaHistoria()
        pico = str(getattr(ctx, "pico", "") or "") if ctx is not None else ""
        lento = bool(ch.close) or (pico != "" and pico == str(c.num))     # câmera lenta nos momentos fortes
        com_tit = k == 1 and ctx is not None and bool(getattr(ctx, "titulo", "")) and \
            cfg.b("elenco", "titulo_no_comeco", True)
        inserto = None
        mi = getattr(c, "mapa_inserto", None)
        if mi:                                       # 3.9.1: o mapa mostrando onde fica o lugar citado
            try:
                import types
                import fabrica_mapa as FMAP
                cm = types.SimpleNamespace(anim_dados=mi[0], texto=c.texto, palavras=c.palavras,
                                           inicio=c.inicio + mi[1], num=c.num)
                des_m, _plano = FMAP.montar(cm, mi[2] - mi[1], ca)
                inserto = (mi[1], mi[2], lambda tt, _d=des_m: _d.quadro(tt).convert("RGB"))
            except Exception as e:  # noqa: BLE001 — sem o mapa, a cena sai igual
                if ctx is not None:
                    ctx.avisos.append(f"cena {c.num}: não consegui desenhar o mapa de {mi[0]} ({e})")
        quadros = FH.quadros(c, n, ca, ch, lento=lento, anterior=getattr(c, "historia_antes", None),
                             titulo_ate=DUR_TITULO_DESENHO if com_tit else 0.0,   # 3.8.3: o balão depois do título
                             depois=getattr(c, "historia_depois", None),          # 3.9: quem sai, a íris
                             acao=cfg.b("historias", "detalhes", True), iris=cfg.b("historias", "iris", True),
                             inserto=inserto)
        if com_tit:
            quadros = FH.com_titulo(quadros, ctx.titulo, ca, DUR_TITULO_DESENHO)  # type: ignore[union-attr]
        FA.codificar(quadros, n, ca, saida, efeitos)
        return
    if c.anim in ANIM_ELENCO:                        # 2.2: o elenco (laboratório, cena animada, experimento, meme)
        import fabrica_bonecos as FB
        ca = FA.Ctx(ffmpeg=FFMPEG, fps=fps, fonte=achar_fonte(cfg), fonte_serif=achar_fonte_serif() or achar_fonte(cfg),
                    fonte_corpo=achar_fonte_corpo() or achar_fonte(cfg), acento=ACENTO_MODO.get("hipoteticos", ACENTO),
                    destaque=cor_rgb(cfg.s("estilo", "cor_destaque", "amarelo")), cache=P_CACHE / "geo",
                    http_json=http_json, imagem_ref=None, sp=SP, semente=k)
        ca.dupla = tuple(getattr(ctx, "dupla", None) or ("P", "E"))
        if ctx is not None:                                       # 3.0: a lousa de perto (o que ficou escrito)
            ca.estado_lousa, ca.nome_programa = ctx.lousa_giz, ctx.nome_programa
        y_fx = y_legenda_fixa(cfg)                               # 3.1: a legenda parada em cima da placa "LAB"
        ca.sem_placa = y_fx is not None and abs(y_fx - 1452) < 170
        ca.lousa_zoom, ca.lousa_mao = cfg.b("elenco", "lousa_zoom", True), cfg.b("elenco", "lousa_mao", True)
        ca.mapa_nomes = cfg.b("elenco", "mapa_nomes", True)                  # 3.2
        aplicar_opcoes_cenas(cfg)                                 # 3.6/3.7: nomes, ações, gente e animação
        ca.desenhos_lab = cfg.b("elenco", "desenhos_lab", True) and y_fx is not None and \
            not (480 < y_fx < 960)                       # 3.2: com a legenda na lousa do fundo, não desenha nela
        ca.selo_numero = cfg.b("elenco", "selo_numero", True)
        ca.close_reacao = cfg.b("elenco", "close_reacao", True)               # 3.3: close na palavra forte
        explicando = bool(getattr(ctx, "explicando", False))
        if ctx is not None and ctx.lousa_abertura:                # 2.3: o título vai na lousa (não por cima)
            if c.lousa_abertura:
                ca.lousa = _lousa_do_video(ctx, cfg, ca.dupla)
        elif titulo_desenhado(getattr(ctx, "modo", ""), cfg, getattr(ctx, "titulo", "")) and not explicando:
            ca.titulo, ca.dur_titulo = ctx.titulo, DUR_TITULO_DESENHO   # type: ignore[union-attr]
        if explicando and getattr(c, "recapitulacao", False) and \
                titulo_desenhado(getattr(ctx, "modo", ""), cfg, getattr(ctx, "titulo", "")):
            ca.titulo, ca.dur_titulo = ctx.titulo, DUR_TITULO_DESENHO   # 3.6: o título aparece na recapitulação
            ca.titulo_recap = True
        if k == 1 and ctx is not None and cfg.b("elenco", "close_no_comeco", True) and c.anim in ("boneco", "lousa",
                                                                                                "cena", "experimento"):
            ca.close_inicial = "" if explicando else (ctx.titulo or "")   # 3.3: abre num close (3.6: sem o título)
        primeira = ctx is not None and not getattr(ctx, "bonecos_entraram", False) and c.anim == "boneco"
        if ctx is not None and c.anim == "boneco":
            ctx.bonecos_entraram = True
        FB.renderizar(c, n, ca, saida, efeitos, trab, cfg, primeira)
        if ctx is not None:
            ctx.avisos.extend(f"cena {c.num}: {x}" for x in ca.avisos)
        c.sfx = list(getattr(c, "sfx_bonecos", []) or [])
        return
    ref = None
    if c.ref:
        arq, tipo = c.ref
        if tipo == "img":
            ref = arq
        else:
            ref = trab / f"ref_{k:03d}.jpg"
            try:
                rodar([FFMPEG, "-y", "-ss", "1", "-i", arq, "-frames:v", "1", "-q:v", "3", ref])
            except Exception:  # noqa: BLE001
                ref = None
    fonte = achar_fonte(cfg)
    ca = FA.Ctx(ffmpeg=FFMPEG, fps=fps, fonte=fonte, fonte_serif=achar_fonte_serif() or fonte,
                fonte_corpo=achar_fonte_corpo() or fonte, acento=ACENTO_MODO.get(getattr(ctx, "modo", ""), ACENTO),
                destaque=cor_rgb(cfg.s("estilo", "cor_destaque", "amarelo")), cache=P_CACHE / "geo",
                http_json=http_json, imagem_ref=ref, sp=SP, semente=k)
    if c.anim == "infografico":                     # 3.3 (item 40): o desenho de explicador (usa a fala também)
        import fabrica_infografico as FI
        FI.renderizar(c.anim_dados, c.texto, n, ca, saida, efeitos)
        if ctx is not None:
            ctx.avisos.extend(f"cena {c.num}: {x}" for x in ca.avisos)
        try:
            c.sfx = list(FI.momentos(c.anim_dados, c.texto, n, fps))
        except Exception:  # noqa: BLE001
            c.sfx = []
        return
    FA.renderizar(c.anim, c.anim_dados, n, ca, saida, efeitos)
    if ctx is not None:
        ctx.avisos.extend(f"cena {c.num}: {x}" for x in ca.avisos)
    try:
        c.sfx = list(FA.momentos(c.anim, c.anim_dados, n, fps))
    except Exception:  # noqa: BLE001
        c.sfx = []


def _vf_clipe(n: int, fps: int, punch: float, pulsos: list[int], chicote: tuple[bool, bool]) -> str:
    """Movimento extra para vídeos e animações (que não passam pelo zoompan das fotos): soco de entrada,
    socos nas palavras-chave e o chicote. Vazio quando não há nada a fazer."""
    pulsos = [q for q in pulsos if 0 <= q < n - 2]
    if punch <= 0 and not pulsos and not any(chicote):
        return ""
    z = "1"
    if punch > 0:
        z = f"(1+{punch:.3f}*max(0,1-in/7))"
    x = "(iw-iw/zoom)/2"
    if pulsos:
        z = f"{z}*(1+{_socos(pulsos, 'in', 0.06)})"
        x = f"{x}+iw*0.006*({_tremor(pulsos, 'in')})"
    z, x = _chicote_zx(z, x, "(iw-iw/zoom)", n, chicote, "in")
    return (f",zoompan=z='{z}':x='max(0,min(iw-iw/zoom,{x}))':y='(ih-ih/zoom)/2':d=1:s={W}x{H}:fps={fps}"
            + _borrao_chicote(n, chicote))


def _vf_reenquadrar(n: int, fps: int, cortes: list[int], forca: float = 0.08) -> str:
    """3.3 (item 27): nas cenas desenhadas dos fatos (mapa, número, jornal, infográfico...), um corte de enquadramento
    (zoom seco, alternando perto e longe) a cada ~1,6 s, no começo de uma palavra — conta como uma mudança na tela,
    igual aos cortes das fotos. Antes essas cenas não tinham corte nenhum, e um vídeo de fatos com muitas delas ficava
    com 5 ou 6 mudanças a cada 10 s (a meta é 10)."""
    cortes = [q for q in cortes if 0 < q < n - 2]
    if not cortes:
        return ""
    soma = "+".join(f"gte(in,{q})" for q in cortes)
    return (f",zoompan=z='1+{forca:.3f}*mod({soma},2)':x='(iw-iw/zoom)/2':y='(ih-ih/zoom)/2':d=1:s={W}x{H}"
            f":fps={fps}")


def plano_cena(c: Cena, k: int, total: int, cfg: Cfg, prox_trans: str = "") -> list[dict]:
    """O que cada pedaço ("tomada") da cena faz: qual imagem, o movimento (expressões do zoompan) e os efeitos.

    Usado pelo render_cena e pela prévia animada dos Ajustes — assim a prévia mexe a imagem exatamente
    como o vídeo final."""
    fps = cfg.i("video", "fps", 30)
    n = c.quadros
    if not c.transicao:
        c.transicao = escolher_transicao(k, cfg, c)
    ultima = k == total
    chaves = momentos_chave(c, fps) if cfg.b("imagens", "soco_na_palavra_chave", True) else []
    entra_chicote = c.transicao == "chicote"
    sai_chicote = prox_trans == "chicote" and not ultima
    midias: list[tuple[Path, str]] = [(c.arquivo_midia or fundo_escuro(), c.tipo_midia or "img")] + list(c.extras)
    partes = tomadas_desejadas(c.duracao, cfg)
    minimo_corte = 1.4
    if c.gancho:                                    # 2.2: cortes rápidos no gancho (o ritmo dos reels)
        partes = max(partes, min(5, math.ceil(c.duracao / 1.05)))
        minimo_corte = 0.75
    if len(midias) < partes and any(t == "vid" for _a, t in midias):
        partes = len(midias)                        # vídeo não é "recortado": só troca se houver outro
    if not c.gancho and cfg.b("imagens", "cortes_no_ritmo", True):   # 3.3: cortes no ritmo das palavras (item 27)
        partes = max(partes, min(6, math.ceil(c.duracao / 1.6)))
        minimo_corte = 1.0
    cortes = _cortes(c, partes, fps, minimo_corte)
    cart = c.cartela
    q0 = q1 = -1
    if cart is not None:                            # 2.2: a cartela da palavra-chave é uma tomada só dela
        q0 = max(1, int(round((cart.ini - c.inicio) * fps)))
        q1 = min(n, int(round((cart.fim - c.inicio) * fps)))
        if q1 - q0 < 8:
            cart = None
        else:
            folga = int(fps * 0.4)
            cortes = [q for q in cortes if q <= q0 - folga or q >= q1 + folga] + [q for q in (q0, q1) if q < n]
    if c.gancho and any(t == "vid" for _a, t in midias):
        import fabrica_abertura as FAB             # vídeo não se recorta: o ritmo vem dos socos de zoom
        chaves = sorted(set(chaves + FAB.pulsos_do_gancho(c, fps)))
    limites = [0] + sorted(set(q for q in cortes if 0 < q < n)) + [n]
    modo = cfg.s("imagens", "modo_imagem", "auto").lower()
    tomadas = []
    m = -1                                          # quantas tomadas com mídia já foram (a cartela não conta)
    usado: dict[str, int] = {}                      # quadros já mostrados de cada vídeo (a próxima tomada continua)
    for j in range(len(limites) - 1):
        nq = limites[j + 1] - limites[j]
        if cart is not None and limites[j] == q0:
            tomadas.append({"j": j, "q0": limites[j], "n": nq, "arq": None, "tipo": "cartela", "fechado": False,
                            "chicote": (False, False), "efeitos": "", "punch": 0.0, "pulsos": [], "transicao": "",
                            "fade_saida": False, "antigo": False, "camadas": False, "cartela": True})
            continue
        m += 1
        arq, tipo = midias[m % len(midias)]
        fechado = m >= len(midias) or (c.repetida and m == 0)   # mesma foto de novo: recorte fechado
        primeira, ultima_tomada = j == 0, j == len(limites) - 2
        chicote = (entra_chicote and primeira, sai_chicote and ultima_tomada)
        efeitos = _vf_transicao(c.transicao) if (primeira and not entra_chicote and k > 1) else ""   # 3.3: o 1º quadro já é a imagem
        fade_saida = ultima and ultima_tomada and not cfg.b("retencao", "final_em_loop", True)
        if fade_saida:
            efeitos += f",fade=t=out:st={max(0.0, nq / fps - 0.7):.3f}:d=0.7"
        punch = 0.09 if (primeira and c.transicao == "zoom") else (0.045 if j > 0 else 0.0)
        if j > 0 and (c.gancho or limites[j] == q1):
            punch = 0.075                           # 2.2: no gancho cada corte é um "pulo" de zoom
        pulsos = [q - limites[j] for q in chaves if limites[j] <= q < limites[j + 1]]
        chave_uso = str(arq)
        ss = usado.get(chave_uso, 0) / fps if tipo == "vid" else 0.0
        usado[chave_uso] = usado.get(chave_uso, 0) + nq
        t: dict = {"j": j, "q0": limites[j], "n": nq, "arq": arq, "tipo": tipo, "fechado": fechado,
                   "chicote": chicote, "efeitos": efeitos, "punch": punch, "pulsos": pulsos,
                   "transicao": c.transicao if primeira else "", "fade_saida": fade_saida,
                   "antigo": bool(c.antigo), "camadas": False, "ss": ss}
        if tipo == "img":
            # 3.3 (item 43): na 1ª tomada do vídeo a foto enche a tela (o 1º quadro é a "capa" no feed; foto
            # pequena flutuando no escuro passa batido)
            capa_1 = k == 1 and j == 0 and modo != "desfocar" and cfg.b("imagens", "primeira_cheia", True)
            if usar_camadas(arq, modo) and not capa_1:
                t["camadas"] = True
                t["mov_fundo"] = _movimento_fundo(k + 2 * j, nq, fps)
                t["mov"] = _movimento_frente(k + 2 * j, nq, cfg, fps, punch, fechado, pulsos, chicote)
            else:
                t["mov"] = _movimento(k + 2 * j, nq, cfg, fps, punch, fechado, pulsos, chicote)
                t["modo_prep"] = "cobrir" if modo != "desfocar" else modo
        tomadas.append(t)
    return tomadas


# ---------------------------------------------------------------- 3.4 (item 11): 3D e 2,5D
ESTILOS_PROFUNDIDADE = {"normal": "Normal", "25d": "2,5D", "3d": "3D"}


def estilo_profundidade(cfg: Cfg, modo: str) -> str:
    v = re.sub(r"[^a-z0-9]", "", sem_acento((cfg.s("profundidade", modo_valido(modo), "normal") or "").lower()))
    return {"25d": "25d", "25": "25d", "2d5": "25d", "3d": "3d", "3": "3d"}.get(v, "normal")


def _mascara_centro(trab: Path) -> Path:
    """A máscara do "centro da cena" (elipse com a borda bem suave) usada no 2,5D."""
    arq = trab / "mascara_25d.png"
    if not arq.exists():
        from PIL import Image, ImageDraw, ImageFilter
        m = Image.new("L", (W // 4, H // 4), 0)
        ImageDraw.Draw(m).ellipse([W // 4 * 0.10, H // 4 * 0.14, W // 4 * 0.90, H // 4 * 0.80], fill=255)
        m.filter(ImageFilter.GaussianBlur(W // 4 * 0.09)).resize((W, H), Image.BICUBIC).save(arq)
    return arq


def grafo_profundidade(estilo: str, n: int, fps: int, intens: float = 1.0) -> str:
    """O filtro do FFmpeg de cada estilo. Cada cena começa e termina reta (sin de 0 a pi), então os cortes e a emenda
    do fim no começo continuam iguais. [0:v] = a cena; [1:v] = a máscara (só no 2,5D). Sai em [v]."""
    d = max(1.0, n / max(1, fps))
    k = max(0.3, min(1.8, intens))
    if estilo == "3d":
        a = f"({0.22 * k:.3f}*sin(2*PI*on/{max(2, n)}))"          # giro (yaw) para um lado e para o outro
        b = f"(0.06*{k:.2f}*sin(PI*on/{max(2, n)}))"               # e uma leve chegada para a frente
        x0, x1 = f"W/2-W/2*cos({a})*(1+{b})", f"W/2+W/2*cos({a})*(1+{b})"
        ye, yd = f"H/2*(1+0.45*sin({a}))*(1+{b})", f"H/2*(1-0.45*sin({a}))*(1+{b})"
        return (f"[0:v]split=2[a][b];"
                f"[a]scale={W // 6}:{H // 6},gblur=sigma=6,scale={W}:{H},eq=brightness=-0.28:saturation=1.25[fundo];"
                f"[b]scale={int(W * 0.80) // 2 * 2}:{int(H * 0.80) // 2 * 2},format=rgba,"
                f"pad={W}:{H}:(ow-iw)/2:(oh-ih)/2:color=black@0,"
                f"perspective=x0='{x0}':y0='H/2-{ye}':x1='{x1}':y1='H/2-{yd}':"
                f"x2='{x0}':y2='H/2+{ye}':x3='{x1}':y3='H/2+{yd}':interpolation=linear:sense=destination:eval=frame,"
                f"split=2[cartao][s];"
                f"[s]colorchannelmixer=rr=0:gg=0:bb=0:aa=0.55,boxblur=22:2[sombra];"
                f"[fundo][sombra]overlay=0:{int(34 * k)}:format=auto[f2];[f2][cartao]overlay=0:0:format=auto,"
                f"format=yuv420p[v]")
    # 2,5D: o fundo (a própria cena, maior e desfocada) quase parado; o centro chega para a frente e volta
    z = f"(1+{0.11 * k:.3f}*sin(PI*t/{d:.3f}))"
    return (f"[0:v]split=2[a][b];"
            f"[a]scale={int(W * 1.06) // 2 * 2}:-2,crop={W}:{H}:(iw-ow)/2+(iw-ow)/2*0.8*sin(PI*t/{d:.3f}):(ih-oh)/2,"
            f"gblur=sigma={3.5 * k:.1f},eq=brightness=-0.06[fundo];"
            f"[b]scale=w='trunc({W}*{z}/2)*2':h=-2:eval=frame,crop={W}:{H}:(iw-ow)/2:(ih-oh)/2*0.9,format=rgba[frente];"
            f"[1:v]format=gray,scale={W}:{H}[m];[frente][m]alphamerge[recorte];"
            f"[fundo][recorte]overlay=0:0:format=auto,format=yuv420p[v]")


def aplicar_profundidade(clip: Path, estilo: str, cfg: Cfg, trab: Path) -> None:
    """Passa a cena pronta pelo estilo 3D/2,5D (antes da legenda: a legenda continua reta e nítida)."""
    if estilo not in ("25d", "3d") or not clip.exists():
        return
    fps = cfg.i("video", "fps", 30)
    n = max(2, int(round(duracao_midia(clip) * fps)))
    fc = grafo_profundidade(estilo, n, fps, cfg.f("profundidade", "intensidade", 1.0))
    ent = ["-i", clip] + (["-loop", "1", "-i", _mascara_centro(trab)] if estilo == "25d" else [])
    tmp = clip.with_name(clip.stem + "_prof.mp4")
    rodar([FFMPEG, "-y", *ent, "-filter_complex", fc, "-map", "[v]", "-frames:v", n, "-an",
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "17", "-pix_fmt", "yuv420p", *ENC_COR, "-r", str(fps),
           tmp])
    tmp.replace(clip)


def render_cena(c: Cena, k: int, total: int, trab: Path, cfg: Cfg, ctx: Contexto | None = None,
                prox_trans: str = "") -> Path:
    fps = cfg.i("video", "fps", 30)
    n = c.quadros
    if not c.transicao:
        c.transicao = escolher_transicao(k, cfg, c)
    ultima = k == total
    enc = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "16", "-pix_fmt", "yuv420p", *ENC_COR, "-r", str(fps)]
    c.clips = []
    entra_chicote = c.transicao == "chicote"
    sai_chicote = prox_trans == "chicote" and not ultima
    if c.tipo_midia == "anim":
        saida = trab / f"cena_{k:03d}.mp4"
        efeitos = ("" if (entra_chicote or k == 1) else _vf_transicao(c.transicao)) + \
            _vf_clipe(n, fps, 0.0, [], (entra_chicote, sai_chicote))
        if c.anim not in ANIM_ELENCO + ("historia",) and cfg.b("imagens", "cortes_no_ritmo", True) and \
                not (ultima and cfg.b("retencao", "final_em_loop", True)):   # 3.3 (item 27): o desenho também corta
            efeitos += _vf_reenquadrar(n, fps, _cortes(c, max(1, min(6, math.ceil(c.duracao / 1.6))), fps, 1.0))
        if ultima and not cfg.b("retencao", "final_em_loop", True):
            efeitos += f",fade=t=out:st={max(0.0, n / fps - 0.7):.3f}:d=0.7"
        _render_anim(c, k, n, saida, efeitos, cfg, trab, ctx)
        c.clips, c.clip = [saida], saida
        return saida

    for t in plano_cena(c, k, total, cfg, prox_trans):
        j, nq, arq, tipo, efeitos = t["j"], t["n"], t["arq"], t["tipo"], t["efeitos"]
        chicote = t["chicote"]
        saida = trab / f"cena_{k:03d}_{j}.mp4"
        if t.get("cartela"):                        # 2.2: a palavra-chave do gancho na tela toda
            _render_cartela(c, nq, saida, trab, cfg)
            c.clips.append(saida)
            continue
        antigo = VF_ANTIGO if c.antigo else ""
        if tipo == "img" and t["camadas"]:
            fundo_p, frente_p = trab / f"fundo_{sha(str(arq))}.jpg", trab / f"frente_{sha(str(arq))}.png"
            if not (fundo_p.exists() and frente_p.exists()):
                preparar_camadas(arq, fundo_p, frente_p)
            fc = (f"[0:v]zoompan={t['mov_fundo']}:d={nq}:s={W}x{H}:fps={fps},setsar=1[bg];"
                  f"[1:v]format=rgba,zoompan={t['mov']}:d={nq}:s={W}x{H}:fps={fps},setsar=1[fg];"
                  f"[bg][fg]overlay=0:0:format=auto{_borrao_chicote(nq, chicote)}{antigo}{efeitos}{VF_COR}")
            rodar([FFMPEG, "-y", "-i", fundo_p, "-i", frente_p, "-filter_complex", fc,
                   "-frames:v", nq, "-an", *enc, saida])
        elif tipo == "img":
            prep = trab / f"img_{sha(str(arq))}.jpg"
            if not prep.exists():
                preparar_imagem(arq, prep, t["modo_prep"])
            vf = (f"zoompan={t['mov']}:d={nq}"
                  f":s={W}x{H}:fps={fps},setsar=1{_borrao_chicote(nq, chicote)}{antigo}{efeitos}{VF_COR}")
            rodar([FFMPEG, "-y", "-i", prep, "-vf", vf, "-frames:v", nq, "-an", *enc, saida])
        else:
            larg, alt = _dimensoes(arq)
            deitado = larg and alt and larg / alt > 0.9
            extra = _vf_clipe(nq, fps, t["punch"], t["pulsos"], chicote)
            if deitado and cfg.s("imagens", "modo_video", "cobrir").lower().startswith("desf"):
                vf = (f"fps={fps},split[a][b];"
                      f"[a]scale={W // 4}:{H // 4}:force_original_aspect_ratio=increase,crop={W // 4}:{H // 4},"
                      f"boxblur=8:2,scale={W}:{H},eq=brightness=-0.22[bg];"
                      f"[b]scale={W}:-2[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2{extra},setsar=1{efeitos}{VF_COR}")
            else:
                vf = (f"fps={fps},scale={W}:{H}:force_original_aspect_ratio=increase:flags=bicubic,"
                      f"crop={W}:{H}{extra},setsar=1{efeitos}{VF_COR}")
            ss = []
            if t.get("ss", 0) > 0.05:                  # 2.2: continua de onde parou (depois da cartela)
                dv = duracao_midia(Path(arq))
                ini_v = t["ss"] % dv if dv > 0.5 else 0.0
                ss = ["-ss", f"{ini_v:.3f}"] if ini_v > 0.05 else []
            rodar([FFMPEG, "-y", "-stream_loop", "-1", *ss, "-i", arq, "-vf", vf,
                   "-frames:v", nq, "-an", *enc, saida])
        c.clips.append(saida)
    c.clip = c.clips[0]
    return c.clips[0]


def _render_cartela(c: Cena, n: int, saida: Path, trab: Path, cfg: Cfg) -> None:
    """2.2: a cartela da palavra-chave: o fundo é o último quadro da tomada anterior (desfocado na cartela)."""
    from PIL import Image
    import fabrica_abertura as FAB
    import fabrica_anim as FA
    fps = cfg.i("video", "fps", 30)
    fundo = None
    if c.clips:
        q = trab / f"cartela_fundo_{c.num}.jpg"
        try:
            rodar([FFMPEG, "-y", "-sseof", "-0.1", "-i", c.clips[-1], "-frames:v", "1", "-q:v", "3", q])
            with Image.open(q) as im:
                fundo = im.convert("RGB").copy()
        except Exception:  # noqa: BLE001
            fundo = None
    if fundo is None and c.arquivo_midia and c.tipo_midia == "img":
        try:
            with Image.open(c.arquivo_midia) as im:
                fundo = im.convert("RGB").copy()
        except Exception:  # noqa: BLE001
            fundo = None
    if fundo is None:
        fundo = Image.new("RGB", (W, H), (24, 12, 20))
    fonte = achar_fonte(cfg) or (P_FONTES / "Anton-Regular.ttf")
    ca = FA.Ctx(ffmpeg=FFMPEG, fps=fps, sp=SP)
    destaque = cor_rgb(cfg.s("estilo", "cor_destaque", "amarelo"))
    FA.codificar(FAB.quadros(n, fps, fundo, c.cartela, ACENTO, destaque, str(fonte), c.num), n, ca, saida)
    if cfg.b("abertura", "som_da_cartela", True):
        c.sfx = list(c.sfx) + FAB.sfx(c.cartela, c.inicio)


def _dimensoes(p: Path) -> tuple[int, int]:
    try:
        r = subprocess.run([FFPROBE, "-v", "error", "-select_streams", "v:0", "-show_entries",
                            "stream=width,height", "-of", "csv=p=0:s=x", str(p)],
                           capture_output=True, text=True, timeout=60, **SP)
        w, h = r.stdout.strip().splitlines()[0].split("x")[:2]
        return int(w), int(h)
    except Exception:
        return 0, 0


# ======================================================================
#  Fonte, legendas, capa
# ======================================================================
FONTES_EMBUTIDAS = {          # vêm na pasta "fontes" (licença livre OFL; ver os arquivos OFL_*.txt)
    "archivo black": "ArchivoBlack-Regular.ttf",
    "anton": "Anton-Regular.ttf",
    "poppins": "Poppins-Bold.ttf",                  # 1.8: letra dos vídeos de referência (legenda "prévia")
}
FONTE_PADRAO = "ArchivoBlack-Regular.ttf"
FONTES_SISTEMA = {"arial black": ["ariblk.ttf", "Arial Black.ttf"], "impact": ["impact.ttf", "Impact.ttf"],
                  "segoe ui black": ["seguibl.ttf"], "arial": ["arialbd.ttf", "Arial Bold.ttf"]}


def achar_fonte(cfg: Cfg) -> Path | None:
    pedida = (cfg.s("estilo", "fonte", "auto") or "auto").strip()
    if pedida.lower() != "auto":
        chave = pedida.lower()
        if chave in FONTES_EMBUTIDAS and (P_FONTES / FONTES_EMBUTIDAS[chave]).exists():
            return P_FONTES / FONTES_EMBUTIDAS[chave]
        if chave in FONTES_SISTEMA:
            achou = _fonte_sistema(FONTES_SISTEMA[chave])
            if achou:
                return achou
        for c in (P_FONTES / pedida, Path(pedida)):
            if c.exists() and c.is_file():
                return c
    if P_FONTES.exists():           # fontes que a pessoa pôs na pasta "fontes" vêm primeiro
        embutidas = set(FONTES_EMBUTIDAS.values())
        proprias = sorted(p for p in list(P_FONTES.glob("*.ttf")) + list(P_FONTES.glob("*.otf"))
                          if p.name not in embutidas)
        if proprias:
            return proprias[0]
        if (P_FONTES / FONTE_PADRAO).exists():
            return P_FONTES / FONTE_PADRAO
    windir = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
    cands = [windir / "ariblk.ttf", windir / "impact.ttf", windir / "arialbd.ttf", windir / "segoeuib.ttf",
             Path("/System/Library/Fonts/Supplemental/Arial Black.ttf"),
             Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
             Path("/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf")]
    for c in cands:
        if c.exists():
            return c
    return None


def _fonte_sistema(nomes: list[str]) -> Path | None:
    pastas = [Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"]
    if os.environ.get("LOCALAPPDATA"):
        pastas.append(Path(os.environ["LOCALAPPDATA"]) / "Microsoft" / "Windows" / "Fonts")
    pastas += [Path("/usr/share/fonts/truetype/dejavu"), Path("/usr/share/fonts/truetype/liberation"),
               Path("/System/Library/Fonts/Supplemental"), Path("/Library/Fonts")]
    for nome in nomes:
        for pasta in pastas:
            c = pasta / nome
            if c.exists():
                return c
    return None


def achar_fonte_serif() -> Path | None:          # manchete de jornal
    return _fonte_sistema(["georgiab.ttf", "timesbd.ttf", "DejaVuSerif-Bold.ttf", "LiberationSerif-Bold.ttf",
                           "Georgia Bold.ttf", "Times New Roman Bold.ttf"])


def achar_fonte_corpo() -> Path | None:          # textos pequenos das animações
    return _fonte_sistema(["segoeuib.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf", "LiberationSans-Bold.ttf",
                           "Arial Bold.ttf"])


def achar_fonte_mono() -> Path | None:           # letreiros "@" (máquina de escrever)
    return _fonte_sistema(["consolab.ttf", "courbd.ttf", "lucon.ttf", "DejaVuSansMono-Bold.ttf",
                           "LiberationMono-Bold.ttf", "Courier New Bold.ttf"])


def cor_rgb(nome: str, padrao: str = "amarelo") -> tuple[int, int, int]:
    return CORES_DESTAQUE.get((nome or "").strip().lower(), CORES_DESTAQUE[padrao])


def ler_nomes_fonte(p: Path) -> dict:
    """Lê direto do arquivo (.ttf/.otf/.ttc) os nomes e as medidas que o libass usa.

    Chaves: 1 família, 2 estilo, 4 nome completo, 6 nome PostScript, "peso", "upm" (unidades por em),
    "asc"/"desc" (usWinAscent/usWinDescent, que o libass usa para o tamanho) e "caps" (altura das maiúsculas)."""
    import struct
    out: dict = {}
    try:
        dados = p.read_bytes()
        base = struct.unpack(">I", dados[12:16])[0] if dados[:4] == b"ttcf" else 0
        ntab = struct.unpack(">H", dados[base + 4:base + 6])[0]
        tabs = {}
        for i in range(ntab):
            rec = base + 12 + 16 * i
            off, tam = struct.unpack(">II", dados[rec + 8:rec + 16])
            tabs[dados[rec:rec + 4]] = (off, tam)
        if b"name" in tabs:
            off = tabs[b"name"][0]
            _fmt, cnt, str_off = struct.unpack(">HHH", dados[off:off + 6])
            melhor: dict = {}
            for i in range(cnt):
                r0 = off + 6 + 12 * i
                plat, enc, lang, nid, ln, so = struct.unpack(">HHHHHH", dados[r0:r0 + 12])
                if nid not in (1, 2, 4, 6, 16, 17):
                    continue
                bruto = dados[off + str_off + so:off + str_off + so + ln]
                if plat == 3:
                    txt, prio = bruto.decode("utf-16-be", errors="ignore"), (0 if lang == 0x409 else 1)
                elif plat == 1 and enc == 0:
                    txt, prio = bruto.decode("mac_roman", errors="ignore"), 2
                else:
                    continue
                txt = txt.strip().strip("\x00")
                if txt and (nid not in melhor or prio < melhor[nid][0]):
                    melhor[nid] = (prio, txt)
            out.update({k: v[1] for k, v in melhor.items()})
        if b"head" in tabs:
            off = tabs[b"head"][0]
            out["upm"] = struct.unpack(">H", dados[off + 18:off + 20])[0]
        if b"OS/2" in tabs:
            off, tam = tabs[b"OS/2"]
            out["peso"] = struct.unpack(">H", dados[off + 4:off + 6])[0]
            if tam >= 78:
                out["asc"], out["desc"] = struct.unpack(">HH", dados[off + 74:off + 78])
            if tam >= 90:
                out["caps"] = struct.unpack(">h", dados[off + 88:off + 90])[0]
    except Exception:  # noqa: BLE001
        pass
    return out


def info_fonte(p: Path | None) -> tuple[str, bool]:
    """Nome para o campo Fontname do ASS e se pede negrito.

    Usa o NOME COMPLETO gravado na fonte ("Arial Black"), que o libass encontra sempre. A família que o
    Pillow devolve pode ser a "família tipográfica" ("Arial", estilo "Black"): com ela o libass escolhia
    o Arial comum, fino e mais largo, e as palavras da legenda encavalavam (bug da v1.4)."""
    if not p:
        return "Arial", True
    n = ler_nomes_fonte(p)
    nome = n.get(4) or n.get(1) or n.get(6)
    if nome:
        return nome, False
    try:
        from PIL import ImageFont
        fam, estilo = ImageFont.truetype(str(p), 40).getname()
        return fam or "Arial", "bold" in (estilo or "").lower()
    except Exception:
        return "Arial", True


def _tem_glifo(caminho: str, ch: str) -> bool:
    """3.2.1: a fonte tem o desenho dessa letra? (3.3: a mesma conferência de todos os desenhos, em fabrica_texto)"""
    if not caminho or ch.isspace():
        return True
    import fabrica_texto as FTX
    return FTX.tem_glifo(caminho, ch)


_TROCA_GLIFO = {"−": "-", "–": "-", "—": "-", "·": ".", "×": "x"}


def tamanho_sinal(sinal: str, dc: float, med: Any, tam: int) -> int:
    """3.2.1: o tamanho da letra do sinal (+ − 0) para ele ocupar a bolinha do mesmo jeito em qualquer fonte
    (o "−" da Anton, por exemplo, é bem menor que o da Poppins no mesmo tamanho de letra)."""
    padrao = max(10, round(dc * 0.72))
    cx = med.caixa_tinta(sinal) if med is not None else None
    if not cx:
        return padrao
    w, h = cx[2] - cx[0], cx[3] - cx[1]
    if sinal in "+-−–" and w > 1:
        fs = tam * (0.5 * dc) / w                      # o traço com metade da largura da bolinha
    elif h > 1:
        fs = tam * (0.56 * dc) / h                     # o zero com pouco mais da metade da altura
    else:
        return padrao
    return int(round(max(dc * 0.45, min(dc * 2.8, fs))))


def so_glifos_da_fonte(texto: str, fonte_p: Path | None) -> str:
    """3.2.1: troca as letras que a fonte da legenda não tem (para o libass não desenhar com outra fonte):
    "−" vira "-", "Á" vira "A"... Só mexe no que falta."""
    if not fonte_p:
        return texto
    out = []
    for ch in texto:
        if ch.isascii() or _tem_glifo(str(fonte_p), ch):
            out.append(ch)
            continue
        troca = _TROCA_GLIFO.get(ch)
        if troca is None:
            base = unicodedata.normalize("NFD", ch)[0]
            troca = base if base.isascii() else ""
        out.append(troca)
    return "".join(out)


def _cor_ass(rgb: tuple[int, int, int], alfa: int = 0) -> str:
    r, g, b = rgb
    return f"&H{alfa:02X}{b:02X}{g:02X}{r:02X}"


def _ts(t: float) -> str:
    cs = int(round(max(0.0, t) * 100))
    return f"{cs // 360000}:{(cs // 6000) % 60:02d}:{(cs // 100) % 60:02d}.{cs % 100:02d}"


def _esc_ass(s: str) -> str:
    return s.replace("\\", "/").replace("{", "(").replace("}", ")").replace("\n", " ")


class _Medidor:
    """Mede palavras com a mesma fonte e tamanho que o libass vai usar (para posicionar cada palavra)."""

    def __init__(self, fonte_p: Path | None, tam: int, espacamento: float = 1.0, fator: float = 1.0):
        self.f = None
        self.tam = tam
        self.extra = espacamento
        self.fator = fator                 # correção medida no teste da fonte (1.0 = o FFmpeg desenha igual)
        self.em = tam * 0.72
        self.caps = 0.72 * self.em         # altura das letras maiúsculas
        self.centro_caps = 0.0             # quanto o meio das maiúsculas fica abaixo do meio da linha
        self.sobe, self.desce = self.em * 0.8, self.em * 0.2     # a "caixa da linha" do libass (usWin*)
        if fonte_p:
            try:
                from PIL import ImageFont
                n = ler_nomes_fonte(fonte_p)
                upm, asc, desc = n.get("upm") or 0, n.get("asc") or 0, n.get("desc") or 0
                if upm and asc + desc > 0:
                    self.em = tam * upm / (asc + desc)                 # igual ao libass (usWin*)
                    sobe, desce = asc / upm * self.em, desc / upm * self.em
                else:
                    ref = ImageFont.truetype(str(fonte_p), 200)
                    a, d = ref.getmetrics()
                    self.em = tam * 200 / max(1, a + d)
                    sobe, desce = a / 200 * self.em, d / 200 * self.em
                self.f = ImageFont.truetype(str(fonte_p), max(6, int(round(self.em))))
                caps = n.get("caps") or 0
                if caps > 0 and upm:
                    self.caps = caps / upm * self.em
                else:
                    bb = self.f.getbbox("H")
                    self.caps = float(bb[3] - bb[1])
                # \an5 centraliza a "caixa da linha" (sobe + desce); as maiúsculas ficam um pouco abaixo
                self.centro_caps = (sobe - self.caps / 2) - (sobe + desce) / 2
                self.sobe, self.desce = sobe, desce
            except Exception:  # noqa: BLE001
                self.f = None

    def caixa_tinta(self, s: str) -> tuple[float, float, float, float] | None:
        """3.2.1: a caixa só da parte pintada de `s` (x0, y0, x1, y1), com a origem na linha de base, no tamanho
        da legenda (o getbbox do Pillow vai até a linha de base mesmo quando o desenho fica acima dela)."""
        if self.f is None:
            return None
        try:
            from PIL import Image as _Im, ImageDraw as _Dr
            t = max(8, int(self.f.size))
            lado = t * 4 + 40
            im = _Im.new("L", (lado, lado), 0)
            _Dr.Draw(im).text((t, t * 3), s, font=self.f, fill=255, anchor="ls")
            bb = im.getbbox()
            if not bb:
                return None
            k = self.em / max(1.0, float(self.f.size))
            return ((bb[0] - t) * k, (bb[1] - t * 3) * k, (bb[2] - t) * k, (bb[3] - t * 3) * k)
        except Exception:  # noqa: BLE001
            return None

    def centro_tinta(self, s: str) -> tuple[float, float]:
        """3.2.1: quanto o meio da parte pintada de `s` fica à direita/abaixo do ponto que o \\an5 centraliza
        (o meio da largura e o meio da "caixa da linha"). Ex.: o "−" fica bem mais alto que o meio da linha."""
        cx = self.caixa_tinta(s)
        if cx is None:
            return 0.0, 0.0
        try:
            larg = float(self.f.getlength(s)) * self.em / max(1.0, float(self.f.size))
        except Exception:  # noqa: BLE001
            larg = cx[2] + cx[0]
        meio_linha = (self.desce - self.sobe) / 2                 # em relação à linha de base (para baixo +)
        return (cx[0] + cx[2]) / 2 - larg / 2, (cx[1] + cx[3]) / 2 - meio_linha

    def largura(self, s: str) -> float:
        if self.f is not None:
            try:
                return (float(self.f.getlength(s)) + self.extra * len(s)) * self.fator
            except Exception:  # noqa: BLE001
                pass
        return len(s) * self.tam * 0.55 * self.fator

    def tinta(self, s: str) -> float:
        """Largura só da parte pintada (sem os espaços laterais das letras)."""
        if self.f is not None:
            try:
                x0, _y0, x1, _y1 = self.f.getbbox(s)
                return float(x1 - x0) + self.extra * max(0, len(s) - 1)
            except Exception:  # noqa: BLE001
                pass
        return len(s) * self.tam * 0.55


def conferir_fonte_legenda(trab: Path, nome: str, fonte_p: Path | None, tam: int) -> float:
    """Desenha um texto de teste com o FFmpeg (libass) e compara com a medida do Pillow.

    Devolve a razão largura_desenhada / largura_prevista (1.0 = iguais; 0 = não deu para testar).
    Se a fonte certa não for usada pelo FFmpeg, a razão foge de 1 e a legenda muda para o modo seguro."""
    if not fonte_p or not ffmpeg_tem_legendas():
        return 0.0
    try:
        st = fonte_p.stat()
        chave = sha(f"{FFMPEG}|{nome}|{fonte_p}|{st.st_size}|{int(st.st_mtime)}|{tam}|2")
        cache = P_CACHE / "teste_fontes.json"
        memo = {}
        if cache.exists():
            try:
                memo = json.loads(cache.read_text(encoding="utf-8"))
            except Exception:  # noqa: BLE001
                memo = {}
        if chave in memo:
            return float(memo[chave])
        texto = "BRASIL 1928 MAPPIN"
        ass = trab / "teste_fonte.ass"
        ass.write_text("\n".join([
            "[Script Info]", "ScriptType: v4.00+", "PlayResX: 1080", "PlayResY: 300", "WrapStyle: 2",
            "ScaledBorderAndShadow: yes", "", "[V4+ Styles]",
            "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, "
            "Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, "
            "Alignment, MarginL, MarginR, MarginV, Encoding",
            f"Style: T,{nome},{tam},&H00FFFFFF,&H000000FF,&H00000000,&H00000000,0,0,0,0,100,100,1,0,1,0,0,7,0,0,0,1",
            "", "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
            "Dialogue: 0,0:00:00.00,0:00:05.00,T,,0,0,0,,{\\an7\\pos(40,60)}" + texto, ""]), encoding="utf-8")
        png = trab / "teste_fonte.png"
        fd = ":fontsdir=fonts" if (trab / "fonts").exists() else ""
        rodar([FFMPEG, "-y", "-f", "lavfi", "-i", "color=c=black:s=1080x300:d=1:r=1",
               "-vf", f"subtitles=teste_fonte.ass{fd}", "-frames:v", "1", "teste_fonte.png"], cwd=trab)
        from PIL import Image
        with Image.open(png) as im:
            bb = im.convert("L").point(lambda v: 255 if v > 110 else 0).getbbox()
        if not bb:
            return 0.0
        real = bb[2] - bb[0]
        prevista = _Medidor(fonte_p, tam).tinta(texto)
        razao = round(real / prevista, 4) if prevista > 0 else 0.0
        memo[chave] = razao
        cache.write_text(json.dumps(memo), encoding="utf-8")
        return razao
    except Cancelado:
        raise
    except Exception:  # noqa: BLE001
        return 0.0


def _luminancia(rgb: tuple[int, int, int]) -> float:
    return 0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2]


def blocos_legenda(c: Cena, npal: int, maius: bool, med: _Medidor, larg_max: float,
                   enf_num: bool = True, solo: bool = True, chaves: bool = True) -> list[list[tuple]]:
    """Agrupa as palavras faladas em blocos curtos: [(ini, fim, texto, é_ênfase, é_palavra_chave)].

    A palavra-chave (*entre asteriscos* no roteiro) ganha um bloco só dela quando solo=True: ela entra
    sozinha, maior, com uma "pancada" — é a batida de cada cena."""
    limpas = [limpar_palavra(o) for _a, _b, o in c.palavras]
    caps_cena = sum(1 for w in limpas if len(w) >= 3 and w.isupper()) > 0.4 * max(1, len(limpas))
    blocos, atual = [], []
    dentro = False
    forte_atual = False
    for a, b, orig in c.palavras:
        o = remover_emojis(orig).strip()
        abre = o.lstrip("\"'“‘(«¿¡").startswith("*")
        fecha = o.rstrip("\"'”’)».,;:!?…").endswith("*")
        w = limpar_palavra(orig)
        if not w:
            if abre and not fecha:
                dentro = True
            elif fecha:
                dentro = False
            continue
        marcada = (dentro or abre or fecha) and chaves      # 3.1: chaves=False = a palavra-chave sem destaque
        enf = (marcada or (enf_num and bool(re.search(r"\d", w)))
               or (chaves and not caps_cena and len(w) >= 3 and w.isupper()))
        if abre and not fecha:
            dentro = True
        if fecha:
            dentro = False
        txt = w.upper() if maius else w
        forte = solo and marcada
        if atual and forte != forte_atual:          # entra ou sai da palavra-chave: bloco novo
            blocos.append(atual)
            atual = []
        forte_atual = forte
        if atual:
            junto = " ".join([x[2] for x in atual] + [txt])
            if (len(atual) >= npal or len(junto) > 18 or med.largura(junto) > larg_max
                    or a - atual[-1][1] > 0.6):
                blocos.append(atual)
                atual = []
        atual.append((a, b, txt, enf, forte))
        if re.search(r"[.!?…,;:]$", orig.rstrip("\"'”’)*»")):
            blocos.append(atual)
            atual = []
            forte_atual = False
    if atual:
        blocos.append(atual)
    return blocos


def _layout(bloco: list, med: _Medidor, folga: float, larg_max: float,
            cresce: float = 0.0) -> tuple[list[float], float]:
    """Centro de cada palavra do bloco e a escala para caber na tela.

    cresce: quanto a palavra falada aumenta (0,2 = 20%). O espaço entre duas palavras ganha metade do
    crescimento da maior delas, para a palavra que cresce não encostar na vizinha."""
    larguras = [med.largura(x[2]) for x in bloco]
    vaos = [folga + cresce / 2 * max(larguras[i], larguras[i + 1]) for i in range(len(larguras) - 1)]
    total = sum(larguras) + sum(vaos)
    borda = cresce / 2 * max(larguras[0], larguras[-1]) if larguras else 0.0
    esc = min(1.0, larg_max / (total + 2 * borda)) if total > 0 else 1.0
    x = W / 2 - total * esc / 2
    centros = []
    for i, lw in enumerate(larguras):
        centros.append(x + lw * esc / 2)
        x += (lw + (vaos[i] if i < len(vaos) else 0.0)) * esc
    return centros, esc


TAM_LETREIRO = 46


Y_LEGENDA_BONECO = 965          # 2.0: entre o quadro do desenho (em cima) e os bonecos (embaixo)
Y_LEGENDA_CONSTRUIR = 935       # 3.3 (item 39): no Como construir, a palavra no meio da obra (entre as duas fileiras)


def tempos_letreiro(c: Cena) -> tuple[float, float, int] | None:
    """(início global, segundos por letra, nº de letras) do letreiro digitado da cena."""
    if not c.letreiros or c.tipo_midia == "anim" or c.duracao < 1.0:
        return None
    nch = sum(len(x) for x in c.letreiros[:2])
    return c.inicio + 0.25, min(0.055, 1.8 / max(1, nch)), nch


SELO_POS = (44, 150)          # 3.3: o selo do Umbra (canto de cima à esquerda, abaixo da barra de status do celular)


def eventos_selo(cfg: Cfg, acento: str) -> list[tuple[int, str, str]]:
    """3.3 (item 38): o selo do Umbra: uma lua minguante + o nome do canal, numa pílula escura meio transparente.
    Fica o vídeo todo, igual em todos (é a "cara" do canal sem rosto). Desliga em [estilo] selo_canal."""
    x, y = SELO_POS
    nome = _esc_ass((dados_canal("umbra", cfg).get("nome") or "Umbra").upper())[:14]
    larg = 74 + int(len(nome) * 25)
    alt = 52
    fundo = _ret_arredondado(larg, alt, alt / 2)
    d = 34                                          # a lua: um círculo claro com um círculo escuro mordendo
    lua = (f"m {d / 2:.0f} 0 b {d * 0.776:.0f} 0 {d:.0f} {d * 0.224:.0f} {d:.0f} {d / 2:.0f} "
           f"b {d:.0f} {d * 0.776:.0f} {d * 0.776:.0f} {d:.0f} {d / 2:.0f} {d:.0f} "
           f"b {d * 0.62:.0f} {d * 0.8:.0f} {d * 0.5:.0f} {d * 0.66:.0f} {d * 0.5:.0f} {d / 2:.0f} "
           f"b {d * 0.5:.0f} {d * 0.34:.0f} {d * 0.62:.0f} {d * 0.2:.0f} {d / 2:.0f} 0")
    return [
        (7, "Forma", f"{{\\an7\\pos({x},{y})\\1c&H0B0B12&\\1a&H58&\\bord0\\shad0\\p1}}{fundo}{{\\p0}}"),
        (8, "Forma", f"{{\\an7\\pos({x + 14},{y + (alt - d) // 2})\\1c{acento}&\\1a&H10&\\bord0\\p1}}{lua}{{\\p0}}"),
        (8, "Selo", f"{{\\an4\\pos({x + 60},{y + alt // 2 + 1})\\1a&H18&}}{nome}"),
    ]


def _ret_arredondado(w: float, h: float, r: float) -> str:
    """Desenho ASS (\\p1) de um retângulo de cantos arredondados com canto superior esquerdo em (0, 0)."""
    w, h = max(2, int(round(w))), max(2, int(round(h)))
    r = int(round(max(0.0, min(r, w / 2, h / 2))))
    k = int(round(r * 0.4477))                      # 1 - 0,5523: controle da curva de um quarto de círculo
    return (f"m {r} 0 l {w - r} 0 b {w - k} 0 {w} {k} {w} {r} l {w} {h - r} b {w} {h - k} {w - k} {h} {w - r} {h} "
            f"l {r} {h} b {k} {h} 0 {h - k} 0 {h - r} l 0 {r} b 0 {k} {k} 0 {r} 0")


def _circulo(d: float) -> str:
    """Desenho ASS de um círculo de diâmetro d (canto superior esquerdo em 0,0)."""
    r = d / 2
    k = r * 0.5523
    f = lambda v: f"{v:.1f}".rstrip("0").rstrip(".")  # noqa: E731
    return (f"m {f(r)} 0 b {f(r + k)} 0 {f(d)} {f(r - k)} {f(d)} {f(r)} b {f(d)} {f(r + k)} {f(r + k)} {f(d)} {f(r)} {f(d)} "
            f"b {f(r - k)} {f(d)} 0 {f(r + k)} 0 {f(r)} b 0 {f(r - k)} {f(r - k)} 0 {f(r)} 0")


def _coracao(tam: float) -> str:
    """Desenho ASS de um coração com largura tam."""
    e = tam / 100
    pts = [(50, 90), (20, 65, 0, 45, 0, 25), (0, 10, 12, 0, 27, 0), (38, 0, 46, 6, 50, 15),
           (54, 6, 62, 0, 73, 0), (88, 0, 100, 10, 100, 25), (100, 45, 80, 65, 50, 90)]
    v = lambda x: f"{x * e:.1f}".rstrip("0").rstrip(".")  # noqa: E731
    partes = [f"m {v(pts[0][0])} {v(pts[0][1])}"]
    for b in pts[1:]:
        partes.append("b " + " ".join(v(x) for x in b))
    return " ".join(partes)


_MAIS = "m 13 0 l 21 0 l 21 13 l 34 13 l 34 21 l 21 21 l 21 34 l 13 34 l 13 21 l 0 21 l 0 13 l 13 13"
_CHECK = "m 0 15 l 6 9 l 13 16 l 30 0 l 36 6 l 13 28"


def eventos_cta(r: "Roteiro", cfg: Cfg, y_legenda: int, fonte_p: Path | None) -> list[tuple]:
    """Pedido de seguir + curtir no fim do vídeo (3.0; antes era no pico): botão que é "apertado" (vira
    SEGUINDO ✓) e coração que acende.
    Devolve [(camada, ini, fim, estilo, texto ASS)]."""
    import fabrica_retencao
    tc = fabrica_retencao.tempos_cta(r, cfg)
    if not tc:
        return []
    t0, dur = tc
    t1 = t0 + dur
    texto = (cfg.s("retencao", "cta_texto", "SEGUIR") or "SEGUIR").strip().upper()[:16]
    feito = {"SEGUIR": "SEGUINDO", "SIGA": "SEGUINDO", "INSCREVA-SE": "INSCRITO", "INSCREVER": "INSCRITO",
             "SE INSCREVA": "INSCRITO"}.get(texto, texto)
    cena_cta = next((c for c in r.cenas if c.inicio <= t0 < c.inicio + c.duracao), None)
    if cena_cta is not None and getattr(cena_cta, "pedido_seguir", False) and cena_cta.anim == "lousa":
        return []                      # 3.0: a tela final desenha o botão na lousa (e a mão de quem fala aperta)
    if cena_cta is not None and cena_cta.anim == "lousa":
        yc = 1230                      # 3.0: lousa de perto: embaixo da explicação
    elif cena_cta is not None and cena_cta.anim in ("boneco", "experimento"):
        yc = 420                       # 2.2: laboratório: entre a tabela periódica e o átomo (a legenda fica na lousa)
    elif cena_cta is not None and cena_cta.anim in ("cena", "mapa_desenho"):
        yc = 300                       # 2.2: cena animada na tela toda: no céu, em cima do desenho
    elif layout_video(cfg) == "cartao":
        yc = 300
    else:
        yc = int(H * 0.30) if y_legenda >= H * 0.45 else int(H * 0.80)
    tam_txt = 50
    med = _Medidor(fonte_p, tam_txt)
    larg_txt = max(med.largura(texto), med.largura(feito))
    bw = int(max(300, larg_txt + 150))
    bh, hd, vao = 116, 120, 28
    total_w = bw + vao + hd
    bx = W // 2 - total_w // 2 + bw // 2
    hx = W // 2 - total_w // 2 + bw + vao + hd // 2
    vermelho, cinza, branco = _cor_ass(ACENTO) + "&", "&H2E2E2E&", "&HFFFFFF&"
    tap = 850                                           # ms: o "dedo" aperta o botão
    acende = 1250                                       # ms: o coração fica vermelho
    if cena_cta is not None and getattr(cena_cta, "pedido_fim", "") == "seguir":
        # 3.3 (item 1): nos fatos, o coração acende no "like" e o botão é apertado no "segue", junto com a fala
        import fabrica_pedido as FPED
        mo = FPED.momentos(cena_cta)
        if "segue" in mo:
            tap = int(max(0.55, min(dur - 0.5, mo["segue"][1] - t0)) * 1000)
        if "like" in mo or "curti" in mo:
            acende = int(max(0.25, min(dur - 0.3, (mo.get("like") or mo["curti"])[1] - t0)) * 1000)
    pop = "\\fscx0\\fscy0\\t(0,170,\\fscx110\\fscy110)\\t(170,250,\\fscx100\\fscy100)"
    sai = "\\fad(0,240)"
    evs: list[tuple] = []
    # sombra + botão
    evs.append((7, t0, t1, "Forma", f"{{\\an5\\pos({bx},{yc + 8})\\1c&H000000&\\1a&H90&\\bord0\\shad0\\blur6{pop}{sai}"
                                    f"\\p1}}{_ret_arredondado(bw, bh, bh / 2)}{{\\p0}}"))
    evs.append((8, t0, t1, "Forma", f"{{\\an5\\pos({bx},{yc})\\1c{vermelho}\\bord0\\shad0{pop}"
                                    f"\\t({tap},{tap + 60},\\1c{cinza}){sai}\\p1}}{_ret_arredondado(bw, bh, bh / 2)}{{\\p0}}"))
    # texto + ícone (antes e depois do toque)
    x_txt = bx + 22
    x_ico = int(bx - larg_txt / 2 - 6)
    tt = t0 + tap / 1000
    evs.append((9, t0, tt, "CTA", f"{{\\an5\\pos({x_txt},{yc})\\1c{branco}{pop}}}{_esc_ass(texto)}"))
    evs.append((9, t0, tt, "Forma", f"{{\\an5\\pos({x_ico},{yc})\\1c{branco}\\bord0\\shad0{pop}\\p1}}{_MAIS}{{\\p0}}"))
    evs.append((9, tt, t1, "CTA", f"{{\\an5\\pos({x_txt},{yc})\\1c{branco}\\fscx92\\fscy92"
                                  f"\\t(0,90,\\fscx104\\fscy104)\\t(90,160,\\fscx100\\fscy100){sai}}}{_esc_ass(feito)}"))
    evs.append((9, tt, t1, "Forma", f"{{\\an5\\pos({x_ico},{yc})\\1c{branco}\\bord0\\shad0{sai}\\p1}}{_CHECK}{{\\p0}}"))
    # dedo que chega e aperta + onda do toque
    px, py = bx + bw // 2 - 60, yc + 26
    evs.append((10, t0 + 0.42, tt + 0.30, "Forma",
                f"{{\\an5\\move({px + 210},{py + 230},{px},{py},0,{tap - 420})\\1c{branco}\\3c&H202020&\\bord3\\shad0"
                f"\\alpha&H20&\\t({tap - 420},{tap - 360},\\fscx82\\fscy82)\\t({tap - 360},{tap - 300},\\fscx100\\fscy100)"
                f"\\fad(120,180)\\p1}}{_circulo(46)}{{\\p0}}"))
    evs.append((6, tt, tt + 0.5, "Forma", f"{{\\an5\\pos({px},{py})\\1c{branco}\\bord0\\shad0\\alpha&H50&"
                                          f"\\fscx40\\fscy40\\t(0,450,\\fscx260\\fscy260\\alpha&HFF&)\\p1}}{_circulo(70)}{{\\p0}}"))
    # coração
    evs.append((8, t0, t1, "Forma", f"{{\\an5\\pos({hx},{yc})\\1c{branco}\\bord0\\shad0{pop}{sai}\\p1}}{_circulo(hd)}{{\\p0}}"))
    evs.append((9, t0, t1, "Forma", f"{{\\an5\\pos({hx},{yc + 3})\\1c&HB4B4B4&\\bord0\\shad0{pop}"
                                    f"\\t({acende},{acende + 80},\\1c{vermelho}\\fscx135\\fscy135)"
                                    f"\\t({acende + 80},{acende + 200},\\fscx100\\fscy100){sai}\\p1}}{_coracao(64)}{{\\p0}}"))
    return evs


def eventos_comentar(r: "Roteiro", cfg: Cfg, y_legenda: int, fonte_p: Path | None) -> list[tuple]:
    """3.3 (itens 17 e 30): nos fatos, o pedido de comentar. Uma caixa de comentário aparece, a palavra é digitada
    nela, grande, junto com a fala ("comenta *mãe* aí embaixo") e o botão de enviar é apertado no fim.
    (Nos animados quem digita é a mão do apresentador, na lousa: fabrica_lousa.)
    Devolve [(camada, ini, fim, estilo, texto ASS)]."""
    c = next((c for c in r.cenas if getattr(c, "pedido_fim", "") == "palavra" and c.anim != "lousa"
              and c.duracao > 0.4), None)
    palavra = (getattr(c, "palavra_comentario", "") or "").strip().upper() if c is not None else ""
    if c is None or not palavra:
        return []
    import fabrica_pedido as FPED
    mo = FPED.momentos(c)
    t0, t1 = c.inicio + 0.04, c.inicio + c.duracao - 0.02
    ini_dig = max(t0 + 0.3, (mo.get("comenta") or (t0 + 0.55,))[0])
    fim_dig = (mo.get("palavra") or (0.0, ini_dig + 0.75))[1]
    fim_dig = min(max(fim_dig, ini_dig + 0.3), t1 - 0.45)
    ini_dig = min(ini_dig, fim_dig - 0.25)
    envia = min(fim_dig + 0.18, t1 - 0.25)
    if layout_video(cfg) == "cartao":
        yc = 300
    else:
        yc = int(H * 0.30) if y_legenda >= H * 0.45 else int(H * 0.74)
    cw, ch = 900, 172
    x0 = W // 2 - cw // 2
    ax, sx = x0 + 30 + 50, x0 + cw - 30 - 54                # o avatar (esquerda) e o botão de enviar (direita)
    x_txt = ax + 50 + 30
    larg_max = (sx - 54 - 26) - x_txt
    med = _Medidor(fonte_p, 100)
    larg100 = max(1.0, med.largura(palavra))
    fs = int(max(40, min(98, larg_max * 100 / larg100)))
    preto, branco, cinza = "&H1A1A1A&", "&HFFFFFF&", "&HC8C8C8&"
    acento = _cor_ass(ACENTO) + "&"
    pop = "\\fscx0\\fscy0\\t(0,160,\\fscx106\\fscy106)\\t(160,240,\\fscx100\\fscy100)"
    sai = "\\fad(0,200)"
    evs: list[tuple] = []
    # a caixa (sombra + cartão branco)
    evs.append((7, t0, t1, "Forma", f"{{\\an5\\pos({W // 2},{yc + 10})\\1c&H000000&\\1a&H80&\\bord0\\shad0\\blur8"
                                    f"{pop}{sai}\\p1}}{_ret_arredondado(cw, ch, 56)}{{\\p0}}"))
    evs.append((8, t0, t1, "Forma", f"{{\\an5\\pos({W // 2},{yc})\\1c{branco}\\bord0\\shad0{pop}{sai}\\p1}}"
                                    f"{_ret_arredondado(cw, ch, 56)}{{\\p0}}"))
    # o avatar (bolinha na cor do vídeo, com a cabeça e os ombros)
    evs.append((9, t0, t1, "Forma", f"{{\\an5\\pos({ax},{yc})\\1c{acento}\\bord0\\shad0{pop}{sai}\\p1}}"
                                    f"{_circulo(100)}{{\\p0}}"))
    evs.append((10, t0, t1, "Forma", f"{{\\an5\\pos({ax},{yc - 15})\\1c{branco}\\bord0\\shad0{pop}{sai}\\p1}}"
                                     f"{_circulo(36)}{{\\p0}}"))
    evs.append((10, t0, t1, "Forma", f"{{\\an8\\pos({ax},{yc + 9})\\1c{branco}\\bord0\\shad0{pop}{sai}\\p1}}"
                                     "m 0 26 b 0 9 12 0 29 0 b 46 0 58 9 58 26 l 0 26{\\p0}"))
    # "Adicione um comentário..." até a digitação começar
    evs.append((9, t0, ini_dig, "CTA", f"{{\\an4\\pos({x_txt},{yc})\\fs40\\b0\\1c&H8C8C8C&\\bord0\\shad0"
                                       f"\\fad(160,0)}}{_esc_ass('Adicione um comentário...')}"))
    # a palavra sendo digitada, letra por letra (com o cursor piscando no fim)
    n = len(palavra)
    passo = (fim_dig - ini_dig) / max(1, n)
    for k in range(1, n + 1):
        a = ini_dig + (k - 1) * passo
        b = (ini_dig + k * passo) if k < n else t1
        parte = palavra[:k]
        evs.append((9, a, b, "CTA", f"{{\\an4\\pos({x_txt},{yc})\\fs{fs}\\1c{preto}\\bord0\\shad0"
                                    f"{sai if k == n else ''}}}{_esc_ass(parte)}"))
        xc = x_txt + med.largura(parte) * fs / 100 + 8
        fim_cursor = b if k < n else envia
        evs.append((10, a, fim_cursor, "Forma", f"{{\\an5\\pos({int(xc)},{yc})\\1c{acento}\\bord0\\shad0\\p1}}"
                                                f"m 0 0 l 7 0 l 7 {int(fs * 0.82)} l 0 {int(fs * 0.82)}{{\\p0}}"))
    # o botão de enviar: cinza enquanto digita, na cor do vídeo quando a palavra fica pronta, apertado no fim
    tf = int((fim_dig - t0) * 1000)
    te = int((envia - t0) * 1000)
    evs.append((9, t0, t1, "Forma", f"{{\\an5\\pos({sx},{yc})\\1c{cinza}\\bord0\\shad0{pop}"
                                    f"\\t({tf},{tf + 80},\\1c{acento})\\t({te},{te + 70},\\fscx84\\fscy84)"
                                    f"\\t({te + 70},{te + 170},\\fscx100\\fscy100){sai}\\p1}}{_circulo(108)}{{\\p0}}"))
    evs.append((10, t0, t1, "Forma", f"{{\\an5\\pos({sx + 3},{yc})\\1c{branco}\\bord0\\shad0{pop}"
                                     f"\\t({te},{te + 70},\\fscx84\\fscy84)\\t({te + 70},{te + 170},\\fscx100\\fscy100)"
                                     f"{sai}\\p1}}m 0 0 l 46 21 l 0 42 l 9 21{{\\p0}}"))
    # a onda do toque no botão
    evs.append((6, envia, min(t1, envia + 0.45), "Forma",
                f"{{\\an5\\pos({sx},{yc})\\1c{branco}\\bord0\\shad0\\alpha&H50&\\fscx60\\fscy60"
                f"\\t(0,420,\\fscx230\\fscy230\\alpha&HFF&)\\p1}}{_circulo(108)}{{\\p0}}"))
    return evs


ESTILOS_LEGENDA = ("caixa", "destaque", "surgindo", "simples", "previa")
_LARGURA_REF = 9.446          # "HOMEM MAIS ACABOU" no Archivo Black, em múltiplos do tamanho da letra


def fator_tamanho_fonte(fonte_p: Path | None) -> float:
    """Fontes estreitas (Anton, Impact) ficam maiores e as largas um pouco menores, para o mesmo
    "tamanho_legenda" dar um peso parecido na tela em qualquer fonte."""
    if not fonte_p:
        return 1.0
    try:
        larg = _Medidor(fonte_p, 100).largura("HOMEM MAIS ACABOU") / 100
        return max(0.85, min(1.35, (_LARGURA_REF / larg) ** 0.5)) if larg > 0 else 1.0
    except Exception:  # noqa: BLE001
        return 1.0


def y_legenda_fixa(cfg: Cfg) -> int | None:
    """3.1: a altura (em px) da legenda parada, a mesma em todas as cenas (altura_legenda_fixa, em % da tela; o
    padrão, 72%, fica logo acima da descrição e dos botões do app); None = legenda_fixa desligada."""
    if not cfg.b("estilo", "legenda_fixa", True):
        return None
    y = int(H * max(50, min(92, cfg.i("estilo", "altura_legenda_fixa", 72))) / 100)
    layout = layout_video(cfg)
    if layout == "cartao":                          # embaixo do cartão, fora da área dos botões do app
        y = CARTAO["y"] + CARTAO["h"] + 125
    elif layout == "dividida":                      # na emenda entre a imagem e o vídeo de baixo
        y = H // 2
    return y


def gerar_ass(r: Roteiro, cfg: Cfg, fonte: str, negrito: bool, total: float, destino: Path,
              fonte_p: Path | None = None, mono: tuple[str, bool] = ("Courier New", True),
              fator: float = 1.0, seguro: bool = False) -> None:
    """Escreve as legendas e os textos da tela (.ass, desenhado pelo libass do FFmpeg).

    fator: correção de largura medida em conferir_fonte_legenda. seguro=True (a fonte desenhada pelo
    FFmpeg não bate com a medida) usa uma linha por bloco, sem posicionar palavra por palavra."""
    tam = round(cfg.i("estilo", "tamanho_legenda", 84) * fator_tamanho_fonte(fonte_p))
    tam_t = cfg.i("estilo", "tamanho_titulo", 62)
    rgb_dest = cor_rgb(cfg.s("estilo", "cor_destaque", "amarelo"))
    cor_dest = _cor_ass(rgb_dest)
    cor_enf = _cor_ass(cor_rgb(cfg.s("estilo", "cor_enfase", "amarelo")))
    acento = _cor_ass(ACENTO)
    branco = "&H00FFFFFF"
    cor_txt = _cor_ass(cor_rgb(cfg.s("estilo", "cor_legenda", "branco"), "branco"))   # 3.1: a cor do texto
    destacar_falada = cfg.b("estilo", "palavra_falada_destaque", True)    # 3.1: a caixa/cor que segue a voz
    destacar_chave = cfg.b("estilo", "palavras_chave_destaque", True)     # 3.1: a *palavra-chave* grande e colorida
    estilo = sem_acento(cfg.s("estilo", "estilo_legenda", "caixa")).lower() or "caixa"
    if estilo not in ESTILOS_LEGENDA:
        estilo = "caixa"
    if not destacar_falada:
        estilo = "simples"
    maius = cfg.b("estilo", "maiusculas", True)
    enf_num = cfg.b("estilo", "enfase_numeros", True)
    solo = cfg.b("estilo", "palavra_chave_sozinha", True) and destacar_chave
    y_fixo = y_legenda_fixa(cfg)                    # 3.1: legenda parada, sempre no mesmo lugar
    fixa = y_fixo is not None
    animar = cfg.b("estilo", "legenda_animada", True) and not fixa
    npal = max(1, cfg.i("estilo", "palavras_por_legenda", 3))
    y_pad = int(H * max(5, min(95, cfg.i("estilo", "posicao_legenda", 72))) / 100)
    y_anim = max(y_pad, int(H * 0.72))              # nas animações a legenda desce para não cobrir o desenho
    layout = layout_video(cfg)
    if layout == "cartao":                          # embaixo do cartão, fora da área dos botões do app
        y_pad = CARTAO["y"] + CARTAO["h"] + 125
        y_anim = max(y_anim, y_pad)
    elif layout == "dividida":                      # na emenda entre a imagem e o vídeo de baixo
        y_pad = H // 2
    b = -1 if negrito else 0
    contorno = {"nenhum": 0, "sem": 0, "fino": max(2, tam // 18), "grosso": max(6, tam // 7)}.get(
        sem_acento(cfg.s("estilo", "contorno_legenda", "medio")).lower(), max(4, tam // 11))
    sombra = 4 if cfg.b("estilo", "sombra_legenda", True) else 0
    fundo_leg = sem_acento(cfg.s("estilo", "fundo_legenda", "nenhum")).lower()
    pct_nome = max(25, min(90, cfg.i("estilo", "tamanho_nome", 50)))
    pct_bolinha = max(50, min(260, cfg.i("estilo", "tamanho_bolinha", 130)))     # 3.2.1
    texto_caixa = "&H00141414" if _luminancia(rgb_dest) > 140 else branco
    cor_dest_geral, texto_caixa_geral = cor_dest, texto_caixa
    med = _Medidor(fonte_p, tam, fator=fator)
    folga = med.largura(" ") + contorno * 1.3
    larg_max = W - 150
    fonte = fonte.replace(",", " ")
    fmono, bmono = mono
    fmono = fmono.replace(",", " ")
    linhas = [
        "[Script Info]", "ScriptType: v4.00+", f"PlayResX: {W}", f"PlayResY: {H}",
        "WrapStyle: 0", "ScaledBorderAndShadow: yes", "YCbCr Matrix: TV.709", "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, "
        "Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, "
        "Alignment, MarginL, MarginR, MarginV, Encoding",
        f"Style: Legenda,{fonte},{tam},{cor_txt},&H000000FF,&H00000000,&H64000000,{b},0,0,0,100,100,1,0,1,"
        f"{contorno},{sombra},5,60,60,0,1",
        f"Style: Titulo,{fonte},{tam_t},{branco},&H000000FF,{_cor_ass((150, 0, 0), 0x18)},&H00000000,{b},0,0,0,"
        f"100,100,1,0,3,18,0,8,90,90,0,1",
        f"Style: Serie,{fonte},{max(24, int(tam_t * 0.58))},{branco},&H000000FF,{acento},&H00000000,{b},0,0,0,"
        f"100,100,3,0,3,10,0,8,90,90,0,1",
        f"Style: Letreiro,{fmono},{TAM_LETREIRO},{branco},&H000000FF,&H40000000,&H00000000,{-1 if bmono else 0},"
        f"0,0,0,100,100,0,0,3,14,0,7,60,60,0,1",
        f"Style: Rotulo,{fonte},28,&H40FFFFFF,&H000000FF,&H00000000,&H00000000,0,0,0,0,100,100,1,0,1,2,0,1,"
        f"60,60,0,1",
        f"Style: Forma,{fonte},20,{branco},&H000000FF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,0,0,7,0,0,0,1",
        f"Style: CTA,{fonte},50,{branco},&H000000FF,&H00000000,&H00000000,{b},0,0,0,100,100,1,0,1,0,0,5,0,0,0,1",
        f"Style: Selo,{fonte},30,{branco},&H000000FF,&H00000000,&H00000000,{b},0,0,0,100,100,6,0,1,0,0,4,0,0,0,1",
        "", "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]

    def ev(camada: int, ini: float, fim: float, est: str, texto: str) -> None:
        linhas.append(f"Dialogue: {camada},{_ts(ini)},{_ts(fim)},{est},,0,0,0,,{texto}")

    def ms(x: float) -> int:
        return max(0, int(round(x * 1000)))

    # ---------------- 2.2: o nome de quem fala, logo acima da legenda (vídeos com o elenco)
    rotular = cfg.b("elenco", "nome_na_cena", True)

    def rotulo_falante(c: Cena, blocos: list, y: int) -> None:
        """3.1: o nome de quem fala logo acima da legenda ("NEYTRON ESTÁ DIZENDO"). Por padrão no estilo da
        legenda (a mesma fonte e cor), com metade do tamanho, sem contorno e com a bolinha do sinal (+ − 0) na
        frente; o texto, o tamanho, a cor, a bolinha, o contorno, a sombra, o fundo e o espaço até a legenda vêm
        das opções *_nome em [estilo] (ou da parte, em Ajustes > Vídeos animados)."""
        import fabrica_elenco as FE
        q = c.falante
        modelo = (cfg.s("estilo", "texto_nome", "{nome} está dizendo") or "").strip() or "{nome}"
        texto = re.sub(r"\s+", " ", modelo.replace("{nome}", FE.NOME[q])
                       .replace("{particula}", FE.PARTICULA.get(q, ""))).strip(" ,")
        texto = texto.upper() if maius else texto
        chave_na_cena = any(all(x[4] for x in bl) for bl in blocos)
        if fixa:                                            # sempre na mesma altura (cabe a palavra-chave grande)
            esc_top = 1.32 if solo else 1.0
        else:
            esc_top = 1.32 if chave_na_cena else 1.0
        topo_caps = y + med.centro_caps * esc_top - med.caps * esc_top / 2
        topo_leg = topo_caps - max(contorno, tam * 0.2 * esc_top)
        tl = max(22, round(tam * pct_nome / 100))           # metade do tamanho da legenda (tamanho_nome)
        k = tl / tam
        bolinha = cfg.b("estilo", "bolinha_nome", True)
        texto = so_glifos_da_fonte(texto, fonte_p)          # 3.2.1: nunca cai em outra fonte (letra que falta)
        dc = round(tl * pct_bolinha / 100) if bolinha else 0   # a bolinha com o sinal (3.2.1: tamanho_bolinha)
        vao = round(max(tl * 0.32, dc * 0.2)) if bolinha else 0
        wn = med.largura(texto) * k
        larg = dc + vao + wn
        fundo_n = sem_acento(cfg.s("estilo", "fundo_nome", "nenhum")).lower()
        com_fundo = fundo_n in ("caixa", "borda")
        pad_x, alt_l = (round(tl * 0.55), max(dc, round(tl * 1.25)) + round(tl * 0.35)) if com_fundo else \
            (0, max(dc, round(tl * 1.1)))
        espaco = {"pequeno": 0.12, "grande": 0.7}.get(sem_acento(cfg.s("estilo", "distancia_nome", "medio")).lower(),
                                                       0.3) * tl
        yl = round(topo_leg - espaco - alt_l / 2)           # o meio da linha do nome
        x0 = W / 2 - larg / 2
        xc = x0 + dc / 2
        xt = x0 + dc + vao + wn / 2
        ini = max(c.inicio, blocos[0][0][0] - 0.04)
        fim = max(ini + 0.2, min(c.inicio + c.duracao, max(bl[-1][1] for bl in blocos) + 0.35))
        sombra_n = max(1, round(4 * k)) if cfg.b("estilo", "sombra_nome", True) else 0
        cont_n = {"fino": max(1, round(tl / 18)), "medio": max(2, round(tl / 11)), "grosso": max(3, round(tl / 7))}.get(
            sem_acento(cfg.s("estilo", "contorno_nome", "nenhum")).lower(), 0)
        cor_op = sem_acento(cfg.s("estilo", "cor_nome", "legenda")).lower() or "legenda"
        if cor_op == "legenda":
            cor_n = cor_txt
        elif cor_op == "personagem":
            cor_n = _cor_ass(FE.DESTAQUE.get(q) or FE.COR[q])
        else:
            cor_n = _cor_ass(cor_rgb(cor_op, "branco"))

        def pos(x: float, yy: float) -> str:
            if animar:
                return f"\\move({x:.0f},{yy + 14:.0f},{x:.0f},{yy:.0f},0,160)\\fad(110,140)"
            return f"\\pos({x:.0f},{yy:.0f})\\fad(90,120)"
        ajuste = med.centro_caps * k                       # centraliza as maiúsculas na bolinha
        cor = _cor_ass(FE.COR[q])
        fn = f"\\fn{fonte}\\b{1 if b else 0}"              # 3.2.1: sempre a fonte (e o peso) da legenda
        if com_fundo:                                       # a plaquinha atrás do nome
            pw = larg + 2 * pad_x
            borda = f"\\3c{cor}&\\bord{max(2, round(tl / 12))}" if fundo_n == "borda" else "\\bord0"
            ev(4, ini, fim, "Forma", f"{{\\an5{pos(W / 2, yl)}\\1c&H241016&\\1a&H28&{borda}\\shad0\\p1}}"
                                     f"{_ret_arredondado(pw, alt_l, alt_l / 2)}{{\\p0}}")
        if bolinha:
            ev(5, ini, fim, "Forma", f"{{\\an5{pos(xc, yl)}\\1c{cor}&\\3c&HFFFFFF&\\bord{max(2, round(dc / 21))}"
                                     f"\\shad0\\p1}}{_circulo(dc)}{{\\p0}}")
            sinal = so_glifos_da_fonte(FE.SINAL[q], fonte_p)
            fs_s = tamanho_sinal(sinal, dc, med, tam)       # o sinal acompanha o tamanho da bolinha
            dx_s, dy_s = med.centro_tinta(sinal)            # o meio do desenho do sinal (não o da linha)
            ks = fs_s / tam
            ev(6, ini, fim, "Legenda", f"{{\\an5{pos(xc - dx_s * ks, yl - dy_s * ks)}{fn}\\fs{fs_s}\\bord0\\shad0"
                                       f"\\1c&HFFFFFF&}}{_esc_ass(sinal)}")
        ev(6, ini, fim, "Legenda", f"{{\\an5{pos(xt, yl - ajuste)}{fn}\\fs{tl}\\bord{cont_n}\\3c&H000000&"
                                   f"\\shad{sombra_n}\\1c{cor_n}&}}{_esc_ass(texto)}")

    # ---------------- legendas (palavra por palavra)
    for c in r.cenas:
        if c.sem_legenda or not c.palavras:
            continue
        if fixa:                                            # 3.1: a mesma altura em todas as cenas
            y = y_fixo
        else:
            y = (Y_LEGENDA_BONECO if c.anim == "boneco" else y_anim) if c.tipo_midia == "anim" else y_pad
            if getattr(c, "y_legenda", None):               # 2.2: no laboratório a legenda fica na lousa
                y = int(c.y_legenda)
        npal_c = npal
        if getattr(c, "anim", "") == "construir":           # 3.3 (item 39): uma palavra por vez, no meio da obra
            y, npal_c = Y_LEGENDA_CONSTRUIR, 1
        cor_dest, texto_caixa = cor_dest_geral, texto_caixa_geral
        if getattr(c, "cor_legenda", None):                 # 2.2: a palavra falada na cor de quem fala
            cor_dest = _cor_ass(tuple(c.cor_legenda))
            texto_caixa = "&H00141414" if _luminancia(tuple(c.cor_legenda)) > 140 else branco
        blocos = blocos_legenda(c, npal_c, maius, med, larg_max, enf_num, solo, destacar_chave)
        fim_cena = c.inicio + c.duracao
        if rotular and blocos and c.falante in ("P", "E", "N") and \
                (tem_elenco(r.modo) or c.anim in ANIM_ELENCO):
            rotulo_falante(c, blocos, y)
        cart = getattr(c, "cartela", None)
        for bi, bl in enumerate(blocos):
            S = bl[0][0]
            if cart is not None and any(x[4] for x in bl) and cart.ini - 0.2 <= S < cart.fim:
                continue                                    # 2.2: a cartela já mostra a palavra-chave
            prox = blocos[bi + 1][0][0] if bi + 1 < len(blocos) else fim_cena
            E = max(S + 0.12, min(bl[-1][1] + 0.35, prox, fim_cena))
            chave = all(x[4] for x in bl)                     # bloco da palavra-chave (*asteriscos*)
            sai = f"\\fad(0,{90 if prox - E > 0.2 or E >= fim_cena - 0.01 else 0})"
            if fundo_leg == "caixa":                          # 3.1: a caixa escura atrás das palavras
                larg_bl = sum(med.largura(x[2]) for x in bl) + folga * (len(bl) - 1)
                esc_b = min(1.32 if chave else 1.0, larg_max / max(1.0, larg_bl))
                bw_f, bh_f = larg_bl * esc_b + tam * 0.62, med.caps * esc_b + tam * 0.62
                ev(0, S, E, "Forma", f"{{\\an5\\pos({W // 2},{y + med.centro_caps * esc_b:.0f})\\1c&H000000&"
                                     f"\\1a&H5A&\\bord0\\shad0{sai}\\p1}}{_ret_arredondado(bw_f, bh_f, bh_f * 0.3)}{{\\p0}}")
            if seguro or estilo == "simples":
                destacar = seguro and estilo != "simples"
                partes = []
                for j, (a, _b2, t, e, _f) in enumerate(bl):
                    base = cor_enf if (e or chave) else cor_txt
                    tag = f"\\1c{base}&"
                    if destacar:
                        on = ms(a - S)
                        off = ms((bl[j + 1][0] if j + 1 < len(bl) else E + 1) - S)
                        tag += f"\\t({on},{on + 1},\\1c{cor_dest}&)\\t({off},{off + 1},\\1c{base}&)"
                    partes.append("{" + tag + "}" + _esc_ass(t))
                g = 118 if chave else 100
                pop = (f"\\fscx{int(g * 0.8)}\\fscy{int(g * 0.8)}\\t(0,90,\\fscx{int(g * 1.06)}\\fscy{int(g * 1.06)})"
                       f"\\t(90,170,\\fscx{g}\\fscy{g})") if animar else f"\\fscx{g}\\fscy{g}"
                lugar = f"\\move({W // 2},{y + 18},{W // 2},{y},0,140)" if animar else f"\\pos({W // 2},{y})"
                ev(2, S, E, "Legenda", f"{{\\an5{lugar}{pop}{sai}}}" + " ".join(partes))
                continue
            if estilo == "previa":                 # frase inteira em cinza; cada palavra acende ao ser falada
                centros, esc = _layout(bl, med, folga, larg_max, 0.0)
                if chave:
                    larg_bl = sum(med.largura(x[2]) for x in bl) + folga * (len(bl) - 1)
                    esc = min(1.25, larg_max / max(1.0, larg_bl))
                    centros, _e = _layout(bl, med, folga, larg_max * 3)
                    centros = [W / 2 + (cx - W / 2) * esc for cx in centros]
                s100 = round(100 * esc)
                apagada, acesa = "&H8A8A8A&", (cor_enf if chave else cor_txt)
                for j, (a, _b2, t, e, _f) in enumerate(bl):
                    on = ms(a - S)
                    cor_on = cor_enf if (e and not chave) else acesa
                    entra = (f"\\fscx{s100}\\fscy{s100}\\alpha&HFF&\\t(0,110,\\alpha&H00&)" if animar
                             else f"\\fscx{s100}\\fscy{s100}")
                    ev(2, S, E, "Legenda", f"{{\\an5\\pos({centros[j]:.0f},{y})\\bord0\\shad3\\4c&H000000&"
                                           f"\\1c{apagada}{entra}\\t({on},{on + 40},\\1c{cor_on}){sai}}}{_esc_ass(t)}")
                continue
            # a palavra falada cresce (destaque: 12%, com pico de 20%; surgindo: pulo de 18% na entrada).
            # O vão normal já tem o contorno das letras; este extra garante que nem no pico elas encostam.
            cresce = {"destaque": 0.16, "surgindo": 0.14 if animar else 0.0}.get(estilo, 0.0)
            centros, esc = _layout(bl, med, folga, larg_max, cresce)
            if chave:                                          # palavra-chave: maior (cabendo na tela)
                larg_bl = sum(med.largura(x[2]) for x in bl) + folga * (len(bl) - 1)
                esc = min(1.32, larg_max / max(1.0, larg_bl))
                centros, _e = _layout(bl, med, folga, larg_max * 3)
                centros = [W / 2 + (cx - W / 2) * esc for cx in centros]
            s100 = round(100 * esc)
            box_ant = None                                     # (x, largura) da caixa da palavra anterior
            for j, (a, _b2, t, e, _f) in enumerate(bl):
                fim_j = max(bl[j + 1][0] if j + 1 < len(bl) else E, a + 0.08)
                base = cor_enf if (e or chave) else cor_txt
                cx = centros[j]
                txt = _esc_ass(t)
                on, off = ms(a - S), ms(fim_j - S)
                inclina = ""
                if chave and animar:                           # "pancada": entra grande e treme
                    inclina = ("\\t(0,50,\\frz-3)\\t(50,100,\\frz2.2)\\t(100,150,\\frz-1.2)\\t(150,210,\\frz0)")
                if estilo == "surgindo":
                    ini_w = a if j else S
                    gira = (-6, 5, -4, 6)[(bi + j) % 4]
                    entra = (f"\\fscx{int(s100 * 0.3)}\\fscy{int(s100 * 0.3)}\\frz{gira}\\alpha&H80&"
                             f"\\t(0,90,\\fscx{int(s100 * 1.18)}\\fscy{int(s100 * 1.18)}\\frz0\\alpha&H00&)"
                             f"\\t(90,170,\\fscx{s100}\\fscy{s100})") if animar else f"\\fscx{s100}\\fscy{s100}"
                    cor_on = f"\\1c{cor_dest}&"
                    dur_on = ms(fim_j - ini_w)
                    ev(2, ini_w, E, "Legenda", f"{{\\an5\\pos({cx:.0f},{y}){cor_on}{entra}{inclina}"
                                               f"\\t({dur_on},{dur_on + 80},\\1c{base}&){sai}}}{txt}")
                    continue
                if animar:
                    if chave:
                        entra = (f"\\fscx{int(s100 * 1.7)}\\fscy{int(s100 * 1.7)}\\alpha&HC0&"
                                 f"\\t(0,110,\\fscx{int(s100 * 0.94)}\\fscy{int(s100 * 0.94)}\\alpha&H00&)"
                                 f"\\t(110,190,\\fscx{s100}\\fscy{s100})")
                    else:
                        entra = (f"\\fscx{int(s100 * 0.8)}\\fscy{int(s100 * 0.8)}\\alpha&H90&"
                                 f"\\t(0,90,\\fscx{int(s100 * 1.04)}\\fscy{int(s100 * 1.04)}\\alpha&H00&)"
                                 f"\\t(90,170,\\fscx{s100}\\fscy{s100})")
                    pos = f"\\move({cx:.0f},{y + (0 if chave else 22)},{cx:.0f},{y},0,150)"
                else:
                    entra, pos = f"\\fscx{s100}\\fscy{s100}", f"\\pos({cx:.0f},{y})"
                ativa = ""
                if estilo == "destaque" and fixa:              # 3.1: parada: só a cor muda
                    ativa = f"\\t({on},{on + 70},\\1c{cor_dest}&)\\t({off},{off + 70},\\1c{base}&)"
                elif estilo == "destaque":
                    sa, so = round(s100 * 1.12), round(s100 * 1.20)
                    ativa = (f"\\t({on},{on + 70},\\1c{cor_dest}&\\fscx{so}\\fscy{so})"
                             f"\\t({on + 70},{on + 140},\\fscx{sa}\\fscy{sa})"
                             f"\\t({off},{off + 70},\\1c{base}&\\fscx{s100}\\fscy{s100})")
                elif estilo == "caixa":
                    vira = on + (60 if j else 0)               # espera a caixa chegar para escurecer a letra
                    ativa = (f"\\t({vira},{vira + 1},\\1c{texto_caixa}&\\bord0\\shad0)"
                             f"\\t({off},{off + 1},\\1c{base}&\\bord{contorno}\\shad{sombra})")
                ev(2, S, E, "Legenda", f"{{\\an5{pos}\\1c{base}&{entra}{inclina}{ativa}{sai}}}{txt}")
                if estilo == "caixa":                          # caixa de cantos redondos atrás da palavra falada
                    k = esc
                    bw = med.largura(t) * k + tam * 0.36
                    bh = med.caps * k + tam * 0.40
                    yb = y + med.centro_caps * k
                    desenho = _ret_arredondado(bw, bh, bh * 0.26)
                    if box_ant and animar:                     # a caixa desliza da palavra anterior
                        px, pw = box_ant
                        fx = max(30, min(400, round(pw / bw * 100)))
                        mov = (f"\\move({px:.0f},{yb:.0f},{cx:.0f},{yb:.0f},0,90)\\fscx{fx}"
                               f"\\t(0,90,\\fscx100)")
                    elif animar:
                        mov = (f"\\pos({cx:.0f},{yb:.0f})\\fscx60\\fscy60\\t(0,80,\\fscx108\\fscy108)"
                               f"\\t(80,150,\\fscx100\\fscy100)")
                    else:
                        mov = f"\\pos({cx:.0f},{yb:.0f})"
                    fim_box = fim_j if j + 1 < len(bl) else E
                    ev(1, a, fim_box, "Forma", f"{{\\an5{mov}\\1c{cor_dest}&\\bord0\\shad0\\blur0.6"
                                               f"{sai if j + 1 == len(bl) else ''}\\p1}}{desenho}{{\\p0}}")
                    box_ant = (cx, bw)

    # ---------------- letreiros "@" (máquina de escrever)
    for c in r.cenas:
        tl = tempos_letreiro(c)
        if not tl:
            continue
        S, passo, _n = tl
        E = c.inicio + c.duracao - 0.05
        textos = [_esc_ass(x) for x in c.letreiros[:2]]
        partes, t = [], 0.0
        for li, tx in enumerate(textos):
            if li:
                partes.append("\\N")
            for ch in tx:
                mst = int(t * 1000)
                partes.append(f"{{\\1a&HFF&\\3a&HFF&\\t({mst},{mst + 1},\\1a&H00&\\3a&H40&)}}{ch}")
                t += passo
        y_l = 470
        ev(4, S, E, "Letreiro", f"{{\\an7\\pos(96,{y_l})\\fad(0,160)}}" + "".join(partes))
        alt = int(TAM_LETREIRO * 1.25 * len(textos)) + 8
        ev(4, S, E, "Forma", f"{{\\an7\\pos(64,{y_l - 10})\\1c{acento}&\\fad(120,160)\\p1}}"
                             f"m 0 0 l 10 0 10 {alt} 0 {alt}{{\\p0}}")

    # ---------------- aviso das ilustrações feitas por IA
    y_rot = CARTAO["y"] + CARTAO["h"] - 30 if layout == "cartao" else (H // 2 - 30 if layout == "dividida" else 1440)
    if fixa and layout == "tela_cheia" and abs(y_rot - y_fixo) < 220:
        y_rot = y_fixo - 230                        # 3.1: acima da legenda parada (e do nome de quem fala)
    aviso_ia = cfg.b("ilustracao", "aviso_na_tela", False)      # 2.1: o aviso na tela é opcional (padrão: não)
    for c in r.cenas:
        if c.rotulo and (c.rotulo != ROTULO_IA or aviso_ia):
            yr, xr = (800, 104) if c.anim == "boneco" else (y_rot, 60)      # bonecos: no canto do quadro do desenho
            ev(3, c.inicio, c.inicio + c.duracao, "Rotulo", f"{{\\an1\\pos({xr},{yr})}}{_esc_ass(c.rotulo)}")

    # ---------------- pedido de seguir/curtir no pico do vídeo
    for camada, ini, fim, est, txt in eventos_cta(r, cfg, y_fixo if fixa else y_pad, fonte_p):
        ev(camada, ini, fim, est, txt)
    for camada, ini, fim, est, txt in eventos_comentar(r, cfg, y_fixo if fixa else y_pad, fonte_p):
        ev(camada, ini, fim, est, txt)              # 3.3: a caixa de comentário com a palavra (fatos)

    # ---------------- título (+ série) no começo
    seg_t = cfg.f("estilo", "titulo_na_tela", 3)
    if (titulo_desenhado(r.modo, cfg, r.titulo) or any(c.lousa_abertura for c in r.cenas)) \
            and any(c.anim in ANIM_ELENCO for c in r.cenas[:2]):
        seg_t = 0                                   # 2.2/2.3: o título já vem desenhado (por cima ou na lousa)
    import fabrica_direto as FD
    if FD.explicando(cfg, r.modo):                  # 3.6: começando explicando, o título não entrega o tema
        seg_t = 0
    if seg_t > 0 and r.titulo:
        fim_t = min(total, seg_t)
        txt = _esc_ass(r.titulo.upper() if maius else r.titulo)
        y_t = 230
        if r.serie:
            ev(3, 0, fim_t, "Serie", f"{{\\an8\\pos({W // 2},{y_t - 72})\\fad(150,300)}}{_esc_ass(r.serie.upper())}")
        ev(2, 0, fim_t, "Titulo", f"{{\\an8\\move({W // 2},{y_t - 40},{W // 2},{y_t},0,260)\\fad(120,300)}}{txt}")

    # ---------------- 3.3 (item 38): o selo fixo do Umbra (a marca do canal sem rosto), pequeno no canto de cima
    if canal_do_modo(r.modo) == "umbra" and cfg.b("estilo", "selo_canal", True) and total > 1:
        for camada, est, txt in eventos_selo(cfg, acento):
            ev(camada, 0, total, est, txt)

    # ---------------- barrinha de progresso
    if cfg.b("estilo", "barra_progresso", True) and total > 1:
        ret = f"m 0 0 l {W} 0 {W} 9 0 9"
        ev(5, 0, total, "Forma", f"{{\\an7\\pos(0,0)\\1c&H000000&\\1a&H90&\\p1}}{ret}{{\\p0}}")
        ev(6, 0, total, "Forma", f"{{\\an7\\pos(0,0)\\1c{acento}&\\clip(0,0,0,9)"
                                 f"\\t(0,{int(total * 1000)},\\clip(0,0,{W},9))\\p1}}{ret}{{\\p0}}")
    destino.write_text("\n".join(linhas) + "\n", encoding="utf-8")


def _quebrar(draw, texto, fonte, largura):
    linhas, atual = [], ""
    for p in texto.split():
        teste = (atual + " " + p).strip()
        if draw.textlength(teste, font=fonte) <= largura or not atual:
            atual = teste
        else:
            linhas.append(atual)
            atual = p
    if atual:
        linhas.append(atual)
    return linhas


def gerar_capa(r: Roteiro, trab: Path, destino: Path, cfg: Cfg, fonte_p: Path | None) -> None:
    from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps
    if r.dupla and any(c.anim in ANIM_ELENCO for c in r.cenas):        # 2.2: a dupla no laboratório
        try:
            import fabrica_lab
            rgb_c = CORES_DESTAQUE.get(cfg.s("estilo", "cor_destaque", "amarelo").lower(), CORES_DESTAQUE["amarelo"])
            fabrica_lab.capa(tuple(r.dupla), r.titulo, fonte_p, destino, rgb_c, r.serie)
            return
        except Exception as e:  # noqa: BLE001 — se der errado, a capa de sempre
            msg(f"   ℹ capa com os personagens falhou ({e}); usei a capa simples", "fraco")
    quadro = trab / "quadro_capa.jpg"
    escuro = fundo_escuro()
    # fundo da capa: a 1ª cena com foto/vídeo de verdade (não uma animação cheia de texto)
    c1 = next((c for c in r.cenas if c.tipo_midia in ("img", "vid") and c.arquivo_midia != escuro and c.clip),
              r.cenas[0])
    dur1 = c1.duracao if not c1.clips or len(c1.clips) == 1 else min(c1.duracao, max(0.5, duracao_midia(c1.clip)))
    rodar([FFMPEG, "-y", "-ss", f"{min(1.2, dur1 / 2):.2f}", "-i", c1.clip, "-frames:v", "1", "-q:v", "2", quadro])
    im = Image.open(quadro).convert("RGB").resize((W, H))
    im = ImageEnhance.Brightness(ImageEnhance.Color(im).enhance(0.7)).enhance(0.55)
    vin = ImageOps.invert(Image.radial_gradient("L").resize((W, H))).filter(ImageFilter.GaussianBlur(60))
    im = Image.composite(im, Image.new("RGB", (W, H), (0, 0, 0)), vin.point(lambda v: min(255, int(v * 1.6))))
    d = ImageDraw.Draw(im)
    titulo = r.titulo.upper()
    rgb = CORES_DESTAQUE.get(cfg.s("estilo", "cor_destaque", "amarelo").lower(), CORES_DESTAQUE["amarelo"])
    for tam in range(150, 60, -6):
        try:
            f = ImageFont.truetype(str(fonte_p), tam) if fonte_p else ImageFont.load_default(tam)
        except Exception:
            f = ImageFont.load_default()
        linhas = _quebrar(d, titulo, f, W - 150)
        if len(linhas) <= 5 and all(d.textlength(li, font=f) <= W - 150 for li in linhas):
            break
    alt_l = int(tam * 1.18)
    y0 = int(H * 0.40) - alt_l * len(linhas) // 2
    if r.serie:
        try:
            fs = ImageFont.truetype(str(fonte_p), 46) if fonte_p else ImageFont.load_default(46)
        except Exception:
            fs = ImageFont.load_default()
        rot = r.serie.upper()
        lw = d.textlength(rot, font=fs)
        ys = y0 - 120
        d.rectangle([W / 2 - lw / 2 - 22, ys - 12, W / 2 + lw / 2 + 22, ys + 62], fill=ACENTO)
        d.text((W // 2, ys + 25), rot, font=fs, fill=(255, 255, 255), anchor="mm")
    for i, li in enumerate(linhas):
        cor = rgb if (i == len(linhas) - 1 and len(linhas) > 1) else (255, 255, 255)
        d.text((W // 2, y0 + i * alt_l), li, font=f, fill=cor, anchor="ma",
               stroke_width=max(4, tam // 14), stroke_fill=(0, 0, 0))
    im.save(destino, "JPEG", quality=92)


# ======================================================================
#  Montagem final
# ======================================================================
PASTA_MUSICA_MODO = {"fatos": "", "hipoteticos": "animacao", "ciencia": "animacao",   # 2.1: a pasta de cada parte
                     "historias": "historias"}                    # 3.3 (item 42): a música que cresce com a emoção
_SEM_MUSICA = ("nenhuma", "sem", "nao", "off", "sem musica")


def _musica_valida(nome: str) -> Path | None:
    """'animacao/curiosidade.mp3' -> o arquivo dentro da pasta musicas (nunca fora dela)."""
    nome = (nome or "").strip().replace("\\", "/")
    if not nome:
        return None
    try:
        alvo = (P_MUSICAS / nome).resolve()
        alvo.relative_to(P_MUSICAS.resolve())
    except (ValueError, OSError):
        return None
    return alvo if alvo.is_file() and alvo.suffix.lower() in EXT_AUD else None


def musicas_da_pasta(sub: str = "") -> list[Path]:
    pasta = P_MUSICAS / sub if sub else P_MUSICAS
    return sorted(p for p in pasta.glob("*") if p.is_file() and p.suffix.lower() in EXT_AUD) if pasta.exists() else []


def listar_musicas() -> list[dict]:
    """Todas as músicas (pasta musicas e as subpastas dela), com a duração: [{nome, titulo, pasta, dur}]."""
    if not P_MUSICAS.exists():
        return []
    memo = _ler_json_cache("musicas.json", {})
    memo = memo if isinstance(memo, dict) else {}
    novo, out = {}, []
    arquivos = musicas_da_pasta() + [p for d in sorted(P_MUSICAS.iterdir()) if d.is_dir() and not d.name.startswith((".", "_"))
                                     for p in musicas_da_pasta(d.name)]
    for p in arquivos:
        rel = p.relative_to(P_MUSICAS).as_posix()
        st = p.stat()
        chave = f"{rel}|{st.st_size}|{int(st.st_mtime)}"
        info = memo.get(chave)
        if not isinstance(info, dict):
            info = _info_musica(p)
        novo[chave] = info
        titulo = info.get("titulo") or re.sub(r"[_\-]+", " ", p.stem).strip()
        out.append({"nome": rel, "titulo": titulo[:1].upper() + titulo[1:], "sobre": info.get("sobre", ""),
                    "pasta": p.parent.name if p.parent != P_MUSICAS else "", "dur": info.get("dur", 0)})
    if novo != memo:
        try:
            _gravar_json_cache("musicas.json", novo)
        except OSError:
            pass
    return out


def _info_musica(p: Path) -> dict:
    """Duração, título e comentário (tags do MP3) de uma música."""
    try:
        r = subprocess.run([FFPROBE, "-v", "error", "-show_entries", "format=duration:format_tags=title,comment",
                            "-of", "json", str(p)], capture_output=True, text=True, timeout=60, encoding="utf-8",
                           errors="replace", **SP)
        fmt = (json.loads(r.stdout or "{}").get("format") or {})
        tags = {str(k).lower(): str(v) for k, v in (fmt.get("tags") or {}).items()}
        return {"dur": round(float(fmt.get("duration") or 0), 1), "titulo": tags.get("title", "")[:60],
                "sobre": tags.get("comment", "")[:120]}
    except Exception:  # noqa: BLE001
        return {"dur": 0, "titulo": "", "sobre": ""}


_INICIO_MUSICA: dict[str, float] = {}


def inicio_da_musica(arq: Path) -> float:
    """3.3 (item 43): onde a música chega ao volume normal dela (muitas faixas começam com um "fade in" de 1 a 3 s,
    e o 1º segundo do vídeo ficava quase sem som). Mede os primeiros 20 s uma vez e guarda no cache."""
    try:
        chave = f"{arq.name}|{arq.stat().st_size}|{int(arq.stat().st_mtime)}"
    except OSError:
        return 0.0
    if chave in _INICIO_MUSICA:
        return _INICIO_MUSICA[chave]
    cache = P_CACHE / "inicio_musicas.json"
    try:
        guardado = json.loads(cache.read_text(encoding="utf-8")) if cache.exists() else {}
    except Exception:  # noqa: BLE001
        guardado = {}
    if chave in guardado:
        _INICIO_MUSICA[chave] = float(guardado[chave])
        return _INICIO_MUSICA[chave]
    ini = 0.0
    try:
        import array
        p = subprocess.run([FFMPEG, "-v", "error", "-t", "20", "-i", str(arq), "-ac", "1", "-ar", "8000", "-f",
                            "s16le", "-"], capture_output=True, timeout=60, **SP)
        a = array.array("h")
        a.frombytes(p.stdout[: len(p.stdout) // 2 * 2])
        w = 2000                                         # janelas de 0,25 s
        rms = [math.sqrt(sum(v * v for v in a[i:i + w]) / w) for i in range(0, len(a) - w, w)]
        if len(rms) >= 8:
            alvo = sorted(rms)[len(rms) // 2] * 0.7          # ~3 dB abaixo do volume típico da faixa
            k = next((i for i, v in enumerate(rms) if v >= alvo), 0)
            ini = min(8.0, k * 0.25)
    except Exception:  # noqa: BLE001
        ini = 0.0
    _INICIO_MUSICA[chave] = ini
    try:
        guardado[chave] = ini
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps(guardado), encoding="utf-8")
    except OSError:
        pass
    return ini


def escolher_musica(r: Roteiro, cfg: Cfg | None = None) -> Path | None:
    """A música do vídeo: a do roteiro (MUSICA:), senão a escolhida para a parte em Ajustes, senão uma sorteada
    (fixa por roteiro) da pasta da parte: Curiosidades -> musicas, E se...? -> musicas\\animacao."""
    if r.musica:
        if sem_acento(r.musica).lower() in _SEM_MUSICA:
            return None
        for c in (P_MUSICAS / r.musica, r.arquivo.parent / r.musica, Path(r.musica)):
            if c.exists() and c.is_file():
                return c
    modo = parte_visual(getattr(r, "modo", ""))       # 3.4.2: cada parte tem a sua escolha (a Ciência, a pasta animacao)
    chave = f"musica_{modo}"
    if cfg is not None and not cfg.cp.has_option("modos", chave):
        chave = f"musica_{parte_do_modo(modo)}"
    escolha = (cfg.s("modos", chave, "auto") if cfg is not None else "auto").strip() or "auto"
    if sem_acento(escolha).lower() in _SEM_MUSICA:
        return None
    if escolha.lower() != "auto":
        fixa = _musica_valida(escolha)
        if fixa:
            return fixa
    sub = PASTA_MUSICA_MODO.get(modo, "")
    opcoes = (musicas_da_pasta(sub) if sub else []) or \
        (musicas_da_pasta("animacao") if modo == "historias" else []) or musicas_da_pasta()
    if not opcoes:
        return None
    clima = musica_do_clima(r, opcoes)                 # 3.7: a que combina com o assunto (saudade, festa, espaço...)
    if clima is not None:
        return clima
    return opcoes[int(sha(r.nome), 16) % len(opcoes)]   # sorteio fixo por roteiro


# 3.7: no "Automática", a trilha que combina com o clima do roteiro (pelas palavras do título e das falas)
CLIMA_MUSICA = {
    "saudade": ("saudade", "despedida", "despediu", "adeus", "lembranca", "partiu", "morreu", "faleceu", "sente falta",
                "chorou", "lagrimas", "nunca mais", "ultima vez"),
    "suspense_historia": ("medo", "perigo", "segredo", "escuro", "sumiu", "desapareceu", "barulho estranho",
                          "assustado", "assustada", "tremendo", "fugir"),
    "festa": ("festa", "aniversario", "comemora", "comemoracao", "parabens", "danca", "dancou", "bolo", "presente"),
    "coracao_quentinho": ("amizade", "amigo", "amiga", "reencontro", "reencontrou", "abraco", "abracou", "familia",
                          "carinho", "ajudou", "adotou", "adocao", "voltou para casa"),
    "era_uma_vez": ("era uma vez", "sonho", "sonhava", "dormir", "magia", "magico", "magica", "fada"),
    "espaco_sideral": ("espaco", "universo", "planeta", "planetas", "galaxia", "estrelas", "buraco negro", "astronauta",
                       "orbita", "lua", "sistema solar"),
    "aventura": ("aventura", "desafio", "sobreviver", "sobrevivencia", "corrida", "explorar", "missao", "batalha",
                 "quem ganha", "venceria"),
    "tique_taque": ("quanto tempo", "relogio", "contagem", "segundos", "minutos", "horas", "cronometro", "prazo"),
    "descoberta": ("descobriu", "descoberta", "invencao", "inventou", "experimento", "cientistas", "pesquisa"),
    "investigacao": ("crime", "investigacao", "investigar", "caso", "pista", "pistas", "desaparecimento", "policia",
                     "detetive", "suspeito"),
    "tensao_noturna": ("sombrio", "macabro", "assustador", "tragedia", "abandonado", "assombrado", "proibido"),
}


def musica_do_clima(r: Roteiro, opcoes: list[Path]) -> Path | None:
    """3.7: entre as trilhas da pasta, a do clima com mais palavras no roteiro (pelo menos 2); senão, None."""
    try:
        texto = " " + sem_acento(" ".join([r.titulo or ""] + [c.texto for c in r.cenas])).lower() + " "
    except Exception:  # noqa: BLE001
        return None
    melhor, pontos = None, 1
    for op in opcoes:
        chaves = CLIMA_MUSICA.get(op.stem.lower())
        if not chaves:
            continue
        n = sum(len(re.findall(r"(?<![a-z])" + re.escape(k) + r"(?![a-z])", texto)) for k in chaves)
        if n > pontos:
            melhor, pontos = op, n
    return melhor


PREFIXO_SFX = {"transicao": "transi", "impacto": "impact", "glitch": "glitch",
               "digitacao": "digita", "tique": "tique"}


def achar_efeito(nome: str = "transi") -> Path | None:
    if not P_EFEITOS.exists():
        return None
    for p in sorted(P_EFEITOS.glob("*")):
        if p.suffix.lower() in EXT_AUD and sem_acento(p.stem.lower()).startswith(nome):
            return p
    return None


ATENUACAO_EFEITOS = 0.7      # 3.0: os efeitos sonoros ficaram um pouco mais baixos (a voz aparece mais)


def eventos_sfx(r: Roteiro, cfg: Cfg) -> list[tuple[str, float, float | None, float]]:
    """Efeitos sonoros do vídeo: (tipo, segundo, duração máxima ou None, volume)."""
    ve = max(0.0, cfg.f("audio", "volume_efeito", 0.35)) * ATENUACAO_EFEITOS
    vx = max(0.0, cfg.f("audio", "volume_efeitos_extras", 0.45)) * ATENUACAO_EFEITOS
    ev: list[tuple[str, float, float | None, float]] = []
    if vx > 0 and cfg.b("audio", "impacto_inicio", True):
        ev.append(("impacto", 0.0, None, vx * 1.1))
    try:
        import fabrica_retencao
        tc = fabrica_retencao.tempos_cta(r, cfg)
    except Exception:  # noqa: BLE001
        tc = None
    if tc and vx > 0:
        ev.append(("tique", tc[0] + 0.85, None, vx * 1.2))           # o "clique" do botão de seguir
        ev.append(("tique", tc[0] + 1.25, None, vx * 0.8))           # o coração acendendo
    for k, c in enumerate(r.cenas, 1):
        if k > 1 and ve > 0 and not (c.transicao == "corte" and continua_abertura(c)):
            if c.transicao == "glitch":
                ev.append(("glitch", c.inicio - 0.04, None, ve * 1.3))
            else:
                ev.append(("transicao", c.inicio - 0.28, None, ve))     # o pico do "whoosh" cai no corte
        if vx > 0:
            for tipo, t, dur, ganho in c.sfx:
                ev.append((tipo, c.inicio + t, dur, vx * ganho))
            tl = tempos_letreiro(c)
            if tl:
                ini, passo, nch = tl
                ev.append(("digitacao", ini, min(2.4, passo * nch + 0.1), vx * 0.7))
    return ev


def filtro_visual(cfg: Cfg) -> str:
    partes = []
    if cfg.b("estilo", "filtro_escuro", True):
        partes.append("eq=brightness=-0.035:contrast=1.12:saturation=0.72")
    if cfg.b("estilo", "vinheta", True):
        partes.append("vignette=angle=PI/4.2")
    g = max(0, min(30, cfg.i("estilo", "grao", 7)))
    if g > 0:
        partes.append(f"noise=c0s={g}:c0f=t+u")
    return ",".join(partes)


def intervalos_sem_fala(r: Roteiro, total: float, minimo: float = 0.12) -> list[tuple[float, float]]:
    """3.3: os trechos do vídeo sem voz (entre o fim de uma fala e o começo da próxima), em segundos."""
    falas = sorted((float(p[0]), float(p[1])) for c in r.cenas for p in (c.palavras or []))
    if not falas:
        return [(0.0, total)]
    out, fim_ant = [], 0.0
    for a, b in falas:
        if a - fim_ant >= minimo:
            out.append((fim_ant, a))
        fim_ant = max(fim_ant, b)
    if total - fim_ant >= minimo:
        out.append((fim_ant, total))
    return out


def _expr_pausas(gaps: list[tuple[float, float]], rampa: float = 0.08) -> str:
    """Expressão do FFmpeg que vale 1 dentro dos intervalos (com rampas suaves) e 0 nas falas."""
    termos = []
    for a, b in gaps[:60]:
        if b - a < 0.05:
            continue
        termos.append(f"max(0,min(1,min((t-{a:.3f})/{rampa},({b:.3f}-t)/{rampa})))")
    return "+".join(termos) or "0"


def envelope_historia(r: Roteiro, total: float) -> str:
    """3.3 (item 42): a música das Histórias cresce com a emoção: começa a 70% e chega a 100% no começo da cena do
    PICO (sem PICO: a 70% do vídeo); depois do pico desce devagar até 85% no fim. Vazio nos outros modos."""
    if not e_historia(getattr(r, "modo", "")) or total <= 1:
        return ""
    pico = str(r.pico or "").strip()
    c_pico = next((c for c in r.cenas if str(c.num) == pico), None)
    tp = c_pico.inicio if c_pico is not None and c_pico.inicio > 0.5 else total * 0.7
    tf = (c_pico.inicio + c_pico.duracao) if c_pico is not None else tp
    tf = min(total - 0.2, max(tp, tf))
    resto = max(0.5, total - tf)
    return (f"if(lt(t,{tp:.2f}),0.70+0.30*t/{tp:.2f},if(lt(t,{tf:.2f}),1,"
            f"1-0.15*min(1,(t-{tf:.2f})/{resto:.2f})))")


def mixar_audio(r: Roteiro, cfg: Cfg, trab: Path, total: float, avisos: list) -> tuple[Path, str]:
    """Junta narração + música + efeitos num WAV, num passo SÓ de áudio. Devolve (wav, nome da música).

    Antes o áudio era misturado no mesmo comando do vídeo. Quando o FFmpeg reiniciava os filtros numa troca
    de cena, o normalizador de volume (que guarda 3 s de som) jogava esse pedaço fora: o vídeo ficava com
    buracos no áudio e a voz corria na frente das legendas. Separado do vídeo, isso não acontece — e o
    tamanho do resultado é conferido."""
    cmd_ent: list = ["-i", "narracao.wav"]
    prox = 1
    musica = escolher_musica(r, cfg)
    vm = cfg.f("audio", "volume_musica", 0.20)
    im = None
    if musica and vm > 0:
        ini_m = inicio_da_musica(musica) if cfg.b("audio", "pular_intro_musica", True) else 0.0
        # 3.3 (item 43): a música entra já no volume dela (sem o "fade in" da própria faixa no 1º segundo)
        cmd_ent += ["-stream_loop", "-1"] + (["-ss", f"{ini_m:.2f}"] if ini_m > 0.05 else []) + ["-i", str(musica)]
        im, prox = prox, prox + 1
    grupos: dict[str, list] = {}
    for tipo, t, dur, g in eventos_sfx(r, cfg):
        if g > 0 and -0.3 < t < total - 0.1:
            grupos.setdefault(tipo, []).append((max(0.0, t), dur, g))
    entradas = []
    for tipo, evs in grupos.items():
        arq = achar_efeito(PREFIXO_SFX.get(tipo, tipo))
        if arq:
            cmd_ent += ["-i", str(arq)]
            entradas.append((prox, evs))
            prox += 1
    fmt = "aformat=sample_fmts=fltp:sample_rates=44100:channel_layouts=stereo"
    duck = im is not None and cfg.b("audio", "abaixar_musica", True)
    n_total = int(round(total * 44100))

    def grafo(normalizar: bool, com_extras: bool) -> str:
        fc = [f"[0:a]{fmt}" + (",asplit=2[voz][vozk]" if (duck and com_extras) else "[voz]")]
        mix = ["[voz]"]
        if im is not None and com_extras:
            # no loop a música não some no fim nem volta do zero no começo (a emenda fica imperceptível)
            loop = cfg.b("retencao", "final_em_loop", True)
            d_out, d_in = (0.35, 0.05) if loop else (2.0, 1.2)
            fo = max(0.0, total - d_out)
            vol = f"volume={vm:.3f}"
            emocao = envelope_historia(r, total)        # 3.3 (item 42): nas Histórias a música cresce até o pico
            if emocao:
                vol = f"volume='{vm:.3f}*({emocao})':eval=frame"
            pausas = duck and cfg.b("audio", "musica_nas_pausas", True)
            if pausas:      # 3.3: a música sobe nos intervalos entre as falas (som sem buracos)
                sobe = max(1.0, cfg.f("audio", "subida_nas_pausas", 4.5))
                ex = _expr_pausas(intervalos_sem_fala(r, total, 0.08), 0.05)
                vol = f"volume='{vm:.3f}*({emocao or 1})*(1+{sobe - 1:.2f}*min(1,{ex}))':eval=frame"
            cad = (f"[{im}:a]{fmt},{vol},atrim=0:{total:.3f},asetpts=N/SR/TB,"
                   f"afade=t=in:st=0:d={d_in},afade=t=out:st={fo:.3f}:d={d_out}")
            if duck:   # a música abaixa sozinha quando a voz fala (sidechain) e volta nas pausas
                fc.append(cad + "[mus0]")
                rel = 120 if pausas else 450               # 3.3: volta rápido nas pausas (antes 450 ms)
                fc.append(f"[mus0][vozk]sidechaincompress=threshold=0.025:ratio=6:attack=25:release={rel}:makeup=1[mus]")
            else:
                fc.append(cad + "[mus]")
            mix.append("[mus]")
        j = 0
        for idx, evs in (entradas if com_extras else []):
            rotulos = [f"[s{j + q}]" for q in range(len(evs))]
            fc.append(f"[{idx}:a]{fmt}" + (f",asplit={len(evs)}{''.join(rotulos)}" if len(evs) > 1 else rotulos[0]))
            for q, (t, dur, g) in enumerate(evs):
                ms = int(round(t * 1000))
                corte = (f",atrim=0:{dur:.3f},afade=t=out:st={max(0.0, dur - 0.15):.3f}:d=0.15" if dur else "")
                # cada efeito vira uma faixa do tamanho do vídeo inteiro (silêncio antes e depois), com o
                # relógio refeito: o mixer nunca vê uma entrada acabar no meio nem um "pulo" de tempo
                fc.append(f"{rotulos[q]}volume={g:.3f}{corte},adelay={ms}|{ms},apad=whole_len={n_total},"
                          f"atrim=end_sample={n_total},asetpts=N/SR/TB[d{j + q}]")
                mix.append(f"[d{j + q}]")
            j += len(evs)
        final_a = (f"amix=inputs={len(mix)}:duration=first:dropout_transition=0:normalize=0"
                   if len(mix) > 1 else "anull")
        if normalizar:
            final_a += ",loudnorm=I=-14:TP=-1.5:LRA=11"
        final_a += ",aresample=44100,asetpts=N/SR/TB"
        fc.append("".join(mix) + final_a + "[a]")
        return ";".join(fc)

    saida = trab / "audio_final.wav"
    normalizar = cfg.b("audio", "normalizar", True)
    tentativas = [(normalizar, True)] + ([(False, True)] if normalizar else []) + [(False, False)]
    for k, (norm, extras) in enumerate(tentativas):
        fc = grafo(norm, extras)
        (trab / "filtro_audio.txt").write_text(fc.replace(";", ";\n"), encoding="utf-8")   # só para conferência
        ent = cmd_ent if extras else ["-i", "narracao.wav"]
        try:
            rodar([FFMPEG, "-y", *ent, "-filter_complex", fc, "-map", "[a]",
                   "-map_metadata", "-1", "-fflags", "+bitexact", "-c:a", "pcm_s16le", "-ar", "44100", "-ac", "2",
                   "-t", f"{total:.3f}", saida], cwd=trab, total=total, rotulo="🔊 mixando o áudio")
            seg = wav_amostras(saida) / 44100
        except Cancelado:
            raise
        except Exception as e:  # noqa: BLE001
            seg, erro = 0.0, e
        else:
            erro = None
        if seg >= total - 0.06:
            if k:
                avisos.append("a mistura de áudio completa falhou; usei uma mais simples "
                              + ("(sem a normalização de volume)." if extras else "(só a narração)."))
            return saida, (musica.name if (musica and im is not None and extras) else "")
        msg(f"   ⚠ o áudio saiu com {seg:.1f}s de {total:.1f}s" + (f" ({erro})" if erro else "")
            + "; tentando de outro jeito…", "aviso")
    # último recurso: a narração pura (sempre do tamanho certo, porque é montada aqui no Python)
    shutil.copy2(trab / "narracao.wav", saida)
    avisos.append("não consegui misturar a música e os efeitos; o vídeo saiu só com a narração.")
    return saida, ""


def segundos_de_audio(p: Path) -> float:
    """Quanto som existe DE VERDADE na faixa de áudio do vídeo (conta os pacotes; não confia na duração
    anotada no arquivo, que continua certa mesmo quando faltam pedaços)."""
    try:
        rr = subprocess.run([FFPROBE, "-v", "error", "-select_streams", "a:0", "-count_packets", "-show_entries",
                             "stream=nb_read_packets,sample_rate,codec_name", "-of", "json", str(p)],
                            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180, **SP)
        st = (json.loads(rr.stdout or "{}").get("streams") or [{}])[0]
        n, taxa = int(st.get("nb_read_packets") or 0), int(st.get("sample_rate") or 44100)
        quadro = 1024 if st.get("codec_name", "aac") == "aac" else 1152
        return n * quadro / max(1, taxa)
    except Exception:  # noqa: BLE001
        return -1.0


def _mascara_cartao(trab: Path) -> Path:
    """Branco = cartão (cantos redondos), preto = fundo. Usado pelo alphamerge do FFmpeg."""
    from PIL import Image, ImageDraw
    w, h, raio = CARTAO["w"], CARTAO["h"], CARTAO["raio"]
    destino = trab / "mascara_cartao.png"
    if not destino.exists():
        k = 3                                            # desenha 3x maior e reduz: borda lisinha
        im = Image.new("L", (w * k, h * k), 0)
        ImageDraw.Draw(im).rounded_rectangle([0, 0, w * k - 1, h * k - 1], radius=raio * k, fill=255)
        im.resize((w, h), Image.LANCZOS).save(destino)
    return destino


def _fundo_grade(trab: Path) -> Path:
    """Quadriculado escuro com um brilho vermelho bem fraco (fundo do cartão)."""
    from PIL import Image, ImageDraw, ImageFilter
    destino = trab / "fundo_grade.png"
    if not destino.exists():
        im = Image.new("RGB", (W, H), (8, 8, 11))
        brilho = Image.new("RGB", (W, H), (0, 0, 0))
        ImageDraw.Draw(brilho).ellipse([-W * 0.3, H * 0.55, W * 1.3, H * 1.35], fill=(70, 12, 18))
        im = Image.blend(im, brilho.filter(ImageFilter.GaussianBlur(160)), 0.55)
        d = ImageDraw.Draw(im)
        passo = 72
        for x in range(0, W + 1, passo):
            d.line([(x, 0), (x, H)], fill=(34, 30, 38), width=2)
        for y in range(0, H + 1, passo):
            d.line([(0, y), (W, y)], fill=(34, 30, 38), width=2)
        im.save(destino)
    return destino


def videos_tela_dividida() -> list[Path]:
    pasta = P_MIDIAS / "tela_dividida"
    if not pasta.is_dir():
        return []
    return sorted(p for p in pasta.iterdir() if p.suffix.lower() in EXT_VID and p.stat().st_size > 10000)


def segmentos_layout(r: Roteiro) -> list[tuple[float, float]]:
    """Trechos do vídeo que entram no cartão/tela dividida (mapa, jornal e as outras animações ficam em tela cheia)."""
    segs: list[list[float]] = []
    for c in r.cenas:
        if c.tipo_midia == "anim" or c.duracao <= 0:
            continue
        a, b = c.inicio, c.inicio + c.duracao
        if segs and abs(segs[-1][1] - a) < 0.02:
            segs[-1][1] = b
        else:
            segs.append([a, b])
    return [(a, b) for a, b in segs]


def grafo_layout(r: Roteiro, cfg: Cfg, trab: Path, total: float, fv: str, avisos: list) -> tuple[list, str] | None:
    """Entradas extras + filtro do FFmpeg que montam o cartão (ou a tela dividida). None = tela cheia."""
    layout = layout_video(cfg)
    if layout == "tela_cheia":
        return None
    segs = segmentos_layout(r)
    if not segs:
        return None
    fps = cfg.i("video", "fps", 30)
    expr = "+".join(f"between(t,{a:.3f},{b:.3f})" for a, b in segs)
    t_in = f"{total + 1:.3f}"
    base = f"[0:v]{fv or 'null'}[b0];"
    if layout == "dividida":
        videos = videos_tela_dividida()
        if videos:
            v = videos[int(sha(r.nome), 16) % len(videos)]
            entradas = ["-stream_loop", "-1", "-t", t_in, "-i", str(v.resolve())]
            g = (base + "[b0]split=2[cheio][fonte];"
                 f"[fonte]crop={W}:{H // 2}:0:{H // 4}[topo];"
                 f"[2:v]fps={fps},scale={W}:{H // 2}:force_original_aspect_ratio=increase:flags=bicubic,"
                 f"crop={W}:{H // 2},setsar=1,eq=brightness=-0.04,format=yuv420p[baixo];"
                 "[topo][baixo]vstack=inputs=2[comp];"
                 f"[cheio][comp]overlay=0:0:enable='{expr}':shortest=1[lay]")
            return entradas, g
        avisos.append("tela dividida: não há vídeos em midias\\tela_dividida (gameplay, satisfatórios…); "
                      "usei o cartão no lugar.")
    cw, ch = CARTAO["w"], CARTAO["h"]
    alt_corte = int(round(W * ch / cw / 2)) * 2
    y_corte = (H - alt_corte) // 2
    mascara = _mascara_cartao(trab)
    entradas = ["-loop", "1", "-framerate", str(fps), "-t", t_in, "-i", mascara.name]
    fundo = sem_acento(cfg.s("estilo", "fundo_layout", "preto")).lower()
    if fundo.startswith("desf"):
        g = (base + "[b0]split=3[cheio][fonte][desf];"
             f"[desf]scale={W // 4}:{H // 4},boxblur=12:3,scale={W}:{H},eq=brightness=-0.30:saturation=0.8[bg];")
    elif fundo.startswith("grade"):
        grade = _fundo_grade(trab)
        entradas += ["-loop", "1", "-framerate", str(fps), "-t", t_in, "-i", grade.name]
        g = base + "[b0]split=2[cheio][fonte];[3:v]format=yuv420p,setsar=1[bg];"
    else:
        g = base + f"[b0]split=2[cheio][fonte];color=c=0x050507:s={W}x{H}:r={fps}[bg];"
    g += (f"[fonte]crop={W}:{alt_corte}:0:{y_corte},scale={cw}:{ch}:flags=bicubic,format=yuva420p[c0];"
          f"[2:v]format=gray,scale={cw}:{ch}[m];[c0][m]alphamerge[card];"
          f"[bg][card]overlay={CARTAO['x']}:{CARTAO['y']}:shortest=1[comp];"
          f"[cheio][comp]overlay=0:0:enable='{expr}':shortest=1[lay]")
    return entradas, g


def emendar_final(r: Roteiro, cfg: Cfg, trab: Path) -> bool:
    """3.3 (item 29): o último quadro repete a composição do primeiro (o vídeo recomeça sem a pessoa notar).
    No fim da última cena, o primeiro quadro do vídeo aparece por cima, em ~0,3 s."""
    if len(r.cenas) < 2 or not cfg.b("retencao", "final_em_loop", True) or not cfg.b("retencao", "final_emendado", True):
        return False
    prim = next((p for p in (r.cenas[0].clips or [r.cenas[0].clip]) if p), None)
    ults = r.cenas[-1].clips or [r.cenas[-1].clip]
    ult = ults[-1] if ults else None
    if not prim or not ult or not Path(prim).exists() or not Path(ult).exists():
        return False
    fps = cfg.i("video", "fps", 30)
    img = trab / "primeiro_quadro.png"
    rodar([FFMPEG, "-y", "-loglevel", "error", "-i", prim, "-frames:v", "1", img], cwd=trab)
    dur = duracao_midia(Path(ult))
    if not img.exists() or dur < 0.6:
        return False
    ponte = max(0.22, min(0.4, cfg.f("narracao", "cauda_final", 1.0) * 0.8))
    st = max(0.0, dur - ponte)
    novo = Path(ult).with_name(Path(ult).stem + "_emenda.mp4")
    fc = (f"[1:v]scale=1080:1920,setsar=1,format=rgba,fade=t=in:st={st:.3f}:d={ponte * 0.7:.3f}:alpha=1[i];"
          f"[0:v][i]overlay=format=auto:shortest=1,format=yuv420p[v]")
    rodar([FFMPEG, "-y", "-loglevel", "error", "-i", ult, "-loop", "1", "-framerate", str(fps), "-t", f"{dur:.3f}",
           "-i", img, "-filter_complex", fc, "-map", "[v]", "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "16",
           "-pix_fmt", "yuv420p", *ENC_COR, "-r", str(fps), novo], cwd=trab)
    if not novo.exists() or abs(duracao_midia(novo) - dur) > 0.1:
        return False
    if r.cenas[-1].clips:
        r.cenas[-1].clips[-1] = novo
    else:
        r.cenas[-1].clip = novo
    return True


def montar_final(r: Roteiro, cfg: Cfg, trab: Path, total: float, saida: Path,
                 legendas: bool, tem_fonte: bool, avisos: list) -> str:
    fps = cfg.i("video", "fps", 30)
    with open(trab / "cenas.txt", "w", encoding="utf-8", newline="\n") as f:
        f.write("".join(f"file '{p.name}'\n" for c in r.cenas for p in (c.clips or [c.clip])))
    audio, musica = mixar_audio(r, cfg, trab, total, avisos)
    fv = filtro_visual(cfg)
    subs = ("subtitles=legendas.ass" + (":fontsdir=fonts" if tem_fonte else "")) if legendas else ""
    lay = grafo_layout(r, cfg, trab, total, fv, avisos)
    entradas_extra: list = []
    if lay:
        entradas_extra, g = lay
        fc_v = g + f";[lay]{subs or 'null'}[v]"
    else:
        cadeia_v = [x for x in (fv, subs) if x]
        fc_v = f"[0:v]{','.join(cadeia_v) or 'null'}[v]"
    (trab / "filtro.txt").write_text(fc_v, encoding="utf-8")
    crf = str(max(14, min(32, cfg.i("video", "qualidade", 20))))
    preset = cfg.s("video", "preset", "veryfast") or "veryfast"
    # o áudio entra pronto (WAV) e só é convertido para AAC: nenhum filtro mexe nele aqui
    cmd = [FFMPEG, "-y", "-f", "concat", "-safe", "0", "-i", "cenas.txt", "-i", audio.name, *entradas_extra,
           "-filter_complex", fc_v, "-map", "[v]", "-map", "1:a",
           "-c:v", "libx264", "-preset", preset, "-crf", crf, "-maxrate", "12M", "-bufsize", "24M",
           "-pix_fmt", "yuv420p", *ENC_COR, "-r", str(fps), "-c:a", "aac", "-b:a", "192k", "-ar", "44100",
           "-movflags", "+faststart", "-t", f"{total:.3f}", str(saida.resolve())]
    rodar(cmd, cwd=trab, total=total, rotulo="🎬 renderizando")
    if not saida.resolve().exists():
        raise ErroFFmpeg("o vídeo final não foi criado")
    conferir_audio_do_video(saida, audio, total, avisos)
    return musica


def conferir_audio_do_video(saida: Path, audio: Path, total: float, avisos: list) -> None:
    """Confere se o som do vídeo pronto está inteiro. Se faltar pedaço, refaz só o áudio (copiando a imagem)."""
    seg = segundos_de_audio(saida)
    if seg < 0 or seg >= total - 0.25:
        return
    msg(f"   ⚠ o som do vídeo saiu com {seg:.1f}s de {total:.1f}s; colocando o áudio de novo…", "aviso")
    tmp = saida.with_name(saida.stem + ".audio.mp4")
    try:
        rodar([FFMPEG, "-y", "-i", saida, "-i", audio, "-map", "0:v", "-map", "1:a", "-c:v", "copy",
               "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-movflags", "+faststart", "-t", f"{total:.3f}", tmp])
        if segundos_de_audio(tmp) >= total - 0.25:
            tmp.replace(saida)
            return
    except Cancelado:
        raise
    except Exception:  # noqa: BLE001
        pass
    finally:
        tmp.unlink(missing_ok=True)
    avisos.append(f"o som do vídeo pode ter falhas ({seg:.1f}s de áudio para {total:.1f}s de vídeo). "
                  "Produza de novo; se repetir, use 'Atualizar componentes' em Ajustes.")


def escrever_post(r: Roteiro, cfg: Cfg, destino: Path) -> str:
    texto = r.post.strip() or r.titulo
    if "#" not in texto:
        tags = cfg.s("post", "hashtags_padrao", "")
        if tags:
            texto = texto.rstrip() + "\n\n" + tags
    destino.write_text(texto + "\n", encoding="utf-8")
    return texto


def escrever_creditos(r: Roteiro, ctx: Contexto, destino: Path) -> None:
    linhas = [f"Créditos das imagens e vídeos — {r.nome}", "=" * 60, ""]
    linhas += ctx.creditos or ["(só mídias suas / fundo gerado — nada para creditar)"]
    if any(re.search(r"CC BY", c, re.I) for c in ctx.creditos):
        linhas += ["", "ATENÇÃO: imagens com licença CC BY ou CC BY-SA (Wikimedia/Openverse) pedem crédito.",
                   "Escreva algo como \"Imagens: créditos no comentário\" no post e cole as linhas",
                   "dessas imagens num comentário fixado. CC0 e domínio público não precisam."]
    if any("Pixabay" in c for c in ctx.creditos):
        linhas += ["", "Pixabay: uso livre, inclusive comercial; crédito não é obrigatório.",
                   "Mesmo assim, citar a origem (\"Vídeos: Pixabay\") num comentário é uma boa prática."]
    if any("Pexels" in c for c in ctx.creditos):
        linhas += ["", "Pexels: uso livre e gratuito; dar crédito não é obrigatório, mas é bem-vindo."]
    if any("gerada por IA" in c for c in ctx.creditos):
        linhas += ["", "ILUSTRAÇÕES DE IA: o vídeo tem desenhos gerados por IA (já marcados na tela).",
                   "Ao postar, ligue o aviso de conteúdo de IA (TikTok: \"Conteúdo gerado por IA\";",
                   "Instagram: \"Rótulo de IA\"). Nunca use IA para inventar fotos de fatos reais."]
    if any(c.anim in ANIM_ELENCO for c in r.cenas):
        linhas += ["", "Pedron, Elinton e Neytron: personagens originais da Fábrica Dark (desenhados e animados pelo",
                   "programa), assim como o laboratório, as cenas animadas e os experimentos."]
    if any(c.tipo_midia == "anim" for c in r.cenas):
        linhas += ["", "Animações (mapa, números, linha do tempo, jornal, frases) foram desenhadas pela Fábrica.",
                   "Mapa do Brasil: malhas do IBGE. Localização: © colaboradores do OpenStreetMap."]
    destino.write_text("\n".join(linhas) + "\n", encoding="utf-8")


# ======================================================================
#  Produção de um vídeo
# ======================================================================
def _sem_legenda_frase(c: Cena) -> bool:
    """Cena de frase animada cujo texto já é o que está sendo narrado: não repete a legenda."""
    if c.anim != "frase":
        return False
    a = {_norm_pal(w) for w in tokens(c.anim_dados.replace("|", " "))} - {""}
    b = {_norm_pal(w) for w in tokens(c.texto)} - {""}
    return bool(a) and len(a & b) / len(a) >= 0.6


def produzir(arq: Path, cfg: Cfg, previa: Path | None = None) -> Path:
    """Produz o vídeo do roteiro. Com `previa`, só monta o vídeo nesse arquivo (sem capa, textos, créditos nem
    registro) — usado na prévia dos bonecos em Ajustes."""
    t0 = time.time()
    r = ler_roteiro(arq)
    if roteiro_ainda_e_modelo(r):
        raise ErroUsuario(f"'{arq.name}' ainda tem o texto de exemplo do modelo (as instruções seriam narradas). "
                          "Escreva a narração das cenas ou gere o roteiro com a IA na aba Ideias.")
    if previa is None:
        # 3.3 (item 38): nada de produção em massa: parecido demais com um dos últimos 30 do canal = a IA reescreve
        # com outra história (ou o roteiro fica barrado, sem IA)
        import fabrica_aprovar as FAP
        avisos_sem: list[str] = []
        antes = ler_texto(arq)
        sem = FAP.garantir_original(arq, cfg, avisos_sem)
        if ler_texto(arq) != antes:
            r = ler_roteiro(arq)
        for a in avisos_sem:
            msg(f"   ♻ {a}", "aviso")
        if sem.get("com"):
            msg(f"   ♻ semelhança com os últimos {FAP.ULTIMOS} do canal: {sem['pct']}% (\"{sem['titulo']}\"; "
                f"limite {sem['limite']}%)", "fraco")
    if previa is None:                                            # 3.4.2: título e começo diretos (sem gancho)
        import fabrica_direto as FD
        try:
            av_dir, novo_txt = FD.arrumar_arquivo(arq, cfg, falas_gravadas=bool(achar_narracao_propria(r)))
            for a in av_dir:
                msg(f"   ✂ {a}", "fraco")
            if novo_txt:
                r = ler_roteiro(arq, novo_txt)
        except Exception as e:  # noqa: BLE001 — sem isso, o vídeo sai com o roteiro como está
            registrar_falha("título e começo diretos", e)
        import fabrica_simples as FS                              # 3.6: as falas da IA com palavras simples
        try:
            av_s, novo_txt = FS.simplificar_arquivo(arq, cfg, falas_gravadas=bool(achar_narracao_propria(r)))
            for a in av_s:
                msg(f"   🗣 {a}", "fraco")
            if novo_txt:
                r = ler_roteiro(arq, novo_txt)
        except Exception as e:  # noqa: BLE001 — sem isso, o vídeo sai com as falas como estão
            registrar_falha("linguagem simples", e)
    if previa is None and tem_elenco(r.modo):                     # 3.3 (item 46): perigo real só com fonte
        import fabrica_formatos as FFMT
        prob = FFMT.problemas_sobrevivencia(r, ler_texto(arq))
        if prob:
            raise ErroUsuario(f"'{arq.name}' (Sobrevivência, perigo real) ficou barrado: " + "; ".join(prob) + ".")
    msg(f"\n▶ {r.nome}  —  “{r.titulo}”  ({len(r.cenas)} cenas)", "neg")
    cfg = cfg_do_video(r, cfg)
    aplicar_uso_do_pc(cfg, getattr(_LOCAL, "uso_do_pc", ""))     # 3.4 (item 7): o PC não trava mais
    garantir_dupla(r, cfg, arq, previa is not None)              # 2.2: a dupla do elenco deste vídeo
    import fabrica_programa as FP
    for aviso in FP.preparar_roteiro(r, cfg):                    # 3.0: só os dois falam, sem memes, gancho = tema
        msg(f"   📝 {aviso}", "fraco")
    import fabrica_direto as FD
    explicando = FD.explicando(cfg, r.modo)                      # 3.6: sem gancho, já começa explicando
    if explicando and FP.garantir_recapitulacao(r, cfg):
        msg("   📝 a última fala agora recapitula com o tema do vídeo", "fraco")
    if FP.preparar_abertura(r, cfg):                             # 2.3: a apresentação depois do gancho
        falas_ap = " / ".join(f"{c.texto}" for c in r.cenas if c.apresentacao)
        msg(f"   🎬 apresentação: {falas_ap.replace('*', '')}", "fraco")
    import fabrica_pedido as FPED                                # 3.3: o pedido no fim, igual em todos os modos
    ped = FPED.adicionar(r, cfg) if previa is None else FPED.Resultado()     # a prévia fica curta, sem pedido
    if ped.tirados:
        msg(f"   📝 {ped.tirados} pedido(s) saíram do meio do roteiro (o pedido entra só no fim)", "fraco")
    if ped.cena is not None:
        extra = f" — palavra {ped.palavra} ({ped.origem})" if ped.palavra else ""
        msg(f"   👉 pedido no fim: {ped.cena.texto.replace('*', '')}{extra}", "fraco")
    elif ped.existente:
        msg("   👉 o roteiro já tem o pedido no fim (a Fábrica não pôs outro)", "fraco")
    if cfg.b("narracao", "numeros_simples", True) and not achar_narracao_propria(r):
        n_simp = simplificar_roteiro(r)                          # 3.1: números arredondados e simples
        if n_simp:
            msg(f"   🔢 {n_simp} número(s) arredondado(s) para ficar mais fácil de entender", "fraco")
    if cfg.b("narracao", "legenda_por_extenso", True) and not achar_narracao_propria(r):
        n_ext = fala_roteiro_por_extenso(r)                      # 3.3: a legenda mostra o número como a voz fala
        if n_ext:
            msg(f"   🔤 {n_ext} fala(s) com número escrito por extenso (a legenda mostra o que a voz fala)", "fraco")
    trab = P_CACHE / "trabalho" / slug(r.nome)
    shutil.rmtree(trab, ignore_errors=True)
    trab.mkdir(parents=True, exist_ok=True)
    ctx = Contexto()
    ctx.modo = r.modo                       # 2.0: as animações da parte E se...? usam a cor dela
    ctx.dupla = r.dupla
    ctx.titulo = r.titulo
    ctx.explicando = explicando             # 3.6: o título não aparece no começo: aparece na recapitulação
    ctx.pico = str(r.pico or "").strip()     # 3.3 (item 42): nas Histórias, a câmera lenta no momento forte
    ctx.lousa_abertura = any(c.lousa_abertura for c in r.cenas)  # 2.3: a lousa com a logo, o título e a dupla
    ctx.nome_programa = FP.nome_programa(cfg)
    import fabrica_retencao
    try:
        msg("   📈 " + fabrica_retencao.resumo(ler_texto(arq), cfg), "fraco")
    except Exception:  # noqa: BLE001
        pass
    # 3.3: o antigo "cta_falado" saiu: o pedido falado agora é o de fabrica_pedido (palavra ou seguir e curtir)

    total = preparar_narracao(r, cfg, trab, ctx.avisos)
    if previa is None:
        try:
            registrar_voz_usada(r.nome, voz_do_video(r, cfg))
        except Exception:  # noqa: BLE001
            pass

    import fabrica_imagens
    ctx.conferir = fabrica_imagens.conferencia_ativa(cfg) and previa is None
    if ctx.conferir:
        msg("   🔎 a IA vai conferir se cada imagem mostra o que a frase fala", "fraco")
    for k, c in enumerate(r.cenas, 1):
        checar_cancelamento()
        progresso("midia", (k - 1) / len(r.cenas) * 100, f"🖼  buscando imagens {k}/{len(r.cenas)}")
        resolver_midia(c, r, cfg, ctx)
    progresso("midia", 100, f"🖼  imagens prontas ({len(r.cenas)})", fim=True)
    if ctx.conferidas:
        msg(f"   🔎 imagens conferidas em {ctx.conferidas} cena(s)"
            + (f"; {ctx.descartadas} descartada(s) por não mostrarem a frase" if ctx.descartadas else ""), "fraco")

    if tem_elenco(r.modo):                                # 3.3: o relógio, os passos e o placar dos formatos
        try:
            import fabrica_formatos as FFMT
            FFMT.preparar_hud(r)
        except Exception as e:  # noqa: BLE001 — sem o HUD, o vídeo sai igual
            ctx.avisos.append(f"não consegui montar o relógio/placar do formato ({e})")
    for k, c in enumerate(r.cenas):                      # 3.9: a cena seguinte da história (quem sai, a íris)
        if c.anim == "historia":
            seg_h = r.cenas[k + 1] if k + 1 < len(r.cenas) else None
            c.historia_depois = getattr(seg_h, "historia", None) if seg_h is not None and \
                seg_h.anim == "historia" else None
    for k, c in enumerate(r.cenas):                      # 3.0: a lousa de perto sabe se a câmera volta para o lab
        seg_c = r.cenas[k + 1] if k + 1 < len(r.cenas) else None
        c.plano_seguinte = ("lab" if seg_c.anim == "boneco" else seg_c.anim) if seg_c is not None else ""
    for k, c in enumerate(r.cenas, 1):
        c.transicao = escolher_transicao(k, cfg, c)
    if modo_valido(r.modo) == "fatos" and r.cenas:       # 2.2: o começo no estilo dos reels
        import fabrica_abertura as FAB
        r.cenas[0].gancho = cfg.b("abertura", "cortes_rapidos", True) and r.cenas[0].tipo_midia in ("img", "vid")
        cart = FAB.escolher(r.cenas, cfg)
        if cart is not None:
            r.cenas[cart.cena].cartela = cart
            msg(f"   ✨ cartela no gancho: {cart.palavra}" + (f" (com {cart.icone})" if cart.icone else ""), "fraco")
    for k, c in enumerate(r.cenas, 1):
        checar_cancelamento()
        progresso("cenas", (k - 1) / len(r.cenas) * 100, f"🎞  montando cenas {k}/{len(r.cenas)}")
        prox = r.cenas[k].transicao if k < len(r.cenas) else ""
        render_cena(c, k, len(r.cenas), trab, cfg, ctx, prox)
        estilo_3d = estilo_profundidade(cfg, r.modo)              # 3.4 (item 11): 3D / 2,5D da parte
        if estilo_3d != "normal":
            for clip in list(c.clips or [c.clip]):
                if clip is not None and "cartela" not in clip.name:
                    aplicar_profundidade(clip, estilo_3d, cfg, trab)
        c.sem_legenda = _sem_legenda_frase(c)
    progresso("cenas", 100, f"🎞  cenas montadas {len(r.cenas)}/{len(r.cenas)}", fim=True)
    try:
        if emendar_final(r, cfg, trab):                   # 3.3: o fim volta para o quadro do começo
            msg("   🔁 o último quadro emenda no primeiro (o vídeo recomeça sem a pessoa notar)", "fraco")
    except Cancelado:
        raise
    except Exception as e:  # noqa: BLE001 — sem a emenda, o vídeo sai igual
        ctx.avisos.append(f"não consegui emendar o fim no começo ({e})")

    legendas = ffmpeg_tem_legendas()
    fonte_p = achar_fonte(cfg)
    mono_p = achar_fonte_mono()
    tem_fonte = False
    for fp in (fonte_p, mono_p):
        if fp:
            (trab / "fonts").mkdir(exist_ok=True)
            shutil.copy2(fp, trab / "fonts" / fp.name)
            tem_fonte = True
    fam, negrito = info_fonte(fonte_p)
    mono = info_fonte(mono_p) if mono_p else ("Courier New", True)
    fator, seguro = 1.0, False
    if legendas and fonte_p:
        # confere se o FFmpeg desenha a fonte igual à medida (senão as palavras encavalam)
        razao = conferir_fonte_legenda(trab, fam, fonte_p, cfg.i("estilo", "tamanho_legenda", 84))
        if razao and not 0.97 <= razao <= 1.03:
            if 0.8 <= razao <= 1.25:
                fator = razao
            else:
                seguro = True
            ctx.avisos.append(f"o FFmpeg não desenhou a fonte '{fam}' como esperado (diferença de "
                              f"{abs(razao - 1) * 100:.0f}%); ajustei as legendas para não encavalarem. "
                              "Se a letra ficou diferente, escolha outra fonte em Ajustes.")
    gerar_ass(r, cfg, fam, negrito, total, trab / "legendas.ass", fonte_p, mono, fator, seguro)
    if not legendas:
        ctx.avisos.append("seu FFmpeg não tem suporte a legendas (libass); vídeo saiu SEM legendas. "
                          "Instale a versão do gyan.dev.")

    if previa is not None:                 # prévia: só o vídeo, no lugar pedido
        temp = trab / "previa.renderizando.mp4"
        try:
            montar_final(r, cfg, trab, total, temp, legendas, tem_fonte, ctx.avisos)
        except BaseException:
            temp.unlink(missing_ok=True)
            raise
        previa.parent.mkdir(parents=True, exist_ok=True)
        os.replace(temp, previa)
        if cfg.b("video", "limpar_temporarios", True):
            shutil.rmtree(trab, ignore_errors=True)
        return previa
    saida = destino_pronto(r.nome, ".mp4", modo=r.modo)
    # monta no _cache (disco do PC) e só leva o vídeo pronto para a pasta: numa pasta do Google Drive
    # (ou outra que sincroniza) nunca aparece um vídeo pela metade
    temp = trab / f"{r.nome}.renderizando.mp4"
    try:
        musica = montar_final(r, cfg, trab, total, temp, legendas, tem_fonte, ctx.avisos)
    except BaseException:
        temp.unlink(missing_ok=True)
        raise
    progresso("render", 100, "📦 levando o vídeo para a pasta…")
    entregar_arquivo(temp, saida)
    if cfg.b("retencao", "medidor", True):                # 3.3: o medidor (item 31)
        try:
            import fabrica_medidor as FMED
            med = FMED.medir(saida, r, cfg, trab / "legendas.ass")
            msg("   " + FMED.resumo(med), "aviso" if med.get("avisos") else "fraco")
        except Cancelado:
            raise
        except Exception as e:  # noqa: BLE001 — medir nunca derruba o vídeo
            ctx.avisos.append(f"não consegui medir o vídeo ({e})")
            registrar_falha("medidor", e)
    for m, info in MODOS.items():          # 2.0: o roteiro mudou de modo: os arquivos antigos do outro modo saem
        if m == r.modo:
            continue
        for suf in SUFIXOS_PRONTOS:
            velho = P_PRONTOS / info["pasta"] / _PASTA_DO_SUFIXO[suf] / f"{r.nome}{suf}"
            if velho.exists():
                try:
                    _para_lixeira(velho)
                except OSError:
                    pass

    # capa: guarda quadros SEM legenda de cada cena (para a aba Thumbs) e faz a capa no seu estilo
    try:
        import fabrica_thumb
        fabrica_thumb.guardar_meta(r)
        fabrica_thumb.guardar_quadros_limpos(r)
        fabrica_thumb.automatica(r, saida, cfg, ctx.avisos)      # 3.3: 3 capas ligadas ao assunto
    except Cancelado:
        raise
    except Exception as e:  # noqa: BLE001
        try:
            gerar_capa(r, trab, destino_pronto(r.nome, "_capa.jpg", modo=r.modo), cfg, fonte_p)
        except Exception as e2:  # noqa: BLE001
            ctx.avisos.append(f"não consegui gerar a capa: {e} / {e2}")
    if cfg.b("post", "creditos", False):          # 3.4 (item 3): por padrão, só a descrição
        try:
            escrever_creditos(r, ctx, destino_pronto(r.nome, "_creditos.txt", modo=r.modo))
        except OSError as e:
            ctx.avisos.append(f"não consegui gravar os créditos ({e})")
    progresso("render", 100, "📝 escrevendo a descrição dos posts…")
    try:
        import fabrica_ia
        textos_desc = fabrica_ia.escrever_descricao(r, cfg, destino_pronto(r.nome, "_descricao.txt", modo=r.modo),
                                                    ctx.avisos)
        if cfg.b("post", "pdf_titulo", True):            # 3.10: um PDF só com o título e a descrição do YouTube
            try:
                escrever_pdf_titulo(textos_desc.get("youtube_titulo") or r.titulo,
                                    textos_desc.get("youtube_descricao") or "",
                                    destino_pronto(r.nome, "_titulo.pdf", modo=r.modo))
            except Exception as e:  # noqa: BLE001 — o PDF nunca derruba o vídeo
                ctx.avisos.append(f"não consegui gravar o PDF do título ({e})")
        for velho in (destino_pronto(r.nome, "_post.txt", modo=r.modo), P_PRONTOS / f"{r.nome}_post.txt"):
            velho.unlink(missing_ok=True)                                 # o arquivo antigo de legenda
        msg("   📝 descrição pronta (TikTok, Instagram e YouTube) em "
            f"{MODOS[r.modo]['pasta']}{os.sep}textos{os.sep}{r.nome}_descricao.txt", "fraco")
    except Cancelado:
        raise
    except Exception as e:  # noqa: BLE001 — a descrição nunca derruba o vídeo
        ctx.avisos.append(f"não consegui escrever a descrição ({e}); salvei a legenda simples")
        escrever_post(r, cfg, destino_pronto(r.nome, "_post.txt", modo=r.modo))
    try:                                           # 3.3 (item 36): o pacote de postagem (títulos, capas, .srt...)
        import fabrica_ia
        import fabrica_pacote as FPAC
        campos = fabrica_ia.ULTIMOS_CAMPOS.get(r.nome) or \
            fabrica_ia.completar_campos(fabrica_ia.campos_do_roteiro(r), r, cfg, False)
        pac = FPAC.escrever(r, cfg, ctx, campos, r.modo)
        if pac:
            msg(f"   📦 pacote de postagem: {pac.name} (3 títulos, 3 capas, legenda .srt e comentário fixado)", "fraco")
    except Cancelado:
        raise
    except Exception as e:  # noqa: BLE001 — o pacote nunca derruba o vídeo
        ctx.avisos.append(f"não consegui montar o pacote de postagem ({e})")
        registrar_falha("pacote de postagem", e)

    try:
        fabrica_retencao.guardar_estrutura(r)      # para avisar quando os próximos vídeos ficarem "de molde"
    except Exception:  # noqa: BLE001
        pass
    if cfg.b("video", "limpar_temporarios", True):
        shutil.rmtree(trab, ignore_errors=True)
    mb = saida.stat().st_size / 1e6
    onde = "prontos" if P_PRONTOS == P_PRONTOS_PADRAO else str(P_PRONTOS)
    msg(f"   ✔ pronto: {onde}{os.sep}{MODOS[r.modo]['pasta']}{os.sep}videos{os.sep}{saida.name}  "
        f"({total:.1f}s, {mb:.0f} MB, em {time.time() - t0:.0f}s)", "ok")
    if musica:
        msg(f"   ♪ música: {musica}", "fraco")
    if ctx.ilustracoes_ia:
        msg(f"   🎨 {ctx.ilustracoes_ia} ilustração(ões) feitas por IA — ao postar, marque o vídeo como "
            "\"conteúdo gerado por IA\".", "fraco")
    if total < 61 and tamanho_roteiro(cfg)[0] == "longo":
        msg(f"   ℹ tem {total:.0f}s — o TikTok só paga (Recompensas) por vídeos com mais de 1 minuto.", "fraco")
    for a_ in ctx.avisos:
        msg(f"   ⚠ {a_}", "aviso")
    return saida


# ======================================================================
#  Painel HTML para postar
# ======================================================================
def descricoes_do_video(v: Path) -> dict[str, str]:
    """Textos prontos de cada rede para um vídeo (o _descricao.txt novo ou a legenda antiga)."""
    import fabrica_ia
    d = fabrica_ia.ler_descricao(arquivo_pronto(v.stem, "_descricao.txt"))
    if d:
        return d
    post_p = arquivo_pronto(v.stem, "_post.txt")
    legenda = normalizar_linhas(ler_texto(post_p)).strip() if post_p.exists() else ""
    return {"tiktok": legenda, "instagram": legenda} if legenda else {}


SUFIXOS_PRONTOS = (".mp4", "_capa.jpg", "_thumb_youtube.jpg", "_descricao.txt", "_post.txt", "_creditos.txt",
                   "_capa2.jpg", "_capa3.jpg", "_pacote.txt", "_legenda.srt", "_titulo.pdf")     # 3.3: o pacote de postagem
# 1.7: cada tipo de arquivo numa subpasta de "prontos" (vídeos, thumbs e textos)
SUBPASTAS_PRONTOS = {"videos": (".mp4",), "thumbs": ("_capa.jpg", "_thumb_youtube.jpg", "_capa2.jpg", "_capa3.jpg"),
                     "textos": ("_descricao.txt", "_post.txt", "_creditos.txt", "_pacote.txt", "_legenda.srt",
                                "_titulo.pdf")}
_PASTA_DO_SUFIXO = {suf: sub for sub, sufs in SUBPASTAS_PRONTOS.items() for suf in sufs}
_SUFIXOS_LONGOS = sorted(_PASTA_DO_SUFIXO, key=len, reverse=True)
_ORGANIZADO: dict[str, float] = {}
PAINEL_DESATUALIZADO = [False]        # organizar_prontos mexeu nos arquivos: refazer o painel.html


def entregar_arquivo(src: Path, dst: Path, tentativas: int = 8) -> None:
    """Leva um arquivo pronto para o destino, mesmo em outra unidade (ex.: o Google Drive, G:).
    Se o destino estiver em uso (vídeo aberto no player ou o Drive enviando a versão anterior),
    tenta de novo por alguns segundos."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    meio = dst.with_name(dst.stem + ".copiando" + dst.suffix)
    for i in range(tentativas):
        try:
            try:
                os.replace(src, dst)                        # mesma unidade: instantâneo
                return
            except OSError as e:
                if not (e.errno == errno.EXDEV or getattr(e, "winerror", None) == 17):   # 17: outra unidade
                    raise
            shutil.copy2(src, meio)                         # outra unidade: copia e depois troca
            os.replace(meio, dst)
            src.unlink(missing_ok=True)
            return
        except PermissionError:
            if i == tentativas - 1:
                break
            time.sleep(0.5 * (i + 1))
    try:
        meio.unlink(missing_ok=True)
    except OSError:
        pass
    raise ErroUsuario(f"não consegui gravar {dst.name} em {dst.parent}: o arquivo está aberto em outro "
                      "programa (feche o vídeo no player) ou a pasta não deixa gravar. Produza de novo.")


def _substituir(tmp: Path, alvo: Path, tentativas: int = 6) -> None:
    """os.replace com algumas tentativas (pastas sincronizadas às vezes seguram o arquivo por um instante)."""
    for i in range(tentativas):
        try:
            tmp.replace(alvo)
            return
        except PermissionError:
            if i == tentativas - 1:
                raise
            time.sleep(0.25 * (i + 1))


def pastas_google_drive() -> list[Path]:
    """Onde o Google Drive para computador mostra o "Meu Drive" neste PC (a unidade G:, ou a pasta
    espelhada). Lista vazia = o Drive para computador não está instalado (ou não entrou na conta)."""
    nomes = ("Meu Drive", "My Drive")
    candidatas: list[Path] = []
    if IS_WIN:
        try:
            import ctypes
            k32 = ctypes.windll.kernel32  # type: ignore[attr-defined]
            mascara = k32.GetLogicalDrives()
            for i in range(26):
                if not mascara & (1 << i):
                    continue
                raiz = f"{chr(65 + i)}:\\"
                if k32.GetDriveTypeW(raiz) in (2, 5):           # pen drive / CD: pula (evita aviso de "sem disco")
                    continue
                candidatas += [Path(raiz) / n for n in nomes]
        except Exception:  # noqa: BLE001
            candidatas += [Path(f"{c}:\\") / n for c in "GHIJKLMNOPQRSTUVWXYZ" for n in nomes]
    casa = Path.home()
    candidatas += [casa / n for n in nomes] + [casa / "Google Drive" / n for n in nomes] + [casa / "Google Drive"]
    achadas: list[Path] = []
    for p in candidatas:
        try:
            if p.is_dir() and p not in achadas and not any(a in p.parents or p in a.parents for a in achadas):
                achadas.append(p)
        except OSError:
            continue
    return achadas


def no_google_drive(p: Path) -> bool:
    try:
        r = p.resolve()
    except OSError:
        r = p
    return any(r == d or d in r.parents for d in (x.resolve() for x in pastas_google_drive()))


def pasta_modo(modo: str | None = None, base: Path | None = None) -> Path:
    """2.0: cada modo tem a sua pasta dentro de "prontos": curiosidades/ e hipoteticos/."""
    return (base or P_PRONTOS) / MODOS[modo_valido(modo)]["pasta"]


def _pastas_escolhidas(base: Path | None) -> bool:
    """3.10: as pastas escolhidas por tipo valem para a pasta de prontos atual (não para mover/organizar outra)."""
    return bool(PASTAS_TIPO) and (base is None or base == P_PRONTOS)


def pasta_pronto(tipo: str, base: Path | None = None, modo: str | None = None) -> Path:
    """Subpasta de "prontos": <modo>/videos | thumbs | textos. 3.10: ou a pasta escolhida para esse tipo."""
    if _pastas_escolhidas(base):
        escolhida = PASTAS_TIPO.get((modo_valido(modo), tipo))
        if escolhida:
            return escolhida
    return pasta_modo(modo, base) / tipo


def modo_do_texto(texto: str) -> str:
    """O modo escrito no cabeçalho de um roteiro (linha MODO:). Sem a linha: fatos e curiosidades."""
    for li in normalizar_linhas(texto).split("\n")[:15]:
        s = li.strip()
        if s.startswith(">"):
            break
        m = RE_CAB.match(s)
        if m and sem_acento(m.group(1)).lower() == "modo":
            return modo_valido(m.group(2))
    return MODO_PADRAO


def modo_do_roteiro(nome: str) -> str:
    """O modo escrito no roteiro `nome` (em roteiros/). Sem roteiro ou sem a linha: fatos e curiosidades."""
    p = P_ROTEIROS / f"{Path(str(nome)).name}.txt"
    try:
        if p.exists():
            return modo_do_texto(ler_texto(p))
    except OSError:
        pass
    return MODO_PADRAO


def modo_do_pronto(nome: str, base: Path | None = None) -> str | None:
    """Em que modo está o vídeo pronto `nome` (pela pasta onde está o .mp4). None = não achou."""
    escolhidas = _pastas_escolhidas(base)
    base = base or P_PRONTOS
    nome = Path(str(nome)).name
    if escolhidas:
        for (m, tipo), pasta in PASTAS_TIPO.items():
            if tipo == "videos" and (pasta / f"{nome}.mp4").exists():
                return m
    for m, info in MODOS.items():
        if (base / info["pasta"] / "videos" / f"{nome}.mp4").exists():
            return m
    return None


def _locais_pronto(nome: str, suf: str, base: Path) -> list[Path]:
    sub, arq = _PASTA_DO_SUFIXO[suf], f"{nome}{suf}"
    escolhidas = [p / arq for (m, t), p in PASTAS_TIPO.items() if t == sub] if _pastas_escolhidas(base) else []
    return escolhidas + [base / info["pasta"] / sub / arq for info in MODOS.values()] + [base / sub / arq, base / arq]


def destino_pronto(nome: str, suf: str, base: Path | None = None, modo: str | None = None) -> Path:
    """Onde GRAVAR um arquivo do vídeo `nome`: na pasta do modo (a do vídeo, se ele já existe; senão a do
    roteiro) e na subpasta certa, que é criada se faltar."""
    base = base or P_PRONTOS
    nome = Path(str(nome)).name
    modo = modo_valido(modo) if modo else (modo_do_pronto(nome, base) or modo_do_roteiro(nome))
    pasta = pasta_pronto(_PASTA_DO_SUFIXO[suf], base, modo)
    pasta.mkdir(parents=True, exist_ok=True)
    return pasta / f"{nome}{suf}"


def arquivo_pronto(nome: str, suf: str, base: Path | None = None) -> Path:
    """Onde ESTÁ um arquivo do vídeo `nome`: na pasta do modo (ou ainda no lugar antigo, se um programa
    estava com ele aberto quando a Fábrica organizou a pasta). Se não existe, onde ele vai ficar."""
    base = base or P_PRONTOS
    nome = Path(str(nome)).name
    for p in _locais_pronto(nome, suf, base):
        if p.exists():
            return p
    modo = modo_do_pronto(nome, base) or modo_do_roteiro(nome)
    return pasta_pronto(_PASTA_DO_SUFIXO[suf], base, modo) / f"{nome}{suf}"


def _sufixo_pronto(nome_arq: str) -> str | None:
    baixo = nome_arq.lower()
    if ".renderizando." in baixo or baixo.endswith(".tmp.jpg"):
        return None
    return next((suf for suf in _SUFIXOS_LONGOS if baixo.endswith(suf)), None)


EXTRAS_34 = {"_creditos.txt": ("post", "creditos"), "_pacote.txt": ("post", "pacote"),
             "_legenda.srt": ("post", "pacote"), "_capa2.jpg": ("post", "capas_extras"),
             "_capa3.jpg": ("post", "capas_extras"), "_thumb_youtube.jpg": ("post", "thumb_youtube")}


def limpar_extras_prontos(cfg: Cfg) -> int:
    """3.4 (itens 3, 4 e 8): os arquivos extras dos vídeos já prontos (créditos, pacote, .srt, capa2, capa3 e a capa
    do YouTube) vão para a lixeira da Fábrica (_cache\\lixeira) — só os tipos que estão desligados em Ajustes.
    Nada é apagado de vez: dá para pegar de volta na lixeira."""
    n = 0
    for suf, (sec, op) in EXTRAS_34.items():
        if cfg.b(sec, op, False):
            continue
        for arq in list(P_PRONTOS.rglob(f"*{suf}")):
            if "_cache" in arq.parts:
                continue
            try:
                _para_lixeira(arq)
                n += 1
            except OSError:
                pass
    return n


def _para_lixeira(p: Path) -> Path:
    lixeira = P_CACHE / "lixeira"
    lixeira.mkdir(parents=True, exist_ok=True)
    destino = lixeira / f"{time.strftime('%Y%m%d_%H%M%S')}_{p.name}"
    shutil.move(str(p), str(destino))
    return destino


def _arquivos_fora_do_lugar(base: Path) -> list[tuple[Path, str]]:
    """Arquivos de vídeos prontos soltos na raiz (até a 1.6) ou nas pastas videos/thumbs/textos da raiz
    (1.7 a 1.9). Os vídeos vêm primeiro (os outros arquivos seguem o modo do vídeo)."""
    achados: list[tuple[Path, str]] = []
    for pasta in [base] + [base / sub for sub in SUBPASTAS_PRONTOS]:
        try:
            itens = sorted(pasta.iterdir()) if pasta.is_dir() else []
        except OSError:
            continue
        for p in itens:
            suf = _sufixo_pronto(p.name)
            if suf and p.is_file() and (pasta == base or _PASTA_DO_SUFIXO[suf] == pasta.name):
                achados.append((p, suf))
    achados.sort(key=lambda x: x[1] != ".mp4")
    return achados


def organizar_prontos(base: Path | None = None) -> tuple[int, int]:
    """Leva os arquivos dos vídeos prontos para <modo>/videos, <modo>/thumbs e <modo>/textos (2.0: uma pasta
    para cada modo; os vídeos de antes são de fatos e curiosidades). Se já existe um com o mesmo nome no
    destino, fica o mais novo (o outro vai para _cache/lixeira). Arquivo aberto em outro programa fica onde
    está e a Fábrica tenta de novo depois. Devolve (movidos, presos)."""
    base = base or P_PRONTOS
    _ORGANIZADO[str(base)] = time.time()
    if not base.is_dir():
        return 0, 0
    movidos = presos = 0
    for p, suf in _arquivos_fora_do_lugar(base):
        stem = p.name[: -len(suf)]
        modo = modo_do_pronto(stem, base) or modo_do_roteiro(stem)
        dst = pasta_pronto(_PASTA_DO_SUFIXO[suf], base, modo) / p.name
        try:
            dst.parent.mkdir(parents=True, exist_ok=True)
            if dst.exists():
                if p.stat().st_mtime <= dst.stat().st_mtime:
                    _para_lixeira(p)
                    continue
                _para_lixeira(dst)
            p.replace(dst)
            movidos += 1
        except OSError:
            presos += 1
    for sub in SUBPASTAS_PRONTOS:                     # as pastas antigas vazias saem (se der)
        try:
            (base / sub).rmdir()
        except OSError:
            pass
    if movidos and (base / "painel.html").exists():
        PAINEL_DESATUALIZADO[0] = True
    return movidos, presos


def _tem_soltos(base: Path) -> bool:
    return bool(_arquivos_fora_do_lugar(base))


def videos_prontos(base: Path | None = None) -> list[Path]:
    """Os vídeos prontos (prontos/videos; e algum que ainda esteja solto na raiz)."""
    base = base or P_PRONTOS
    if not base.is_dir():
        return []
    if time.time() - _ORGANIZADO.get(str(base), 0.0) > 30 and _tem_soltos(base):
        try:
            organizar_prontos(base)
        except Exception:  # noqa: BLE001 — organizar nunca impede de listar
            _ORGANIZADO[str(base)] = time.time()
    achados: dict[str, Path] = {}
    escolhidas = [p for (m, t), p in PASTAS_TIPO.items() if t == "videos"] if base == P_PRONTOS else []
    for pasta in escolhidas + [base / info["pasta"] / "videos" for info in MODOS.values()] + [base / "videos", base]:
        if not pasta.is_dir():
            continue
        for p in pasta.glob("*.mp4"):
            if ".renderizando" not in p.name:
                achados.setdefault(p.stem.lower(), p)
    return list(achados.values())


def modo_do_arquivo(v: Path) -> str:
    """O modo de um vídeo pronto pela pasta onde ele está."""
    for (m, t), pasta in PASTAS_TIPO.items():         # 3.10: numa pasta escolhida para um tipo de vídeo
        if t == "videos" and v.parent == pasta:
            return m
    for m, info in MODOS.items():
        if v.parent.parent.name == info["pasta"]:
            return m
    return modo_do_roteiro(v.stem)


def contar_prontos(pasta: Path) -> int:
    return len(videos_prontos(pasta)) if pasta.exists() else 0


def mover_prontos(origem: Path, destino: Path) -> tuple[int, int]:
    """Leva os vídeos prontos (e capa, descrição, créditos, marcação de postado) para outra pasta.
    Devolve (vídeos movidos, arquivos que já existiam no destino e ficaram onde estavam)."""
    destino.mkdir(parents=True, exist_ok=True)
    try:
        organizar_prontos(origem)
    except Exception:  # noqa: BLE001
        pass
    movidos = pulados = 0
    for v in sorted(videos_prontos(origem)):
        modo = modo_do_arquivo(v)
        for suf in SUFIXOS_PRONTOS:
            src = arquivo_pronto(v.stem, suf, origem)
            if not src.exists():
                continue
            dst = destino_pronto(v.stem, suf, destino, modo)
            if dst.exists():
                pulados += 1
                continue
            shutil.move(str(src), str(dst))
            if suf == ".mp4":
                movidos += 1
    marcas = origem / "_postados.json"
    if marcas.exists():
        try:
            antigos = json.loads(marcas.read_text(encoding="utf-8"))
            alvo = destino / "_postados.json"
            atuais = json.loads(alvo.read_text(encoding="utf-8")) if alvo.exists() else {}
            alvo.write_text(json.dumps({**antigos, **atuais}, ensure_ascii=False, indent=1), encoding="utf-8")
            marcas.unlink()
        except Exception:  # noqa: BLE001
            pass
    (origem / "painel.html").unlink(missing_ok=True)
    return movidos, pulados


def _rel_painel(p: Path) -> str:
    """Endereço relativo (a partir da raiz de "prontos") para o painel.html."""
    try:
        rel = p.relative_to(P_PRONTOS).as_posix()
    except ValueError:
        rel = p.name
    return urllib.parse.quote(rel)


def gerar_painel() -> Path:
    P_PRONTOS.mkdir(parents=True, exist_ok=True)
    videos = sorted(videos_prontos(), key=lambda p: p.stat().st_mtime, reverse=True)
    cards = []
    import fabrica_ia
    for i, v in enumerate(videos):
        capa_p = arquivo_pronto(v.stem, "_capa.jpg")
        cred_p = arquivo_pronto(v.stem, "_creditos.txt")
        textos = descricoes_do_video(v)
        dur = duracao_midia(v)
        q = _rel_painel
        areas = "".join(f'<textarea id="t{i}_{k}" class="{"" if k == "tiktok" else "oculta"}">'
                        f'{html.escape(textos.get(k, ""))}</textarea>' for k, _r in fabrica_ia.SECOES_DESCRICAO)
        botoes = "".join(f'<button onclick="copiar(\'t{i}_{k}\', this)">Copiar {fabrica_ia.NOMES_SECAO[k]}</button>'
                         for k, _r in fabrica_ia.SECOES_DESCRICAO if textos.get(k))
        cards.append(f"""
<div class="card">
  <video src="{q(v)}" controls preload="metadata" {'poster="' + q(capa_p) + '"' if capa_p.exists() else ''}></video>
  <div class="info">
    <h2>{html.escape(v.stem)}</h2>
    <p class="meta">{dur:.0f}s · {time.strftime('%d/%m %H:%M', time.localtime(v.stat().st_mtime))}
      {' · <a href="' + q(capa_p) + '" download>capa</a>' if capa_p.exists() else ''}
      {' · <a href="' + q(cred_p) + '" target="_blank">créditos</a>' if cred_p.exists() else ''}</p>
    {areas}
    <div class="acoes">{botoes}
    <label><input type="checkbox" data-k="{html.escape(v.name)}"> já postei</label></div>
  </div>
</div>""")
    pagina = f"""<!doctype html>
<html lang="pt-br"><head><meta charset="utf-8"><title>Fábrica Dark — vídeos prontos</title>
<style>
body{{background:#0d0d10;color:#e8e8ea;font-family:"Segoe UI",system-ui,Arial,sans-serif;margin:0;padding:28px}}
h1{{font-size:22px;margin:0 0 4px}} .sub{{color:#8a8a93;margin:0 0 24px}}
.card{{display:flex;gap:20px;background:#17171c;border:1px solid #26262e;border-radius:14px;padding:16px;margin-bottom:16px}}
video{{width:210px;aspect-ratio:9/16;border-radius:10px;background:#000;flex:none}}
.info{{flex:1;display:flex;flex-direction:column;gap:8px}} h2{{margin:0;font-size:18px}}
.meta{{margin:0;color:#8a8a93;font-size:13px}} a{{color:#ffd600}}
textarea{{flex:1;min-height:150px;background:#0d0d10;color:#e8e8ea;border:1px solid #2c2c35;border-radius:10px;padding:10px;font:14px/1.45 inherit;resize:vertical}}
.acoes{{display:flex;gap:10px;align-items:center;flex-wrap:wrap}} .oculta{{display:none}}
button{{background:#ffd600;color:#111;border:0;border-radius:8px;padding:9px 14px;font-weight:700;cursor:pointer}}
.postado{{opacity:.45}}
</style></head><body>
<h1>Vídeos prontos ({len(videos)})</h1>
<p class="sub">Copie a descrição da rede, suba o vídeo (TikTok Studio, Meta Business Suite, YouTube Studio) e marque como postado.</p>
{''.join(cards) or '<p>Nenhum vídeo ainda.</p>'}
<script>
function copiar(id, b) {{
  const t = document.getElementById(id); const antes = b.textContent;
  const ok = () => {{ b.textContent = 'Copiado ✓'; setTimeout(() => b.textContent = antes, 1500); }};
  const reserva = () => {{ t.classList.remove('oculta'); t.select(); document.execCommand('copy');
    if (!id.endsWith('_tiktok')) t.classList.add('oculta'); ok(); }};
  try {{ navigator.clipboard.writeText(t.value).then(ok, reserva); }} catch (e) {{ reserva(); }}
}}
document.querySelectorAll('input[data-k]').forEach(cb => {{
  const k = 'postado:' + cb.dataset.k, card = cb.closest('.card');
  try {{ cb.checked = localStorage.getItem(k) === '1'; }} catch (e) {{}}
  card.classList.toggle('postado', cb.checked);
  cb.addEventListener('change', () => {{
    try {{ localStorage.setItem(k, cb.checked ? '1' : '0'); }} catch (e) {{}}
    card.classList.toggle('postado', cb.checked);
  }});
}});
</script></body></html>"""
    destino = P_PRONTOS / "painel.html"
    destino.write_text(pagina, encoding="utf-8")
    return destino


# ======================================================================
#  Funções de apoio para a interface (fabrica_app.pyw)
# ======================================================================
VOZES_PADRAO = [
    {"nome": "pt-BR-AntonioNeural", "genero": "masculina", "local": "pt-BR"},
    {"nome": "pt-BR-FranciscaNeural", "genero": "feminina", "local": "pt-BR"},
    {"nome": "pt-BR-ThalitaMultilingualNeural", "genero": "feminina", "local": "pt-BR"},
]


def salvar_config(mudancas: dict[tuple[str, str], str]) -> None:
    """Grava opções no config.ini trocando só a linha de cada opção (mantém os comentários)."""
    texto = ler_texto(CONFIG_ARQ) if CONFIG_ARQ.exists() else CONFIG_PADRAO
    linhas = texto.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    pedidas = {(sec.lower(), ch.lower()): str(v).replace("\n", " ").strip() for (sec, ch), v in mudancas.items()}
    feitas: set[tuple[str, str]] = set()
    secao = None
    for i, li in enumerate(linhas):
        m = re.match(r"^\s*\[([^\]]+)\]\s*$", li)
        if m:
            secao = m.group(1).strip().lower()
            continue
        m = re.match(r"^\s*([A-Za-z_][\w.]*)\s*=", li)          # 2.1: aceita "estilo.cor_destaque"
        if m and secao and (secao, m.group(1).lower()) in pedidas:
            k = (secao, m.group(1).lower())
            linhas[i] = f"{m.group(1)} = {pedidas[k]}"
            feitas.add(k)
    for (sec, ch), valor in pedidas.items():
        if (sec, ch) in feitas:
            continue
        ini = next((n for n, li in enumerate(linhas) if li.strip().lower() == f"[{sec}]"), None)
        if ini is None:
            linhas += ["", f"[{sec}]", f"{ch} = {valor}"]
            continue
        fim = ini + 1
        while fim < len(linhas) and not re.match(r"^\s*\[", linhas[fim]):
            fim += 1
        while fim > ini + 1 and not linhas[fim - 1].strip():
            fim -= 1
        linhas.insert(fim, f"{ch} = {valor}")
    CONFIG_ARQ.write_text("\n".join(linhas), encoding="utf-8")


def _migrar_partes_342() -> bool:
    """3.4.2: a aba "Vídeos animados" virou três (E se...?, Ciência e Histórias). Cada parte começa com os ajustes
    que valiam para as três (o preset, a música e o visual próprio do E se...?) e, daí em diante, muda sozinha.
    Roda uma vez: o config.ini que já tem "preset_ciencia" (o novo, ou o que já passou por aqui) fica como está."""
    if not CONFIG_ARQ.exists():
        return False
    cp = configparser.ConfigParser(interpolation=None, strict=False)
    try:
        cp.read_string(ler_texto(CONFIG_ARQ))
    except configparser.Error:
        return False
    if not cp.has_section("modos") or cp.has_option("modos", "preset_ciencia"):
        return False
    base_preset = cp.get("modos", "preset_hipoteticos", fallback="Bonecos (E se...?)")
    mud: dict[tuple[str, str], str] = {("modos", "preset_ciencia"): base_preset}
    if not cp.has_option("modos", "preset_historias"):
        mud[("modos", "preset_historias")] = base_preset
    if not cp.has_option("modos", "musica_ciencia"):
        mud[("modos", "musica_ciencia")] = cp.get("modos", "musica_hipoteticos", fallback="auto")
    if cp.has_section("visual_hipoteticos"):       # o visual feito só para os animados vale para as três
        proprios = {k: v for k, v in cp.items("visual_hipoteticos") if k in CAMPOS_POR_PARTE}
        for parte in ("ciencia", "historias"):
            if not cp.has_section(f"visual_{parte}"):
                mud.update({(f"visual_{parte}", k): v for k, v in proprios.items()})
    salvar_config(mud)
    return True


def limpar_secao(sec: str) -> None:
    """Apaga as opções de uma seção do config.ini (mantém os comentários). Ex.: voltar ao visual do preset."""
    if not CONFIG_ARQ.exists():
        return
    linhas = ler_texto(CONFIG_ARQ).replace("\r\n", "\n").replace("\r", "\n").split("\n")
    secao, out = None, []
    for li in linhas:
        m = re.match(r"^\s*\[([^\]]+)\]\s*$", li)
        if m:
            secao = m.group(1).strip().lower()
        elif secao == sec.lower() and re.match(r"^\s*[A-Za-z_][\w.]*\s*=", li):
            continue
        out.append(li)
    CONFIG_ARQ.write_text("\n".join(out), encoding="utf-8")


def status_roteiro(p: Path) -> str:
    """novo | alterado | pronto"""
    v = arquivo_pronto(p.stem, ".mp4")
    if not v.exists():
        return "novo"
    mt = p.stat().st_mtime
    for ext in EXT_AUD:
        a = p.with_suffix(ext)
        if a.exists():
            mt = max(mt, a.stat().st_mtime)
    return "pronto" if v.stat().st_mtime >= mt else "alterado"


def titulo_rapido(p: Path) -> str:
    try:
        for li in ler_texto(p).splitlines()[:15]:
            m = re.match(r"^\s*t[ií]tulo\s*:\s*(.+)$", li, re.I)
            if m:
                return m.group(1).strip()
    except Exception:
        pass
    return p.stem.replace("_", " ")


PROMPT_PADRAO = 'Este é o pedido que a Fábrica manda para a IA escrever um roteiro (aba Ideias e botão "Criar com IA").\nPode editar à vontade: a Fábrica usa tudo o que estiver ABAIXO da linha de ====. O [TEMA] é trocado pelo assunto\ne [PALAVRAS], [SEGUNDOS], [CENAS], [REGRA_TAMANHO] e [REGRA_FINAL] mudam conforme os Ajustes. [GUIA_ROTEIRO] e\n[GUIA_TITULO] viram os blocos do GUIA_DE_VIRALIZACAO.txt.\nQuando a Fábrica acha o tema na Wikipédia, o texto do artigo vai junto no fim do pedido e a IA só pode usar esses fatos.\nPara usar sem a Fábrica: copie o texto abaixo, troque o [TEMA] e cole no Claude, ChatGPT ou Gemini.\n=====================================================================\n\nVocê é roteirista de um perfil "dark" (sem rosto) de fatos e curiosidades em vídeos curtos (TikTok, Reels e\nShorts), em português do Brasil.\nEscreva um roteiro sobre: [TEMA]\n\nGUIA (vale para tudo o que vem abaixo)\n[GUIA_ROTEIRO]\n\nÂNGULO\n- Funciona neste tipo de canal: corrigir o que todo mundo acha que sabe ("como X realmente aconteceu") e\n  trazer o assunto para perto de quem assiste, no Brasil. Quando couber, faça uma ponte com a vida de quem\n  assiste ("é por isso que até hoje você...").\n- Prefira temas com porta de entrada: uma pessoa + um verbo simples, que qualquer um entende (família, corpo,\n  dinheiro, comida, escola, um mistério, alguém famoso).\n\nESTRUTURA (é o que segura a pessoa até o fim)\n1. GANCHO (cena 1): o fato mais estranho da história, em até 12 palavras, dito logo no primeiro segundo.\n   As DUAS PRIMEIRAS PALAVRAS levam o assunto e o impacto ("Mappin faliu...", "Smog tóxico..."). Nunca comece\n   com "Você sabia", "Olha", "Hoje", "Gente" ou "Então". Abra algo que parece impossível e que só se resolve\n   no fim. A imagem da cena 1 tem que ser forte e mostrar o assunto (wiki, jogo, video, foto ou mapa) — nunca\n   "frase" nem "escuro" na cena 1.\n2. PROMESSA + CONTEXTO: comece a cena 2 com meia frase que aumenta a aposta e promete a resposta, com\n   palavras suas e diferentes a cada vídeo; depois, o contexto (1 ou 2 cenas): quem, onde e quando.\n3. PEQUENAS MISSÕES: a cada uma ou duas cenas, uma pergunta curta e a resposta logo depois ("E por que ninguém\n   percebeu? Porque..."). Vídeo com uma missão só cansa.\n4. VIRADA (perto da metade): o momento em que tudo muda ("Só que...", "Mas o pior...").\n5. ESCALADA (2 a 4 cenas): consequências em ordem crescente, cada uma maior que a anterior.\n6. REVELAÇÃO (penúltima cena): o detalhe mais surpreendente, guardado até aqui.\n7. FECHO (última cena): [REGRA_FINAL]\n\nNARRAÇÃO (a fala é escrita do jeito que se fala)\n- [PALAVRAS] palavras no total (dá de [SEGUNDOS] segundos), em [CENAS] cenas. [REGRA_TAMANHO]\n- Cada cena tem UMA frase falada, de 6 a 16 palavras (no máximo 2 frases curtas), em ordem direta.\n- NÚMEROS POR EXTENSO NA FALA, como se lê: "mil novecentos e noventa e nove", "três vezes", "um sexto",\n  "cinquenta graus", "quase mil e setecentos quilômetros por hora". Arredonde ("mais de três mil", não\n  "3.217"); só anos ficam exatos. Algarismos só nas linhas de tela (> numero:, > linha do tempo:, @ ...).\n- DENSIDADE: cada fala traz um fato concreto novo (número, nome, lugar, causa ou consequência). Proibidas\n  as frases de enchimento ("isso é muito interessante", "vamos descobrir", "fica até o final").\n- TERMOS: todo termo que um jovem de 12 anos não conhece é explicado na mesma fala, em até dez palavras, com\n  uma comparação do dia a dia ("o smog tóxico, uma névoa de fumaça e poluição que arde o nariz").\n- NUNCA escreva ações nem indicações na fala (nada entre parênteses ou colchetes, nada de "ele aponta").\n- NENHUM PEDIDO no roteiro: nada de "olá pessoal", "neste vídeo", "se inscreva", "segue", "curte" ou\n  "comenta". A Fábrica coloca sozinha, no fim, o pedido para comentar a PALAVRA (veja o FORMATO).\n- Prefira o concreto (números, nomes, lugares, datas) aos adjetivos ("enorme", "incrível", "chocante").\n- Em cada cena, marque com *asteriscos* UMA palavra-chave: a mais forte e curta da frase (nunca um número\n  longo por extenso). Ela aparece grande na tela, com um zoom na imagem.\n\nFATOS (o canal vive de credibilidade: fato inventado leva "fake" nos comentários e o vídeo perde alcance)\n- Só fatos verdadeiros e verificáveis. Não invente lugares, pessoas, lendas, números, nomes, citações,\n  segredos nem easter eggs.\n- Se houver uma FONTE no fim deste pedido, use SOMENTE os fatos dela.\n- Nada de exagero: evite "o maior", "o único", "ninguém", "nunca" e "todos" quando não for comprovado.\n  Na dúvida, deixe de fora. Se algo for lenda ou boato, diga isso na própria narração ("dizem que").\n\nTÍTULO\n[GUIA_TITULO]\n\nFORMATO (é lido por um programa; siga exatamente)\nTITULO: até 50 caracteres, sem #, sem "Você sabia", começando pelo tema com duas palavras fortes e com UMA\n        palavra-chave em MAIÚSCULAS (ex.: "Mappin FALIU: o fim de um gigante de São Paulo")\nSERIE: nome da série, se o pedido indicar uma (se não indicar, não escreva esta linha)\nPICO: o número da cena com a revelação mais forte\nPALAVRA: uma palavra curta da própria história, em MAIÚSCULAS, para as pessoas comentarem (ex.: MAPPIN, MÃE,\n         DEZ, VULCÃO)\n// FONTE: 1 a 3 fontes onde os fatos podem ser conferidos (de preferência os links da FONTE)\n\nDepois, as cenas. Cada cena começa com uma linha ">" dizendo o que aparece na tela e, embaixo dela,\na narração da cena. O QUE APARECE NA TELA TEM QUE SER EXATAMENTE O QUE A FRASE FALA: se a frase fala do\nprédio, mostre o prédio; se fala do jogo, mostre o jogo; se fala de uma cidade, mostre a cidade no mapa.\n\nTipos de cena (varie bastante; nunca repita o mesmo tipo duas vezes seguidas; não use sempre a mesma ordem):\n> wiki: título exato do artigo da Wikipédia de um lugar, prédio, pessoa ou evento   (fotos reais)\n> jogo: nome exato do jogo | o que mostrar          (prints do jogo; ex.: jogo: Grand Theft Auto V | Los Santos)\n> video: 2 a 4 palavras EM INGLÊS de algo que se VÊ e existe em banco de vídeos\n         (ex.: rubber tree plantation, jungle river aerial, old factory ruins)\n> foto: 2 a 4 palavras EM INGLÊS de um objeto ou lugar concreto     (ex.: vintage newspaper, rusty water tower)\n> mapa: Lugar, Estado | detalhe curto                 (no Brasil; ex.: Varginha, MG | janeiro de 1996)\n> mapa: Lugar, País | detalhe curto                   (no exterior; ex.: Pripyat, Ucrânia | abril de 1986)\n> mapa: Lugar A -> Lugar B | detalhe                  (viagem ou rota; ex.: Lisboa, Portugal -> Salvador, BA | 1549)\n> numero: valor | legenda curta                                       (ex.: R$ 1,2 bilhão | em dívidas)\n> linha do tempo: ano fato | ano fato | ano fato                      (de 3 a 5 marcos bem curtos)\n> jornal: MANCHETE CURTA | linha fina | ano                           (manchete da época, com fatos reais)\n> frase: a mesma frase narrada nessa cena, com até 8 palavras         (boa na revelação; nunca na cena 1)\n> ilustracao: descrição EM INGLÊS e bem precisa do que a frase conta  (só quando não existe foto real; no máximo 2)\n> infografico: TEXTO CURTO | causas: A + B + C   (ou: A -> B -> C, ou: globo: Brasil, ou: poeira)\n               (desenho de explicador, fundo escuro: para causas, números e processos sem foto boa)\n> escuro                                                              (tela escura para um suspense; no máximo 1)\n\nRegras das imagens:\n- Termos de busca concretos e visuais, ligados ao que a frase diz. Nada de palavras abstratas ou emoções\n  (mystery, fear, heat, power) nem imagens genéricas que não têm a ver com o assunto.\n- Prefira vídeo curto a foto parada quando existir. Quando o vídeo for sobre um jogo, use "jogo:" na maioria.\n- Não repita os mesmos termos de busca em cenas diferentes.\n- Use pelo menos 1 animação (mapa, numero, linha do tempo, jornal, frase ou infografico); em vídeos de mais\n  de 1 minuto, use 3.\n- Nunca use ilustracao para "mostrar" pessoas reais ou provas de fatos reais.\nPara escrever um texto na tela (data, lugar, nome), ponha embaixo da linha ">" uma linha começando com @\n  ex.: @ São Paulo, 1999        (aparece digitado e não é narrado; no máximo 3 no roteiro inteiro)\n\nNo fim, uma linha "POST:" e, embaixo, estas linhas (a Fábrica monta com elas a descrição, os títulos e as\nhashtags do TikTok, do Instagram e do YouTube):\nGANCHO: uma frase curta com o tema e as duas palavras fortes do vídeo (nunca "Você sabia"), até 12 palavras\nEXPLICACAO: 1 ou 2 frases curtas explicando o fato principal\nPERGUNTA: uma pergunta fácil para as pessoas comentarem\nBUSCA: como as pessoas pesquisariam esse assunto no YouTube, de 3 a 6 palavras (ex.: por que o mappin faliu)\nTITULOS: 3 opções de título nas regras do TITULO, separadas por " | "\nAREA: exatamente uma destas: ciencia, historia, misterio, animais, espaco, corpohumano, tecnologia, engenharia, geografia, games, esporte\nASSUNTOS: 2 a 4 palavras sobre o que aparece no vídeo, sem acento e sem # (ex.: egito, cleopatra, piramides)\nNão use markdown, negrito, emojis, hashtags, numeração de cenas nem comentários fora desse formato.\n\nEXEMPLO DO FORMATO (só o começo)\nTITULO: Mappin FALIU: o fim de um gigante de São Paulo\nSERIE: Arquivo Perdido\nPICO: 4\nPALAVRA: CREDIÁRIO\n// FONTE: https://pt.wikipedia.org/wiki/Mappin\n\n> wiki: Mappin\n@ São Paulo, 1999\nMappin falido: a loja mais famosa de São Paulo *fechou* de um dia para o outro.\n\n> wiki: Edifício Mappin\nE como uma loja de quase oitenta e seis anos *some* assim? Em mil novecentos e noventa e nove, ela apagou as luzes.\n\n> numero: R$ 1,2 bilhão | em dívidas\nAs dívidas passavam de um vírgula dois bilhão de *reais*.\n\n> mapa: Praça Ramos de Azevedo, São Paulo | centro\nTudo aconteceu bem aqui, em frente ao *Theatro* Municipal.\n\nPOST:\nGANCHO: Mappin falido: o fim da loja mais famosa de São Paulo\nEXPLICACAO: O Mappin popularizou o crediário no Brasil e fechou em 1999 com mais de R$ 1 bilhão em dívidas.\nPERGUNTA: Você chegou a conhecer o Mappin?\nBUSCA: por que o mappin faliu\nTITULOS: Mappin FALIU: o fim de um gigante de São Paulo | Mappin falido: o que deu ERRADO? | O dia em que o Mappin APAGOU\nAREA: historia\nASSUNTOS: mappin, saopaulo, crediario\n'
PROMPTS_ANTIGOS = {"59e8199454a057d4", "4d088aa1db63c66a", "8737b1e8da630f8c", "b77f01d23e897bad", "550a15ee9ee7dae7", "a6e26e9f6af6e974",
                   "eb518dcd890b9a3d"}     # padrões de versões antigas (trocados sozinhos)


PROMPT_E_SE = """Este é o pedido que a Fábrica manda para a IA escrever um roteiro da parte "E se...?" (situações hipotéticas).
Pode editar à vontade: a Fábrica usa tudo o que estiver ABAIXO da linha de ====. Os campos entre [ ] são trocados
sozinhos, como no PROMPT_PARA_IA.txt ([PERSONAGENS], [L1] e [L2] viram a dupla do vídeo, que muda a cada roteiro;
[PROGRAMA] vira o nome do programa; [GUIA_ROTEIRO] e [GUIA_TITULO] viram os blocos do GUIA_DE_VIRALIZACAO.txt).
=====================================================================

Você é roteirista da parte "E se...?" de um perfil de vídeos curtos (TikTok, Reels e Shorts), em português do
Brasil: situações hipotéticas e curiosas explicadas com ciência de verdade e humor. O vídeo é 100% desenho
animado (nada de foto, vídeo ou imagem de IA), apresentado por dois personagens que são partículas do átomo e
conversam num laboratório. Neste vídeo a dupla é:
[PERSONAGENS]
Escreva um roteiro sobre: [TEMA]

GUIA (vale para tudo o que vem abaixo)
[GUIA_ROTEIRO]

LINGUAGEM SIMPLES (o mais importante: qualquer pessoa entende de primeira)
- Fale como numa conversa com um amigo de 12 anos: palavras do dia a dia, frases curtas e diretas.
- Todo termo que um jovem de 12 anos não conhece é explicado na mesma fala, em até dez palavras, com uma
  comparação do dia a dia ("a gravidade, a força que puxa tudo para baixo").
- NÚMEROS POR EXTENSO NA FALA, arredondados e fáceis de falar: "quase mil e setecentos quilômetros por hora"
  (não "1.670 km/h"), "uns seis mil graus", "trezentas mil Terras", "três vezes", "um sexto" (nunca notação
  científica, nunca "10 elevado a"). Algarismos só nas linhas de tela (lousa, mapa). Melhor ainda: uma
  comparação do dia a dia ("mais rápido que um avião", "do tamanho de três Maracanãs").
- Cada fala traz um fato concreto novo (número, nome, lugar, causa ou consequência). Proibidas as frases de
  enchimento ("isso é muito interessante", "vamos descobrir", "fica até o final").

SÓ OS DOIS FALAM
- Não existe narrador: TODA fala começa com "[L1]:" ou "[L2]:".
- Cada fala tem que soar como quem fala: [JEITO].
- NUNCA escreva ações na fala (nada entre parênteses ou colchetes, nada de "Pedron aponta o céu"): gesto e
  expressão vão só na linha "> lab:" (ex.: "> lab: P apontando, E rindo").
- Os dois veem a mesma coisa de jeitos diferentes, mas a ciência é sempre a mesma e verdadeira.

ESTRUTURA (simples e em ordem: quem assiste entende tudo de primeira)
1. GANCHO (cena 1, no laboratório): DUAS PALAVRAS FORTES + a pergunta do vídeo, em até 12 palavras, já no
   primeiro segundo ("Terra parada: e se ela parasse de girar por um segundo?"). As duas primeiras palavras
   levam o assunto e o impacto; nunca comece com "E se", "Você sabia", "Olha", "Hoje" ou "Gente".
   Logo depois a Fábrica coloca sozinha a apresentação ("Eu sou o ..., o próton!" / "E eu sou o ..., o elétron,
   e você está no [PROGRAMA]!"). Não escreva apresentação, cumprimento nem o nome do programa.
2. A RESPOSTA CURTA (1 cena): a resposta direta, numa frase simples.
3. O PORQUÊ, NA LOUSA (1 ou 2 cenas): um dos dois explica a ciência na lousa, uma ideia por cena, com palavras
   do dia a dia (se usar um termo técnico, explique na mesma fala).
4. A ESCADA (5 degraus): as consequências em ordem ("primeiro...", "depois...", "no fim..."), cada degrau mais
   absurdo que o anterior, com números reais e comparações fáceis. PEQUENAS MISSÕES: a cada uma ou duas cenas,
   um dos dois faz uma pergunta curta e a resposta vem logo depois (cena animada, mapa ou lousa).
5. UM EXPERIMENTO (1 no vídeo): um dos dois mostra a ideia na bancada.
6. REVELAÇÃO (penúltima cena): o efeito mais surpreendente, guardado até aqui.
7. FECHO (última cena, no laboratório): [REGRA_FINAL]
   Antes do fecho a Fábrica coloca sozinha o pedido: um dos dois pede para comentarem a PALAVRA.

FALAS
- [PALAVRAS] palavras no total (dá de [SEGUNDOS] segundos), em [CENAS] cenas. [REGRA_TAMANHO]
- Cada cena tem UMA fala curta (6 a 16 palavras), como numa conversa de verdade: uma ideia por fala, frases
  diretas, sem enrolação.
- A ciência tem que ser verdadeira (se houver FONTE no fim, use os fatos dela). O humor vem das reações e das
  personalidades, não de fatos inventados.
- Marque com *asteriscos* UMA palavra-chave por cena: a mais forte e curta (nunca um número longo por extenso).
- NENHUM PEDIDO no roteiro: nada de "olá pessoal", "neste vídeo", "se inscreva", "segue", "curte" ou "comenta"
  (o pedido para comentar a PALAVRA vem sozinho no fim).

TÍTULO
[GUIA_TITULO]

FORMATO (é lido por um programa; siga exatamente)
TITULO: até 50 caracteres, sem #, com UMA palavra-chave em MAIÚSCULAS, começando pelas duas palavras fortes
        (ex.: "Terra PARADA: e se ela parasse de girar?")
MODO: hipoteticos
BONECOS: [L1] [L2]
PALAVRA: uma palavra curta da própria história, em MAIÚSCULAS, para as pessoas comentarem (ex.: FREEZER, LUA)
// FONTE: onde a ciência pode ser conferida

Depois, as cenas. Cada cena começa com uma linha ">" dizendo o que aparece na tela e, embaixo, a fala.
Tipos de cena:
> lab: [L1] expressão, [L2] expressão
     os dois conversando no laboratório (perguntas, respostas e reações).
     expressões: neutro, feliz, rindo, surpreso, assustado, bravo, triste, pensativo, confuso, desanimado
> lousa: TÍTULO | coisa -> coisa | DESTAQUE
     a câmera chega perto da lousa e quem fala explica, apontando; a explicação aparece escrita a giz (aqui pode
     algarismo: "1.700 km/h").
     TÍTULO: 1 a 4 palavras. coisas: até 3 desenhos (os mesmos da cena animada) ligados por "->" (uma leva à
     outra) ou "+" (lado a lado). DESTAQUE: o número arredondado da fala (ou uma comparação curta). Pode deixar
     uma parte vazia. ex.: "lousa: ROTAÇÃO | terra -> pessoa | 1.700 km/h"    "lousa: QUANTO CALOR? | | 200 °C"
> cena: o cenário e o que se mexe nele        (cena animada na tela toda, SEM os personagens; a voz de quem
     fala vai por cima). Use quando a fala MOSTRA o que acontece.
     um cenário e até 4 coisas, cada uma com o que ela faz, separados por ponto e vírgula; "coisa -> coisa"
     desenha uma seta de uma para a outra (uma leva à outra).
       cenários: espaço, céu, noite, mar, cidade, natureza, gelo, calor, laboratório, lousa
       coisas: terra, lua, sol, estrela, planeta, foguete, meteoro, ovni, nuvem, chuva, raio, neve, gota, onda,
         árvore, flor, montanha, vulcão, fogo, gelo, pessoa, pessoas, peixe, pássaro, dinossauro, cachorro, casa,
         prédio, carro, avião, navio, relógio, termômetro, dinheiro, moeda, coração, lâmpada, celular, livro, maçã,
         troféu, coroa, bomba, explosão, lupa, cérebro, olho, alerta, pergunta, certo, errado, terremoto,
         furacão, tornado, neurônio, célula, bactéria, dna, dente, osso, músculo, estômago, pulmão, nariz,
         orelha, mão
       o que fazem: gira, para, some, explode, cai, sobe, voa, cresce, encolhe, derrete, treme, pulsa, orbita,
         brilha, apaga, congela, esquenta, muitos (ex.: "muitas pessoas")
       ex.: "cena: espaço; terra para; pessoas voam"    "cena: mar; onda cresce; navio treme"
            "cena: espaço; sol -> terra; relógio"
> experimento: o experimento | o que acontece   (quem fala faz o experimento na bancada; o outro reage)
     o detalhe diz o que a bancada mostra: "balança | Terra contra Lua | Terra mais pesada";
     "prisma | laser" (uma cor não se divide), "prisma | dois prismas" (as cores voltam a ser branco),
     "prisma | gota de chuva", "prisma | o violeta desvia mais"; "aquecer | ferve a 100 °C".
     experimentos: ímã, vulcão, circuito (lâmpada), béquer (reação que muda de cor), balança, prisma (arco-íris),
       pêndulo, queda (gravidade), foguete, aquecer (ferver), gelo (derreter), balão, planta, átomo,
       microscópio, cronômetro
     ex.: "experimento: béquer | azul vira rosa"     "experimento: ímã | atrai os clipes"
> mapa: onde | coisa em LUGAR | coisa de LUGAR -> LUGAR   (mapa do desenho com as coisas da fala em cima;
     a voz de quem fala vai por cima). Use quando a fala cita um lugar de verdade ou o planeta inteiro.
     onde: o lugar que aparece (país, estado, cidade, oceano, continente) ou "mundo" (um globo girando).
     Depois, separadas por "|", as coisas que a fala conta (até 4), cada uma no lugar dela:
       coisa (o que faz) em LUGAR     ex.: meteoro cai em Yucatán | vulcão explode em Islândia | pessoas em Índia
       coisa de LUGAR -> LUGAR        ex.: avião de São Paulo -> Lisboa | onda de Japão -> Havaí
       destaque LUGAR                 o país ou o estado pintado
       coisa cobre LUGAR              ex.: gelo cobre Europa | água cobre Holanda
       círculo de 500 km em LUGAR     a área em volta, no tamanho de verdade
       "texto curto" em LUGAR         uma etiqueta (boa para números: "45 °C", "8 bilhões")
     as coisas são as mesmas da cena animada (e também calor e frio). Lugares com o nome em português.
     ex.: "mapa: mundo | meteoro cai em Yucatán | onda de Yucatán -> Brasil"
          "mapa: Brasil | calor em Cuiabá | "45 °C" em Cuiabá"
Regras: comece e termine no laboratório. Explique o porquê na lousa (1 a 3 lousas no vídeo) e mostre as
consequências em cenas animadas e mapas; nunca 3 cenas seguidas do mesmo tipo. Cada cena mostra TUDO o que a
fala diz: cada coisa citada vira um desenho e cada lugar citado vai no mapa. Escreva uma "cena:" diferente em
cada cena animada, mostrando exatamente o que a fala conta. Se o tema passa por lugares ou pelo planeta
inteiro, use 1 ou 2 mapas. Use 1 experimento. Nunca use foto, vídeo, ilustração, 3d nem meme.

No fim, uma linha "POST:" e, embaixo:
GANCHO: as duas palavras fortes + a pergunta do vídeo, com até 12 palavras (nunca "Você sabia")
EXPLICACAO: 1 ou 2 frases curtas com a resposta
PERGUNTA: uma pergunta fácil para as pessoas comentarem
BUSCA: como as pessoas pesquisariam esse assunto no YouTube, de 3 a 6 palavras (ex.: e se a terra parasse)
TITULOS: 3 opções de título nas regras do TITULO, separadas por " | " (uma delas pode ser "E se" + quem +
         a ideia, como "E se o SOL apagasse por um minuto?")
AREA: ciencia, espaco, corpohumano, geografia, tecnologia, historia, animais ou engenharia
ASSUNTOS: 2 a 4 palavras sobre o tema, sem acento e sem # (ex.: terra, rotacao, gravidade)
Não use markdown, negrito, emojis, hashtags nem numeração de cenas.

EXEMPLO DO FORMATO (só o começo; aqui a dupla é P e E, mas no seu roteiro use [L1] e [L2])
TITULO: Terra PARADA: e se ela parasse de girar?
MODO: hipoteticos
BONECOS: P E
PALAVRA: FREEZER
// FONTE: https://pt.wikipedia.org/wiki/Rotação_da_Terra

> lab: P surpreso, E desanimado
P: Terra parada: e se ela parasse de girar, só por *um* segundo?

> cena: cidade; pessoas voam; carro voa
E: Resposta curta: a gente ia sair *voando*. Ótimo.

> lousa: POR QUÊ? | terra -> pessoa | 1.700 km/h
P: É que o chão gira a quase mil e setecentos quilômetros por hora, mais rápido que um *avião*.

> experimento: queda | as duas bolas caem juntas
P: Se o chão para, tudo que está solto continua *andando*, igual a essas bolas!

> lab: E assustado, P apontando
E: E o *mar*? Me diz que o mar fica parado...
"""
PROMPTS_E_SE_ANTIGOS = {"30684a9c6b54dbef"}     # 3.3: o padrão da 3.2.1 (trocado sozinho)


# ---------------------------------------------------------------------- 3.3: o guia de viralização (item 22)
ARQ_GUIA = BASE / "GUIA_DE_VIRALIZACAO.txt"
GUIA_PADRAO = '// GUIA DE VIRALIZAÇÃO da Fábrica Dark (3.3). Toda IA da Fábrica recebe o bloco que serve para o que ela faz.\n// Pode editar: cada bloco começa com [NOME]. Linhas com // são ignoradas. Se você não mexer, as versões\n// novas da Fábrica atualizam este arquivo sozinhas.\n\n[ROTEIRO]\n- O clique nasce do tema: pegue o ângulo mais estranho ou mais extremo do assunto, sem mentir.\n- O que o título e a capa prometem aparece nos 3 primeiros segundos. Nada de introdução.\n- As duas primeiras palavras faladas levam o assunto e o impacto ("Terra parada...", "Smog tóxico...").\n- O gancho abre com algo que parece impossível e deixa claro por que vale ficar até o fim.\n- Depois do gancho, pare de anunciar e mostre: cada fala traz um fato novo e concreto (número, nome,\n  lugar, causa ou consequência). Uma ideia por fala; cena nova a cada 3 a 6 segundos.\n- Pequenas missões: a cada uma ou duas cenas, uma pergunta curta e a resposta logo depois.\n- Perto da metade, uma virada que surpreende ("só que...", "mas o pior...").\n- Escada de intensidade: cada consequência maior que a anterior; a mais forte fica na penúltima cena.\n- Fim curto e seco logo depois da revelação, sem "tchau" nem "é isso". Nenhum pedido no meio do vídeo.\n- Conversa que um jovem de 12 anos entende; termo difícil é explicado na mesma fala, em até dez palavras.\n- Números por extenso na fala, do jeito que se fala ("dois mil", "três vezes", "um sexto").\n- Um momento-assinatura por vídeo: o que só este canal faz (o experimento, o mapa, a transformação).\n- Só fatos que dá para conferir. Varie a estrutura de um vídeo para o outro.\n\n[TITULO]\n- Até 50 caracteres, sem # e sem "Você sabia". Começa pelo tema, com duas palavras fortes.\n- Uma palavra-chave em MAIÚSCULAS (no máximo duas seguidas), nunca o título inteiro.\n- Verbo forte e do jeito que as pessoas pesquisam: uma pessoa + um verbo simples funcionam bem.\n- Título e capa contam uma história só e não repetem as mesmas palavras.\n- Escreva várias opções e fique com a que segue melhor estas regras.\n\n[CAPA]\n- Um ponto de foco só, legível no tamanho de um celular, com contraste alto.\n- Mostre só o que aparece no vídeo. Texto de 2 a 4 palavras que completa o título, sem repetir.\n- Nos vídeos animados: o apresentador reagindo e o assunto grande; nos fatos: a imagem mais forte do tema.\n\n[DESCRICAO]\n- A primeira frase é o jeito que as pessoas pesquisam esse assunto.\n- Curta e direta. Todo número com o dono certo, sem exagero.\n- Se o vídeo pede para comentar uma palavra, a descrição repete a mesma palavra.\n'
GUIAS_ANTIGOS: set[str] = set()      # impressões digitais dos guias padrão de versões antigas (trocados sozinhos)


def carregar_guia() -> dict[str, str]:
    """Os blocos do GUIA_DE_VIRALIZACAO.txt ([ROTEIRO], [TITULO], [CAPA], [DESCRICAO]); sem o arquivo, o padrão."""
    texto = GUIA_PADRAO
    try:
        if ARQ_GUIA.exists():
            texto = ler_texto(ARQ_GUIA)
    except OSError:
        pass
    blocos: dict[str, list[str]] = {}
    atual = ""
    for li in normalizar_linhas(texto).split("\n"):
        if li.strip().startswith("//"):
            continue
        m = re.match(r"^\s*\[([A-ZÇÃÕÁÉÍÓÚ_ ]+)\]\s*$", li)
        if m:
            atual = sem_acento(m.group(1)).strip().upper()
            blocos[atual] = []
            continue
        if atual:
            blocos[atual].append(li.rstrip())
    return {k: "\n".join(v).strip() for k, v in blocos.items()}


def trocas_guia() -> dict[str, str]:
    g = carregar_guia()
    import fabrica_direto as FD
    if FD.ligado():                              # 3.4.2: sem gancho (só as linhas iguais às do guia padrão mudam)
        g = {k: FD.guia_direto(v) for k, v in g.items()}
    return {"[GUIA_ROTEIRO]": g.get("ROTEIRO", ""), "[GUIA_TITULO]": g.get("TITULO", ""),
            "[GUIA_CAPA]": g.get("CAPA", ""), "[GUIA_DESCRICAO]": g.get("DESCRICAO", "")}


REGRAS_33 = """
REGRAS DA 3.3 (a Fábrica acrescentou este bloco; vale mais do que o que estiver escrito acima)
GUIA:
[GUIA_ROTEIRO]
- As duas primeiras palavras faladas levam o assunto e o impacto. Nada de "Você sabia", "Olha", "Hoje" ou "Então".
- Números por extenso na fala ("dois mil", "três vezes", "um sexto"); algarismos só nas linhas de tela.
- Nunca escreva ações na fala (nada entre parênteses nem "ele aponta").
- Todo termo difícil é explicado na mesma fala, em até dez palavras, com uma comparação do dia a dia.
- Cada fala traz um fato concreto novo; nada de frases de enchimento.
- Nenhum pedido no roteiro (seguir, curtir, comentar): a Fábrica põe no fim o pedido para comentar a PALAVRA.
- TITULO: até 50 caracteres, sem # e sem "Você sabia", com UMA palavra-chave em MAIÚSCULAS.
- Depois do TITULO, escreva a linha "PALAVRA: " com uma palavra curta da história, em MAIÚSCULAS.
- No POST, o GANCHO nunca começa com "Você sabia"; acrescente "BUSCA:" (como as pessoas pesquisam o assunto)
  e "TITULOS:" (3 opções de título separadas por " | ").
"""


def _migrar_prompts_33() -> bool:
    """Os pedidos das IAs ganham as regras da 3.3 (o padrão é trocado; o editado ganha só o bloco novo, com .bak33)."""
    mudou = False
    for arq, padrao, antigos in ((BASE / "PROMPT_PARA_IA.txt", PROMPT_PADRAO, PROMPTS_ANTIGOS),
                                 (BASE / "PROMPT_E_SE.txt", PROMPT_E_SE, PROMPTS_E_SE_ANTIGOS)):
        if not arq.exists():
            continue
        try:
            texto = ler_texto(arq)
        except OSError:
            continue
        if "[GUIA_ROTEIRO]" in texto or "REGRAS DA 3.3" in texto:
            continue
        backup_33(arq)
        if _impressao_digital(texto) in antigos:
            arq.write_text(padrao, encoding="utf-8")
        else:
            arq.write_text(texto.rstrip() + "\n" + REGRAS_33, encoding="utf-8")
        mudou = True
    return mudou


def _migrar_guia_33() -> bool:
    """Cria o GUIA_DE_VIRALIZACAO.txt (ou atualiza o padrão antigo, se você não mexeu nele)."""
    if not ARQ_GUIA.exists():
        ARQ_GUIA.write_text(GUIA_PADRAO, encoding="utf-8")
        return True
    try:
        if _impressao_digital(ler_texto(ARQ_GUIA)) in GUIAS_ANTIGOS:
            ARQ_GUIA.write_text(GUIA_PADRAO, encoding="utf-8")
            return True
    except OSError:
        pass
    return False


def _direto(cfg: "Cfg | None" = None) -> bool:
    import fabrica_direto as FD
    return FD.ligado(cfg)


def regra_final(cfg: "Cfg | None" = None, e_se: bool = False, modo: str = "") -> str:
    cfg = cfg or carregar_cfg()
    import fabrica_direto as FD
    if FD.explicando(cfg, modo):     # 3.6: sem gancho no começo, a última fala recapitula com o tema do vídeo
        return ("a RECAPITULAÇÃO: começa com \"Então\" e diz o tema do vídeo com todas as letras (a pergunta ou o "
                "assunto do título) junto com a resposta numa frase curta e clara, para quem assistiu sair sabendo "
                "(ex.: \"Então, por que a vista escurece quando você levanta rápido? Porque o sangue desce para as "
                "pernas e falta um pouquinho no cérebro.\"). Não termine com pergunta, \"segue\", \"curte\" nem "
                "\"tchau\".")
    if e_se:                   # 3.0: o vídeo do E se...? termina com a resposta clara (o pedido de seguir vem depois)
        return ("a resposta final da pergunta do vídeo, numa frase curta e clara, para quem assistiu sair sabendo a "
                "resposta (ex.: \"Resumindo: sem girar, um lado da Terra virava forno e o outro, freezer.\"). "
                "Quando der, a frase leva de volta à primeira (o vídeo recomeça sem a pessoa notar). "
                "Não termine com pergunta, \"segue\", \"curte\" nem \"tchau\".")
    if cfg.b("retencao", "final_em_loop", True):
        return ("uma frase curta que fecha a história e se encaixa na primeira frase do vídeo, para que, quando "
                "o vídeo recomeçar sozinho, as duas pareçam uma frase só (a pessoa assiste de novo sem perceber). "
                + ("Ex.: começo \"O Mappin, a loja mais famosa de São Paulo, faliu de um dia para o outro.\" + fecho "
                   if _direto(cfg) else "Ex.: gancho \"A loja mais famosa de São Paulo faliu de um dia para o outro.\" + fecho ")
                + "\"E até hoje muita gente não sabe por que...\". Não termine com pergunta, \"segue\" nem \"curte\".")
    return "uma pergunta curta que faça a pessoa comentar."


def trocas_elenco(dupla: tuple) -> dict[str, str]:
    """2.2: os campos do pedido do E se...? que dependem da dupla do vídeo (3.3: ou do trio)."""
    import fabrica_elenco as FE
    dupla = tuple(dupla)
    pers = "\n".join(f"- {q} = {FE.NOME[q]}, o {FE.PARTICULA[q]} ({FE.SINAL[q]}): {FE.PERSONALIDADE[q]}" for q in dupla)
    jeitos = [FE.JEITO[q] for q in dupla]
    jeito = (", ".join(jeitos[:-1]) + " e " + jeitos[-1]) if len(jeitos) > 1 else jeitos[0]
    return {"[PERSONAGENS]": pers, "[JEITO]": jeito, "[L1]": dupla[0], "[L2]": dupla[1],
            "[L3]": dupla[2] if len(dupla) > 2 else ""}


TROCAS_TRIO = (                 # 3.3 (item 41): o pedido de um vídeo com os três apresentadores
    ("Neste vídeo a dupla é:", "Neste vídeo o trio é:"),
    ("Neste vídeo o elenco é:", "Neste vídeo o elenco (o trio) é:"),
    ("apresentado por dois personagens", "apresentado por três personagens"),
    ("SÓ OS DOIS FALAM", "SÓ OS TRÊS FALAM"),
    ('TODA fala começa com "[L1]:" ou "[L2]:".', 'TODA fala começa com "[L1]:", "[L2]:" ou "[L3]:" (os três falam, '
                                                 'revezando).'),
    ("BONECOS: [L1] [L2]\n", "BONECOS: [L1] [L2] [L3]\nELENCO: trio\n"),
    ("Os dois veem a mesma coisa", "Os três veem a mesma coisa"),
    ("> lab: [L1] expressão, [L2] expressão", "> lab: [L1] expressão, [L2] expressão, [L3] expressão"),
    ("os dois conversando no laboratório", "os três conversando no laboratório"),
    ("use [L1] e [L2])", "use [L1], [L2] e [L3])"),
)
BLOCO_MOMENTO = ("\n\nASSUNTO DO MOMENTO (opcional): {momento}\n"
                 "Se couber naturalmente, use esse assunto num detalhe da cena do gancho (como \"ir de chinelo ao "
                 "shopping comprar o {momento}\"), sem mudar o tema do vídeo e sem inventar nenhum fato sobre ele. "
                 "Escreva no topo do roteiro a linha \"MOMENTO: {momento}\".\n")


def montar_prompt_ia(tema: str, cfg: "Cfg | None" = None, modo: str = "", dupla: tuple | None = None,
                     formato: str = "", momento: str = "") -> str:
    """O pedido para a IA escrever um roteiro. 3.3: formato = o formato do Minuto Periódico (ciencia, construir,
    quem_ganha, sobrevivencia ou e_se: cada um tem o seu PROMPT_*.txt); dupla com três letras = o trio (item 41);
    momento = o assunto do momento (item 44, opcional), que a IA pode usar no gancho."""
    cfg = cfg or carregar_cfg()
    import fabrica_formatos as FFMT
    e_se = tem_elenco(modo)                     # 3.3: o E se e os formatos novos (Ciência...) usam o elenco
    fmt = FFMT.formato_valido(formato, modo) if e_se else ""
    if e_historia(modo):                        # 3.3 (item 42): as Histórias têm o pedido delas
        import fabrica_historias as FH
        arq = BASE / "PROMPT_HISTORIA.txt"
        texto = FH.texto_prompt(BASE)
    elif fmt and fmt != "e_se":
        arq = FFMT.arquivo_prompt(fmt)
        texto = FFMT.texto_prompt(fmt)
    else:
        arq = BASE / ("PROMPT_E_SE.txt" if e_se else "PROMPT_PARA_IA.txt")
        texto = ler_texto(arq) if arq.exists() else (PROMPT_E_SE if e_se else PROMPT_PADRAO)
    if "=====" in texto:                       # tira as instruções do topo do arquivo
        texto = texto.split("=====", 1)[1].lstrip("=").lstrip("\r\n")
    elenco = tuple(dupla or proxima_dupla(cfg)) if e_se else ()
    if len(elenco) >= 3:                        # 3.3 (item 41): os três falam
        for velho, novo in TROCAS_TRIO:
            texto = texto.replace(velho, novo)
        texto = texto.rstrip() + FFMT.regras_trio(fmt) + "\n"
    nome, t = tamanho_roteiro(cfg)
    regra = {"curto": "Seja direto: cada frase precisa prender. Vídeos curtos são os que mais viralizam.",
             "medio": "Ritmo rápido: nada de enrolação.",
             "longo": "Passar de 1 minuto é obrigatório (o TikTok só conta visualizações qualificadas e só paga "
                      "vídeos com 1 minuto ou mais)."}[nome]
    trocas = {"[TEMA]": tema.strip() or "[TEMA]", "[PALAVRAS]": "{} a {}".format(*t["palavras"]),
              "[SEGUNDOS]": "{} a {}".format(*t["segundos"]), "[CENAS]": "{} a {}".format(*t["cenas"]),
              "[REGRA_TAMANHO]": regra, "[REGRA_FINAL]": regra_final(cfg, e_se, modo)}
    trocas.update(trocas_guia())                 # 3.3: o guia de viralização (GUIA_DE_VIRALIZACAO.txt)
    momento = re.sub(r"\s+", " ", str(momento or "")).strip()[:60]
    trocas["[MOMENTO]"] = BLOCO_MOMENTO.format(momento=momento).strip() if momento else ""
    if e_se:
        trocas.update(trocas_elenco(elenco))
        import fabrica_programa as FP
        trocas["[PROGRAMA]"] = FP.nome_programa(cfg)
    if e_historia(modo):
        import fabrica_historias as FH
        trocas["[BIBLIOTECA]"] = FH.lista_biblioteca()
    tinha_momento = "[MOMENTO]" in texto
    for k, v in trocas.items():
        texto = texto.replace(k, v)
    if momento and not tinha_momento:            # 3.3 (item 44): o assunto do momento vai no fim do pedido
        texto = texto.rstrip() + BLOCO_MOMENTO.format(momento=momento)
    if (not e_se and cfg.b("retencao", "final_em_loop", True)
            and "[REGRA_FINAL]" not in (ler_texto(arq) if arq.exists() else "[REGRA_FINAL]")):
        # pedido antigo editado pela pessoa (sem o [REGRA_FINAL]): a regra nova do fecho vai no fim
        texto += "\nATENÇÃO (vale mais do que o que estiver escrito acima sobre o fecho): a última cena deve ser " + \
            regra_final(cfg, modo=modo) + "\n"
    import fabrica_direto as FD
    if FD.ligado(cfg):                          # 3.4.2: sem gancho — o título e a 1ª fala diretos
        texto = FD.pedido_direto(texto).rstrip() + "\n" + FD.regras(modo, cfg)   # 3.6: ou já começa explicando
    elif cfg.b("roteiro", "regras_gancho", True):  # 3.4 (item 14): o gancho decide se a pessoa fica (reel do Filipe)
        texto = texto.rstrip() + "\n" + REGRAS_GANCHO_34
    import fabrica_simples as FS                # 3.6: explicações com palavras do dia a dia
    texto = texto.rstrip() + "\n" + FS.regras(cfg, modo) if FS.regras(cfg, modo) else texto
    if e_se or e_historia(modo):                # 3.5: cenas com mais coisas desenhadas (a lista dos desenhos prontos)
        import fabrica_desenhos as FDES
        if e_historia(modo):
            texto = FDES.pedido_historias(texto)
        texto = texto.rstrip() + "\n" + FDES.regras_imagens("historias" if e_historia(modo) else modo)
    if e_historia(modo):                        # 3.9: o tom de ficção (fantasia) e as cenas que se mexem
        import fabrica_fantasia as FFA
        texto = FFA.cabecalho(cfg) + texto.rstrip() + "\n" + FFA.regras(cfg)   # 3.9.1: o aviso também no começo
    return normalizar_linhas(texto).strip() + "\n"


REGRAS_GANCHO_34 = """
REGRAS DO GANCHO (3.4 — a Fábrica acrescentou; valem mais do que o que estiver escrito acima sobre o começo)
- A 1ª fala É o gancho e começa no 1º segundo: sem "Olá", sem vinheta, sem "neste vídeo", sem "Você sabia".
- Em até 12 palavras: o ASSUNTO concreto (objeto, lugar, pessoa ou número) + uma PROMESSA ou um choque.
- As 2 primeiras palavras já mostram o assunto (quem lê só elas entende do que é o vídeo).
- Abra uma lacuna que só fecha no fim: pergunta, contradição ("parece X, mas é Y") ou número que surpreende.
- Prefira o específico ao geral ("8 minutos" e não "pouco tempo"; "Mappin" e não "uma loja antiga").
- Verbo no presente e frase de quem conta um segredo, não de quem dá aula.
- A 2ª fala já entrega a primeira prova (um fato concreto); nada de contexto antes da prova.
- Estrutura: GANCHO (1ª fala) → PASSOS (cada fala, um fato novo) → PROVA (o fato mais forte) → revelação que paga
  a promessa do gancho → o fim emenda no começo.
"""


def _cauda(cfg: Cfg) -> float:
    import fabrica_retencao
    return fabrica_retencao.cauda_final(cfg)


def estimar_roteiro(texto: str, cfg: Cfg | None = None) -> dict:
    """Conta palavras e cenas de um roteiro e estima quanto tempo a narração vai durar (sem gerar áudio)."""
    cfg = cfg or carregar_cfg()
    palavras = cenas = 0
    tipos: set[str] = set()
    cab = True
    for li in normalizar_linhas(texto).split("\n"):
        s = li.strip()
        if not s or s.startswith("//"):
            continue
        m = RE_CAB.match(s)
        chave = sem_acento(m.group(1)).lower() if m else ""
        if m and chave in ("post", "descricao"):
            break
        if s.startswith(">"):
            cenas += 1
            cab = False
            tipos.add(interpretar_midia(s[1:])[0] or "auto")
            continue
        if s.startswith("@"):
            continue
        if cab and m and chave in CHAVES_CAB:
            continue
        palavras += sum(1 for w in tokens(s) if limpar_palavra(w))
    if palavras:                                        # 2.3: a apresentação que a Fábrica põe depois do gancho
        import fabrica_programa as FP
        p_ap, c_ap = FP.palavras_extras(texto, cfg)
        palavras, cenas = palavras + p_ap, cenas + c_ap
    pct = int(re.sub(r"[^\d-]", "", norm_pct(cfg.s("narracao", "velocidade", "+0%"))) or 0)
    por_seg = 2.6 * (1 + pct / 100)                     # ritmo médio das vozes neurais em português
    seg = (palavras / por_seg + max(cenas, 1) * max(0.0, cfg.f("narracao", "pausa_entre_cenas", 0.2))
           + _cauda(cfg)) if palavras else 0.0
    return {"palavras": palavras, "cenas": cenas, "segundos": seg, "tipos": sorted(tipos)}


def extrair_roteiro_ia(resposta: str) -> str:
    """Limpa a resposta colada de uma IA: tira conversa antes do TITULO, crases de código e negrito."""
    txt = resposta.replace("\r\n", "\n").replace("\r", "\n")
    for bloco in re.findall(r"```[^\n]*\n(.*?)```", txt, re.S):     # veio dentro de um bloco de código?
        if re.search(r"t[ií]tulo\s*[*_]*\s*:", bloco, re.I):
            txt = bloco
            break
    linhas = txt.split("\n")
    ini = next((i for i, li in enumerate(linhas)
                if re.match(r"^\s*[*#_ ]*t[ií]tulo\s*[*_]*\s*:", li, re.I)), None)
    if ini is not None:
        linhas = linhas[ini:]
    limpas = []
    for li in linhas:
        if li.strip().startswith("```"):
            continue
        li = re.sub(r"\*\*(.+?)\*\*", r"\1", li)
        if re.match(r"^\s*#{1,6}\s", li):          # cabeçalho markdown ("## ..."), não hashtag
            li = re.sub(r"^\s*#{1,6}\s+", "", li)
        li = re.sub(r"^\s*[*_]+\s*(t[ií]tulo|post)\s*[*_]*\s*:", r"\1:", li, flags=re.I)
        limpas.append(li.rstrip())
    # depois das hashtags do POST, corta a conversa da IA ("quer que eu faça outro?")
    i_post = next((i for i, li in enumerate(limpas) if re.match(r"^\s*(post|descri[cç][aã]o)\s*:", li, re.I)), None)
    i_tag = max((i for i, li in enumerate(limpas) if re.search(r"(^|\s)#\w", li)
                 or re.match(r"^\s*(gancho|explica[cç][aã]o|pergunta|[aá]rea|assuntos?)\s*:", li, re.I)),
                default=None)
    if i_post is not None and i_tag is not None and i_tag > i_post:
        limpas = limpas[:i_tag + 1]
    while limpas and not limpas[-1].strip():
        limpas.pop()
    return "\n".join(limpas).strip() + "\n"


_FRASES_MODELO = ("gancho forte em uma frase", "gancho forte aqui", "contexto rápido", "aqui a tensão cresce",
                  "a linha com @ aparece digitada", "um número grande subindo na tela", "marcos aparecendo um a um",
                  "vídeo de fundo (termos em inglês", "pega o 2º resultado da mesma busca", "desenho feito por ia",
                  "a revelação final, em fundo escuro", "uma imagem sua: coloque o arquivo",
                  "vazio repete a imagem da cena anterior", "o mapa do brasil dá zoom até o lugar",
                  "uma página de jornal girando", "a resposta curta, com um", "um experimento na bancada que",
                  "um exemplo contado pelo narrador", "o fecho, que volta para a pergunta")


def roteiro_ainda_e_modelo(r: "Roteiro") -> bool:
    """O roteiro ainda tem o texto de instruções do modelo (a pessoa criou e não escreveu)."""
    narr = " ".join(c.texto for c in r.cenas).lower()
    return sum(1 for f in _FRASES_MODELO if f in narr) >= 2


_PALAVRAS_FRACAS = {"o", "a", "os", "as", "um", "uma", "uns", "umas", "de", "da", "do", "das", "dos", "em", "no",
                    "na", "nos", "nas", "que", "e", "é", "ou", "se", "por", "para", "pra", "com", "sem", "mas", "foi",
                    "era", "ser", "ter", "tinha", "ele", "ela", "eles", "elas", "isso", "isto", "esse", "essa",
                    "este", "esta", "seu", "sua", "seus", "suas", "mais", "muito", "muita", "como", "quando", "onde",
                    "porque", "também", "já", "até", "ao", "aos", "à", "às", "pelo", "pela", "não", "sim", "você",
                    "hoje", "aqui", "ali", "lá", "então", "depois", "antes", "ainda", "só", "todo", "toda", "tudo",
                    "naquela", "naquele", "aquela", "aquele", "daquela", "daquele", "nessa", "nesse", "neste",
                    "nesta", "dessa", "desse", "deste", "desta", "algo", "alguém", "alguma", "algum", "teria",
                    "teriam", "seria", "seriam", "foram", "tinham", "estava", "estavam", "havia", "pode", "podia",
                    "vai", "vão", "tem", "têm", "está", "estão", "sobre", "entre", "cada", "outro", "outra",
                    "outros", "outras", "mesmo", "mesma", "quem", "qual", "quais", "você", "vocês", "nós"}


def _escolher_palavra_chave(frase: str) -> int | None:
    """Índice (em tokens) da palavra mais forte da frase: números, nomes próprios e palavras longas,
    com preferência pelo fim da frase (onde a ênfase cai naturalmente)."""
    toks = tokens(frase)
    melhor, idx = 0.0, None
    for i, t in enumerate(toks):
        w = limpar_palavra(t)
        base = sem_acento(w).lower()
        if not w or base in _PALAVRAS_FRACAS or (len(w) < 3 and not w.isdigit()):
            continue
        nota = 1.0 + min(len(w), 10) / 10
        if re.search(r"\d", w):
            nota += 2.0
        elif w[0].isupper() and i > 0:
            nota += 1.4
        nota += 0.6 * i / max(1, len(toks) - 1)
        if nota > melhor:
            melhor, idx = nota, i
    return idx


def revisar_roteiro(texto: str) -> tuple[str, list[str]]:
    """Revisa um roteiro escrito pela IA e corrige o que dá para corrigir sozinho.

    - cada cena com exatamente 1 palavra-chave *entre asteriscos* (marca a mais forte se faltar);
    - "> frase:" igual à narração da cena (senão a tela mostra uma coisa e a voz fala outra);
    - no máximo 1 "escuro" e 2 "ilustracao" (as sobras viram vídeo/foto);
    - termos de busca compridos demais são encurtados.
    Devolve (texto corrigido, lista do que mudou ou merece atenção)."""
    linhas = normalizar_linhas(texto).split("\n")
    avisos: list[str] = []
    # separa em cenas: [índice da linha ">", [índices das linhas de narração]]
    cenas: list[tuple[int, list[int]]] = []
    no_post = False
    for i, li in enumerate(linhas):
        st = li.strip()
        if re.match(r"^(post|descri[cç][aã]o)\s*:", st, re.I):
            no_post = True
        if no_post:
            continue
        if st.startswith(">"):
            cenas.append((i, []))
        elif cenas and st and not st.startswith("//") and not st.startswith("@"):
            cenas[-1][1].append(i)
    n_escuro = n_ilustra = 0
    marcadas = 0
    for k, (i_m, i_txt) in enumerate(cenas, 1):
        midia = linhas[i_m].strip()[1:].strip()
        tipo, termos, _idx = interpretar_midia(midia)
        narr = " ".join(linhas[j].strip() for j in i_txt).strip()
        # --- palavra-chave
        if i_txt:
            spans = re.findall(r"\*[^*\n]+\*", narr)
            if narr.count("*") % 2 or len(spans) > 1:
                for j in i_txt:
                    linhas[j] = linhas[j].replace("*", "")
                if len(spans) > 1:
                    avisos.append(f"cena {k}: tinha {len(spans)} palavras-chave; deixei só a primeira")
                    alvo = spans[0]
                    for j in i_txt:
                        if alvo.strip("*") in linhas[j]:
                            linhas[j] = linhas[j].replace(alvo.strip("*"), alvo, 1)
                            break
                narr = " ".join(linhas[j].strip() for j in i_txt).strip()
            if "*" not in narr and narr:
                j0 = i_txt[0]
                pos = _escolher_palavra_chave(linhas[j0])
                if pos is not None:
                    toks = linhas[j0].split()
                    fim_ = pos
                    if re.search(r"\d", toks[pos]) and pos + 1 < len(toks) and re.match(
                            r"^(mil|milhão|milhões|bilhão|bilhões|trilhão|trilhões|anos|metros|quilômetros)\b",
                            toks[pos + 1].lower()) and not re.search(r"[.,;:!?…]$", toks[pos]):
                        fim_ = pos + 1                    # "*10 mil*" fica junto
                    m1 = re.match(r"^([\"'“‘(«]*)(.*)$", toks[pos])
                    m2 = re.match(r"^(.*?)([.,;:!?…\"'”’)»]*)$", toks[fim_])
                    if m1 and m2 and m1.group(2) and m2.group(1):
                        if fim_ == pos:
                            m = re.match(r"^([\"'“‘(«]*)(.*?)([.,;:!?…\"'”’)»]*)$", toks[pos])
                            toks[pos] = f"{m.group(1)}*{m.group(2)}*{m.group(3)}" if m else toks[pos]
                        else:
                            toks[pos] = f"{m1.group(1)}*{m1.group(2)}"
                            toks[fim_] = f"{m2.group(1)}*{m2.group(2)}"
                        linhas[j0] = " ".join(toks)
                        marcadas += 1
        narr_limpa = re.sub(r"\s+", " ", " ".join(linhas[j].strip() for j in i_txt).replace("*", "")).strip()
        # --- frase animada = narração
        if tipo == "frase" and narr_limpa:
            pal = narr_limpa.split()
            alvo = re.sub(r"[.!?…]+$", "", narr_limpa)
            iguais = {_norm_pal(w) for w in tokens(termos)} - {""} == {_norm_pal(w) for w in tokens(alvo)} - {""}
            if not iguais:
                if len(pal) <= 14:
                    linhas[i_m] = f"> frase: {alvo}"
                    avisos.append(f"cena {k}: a frase da tela agora é igual à narração")
                else:
                    avisos.append(f"cena {k}: a frase da tela é diferente da narração (as duas vão aparecer)")
        # --- limites de escuro e ilustração
        if tipo == "escuro":
            n_escuro += 1
            if n_escuro > 1:
                linhas[i_m] = "> video: dark fog night"
                avisos.append(f"cena {k}: mais de uma tela escura; troquei por um vídeo de névoa")
        elif tipo == "ilustracao":
            n_ilustra += 1
            if n_ilustra > 2:
                linhas[i_m] = "> foto: " + " ".join(termos.split()[:4])
                avisos.append(f"cena {k}: mais de 2 ilustrações de IA; esta virou busca de foto")
        elif tipo in ("video", "foto") and len(termos.split()) > 6:
            linhas[i_m] = f"> {tipo}: " + " ".join(termos.split()[:5])
            avisos.append(f"cena {k}: termo de busca encurtado para 5 palavras")
        if narr_limpa and len(narr_limpa.split()) > 32:
            avisos.append(f"cena {k}: narração longa ({len(narr_limpa.split())} palavras); vale dividir em 2 cenas")
        if k == 1 and narr_limpa and len(narr_limpa.split()) > 16:
            avisos.append("cena 1: o gancho passou de 16 palavras (o ideal é até 12)")
    if marcadas:
        avisos.append(f"{marcadas} cena(s) sem palavra-chave: marquei a mais forte com *asteriscos*")
    narr_toda = " ".join(linhas[j] for _i, js in cenas for j in js).lower()
    for vicio in ("olá pessoal", "neste vídeo", "nesse vídeo", "não esqueça de seguir", "deixe seu like"):
        if vicio in narr_toda:
            avisos.append(f"a narração tem \"{vicio}\" (corte isso: vídeos curtos começam direto no fato)")
    if not any(re.match(r"^\s*t[ií]tulo\s*:", li, re.I) for li in linhas):
        avisos.append("faltou a linha TITULO:")
    return "\n".join(linhas), avisos


def caminho_livre(base_nome: str) -> Path:
    nome = slug(base_nome) or "roteiro"
    p = P_ROTEIROS / f"{nome}.txt"
    n = 2
    while p.exists():
        p = P_ROTEIROS / f"{nome}_{n}.txt"
        n += 1
    return p


def salvar_roteiro_ia(resposta: str, nome: str = "") -> Path:
    texto, _avisos = revisar_roteiro(extrair_roteiro_ia(resposta))
    if not re.search(r"^\s*>", texto, re.M):
        raise ErroUsuario("o texto colado não tem cenas (linhas começando com '>'). Confira a resposta da IA.")
    m = re.search(r"^\s*t[ií]tulo\s*:\s*(.+)$", texto, re.I | re.M)
    destino = caminho_livre(nome or (m.group(1) if m else "roteiro"))
    P_ROTEIROS.mkdir(parents=True, exist_ok=True)
    destino.write_text(texto, encoding="utf-8")
    return destino


MODELO_E_SE = """TITULO: E se...?
MODO: hipoteticos
BONECOS: [L1] [L2]

> lab: [L1] surpreso, [L2] neutro
[L1]: E se *isso* acontecesse amanhã?

> cena: espaço; terra gira; lua some
[L2]: A resposta curta, com um *número* de verdade.

> experimento: béquer | azul vira rosa
[L1]: Um experimento na bancada que *mostra* a ideia.

> cena: mar; onda cresce
Um exemplo contado pelo narrador (sem letra no começo).

> lab: [L2] pensativo, [L1] feliz
[L2]: O fecho, que volta para a pergunta do *começo*.

POST:
GANCHO: E se...?
EXPLICACAO: a resposta em 1 ou 2 frases
PERGUNTA: e você, o que faria?
"""


MODELO_HISTORIA = """TITULO: O título da HISTÓRIA
MODO: historias
HISTORIA: inventada
PERSONAGENS: Lucas = menino | Dona Rosa = avó | Caramelo = cachorro
PICO: 4
PALAVRA: SAUDADE

> cena: casa; Lucas triste; Caramelo deita
A primeira frase: quem é o personagem e o que ele quer (ou o problema dele).

> cena: rua; Lucas anda; Caramelo anda
O primeiro obstáculo.

> cena: rua de noite; Lucas assustado
O obstáculo maior.

> close: Lucas chorando
O momento mais forte (a câmera fica lenta aqui).

> pausa: 1.5

> cena: casa; Lucas feliz; Dona Rosa emocionada; Caramelo abana
A virada e o fim. Uma última frase curta que fica na cabeça.
"""


def novo_roteiro(nome: str, modo: str = "") -> Path:
    destino = caminho_livre(nome)
    modelo = P_ROTEIROS / "_modelo_roteiro.txt"
    if e_historia(modo):                              # 3.3 (item 42): o modelo das Histórias
        destino.write_text(MODELO_HISTORIA, encoding="utf-8")
        return destino
    if tem_elenco(modo):                               # 3.3: o E se e a Ciência (o mesmo modelo, com o MODO certo)
        l1, l2 = proxima_dupla()                      # 2.2: o modelo já vem com a próxima dupla do rodízio
        texto = MODELO_E_SE.replace("[L1]", l1).replace("[L2]", l2)
        texto = texto.replace("MODO: hipoteticos", f"MODO: {modo_valido(modo)}")
        if modo_valido(modo) == "ciencia":
            texto = texto.replace("TITULO: E se...?", "TITULO: Por que...?").replace("GANCHO: E se...?",
                                                                                 "GANCHO: Por que...?")
        texto = re.sub(r"^TITULO:.*$", f"TITULO: {nome.strip().capitalize()}", texto, count=1, flags=re.M)
        destino.write_text(texto.strip() + "\n", encoding="utf-8")
        return destino
    if modelo.exists():
        texto = "\n".join(li for li in ler_texto(modelo).splitlines() if not li.startswith("// MODELO")
                          and not li.startswith("// Arquivos que começam"))
    else:
        texto = "TITULO: \n\n> video: dark forest fog\nGancho forte aqui.\n\nPOST:\nPergunta para os comentários 👇\n#curiosidades\n"
    texto = re.sub(r"^TITULO:.*$", f"TITULO: {nome.strip().capitalize()}", texto, count=1, flags=re.M)
    destino.write_text(texto.strip() + "\n", encoding="utf-8")
    return destino


def excluir_roteiro(p: Path) -> Path:
    """Não apaga de verdade: move para _cache/lixeira (dá para recuperar)."""
    lixeira = P_CACHE / "lixeira"
    lixeira.mkdir(parents=True, exist_ok=True)
    destino = lixeira / f"{time.strftime('%Y%m%d_%H%M%S')}_{p.name}"
    shutil.move(str(p), str(destino))
    return destino


def _arq_postados() -> Path:
    return P_PRONTOS / "_postados.json"


def ler_postados() -> dict:
    try:
        return json.loads(_arq_postados().read_text(encoding="utf-8"))
    except Exception:
        return {}


REDES_POST = ("tiktok", "instagram", "youtube")
NOMES_REDES = {"tiktok": "TikTok", "instagram": "Instagram", "youtube": "YouTube"}


def redes_postadas(valor: object) -> dict[str, str]:
    """{rede: "AAAA-MM-DD HH:MM"} de uma marcação. A marcação antiga (só a data) vale para todas as redes."""
    if isinstance(valor, str) and valor:
        return {r: valor for r in REDES_POST}
    if isinstance(valor, dict):
        return {r: str(v) for r, v in valor.items() if r in REDES_POST and v}
    return {}


def redes_ativas(canal: str | None = None) -> tuple[str, ...]:
    """As redes em que você posta: as que aparecem no Cronograma (sem cronograma, todas).
    3.3: com `canal`, as da grade daquele canal."""
    try:
        import fabrica_cronograma
        return fabrica_cronograma.redes_usadas(canal=canal) or REDES_POST
    except Exception:  # noqa: BLE001
        return REDES_POST


def esta_postado(nome_video: str, postados: dict | None = None) -> bool:
    """Postado em todas as redes que você usa (as da grade do canal do vídeo, no Cronograma)."""
    postados = ler_postados() if postados is None else postados
    feitas = redes_postadas(postados.get(nome_video))
    if not feitas:
        return False
    try:
        canal = canal_do_modo(modo_do_pronto(Path(nome_video).stem) or MODO_PADRAO)
    except Exception:  # noqa: BLE001
        canal = None
    return all(r in feitas for r in redes_ativas(canal))


def marcar_postado(nome_video: str, postado: bool, redes: list[str] | tuple[str, ...] | None = None,
                   quando: str = "") -> None:
    """Marca (ou desmarca) um vídeo como postado. Sem `redes` = em todas."""
    dados = ler_postados()
    atual = redes_postadas(dados.get(nome_video))
    alvo = [r for r in (redes or REDES_POST) if r in REDES_POST]
    if postado:
        agora = quando or time.strftime("%Y-%m-%d %H:%M")
        for r in alvo:
            atual[r] = atual.get(r) or agora
    else:
        for r in alvo:
            atual.pop(r, None)
    if atual:
        dados[nome_video] = atual
    else:
        dados.pop(nome_video, None)
    P_PRONTOS.mkdir(parents=True, exist_ok=True)
    tmp = _arq_postados().with_suffix(".tmp")
    tmp.write_text(json.dumps(dados, ensure_ascii=False, indent=1), encoding="utf-8")
    _substituir(tmp, _arq_postados())


def vozes_edge() -> list[dict]:
    import edge_tts
    todas = asyncio.run(edge_tts.list_voices())
    sel = [v for v in todas if v.get("Locale", "").startswith("pt-BR")]
    sel += [v for v in todas if v.get("Locale", "").startswith("pt-PT")]
    sel += [v for v in todas if "Multilingual" in v.get("ShortName", "") and v.get("Locale", "").startswith("en-US")][:6]
    gen = {"Male": "masculina", "Female": "feminina"}
    lista = [{"nome": v["ShortName"], "genero": gen.get(v.get("Gender", ""), ""), "local": v.get("Locale", "")}
             for v in sel if v.get("ShortName")]
    if lista:
        try:
            _gravar_json_cache("vozes_edge.json", {"vozes": lista, "quando": time.time()})
        except OSError:
            pass
    return lista


def amostra_voz(voz: str, vel: str, tom: str, frase: str) -> Path:
    P_AMOSTRAS.mkdir(parents=True, exist_ok=True)
    vel, tom = norm_pct(vel), norm_hz(tom)
    destino = P_AMOSTRAS / f"{voz}_{sha(vel + tom + frase)}.mp3"
    if not destino.exists():
        tts_edge(_texto_tts(frase), voz, vel, tom, destino)
    return destino


def amostra_elevenlabs(frase: str, cfg: Cfg) -> Path:
    P_AMOSTRAS.mkdir(parents=True, exist_ok=True)
    voz = cfg.s("narracao", "elevenlabs_voz_id")
    destino = P_AMOSTRAS / f"elevenlabs_{sha(voz + frase)}.mp3"
    if not destino.exists():
        tts_elevenlabs(_texto_tts(frase), cfg, voz, destino)
    return destino


def instalar_ffmpeg() -> bool:
    """Instala o FFmpeg pelo winget (sem perguntar nada — a interface já perguntou)."""
    global FFMPEG, FFPROBE
    if not (IS_WIN and shutil.which("winget")):
        raise ErroUsuario("o winget não está disponível. Baixe o FFmpeg em https://www.gyan.dev/ffmpeg/builds/ "
                          "e extraia dentro da pasta 'ffmpeg' ao lado do programa.")
    r = subprocess.run(["winget", "install", "-e", "--id", "Gyan.FFmpeg",
                        "--accept-source-agreements", "--accept-package-agreements"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", **SP)
    for li in (r.stdout or "").splitlines()[-6:]:
        if li.strip() and not set(li.strip()) <= set("-\\|/█▒ "):
            msg(li.strip(), "fraco")
    achado = achar_ffmpeg()
    if achado:
        FFMPEG, FFPROBE = achado
        return True
    return False


def usar_ffmpeg_encontrado() -> bool:
    global FFMPEG, FFPROBE
    achado = achar_ffmpeg()
    if achado:
        FFMPEG, FFPROBE = achado
        return True
    return False


def criar_icone() -> Path:
    destino = P_CACHE / "icone.ico"
    if destino.exists():
        return destino
    from PIL import Image, ImageDraw
    T = 256
    im = Image.new("RGBA", (T, T), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([8, 8, T - 8, T - 8], radius=56, fill=(20, 20, 24, 255), outline=(229, 56, 59, 255), width=10)
    for y in (40, 96, 152, 208):                                   # furos de filme
        d.rounded_rectangle([26, y - 9, 46, y + 9], radius=4, fill=(229, 56, 59, 255))
        d.rounded_rectangle([T - 46, y - 9, T - 26, y + 9], radius=4, fill=(229, 56, 59, 255))
    d.polygon([(96, 74), (96, 182), (188, 128)], fill=(255, 214, 10, 255))     # play
    P_CACHE.mkdir(parents=True, exist_ok=True)
    im.save(destino, sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    return destino


def previa_estilo(op: dict, largura: int = 270):
    """Desenha um quadro de exemplo com as opções de legenda/título/filtro escolhidas (para a tela de Ajustes)."""
    from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps
    esc = 0.5
    LW, LH = int(W * esc), int(H * esc)
    # "foto" de fundo: céu noturno + prédios com janelas acesas
    fundo = Image.new("RGB", (LW, LH))
    d = ImageDraw.Draw(fundo)
    for y in range(LH):
        t = y / LH
        d.line([(0, y), (LW, y)], fill=(int(28 + 40 * t), int(36 + 34 * t), int(64 + 20 * t)))
    import random as _r
    rnd = _r.Random(7)
    x = 0
    while x < LW:
        bw = rnd.randint(50, 110)
        bh = rnd.randint(int(LH * 0.25), int(LH * 0.62))
        d.rectangle([x, LH - bh, x + bw, LH], fill=(14, 14, 20))
        for wy in range(LH - bh + 12, LH - 10, 22):
            for wx in range(x + 8, x + bw - 8, 16):
                if rnd.random() < 0.28:
                    d.rectangle([wx, wy, wx + 6, wy + 9], fill=(230, 190, 110))
        x += bw + rnd.randint(2, 10)
    if op.get("filtro_escuro", True):
        fundo = ImageEnhance.Brightness(ImageEnhance.Color(fundo).enhance(0.72)).enhance(0.86)
    if op.get("vinheta", True):
        vin = ImageOps.invert(Image.radial_gradient("L").resize((LW, LH))).filter(ImageFilter.GaussianBlur(30))
        fundo = Image.composite(fundo, Image.new("RGB", (LW, LH)), vin.point(lambda v: min(255, int(v * 1.7))))
    g = int(op.get("grao", 7) or 0)
    if g > 0:
        ruido = Image.effect_noise((LW, LH), 64).convert("RGB")
        fundo = Image.blend(fundo, ruido, min(0.35, g / 90))
    d = ImageDraw.Draw(fundo)
    fonte_p = op.get("fonte")

    def fnt(tam: int):
        try:
            return ImageFont.truetype(str(fonte_p), tam) if fonte_p else ImageFont.load_default(tam)
        except Exception:
            return ImageFont.load_default()

    # título
    if op.get("titulo", True):
        ft = fnt(max(10, int(int(op.get("tamanho_titulo", 62)) * esc)))
        linhas = _quebrar(d, "O DIA EM QUE O MAPPIN ACABOU", ft, LW - 90)
        alt = int(ft.size * 1.2) if hasattr(ft, "size") else 34
        y0 = int(230 * esc)
        larg = max(int(d.textlength(li, font=ft)) for li in linhas)
        d.rectangle([LW // 2 - larg // 2 - 9, y0 - 5, LW // 2 + larg // 2 + 9, y0 + alt * len(linhas) + 3],
                    fill=(150, 0, 0))
        for i, li in enumerate(linhas):
            d.text((LW // 2, y0 + i * alt), li, font=ft, fill=(255, 255, 255), anchor="ma")
    # legenda: "FECHOU EM 1999" — a 1ª palavra está sendo falada e o número tem ênfase (mesma conta do .ass)
    n = max(1, min(4, int(op.get("palavras_por_legenda", 3))))
    palavras = ["FECHOU", "EM", "1999", "SEM"][:n]
    if not op.get("maiusculas", True):
        palavras = [w.lower() for w in palavras]
    estilo = sem_acento(str(op.get("estilo_legenda", "caixa"))).lower()
    ativa = 0
    if estilo == "surgindo" and n > 1:
        palavras = palavras[:n - 1]
        ativa = len(palavras) - 1
    fonte_path = Path(fonte_p) if fonte_p else None
    tam = round(int(op.get("tamanho_legenda", 84)) * fator_tamanho_fonte(fonte_path))
    med = _Medidor(fonte_path, tam)
    contorno = max(4, tam // 11)
    folga = med.largura(" ") + contorno * 1.3
    bloco = [(0.0, 0.0, w, bool(re.search(r"\d", w)), False) for w in palavras]
    cresce = {"destaque": 0.16, "surgindo": 0.14}.get(estilo, 0.0)
    centros, k = _layout(bloco, med, folga, W - 150, cresce)
    y = H * max(5, min(95, int(op.get("posicao_legenda", 60)))) / 100
    cor = cor_rgb(str(op.get("cor_destaque", "amarelo")))
    cor_e = cor_rgb(str(op.get("cor_enfase", "amarelo")))
    escuro = (20, 20, 20) if _luminancia(cor) > 140 else (255, 255, 255)
    camada = Image.new("RGBA", (LW, LH), (0, 0, 0, 0))
    dc = ImageDraw.Draw(camada)
    for i, (_a, _b, w, enf, _f) in enumerate(bloco):
        escala = k * (1.12 if (estilo == "destaque" and i == ativa) else 1.0)
        f = fnt(max(8, int(round(med.em * escala * esc))))
        cx, cy = centros[i] * esc, y * esc
        cor_txt = cor_e if enf else (255, 255, 255)
        borda = max(1, int(contorno * esc))
        if estilo == "caixa" and i == ativa:
            bw = (med.largura(w) * k + tam * 0.36) * esc
            bh = (med.caps * k + tam * 0.40) * esc
            yb = cy + med.centro_caps * k * esc
            dc.rounded_rectangle([cx - bw / 2, yb - bh / 2, cx + bw / 2, yb + bh / 2], radius=bh * 0.26, fill=cor + (255,))
            dc.text((cx, cy), w, font=f, fill=escuro + (255,), anchor="mm")
            continue
        if estilo in ("destaque", "surgindo") and i == ativa:
            cor_txt = cor
        dc.text((cx + 2, cy + 2), w, font=f, fill=(0, 0, 0, 110), anchor="mm", stroke_width=borda,
                stroke_fill=(0, 0, 0, 110))
        dc.text((cx, cy), w, font=f, fill=cor_txt + (255,), anchor="mm", stroke_width=borda, stroke_fill=(0, 0, 0, 255))
    fundo = fundo.convert("RGBA")
    fundo.alpha_composite(camada)
    fundo = fundo.convert("RGB")
    d = ImageDraw.Draw(fundo)
    if op.get("barra_progresso", True):
        d.rectangle([0, 0, LW, 4], fill=(0, 0, 0))
        d.rectangle([0, 0, int(LW * 0.62), 4], fill=ACENTO)
    altura = int(largura * H / W)
    return fundo.resize((largura, altura), Image.LANCZOS)


# ======================================================================
#  Fila, menu e utilidades do usuário
# ======================================================================
def todos_roteiros() -> list[Path]:
    if not P_ROTEIROS.exists():
        return []
    return sorted(p for p in P_ROTEIROS.glob("*.txt") if not p.name.startswith("_"))


def pendentes() -> list[Path]:
    out = []
    for p in todos_roteiros():
        v = arquivo_pronto(p.stem, ".mp4")
        mt = p.stat().st_mtime
        for ext in EXT_AUD:
            a = p.with_suffix(ext)
            if a.exists():
                mt = max(mt, a.stat().st_mtime)
        if not v.exists() or v.stat().st_mtime < mt:
            out.append(p)
    return out


def processar(lista: list[Path]) -> None:
    if not lista:
        msg("\nNada para gerar. Coloque roteiros .txt na pasta 'roteiros'.", "aviso")
        return
    cfg = carregar_cfg()
    if not cfg.s("imagens", "pixabay_chave") and not cfg.s("imagens", "pexels_chave"):
        msg("ℹ Sem chave de banco de vídeos: usando só FOTOS (Openverse + Wikimedia). Para ter VÍDEOS de fundo,\n"
            "  cadastre a chave grátis do Pixabay no config.ini (pixabay_chave). Veja o LEIA-ME.", "fraco")
    ok, falhas = [], []
    for p in lista:
        try:
            ok.append(produzir(p, cfg))
        except (ErroUsuario, ErroFFmpeg) as e:
            falhas.append(p.name)
            registrar_falha(p.name, e)
            msg(f"   ✖ {p.name}: {e}", "erro")
        except KeyboardInterrupt:
            msg("\nInterrompido.", "aviso")
            break
        except Exception as e:  # noqa: BLE001
            falhas.append(p.name)
            with open(P_CACHE / "erros.log", "a", encoding="utf-8") as f:
                f.write(f"\n==== {time.strftime('%Y-%m-%d %H:%M:%S')} {p.name}\n{traceback.format_exc()}")
            msg(f"   ✖ {p.name}: erro inesperado ({e}). Detalhes em _cache/erros.log", "erro")
    painel = gerar_painel()
    msg(f"\n{'=' * 58}\n  {len(ok)} vídeo(s) pronto(s)" + (f", {len(falhas)} com erro" if falhas else "")
        + f"\n  Painel para postar: {painel}\n{'=' * 58}", "ok" if not falhas else "aviso")


def abrir(p: Path) -> None:
    try:
        if IS_WIN:
            os.startfile(str(p))  # type: ignore[attr-defined]
        elif sys.platform == "darwin":
            subprocess.Popen(["open", str(p)])
        else:
            subprocess.Popen(["xdg-open", str(p)])
    except Exception:
        msg(f"Abra manualmente: {p}", "info")


def amostras_de_voz() -> None:
    import edge_tts
    msg("\nBaixando a lista de vozes...", "info")
    vozes = asyncio.run(edge_tts.list_voices())
    sel = [v for v in vozes if v.get("Locale", "").startswith("pt-BR")]
    sel += [v for v in vozes if v.get("Locale", "").startswith("pt-PT")]
    sel += [v for v in vozes if "Multilingual" in v.get("ShortName", "") and v.get("Locale", "").startswith("en-US")][:6]
    P_AMOSTRAS.mkdir(exist_ok=True)
    frase = ("Em mil novecentos e noventa e nove, uma cidade inteira acordou… e ninguém sabia explicar "
             "o que tinha acontecido. Essa é a minha voz.")
    for i, v in enumerate(sel, 1):
        nome = v["ShortName"]
        genero = {"Male": "masculina", "Female": "feminina"}.get(v.get("Gender", ""), "")
        destino = P_AMOSTRAS / f"{nome}.mp3"
        try:
            if not destino.exists():
                tts_edge(frase, nome, "+6%", "-3Hz", destino)
            msg(f"  {i:2d}. {nome:40s} {genero}", "")
        except Exception as e:  # noqa: BLE001
            msg(f"  {i:2d}. {nome}: falhou ({e})", "aviso")
    msg(f"\nOuça os arquivos em: {P_AMOSTRAS}\nPara usar uma, copie o nome para 'voz =' no config.ini "
        "(ou 'VOZ:' no topo de um roteiro).", "ok")
    abrir(P_AMOSTRAS)


def instalar_whisper() -> None:
    msg("\nInstalando o faster-whisper (usado só quando a narração é sua)... pode demorar alguns minutos.", "info")
    if _pip(["faster-whisper"]):
        msg("Pronto! Na primeira vez ele baixa o modelo de reconhecimento (~500 MB).", "ok")
    else:
        msg("Não consegui instalar. Verifique a internet.", "erro")


def escolher_um() -> list[Path]:
    lista = todos_roteiros()
    if not lista:
        return []
    for i, p in enumerate(lista, 1):
        feito = "✔" if arquivo_pronto(p.stem, ".mp4").exists() else " "
        print(f"   {i:2d}. [{feito}] {p.name}")
    op = perguntar("   Número do roteiro: ").strip()
    if op.isdigit() and 1 <= int(op) <= len(lista):
        return [lista[int(op) - 1]]
    return []


def menu() -> None:
    while True:
        cfg = carregar_cfg()
        pend = pendentes()
        print()
        msg("══════════════════════ FÁBRICA DARK ══════════════════════", "neg")
        voz = cfg.s("narracao", "voz") if cfg.s("narracao", "motor", "edge").lower() != "elevenlabs" else "ElevenLabs"
        msg(f"  Roteiros: {len(todos_roteiros())}   |   novos ou alterados: {len(pend)}   |   voz: {voz}", "fraco")
        print("  [1] Gerar vídeos novos/alterados")
        print("  [2] Gerar TODOS de novo")
        print("  [3] Gerar um roteiro específico")
        print("  [4] Ouvir vozes disponíveis (gera amostras)")
        print("  [5] Abrir o painel de vídeos prontos")
        print("  [6] Instalar Whisper (para usar a SUA voz com legenda exata)")
        print("  [7] Atualizar componentes")
        print("  [8] Abrir config.ini")
        print("  [0] Sair")
        op = perguntar("  Escolha: ").strip()
        try:
            if op == "1":
                processar(pend)
            elif op == "2":
                processar(todos_roteiros())
            elif op == "3":
                processar(escolher_um())
            elif op == "4":
                amostras_de_voz()
            elif op == "5":
                abrir(gerar_painel())
            elif op == "6":
                instalar_whisper()
            elif op == "7":
                _pip(["edge-tts", "pillow"])
                msg("Componentes atualizados.", "ok")
            elif op == "8":
                abrir(CONFIG_ARQ)
            elif op in ("0", "s", "sair", ""):
                return
        except ErroUsuario as e:
            msg(f"✖ {e}", "erro")
        except KeyboardInterrupt:
            msg("\nInterrompido.", "aviso")


NOVAS_OPCOES = [   # (seção, opção, linhas inseridas no config.ini de quem tem uma versão antiga)
    # 2.1
    ("bonecos", "etiqueta", ["; escrever a palavra-chave da fala numa etiqueta no quadro animado (sim | nao)",
                             "etiqueta = sim"]),
    ("ilustracao", "aviso_na_tela", ['; escrever "ILUSTRAÇÃO FEITA POR IA" em cima dos desenhos, no vídeo (sim | nao)',
                                     "aviso_na_tela = nao"]),
    ("modos", "musica_fatos", [
        "; música de cada parte: auto (sorteia: Curiosidades usa as da pasta musicas, E se...? as da pasta",
        ";   musicas\\animacao) | nenhuma | o nome do arquivo (ex.: animacao/curiosidade.mp3)",
        "musica_fatos = auto", "musica_hipoteticos = auto"]),
    ("imagens", "pixabay_chave", [
        "; Banco GRÁTIS de vídeos e fotos: Pixabay. Crie uma conta em pixabay.com, abra",
        "; https://pixabay.com/api/docs/ (logado) e copie a sua chave, que aparece no item \"key\".",
        "pixabay_chave ="]),
    ("imagens", "modo_video", [
        "; encaixe dos vídeos deitados (16:9): cobrir (tela cheia, corta as laterais) | desfocar",
        "modo_video = cobrir"]),
    ("imagens", "camera_na_mao", ["; \"câmera na mão\": um balanço leve e contínuo nas fotos", "camera_na_mao = sim"]),
    ("imagens", "trocar_imagem_a_cada", [
        "; cenas compridas trocam de imagem no meio (a cada X segundos). 0 = nunca troca",
        "trocar_imagem_a_cada = 3"]),
    ("imagens", "visual_arquivo", ["; fotos antigas (cenas \"wiki:\") ganham cor de filme velho / arquivo",
                                   "visual_arquivo = sim"]),
    ("estilo", "estilo_legenda", [
        "; estilo da legenda: caixa (palavra falada dentro de uma caixa colorida)",
        ";   destaque (palavra falada colorida) | surgindo (palavras surgem uma a uma) | simples",
        "estilo_legenda = caixa"]),
    ("estilo", "cor_enfase", [
        "; palavras importantes ficam nesta cor: números e palavras *entre asteriscos* ou em MAIÚSCULAS no roteiro",
        "cor_enfase = amarelo", "enfase_numeros = sim"]),
    ("estilo", "barra_progresso", ["; barrinha de progresso no topo do vídeo (ajuda a pessoa a assistir até o fim)",
                                   "barra_progresso = sim"]),
    ("audio", "abaixar_musica", ["; abaixa a música sozinho enquanto a voz fala e sobe nas pausas",
                                 "abaixar_musica = sim"]),
    ("audio", "volume_efeitos_extras", [
        "; volume dos efeitos das animações e letreiros (impacto, glitch, digitação). 0 = desliga",
        "volume_efeitos_extras = 0.45"]),
    ("audio", "impacto_inicio", ["; um \"impacto\" grave logo no começo do vídeo (reforça o gancho)",
                                 "impacto_inicio = sim"]),
    ("video", "pasta_saida", ["; pasta onde ficam os vídeos prontos (vazio = pasta \"prontos\" da Fábrica)",
                              "pasta_saida ="]),
    ("narracao", "favoritas", [
        "; vozes favoritas (marque com a estrela na aba Voz), separadas por vírgula.",
        "; As do ElevenLabs começam com eleven: (ex.: eleven:pNInz6obpgDQGcFmaJgB)",
        "favoritas ="]),
    ("narracao", "voz_aleatoria", [
        "; sim = cada vídeo sai com uma voz sorteada entre as favoritas (passa por todas antes de repetir)",
        "voz_aleatoria = nao"]),
    ("narracao", "cortar_silencios", [
        "; corta o silêncio que sobra no começo e no fim de cada fala (deixa o ritmo mais rápido)",
        "cortar_silencios = sim"]),
    ("imagens", "soco_na_palavra_chave", [
        "; zoom rápido com uma tremidinha na palavra-chave de cada cena (a palavra *entre asteriscos*)",
        "soco_na_palavra_chave = sim"]),
    ("ilustracao", "quando_faltar_foto", [
        "; quando nenhuma foto for encontrada, pede uma ilustração à IA (no máximo 2 por vídeo)",
        "quando_faltar_foto = sim"]),
    ("estilo", "palavra_chave_sozinha", [
        "; a palavra-chave (*entre asteriscos*) aparece sozinha, grande, com uma pancada",
        "palavra_chave_sozinha = sim",
        "; animação das legendas (entrada com pulo, caixa deslizando). nao = legendas paradas",
        "legenda_animada = sim"]),
    ("post", "descricao_com_ia", [
        "; Depois de cada vídeo a Fábrica escreve nome_descricao.txt (TikTok, Instagram e YouTube) no padrão",
        "; do MODELOS_DE_DESCRICAO.txt. sim = a IA escreve quando o roteiro não trouxer GANCHO/EXPLICACAO/PERGUNTA",
        "descricao_com_ia = sim"]),
]
NOVAS_OPCOES += [   # 3.4 (item 11): 3D e 2,5D (a seção [profundidade] inteira entra pelas SECOES_NOVAS)
]
NOVAS_OPCOES += [   # 3.4 (item 14): o reel do Filipe
    ("postagem", "aprovar_antes_de_postar", [
        "; 3.4 (item 14): \"Vídeos de hoje\": cada vídeo só é postado sozinho depois que você aprova (no Cronograma ou no celular)",
        "aprovar_antes_de_postar = sim",
        "; 3.4 (item 14): Instagram — postar como \"reel de teste\" (só para quem NÃO te segue): nao | manual (você decide se vai",
        "; para os seguidores) | automatico (o Instagram mostra para os seguidores se for bem com quem não segue)",
        "instagram_teste = nao"]),
    ("roteiro", "regras_gancho", [
        "; 3.4 (item 14): as regras do gancho (1ª fala em até 12 palavras, assunto nas 2 primeiras, lacuna que fecha no fim)",
        "regras_gancho = sim"]),
]
NOVAS_OPCOES += [   # 3.4.2: título e começo diretos (sem gancho)
    ("roteiro", "direto", [
        "; 3.4.2: título e começo diretos, sem gancho: nada de frase antes dos dois pontos no título (\"Gelo PROIBIDO: e se a",
        "; água nunca congelasse?\" vira \"E se a água nunca congelasse?\"), nenhuma palavra em MAIÚSCULAS (só siglas) e a 1ª fala",
        "; é o próprio título. Ligado, as regras do gancho ficam de fora (sim | nao)",
        "direto = sim"]),
]
NOVAS_OPCOES += [   # 3.9: as histórias de fantasia, sempre em ação
    ("historias", "estilo", ['; 3.9: o tom das histórias que a IA escreve. fantasia = ficção com mundos surreais (portais, reino dos doces, castelo', ';   nas nuvens, planeta alienígena...), mistério e virada no fim; dia_a_dia = histórias do cotidiano, como antes', 'estilo = fantasia']),
    ("historias", "detalhes", ['; 3.9: a câmera chega perto da ação (as mãos pegando ou passando o objeto, os pés correndo, os olhos no susto), quem', ';   chega entra andando, quem sai vai embora andando e cada ação tem o seu efeito (poeira, vapor, suor) (sim | nao)', 'detalhes = sim']),
    ("historias", "iris", ['; 3.9: a íris do desenho animado (o círculo que fecha e abre) quando a história muda de lugar (sim | nao)', 'iris = sim']),
    ("historias", "mapa_lugar", ['; 3.9.1: quando a narração cita um lugar de verdade (cidade, estado, país), o mapa mostra onde ele fica (sim | nao)', 'mapa_lugar = sim']),
]
NOVAS_OPCOES += [   # 3.6: o nome embaixo de cada desenho das cenas
    ("elenco", "nomes_nos_desenhos", ['; 3.6: o nome de cada coisa (a palavra da fala: "gás", "lágrimas") numa plaquinha embaixo do desenho, nas', '; cenas animadas na tela toda (sim | nao)', 'nomes_nos_desenhos = sim']),
]
NOVAS_OPCOES += [   # 3.8: o encaixe das coisas e a transição suave
    ("elenco", "encaixe_logico", ['; 3.8: as coisas se encaixam como na vida: o fogo embaixo da panela, o medidor e o vapor em cima dela, o ovo dentro da', '; tigela, a lanterna na mão da pessoa, a dúvida em cima da cabeça (sim | nao)', 'encaixe_logico = sim']),
    ("elenco", "transicao_suave", ['; 3.8: quando a fala seguinte continua no mesmo lugar, a montagem continua: o que fica desliza para o lugar novo, o', '; que sai vai embora aos poucos e só o que é novo entra (nao = cada fala monta tudo de novo) (sim | nao)', 'transicao_suave = sim']),
]
NOVAS_OPCOES += [   # 3.7: as cenas como animação e o narrador das histórias
    ("elenco", "cenas_animadas", ['; 3.7: as cenas viram animação: cada coisa entra do jeito dela (a pessoa e os bichos andando, o carro chegando, o', '; pássaro voando, o objeto caindo e quicando, a árvore brotando do chão), fica no chão do lugar e se mexe parada', 'cenas_animadas = sim']),
    ("elenco", "acoes_entre_coisas", ['; 3.7: as coisas fazem o que a fala diz umas com as outras: a cebola solta o gás, o gás sobe até o olho, o meteoro', '; bate na Terra, o gelo vira água (nao = só as setas de antes) (sim | nao)', 'acoes_entre_coisas = sim']),
    ("elenco", "pessoas_desenhadas", ['; 3.7: a "pessoa" das cenas (e o médico, a enfermeira, o cachorro, o gato) vira um personagem de verdade, com a cara', '; e a pose da fala (sim | nao)', 'pessoas_desenhadas = sim']),
    ("elenco", "lugar_continuo", ['; 3.7: a cena que não diz o lugar continua no lugar da cena de antes (o fundo liso só quando o vídeo ainda não disse', '; nenhum lugar) (sim | nao)', 'lugar_continuo = sim']),
    ("historias", "voz_narrador", ['; 3.7: a voz do narrador das histórias (vazio = a mesma voz da narração, da aba Voz). Escolha em Ajustes > Histórias.', '; Ex.: pt-BR-AntonioNeural (Microsoft, grátis) ou eleven:ID_DA_VOZ (ElevenLabs)', 'voz_narrador =']),
    ("historias", "tom_narrador", ['; 3.7: o tom da voz do narrador das histórias (ex.: -3Hz = um pouco mais grave; vazio = o tom da narração)', 'tom_narrador =']),
]
NOVAS_OPCOES += [   # 3.6: o começo sem gancho (já explicando) e a linguagem simples
    ("roteiro", "comeco", ['; 3.6: como o vídeo começa. explicando = já começa explicando o tema, sem gancho: quem assiste vai percebendo do', '; que se trata e a última fala recapitula com o tema do vídeo (o título aparece desenhado nessa hora). gancho = a', '; pergunta do título logo na 1ª fala (como na 3.4.2). Não vale para as Histórias (explicando | gancho)', 'comeco = explicando']),
    ("roteiro", "linguagem_simples", ['; 3.6: explicações com palavras simples: a IA troca os termos técnicos por palavras do dia a dia e as falas que', '; ainda ficarem difíceis são reescritas (só elas) antes de gravar (sim | nao)', 'linguagem_simples = sim']),
]
NOVAS_OPCOES += [   # 3.4 (item 10)
    ("narracao", "elevenlabs_chave_2", [
        "; 3.4 (item 10): chaves reserva do ElevenLabs (cole em Conexões). Quando os créditos de uma chave acabam (ou não",
        "; dão para o próximo vídeo), a Fábrica passa sozinha para a próxima; no mês seguinte volta para a primeira",
        "elevenlabs_chave_2 =", "elevenlabs_chave_3 =", "elevenlabs_chave_4 =", "elevenlabs_chave_5 ="]),
]
NOVAS_OPCOES += [   # 3.4 (itens 3, 4 e 8)
    ("post", "capas_extras", [
        "; 3.4 (itens 3, 4 e 8): o que mais sai junto com cada vídeo (tudo desligado = só vídeo, descrição e 1 capa vertical)",
        ";   capas_extras = capa2 e capa3 · thumb_youtube = a capa horizontal do YouTube (os Shorts não usam)",
        ";   creditos = textos\\nome_creditos.txt (os créditos das fotos) · cabecalho_descricao = o título e o modelo no topo",
        "capas_extras = nao", "thumb_youtube = nao", "creditos = nao", "cabecalho_descricao = nao"]),
]
NOVAS_OPCOES += [   # 3.4
    ("video", "uso_do_pc", [
        "; 3.4: quanto do PC a produção usa: leve (o PC fica livre para outras coisas; o vídeo demora mais) |",
        ";   equilibrado (padrão: sobra um pouco do PC) | maximo (o mais rápido; o PC pode ficar lento enquanto gera)",
        "uso_do_pc = equilibrado"]),
]
NOVAS_OPCOES += [   # 3.3 (item 42): as Histórias animadas
    ("modos", "musica_historias", [
        "; 3.3: a música das Histórias animadas (auto = sorteia da pasta musicas\\historias)",
        "musica_historias = auto"]),
    ("postagem", "grade_historias", [
        "; 3.3: em qual grade as Histórias animadas entram: historias (a grade delas; o canal ainda não existe) | umbra |",
        ";   minuto (até você criar o canal das histórias, elas podem ir para o Umbra ou para o Minuto Periódico)",
        "grade_historias = historias"]),
]
NOVAS_OPCOES += [   # 3.3
    ("imagens", "primeira_cheia", [
        "; 3.3: a 1ª cena enche a tela mesmo com foto deitada (o 1º quadro funciona como capa no feed)",
        "primeira_cheia = sim",
        "; 3.3: nos fatos, a cena \"foto:\" tenta antes um vídeo curto com os mesmos termos (só se ele combinar com a frase)",
        "preferir_video = sim"]),
    ("audio", "pular_intro_musica", [
        "; 3.3: a música começa no volume dela (pula o \"fade in\" do começo da faixa, que deixava o 1º segundo sem som)",
        "pular_intro_musica = sim"]),
    ("imagens", "infografico_sem_foto", [
        "; 3.3: cena de fatos sem foto boa vira um infográfico desenhado pela Fábrica (fundo escuro, desenho chapado,",
        "; quebra-cabeça para causas, setas para processos, globo, nuvem de poeira). Desligado: a ilustração por IA",
        "infografico_sem_foto = sim"]),
    ("estilo", "selo_canal", [
        "; 3.3: o selo do Umbra (lua + nome do canal) pequeno no canto de cima, o vídeo todo (a marca do canal sem rosto)",
        "selo_canal = sim"]),
    ("roteiro", "aprovar_antes", [
        "; 3.3: \"Aprovar roteiro antes de renderizar\": cada roteiro novo espera a sua aprovação (aprovar, editar ou",
        "; descartar) antes de virar vídeo. Clicar em \"Gerar vídeo\" com o roteiro aberto no editor também aprova",
        "; 3.4: desligado por padrão — a fila nunca para; a aprovação fica para antes de postar",
        "aprovar_antes = nao",
        "; 3.3: nada de produção em massa: roteiro mais parecido que isto (em %) com um dos últimos 30 do mesmo canal é",
        "; barrado (com IA automática, ela reescreve com outra história). 0 desliga a checagem",
        "semelhanca_maxima = 60"]),
    ("ia", "explicar_termos", [
        "; 3.3: depois de escrever, pede à IA para explicar na mesma fala os termos difíceis que ficaram sem explicação",
        "explicar_termos = sim"]),
    ("narracao", "legenda_por_extenso", [
        "; 3.3: a legenda mostra o número do jeito que a voz fala (\"2000\" vira \"dois mil\", \"3x\" vira \"três vezes\")",
        "legenda_por_extenso = sim"]),
    ("retencao", "pedido_fim", [
        "; 3.3: o pedido no fim do vídeo, curto e falado: palavra (\"Se você curtiu, comenta *mãe* aí embaixo!\") |",
        ";   seguir (\"Curtiu? Deixa o like e segue o Umbra...\", com o botão e o coração) | alternar | nao",
        "; pedido_fim vale para o Umbra (fatos) e pedido_fim_animados para o Minuto Periódico",
        "pedido_fim = palavra",
        "pedido_fim_animados = palavra",
        "; as falas ({palavra} = a palavra do vídeo; {canal} = o nome falado do canal)",
        "fala_comentar = Se você curtiu, comenta *{palavra}* aí embaixo!",
        "fala_seguir = Curtiu? Deixa o like e segue o *{canal}* pra mais fatos assim!"]),
    ("post", "perfil", [
        "; 3.3: cada canal com o seu perfil, o nome falado e a frase do canal (sem sufixo: Umbra; _animados: Minuto",
        "; Periódico, cujo nome falado é o de [programa] nome)",
        "perfil = umbra.fatos",
        "nome_canal = Umbra",
        "frase_canal = pra ver o que ficou na sombra",
        "perfil_animados = minutoperiodico",
        "marca_animados = minutoperiodico",
        "frase_canal_animados = pra ver mais ciência, hipóteses e experimentos malucos"]),
    ("post", "repetir_pedido", [
        "; 3.3: a descrição repete o pedido do fim com a mesma palavra (\"💬 Comenta MÃE aqui embaixo!\")",
        "repetir_pedido = sim"]),
    ("post", "pacote", [
        "; 3.3: o pacote de postagem: 3 títulos e 3 capas para testar, a legenda .srt, o comentário fixado e o vídeo",
        "; relacionado (textos\\nome_pacote.txt)",
        "pacote = sim"]),
    ("postagem", "ler_analises", [
        "; 3.3: ler as análises do YouTube (views e duração média) para a revisão de 48 horas (precisa entrar de novo)",
        "ler_analises = nao"]),
    ("audio", "musica_nas_pausas", [
        "; 3.3: nos intervalos entre as falas a música sobe um pouco (o som nunca \"cai\" no meio do vídeo); quanto, em dB",
        "musica_nas_pausas = sim",
        "subida_nas_pausas = 4.5"]),
    ("imagens", "cortes_no_ritmo", [
        "; 3.3: nos fatos, um corte a cada ~1,6 s, no ritmo das palavras (troca de enquadramento ou de imagem)",
        "cortes_no_ritmo = sim"]),
    ("elenco", "close_no_comeco", [
        "; 3.3: o vídeo abre num close de quem diz o gancho, já reagindo, com o título em cima (o 1º quadro vira a capa)",
        "close_no_comeco = sim",
        "; 3.3: um close rápido em quem fala na palavra forte da fala",
        "close_reacao = sim",
        "; 3.3: nas cenas animadas a câmera chega perto do que está sendo falado (zoom e deslize leves)",
        "camera_nas_cenas = sim",
        "; 3.3: nas cenas em tela cheia, quem fala aparece num círculo no canto (o rosto fica na tela 1/3 do tempo)",
        "rosto_nas_cenas = sim"]),
    ("retencao", "final_emendado", [
        "; 3.3: o último quadro repete a composição do primeiro (o vídeo recomeça sem a pessoa notar)",
        "final_emendado = sim",
        "; 3.3: o medidor confere cada vídeo pronto (ritmo, rosto, som e emenda) e mostra no registro e na revisão",
        "medidor = sim",
        "; metas do medidor: mudanças na tela a cada 10 s, parte do tempo com rosto grande (animados) e queda do som",
        "meta_mudancas_fatos = 10",
        "meta_mudancas_animados = 10",
        "meta_rosto = 0.33",
        "queda_max_db = 6"]),
]
NOVAS_OPCOES += [   # 3.2.1
    ("estilo", "tamanho_bolinha", [
        "; 3.2.1: o tamanho da bolinha com o sinal (+ − 0) na frente do nome de quem fala, em % do tamanho das",
        "; letras do nome (130 = um pouco maior que as letras)",
        "tamanho_bolinha = 130"]),
]
NOVAS_OPCOES += [   # 3.2
    ("elenco", "mapa_desenho", [
        "; 3.2: o mapa no estilo do desenho: a câmera vai até o lugar (ou um globo gira até ele) e as coisas da fala aparecem",
        "; desenhadas em cima do mapa, na hora em que são ditas (nao = o mapa escuro dos vídeos antigos)",
        "mapa_desenho = sim",
        "; o nome dos lugares no mapa (sim | nao)",
        "mapa_nomes = sim",
        "; 3.2: na conversa do laboratório, o que a fala cita aparece desenhado a giz na lousa do fundo (sim | nao)",
        "desenhos_lab = sim",
        "; 3.2: o número que a fala diz aparece num selo amarelo nas cenas animadas e no mapa (sim | nao)",
        "selo_numero = sim",
        "; 3.2: a cena animada ganha as coisas que a fala cita e que a cena esqueceu (até 4 desenhos) (sim | nao)",
        "cena_completa = sim"]),
]
NOVAS_OPCOES += [   # 3.1
    ("elenco", "lousa_zoom", [
        "; 3.1: a lousa de perto: o zoom entrando e saindo da lousa (nao = corte seco) e a mão de quem fala apontando",
        "lousa_zoom = sim",
        "lousa_mao = sim"]),
    ("estilo", "palavra_falada_destaque", [
        "; a altura da legenda parada, em % da tela (72 = logo acima da descrição e dos botões do app; maior = mais embaixo)",
        "altura_legenda_fixa = 72",
        "; 3.1: palavra falada em destaque: a caixa (ou a cor) que acompanha a voz, palavra por palavra (nao = sem)",
        "palavra_falada_destaque = sim",
        "; 3.1: palavras-chave em destaque: a *palavra* do roteiro (e as palavras em MAIÚSCULAS) maior e colorida",
        "; (nao = fica igual às outras)",
        "palavras_chave_destaque = sim",
        "; cor do texto da legenda: branco, amarelo, vermelho, verde, ciano, laranja, rosa, roxo",
        "cor_legenda = branco",
        "; contorno das letras: nenhum | fino | medio | grosso",
        "contorno_legenda = medio",
        "; sombra embaixo das letras (sim | nao)",
        "sombra_legenda = sim",
        "; fundo atrás da legenda: nenhum | caixa (uma caixa escura de cantos redondos atrás das palavras)",
        "fundo_legenda = nenhum",
        "; o nome de quem fala, acima da legenda (vídeos animados; ligar/desligar: [elenco] nome_na_cena)",
        "; o texto: {nome} = o nome, {particula} = próton, elétron ou nêutron",
        "texto_nome = {nome} está dizendo",
        "; o tamanho, em % do tamanho da legenda",
        "tamanho_nome = 50",
        "; a cor: legenda (a mesma do texto da legenda) | personagem (a cor de quem fala) | branco, amarelo, ...",
        "cor_nome = legenda",
        "; a bolinha com o sinal (+ − 0) na frente do nome (sim | nao)",
        "bolinha_nome = sim",
        "; contorno das letras do nome: nenhum | fino | medio | grosso",
        "contorno_nome = nenhum",
        "; sombra embaixo das letras do nome (sim | nao)",
        "sombra_nome = sim",
        "; fundo atrás do nome: nenhum | caixa (plaquinha escura) | borda (plaquinha com a borda na cor de quem fala)",
        "fundo_nome = nenhum",
        "; o espaço entre o nome e a legenda: pequeno | medio | grande",
        "distancia_nome = medio"]),
    ("narracao", "numeros_simples", [
        "; 3.1: números longos arredondados e ditos de um jeito simples, na fala e na legenda (1.670 km/h -> quase 1.700",
        "; km/h; 5.778 graus -> quase 6 mil graus; 149.600.000 km -> quase 150 milhões de km). Anos e datas ficam iguais.",
        "numeros_simples = sim"]),
    ("estilo", "legenda_fixa", [
        "; 3.1: a legenda fica parada e sempre no mesmo lugar (na altura de posicao_legenda), em todas as cenas: sem",
        "; pulo, sem tremida e sem trocar de lugar entre o laboratório, a lousa e as cenas animadas (nao = como antes)",
        "legenda_fixa = sim"]),
]
NOVAS_OPCOES += [   # 3.0
    ("elenco", "so_apresentadores", [
        "; 3.0: só os dois apresentadores falam: a fala sem dono (o antigo narrador) vai para um deles e, quando é uma",
        "; explicação, vira a lousa de perto (zoom na lousa, a explicação escrita a giz e a mão de quem fala apontando)",
        "so_apresentadores = sim",
        "; 3.0: os memes (\"> meme:\") viram uma reação no laboratório (sim = mostra os memes como antes)",
        "memes = nao"]),
    ("programa", "pedido_seguir", [
        "; 3.0: a tela final: um dos dois pede para seguir o programa na lousa e aperta o botão de seguir (o pedido",
        "; saiu do meio do vídeo) (sim | nao)",
        "pedido_seguir = sim",
        "; a fala do pedido ({programa} = o nome do programa; *palavra* = a palavra-chave da legenda)",
        "fala_seguir = Curtiu? Então segue o *{programa}* pra não perder o próximo!"]),
]
NOVAS_OPCOES += [   # 2.2
    ("elenco", "titulo_no_comeco", [
        "; o título aparece no começo do vídeo, no estilo do desenho, com os apresentadores embaixo (sim | nao)",
        "titulo_no_comeco = sim"]),
]
NOVAS_OPCOES += [   # 1.8
    ("estilo", "layout", [
        "; jeito da tela: tela_cheia (imagem na tela toda) | cartao (imagem num cartão de cantos redondos e a legenda",
        ";   embaixo, no estilo dos vídeos de referência; mapa e jornal continuam em tela cheia)",
        ";   | dividida (imagem em cima e um vídeo seu de fundo embaixo: coloque os vídeos em midias\\tela_dividida)",
        "layout = tela_cheia",
        "; fundo do cartão: preto | grade (quadriculado escuro) | desfocado (a própria imagem borrada)",
        "fundo_layout = preto"]),
    ("imagens", "conferir_com_ia", [
        "; a IA olha as fotos e vídeos achados e descarta os que não mostram o que a frase fala (precisa de chave",
        "; do Gemini em Conexões; deixa a produção ~1 min mais lenta)",
        "conferir_com_ia = sim"]),
    ("ilustracao", "servico", [
        "; quem desenha: auto (Cloudflare se tiver a conta, senão Pollinations) | cloudflare | pollinations",
        ";   | gemini (pago: ~US$ 0,03 por imagem, usa a chave do Gemini com faturamento ativo)",
        "servico = auto",
        "; Cloudflare Workers AI (grátis: ~170 desenhos por dia). Veja o passo a passo em Conexões.",
        "cloudflare_conta =", "cloudflare_chave =",
        "; máximo de ilustrações por vídeo quando faltar foto (as cenas \"ilustracao:\" e \"3d:\" não contam)",
        "maximo_por_video = 3"]),
    ("post", "marca", ["; hashtag do perfil (vai em todos os posts, sem o #)", "marca = umbrafatos"]),
    ("ia", "usar_fontes", [
        "; procura o tema na Wikipédia e a IA escreve SÓ com os fatos de lá (grátis, sem chave)",
        "usar_fontes = sim",
        "; depois de escrever, a IA confere cada fato com a fonte e corrige o que não estiver lá",
        "checar_fatos = sim"]),
]
SECOES_NOVAS = ("ilustracao", "ia", "roteiro", "retencao", "referencias", "modos", "bonecos", "elenco",
                "postagem", "abertura", "programa", "historias", "madrugada", "profundidade", "nuvem", "atualizar")     # 3.3: + historias (item 42)
ORDEM_NOVA = "pexels_video, pixabay_video, pexels_foto, pixabay_foto, openverse, wikimedia"
FORMATO_CONFIG = 1.9     # 3.4


def _bloco_padrao(secao: str) -> list[str]:
    """Linhas de uma seção inteira do config padrão (com os comentários)."""
    linhas = CONFIG_PADRAO.split("\n")
    ini = next((i for i, li in enumerate(linhas) if li.strip().lower() == f"[{secao}]"), None)
    if ini is None:
        return []
    fim = next((j for j in range(ini + 1, len(linhas)) if linhas[j].strip().startswith("[")), len(linhas))
    bloco = linhas[ini:fim]
    while bloco and not bloco[-1].strip():
        bloco.pop()
    return bloco


def atualizar_config() -> None:
    """Acrescenta ao config.ini do usuário as opções que surgiram em versões novas, sem mexer no resto."""
    try:
        texto = ler_texto(CONFIG_ARQ)
        cp = configparser.ConfigParser(interpolation=None, strict=False)
        cp.read_string(texto)
    except Exception:
        return
    linhas = texto.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    mudou = False
    for sec, opcao, novas in reversed(NOVAS_OPCOES):
        if cp.has_option(sec, opcao):
            continue
        i = next((n for n, li in enumerate(linhas) if li.strip().lower() == f"[{sec}]"), None)
        if i is None:
            continue
        linhas[i + 1:i + 1] = novas
        mudou = True
    if cp.has_option("imagens", "ordem_busca") and \
            cp.get("imagens", "ordem_busca").replace(" ", "") == "pexels_video,pexels_foto,wikimedia":
        linhas = [f"ordem_busca = {ORDEM_NOVA}" if li.strip().lower().startswith("ordem_busca") else li
                  for li in linhas]
        mudou = True
    for sec in SECOES_NOVAS:                         # seções inteiras que não existiam
        if not cp.has_section(sec):
            while linhas and not linhas[-1].strip():
                linhas.pop()
            linhas += [""] + _bloco_padrao(sec) + [""]
            mudou = True
    m = re.match(r"^\s*;\s*formato\s+([\d.]+)", linhas[0] if linhas else "")
    formato = float(m.group(1)) if m else 1.2
    if formato < FORMATO_CONFIG:
        # padrões antigos que mudaram na 1.3 (só troca se a pessoa ainda estava com o valor antigo)
        trocas = ({("estilo", "transicao"): ("escurecer", "mista"), ("audio", "volume_musica"): ("0.13", "0.20")}
                  if formato < 1.3 else {})
        if formato < 1.5:          # 1.5: cortes mais rápidos (vídeos curtos pedem troca de imagem a cada ~3 s)
            trocas[("imagens", "trocar_imagem_a_cada")] = ("5", "3")
        if formato < 1.8:          # 3.3: os fatos começam direto no assunto (sem o título no topo)
            trocas[("estilo", "titulo_na_tela")] = ("3", "0")
        if formato < 1.9:          # 3.4 (item 9): a fila não para mais esperando aprovação do roteiro — a aprovação
            trocas[("roteiro", "aprovar_antes")] = ("sim", "nao")    # passou para antes de postar ([postagem])
            trocas[("post", "pacote")] = ("sim", "nao")              # 3.4 (item 3): só a descrição
        if formato < 1.6:          # 3.0: na apresentação cada um diz a partícula que é ("Eu sou o Pedron, o próton!")
            trocas[("programa", "fala_1")] = ("eu sou *{nome}*!", "Eu sou o *{nome}*, o {particula}!")
            trocas[("programa", "fala_2")] = ("e eu sou {nome}, e você está no *{programa}*!",
                                              "E eu sou o {nome}, o {particula}, e você está no *{programa}*!")
        sec_atual = ""
        for n, li in enumerate(linhas):
            s = li.strip()
            if s.startswith("[") and s.endswith("]"):
                sec_atual = s[1:-1].strip().lower()
                continue
            mm = re.match(r"^([A-Za-z_0-9]+)\s*=\s*(.*)$", s)
            if mm and (sec_atual, mm.group(1).lower()) in trocas:
                velho, novo = trocas[(sec_atual, mm.group(1).lower())]
                atual = mm.group(2).strip().lower()
                try:
                    igual = atual == velho or float(atual) == float(velho)      # "5" e "5.0" (a interface grava assim)
                except ValueError:
                    igual = False
                if igual:
                    linhas[n] = f"{mm.group(1)} = {novo}"
        if m:
            linhas[0] = f"; formato {FORMATO_CONFIG}"
        else:
            linhas.insert(0, f"; formato {FORMATO_CONFIG}")
        mudou = True
    if mudou:
        CONFIG_ARQ.write_text("\n".join(linhas), encoding="utf-8")
        msg(f"config.ini atualizado para a versão {VERSAO} (opções novas).", "fraco")


def _impressao_digital(texto: str) -> str:
    return hashlib.sha1(re.sub(r"\s+", " ", texto.replace("\ufeff", "")).strip().encode("utf-8")).hexdigest()[:16]


SEMEAR = ("musicas", "efeitos", "fontes", "roteiros/_modelo_roteiro.txt", "LEIA-ME.txt", "fabrica.ico")


def semear_arquivos_do_programa() -> int:
    """3.4: no FabricaDark.exe e no celular, as músicas, efeitos e fontes que vêm com o programa são copiados para a
    pasta de dados (só os que faltam; uma vez por versão), e ali você pode pôr os seus, como sempre."""
    if RAIZ.resolve() == BASE.resolve():
        return 0
    marca = P_CACHE / f"semeado_{VERSAO}.txt"
    if marca.exists():
        return 0
    n = 0
    for rel in SEMEAR:
        orig = RAIZ / rel
        arquivos = [orig] if orig.is_file() else (sorted(x for x in orig.rglob("*") if x.is_file())
                                                    if orig.is_dir() else [])
        for arq in arquivos:
            destino = BASE / arq.relative_to(RAIZ)
            novo_leia = destino.name == "LEIA-ME.txt"            # o LEIA-ME sempre o da versão atual
            if destino.exists() and not novo_leia:
                continue
            try:
                destino.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(arq, destino)
                n += 1
            except OSError:
                pass
    try:
        P_CACHE.mkdir(parents=True, exist_ok=True)
        marca.write_text(time.strftime("%Y-%m-%d %H:%M"), encoding="utf-8")
    except OSError:
        pass
    return n


def garantir_pastas() -> None:
    for p in (P_ROTEIROS, P_MIDIAS, P_MUSICAS, P_EFEITOS, P_FONTES, P_PRONTOS, P_CACHE):
        p.mkdir(parents=True, exist_ok=True)
    try:
        semear_arquivos_do_programa()                     # 3.4: FabricaDark.exe e celular
    except Exception as e:  # noqa: BLE001
        registrar_falha("semear arquivos", e)
    arq_prompt = BASE / "PROMPT_PARA_IA.txt"
    if not arq_prompt.exists():
        arq_prompt.write_text(PROMPT_PADRAO, encoding="utf-8")
    else:
        try:      # o pedido padrão de uma versão antiga (sem mudanças da pessoa) vira o pedido novo
            if _impressao_digital(ler_texto(arq_prompt)) in PROMPTS_ANTIGOS:
                arq_prompt.write_text(PROMPT_PADRAO, encoding="utf-8")
        except OSError:
            pass
    if not CONFIG_ARQ.exists():
        CONFIG_ARQ.write_text(CONFIG_PADRAO, encoding="utf-8")
    else:
        atualizar_config()
        try:
            _migrar_partes_342()
        except Exception as e:  # noqa: BLE001
            registrar_falha("ajustes de cada parte (3.4.2)", e)
    try:                       # 2.0: prontos/curiosidades e prontos/hipoteticos, cada um com videos, thumbs e textos
        carregar_cfg()
        for m in MODOS:
            for sub in SUBPASTAS_PRONTOS:
                pasta_pronto(sub, None, m).mkdir(parents=True, exist_ok=True)
        movidos, _presos = organizar_prontos(P_PRONTOS)
        if movidos:
            msg(f"Pasta dos vídeos prontos organizada: {movidos} arquivo(s) foram para curiosidades/ e "
                "hipoteticos/ (cada uma com videos, thumbs e textos).", "fraco")
    except Exception:  # noqa: BLE001
        pass
    try:
        migrar_dados_33()
    except Exception as e:  # noqa: BLE001 — a migração nunca impede a Fábrica de abrir
        registrar_falha("migração 3.3", e)


# ---------------------------------------------------------------------- 3.3: migração dos arquivos de dados
def backup_33(arq: Path) -> None:
    """Guarda o arquivo como está (arquivo.bak33) antes da 1ª mudança da 3.3 (só uma vez)."""
    bak = arq.with_name(arq.name + ".bak33")
    if arq.exists() and not bak.exists():
        shutil.copy2(arq, bak)


def _migrar_presets_33() -> bool:
    """O título no topo (3 s) vira 0 nos presets salvos (o padrão novo dos fatos); o resto fica igual."""
    arq = BASE / "presets.json"
    if not arq.exists():
        return False
    try:
        d = json.loads(ler_texto(arq))
    except Exception:  # noqa: BLE001
        return False
    if not isinstance(d, dict) or str(d.get("versao", "")) >= "3.3":
        return False
    mudou = False
    for p in d.get("presets") or []:
        v = p.get("valores") if isinstance(p, dict) else None
        if isinstance(v, dict) and str(v.get("estilo.titulo_na_tela", "")).strip() in ("3", "3.0"):
            v["estilo.titulo_na_tela"] = "0"
            mudou = True
    if mudou:
        backup_33(arq)
    d["versao"] = "3.3"
    tmp = arq.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(arq)
    return mudou


def _migrar_modelos_33() -> bool:
    """Os modelos de descrição ganham o título curto e o perfil, a marca e a frase de cada canal (.bak33 antes)."""
    arq = BASE / "MODELOS_DE_DESCRICAO.txt"
    if not arq.exists():
        return False
    import fabrica_ia as IA
    texto = ler_texto(arq)
    if "{titulo_post}" in texto or "{perfil}" in texto:
        return False                                   # já está no jeito novo
    backup_33(arq)
    if _impressao_digital(texto) in IA.MODELOS_ANTIGOS:
        arq.write_text(IA.MODELOS_PADRAO, encoding="utf-8-sig")
        return True
    # editado por você: só as mudanças da 3.3 (o resto fica como está)
    novo = re.sub(r"[ \t]*\{hashtag_titulo\}", "", texto)
    novo = re.sub(r"(\[\s*YOUTUBE\s+T[IÍ]TULO\s*\][^\[]*)",
                  lambda m: m.group(1).replace("{gancho}", "{titulo_post}"), novo, flags=re.I)
    novo = re.sub(r"@umbra\.fatos\b", "@{perfil}", novo, flags=re.I)
    novo = re.sub(r"#umbrafatos\b", "#{marca}", novo, flags=re.I)
    for frase in ("pra ver o que ficou na sombra", "pra ver mais fatos que ficaram na sombra"):
        novo = novo.replace(frase, "{frase_canal}")
    if novo == texto:
        return False
    arq.write_text(novo, encoding="utf-8-sig")
    return True


def _migrar_cronograma_33() -> bool:
    """O Cronograma vira uma grade por canal (Umbra e Minuto Periódico), sem perder marcação (.bak33 antes)."""
    arq = BASE / "cronograma.json"
    if not arq.exists():
        return False
    try:
        d = json.loads(ler_texto(arq))
    except Exception:  # noqa: BLE001
        return False
    if isinstance(d, dict) and isinstance(d.get("grades"), dict):
        return False
    backup_33(arq)
    import fabrica_cronograma as CR
    CR.salvar(CR.carregar())                    # lê o antigo (vira a versão 2) e grava
    return True


def _criar_prompts_formatos_33() -> bool:
    """Os pedidos dos formatos novos (PROMPT_CIENCIA, PROMPT_CONSTRUIR, PROMPT_QUEM_GANHA, PROMPT_SOBREVIVENCIA e
    PROMPT_HISTORIA) ficam na pasta da Fábrica, para você editar se quiser."""
    import fabrica_formatos as FFMT
    mudou = False
    for f in ("ciencia", "construir", "quem_ganha", "sobrevivencia"):
        arq = FFMT.arquivo_prompt(f)
        if not arq.exists():
            arq.write_text(FFMT.prompt_padrao(f), encoding="utf-8")
            mudou = True
    if not (BASE / "PROMPT_HISTORIA.txt").exists():       # 3.3 (item 42): o pedido das Histórias
        import fabrica_historias as FH
        FH.texto_prompt(BASE)
        mudou = True
    return mudou


_MODELO_FATOS_TROCAS_33 = (   # (como veio da Fábrica, como fica na 3.3)
    ("TITULO: Título que aparece no topo do vídeo e na capa\n",
     "TITULO: O título do vídeo e da capa (até 50 caracteres, uma palavra-chave em MAIÚSCULAS)\n"),
    ("SERIE: Nome da série (opcional — aparece numa etiqueta vermelha acima do título)\n",
     "SERIE: Nome da série (opcional — aparece numa etiqueta vermelha acima do título)\n"
     "PALAVRA: UMA palavra forte da história (no fim, o vídeo pede para comentar ela)\n"
     "// 3.3: comece por uma cena de imagem (wiki, foto ou vídeo): o 1º quadro vira a capa no feed.\n"
     "// 3.3: não escreva pedido de seguir ou de comentar no roteiro: a Fábrica põe sozinha, no fim.\n"),
    ("GANCHO: Você sabia que...? (pergunta curta, até 12 palavras)",
     "GANCHO: Tema forte: a frase que prende (até 12 palavras, sem \"Você sabia\")"))
_MODELO_FATOS_FRASE_33 = "> frase: ninguém explicou o que aconteceu\nNinguém explicou o que aconteceu.\n\n"


def _migrar_modelo_fatos_33() -> bool:
    """O modelo de roteiro dos fatos ganha a linha PALAVRA e as regras da 3.3 (.bak33 antes)."""
    arq = P_ROTEIROS / "_modelo_roteiro.txt"
    if not arq.exists():
        return False
    bruto = arq.read_bytes()
    texto = bruto.decode("utf-8-sig", errors="replace")
    if "PALAVRA:" in texto:
        return False                                    # já está no jeito novo
    t = texto.replace("\r\n", "\n")
    novo = t
    for antes, depois in _MODELO_FATOS_TROCAS_33:      # só as linhas que ainda estão como vieram; o resto fica
        novo = novo.replace(antes, depois, 1)
    if _MODELO_FATOS_FRASE_33 in novo and "> mapa: Varginha" in novo:   # a 1ª cena do exemplo vira uma imagem
        novo = novo.replace(_MODELO_FATOS_FRASE_33, "", 1).replace("> mapa: Varginha",
                                                                   _MODELO_FATOS_FRASE_33 + "> mapa: Varginha", 1)
    if novo == t:
        return False
    backup_33(arq)
    if "\r\n" in texto:
        novo = novo.replace("\n", "\r\n")
    arq.write_bytes((b"\xef\xbb\xbf" if bruto.startswith(b"\xef\xbb\xbf") else b"") + novo.encode("utf-8"))
    return True


def _limpar_lugares_33() -> bool:
    """Os lugares do mapa que ficaram como "não achado" só porque a internet falhou voltam a ser procurados."""
    arq = P_CACHE / "geo" / "lugares.json"
    if not arq.exists():
        return False
    try:
        d = json.loads(arq.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return False
    if not isinstance(d, dict) or d.get("_versao") == "3.3":
        return False
    limpo = {k: v for k, v in d.items() if v}     # antes, uma queda de internet virava "não achado" para sempre
    limpo["_versao"] = "3.3"
    arq.write_text(json.dumps(limpo, ensure_ascii=False), encoding="utf-8")
    return len(limpo) - 1 < len(d)


MIGRACOES_33: list = [_migrar_presets_33, _migrar_prompts_33, _migrar_guia_33, _migrar_modelos_33,
                      _migrar_cronograma_33, _criar_prompts_formatos_33, _migrar_modelo_fatos_33,
                      _limpar_lugares_33]


def migrar_dados_33() -> None:
    """Cada arquivo de dados que muda na 3.3 (presets, cronograma, modelos de descrição, temas) ganha um .bak33
    antes e é convertido sem perder nada. Roda toda vez que a Fábrica abre; cada passo só mexe uma vez."""
    for f in MIGRACOES_33:
        try:
            if f():                                       # 3.3: a 1ª frase inteira (".bak33" e "3.3" não cortam)
                frase = re.split(r"\.(?:\s|$)", " ".join((f.__doc__ or f.__name__).split()))[0]
                msg(f"   3.3: {frase}", "fraco")
        except Exception as e:  # noqa: BLE001
            registrar_falha(f"migração 3.3 ({f.__name__})", e)


def main() -> int:
    _cfg_console()
    if IS_WIN and sys.version_info < (3, 14) and hasattr(asyncio, "WindowsSelectorEventLoopPolicy"):
        try:
            asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
        except Exception:
            pass
    args = [a for a in sys.argv[1:] if a.strip()]
    try:
        garantir_pastas()
        garantir_dependencias()
        garantir_ffmpeg()
        if args:
            arquivos = [Path(a) for a in args if a.lower().endswith(".txt") and Path(a).exists()]
            processar(arquivos)
            perguntar("\nPressione Enter para fechar...")
        else:
            menu()
        return 0
    except ErroUsuario as e:
        msg(f"\n✖ {e}", "erro")
        perguntar("\nPressione Enter para fechar...")
        return 2


if __name__ == "__main__":
    sys.exit(main())
