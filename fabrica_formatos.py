#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
==================================================================
  FÁBRICA DARK — os formatos do Minuto Periódico (3.3)
  O Minuto Periódico (os vídeos animados com o elenco) passa a ter cinco formatos:
    e_se           E se...?            (o de sempre; MODO: hipoteticos)
    ciencia        Ciência             (item 24; MODO: ciencia) curiosidades reais do dia a dia
    construir      Como construir      (item 39; do canal Você Conseguiu) o passo a passo de uma construção
    quem_ganha     Quem ganha?         (item 45; do canal Igorznik) um duelo em rodadas, com placar
    sobrevivencia  Sobrevivência       (item 46; do canal O Cria Curioso) escapar de uma situação, em passos
  Cada formato tem o seu pedido para a IA (PROMPT_CIENCIA.txt, PROMPT_CONSTRUIR.txt, PROMPT_QUEM_GANHA.txt e
  PROMPT_SOBREVIVENCIA.txt, na pasta da Fábrica), feito a partir do PROMPT_E_SE: o mesmo elenco, as mesmas cenas e
  as mesmas regras, com a estrutura própria de cada um.

  No roteiro (linhas do topo):
    FORMATO: sobrevivencia | construir | quem_ganha | ciencia | e_se
    ELENCO: trio                (item 41: os três apresentadores; sem a linha, a dupla do rodízio)
    PASSOS: Teste do som | Apoio de três pontos | ...      (Sobrevivência e Como construir)
    PRAZO: 10 segundos          (Sobrevivência: o relógio de contagem regressiva no canto)
    EMERGENCIA: 193             (Sobrevivência, perigo real: o selo do número de emergência no último passo)
    LADOS: Presos | Cadeia      (Quem ganha?: os dois lados do placar)
  Cenas próprias:
    > passo: 2 | Nome do passo  (a placa "PASSO 2: NOME" entra e a lista do canto marca o passo)
    > construir: peça | medida  (a vista em corte, como casa de bonecas; cada passo acrescenta uma peça)
    > rodada: Lado que pontua | o que aconteceu   (a tela dividida com o placar)
==================================================================
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any, Iterator

from PIL import Image, ImageDraw, ImageFilter

import fabrica as F

W, H = 1080, 1920

FORMATOS: dict[str, dict[str, Any]] = {
    "e_se": {"rotulo": "E se...?", "modo": "hipoteticos", "arquivo": "PROMPT_E_SE.txt", "hashtags": ()},
    "ciencia": {"rotulo": "Ciência", "modo": "ciencia", "arquivo": "PROMPT_CIENCIA.txt",
                "hashtags": ("ciencia", "curiosidadescientificas")},
    "construir": {"rotulo": "Como construir", "modo": "hipoteticos", "arquivo": "PROMPT_CONSTRUIR.txt",
                  "hashtags": ("comoconstruir", "engenharia")},
    "quem_ganha": {"rotulo": "Quem ganha?", "modo": "hipoteticos", "arquivo": "PROMPT_QUEM_GANHA.txt",
                   "hashtags": ("quemganha", "ese")},
    "sobrevivencia": {"rotulo": "Sobrevivência", "modo": "hipoteticos", "arquivo": "PROMPT_SOBREVIVENCIA.txt",
                      "hashtags": ("ese", "sobrevivencia")},
}
ORDEM = ("e_se", "ciencia", "construir", "quem_ganha", "sobrevivencia")
EMERGENCIAS = {"193": "Bombeiros", "192": "SAMU", "190": "Polícia", "199": "Defesa Civil", "191": "PRF"}


def formato_valido(f: object, modo: object = "") -> str:
    """'Sobrevivência', 'quem ganha?', 'como construir' -> a chave; sem formato: o do modo (ciencia ou e_se)."""
    v = re.sub(r"[^a-z]", "", F.sem_acento(str(f or "")).lower())
    if v.startswith("sobreviv"):
        return "sobrevivencia"
    if v.startswith("quemganha") or v.startswith("duelo"):
        return "quem_ganha"
    if "constru" in v:
        return "construir"
    if v.startswith("ciencia"):
        return "ciencia"
    if v in ("ese", "hipoteticos", "hipotetico"):
        return "e_se"
    m = F.modo_valido(modo)
    return "ciencia" if m == "ciencia" else ("e_se" if m == "hipoteticos" else "")


def do_roteiro(r: Any) -> str:
    """O formato de um roteiro (o FORMATO: do topo; sem ele, o do modo)."""
    if not F.tem_elenco(getattr(r, "modo", "")):
        return ""
    return formato_valido(getattr(r, "formato", "") or "", getattr(r, "modo", ""))


def modo_do_formato(f: str) -> str:
    return FORMATOS.get(f, {}).get("modo", "hipoteticos")


def lista_para_tela() -> list[list[str]]:
    """[[chave, rótulo]] na ordem da tela (Criar com IA, Ideias, Fila)."""
    return [[k, FORMATOS[k]["rotulo"]] for k in ORDEM]


# ======================================================================
#  Os pedidos para a IA (feitos a partir do PROMPT_E_SE)
# ======================================================================
CAB_FORMATO = """Este é o pedido que a Fábrica manda para a IA escrever um roteiro do formato "{rotulo}" do Minuto Periódico.
Pode editar à vontade: a Fábrica usa tudo o que estiver ABAIXO da linha de ====. Os campos entre [ ] são trocados
sozinhos, como no PROMPT_E_SE.txt ([PERSONAGENS], [L1] e [L2] viram o elenco do vídeo; [PROGRAMA] vira o nome do
programa; [GUIA_ROTEIRO] e [GUIA_TITULO] viram os blocos do GUIA_DE_VIRALIZACAO.txt). O assunto do momento (quando
você escreve um na tela de criar) e as regras do trio entram sozinhos no fim.
====================================================================="""

INTRO = {
    "ciencia": """Você é roteirista da parte "Ciência" do Minuto Periódico, um perfil de vídeos curtos (TikTok, Reels e
Shorts), em português do Brasil: curiosidades científicas REAIS do dia a dia (o corpo, a mente, a química e a física
de casa, os animais e o espaço), explicadas com humor. O vídeo é 100% desenho animado (nada de foto, vídeo ou imagem
de IA), apresentado por personagens que são partículas do átomo e conversam num laboratório. Neste vídeo o elenco é:""",
    "construir": """Você é roteirista do formato "Como construir" do Minuto Periódico, um perfil de vídeos curtos (TikTok,
Reels e Shorts), em português do Brasil: o passo a passo de construir algo curioso (um quarto secreto atrás do
armário, um bunker, um túnel, uma casa na árvore), com números de verdade e humor. O vídeo é 100% desenho animado,
apresentado por personagens que são partículas do átomo, que entram na obra e fazem cada passo. Neste vídeo o
elenco é:""",
    "quem_ganha": """Você é roteirista do formato "Quem ganha?" do Minuto Periódico, um perfil de vídeos curtos (TikTok,
Reels e Shorts), em português do Brasil: um duelo ou uma situação-limite (presos contra a cadeia, uma cidade contra
um furacão, um gato contra um rato gigante), decidido em rodadas e com ciência ou lógica no fim. O vídeo é 100%
desenho animado, apresentado por personagens que são partículas do átomo, cada um torcendo para um lado. Neste
vídeo o elenco é:""",
    "sobrevivencia": """Você é roteirista do formato "Sobrevivência" do Minuto Periódico, um perfil de vídeos curtos
(TikTok, Reels e Shorts), em português do Brasil: como escapar de uma situação de perigo (preso no elevador num
apagão, a corrente de retorno na praia, um chinelo preso na escada rolante), contado em segunda pessoa e em passos.
O vídeo é 100% desenho animado, apresentado por personagens que são partículas do átomo, que entram na cena e
dividem a fuga. Neste vídeo o elenco é:""",
}

