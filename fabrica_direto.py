#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
==================================================================
  FÁBRICA DARK — título e começo diretos (3.4.2)

  Pedido do Samuel: tirar o gancho e deixar só o título, direto, no vídeo e no título do YouTube. Nada de frase
  antes dos dois pontos ("Gelo PROIBIDO: e se a água nunca congelasse?" vira "E se a água nunca congelasse?") e o
  vídeo começa direto no assunto: a 1ª fala é o próprio título dito em voz alta.

  Liga e desliga em Ajustes › Geral › Título e começo ([roteiro] direto = sim | nao). Ligado:
    - no pedido para a IA, as regras do gancho viram as do começo direto (pedido_direto, guia_direto e REGRAS);
    - o título (fabrica_ia.ajustar_titulo e validar_titulo) sai sem a frase antes dos dois pontos e sem palavra
      em MAIÚSCULAS (as siglas, como DNA e SP, ficam);
    - os roteiros escritos antes da 3.4.2 ficam diretos na hora de gerar o vídeo (arrumar_arquivo): o TITULO, a
      1ª fala e o GANCHO do POST. Quando o assunto estava só na frase antes dos dois pontos ("PIMENTA arde: por
      que queima a sua boca?"), a IA reescreve ("Por que a pimenta queima a boca?"); sem IA, a Fábrica usa a
      linha BUSCA do POST ou só tira a frase.
  Desligado, tudo fica como na 3.4.1 (as regras do gancho).
==================================================================
"""
from __future__ import annotations

import re
from typing import Any

import fabrica as F

# ---------------------------------------------------------------- liga/desliga
_CACHE: dict[str, Any] = {"mt": None, "v": True}


def _ler(cfg: Any) -> tuple[bool, str]:
    """(direto, começo) do config: o passado ou o config.ini (guardado até o arquivo mudar)."""
    if cfg is not None:
        return cfg.b("roteiro", "direto", True), cfg.s("roteiro", "comeco", "explicando")
    mt = F.CONFIG_ARQ.stat().st_mtime if F.CONFIG_ARQ.exists() else 0.0
    if _CACHE["mt"] != mt:
        c = F.carregar_cfg()
        _CACHE.update(mt=mt, v=c.b("roteiro", "direto", True), c=c.s("roteiro", "comeco", "explicando"))
    return bool(_CACHE["v"]), str(_CACHE.get("c", "explicando"))


def ligado(cfg: Any = None) -> bool:
    """[roteiro] direto (padrão: sim). Sem cfg, lê o config.ini (guardado até o arquivo mudar).
    3.6: o começo "explicando" (sem gancho nenhum) também deixa o título e o começo diretos."""
    try:
        direto, com = _ler(cfg)
        return direto or _sem(com).startswith("explic")
    except Exception:  # noqa: BLE001 — na dúvida, o jeito novo
        return True


def comeco(cfg: Any = None) -> str:
    """3.6: [roteiro] comeco — "explicando" (padrão: já começa explicando, sem gancho; o tema fica claro aos poucos
    e a última fala recapitula com o tema do vídeo) ou "gancho" (a pergunta do título logo na 1ª fala)."""
    try:
        return "gancho" if _sem(_ler(cfg)[1]).startswith("ganch") else "explicando"
    except Exception:  # noqa: BLE001
        return "explicando"


def explicando(cfg: Any = None, modo: str = "") -> bool:
    """3.6: o vídeo começa explicando (sem gancho)? Nunca nas Histórias (a história tem o começo dela)."""
    return comeco(cfg) == "explicando" and not F.e_historia(modo)


# ---------------------------------------------------------------- palavras
_VAZIAS = {"o", "a", "os", "as", "um", "uma", "uns", "umas", "de", "da", "do", "das", "dos", "em", "no", "na", "nos",
           "nas", "que", "e", "se", "por", "porque", "para", "pra", "com", "sem", "ao", "aos", "como", "quando", "onde",
           "qual", "quais", "quem", "quanto", "quantos", "quanta", "quantas", "ela", "ele", "elas", "eles", "isso",
           "isto", "aquilo", "seu", "sua", "seus", "suas", "meu", "minha", "nosso", "nossa", "voce", "voces", "mais",
           "menos", "muito", "muita", "muitos", "muitas", "nunca", "sempre", "ja", "nao", "sim", "so", "ate", "foi",
           "era", "ser", "ter", "tem", "fica", "ficaria", "seria", "teria", "pode", "podia", "pudesse", "afinal",
           "agora", "entao", "mesmo", "mesma", "tudo", "todo", "toda", "todos", "todas", "inteiro", "inteira", "esse",
           "essa", "este", "esta", "aqui", "ali", "la", "dia", "vez", "coisa", "mas", "vai", "faz", "tao", "diz",
           "ver", "dar", "sai", "cai", "num", "numa", "teu", "tua", "via", "bem", "mal", "lhe", "nem", "pro", "pros",
           "pras", "cada", "vem", "sao", "esta", "estao", "isso"}
# palavras de efeito do gancho antigo: não dizem o assunto ("Gelo PROIBIDO", "Canudos SANGUINHO")
_EFEITO = {"proibido", "proibida", "secreto", "secreta", "parado", "parada", "bizarro", "bizarra", "chocante",
           "sinistro", "sinistra", "mortal", "impossivel", "perigoso", "perigosa", "sangrento", "sangrenta",
           "sanguinho", "misterioso", "misteriosa", "misterio", "assustador", "assustadora", "inacreditavel",
           "incrivel", "real", "verdade", "segredo", "maldito", "maldita", "estranho", "estranha", "louco", "louca",
           "absurdo", "absurda", "extremo", "extrema", "fatal", "oculto", "oculta", "perdido", "perdida",
           "escondido", "escondida", "gigante", "enorme", "monstro", "explosivo", "explosiva", "queimando", "ardendo",
           "arde", "faliu", "falido", "falida", "sumiu", "apagou", "acabou", "mentira", "falso", "falsa", "erro",
           "errado", "nojento", "nojenta", "assombrado", "assombrada", "amaldicoado", "amaldicoada", "viva", "vivo"}
_PERGUNTA = re.compile(r"(?i)^\W*(e\s+se|por\s*qu[eê]|como|o\s+que|qual|quais|quem|quando|onde|quant[oa]s?|"
                       r"d[aá]\s+pra|d[aá]\s+para|ser[aá]|existe|existem|do\s+que|de\s+que|pra\s+que|para\s+que)\b")
_RE_PREFIXO = re.compile(r"^(?P<antes>[^:\n]{2,60}?)\s*:\s+(?P<depois>\S.*)$", re.S)
# rótulos que podem vir antes de dois pontos sem ser gancho (nunca são tirados)
_ROTULOS = {"resposta curta", "resumindo", "resposta", "passo um", "passo dois", "passo tres", "rodada um",
            "rodada dois", "atencao", "fonte", "obs", "ex", "dica", "spoiler", "parte um", "parte dois"}


def _sem(s: str) -> str:
    return F.sem_acento(s or "").lower()


def palavras(t: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", _sem(re.sub(r"[*_]", "", t or "")))


def _fortes(t: str, sem_efeito: bool = True) -> list[str]:
    """As palavras que dizem o assunto (lua, terra, pimenta), sem as vazias e sem as de efeito."""
    return [w for w in palavras(t) if len(w) >= 3 and w not in _VAZIAS and not (sem_efeito and w in _EFEITO)]


def _mesma_raiz(a: str, b: str) -> bool:
    if a == b:
        return True
    if len(a) >= 5 and len(b) >= 5 and a[:5] == b[:5]:
        return True
    return (len(a) >= 4 and b.startswith(a)) or (len(b) >= 4 and a.startswith(b))


def tem_em_comum(a: str, b: str) -> bool:
    """As duas frases falam da mesma coisa? (uma palavra forte em comum, pela raiz)"""
    fb = _fortes(b)
    return any(_mesma_raiz(x, y) for x in _fortes(a) for y in fb)


# ---------------------------------------------------------------- a frase antes dos dois pontos
def separar(t: str) -> tuple[str, str] | None:
    """("Gelo PROIBIDO", "e se a água nunca congelasse?") — ou None quando não há gancho antes de dois pontos.
    Não conta: hora (10:30), rótulo ("Resposta curta:"), pergunta inteira antes dos dois pontos ("E se X: ...")
    ou frase comprida (mais de 6 palavras antes dos dois pontos)."""
    s = re.sub(r"\s+", " ", (t or "").strip())
    m = _RE_PREFIXO.match(s)
    if not m:
        return None
    antes, depois = m.group("antes").strip(" -–—*_\"“”"), m.group("depois").strip()
    n_antes = len(palavras(antes))
    if not 1 <= n_antes <= 6 or len(palavras(depois)) < 2:
        return None
    if re.search(r"\d$", antes) or _sem(antes).strip(" .!") in _ROTULOS or _PERGUNTA.match(antes):
        return None
    return antes, depois


def tem_prefixo(t: str) -> bool:
    return separar(t) is not None


def autossuficiente(depois: str, antes: str, referencia: str = "") -> bool:
    """O que vem depois dos dois pontos se entende sozinho? ("e se a água nunca congelasse?" sim; "por que queima
    a sua boca?" não: o assunto, a pimenta, estava antes dos dois pontos). `referencia`: o título (ou a 1ª fala)
    do vídeo — se o resto cita o assunto dele, serve."""
    if not palavras(depois):
        return False
    if re.match(r"(?i)\W*e\s+se\b", depois) and len(palavras(depois)) >= 4:
        return True                                  # "e se a água nunca congelasse?" já diz tudo
    assunto = _fortes(antes)
    if not assunto:
        return True                                  # antes dos dois pontos só tinha efeito ("PROIBIDO:")
    if tem_em_comum(antes, depois) or (referencia and tem_em_comum(referencia, depois)):
        return True
    conteudo = [w for w in palavras(depois) if len(w) >= 5 and w not in _VAZIAS]
    return len(conteudo) >= 3 and len(palavras(depois)) >= 6


def _maiuscula_inicial(t: str) -> str:
    t = t.strip()
    i = next((k for k, ch in enumerate(t) if ch.isalnum()), None)
    return t if i is None else t[:i] + t[i].upper() + t[i + 1:]


def _como_titulo_da_busca(busca: str) -> str:
    """'por que pimenta arde na boca' -> 'Por que pimenta arde na boca?' (só serve se for pergunta ou "e se")."""
    b = re.sub(r"\s+", " ", (busca or "").replace("#", " ")).strip().strip(".!?…")
    if len(palavras(b)) < 3 or not _PERGUNTA.match(b):
        return ""
    return _maiuscula_inicial(b) + "?"


_PRONOME = re.compile(r"(?i)\b(ela|ele|elas|eles|dela|dele|delas|deles|nela|nele|nelas|neles)\b")
_ARTIGO = {"ela": "a", "ele": "o", "elas": "as", "eles": "os", "dela": "da", "dele": "do", "delas": "das",
           "deles": "dos", "nela": "na", "nele": "no", "nelas": "nas", "neles": "nos"}


def _trocar_pronome(depois: str, antes: str, nomes: dict | None = None) -> str:
    """"e se ela parasse de girar?" + "Terra PARADA" -> "e se a Terra parasse de girar?" (vazio se não der).
    `nomes`: os nomes próprios da narração (com o roteiro): "REMELA" vira "remela", "Terra" continua "Terra"."""
    m = _PRONOME.search(depois)
    sujeito = next((w for w in re.findall(r"[A-Za-zÀ-ÿ0-9]+", antes) if _sem(w) in _fortes(antes)), "")
    if not m or not sujeito:
        return ""
    if nomes is not None:
        sujeito = nomes.get(_sem(sujeito)) or sujeito.lower()
    elif sujeito.isupper() and len(sujeito) > 1:
        sujeito = sujeito.lower()
    return depois[:m.start()] + f"{_ARTIGO[m.group(1).lower()]} {sujeito}" + depois[m.end():]


def resto_direto(t: str, referencia: str = "", nomes: dict | None = None) -> str:
    """O que vem depois dos dois pontos, quando ele se entende sozinho (com o pronome trocado pelo assunto, se
    precisar). Vazio quando o assunto ficaria de fora."""
    sep = separar(t)
    if not sep:
        return ""
    antes, depois = sep
    if _PRONOME.search(depois) and not tem_em_comum(antes, depois):
        trocado = _trocar_pronome(depois, antes, nomes)
        return _maiuscula_inicial(trocado) if trocado else ""
    return _maiuscula_inicial(depois) if autossuficiente(depois, antes, referencia) else ""


def sem_prefixo(t: str, busca: str = "", referencia: str = "", nomes: dict | None = None) -> str:
    """Tira a frase antes dos dois pontos. Se o resto perde o assunto, usa a BUSCA (quando é uma pergunta); sem
    ela, tira do mesmo jeito (é o que o Samuel pediu)."""
    sep = separar(t)
    if not sep:
        return t
    resto = resto_direto(t, referencia, nomes)
    if resto:
        return resto
    da_busca = _como_titulo_da_busca(busca)
    if da_busca:
        return da_busca
    return _maiuscula_inicial(sep[1])


def sem_maiusculas(t: str, nomes: dict[str, str], e_sigla: Any) -> str:
    """Palavra toda em MAIÚSCULAS volta ao normal (a sigla fica: DNA, SP, GTA; o nome próprio fica com a inicial
    maiúscula: MAPPIN -> Mappin)."""
    def troca(m: re.Match) -> str:
        w = m.group(0)
        if len(w) < 2 or not w.isupper() or e_sigla(w):
            return w
        return nomes.get(_sem(w)) or w.lower()
    return re.sub(r"[A-Za-zÀ-ÿ0-9]+", troca, t)


def tem_maiuscula(t: str, e_sigla: Any) -> bool:
    return any(len(w) >= 2 and w.isupper() and not e_sigla(w) for w in re.findall(r"[A-Za-zÀ-ÿ0-9]+", t or ""))


# ---------------------------------------------------------------- o pedido para a IA
REGRAS = """
REGRAS DO COMEÇO E DO TÍTULO (3.4.2 — a Fábrica acrescentou; valem mais do que tudo o que estiver escrito acima
sobre o gancho, o começo e o título)
- Sem gancho: nenhuma frase de efeito no começo e nenhuma frase antes de dois pontos. ERRADO: "Gelo PROIBIDO: e se a
  água nunca congelasse?". CERTO: "E se a água nunca congelasse?".
- TITULO: o assunto dito direto, numa pergunta ou numa frase simples que a pessoa entende sozinha, com até 50
  caracteres, sem # e sem "Você sabia". Nenhuma palavra em MAIÚSCULAS (só siglas, como DNA ou SP).
- [PRIMEIRA]
- A 2ª fala já começa a responder ou a contar (nos vídeos com os apresentadores, logo depois da apresentação que a
  Fábrica põe sozinha): nada de suspense nem promessa antes.
- No POST: GANCHO = a 1ª fala (sem os asteriscos) e TITULOS = 3 títulos diretos, nas mesmas regras do TITULO.
"""
PRIMEIRA_FALA = ("A 1ª fala é o próprio título dito em voz alta (pode completar com um detalhe), já no 1º segundo: "
                 "sem \"Olá\", sem vinheta,\n  sem \"neste vídeo\", sem \"Você sabia\" e sem dois pontos.")
PRIMEIRA_HISTORIA = ("A 1ª frase já conta quem é o personagem e o que ele quer (ou o problema dele), direto, sem "
                     "frase de efeito\n  antes e sem dois pontos.")


# 3.6: o começo sem gancho (já explicando) e a recapitulação no fim
PRIMEIRA_EXPLICANDO = (
    "COMEÇO SEM GANCHO: a 1ª fala já começa EXPLICANDO, com um fato concreto ou uma cena do dia a dia que faz parte\n"
    "  da resposta (\"Quando você corta uma cebola, ela solta um gás que sobe até o seu olho.\"). Nada de pergunta,\n"
    "  de anunciar o tema, de \"Olá\", de \"neste vídeo\", de \"Você sabia\" nem de dois pontos. NÃO comece dizendo o\n"
    "  título: quem assiste vai percebendo do que se trata a cada fala (se o exemplo de roteiro acima começa com a\n"
    "  pergunta, NÃO copie esse começo).")
SEGUNDA_EXPLICANDO = (
    "Cada fala acrescenta um pedaço novo da explicação, em ordem, e o assunto vai ficando claro aos poucos; nada\n"
    "  de suspense vazio nem promessa (\"você não vai acreditar\").")
RECAPITULACAO = (
    "RECAPITULAÇÃO NO FIM: a última fala do roteiro (o pedido de seguir a Fábrica põe sozinha) começa com\n"
    "  \"Então\" e diz o tema do vídeo com todas as letras (a pergunta do título) junto com a resposta em uma frase\n"
    "  curta (\"Então, por que a cebola faz chorar? Porque o gás dela vira um ácido fraquinho quando encosta no seu\n"
    "  olho.\").")
POST_EXPLICANDO = ("No POST: GANCHO = a pergunta do título (para a legenda do post) e TITULOS = 3 títulos diretos, nas "
                   "mesmas regras do TITULO.")


def regras(modo: str = "", cfg: Any = None) -> str:
    if explicando(cfg, modo):                    # 3.6: já começa explicando e recapitula no fim
        txt = REGRAS.replace("[PRIMEIRA]", PRIMEIRA_EXPLICANDO)
        txt = txt.replace('- A 2ª fala já começa a responder ou a contar (nos vídeos com os apresentadores, logo depois da '
                          'apresentação que a\n  Fábrica põe sozinha): nada de suspense nem promessa antes.',
                          "- " + SEGUNDA_EXPLICANDO + "\n- " + RECAPITULACAO)
        txt = txt.replace("- No POST: GANCHO = a 1ª fala (sem os asteriscos) e TITULOS = 3 títulos diretos, nas mesmas "
                          "regras do TITULO.", "- " + POST_EXPLICANDO)
        return txt.replace("REGRAS DO COMEÇO E DO TÍTULO (3.4.2 —", "REGRAS DO COMEÇO E DO TÍTULO (3.6 —")
    return REGRAS.replace("[PRIMEIRA]", PRIMEIRA_HISTORIA if F.e_historia(modo) else PRIMEIRA_FALA)


def tem_recapitulacao(texto_fim: str, titulo: str) -> bool:
    """3.6: a fala do fim diz o tema do vídeo (metade das palavras fortes do título)?"""
    pal_t = set(_fortes(titulo))
    if not pal_t:
        return True
    pal_f = set(_fortes(texto_fim, sem_efeito=False))
    return sum(1 for w in pal_t if any(_mesma_raiz(w, x) for x in pal_f)) / len(pal_t) >= 0.5


# (como está no pedido padrão, como fica com o começo direto). Só troca o que estiver igual ao padrão: um pedido
# editado pela pessoa fica como está, e o bloco REGRAS do fim vale mais.
TROCAS_PEDIDO = (
    # Fatos (PROMPT_PARA_IA.txt)
    ('1. GANCHO (cena 1): o fato mais estranho da história, em até 12 palavras, dito logo no primeiro segundo.\n'
     '   As DUAS PRIMEIRAS PALAVRAS levam o assunto e o impacto ("Mappin faliu...", "Smog tóxico..."). Nunca comece\n'
     '   com "Você sabia", "Olha", "Hoje", "Gente" ou "Então". Abra algo que parece impossível e que só se resolve\n'
     '   no fim.',
     '1. COMEÇO DIRETO (cena 1): o título dito direto, em até 16 palavras, logo no primeiro segundo: o assunto e o\n'
     '   fato principal numa frase simples ("O Mappin, a loja mais famosa de São Paulo, fechou de um dia para o\n'
     '   outro."). Nada antes: sem frase de efeito, sem dois pontos, sem "Você sabia", "Olha", "Hoje", "Gente" ou\n'
     '   "Então".'),
    ('2. PROMESSA + CONTEXTO: comece a cena 2 com meia frase que aumenta a aposta e promete a resposta, com\n'
     '   palavras suas e diferentes a cada vídeo; depois, o contexto (1 ou 2 cenas): quem, onde e quando.',
     '2. CONTEXTO (1 ou 2 cenas): quem, onde e quando, direto, sem anunciar o que vem depois.'),
    ('TITULO: até 50 caracteres, sem #, sem "Você sabia", começando pelo tema com duas palavras fortes e com UMA\n'
     '        palavra-chave em MAIÚSCULAS (ex.: "Mappin FALIU: o fim de um gigante de São Paulo")',
     'TITULO: o assunto dito direto, numa pergunta ou frase simples, com até 50 caracteres, sem #, sem "Você\n'
     '        sabia", sem frase antes de dois pontos e sem palavra em MAIÚSCULAS (ex.: "Por que o Mappin faliu?")'),
    ('GANCHO: uma frase curta com o tema e as duas palavras fortes do vídeo (nunca "Você sabia"), até 12 palavras',
     'GANCHO: a 1ª frase do vídeo (o título dito direto), sem os asteriscos e sem dois pontos'),
    ('TITULO: Mappin FALIU: o fim de um gigante de São Paulo\n', 'TITULO: Por que o Mappin faliu?\n'),
    ('Mappin falido: a loja mais famosa de São Paulo *fechou* de um dia para o outro.',
     'O Mappin, a loja mais famosa de São Paulo, *fechou* de um dia para o outro.'),
    ('E como uma loja de quase oitenta e seis anos *some* assim? Em mil novecentos e noventa e nove, ela apagou as luzes.',
     'Em mil novecentos e noventa e nove, depois de quase oitenta e seis anos, ela *apagou* as luzes.'),
    ('GANCHO: Mappin falido: o fim da loja mais famosa de São Paulo',
     'GANCHO: O Mappin, a loja mais famosa de São Paulo, fechou de um dia para o outro.'),
    ('TITULOS: Mappin FALIU: o fim de um gigante de São Paulo | Mappin falido: o que deu ERRADO? | O dia em que o '
     'Mappin APAGOU',
     'TITULOS: Por que o Mappin faliu? | O fim do Mappin, a loja mais famosa de SP | O dia em que o Mappin apagou '
     'as luzes'),
    # E se...? (PROMPT_E_SE.txt) e os formatos do Minuto Periódico, que são feitos a partir dele
    ('1. GANCHO (cena 1, no laboratório): DUAS PALAVRAS FORTES + a pergunta do vídeo, em até 12 palavras, já no\n'
     '   primeiro segundo ("Terra parada: e se ela parasse de girar por um segundo?"). As duas primeiras palavras\n'
     '   levam o assunto e o impacto; nunca comece com "E se", "Você sabia", "Olha", "Hoje" ou "Gente".',
     '1. A PERGUNTA (cena 1, no laboratório): a pergunta do vídeo dita direto, igual ao título, já no primeiro\n'
     '   segundo ("E se a Terra parasse de girar por um segundo?"). Nada antes dela: sem frase de efeito, sem dois\n'
     '   pontos, sem "Você sabia", "Olha", "Hoje" ou "Gente".'),
    ('TITULO: até 50 caracteres, sem #, com UMA palavra-chave em MAIÚSCULAS, começando pelas duas palavras fortes\n',
     'TITULO: a pergunta do vídeo dita direto, com até 50 caracteres, sem #, sem frase antes de dois pontos e\n'
     '        sem palavra em MAIÚSCULAS\n'),
    ('(ex.: "Terra PARADA: e se ela parasse de girar?")', '(ex.: "E se a Terra parasse de girar?")'),
    ('(ex.: "REMELA no olho: do que ela é feita?")', '(ex.: "Do que a remela do olho é feita?")'),
    ('(ex.: "Quarto SECRETO: dá pra esconder atrás do armário?")', '(ex.: "Dá pra esconder um quarto atrás do armário?")'),
    ('(ex.: "Presos x CADEIA: quem ganha?")', '(ex.: "Quem ganha entre os presos e a cadeia?")'),
    ('(ex.: "ELEVADOR parado no apagão: e agora?")', '(ex.: "E se você ficasse preso no elevador no apagão?")'),
    ('GANCHO: as duas palavras fortes + a pergunta do vídeo, com até 12 palavras (nunca "Você sabia")',
     'GANCHO: a 1ª fala do vídeo (a pergunta do título dita direto), sem os asteriscos e sem dois pontos'),
    ('"E se o SOL apagasse por um minuto?"', '"E se o Sol apagasse por um minuto?"'),
    ('TITULO: Terra PARADA: e se ela parasse de girar?', 'TITULO: E se a Terra parasse de girar?'),
    ('P: Terra parada: e se ela parasse de girar, só por *um* segundo?',
     'P: E se a Terra parasse de girar, só por *um* segundo?'),
    ('1. GANCHO (cena 1, no laboratório): DUAS PALAVRAS FORTES + a pergunta do dia a dia, em até 12 palavras\n'
     '   ("Remela no olho: do que ela é feita?"). Nunca comece com "Você sabia", "Olha", "Hoje" ou "Gente".',
     '1. A PERGUNTA (cena 1, no laboratório): a pergunta do dia a dia dita direto, igual ao título, em até 12\n'
     '   palavras ("Do que a remela do olho é feita?"). Nada antes dela: sem frase de efeito, sem dois pontos, sem\n'
     '   "Você sabia", "Olha", "Hoje" ou "Gente".'),
    ('1. GANCHO (cena 1, no laboratório): DUAS PALAVRAS FORTES + o desafio, em até 12 palavras ("Quarto SECRETO: dá\n'
     '   pra esconder um atrás do armário?").',
     '1. O DESAFIO (cena 1, no laboratório): o desafio dito direto, igual ao título, em até 12 palavras ("Dá pra\n'
     '   esconder um quarto atrás do armário?"), sem frase de efeito e sem dois pontos.'),
    ('1. GANCHO (cena 1, no laboratório): DUAS PALAVRAS FORTES + o duelo, em até 12 palavras ("Presos x CADEIA: quem\n'
     '   ganha?").',
     '1. O DUELO (cena 1, no laboratório): o duelo dito direto, igual ao título, em até 12 palavras ("Quem ganha\n'
     '   entre os presos e a cadeia?"), sem frase de efeito e sem dois pontos.'),
    ('1. GANCHO (cena 1): a primeira fala já põe você DENTRO da cena, com um detalhe bem brasileiro, em até 12 palavras\n'
     '   ("Elevador PARADO no apagão: você tem uns dez minutos de ar?"). Use "E se você..." ou comece no meio da ação.',
     '1. A SITUAÇÃO (cena 1): a primeira fala diz a situação direto, igual ao título, com um detalhe bem brasileiro,\n'
     '   em até 12 palavras ("E se você ficasse preso no elevador no apagão?"), sem frase de efeito e sem dois pontos.'),
    ('TITULO: REMELA no olho: do que ela é feita?', 'TITULO: Do que a remela do olho é feita?'),
    ('P: Remela no olho: do que ela é *feita*, afinal?', 'P: Do que é *feita* a remela do olho, afinal?'),
    ('TITULO: Quarto SECRETO: dá pra esconder atrás do armário?', 'TITULO: Dá pra esconder um quarto atrás do armário?'),
    ('P: Quarto secreto: dá pra esconder um inteiro atrás do *armário*?',
     'P: Dá pra esconder um quarto inteiro atrás do *armário*?'),
    ('TITULO: Presos x CADEIA: quem ganha?', 'TITULO: Quem ganha entre os presos e a cadeia?'),
    ('P: Presos contra a cadeia: quem *ganha* essa?', 'P: Quem *ganha* entre os presos e a cadeia?'),
    ('TITULO: ELEVADOR parado no apagão: e agora?', 'TITULO: E se você ficasse preso no elevador no apagão?'),
    ('E: Elevador parado no apagão, entre dois *andares*. E agora?',
     'E: E se você ficasse preso no elevador no apagão, entre dois *andares*?'),
    # Histórias (PROMPT_HISTORIA.txt)
    ('1. GANCHO (1ª frase, até 12 palavras): o personagem e o desejo ou o problema dele, já no primeiro segundo.',
     '1. COMEÇO DIRETO (1ª frase, até 12 palavras): o personagem e o desejo ou o problema dele, já no primeiro\n'
     '   segundo, sem frase de efeito antes e sem dois pontos.'),
    ('TITULO: título curto (até 50 caracteres, UMA palavra-chave em MAIÚSCULAS)',
     'TITULO: título curto e direto (até 50 caracteres, sem frase antes de dois pontos e sem palavra em MAIÚSCULAS)'),
    ('TITULO: O cachorro que ESPERAVA na estação', 'TITULO: O cachorro que esperava na estação'),
    # o bloco "REGRAS DA 3.3" (vai no fim dos pedidos antigos que a pessoa editou)
    ('- As duas primeiras palavras faladas levam o assunto e o impacto. Nada de "Você sabia", "Olha", "Hoje" ou "Então".',
     '- A 1ª fala vai direto ao assunto (o título dito direto). Nada de "Você sabia", "Olha", "Hoje" ou "Então".'),
    ('- TITULO: até 50 caracteres, sem # e sem "Você sabia", com UMA palavra-chave em MAIÚSCULAS.',
     '- TITULO: até 50 caracteres, sem # e sem "Você sabia", direto, sem frase antes de dois pontos e sem palavra em '
     'MAIÚSCULAS.'),
)

# os blocos [ROTEIRO] e [TITULO] do GUIA_DE_VIRALIZACAO.txt (só as linhas iguais às do padrão)
TROCAS_GUIA = (
    ('- As duas primeiras palavras faladas levam o assunto e o impacto ("Terra parada...", "Smog tóxico...").',
     '- A 1ª fala é o título dito direto ("E se a Terra parasse de girar?"), sem frase de efeito antes.'),
    ('- O gancho abre com algo que parece impossível e deixa claro por que vale ficar até o fim.',
     '- O começo vai direto ao assunto: a pergunta ou o fato do título, sem suspense nem promessa antes.'),
    ('- Depois do gancho, pare de anunciar e mostre:', '- Depois da 1ª fala, pare de anunciar e mostre:'),
    ('- Até 50 caracteres, sem # e sem "Você sabia". Começa pelo tema, com duas palavras fortes.',
     '- Até 50 caracteres, sem # e sem "Você sabia". Diz direto do que é o vídeo: uma pergunta ou uma frase\n'
     '  simples que a pessoa entende sozinha ("E se a água nunca congelasse?", "Por que a pimenta queima a boca?").'),
    ('- Uma palavra-chave em MAIÚSCULAS (no máximo duas seguidas), nunca o título inteiro.',
     '- Nada de frase de efeito antes de dois pontos ("Gelo PROIBIDO: ...") e nenhuma palavra em MAIÚSCULAS (só\n'
     '  siglas, como DNA).'),
)


def pedido_direto(texto: str) -> str:
    for velho, novo in TROCAS_PEDIDO + TROCAS_GUIA:
        texto = texto.replace(velho, novo)
    return texto


def guia_direto(bloco: str) -> str:
    for velho, novo in TROCAS_GUIA:
        bloco = bloco.replace(velho, novo)
    return bloco


REGRA_TITULO_IA = ("Diga direto do que é o vídeo, numa pergunta ou frase simples que a pessoa entende sozinha; sem "
                   "frase de efeito antes de dois pontos; nenhuma palavra em MAIÚSCULAS (só siglas, como DNA); sem # e "
                   "sem \"Você sabia\"")


# ---------------------------------------------------------------- os roteiros de antes da 3.4.2
def _indices(linhas: list[str]) -> tuple[int | None, int | None, int | None]:
    """(linha do TITULO, linha da 1ª fala, linha do GANCHO do POST)."""
    i_tit = i_fala = i_ganc = None
    viu_cena = no_post = False
    for i, li in enumerate(linhas):
        s = li.strip()
        if not s:
            continue
        if re.match(r"(?i)^\s*[*_]*post[*_]*\s*:", s):
            no_post = True
            continue
        if no_post:
            if i_ganc is None and re.match(r"(?i)^\s*gancho\s*:", s):
                i_ganc = i
            continue
        if not viu_cena:
            if i_tit is None and re.match(r"(?i)^\s*[*#_ ]*t[ií]tulo\s*[*_]*\s*:", s):
                i_tit = i
            if s.startswith(">"):
                viu_cena = True
            continue
        if i_fala is None and not s.startswith((">", "@", "//", "#")):
            i_fala = i
    return i_tit, i_fala, i_ganc


def _valor(li: str) -> str:
    return li.split(":", 1)[1].strip() if ":" in li else li.strip()


def _marcar_chave(fala: str, antiga: str) -> str:
    """A fala nova com UMA palavra entre *asteriscos* (a da fala antiga, se ela continuar lá)."""
    if "*" in fala:
        return fala
    m = re.search(r"\*([^*]+)\*", antiga or "")
    if m and re.search(r"(?i)\b" + re.escape(m.group(1)) + r"\b", fala):
        return re.sub(r"(?i)\b(" + re.escape(m.group(1)) + r")\b", r"*\1*", fala, count=1)
    ws = [w for w in re.findall(r"[A-Za-zÀ-ÿ]+", fala) if _sem(w) not in _VAZIAS]
    if not ws:
        return fala
    alvo = max(ws, key=len)
    return re.sub(r"\b(" + re.escape(alvo) + r")\b", r"*\1*", fala, count=1)


def _fala_valida(nova: str, antiga: str, titulo: str) -> bool:
    n = len(palavras(nova))
    return (3 <= n <= 22 and ":" not in nova and not tem_prefixo(nova)
            and (tem_em_comum(nova, antiga) or tem_em_comum(nova, titulo)))


def _titulo_valido(novo: str, antigo: str, fala: str) -> bool:
    import fabrica_ia as IA
    return (8 <= len(novo) <= IA.TITULO_MAX and not tem_prefixo(novo) and "#" not in novo
            and (tem_em_comum(novo, antigo + " " + fala) or tem_em_comum(novo, re.sub(r":", " ", antigo))))


def pela_ia(titulo: str, fala: str, contexto: str, cfg: Any) -> dict[str, str]:
    """A IA deixa direto o título e a 1ª fala (uma chamada só). Devolve {"titulo": ..., "fala": ...} (pode vir vazio)."""
    import fabrica_ia as IA
    pedido = (
        "Deixe DIRETOS o título e a 1ª fala de um vídeo curto, em português do Brasil.\n"
        f"Título: até {IA.TITULO_MAX} caracteres. {REGRA_TITULO_IA}.\n"
        "1ª fala: é o título dito em voz alta, direto, com o mesmo assunto e os mesmos fatos da fala atual (não "
        "invente nada); até 16 palavras; sem dois pontos; marque UMA palavra-chave entre *asteriscos*.\n"
        "Exemplo: título \"Gelo PROIBIDO: e se a água nunca congelasse?\" vira \"E se a água nunca congelasse?\"; "
        "fala \"Gelo proibido: e se a água nunca mais pudesse *congelar*?\" vira \"E se a água nunca mais pudesse "
        "*congelar*?\".\n"
        'Responda só com JSON: {"titulo": "...", "fala": "..."}\n\n'
        f"Título atual: {titulo}\n1ª fala atual: {fala}\n"
        + (f"O que o vídeo conta depois: {contexto[:500]}\n" if contexto else ""))
    d = IA._bloco_json(IA.chamar_ia(pedido, cfg, json_saida=True, max_tokens=300))
    if not isinstance(d, dict):
        return {}
    return {k: re.sub(r"\s+", " ", F.remover_emojis(str(d.get(k) or ""))).strip().strip("\"“”") for k in ("titulo", "fala")}


def arrumar_texto(texto: str, cfg: Any = None, usar_ia: bool | None = None, falas_gravadas: bool = False,
                  nome: str = "roteiro") -> tuple[str, list[str]]:
    """Deixa direto o TITULO, a 1ª fala e o GANCHO do POST de um roteiro. Devolve (texto, o que mudou); sem
    mudança, devolve o texto igual e a lista vazia. `falas_gravadas` (narração gravada por você): a fala fica."""
    cfg = cfg or F.carregar_cfg()
    if not ligado(cfg):
        return texto, []
    import fabrica_ia as IA
    nl = "\r\n" if "\r\n" in texto else "\n"
    linhas = texto.replace("\r\n", "\n").split("\n")
    i_tit, i_fala, i_ganc = _indices(linhas)
    if i_tit is None:
        return texto, []
    titulo = _valor(linhas[i_tit])
    pref, fala = "", ""
    if i_fala is not None and not falas_gravadas:
        import fabrica_elenco as FE
        li = linhas[i_fala]
        m = FE.RE_FALA.match(li)                        # "P: ...", "Narrador: ..." (quem fala fica)
        if m:
            pref, fala = li[:m.start(4)], m.group(4).strip()
        else:
            pref, fala = re.match(r"^\s*", li).group(0), li.strip()
    try:
        r = F.ler_roteiro_texto(texto, nome)
    except Exception:  # noqa: BLE001
        r = None
    nomes, siglas = IA._nomes_e_siglas(r)
    e_sigla = lambda w: IA._e_sigla(w, siglas)            # noqa: E731
    precisa_tit = tem_prefixo(titulo) or tem_maiuscula(titulo, e_sigla)
    precisa_fala = bool(fala) and tem_prefixo(fala)
    if not precisa_tit and not precisa_fala:
        return texto, []
    novo_tit, nova_fala = titulo, fala
    if usar_ia is None:
        usar_ia = IA.automatica(cfg)
    if usar_ia:
        contexto = " ".join((c.texto or "").replace("*", "") for c in (r.cenas[1:4] if r else []))
        try:
            d = pela_ia(titulo, fala, contexto, cfg)
            t_ia = IA.ajustar_titulo(d.get("titulo", ""), r) if d.get("titulo") else ""
            if precisa_tit and t_ia and _titulo_valido(t_ia, titulo, fala):
                novo_tit = t_ia
            f_ia = d.get("fala", "")
            if fala and f_ia and _fala_valida(f_ia, fala, novo_tit) and \
                    (precisa_fala or not tem_em_comum(fala, novo_tit)):
                nova_fala = _marcar_chave(f_ia, fala)
        except Exception as e:  # noqa: BLE001 — sem a IA, as regras de sempre
            F.registrar_falha("título direto (IA)", e)
    busca = ""
    if r is not None:
        try:
            busca = IA.campos_do_roteiro(r).get("busca", "")
        except Exception:  # noqa: BLE001
            busca = ""
    if novo_tit == titulo:
        novo_tit = sem_prefixo(titulo, busca, fala, nomes if r is not None else None)
    novo_tit = IA.ajustar_titulo(novo_tit, r) or novo_tit
    if nova_fala and tem_prefixo(nova_fala):
        sep = separar(nova_fala)
        resto = resto_direto(nova_fala, novo_tit, nomes if r is not None else None)
        if resto:
            nova_fala = _marcar_chave(resto, fala)
        elif sep and _PERGUNTA.match(novo_tit or "") and not explicando(cfg, getattr(r, "modo", "")):
            nova_fala = _marcar_chave(novo_tit, fala)          # a pergunta do título, dita direto
        elif sep:
            nova_fala = _marcar_chave(_maiuscula_inicial(sep[1]), fala)
    avisos: list[str] = []
    if novo_tit and novo_tit != titulo:
        linhas[i_tit] = f"TITULO: {novo_tit}"
        avisos.append(f"título direto: \"{titulo}\" -> \"{novo_tit}\"")
    if fala and nova_fala and nova_fala != fala and i_fala is not None:
        linhas[i_fala] = f"{pref}{nova_fala}"
        avisos.append(f"1ª fala direta: \"{fala.replace('*', '')}\" -> \"{nova_fala.replace('*', '')}\"")
        if i_ganc is not None and not explicando(cfg, getattr(r, "modo", "")):
            linhas[i_ganc] = "GANCHO: " + nova_fala.replace("*", "")
    if i_ganc is not None and explicando(cfg, getattr(r, "modo", "")) and novo_tit:
        g = _valor(linhas[i_ganc])                    # 3.6: começando explicando, o GANCHO do post é o título direto
        if g and tem_prefixo(g) and g != novo_tit:
            linhas[i_ganc] = "GANCHO: " + novo_tit
            avisos.append(f"gancho do post direto: \"{g}\" -> \"{novo_tit}\"")
    if not avisos:
        return texto, []
    linhas.insert(i_tit + 1, "// revisão: 3.4.2 — título e começo diretos (sem gancho)")
    return nl.join(linhas), avisos


def arrumar_arquivo(arq: Any, cfg: Any = None, falas_gravadas: bool = False) -> tuple[list[str], str]:
    """Na hora de gerar: o roteiro de antes da 3.4.2 fica direto (e o arquivo é atualizado). Devolve (o que mudou,
    o texto novo); sem mudança, ([], "")."""
    texto = F.ler_texto(arq)
    novo, avisos = arrumar_texto(texto, cfg, falas_gravadas=falas_gravadas, nome=getattr(arq, "stem", "roteiro"))
    if not avisos:
        return [], ""
    try:
        arq.write_text(novo, encoding="utf-8")
    except OSError as e:
        avisos.append(f"não consegui atualizar o arquivo do roteiro ({e}); o vídeo sai direto mesmo assim")
    return avisos, novo