ESTRUTURA = {
    "ciencia": """ESTRUTURA (simples e em ordem: quem assiste entende tudo de primeira)
1. GANCHO (cena 1, no laboratório): DUAS PALAVRAS FORTES + a pergunta do dia a dia, em até 12 palavras
   ("Remela no olho: do que ela é feita?"). Nunca comece com "Você sabia", "Olha", "Hoje" ou "Gente".
   Logo depois a Fábrica coloca sozinha a apresentação. Não escreva apresentação, cumprimento nem o nome do
   programa.
2. A RESPOSTA CURTA (1 cena): a resposta direta, numa fala simples.
3. COMO FUNCIONA, NA LOUSA (2 ou 3 cenas): uma ideia por cena, todo termo explicado na mesma fala.
4. DETALHES SURPREENDENTES EM ESCADA (3 a 5 cenas animadas): o corpo, o cérebro ou o mundo por dentro, cada
   detalhe mais surpreendente que o anterior. PEQUENAS MISSÕES: a cada uma ou duas cenas, uma pergunta curta e
   a resposta logo depois.
5. UM EXPERIMENTO OU DEMONSTRAÇÃO (1 no vídeo), na bancada.
6. REVELAÇÃO (penúltima cena): a curiosidade mais surpreendente, guardada até aqui.
7. FECHO (última cena, no laboratório): [REGRA_FINAL]
   Antes do fecho a Fábrica coloca sozinha o pedido: um dos apresentadores pede para comentarem a PALAVRA.

CUIDADOS DA CIÊNCIA
- Só ciência estabelecida e verificável (se houver FONTE no fim, use só os fatos dela).
- Nada de conselho médico, diagnóstico, remédio nem pseudociência (nos temas de mente, só o que a ciência já
  sabe). Se o tema pedir cuidado médico, diga para procurar um médico, sem receitar nada.
- Nunca copie roteiro, título nem capa de outro canal.""",
    "construir": """ESTRUTURA (o passo a passo; cada passo resolve o problema que o passo anterior criou)
1. GANCHO (cena 1, no laboratório): DUAS PALAVRAS FORTES + o desafio, em até 12 palavras ("Quarto SECRETO: dá
   pra esconder um atrás do armário?"). Logo depois a Fábrica coloca sozinha a apresentação.
2. A SOLUÇÃO MAIS SIMPLES (1 cena): o jeito mais óbvio de começar.
3. OS PASSOS (3 a 5): cada passo é uma cena "> construir:" e resolve o problema que o passo anterior criou
   ("mas... então..."), com números de verdade (peso, potência, tempo, medidas). Um apresentador faz o passo e
   diz o nome dele; o outro aponta o próximo problema ("só que...").
4. A RECOMPENSA (penúltima cena): a obra pronta funcionando.
5. FECHO (última cena, no laboratório): uma pergunta curta: o que a gente constrói depois?
   Antes do fecho a Fábrica coloca sozinha o pedido para comentarem a PALAVRA.

CUIDADOS
- Nada que alguém possa imitar e se machucar (eletricidade, gás, cavar perto de fundação, ferramentas
  perigosas): diga na fala quando um passo é trabalho de profissional.
- Números de verdade e arredondados (o peso de um tijolo, a força de um macaco hidráulico).""",
    "quem_ganha": """ESTRUTURA (um duelo em rodadas; cada rodada maior que a anterior)
1. GANCHO (cena 1, no laboratório): DUAS PALAVRAS FORTES + o duelo, em até 12 palavras ("Presos x CADEIA: quem
   ganha?"). Logo depois a Fábrica coloca sozinha a apresentação.
2. OS LADOS (1 cena): quem é cada lado. Pedron (o otimista) torce para um lado e Elinton (o pessimista) para o
   outro. No trio, Neytron é o juiz e não torce.
3. AS RODADAS (3 a 5): um lado tenta, o outro responde. Cada rodada é uma cena "> rodada:" que diz quem pontuou
   e o que aconteceu, maior que a anterior, com ciência ou lógica de verdade.
4. O VEREDITO (penúltima cena): quem ganha e por quê, com ciência ou lógica (no trio, o Neytron dá o veredito).
5. FECHO (última cena, no laboratório): [REGRA_FINAL]
   Antes do fecho a Fábrica coloca sozinha o pedido: "comenta quem ganha" (o formato já faz as pessoas
   discutirem nos comentários).

CUIDADOS
- Nada de sangue, ferimento ou violência na tela: a disputa é de ideias, força, tempo ou esperteza.
- O veredito segue a ciência ou a lógica, mesmo que o lado mais forte perca.""",
    "sobrevivencia": """ESTRUTURA (como escapar, em passos; 70 a 110 segundos)
1. GANCHO (cena 1): a primeira fala já põe você DENTRO da cena, com um detalhe bem brasileiro, em até 12 palavras
   ("Elevador PARADO no apagão: você tem uns dez minutos de ar?"). Use "E se você..." ou comece no meio da ação.
   Logo depois a Fábrica coloca sozinha a apresentação.
2. NÚMERO E PRAZO (nos primeiros 10 segundos): um número e um prazo de verdade (o espaço, o ar, a velocidade, o
   tempo que falta). Escreva o prazo na linha PRAZO: do topo.
3. OS PASSOS (3 a 5): cada passo é uma ação com um nome fácil de lembrar (o teste do som, o apoio de três pontos),
   numa cena "> passo: N | Nome do passo". Pedron (o otimista) faz o passo e diz o nome dele; Elinton (o
   pessimista) aponta o problema seguinte ("só que..."); no trio, Neytron traz o número e a ciência. Cada passo
   tem o porquê numa frase de ciência, e cada solução cria o problema seguinte, até a saída.
   Um mito famoso (pular no elevador que cai, chupar o veneno da cobra) pode entrar como a ideia errada que muita
   gente tem, desmentida na hora.
4. A SAÍDA (penúltima cena): o alívio, com uma piada curta (perde o chinelo, mas salva o dedão).
5. FECHO (última cena): parabéns para quem escapou junto. Antes do fecho a Fábrica coloca sozinha o pedido para
   comentarem a PALAVRA (ex.: ESCAPEI).

VERDADE E SEGURANÇA (obrigatório)
- Perigo que existe de verdade (escada rolante, incêndio, enchente, mar, raio, carro na água, picada de cobra):
  cada passo segue a orientação oficial (Corpo de Bombeiros, Defesa Civil, Ministério da Saúde ou o fabricante)
  e tem, na linha logo abaixo do "> passo:", a fonte: // FONTE: o link da orientação. Passo sem fonte não entra
  (a Fábrica barra o roteiro). Escreva PERIGO: real e, em EMERGENCIA:, o número certo (193 Bombeiros, 192 SAMU,
  190 Polícia, 199 Defesa Civil, 191 PRF nas rodovias federais).
- Cenário impossível ou quase (gaveta de cemitério, apocalipse zumbi): escreva PERIGO: hipotese, a fala deixa
  claro que é uma hipótese, e a ciência de cada passo tem que ser plausível.
- Nada de sangue nem ferimento: o medo vem do relógio e da cara dos personagens. Nenhum passo ensina uma
  brincadeira perigosa que dê para imitar.
- Tragédia real e recente não vira cenário: use o caso genérico (uma enchente, e não a enchente de uma cidade).""",
}

CABECALHO_EXTRA = {
    "ciencia": "",
    "construir": "FORMATO: construir\nPASSOS: o nome curto de cada passo, separados por \" | \"\n",
    "quem_ganha": "FORMATO: quem_ganha\nLADOS: o lado A | o lado B   (2 a 3 palavras cada, como no placar)\n",
    "sobrevivencia": ("FORMATO: sobrevivencia\nPASSOS: o nome curto de cada passo, separados por \" | \"\n"
                      "PRAZO: o prazo da situação, se houver (ex.: 10 segundos, 3 minutos)\n"
                      "PERIGO: real ou hipotese\nEMERGENCIA: o número de emergência certo, só se o perigo for real\n"),
}

CENAS_EXTRA = {
    "ciencia": """> cena: ...   na Ciência, as coisas do corpo também existem como desenho: neurônio, célula, bactéria,
     dna, dente, osso, músculo, estômago, pulmão, nariz, orelha, mão (além do cérebro, coração e olho)
     ex.: "cena: corpo; estômago treme; bactéria muitas"    "lousa: SOLUÇO | diafragma -> pulmão | 7 por minuto"
""",
    "construir": """> construir: a peça deste passo | a medida ou o número | o nome do passo
     a obra vista em corte (como uma casa de bonecas), com um apresentador dentro fazendo o passo. Cada
     "construir:" acrescenta uma peça ao MESMO cenário (as peças dos passos anteriores continuam lá), com a
     medida numa etiqueta e uma seta. A peça é uma das coisas da cena animada (casa, prédio, porta? use a mais
     parecida) ou uma palavra curta ("parede", "porta", "alçapão", "escada", "luz").
     ex.: "construir: parede falsa | 2 metros | A PAREDE"    "construir: alçapão | 60 cm | A ENTRADA"
""",
    "quem_ganha": """> rodada: o lado que pontuou | o que aconteceu       (a tela dividida, um lado de cada cor, com o
     placar em cima; o lado que pontuou acende e ganha +1. Use os nomes da linha LADOS.)
     ex.: "rodada: Presos | cavam um túnel"    "rodada: Cadeia | sensor no chão"
""",
    "sobrevivencia": """> passo: o número | o nome do passo      (a placa "PASSO 2: NOME DO PASSO" entra grande e a lista
     do canto marca o passo; a cena mostra o perigo em desenho, com quem fala no canto). Use os mesmos nomes da
     linha PASSOS, na ordem. Depois do "|" do nome, pode vir a cena: "passo: 2 | Apoio de três pontos | cena:
     elevador; pessoa sobe"
""",
}

EXEMPLO = {
    "ciencia": """EXEMPLO DO FORMATO (só o começo; aqui a dupla é P e E, mas no seu roteiro use [L1] e [L2])
TITULO: REMELA no olho: do que ela é feita?
MODO: ciencia
BONECOS: P E
PALAVRA: REMELA
// FONTE: https://pt.wikipedia.org/wiki/Remela

> lab: P curioso, E desanimado
P: Remela no olho: do que ela é *feita*, afinal?

> lousa: REMELA | lágrima + poeira | 3 camadas
E: É lágrima seca misturada com poeira e pele *velha*. Que nojo.
""",
    "construir": """EXEMPLO DO FORMATO (só o começo; aqui a dupla é P e E, mas no seu roteiro use [L1] e [L2])
TITULO: Quarto SECRETO: dá pra esconder atrás do armário?
MODO: hipoteticos
FORMATO: construir
BONECOS: P E
PASSOS: A parede falsa | A porta giratória | A luz escondida
PALAVRA: ARMÁRIO

> lab: P feliz, E desanimado
P: Quarto secreto: dá pra esconder um inteiro atrás do *armário*?

> construir: parede falsa | 2 metros | A PAREDE FALSA
P: Passo um: uma parede falsa de dois metros, a *parede* falsa!
""",
    "quem_ganha": """EXEMPLO DO FORMATO (só o começo; aqui a dupla é P e E, mas no seu roteiro use [L1] e [L2])
TITULO: Presos x CADEIA: quem ganha?
MODO: hipoteticos
FORMATO: quem_ganha
BONECOS: P E
LADOS: Presos | Cadeia
PALAVRA: TÚNEL

> lab: P feliz, E desconfiado
P: Presos contra a cadeia: quem *ganha* essa?

> rodada: Presos | cavam um túnel
P: Rodada um: os presos cavam um *túnel* com colheres!
""",
    "sobrevivencia": """EXEMPLO DO FORMATO (só o começo; aqui a dupla é P e E, mas no seu roteiro use [L1] e [L2])
TITULO: ELEVADOR parado no apagão: e agora?
MODO: hipoteticos
FORMATO: sobrevivencia
BONECOS: P E
PASSOS: O botão de alarme | O teste do som | A espera calma
PRAZO: 10 minutos
PERIGO: real
EMERGENCIA: 193
PALAVRA: ESCAPEI

> cena: cidade; prédio apaga; pessoa treme
E: Elevador parado no apagão, entre dois *andares*. E agora?

> passo: 1 | O botão de alarme
// FONTE: https://... (o link da orientação oficial deste passo)
P: Passo um: aperta o botão do *alarme* e segura cinco segundos!
""",
}


def _partes_e_se(texto: str) -> dict[str, str] | None:
    """Divide o PROMPT_E_SE nas partes que os formatos reaproveitam. None se o texto não tem a forma esperada."""
    try:
        corpo = texto.split("=====", 1)[1].lstrip("=").lstrip("\r\n") if "=====" in texto else texto
        i_tema = corpo.index("Escreva um roteiro sobre: [TEMA]")
        i_estr = corpo.index("ESTRUTURA (")
        i_falas = corpo.index("\nFALAS\n")
        i_tipos = corpo.index("Tipos de cena:")
        i_regras = corpo.index("Regras: comece e termine no laboratório.")
        i_post = corpo.index('No fim, uma linha "POST:"')
        i_ex = corpo.index("EXEMPLO DO FORMATO")
    except ValueError:
        return None
    return {"meio": corpo[i_tema:i_estr], "falas": corpo[i_falas:i_tipos], "tipos": corpo[i_tipos:i_regras],
            "regras": corpo[i_regras:i_post], "post": corpo[i_post:i_ex]}


def prompt_padrao(formato: str) -> str:
    """O texto padrão do PROMPT_<FORMATO>.txt, montado a partir do PROMPT_E_SE (as mesmas cenas e regras)."""
    if formato not in INTRO:
        return F.PROMPT_E_SE
    p = _partes_e_se(F.PROMPT_E_SE)
    if p is None:                                   # nunca deve acontecer (o PROMPT_E_SE é da própria Fábrica)
        return F.PROMPT_E_SE
    falas = p["falas"].replace("MODO: hipoteticos", "MODO: " + modo_do_formato(formato))
    falas = falas.replace("BONECOS: [L1] [L2]\n", "BONECOS: [L1] [L2]\n" + CABECALHO_EXTRA[formato])
    if formato == "ciencia":
        falas = falas.replace('(ex.: "Terra PARADA: e se ela parasse de girar?")',
                              '(ex.: "REMELA no olho: do que ela é feita?")')
    elif formato == "construir":
        falas = falas.replace('(ex.: "Terra PARADA: e se ela parasse de girar?")',
                              '(ex.: "Quarto SECRETO: dá pra esconder atrás do armário?")')
    elif formato == "quem_ganha":
        falas = falas.replace('(ex.: "Terra PARADA: e se ela parasse de girar?")', '(ex.: "Presos x CADEIA: quem ganha?")')
    else:
        falas = falas.replace('(ex.: "Terra PARADA: e se ela parasse de girar?")',
                              '(ex.: "ELEVADOR parado no apagão: e agora?")')
    regras = p["regras"]
    if formato == "construir":
        regras = ("Regras: comece e termine no laboratório. Os passos são cenas \"construir:\" (todas no mesmo cenário,\n"
                  "que vai ganhando peças); entre elas, use lab, lousa ou cena animada para o problema que apareceu.\n"
                  "Nunca 3 cenas seguidas do mesmo tipo fora dos passos. Use 1 experimento se ajudar a mostrar a\n"
                  "ciência de um passo. Nunca use foto, vídeo, ilustração, 3d nem meme.\n\n")
    elif formato == "quem_ganha":
        regras = ("Regras: comece e termine no laboratório. As rodadas são cenas \"rodada:\"; entre elas, use lab, lousa,\n"
                  "cena animada ou mapa para mostrar o que aconteceu. Nunca 3 cenas seguidas do mesmo tipo fora das\n"
                  "rodadas. Nunca use foto, vídeo, ilustração, 3d nem meme.\n\n")
    elif formato == "sobrevivencia":
        regras = ("Regras: o perigo aparece em cenas animadas (cena: ...) com quem fala no canto; cada passo é uma cena\n"
                  "\"passo:\" (com a cena do perigo depois do segundo \"|\"). Use a lousa para o porquê de um passo, se\n"
                  "ajudar. Comece no meio do perigo e termine no alívio. Nunca use foto, vídeo, ilustração, 3d nem meme.\n\n")
    post = p["post"]
    if formato == "sobrevivencia":
        post = post.replace("EXPLICACAO: 1 ou 2 frases curtas com a resposta",
                            "EXPLICACAO: a cena numa frase + os nomes dos passos (ex.: \"Preso no elevador: botão de "
                            "alarme, teste do som e espera calma.\")")
    corpo = (INTRO[formato] + "\n[PERSONAGENS]\n" + p["meio"] + ESTRUTURA[formato] + "\n" + falas
             + p["tipos"] + CENAS_EXTRA[formato] + regras + post + EXEMPLO[formato])
    corpo = corpo.replace('a parte "E se...?"', f'o formato "{FORMATOS[formato]["rotulo"]}"')
    return CAB_FORMATO.format(rotulo=FORMATOS[formato]["rotulo"]) + "\n\n" + corpo


def arquivo_prompt(formato: str) -> Path:
    return F.BASE / FORMATOS.get(formato, FORMATOS["e_se"])["arquivo"]


def texto_prompt(formato: str) -> str:
    """O pedido do formato: o arquivo da pasta (criado com o padrão na primeira vez) ou o padrão."""
    if formato in ("", "e_se"):
        arq = F.BASE / "PROMPT_E_SE.txt"
        return F.ler_texto(arq) if arq.exists() else F.PROMPT_E_SE
    arq = arquivo_prompt(formato)
    try:
        if not arq.exists():
            arq.write_text(prompt_padrao(formato), encoding="utf-8")
        return F.ler_texto(arq)
    except OSError:
        return prompt_padrao(formato)


def regras_trio(formato: str) -> str:
    """O que muda no pedido quando o vídeo tem os três (item 41)."""
    papel = {"quem_ganha": "No trio, Neytron é o juiz: não torce e dá o veredito.",
             "sobrevivencia": "No trio, Neytron traz o número e a ciência de cada passo.",
             "construir": "No trio, Neytron faz as contas (peso, medida, tempo) de cada passo."}.get(
        formato, "No trio, Neytron é o que traz o número exato e a explicação calma.")
    return ("\n\nOS TRÊS (este vídeo tem o trio)\n- TODA fala começa com \"[L1]:\", \"[L2]:\" ou \"[L3]:\"; os três "
            "falam, revezando.\n- " + papel + "\n- Na linha BONECOS escreva: [L1] [L2] [L3] (e ELENCO: trio).")


# ======================================================================
#  O "mapa" do formato num roteiro (passos, prazo, placar)
# ======================================================================
@dataclass
class Plano:
    formato: str = ""
    passos: list[str] = field(default_factory=list)
    prazo_s: float = 0.0
    prazo_txt: str = ""
    emergencia: str = ""
    lados: list[str] = field(default_factory=list)
    # por cena (índice 0..n-1): o passo daquela cena (1..), o placar depois dela e quem pontuou
    passo_da_cena: dict[int, int] = field(default_factory=dict)
    placar: dict[int, tuple[int, int]] = field(default_factory=dict)
    pontuou: dict[int, int] = field(default_factory=dict)


def segundos_do_prazo(txt: str) -> float:
    m = re.search(r"(\d+(?:[.,]\d+)?)\s*(segundos?|s\b|minutos?|min\b|horas?|h\b)", F.sem_acento(txt or "").lower())
    if not m:
        return 0.0
    v = float(m.group(1).replace(",", "."))
    u = m.group(2)
    return v * (3600 if u.startswith("h") else 60 if u.startswith("m") else 1)


def plano(r: Any) -> Plano:
    """Lê do roteiro o que o formato precisa: os passos, o prazo, o número de emergência e o placar."""
    pl = Plano(formato=do_roteiro(r))
    if pl.formato not in ("sobrevivencia", "construir", "quem_ganha"):
        return pl
    pl.passos = [x.strip() for x in str(getattr(r, "passos", "") or "").split("|") if x.strip()][:6]
    pl.prazo_txt = str(getattr(r, "prazo", "") or "").strip()
    pl.prazo_s = segundos_do_prazo(pl.prazo_txt)
    em = re.sub(r"\D", "", str(getattr(r, "emergencia", "") or ""))
    pl.emergencia = em if em in EMERGENCIAS and F.sem_acento(str(getattr(r, "perigo", "real"))).lower()[:4] != "hipo" \
        else ""
    pl.lados = [x.strip() for x in str(getattr(r, "lados", "") or "").split("|") if x.strip()][:2]
    n_passo, placar = 0, [0, 0]
    for i, c in enumerate(getattr(r, "cenas", []) or []):
        info = _info(c)
        if info.get("tipo") in ("passo", "construir"):
            n_passo = int(info.get("n") or n_passo + 1)
            pl.passo_da_cena[i] = n_passo
        if info.get("tipo") == "rodada" and pl.lados:
            lado = _lado(info.get("lado", ""), pl.lados)
            if lado is not None:
                placar[lado] += 1
                pl.pontuou[i] = lado
        pl.placar[i] = (placar[0], placar[1])
    if len(pl.lados) < 2:                           # sem a linha LADOS: os lados que aparecem nas rodadas
        vistos: list[str] = list(pl.lados)
        for c in getattr(r, "cenas", []) or []:
            info = _info(c)
            lado = str(info.get("lado") or "").strip()
            if info.get("tipo") == "rodada" and lado and _lado(lado, vistos) is None:
                vistos.append(lado)
        if len(vistos) >= 2:
            pl.lados = vistos[:2]
            placar = [0, 0]
            for i, c in enumerate(getattr(r, "cenas", []) or []):
                info = _info(c)
                if info.get("tipo") == "rodada":
                    k = _lado(str(info.get("lado", "")), pl.lados)
                    if k is not None:
                        placar[k] += 1
                        pl.pontuou[i] = k
                pl.placar[i] = (placar[0], placar[1])
    if not pl.passos:                               # sem a linha PASSOS: os nomes que vieram nas cenas
        nomes = {}
        for c in getattr(r, "cenas", []) or []:
            info = _info(c)
            if info.get("tipo") in ("passo", "construir") and info.get("nome"):
                nomes[int(info.get("n") or len(nomes) + 1)] = info["nome"]
        pl.passos = [nomes[k] for k in sorted(nomes)]
    return pl


def _info(c: Any) -> dict:
    """O que a cena tem do formato (passo, construir ou rodada): o que a produção guardou ou, antes dela, o que a
    linha ">" da cena diz."""
    info = getattr(c, "formato_info", None)
    if info:
        return info
    midia = str(getattr(c, "midia", "") or "").strip()
    if not midia or midia == "@titulo":
        return {}
    try:
        tipo, termos = F.interpretar_midia(midia)[:2]
    except Exception:  # noqa: BLE001
        return {}
    return interpretar_cena(tipo, termos) if tipo in ("passo", "construir", "rodada") else {}


def _lado(txt: str, lados: list[str]) -> int | None:
    a = F.sem_acento(txt or "").lower().strip()
    if not a:
        return None
    for k, nome in enumerate(lados):
        b = F.sem_acento(nome).lower()
        if a == b or a in b or b in a:
            return k
    if a in ("a", "1", "lado a"):
        return 0
    if a in ("b", "2", "lado b"):
        return 1
    return None


def fontes_dos_passos(texto: str) -> dict[int, list[str]]:
    """3.3 (item 46): os links de cada passo da Sobrevivência: as linhas "// FONTE:" do bloco do passo (do
    "> passo:" até a cena seguinte) e o "| fonte: link" escrito na própria linha do passo."""
    out: dict[int, list[str]] = {}
    atual, n = 0, 0
    for li in str(texto or "").split("\n"):
        m = re.match(r"^\s*>\s*([^:]+):(.*)$", li)
        if m:
            tipo = F.sem_acento(m.group(1)).strip().lower()
            if tipo == "passo":
                info = interpretar_cena("passo", m.group(2))
                n = int(info.get("n") or n + 1)
                atual = n
                out.setdefault(atual, [])
                for u in re.findall(r"(?i)fontes?\s*:\s*(https?://\S+)", m.group(2)):
                    out[atual].append(u.rstrip(".,;)"))
            else:
                atual = 0
            continue
        mf = re.match(r"^\s*//\s*FONTES?\s*:\s*(.+)$", li, re.I)
        if mf and atual:
            out[atual] += [u.rstrip(".,;)") for u in re.findall(r"https?://\S+", mf.group(1))]
    return out


def problemas_sobrevivencia(r: Any, texto: str) -> list[str]:
    """3.3 (item 46): o que barra um roteiro de Sobrevivência com perigo real: passo sem fonte e número de
    emergência que falta ou não é um dos oficiais. Perigo de hipótese (PERIGO: hipotese) não precisa."""
    if do_roteiro(r) != "sobrevivencia":
        return []
    perigo = F.sem_acento(str(getattr(r, "perigo", "") or "")).lower().strip()
    if perigo.startswith("hipo"):
        return []
    pl = plano(r)
    fontes = fontes_dos_passos(texto)
    out = []
    for n in sorted(set(pl.passo_da_cena.values())):
        if not fontes.get(n):
            nome = pl.passos[n - 1] if 0 < n <= len(pl.passos) else ""
            out.append(f"o passo {n}{' (' + nome + ')' if nome else ''} não tem fonte: perigo real só entra com a "
                       "orientação oficial (Bombeiros, Defesa Civil, Ministério da Saúde ou o fabricante), num "
                       "\"// FONTE: link\" logo abaixo do passo")
    em = re.sub(r"\D", "", str(getattr(r, "emergencia", "") or ""))
    if em not in EMERGENCIAS:
        out.append("falta o número de emergência certo na linha EMERGENCIA: (193 Bombeiros, 192 SAMU, 190 Polícia, "
                   "199 Defesa Civil ou 191 PRF)" if not em else f"EMERGENCIA: {em} não é um número de emergência")
    return out


def interpretar_cena(tipo: str, termos: str) -> dict:
    """'passo: 2 | Nome | cena: ...' / 'construir: peça | medida | nome' / 'rodada: lado | o que aconteceu'."""
    partes = [p.strip() for p in str(termos or "").split("|")]
    if tipo == "passo":
        partes = [p for p in partes if not re.match(r"(?i)^\s*fontes?\s*:", p)]
        n = re.match(r"\d+", partes[0] or "")
        return {"tipo": "passo", "n": int(n.group(0)) if n else 0, "nome": partes[1] if len(partes) > 1 else "",
                "cena": re.sub(r"(?i)^\s*cena\s*:\s*", "", partes[2]) if len(partes) > 2 else ""}
    if tipo == "construir":
        return {"tipo": "construir", "peca": partes[0] if partes else "", "medida": partes[1] if len(partes) > 1
                else "", "nome": partes[2] if len(partes) > 2 else ""}
    if tipo == "rodada":
        return {"tipo": "rodada", "lado": partes[0] if partes else "", "acao": partes[1] if len(partes) > 1 else ""}
    return {}


# ======================================================================
#  O que aparece por cima das cenas (HUD): relógio, lista de passos, placa do passo, placar, selo de emergência
# ======================================================================
AMARELO = (255, 214, 10)
TINTA = (24, 14, 34)


def _fonte(ca: Any, tam: int) -> Any:
    import fabrica_anim as FA
    return FA.fonte(getattr(ca, "fonte", None), tam)


def _txt_meio(d: ImageDraw.ImageDraw, cx: float, cy: float, texto: str, f: Any, cor: tuple, contorno: int = 0,
              cor_c: tuple = TINTA) -> None:
    import fabrica_texto as FTX
    t = FTX.seguro(texto, f)
    ox, oy = FTX.origem_centrada(t, f, cx, cy, contorno)
    d.text((ox, oy), t, font=f, fill=cor, stroke_width=contorno, stroke_fill=cor_c)


def relogio(fr: Image.Image, restante: float, total: float, ca: Any, alfa: float = 1.0) -> None:
    """O relógio de contagem regressiva no canto de cima, à direita (fica vermelho no fim)."""
    if alfa <= 0.01:
        return
    camada = Image.new("RGBA", fr.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(camada)
    cx, cy, r = W - 132, 252, 76
    frac = max(0.0, min(1.0, restante / max(1.0, total)))
    urgente = frac < 0.25
    cor = (255, 70, 70) if urgente else AMARELO
    d.ellipse([cx - r - 8, cy - r - 8, cx + r + 8, cy + r + 8], fill=TINTA + (int(225 * alfa),))
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(40, 26, 56, int(235 * alfa)))
    d.pieslice([cx - r + 6, cy - r + 6, cx + r - 6, cy + r - 6], -90, -90 + 360 * frac, fill=cor + (int(200 * alfa),))
    d.ellipse([cx - r * 0.62, cy - r * 0.62, cx + r * 0.62, cy + r * 0.62], fill=TINTA + (int(240 * alfa),))
    s = int(math.ceil(restante))
    txt = f"{s // 60}:{s % 60:02d}" if total >= 60 else f"{s}"
    _txt_meio(d, cx, cy, txt, _fonte(ca, 40 if total >= 60 else 54), (255, 255, 255, int(255 * alfa)))
    fr.alpha_composite(camada) if fr.mode == "RGBA" else fr.paste(camada, (0, 0), camada)


def lista_passos(fr: Image.Image, passos: list[str], feitos: int, atual: int, ca: Any, alfa: float = 1.0,
                 y0: float = 196) -> None:
    """A lista de passos no canto de cima, à esquerda: o feito ganha um ✓, o atual fica amarelo."""
    if not passos or alfa <= 0.01:
        return
    camada = Image.new("RGBA", fr.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(camada)
    f = _fonte(ca, 28)
    x0, lh = 34, 46
    larg = 46 + max(int(d.textlength(f"{i + 1}. {p}"[:26], font=f)) for i, p in enumerate(passos))
    larg = min(460, larg + 20)
    d.rounded_rectangle([x0 - 12, y0 - 14, x0 + larg, y0 + lh * len(passos) + 4], radius=18,
                        fill=(16, 10, 26, int(190 * alfa)))
    for i, p in enumerate(passos):
        y = y0 + i * lh
        feito, e_atual = i + 1 <= feitos, i + 1 == atual
        cor = AMARELO if e_atual else ((150, 230, 160) if feito else (210, 205, 225))
        cx = x0 + 14
        d.ellipse([cx - 13, y + 6, cx + 13, y + 32], outline=cor + (int(255 * alfa),), width=3,
                  fill=(cor + (int(255 * alfa),)) if feito else None)
        if feito:
            d.line([(cx - 7, y + 19), (cx - 2, y + 25), (cx + 8, y + 12)], fill=TINTA + (int(255 * alfa),), width=4)
        nome = f"{i + 1}. {p}"
        while d.textlength(nome, font=f) > larg - 50 and len(nome) > 6:
            nome = nome.rstrip("…")[:-1] + "…"
        d.text((x0 + 38, y + 3), nome, font=f, fill=cor + (int(255 * alfa),))
    fr.paste(camada, (0, 0), camada) if fr.mode != "RGBA" else fr.alpha_composite(camada)


def placa_passo(fr: Image.Image, n: int, nome: str, t: float, ca: Any, y: float = 590) -> None:
    """A placa grande "PASSO 2: NOME DO PASSO", que entra no começo da cena do passo e sai em ~1,9 s."""
    if t < 0 or t > 1.9:
        return
    import fabrica_anim as FA
    entra = FA.ease_out_back(min(1.0, t / 0.32))
    sai = 1.0 - max(0.0, (t - 1.5) / 0.4)
    a = max(0.0, min(1.0, sai))
    if a <= 0.01:
        return
    camada = Image.new("RGBA", (W, 300), (0, 0, 0, 0))
    d = ImageDraw.Draw(camada)
    f1, f2 = _fonte(ca, 46), _fonte(ca, 64)
    l1 = f"PASSO {n}" if n else "PASSO"
    l2 = (nome or "").upper()[:28]
    larg = max(d.textlength(l1, font=f1), d.textlength(l2, font=f2)) + 90
    larg = min(W - 60, larg)
    x0 = (W - larg) / 2
    d.rounded_rectangle([x0, 40, x0 + larg, 250], radius=34, fill=AMARELO + (245,), outline=TINTA + (255,), width=8)
    _txt_meio(d, W / 2, 98, l1, f1, TINTA)
    if l2:
        _txt_meio(d, W / 2, 182, l2, f2, TINTA)
    camada = camada.resize((max(1, int(W * entra)), max(1, int(300 * entra))), Image.BICUBIC) if entra < 0.999 \
        else camada
    if a < 0.999:
        camada.putalpha(camada.getchannel("A").point(lambda v: int(v * a)))
    fr.paste(camada, (int((W - camada.width) / 2), int(y - camada.height / 2)), camada)


def selo_emergencia(fr: Image.Image, numero: str, t: float, ca: Any) -> None:
    """O selo pequeno com o número de emergência certo (junto do último passo, quando o perigo é real)."""
    if not numero or t < 0.3:
        return
    a = min(1.0, (t - 0.3) / 0.3)
    camada = Image.new("RGBA", fr.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(camada)
    quem = EMERGENCIAS.get(numero, "")
    f1, f2 = _fonte(ca, 54), _fonte(ca, 26)
    x1, y0 = W - 40, 360
    larg = 250
    d.rounded_rectangle([x1 - larg, y0, x1, y0 + 120], radius=24, fill=(230, 40, 40, int(235 * a)),
                        outline=(255, 255, 255, int(255 * a)), width=5)
    _txt_meio(d, x1 - larg / 2, y0 + 46, numero, f1, (255, 255, 255, int(255 * a)))
    _txt_meio(d, x1 - larg / 2, y0 + 94, quem.upper(), f2, (255, 255, 255, int(255 * a)))
    fr.paste(camada, (0, 0), camada) if fr.mode != "RGBA" else fr.alpha_composite(camada)


def placar(fr: Image.Image, lados: list[str], pontos: tuple[int, int], acende: int | None, t: float, ca: Any,
           alfa: float = 1.0) -> None:
    """O placar do Quem ganha? em cima: os dois lados, cada um com a sua cor; quem pontuou acende."""
    if len(lados) < 2 or alfa <= 0.01:
        return
    camada = Image.new("RGBA", fr.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(camada)
    cores = ((70, 150, 255), (255, 90, 90))
    f, fn = _fonte(ca, 34), _fonte(ca, 66)
    y0, alt = 168, 120
    d.rounded_rectangle([40, y0, W - 40, y0 + alt], radius=28, fill=(14, 10, 24, int(215 * alfa)))
    for k in (0, 1):
        x0 = 60 if k == 0 else W / 2 + 10
        x1 = W / 2 - 10 if k == 0 else W - 60
        brilho = 1.0 if acende == k and 0 <= t < 1.2 and int(t * 6) % 2 == 0 else 0.0
        cor = tuple(min(255, int(c + (255 - c) * 0.5 * brilho)) for c in cores[k])
        d.rounded_rectangle([x0, y0 + 14, x1, y0 + alt - 14], radius=20, fill=cor + (int(235 * alfa),))
        nome = lados[k].upper()[:16]
        _txt_meio(d, (x0 + x1) / 2 + (-40 if k == 0 else 40), y0 + alt / 2, nome, f, (255, 255, 255, int(255 * alfa)),
                  3)
        _txt_meio(d, x1 - 46 if k == 0 else x0 + 46, y0 + alt / 2, str(pontos[k]), fn,
                  (255, 255, 255, int(255 * alfa)), 4)
    _txt_meio(d, W / 2, y0 + alt / 2, "x", _fonte(ca, 40), (255, 255, 255, int(255 * alfa)), 3)
    fr.paste(camada, (0, 0), camada) if fr.mode != "RGBA" else fr.alpha_composite(camada)


def com_hud(quadros: Iterator[Image.Image], c: Any, ca: Any, n: int) -> Iterator[Image.Image]:
    """Põe o que o formato mostra por cima dos quadros da cena (cada cena sabe o próprio estado em c.hud)."""
    hud = getattr(c, "hud", None) or {}
    if not hud:
        yield from quadros
        return
    fps = ca.fps
    for i, q in enumerate(quadros):
        t = i / fps
        fr = q if q.mode == "RGB" else q.convert("RGB")
        if hud.get("prazo_total"):
            restante = max(0.0, hud["prazo_total"] - (hud.get("t0", 0.0) + t) * hud.get("escala", 1.0))
            relogio(fr, restante, hud["prazo_total"], ca)
        if hud.get("passos"):
            lista_passos(fr, hud["passos"], hud.get("feitos", 0), hud.get("atual", 0), ca, y0=hud.get("y_lista", 196))
        if hud.get("placa"):
            placa_passo(fr, hud["placa"][0], hud["placa"][1], t, ca, hud.get("y_placa", 590))
        if hud.get("emergencia"):
            selo_emergencia(fr, hud["emergencia"], t, ca)
        if hud.get("lados"):
            pts = list(hud.get("pontos", (0, 0)))
            if hud.get("acende") is not None and t < 0.35:     # o ponto entra junto com o "+1" da rodada
                pts[hud["acende"]] = max(0, pts[hud["acende"]] - 1)
            placar(fr, hud["lados"], (pts[0], pts[1]), hud.get("acende"), t - 0.35, ca)
        yield fr


def preparar_hud(r: Any, total_cenas: int | None = None) -> None:
    """Calcula, cena a cena, o que o HUD mostra (antes de renderizar). Sem formato com HUD, não faz nada."""
    pl = plano(r)
    if pl.formato not in ("sobrevivencia", "construir", "quem_ganha"):
        return
    cenas = getattr(r, "cenas", []) or []
    dur_total = sum(max(0.0, getattr(c, "duracao", 0.0)) for c in cenas) or 1.0
    # o relógio anda no tempo do vídeo, mas "conta" o prazo inteiro até a saída (penúltima cena)
    fim_rel = sum(getattr(c, "duracao", 0.0) for c in cenas[:-1]) or dur_total
    escala = (pl.prazo_s / fim_rel) if pl.prazo_s and fim_rel else 1.0
    ultimo_passo = max(pl.passo_da_cena.values()) if pl.passo_da_cena else 0
    t0 = 0.0
    atual = 0
    for i, c in enumerate(cenas):
        hud: dict[str, Any] = {}
        livre = (i == 0 or i == len(cenas) - 1 or getattr(c, "apresentacao", False) or getattr(c, "pedido_fim", "")
                 or getattr(c, "lousa_abertura", False))       # o gancho (close + título), a abertura e o fim: limpos
        if livre and i not in pl.passo_da_cena:
            c.hud = {}
            t0 += max(0.0, getattr(c, "duracao", 0.0))
            continue
        if pl.formato == "sobrevivencia":
            if pl.prazo_s:
                hud.update(prazo_total=pl.prazo_s, t0=t0, escala=escala)
            if i in pl.passo_da_cena:
                atual = pl.passo_da_cena[i]
                nome = pl.passos[atual - 1] if 0 < atual <= len(pl.passos) else \
                    (getattr(c, "formato_info", {}) or {}).get("nome", "")
                hud["placa"] = (atual, nome)
                if pl.emergencia and atual == ultimo_passo:
                    hud["emergencia"] = pl.emergencia
            if pl.passos and atual:
                hud.update(passos=pl.passos, feitos=atual - 1 if i in pl.passo_da_cena else atual, atual=atual)
        elif pl.formato == "construir":
            if i in pl.passo_da_cena:
                atual = pl.passo_da_cena[i]
                info = getattr(c, "formato_info", {}) or {}
                nome = (pl.passos[atual - 1] if 0 < atual <= len(pl.passos) else "") or info.get("nome", "")
                hud["placa"] = (atual, nome)
                hud["y_placa"] = 330                       # em cima do telhado (a obra fica à vista)
            if pl.passos and atual:
                hud.update(passos=pl.passos, feitos=atual - 1 if i in pl.passo_da_cena else atual, atual=atual)
                if getattr(c, "anim", "") == "construir" or (getattr(c, "formato_info", None) or {}).get(
                        "tipo") == "construir":
                    hud["y_lista"] = Y_PISO + 70           # na obra, a lista fica na terra (o céu é da placa)
        elif pl.formato == "quem_ganha" and len(pl.lados) == 2:
            hud.update(lados=pl.lados, pontos=pl.placar.get(i, (0, 0)), acende=pl.pontuou.get(i))
        c.hud = hud
        t0 += max(0.0, getattr(c, "duracao", 0.0))


# ======================================================================
#  A tela dividida da rodada (Quem ganha?) e a obra em corte (Como construir)
# ======================================================================
def quadros_rodada(c: Any, n: int, ca: Any, lados: list[str], pontos: tuple[int, int], lado: int | None,
                   acao: str) -> Iterator[Image.Image]:
    """A tela dividida: o lado A em azul, o B em vermelho, cada um com o seu desenho; quem pontuou cresce."""
    import fabrica_anim as FA
    import fabrica_cenas as FC
    fps = ca.fps
    cores = ((28, 60, 120), (120, 30, 40))
    claros = ((70, 150, 255), (255, 90, 90))
    icones = []
    for k in (0, 1):
        nome = lados[k] if k < len(lados) else ("A" if k == 0 else "B")
        ach = FC._achar(nome, FC._T_ICONES)
        icones.append(ach[0][1] if ach else ("pessoa" if k == 0 else "predio"))
    f_acao = _fonte(ca, 54)
    for i in range(n):
        t = i / fps
        fr = Image.new("RGB", (W, H), (12, 10, 20))
        d = ImageDraw.Draw(fr, "RGBA")
        for k in (0, 1):
            x0 = 0 if k == 0 else W // 2
            d.rectangle([x0, 0, x0 + W // 2, H], fill=cores[k])
            # listras diagonais (dá movimento ao fundo)
            off = int(t * 60) % 80
            for j in range(-H, W, 80):
                d.line([(x0 + j + off, 0), (x0 + j + off + H, H)], fill=claros[k] + (26,), width=18)
        d.line([(W / 2, 0), (W / 2, H)], fill=(255, 255, 255, 200), width=10)
        for k in (0, 1):
            cx = W / 4 if k == 0 else 3 * W / 4
            ganhou = lado == k
            pulso = 1.0 + (0.14 * FA.ease_out_back(min(1.0, max(0.0, (t - 0.25) / 0.35))) if ganhou else 0.0)
            tam = int(300 * pulso)
            ic = FC.icone(icones[k], tam, int(t * 8) % 16)
            fr.paste(ic, (int(cx - tam / 2), int(H * 0.47 - tam / 2)), ic)
            f_nome = _fonte(ca, 50)
            _txt_meio(d, cx, H * 0.47 + 210, (lados[k] if k < len(lados) else "").upper()[:14], f_nome,
                      (255, 255, 255), 5)
            if ganhou and t > 0.35:
                a = min(1.0, (t - 0.35) / 0.25)
                _txt_meio(d, cx, H * 0.47 - 236, "+1", _fonte(ca, 110), (255, 214, 10, int(255 * a)), 7)
        if acao:                                       # o que aconteceu (embaixo do placar, longe da legenda)
            a = min(1.0, t / 0.3)
            _txt_meio(d, W / 2, 400, acao.upper()[:30], f_acao, (255, 255, 255, int(255 * a)), 6)
        yield fr


@lru_cache(maxsize=8)
def _sala_corte() -> Image.Image:
    """O cenário da obra visto em corte, como uma casa de bonecas: o céu, o telhado, as paredes cortadas, o piso
    e a terra embaixo (as peças de cada passo vão sendo colocadas dentro)."""
    im = Image.new("RGB", (W, H), (22, 18, 36))
    d = ImageDraw.Draw(im)
    for y in range(0, 480, 6):                                  # o céu (degradê)
        k = y / 480
        d.rectangle([0, y, W, y + 6], fill=(int(46 + 40 * k), int(58 + 50 * k), int(110 + 40 * k)))
    d.rectangle([0, Y_PISO, W, H], fill=(96, 64, 44))           # a terra
    for k, y in enumerate(range(Y_PISO + 40, H, 52)):
        d.line([(0, y), (W, y)], fill=(108, 74, 52), width=5)
        for x in range((k * 37) % 120, W, 120):
            d.ellipse([x, y + 14, x + 18, y + 26], fill=(84, 56, 38))
    x0, x1 = 70, W - 70
    d.polygon([(x0 - 40, Y_PAREDE), (W / 2, 300), (x1 + 40, Y_PAREDE)], fill=(176, 72, 66), outline=TINTA)
    d.line([(x0 - 40, Y_PAREDE), (W / 2, 300), (x1 + 40, Y_PAREDE)], fill=TINTA, width=10)
    d.rectangle([x0, Y_PAREDE, x1, Y_PISO], fill=(236, 222, 196), outline=TINTA, width=10)
    d.rectangle([x0 + 22, Y_PAREDE + 18, x1 - 22, Y_PISO - 34], fill=(248, 240, 222))
    for k in range(0, Y_PISO - Y_PAREDE, 34):                    # o corte (hachura nas paredes laterais)
        d.line([(x0 + 2, Y_PAREDE + k), (x0 + 20, Y_PAREDE + k + 18)], fill=(190, 170, 140), width=4)
        d.line([(x1 - 20, Y_PAREDE + k), (x1 - 2, Y_PAREDE + k + 18)], fill=(190, 170, 140), width=4)
    d.rectangle([x0, Y_PISO - 34, x1, Y_PISO], fill=(170, 116, 74), outline=TINTA, width=6)
    for x in range(x0 + 40, x1, 90):
        d.line([(x, Y_PISO - 34), (x, Y_PISO)], fill=(140, 92, 58), width=3)
    return im


Y_PAREDE, Y_PISO = 470, 1330
# onde cada peça entra (na ordem dos passos): a fileira de baixo dos lados, depois a de cima (o meio de baixo fica
# para quem está fazendo a obra, e o vão entre as fileiras é da legenda de uma palavra)
POS_PECAS = ((232, 1180), (848, 1180), (232, 640), (848, 640), (540, 640))
TAM_PECA = 240
ESC_OBRA, PERNA = 0.6, 106          # o tamanho de quem faz a obra e o comprimento das pernas (em escala 1)


def quadros_construir(c: Any, n: int, ca: Any, pecas: list[dict], quem: str, expr: str, env: list[float]
                      ) -> Iterator[Image.Image]:
    """A obra em corte: as peças dos passos anteriores paradas, a deste passo entrando com a etiqueta da medida e
    uma seta, e quem fala em pé no meio da obra."""
    import fabrica_anim as FA
    import fabrica_cenas as FC
    import fabrica_lab as FL
    fps = ca.fps
    base = _sala_corte()
    f_et = _fonte(ca, 38)
    icones: list[str] = []
    for p in pecas:
        ach = FC._achar(str(p.get("peca", "")), FC._T_ICONES)
        icones.append(ach[0][1] if ach else _PECAS_PADRAO.get(F.sem_acento(str(p.get("peca", ""))).lower().split(
            " ")[0] if p.get("peca") else "", "casa"))
    for i in range(n):
        t = i / fps
        fr = base.copy()
        d = ImageDraw.Draw(fr, "RGBA")
        for k, p in enumerate(pecas[-len(POS_PECAS):]):
            px, py = POS_PECAS[k]
            nova = k == min(len(pecas), len(POS_PECAS)) - 1
            e = FA.ease_out_back(min(1.0, max(0.0, (t - 0.2) / 0.45))) if nova else 1.0
            if e <= 0.01:
                continue
            tam = max(8, int(TAM_PECA * e))
            ic = FC.icone(icones[k] if k < len(icones) else "casa", tam, int(t * 8) % 16 if nova else 0)
            fr.paste(ic, (int(px - tam / 2), int(py - tam / 2 - (1 - min(1.0, e)) * 120)), ic)
            medida = str(p.get("medida") or "").strip()
            if medida and (not nova or t > 0.6):
                a = 1.0 if not nova else min(1.0, (t - 0.6) / 0.3)
                larg = d.textlength(medida, font=f_et) + 40
                tx, ty = px, py - TAM_PECA / 2 - 58
                cor = AMARELO if nova else (230, 226, 210)
                d.line([(tx, ty + 30), (px, py - TAM_PECA / 2 + 6)], fill=cor + (int(255 * a),), width=7)
                d.polygon([(px - 13, py - TAM_PECA / 2 - 6), (px + 13, py - TAM_PECA / 2 - 6),
                           (px, py - TAM_PECA / 2 + 14)], fill=cor + (int(255 * a),))
                d.rounded_rectangle([tx - larg / 2, ty - 30, tx + larg / 2, ty + 30], radius=16,
                                    fill=cor + (int(240 * a),), outline=TINTA + (int(255 * a),), width=4)
                _txt_meio(d, tx, ty, medida, f_et, TINTA + (int(255 * a),))
        if quem in ("P", "E", "N"):
            v = env[i] if i < len(env) else 0.0
            try:
                topo = FL.topo()                               # os pés no piso (na bancada as pernas ficam atrás)
                FL.colar(fr, quem, 540, t, expr or "feliz", FL.nivel_boca(v), False, "", "", esc=ESC_OBRA,
                         dy=(Y_PISO - 34 - topo) - PERNA * ESC_OBRA - 8 * v)
            except Exception:  # noqa: BLE001 — sem o personagem, a obra continua
                pass
        yield fr


_PECAS_PADRAO = {"parede": "predio", "muro": "predio", "porta": "casa", "alcapao": "casa", "escada": "predio",
                 "luz": "lampada", "lampada": "lampada", "fio": "raio", "cano": "gota", "agua": "gota",
                 "tunel": "montanha", "terra": "montanha", "janela": "casa", "teto": "casa", "piso": "casa",
                 "ar": "nuvem", "ventilacao": "nuvem", "tranca": "check", "segredo": "interrogacao"}


_ = (Path, Image)
