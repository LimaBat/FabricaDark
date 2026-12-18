#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
==================================================================
  FÁBRICA DARK — ideias e roteiros com IA
  Gera listas de temas e escreve roteiros no formato da Fábrica com:
    - Google Gemini (chave grátis no AI Studio)
    - Anthropic Claude (chave da API)
    - qualquer serviço compatível com a API da OpenAI (Groq, OpenRouter, servidor próprio...)
    - ou no modo manual: o programa copia o pedido e você cola no chat de qualquer IA.
  O banco de ideias fica em temas.json (na pasta da Fábrica).
==================================================================
"""
from __future__ import annotations

import json
import random
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

import fabrica as F
import fabrica_fontes as FT

ARQ_TEMAS = F.BASE / "temas.json"
ARQ_MODELO_GEMINI = F.P_CACHE / "ia_gemini_modelo.json"
ARQ_MODELO_OPENAI = F.P_CACHE / "ia_openai_modelo.json"
# modelo escolhido sozinho num serviço compatível com OpenAI (o 1º que existir na lista do serviço)
PREFERIDOS_OPENAI = ("openai/gpt-oss-120b", "qwen/qwen3.6-27b", "moonshotai/kimi-k2-instruct", "llama-3.3-70b-versatile",
                     "openai/gpt-oss-20b", "gpt-4.1-mini", "gpt-4o-mini", "deepseek-chat")
_NAO_CONVERSA = ("whisper", "tts", "embed", "guard", "moderation", "safeguard", "image", "vision", "audio", "speech",
                 "playai", "compound", "rerank", "transcrib", "dall-e")
_LOCAL = threading.local()            # quem respondeu o último pedido (nesta thread)

PROVEDORES = {"manual": "Manual (copiar e colar)", "gemini": "Google Gemini", "claude": "Anthropic Claude",
              "openai": "Compatível com OpenAI"}
SITES_IA = {"Claude": "https://claude.ai/new", "ChatGPT": "https://chatgpt.com/", "Gemini": "https://gemini.google.com/app"}
STATUS_TEMA = ("ideia", "roteiro", "video", "postado")

SERIES_PADRAO = [
    ("Arquivo Perdido", "marcas, lojas, empresas e lugares que sumiram"),
    ("Mistérios do Brasil", "casos reais que nunca foram explicados"),
    ("Lugares Proibidos", "lugares abandonados, isolados ou de acesso proibido"),
    ("Aconteceu de Verdade", "fatos históricos que parecem mentira"),
]

# (título, série, gancho, por que prende)
TEMAS_INICIAIS = [
    ("O dia em que o Mappin acabou", "Arquivo Perdido",
     "Em 1999, a loja mais famosa de São Paulo apagou as luzes para sempre.",
     "nostalgia de quem viveu + mistério de como um gigante quebrou"),
    ("Fordlândia: a cidade de Ford na Amazônia", "Arquivo Perdido",
     "O homem mais rico do mundo construiu uma cidade americana no meio da Amazônia.",
     "contraste absurdo e um fracasso que pouca gente conhece"),
    ("A queda da Varig", "Arquivo Perdido",
     "Ela já foi a maior companhia aérea do Brasil. E sumiu quase da noite para o dia.",
     "marca que todo mundo lembra e um fim cheio de dívidas"),
    ("Mesbla: o império que sumiu", "Arquivo Perdido",
     "Ela foi uma das maiores lojas do Brasil. Hoje quase ninguém lembra o nome.",
     "nostalgia dos anos 80 e 90 e a pergunta: o que deu errado?"),
    ("Atafona: a cidade que o mar está engolindo", "Arquivo Perdido",
     "Nessa cidade do Rio, o mar está engolindo as casas, uma por uma.",
     "imagens fortes de ruínas na areia e um processo que continua"),
    ("O ET de Varginha", "Mistérios do Brasil",
     "Em janeiro de 1996, três garotas juraram ter visto uma criatura em Varginha.",
     "o caso de OVNI mais famoso do Brasil, com versões que até hoje brigam"),
    ("Operação Prato: as luzes do Pará", "Mistérios do Brasil",
     "Em 1977, a Aeronáutica investigou luzes que atacavam pessoas no Pará.",
     "investigação militar real com relatórios e fotos"),
    ("O caso das máscaras de chumbo", "Mistérios do Brasil",
     "Dois homens foram achados mortos num morro de Niterói, usando máscaras de chumbo.",
     "detalhes bizarros e um bilhete misterioso que nunca foi decifrado"),
    ("O OVNI fotografado na Ilha da Trindade", "Mistérios do Brasil",
     "Em 1958, um fotógrafo registrou um objeto voando sobre uma ilha da Marinha.",
     "fotos famosas no mundo inteiro e discussão até hoje"),
    ("A noite oficial dos OVNIs", "Mistérios do Brasil",
     "Em 1986, caças da FAB perseguiram luzes no céu de São Paulo.",
     "caso confirmado pelo governo, com pilotos e radares"),
    ("Ilha da Queimada Grande", "Lugares Proibidos",
     "Existe uma ilha no litoral de São Paulo onde é proibido desembarcar.",
     "medo instintivo de cobras + lugar real e proibido"),
    ("A cidade engolida pela represa", "Lugares Proibidos",
     "Uma cidade inteira foi afundada por uma represa. Nas secas, ela reaparece.",
     "imagem forte de ruínas saindo da água e uma história esquecida"),
    ("Paranapiacaba: a vila inglesa da neblina", "Lugares Proibidos",
     "No alto da serra existe uma vila inglesa coberta de neblina quase o ano inteiro.",
     "clima de filme de terror num lugar real perto de São Paulo"),
    ("O hospício que o Brasil tentou esquecer", "Lugares Proibidos",
     "Nesse hospital de Barbacena, dezenas de milhares de pessoas morreram esquecidas.",
     "história real e chocante, documentada em livro e documentário"),
    ("Ilha Anchieta: o presídio no paraíso", "Lugares Proibidos",
     "Essa ilha paradisíaca em Ubatuba já foi um dos presídios mais temidos do Brasil.",
     "contraste entre o paraíso de hoje e a rebelião de 1952"),
    ("A Revolta da Vacina", "Aconteceu de Verdade",
     "Em 1904, o Rio de Janeiro virou um campo de batalha por causa de uma vacina.",
     "parece mentira e conversa com debates de hoje"),
    ("O dia em que confiscaram a poupança", "Aconteceu de Verdade",
     "Em 1990, os brasileiros acordaram e não podiam mais sacar o próprio dinheiro.",
     "todo mundo tem um parente com uma história desse dia"),
    ("Césio-137: o pó azul de Goiânia", "Aconteceu de Verdade",
     "Um pó azul brilhante causou o maior acidente radioativo do Brasil.",
     "história real assustadora e pouco contada direito"),
    ("O silêncio do Maracanã em 1950", "Aconteceu de Verdade",
     "Quase 200 mil pessoas ficaram em silêncio no Maracanã em 1950.",
     "o trauma esportivo mais famoso do país, com detalhes pouco conhecidos"),
    ("O Brasil que trocou de dinheiro 8 vezes", "Aconteceu de Verdade",
     "Em pouco mais de 50 anos, o Brasil teve oito dinheiros diferentes.",
     "curiosidade fácil de entender, cheia de números e nostalgia"),
]


class ErroIA(Exception):
    """Erro com mensagem amigável para mostrar na interface."""


class ErroIATemporario(ErroIA):
    """Falha passageira (serviço sobrecarregado, limite por minuto, internet): vale tentar de novo ou usar a
    IA reserva."""


# ======================================================================
#  Banco de ideias (temas.json)
# ======================================================================
def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", F.sem_acento(s or "").lower()).strip()


def _novo_id() -> str:
    return f"t{int(time.time() * 1000):x}{random.randint(0, 4095):03x}"


# 3.3 (itens 24 e 46): os temas novos do banco de ideias (entram uma vez, sem repetir os que já existem)
# (título, gancho, por que funciona, modo, formato, extras)
TEMAS_33: list[tuple[str, str, str, str, str, dict]] = [
    # ---------------- Ciência (item 24): corpo, mente, química e física do dia a dia, animais e espaço
    ("Remela no olho: do que ela é feita?", "Remela no olho: do que ela é feita, afinal?",
     "todo mundo acorda com ela e ninguém sabe o que é", "ciencia", "ciencia", {}),
    ("Soluço: por que ele aparece do nada?", "Soluço do nada: por que o corpo faz isso?",
     "acontece com todo mundo e tem um músculo por trás", "ciencia", "ciencia", {}),
    ("Barriga roncando: de onde vem o barulho?", "Barriga roncando: de onde vem esse barulho?",
     "situação constrangedora que todo mundo já viveu", "ciencia", "ciencia", {}),
    ("Bocejo: por que ele passa pros outros?", "Bocejo contagioso: por que ele passa pros outros?",
     "quem assiste boceja junto e comenta", "ciencia", "ciencia", {}),
    ("Arrepio: por que a pele fica de galinha?", "Pele arrepiada: por que fica de galinha?",
     "o corpo herdou isso dos ancestrais peludos", "ciencia", "ciencia", {}),
    ("Cãibra: por que o músculo trava sozinho?", "Cãibra de madrugada: por que o músculo trava?",
     "dor que todo mundo conhece, causa que pouca gente sabe", "ciencia", "ciencia", {}),
    ("Déjà vu: o que acontece no cérebro?", "Déjà vu: o cérebro está te enganando?",
     "sensação estranha e universal, explicada pela memória", "ciencia", "ciencia", {}),
    ("Sonho: por que a gente sonha?", "Sonho maluco: por que o cérebro inventa isso?",
     "todo mundo sonha e quer saber o porquê", "ciencia", "ciencia", {}),
    ("Esquecer a chave: por que a memória falha?", "Chave sumida: por que a memória apaga isso?",
     "o cérebro descarta o que acha sem importância", "ciencia", "ciencia", {}),
    ("Espirro: por que o olho fecha sozinho?", "Espirro de olho aberto: dá pra fazer?",
     "pergunta que todo mundo já testou", "ciencia", "ciencia", {}),
    ("Dedo enrugado: por que ele murcha na água?", "Dedo enrugado: por que ele murcha no banho?",
     "o corpo cria um pneu de chuva nos dedos", "ciencia", "ciencia", {}),
    ("Cebola: por que ela faz a gente chorar?", "Cebola cortada: por que o olho chora?",
     "química de cozinha que todo mundo já sentiu", "ciencia", "ciencia", {}),
    ("Pipoca: por que o milho estoura?", "Pipoca estourando: o que acontece dentro do milho?",
     "a água vira vapor e explode o grão", "ciencia", "ciencia", {}),
    ("Gelo: por que ele boia na água?", "Gelo boiando: por que ele não afunda?",
     "a água faz algo que quase nada no universo faz", "ciencia", "ciencia", {}),
    ("Choquinho na porta do carro: por que dá?", "Choquinho no carro: de onde vem essa eletricidade?",
     "a eletricidade estática do dia a dia", "ciencia", "ciencia", {}),
    ("Gato cai em pé: como ele consegue?", "Gato caindo: como ele sempre vira de pé?",
     "física e animal fofo no mesmo vídeo", "ciencia", "ciencia", {}),
    ("Vagalume: como ele acende a luz?", "Vagalume aceso: como o bicho faz luz?",
     "luz fria feita por química dentro do corpo", "ciencia", "ciencia", {}),
    ("Céu azul: por que ele não é roxo?", "Céu azul: por que não é roxo?",
     "pergunta de criança com resposta de física", "ciencia", "ciencia", {}),
    ("Lua: por que vemos sempre o mesmo lado?", "Lua escondida: por que ela nunca vira?",
     "a Lua gira, mas sempre mostra a mesma cara", "ciencia", "ciencia", {}),
    ("Ouvido entupido no avião: por que acontece?", "Ouvido entupido: o que o avião faz com ele?",
     "a pressão do ar empurra o tímpano", "ciencia", "ciencia", {}),
    # ---------------- Sobrevivência (item 46): preso, perigo no dia a dia, natureza e cenários extremos
    ("Preso no elevador num apagão", "Elevador parado no apagão: e agora?",
     "medo comum, saída que pouca gente sabe", "hipoteticos", "sobrevivencia",
     {"perigo": "real", "emergencia": "193"}),
    ("Preso na roda-gigante parada lá no alto", "Roda-gigante parada no alto: o que fazer?",
     "altura + espera + vento: tensão do começo ao fim", "hipoteticos", "sobrevivencia",
     {"perigo": "real", "emergencia": "193"}),
    ("Metrô parado no túnel por meia hora", "Metrô parado no túnel: dá pra sair andando?",
     "o mito de descer nos trilhos, desmentido", "hipoteticos", "sobrevivencia",
     {"perigo": "real", "emergencia": "193"}),
    ("Trancado no carro estacionado no sol", "Carro trancado no sol: quanto tempo você tem?",
     "o carro esquenta muito mais rápido do que parece", "hipoteticos", "sobrevivencia",
     {"perigo": "real", "emergencia": "193"}),
    ("Ilhado numa pedra com a maré subindo", "Maré subindo na pedra: e agora?",
     "a água chega em minutos e o caminho some", "hipoteticos", "sobrevivencia",
     {"perigo": "real", "emergencia": "193"}),
    ("Preso no 10º andar com o prédio pegando fogo", "Fogo no prédio: por que não pegar o elevador?",
     "a fumaça é o perigo maior, e tem passo certo", "hipoteticos", "sobrevivencia",
     {"perigo": "real", "emergencia": "193"}),
    ("Ônibus parado numa rua que está alagando", "Rua alagando com você no ônibus: e agora?",
     "chuva de verão que todo brasileiro conhece", "hipoteticos", "sobrevivencia",
     {"perigo": "real", "emergencia": "199"}),
    ("Garagem do subsolo enchendo de água", "Garagem alagando: corre pro carro ou não?",
     "o erro mais comum é voltar para o carro", "hipoteticos", "sobrevivencia",
     {"perigo": "real", "emergencia": "193"}),
    ("Perdido na trilha à noite com o celular acabando", "Trilha no escuro e 5% de bateria: e agora?",
     "a regra de ficar parado salva gente todo ano", "hipoteticos", "sobrevivencia",
     {"perigo": "real", "emergencia": "193"}),
    ("Espremido na multidão de um show", "Multidão empurrando no show: como escapar?",
     "a posição do boxeador e o andar na diagonal", "hipoteticos", "sobrevivencia",
     {"perigo": "real", "emergencia": "193"}),
    ("Um amigo levando choque no chuveiro elétrico", "Choque no chuveiro: pode puxar o amigo?",
     "o instinto de puxar é o maior erro", "hipoteticos", "sobrevivencia",
     {"perigo": "real", "emergencia": "193"}),
    ("Pneu estourado na estrada", "Pneu estourado a cem por hora: e agora?",
     "frear forte é o erro mais comum", "hipoteticos", "sobrevivencia",
     {"perigo": "real", "emergencia": "191"}),
    ("Celular inchando no bolso", "Celular inchado no bolso: o que fazer?",
     "bateria estufada é perigo dentro de casa", "hipoteticos", "sobrevivencia",
     {"perigo": "real", "emergencia": "193"}),
    ("Engasgado sozinho em casa", "Engasgado sozinho: dá pra se salvar?",
     "a manobra feita na quina da cadeira", "hipoteticos", "sobrevivencia",
     {"perigo": "real", "emergencia": "192"}),
    ("Panela de óleo pegando fogo na cozinha", "Óleo pegando fogo: por que nunca jogar água?",
     "a água faz o fogo explodir pra cima", "hipoteticos", "sobrevivencia",
     {"perigo": "real", "emergencia": "193"}),
    ("Cheiro de gás em casa de madrugada", "Cheiro de gás: pode acender a luz?",
     "uma faísca do interruptor basta", "hipoteticos", "sobrevivencia",
     {"perigo": "real", "emergencia": "193"}),
    ("Escorpião dentro do tênis", "Escorpião no tênis: o que fazer depois da picada?",
     "acontece em muitas casas brasileiras", "hipoteticos", "sobrevivencia",
     {"perigo": "real", "emergencia": "192"}),
    ("Cachorro bravo correndo atrás de você", "Cachorro bravo atrás de você: correr ou parar?",
     "o instinto de correr piora tudo", "hipoteticos", "sobrevivencia",
     {"perigo": "real", "emergencia": "192"}),
    ("Bueiro aberto na calçada alagada", "Bueiro escondido na enchente: como não cair?",
     "o perigo que fica invisível debaixo d'água", "hipoteticos", "sobrevivencia",
     {"perigo": "real", "emergencia": "193"}),
    ("Corrente de retorno na praia", "Corrente puxando pro fundo: nadar contra ou não?",
     "o erro de nadar contra a corrente", "hipoteticos", "sobrevivencia",
     {"perigo": "real", "emergencia": "193"}),
    ("Raio no meio do campo de futebol", "Tempestade no campo: onde se esconder do raio?",
     "a árvore parece abrigo e é o pior lugar", "hipoteticos", "sobrevivencia",
     {"perigo": "real", "emergencia": "193"}),
    ("Enxame de abelhas na trilha", "Enxame de abelhas: pular no rio funciona?",
     "o mito do rio, desmentido", "hipoteticos", "sobrevivencia",
     {"perigo": "real", "emergencia": "193"}),
    ("Onça na trilha", "Onça na trilha: correr ou ficar parado?",
     "o animal mais temido do Brasil, de perto", "hipoteticos", "sobrevivencia",
     {"perigo": "real", "emergencia": "193"}),
    ("Picada de jararaca na roça", "Picada de jararaca: chupar o veneno funciona?",
     "o mito do veneno chupado, desmentido", "hipoteticos", "sobrevivencia",
     {"perigo": "real", "emergencia": "192"}),
    ("Cabeça d'água na cachoeira", "Cabeça d'água: como perceber antes da onda?",
     "os sinais que aparecem minutos antes", "hipoteticos", "sobrevivencia",
     {"perigo": "real", "emergencia": "193"}),
    ("Levado pro mar aberto de stand-up paddle", "Prancha levada pro mar aberto: e agora?",
     "o vento leva mais rápido do que parece", "hipoteticos", "sobrevivencia",
     {"perigo": "real", "emergencia": "193"}),
    ("Granizo forte na estrada", "Chuva de granizo na estrada: parar ou seguir?",
     "o carro vira abrigo se você souber onde parar", "hipoteticos", "sobrevivencia",
     {"perigo": "real", "emergencia": "191"}),
    ("Sozinho na Lua com o oxigênio acabando", "Oxigênio acabando na Lua: dá pra voltar?",
     "hipótese de ficção com ciência de verdade", "hipoteticos", "sobrevivencia", {"perigo": "hipotese"}),
    ("Encolhido do tamanho de uma formiga na cozinha", "Tamanho de formiga na cozinha: como sobreviver?",
     "hipótese divertida com física de verdade", "hipoteticos", "sobrevivencia", {"perigo": "hipotese"}),
    ("Acordou sozinho numa ilha deserta", "Ilha deserta: o que fazer primeiro?",
     "a ordem certa (abrigo, água, sinal) salva", "hipoteticos", "sobrevivencia", {"perigo": "hipotese"}),
]


def _temas_33(dados: dict) -> bool:
    """3.3: os 20 temas de Ciência e os 30 de Sobrevivência entram uma vez no banco de ideias (temas.json ganha
    um .bak33 antes). Tema que já existe com o mesmo título não entra de novo."""
    if dados.get("temas33"):
        return False
    try:
        if ARQ_TEMAS.exists():
            F.backup_33(ARQ_TEMAS)
    except Exception:  # noqa: BLE001
        pass
    vistos = {F.sem_acento(str(t.get("titulo") or "")).lower().strip() for t in dados.get("temas", [])}
    for i, (tit, gancho, pq, modo, formato, extra) in enumerate(TEMAS_33):
        if F.sem_acento(tit).lower().strip() in vistos:
            continue
        t = _novo_tema(tit, "", gancho, pq, "3.3", "", modo)
        t["id"] = f"t33_{i:02d}"
        t["formato"] = formato
        t.update(extra)
        dados["temas"].append(t)
    dados["temas33"] = True
    return True


def _novo_tema(titulo: str, serie: str, gancho: str, por_que: str, origem: str, wiki: str = "",
               modo: str = "") -> dict:
    return {"id": _novo_id(), "titulo": titulo.strip()[:90], "serie": serie.strip()[:40],
            "gancho": gancho.strip()[:200], "por_que": por_que.strip()[:200], "origem": origem,
            "criado": time.strftime("%Y-%m-%d"), "roteiro": "", "wiki": wiki.strip()[:120], "fonte": "",
            "conferido": "", "modo": F.modo_valido(modo)}


def carregar_temas() -> dict:
    dados: Any = None
    if ARQ_TEMAS.exists():
        try:
            dados = json.loads(F.ler_texto(ARQ_TEMAS))
        except Exception:  # noqa: BLE001 — arquivo estragado: guarda uma cópia e recomeça
            try:
                ARQ_TEMAS.replace(ARQ_TEMAS.with_name(f"temas_estragado_{time.strftime('%Y%m%d_%H%M%S')}.json"))
            except OSError:
                pass
            dados = None
    if not isinstance(dados, dict):
        dados = {"versao": 1, "series": [s for s, _ in SERIES_PADRAO], "temas": []}
        for i, (tit, serie, gancho, pq) in enumerate(TEMAS_INICIAIS):
            t = _novo_tema(tit, serie, gancho, pq, "inicial")
            t["id"] = f"ini{i:02d}"
            dados["temas"].append(t)
        if (F.P_ROTEIROS / "exemplo_o_fim_do_mappin.txt").exists():     # o exemplo já é a 1ª ideia
            dados["temas"][0]["roteiro"] = "exemplo_o_fim_do_mappin.txt"
        salvar_temas(dados)
    dados.setdefault("series", [s for s, _ in SERIES_PADRAO])
    dados.setdefault("temas", [])
    for t in dados["temas"]:
        for chave in ("id", "titulo", "serie", "gancho", "por_que", "origem", "criado", "roteiro", "wiki", "fonte",
                      "conferido"):
            t.setdefault(chave, _novo_id() if chave == "id" else "")
        t["modo"] = F.modo_valido(t.get("modo"))
    if _temas_33(dados):                       # 3.3: os temas da Ciência e da Sobrevivência (uma vez só)
        try:
            salvar_temas(dados)
        except OSError:
            pass
    return dados


def salvar_temas(dados: dict) -> None:
    tmp = ARQ_TEMAS.with_suffix(".tmp")
    tmp.write_text(json.dumps(dados, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(ARQ_TEMAS)


def achar_tema(dados: dict, tid: str) -> dict | None:
    return next((t for t in dados["temas"] if t.get("id") == tid), None)


def adicionar_temas(dados: dict, novos: list[dict], origem: str) -> list[dict]:
    """Junta ideias novas no banco (as repetidas são ignoradas). Devolve as que entraram."""
    vistos = {_norm(t["titulo"]) for t in dados["temas"]}
    entraram = []
    for n in novos:
        tit = str(n.get("titulo") or "").strip().strip('"“”')
        if len(tit) < 4 or _norm(tit) in vistos:
            continue
        serie = str(n.get("serie") or "").strip()
        if serie and serie not in dados["series"]:
            dados["series"].append(serie)
        t = _novo_tema(tit, serie, str(n.get("gancho") or ""), str(n.get("por_que") or ""), origem,
                       str(n.get("wiki") or ""), str(n.get("modo") or ""))
        entraram.append(t)
        vistos.add(_norm(tit))
    dados["temas"][0:0] = entraram          # as mais novas primeiro
    return entraram


def remover_temas(dados: dict, ids: set[str]) -> int:
    antes = len(dados["temas"])
    dados["temas"] = [t for t in dados["temas"] if t.get("id") not in ids]
    return antes - len(dados["temas"])


def caminho_roteiro(t: dict) -> Path | None:
    nome = t.get("roteiro") or ""
    p = F.P_ROTEIROS / nome if nome else None
    return p if p is not None and p.exists() else None


def status_tema(t: dict, postados: dict | None = None) -> str:
    """ideia | roteiro | video | postado"""
    p = caminho_roteiro(t)
    if p is None:
        return "ideia"
    v = F.arquivo_pronto(p.stem, ".mp4")
    if v.exists():
        postados = F.ler_postados() if postados is None else postados
        return "postado" if F.esta_postado(v.name, postados) else "video"
    return "roteiro"


# ======================================================================
#  Pedidos (prompts)
# ======================================================================
# 3.3 (item 34): temas com porta de entrada (com retenção parecida, ganham os temas que qualquer um entende)
PORTA_DE_ENTRADA = ("- PORTA DE ENTRADA: prefira uma pessoa + um verbo simples, com um assunto que qualquer um "
                    "entende (família, corpo, dinheiro, comida, escola, um mistério, alguém famoso). Nada de jargão "
                    "no título. Mantenha o assunto do canal (não misture assuntos de outros canais).\n")


# 3.4.2: com o começo direto, as ideias já vêm com o título direto e a 1ª fala sem gancho
TROCAS_IDEIAS = (
    ("- titulo: até 50 caracteres, com UMA palavra-chave em MAIÚSCULAS.\n",
     "- titulo: até 50 caracteres, direto (sem frase antes de dois pontos e sem palavra em MAIÚSCULAS).\n"),
    ("- titulo: até 50 caracteres, com UMA palavra-chave em MAIÚSCULAS, começando por duas palavras fortes "
     "(ex.: \"REMELA no olho: do que ela é feita?\").\n",
     "- titulo: até 50 caracteres, a pergunta dita direto, sem frase antes de dois pontos e sem palavra em "
     "MAIÚSCULAS (ex.: \"Do que a remela do olho é feita?\").\n"),
    ("- gancho: a primeira fala do vídeo (até 12 palavras): duas palavras fortes + a pergunta.\n",
     "- gancho: a primeira fala do vídeo (até 12 palavras): a pergunta do título, dita direto.\n"),
    ("- titulo: até 50 caracteres, com UMA palavra-chave em MAIÚSCULAS, começando por duas palavras fortes "
     "(ex.: \"Terra PARADA: e se ela parasse de girar?\").\n",
     "- titulo: até 50 caracteres, a pergunta \"E se...?\" dita direto, sem frase antes de dois pontos e sem palavra "
     "em MAIÚSCULAS (ex.: \"E se a Terra parasse de girar?\").\n"),
    ("- gancho: a primeira fala do vídeo (até 15 palavras): duas palavras fortes + a pergunta.\n",
     "- gancho: a primeira fala do vídeo (até 15 palavras): a pergunta do título, dita direto.\n"),
    ("- titulo: até 50 caracteres, do jeito que as pessoas pesquisam, sem # e sem \"Você sabia\", com UMA "
     "palavra-chave em MAIÚSCULAS (ex.: \"Mappin FALIU: o fim de um gigante de São Paulo\").\n",
     "- titulo: até 50 caracteres, do jeito que as pessoas pesquisam, direto, sem #, sem \"Você sabia\", sem frase "
     "antes de dois pontos e sem palavra em MAIÚSCULAS (ex.: \"Por que o Mappin faliu?\").\n"),
    ("- gancho: a primeira frase falada do vídeo (até 15 palavras), começando por duas palavras fortes, "
     "chocante ou misteriosa e verdadeira.\n",
     "- gancho: a primeira frase falada do vídeo (até 15 palavras): o assunto do título dito direto, verdadeiro e "
     "sem dois pontos.\n"),
)


def prompt_temas(dados: dict, n: int = 10, foco: str = "", serie: str = "", modo: str = "fatos") -> str:
    texto = _prompt_temas(dados, n, foco, serie, modo)
    import fabrica_direto as FD
    if FD.ligado():
        for velho, novo in TROCAS_IDEIAS:
            texto = texto.replace(velho, novo)
    return texto


def _prompt_temas(dados: dict, n: int = 10, foco: str = "", serie: str = "", modo: str = "fatos") -> str:
    modo = F.modo_valido(modo)
    descr = dict(SERIES_PADRAO)
    series = "\n".join(f"- {s}" + (f" ({descr[s]})" if s in descr else "") for s in dados["series"])
    existentes = "\n".join(f"- {t['titulo']}" for t in dados["temas"][:150]) or "- (nenhuma ainda)"
    pedido = f"Gere {n} ideias NOVAS de vídeo"
    if foco.strip():
        pedido += f" com este foco: {foco.strip()}"
    regra_serie = (f'- TODAS as ideias devem ser da série "{serie}".\n' if serie
                   else "- Distribua as ideias entre as séries (pode criar uma série nova se fizer muito sentido).\n")
    if modo == "historias":               # 3.9: no estilo fantasia, ideias de ficção com mundos surreais
        import fabrica_fantasia as FFA
        if FFA.estilo() == "fantasia":
            return (
                FFA.PEDIDO_TEMAS + f"{pedido}.\n\n"
                "Regras:\n" + FFA.REGRAS_TEMAS +
                "- Nunca copie título nem história de outro canal.\n"
                + PORTA_DE_ENTRADA +
                "- titulo: até 50 caracteres, com UMA palavra-chave em MAIÚSCULAS e o impossível já no título.\n"
                "- gancho: a primeira frase (até 12 palavras), com o personagem e a coisa impossível.\n"
                "- por_que: em poucas palavras, por que a pessoa vai querer ver até o fim.\n"
                "- wiki: sempre vazio (a história é inventada).\n"
                "- Não repita nem chegue perto destas ideias, que já existem:\n"
                f"{existentes}\n\n"
                "Responda SOMENTE com JSON válido, sem nenhum texto antes ou depois, neste formato:\n"
                '{"ideias": [{"titulo": "...", "gancho": "...", "por_que": "...", "wiki": ""}]}\n'
            )
    if modo == "historias":               # 3.3 (item 42): histórias animadas com narrador e tom emocional
        return (
            'Você cria ideias para "Histórias animadas", vídeos curtos (TikTok, Reels e Shorts) em português do '
            "Brasil: histórias 100% em desenho, contadas por um narrador, com começo, meio, fim e emoção (alívio, "
            "saudade, orgulho ou surpresa), com personagens do dia a dia (crianças, pais, avós, cachorros e gatos).\n"
            f"{pedido}.\n\n"
            "Regras:\n"
            "- Cada ideia é uma história com um personagem que quer algo ou tem um problema, obstáculos que "
            "crescem e uma virada.\n"
            "- Pode ser real (com um artigo da Wikipédia ou uma notícia por trás) ou inventada (dizendo que é "
            "inventada). Nada de tragédia recente nem violência.\n"
            "- Nunca copie título nem história de outro canal.\n"
            + PORTA_DE_ENTRADA +
            "- titulo: até 50 caracteres, com UMA palavra-chave em MAIÚSCULAS.\n"
            "- gancho: a primeira frase (até 12 palavras), com o personagem e o problema.\n"
            "- por_que: em poucas palavras, por que a pessoa vai querer ver até o fim.\n"
            "- wiki: título EXATO de um artigo da Wikipédia se a história for real; vazio se for inventada.\n"
            "- Não repita nem chegue perto destas ideias, que já existem:\n"
            f"{existentes}\n\n"
            "Responda SOMENTE com JSON válido, sem nenhum texto antes ou depois, neste formato:\n"
            '{"ideias": [{"titulo": "...", "gancho": "...", "por_que": "...", "wiki": "..."}]}\n'
        )
    if modo == "ciencia":                 # 3.3 (item 24): curiosidades científicas reais, com o mesmo elenco
        return (
            'Você cria ideias para a parte "Ciência" de um perfil de vídeos curtos (TikTok, Reels e Shorts), '
            "em português do Brasil: curiosidades científicas REAIS do dia a dia, explicadas com humor pelos "
            "mesmos personagens animados do laboratório (o Pedron, um próton otimista; o Elinton, um elétron "
            "pessimista; e o Neytron, um nêutron estoico).\n"
            f"{pedido}.\n\n"
            "Regras:\n"
            "- Cada ideia é uma pergunta do dia a dia que todo mundo já se fez (ex.: do que é feita a remela? por "
            "que a barriga ronca? por que o soluço não para?): corpo humano, mente e cérebro, química e física "
            "do dia a dia, animais e espaço.\n"
            "- Só ciência estabelecida e verificável, com um artigo da Wikipédia por trás. Nada de conselho "
            "médico, diagnóstico nem pseudociência.\n"
            "- Nunca copie título nem tema de outro canal.\n"
            + PORTA_DE_ENTRADA +
            "- titulo: até 50 caracteres, com UMA palavra-chave em MAIÚSCULAS, começando por duas palavras fortes "
            "(ex.: \"REMELA no olho: do que ela é feita?\").\n"
            "- gancho: a primeira fala do vídeo (até 12 palavras): duas palavras fortes + a pergunta.\n"
            "- por_que: em poucas palavras, por que a pessoa vai querer ver até o fim.\n"
            "- wiki: título EXATO de um artigo da Wikipédia com a ciência por trás (ex.: Remela, Soluço).\n"
            "- Não repita nem chegue perto destas ideias, que já existem:\n"
            f"{existentes}\n\n"
            "Responda SOMENTE com JSON válido, sem nenhum texto antes ou depois, neste formato:\n"
            '{"ideias": [{"titulo": "...", "gancho": "...", "por_que": "...", "wiki": "..."}]}\n'
        )
    if modo == "hipoteticos":
        return (
            'Você cria ideias para a parte "E se...?" de um perfil de vídeos curtos (TikTok, Reels e Shorts), '
            "em português do Brasil: situações hipotéticas e curiosas explicadas com ciência de verdade, humor e "
            "dois personagens animados (partículas do átomo: o Pedron, um próton otimista; o Elinton, um elétron "
            "pessimista; e o Neytron, um nêutron estoico) conversando e fazendo experimentos num laboratório.\n"
            f"{pedido}.\n\n"
            "Regras:\n"
            "- Cada ideia é uma pergunta \"E se...?\" que dá vontade de saber a resposta (ex.: E se a Terra parasse "
            "de girar por 1 segundo? E se todo mundo pulasse ao mesmo tempo?).\n"
            "- A resposta tem que vir da ciência real (física, biologia, astronomia, história, economia).\n"
            "- Nada de violência gráfica, tragédias recentes ou temas que assustem crianças de verdade.\n"
            + PORTA_DE_ENTRADA +
            "- titulo: até 50 caracteres, com UMA palavra-chave em MAIÚSCULAS, começando por duas palavras fortes "
            "(ex.: \"Terra PARADA: e se ela parasse de girar?\").\n"
            "- gancho: a primeira fala do vídeo (até 15 palavras): duas palavras fortes + a pergunta.\n"
            "- por_que: em poucas palavras, por que a pessoa vai querer ver até o fim.\n"
            "- wiki: título EXATO de um artigo da Wikipédia com a ciência por trás (ex.: Rotação da Terra).\n"
            "- Não repita nem chegue perto destas ideias, que já existem:\n"
            f"{existentes}\n\n"
            "Responda SOMENTE com JSON válido, sem nenhum texto antes ou depois, neste formato:\n"
            '{"ideias": [{"titulo": "...", "gancho": "...", "por_que": "...", "wiki": "..."}]}\n'
        )
    return (
        'Você cria ideias para um perfil "dark" (sem mostrar o rosto) de vídeos curtos de curiosidades '
        "para TikTok, Instagram Reels e YouTube Shorts, em português do Brasil.\n"
        f"{pedido}.\n\n"
        f"Séries do perfil:\n{series}\n\n"
        "Regras:\n"
        "- SÓ FATOS REAIS E DOCUMENTADOS: história, mistérios registrados, lugares, empresas, jogos, esportes e casos\n"
        "  curiosos que têm um artigo na Wikipédia (em português ou inglês). Se não existe artigo, a ideia não serve.\n"
        "- Nunca invente lugar, pessoa, lenda, segredo, easter egg ou acontecimento. Na dúvida, escolha outro tema.\n"
        "- Prefira temas do Brasil ou que brasileiros conheçam; varie épocas, regiões e assuntos.\n"
        "- Evite violência gráfica, crimes recentes contra pessoas comuns e acusações sem prova.\n"
        f"{regra_serie}"
        + PORTA_DE_ENTRADA +
        "- titulo: até 50 caracteres, do jeito que as pessoas pesquisam, sem # e sem \"Você sabia\", com UMA "
        "palavra-chave em MAIÚSCULAS (ex.: \"Mappin FALIU: o fim de um gigante de São Paulo\").\n"
        "- gancho: a primeira frase falada do vídeo (até 15 palavras), começando por duas palavras fortes, "
        "chocante ou misteriosa e verdadeira.\n"
        "- por_que: em poucas palavras, por que o tema prende a atenção.\n"
        "- wiki: o título EXATO do artigo da Wikipédia que conta essa história (ex.: Mappin, Fordlândia,\n"
        "  Acidente radiológico de Goiânia, Grand Theft Auto V).\n"
        "- Não repita nem chegue perto destas ideias, que já existem:\n"
        f"{existentes}\n\n"
        "Responda SOMENTE com JSON válido, sem nenhum texto antes ou depois, neste formato:\n"
        '{"ideias": [{"titulo": "...", "serie": "...", "gancho": "...", "por_que": "...", "wiki": "..."}]}\n'
    )


def _descricao_tema(t: dict) -> str:
    txt = t["titulo"].strip()
    import fabrica_direto as FD
    if t.get("gancho") and not FD.ligado():       # 3.4.2: com o começo direto, a ideia não leva o gancho antigo
        txt += f' — gancho sugerido: "{t["gancho"].strip()}"'
    if t.get("serie"):
        txt += f' (série: {t["serie"].strip()})'
    if str(t.get("perigo") or "").strip():          # 3.3 (item 46): o perigo e o número de emergência do tema
        txt += f' (PERIGO: {t["perigo"]}' + (f'; EMERGENCIA: {t["emergencia"]}' if t.get("emergencia") else "") + ")"
    return txt


def fonte_do_tema(t: dict | None, tema: str, cfg: F.Cfg | None = None) -> dict | None:
    """Texto da Wikipédia sobre o tema (para a IA não inventar). None se desligado ou não achou."""
    cfg = cfg or F.carregar_cfg()
    if not cfg.b("ia", "usar_fontes", True):
        return None
    try:
        return FT.material(tema, (t or {}).get("wiki", ""))
    except Exception:  # noqa: BLE001 — sem internet: escreve sem fonte (e o roteiro sai marcado)
        return None


def prompt_roteiro(t: dict) -> str:
    cfg = F.carregar_cfg()
    base = F.montar_prompt_ia(_descricao_tema(t), cfg, t.get("modo", ""))
    mat = fonte_do_tema(t, t["titulo"], cfg)
    return base + (FT.bloco_prompt(mat) if mat else "")


def prompt_roteiros_lote(temas: list[dict]) -> str:
    if len(temas) == 1:
        return prompt_roteiro(temas[0])
    cfg = F.carregar_cfg()
    base = F.montar_prompt_ia("cada um dos temas da lista no fim deste pedido", cfg, temas[0].get("modo", ""))
    linhas = []
    for i, t in enumerate(temas, 1):
        linhas.append(f"{i}. {_descricao_tema(t)}")
        mat = fonte_do_tema(t, t["titulo"], cfg) if i <= 6 else None
        if mat:                                   # fonte resumida de cada tema (o pedido não fica gigante)
            linhas.append(f"   FONTE ({', '.join(mat['urls'][:1])}) — use só estes fatos:\n   <<<\n"
                          + mat["texto"][:2600].replace("\n", "\n   ") + "\n   >>>")
    if F.tem_elenco(temas[0].get("modo", "")):           # 2.2: a dupla muda a cada roteiro (3.3: e na Ciência)
        import fabrica_elenco as FE
        i0 = max(0, FE.dupla_do_rodizio(F.proxima_dupla(cfg)))
        pares = [FE.DUPLAS[(i0 + k) % len(FE.DUPLAS)] for k in range(len(temas))]
        linhas.append("\nA DUPLA DE CADA ROTEIRO (a do pedido acima vale só para o 1º; use a linha BONECOS: de cada um):")
        for k, (a, b) in enumerate(pares, 1):
            linhas.append(f"{k}. BONECOS: {a} {b}  ({FE.NOME[a]} e {FE.NOME[b]})")
        linhas.append("Personalidades: " + "; ".join(f"{q} = {FE.NOME[q]} (o {FE.PARTICULA[q]}), {FE.PERSONALIDADE[q]}"
                                                     for q in FE.LETRAS))
    return (base.rstrip() + "\n\n"
            f"ATENÇÃO: escreva {len(temas)} ROTEIROS COMPLETOS, um para cada tema abaixo, na mesma ordem. "
            "Cada roteiro começa na linha TITULO: e termina nas hashtags do POST. "
            "Separe um roteiro do outro com uma linha contendo só =====\n"
            "Quando um tema tiver FONTE, use SOMENTE os fatos dela (não invente nomes, números nem acontecimentos).\n\n"
            "TEMAS:\n" + "\n".join(linhas) + "\n")


# ======================================================================
#  Lendo as respostas
# ======================================================================
def _bloco_json(texto: str) -> Any:
    txt = texto.strip()
    m = re.search(r"```(?:json)?\s*\n(.*?)```", txt, re.S)
    if m:
        txt = m.group(1)
    for abre, fecha in (("{", "}"), ("[", "]")):
        i, j = txt.find(abre), txt.rfind(fecha)
        if i != -1 and j > i:
            try:
                return json.loads(txt[i:j + 1])
            except json.JSONDecodeError:
                continue
    return None


def interpretar_temas(texto: str) -> list[dict]:
    """Aceita o JSON pedido (ou parecido) e, se não vier JSON, uma lista numerada."""
    dados = _bloco_json(texto)
    itens: list = []
    if isinstance(dados, dict):
        for chave in ("ideias", "temas", "ideas", "topics", "items"):
            if isinstance(dados.get(chave), list):
                itens = dados[chave]
                break
    elif isinstance(dados, list):
        itens = dados
    saida = []
    for it in itens:
        if isinstance(it, str):
            saida.append({"titulo": it})
        elif isinstance(it, dict):
            def pega(*chaves: str) -> str:
                return next((str(it[c]) for c in chaves if it.get(c)), "")
            saida.append({"titulo": pega("titulo", "título", "title", "tema"),
                          "serie": pega("serie", "série", "series"),
                          "gancho": pega("gancho", "hook", "primeira_frase"),
                          "por_que": pega("por_que", "porque", "por_quê", "why", "motivo"),
                          "wiki": pega("wiki", "wikipedia", "artigo", "fonte")})
    if saida:
        return saida
    for li in texto.splitlines():                       # sem JSON: "1. Título — gancho"
        m = re.match(r"^\s*(?:\d+[.)]|[-•*])\s+(.+)$", li)
        if m:
            partes = re.split(r"\s+[—–-]\s+|:\s+", m.group(1).strip("*_ "), maxsplit=1)
            saida.append({"titulo": partes[0].strip("*_\" "), "gancho": partes[1].strip() if len(partes) > 1 else ""})
    return saida


RE_TITULO = re.compile(r"^\s*[*#_ ]*t[ií]tulo\s*[*_]*\s*:", re.I)


def separar_roteiros(texto: str) -> list[str]:
    """Uma resposta com vários roteiros -> um texto por roteiro (corta em cada TITULO:)."""
    linhas = texto.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    inicios = [i for i, li in enumerate(linhas) if RE_TITULO.match(li)]
    if not inicios:
        return []
    blocos = []
    for k, i in enumerate(inicios):
        fim = inicios[k + 1] if k + 1 < len(inicios) else len(linhas)
        bloco = "\n".join(li for li in linhas[i:fim] if li.strip() != "=====")
        blocos.append(bloco)
    return blocos


def preparar_roteiro(texto: str, t: dict | None, origem: str, notas: list[str] | None = None) -> str:
    """Limpa a resposta e acrescenta SERIE, MODO, o aviso de conferência e as notas da checagem de fatos."""
    limpo = F.extrair_roteiro_ia(texto)
    if not re.search(r"^\s*>", limpo, re.M):
        raise ErroIA("a resposta não tem cenas (linhas começando com '>').")
    linhas = limpo.rstrip("\n").split("\n")
    i_tit = next((i for i, li in enumerate(linhas) if RE_TITULO.match(li)), 0)
    extras = []
    if t is not None and t.get("serie") and not re.search(r"^\s*s[eé]rie\s*:", limpo, re.I | re.M):
        extras.append(f"SERIE: {t['serie']}")
    if t is not None and F.modo_valido(t.get("modo")) != F.MODO_PADRAO and not re.search(r"^\s*modo\s*:", limpo, re.I | re.M):
        extras.append(f"MODO: {F.modo_valido(t.get('modo'))}")
    fmt = str((t or {}).get("formato") or "").strip()      # 3.3: o formato, o trio e o assunto do momento
    if fmt and fmt not in ("e_se", "ciencia") and not re.search(r"^\s*formato\s*:", limpo, re.I | re.M):
        extras.append(f"FORMATO: {fmt}")
    if str((t or {}).get("elenco") or "") == "trio" and not re.search(r"^\s*elenco\s*:", limpo, re.I | re.M):
        extras.append("ELENCO: trio")
    if str((t or {}).get("momento") or "").strip() and not re.search(r"^\s*momento\s*:", limpo, re.I | re.M):
        extras.append(f"MOMENTO: {str(t['momento']).strip()[:60]}")
    for chave in ("perigo", "emergencia"):                  # 3.3 (item 46): do tema da Sobrevivência
        v = str((t or {}).get(chave) or "").strip()
        if v and fmt == "sobrevivencia" and not re.search(rf"^\s*{chave}\s*:", limpo, re.I | re.M):
            extras.append(f"{chave.upper()}: {v}")
    extras.append(f"// GERADO POR IA ({origem}, {time.strftime('%d/%m/%Y')}) — confira os fatos antes de postar")
    extras += list(notas or [])
    linhas[i_tit + 1:i_tit + 1] = extras
    texto, avisos = F.revisar_roteiro("\n".join(linhas))
    texto, av_tit = ajustar_titulos_no_texto(texto)     # 3.3: o TITULO (e os TITULOS do POST) dentro das regras
    avisos = list(avisos) + av_tit
    try:                                                 # 3.4.2: a 1ª fala sem gancho (a IA às vezes ainda põe)
        import fabrica_direto as FD
        texto2, av_dir = FD.arrumar_texto(texto)
        if av_dir:
            texto = texto2.replace("// revisão: 3.4.2 — título e começo diretos (sem gancho)\n", "")
            avisos += av_dir
    except Exception as e:  # noqa: BLE001 — sem isso, o roteiro sai como a IA escreveu
        F.registrar_falha("começo direto", e)
    try:                                                 # 3.6: as falas com termo técnico ficam simples
        import fabrica_simples as FS
        texto2, av_s = FS.simplificar_texto(texto)
        if av_s:
            texto = texto2.replace(FS.MARCA + "\n", "")
            avisos += av_s
    except Exception as e:  # noqa: BLE001 — sem isso, as falas ficam como a IA escreveu
        F.registrar_falha("linguagem simples", e)
    ULTIMA_REVISAO[:] = avisos
    if avisos:                     # o que a revisão automática mexeu fica anotado no próprio roteiro
        linhas = texto.split("\n")
        i_tit = next((i for i, li in enumerate(linhas) if RE_TITULO.match(li)), 0)
        notas = [f"// revisão: {a}" for a in avisos[:6]]
        j = i_tit + 1 + len(extras)
        linhas[j:j] = notas
        texto = "\n".join(linhas)
    return texto.rstrip("\n") + "\n"


ULTIMA_REVISAO: list[str] = []     # avisos da última revisão automática (a interface mostra)


def ajustar_titulos_no_texto(texto: str, cfg: F.Cfg | None = None) -> tuple[str, list[str]]:
    """3.3 (item 18): o TITULO do roteiro e os TITULOS do POST dentro das regras (até 50 caracteres, sem #, sem
    "Você sabia", uma palavra-chave em MAIÚSCULAS). Devolve (texto, o que mudou)."""
    try:
        r = F.ler_roteiro_texto(texto)
    except Exception:  # noqa: BLE001
        r = None
    avisos: list[str] = []
    linhas = texto.split("\n")
    for i, li in enumerate(linhas):
        m = RE_TITULO.match(li)
        if m and not re.match(r"^\s*[*#_ ]*t[ií]tulos", li, re.I):
            velho = li[m.end():].strip()
            novo = validar_titulo(velho, r, cfg)
            if novo and novo != velho:
                linhas[i] = f"TITULO: {novo}"
                avisos.append(f"título ajustado às regras: \"{velho}\" -> \"{novo}\"")
            break
    for i, li in enumerate(linhas):
        m = re.match(r"^\s*[*_]*t[ií]tulos\s*[*_]*\s*:\s*(.*)$", li, re.I)
        if m:
            opcoes = [validar_titulo(x.strip(), r, cfg, usar_ia=False) for x in m.group(1).split("|") if x.strip()]
            novo = "TITULOS: " + " | ".join(x for x in opcoes if x)
            if novo.strip() != li.strip():
                linhas[i] = novo
    return "\n".join(linhas), avisos


def salvar_roteiro_tema(dados: dict, t: dict | None, texto: str, origem: str, notas: list[str] | None = None) -> Path:
    final = preparar_roteiro(texto, t, origem, notas)
    m = re.search(r"^\s*t[ií]tulo\s*:\s*(.+)$", final, re.I | re.M)
    destino = F.caminho_livre((t.get("titulo") if t else "") or (m.group(1).strip() if m else "") or "roteiro")
    F.P_ROTEIROS.mkdir(parents=True, exist_ok=True)
    destino.write_text(final, encoding="utf-8")
    if t is not None:
        t["roteiro"] = destino.name
        salvar_temas(dados)
    return destino


def importar_roteiros_colados(dados: dict, temas: list[dict], texto: str) -> list[Path]:
    """Modo manual: a resposta colada pode ter 1 ou vários roteiros (um por tema, na ordem)."""
    blocos = separar_roteiros(texto) or [texto]
    if len(temas) <= 1 and len(blocos) > 1:
        blocos = [texto]
    salvos = []
    for k, bloco in enumerate(blocos):
        t = temas[k] if k < len(temas) else None
        try:
            salvos.append(salvar_roteiro_tema(dados, t, bloco, "colado"))
        except ErroIA:
            continue
    if not salvos:
        raise ErroIA("não achei nenhum roteiro no texto colado (precisa ter TITULO: e cenas com '>').")
    return salvos


# ======================================================================
#  Conversando com a IA
# ======================================================================
def provedor(cfg: F.Cfg) -> str:
    p = (cfg.s("ia", "provedor", "manual") or "manual").strip().lower()
    return p if p in PROVEDORES else "manual"


def automatica(cfg: F.Cfg) -> bool:
    """True se há uma IA configurada que responde sozinha (com a chave preenchida)."""
    p = provedor(cfg)
    if p == "gemini":
        return bool(cfg.s("ia", "gemini_chave"))
    if p == "claude":
        return bool(cfg.s("ia", "claude_chave"))
    if p == "openai":
        return bool(cfg.s("ia", "openai_url"))
    return False


def descricao_ia(cfg: F.Cfg) -> str:
    p = provedor(cfg)
    if p == "manual":
        return "manual (copiar e colar)"
    if not automatica(cfg):
        return f"{PROVEDORES[p]} — falta a chave"
    return PROVEDORES[p]


class _ErroHTTP(ErroIA):
    def __init__(self, codigo: int, texto: str):
        super().__init__(texto)
        self.codigo = codigo
        self.texto = texto


def _mensagem_erro(corpo: str) -> str:
    try:
        d = json.loads(corpo)
        e = d.get("error", d)
        if isinstance(e, dict):
            return str(e.get("message") or e.get("type") or corpo)[:300]
        return str(e)[:300]
    except Exception:  # noqa: BLE001
        return corpo.strip()[:300]


def _http(url: str, corpo: dict | None, cab: dict, timeout: int = 180) -> Any:
    dados = json.dumps(corpo).encode("utf-8") if corpo is not None else None
    req = urllib.request.Request(url, data=dados, method="POST" if dados is not None else "GET",
                                 headers={"User-Agent": F.UA, "Content-Type": "application/json", **cab})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raise _ErroHTTP(e.code, _mensagem_erro(e.read().decode("utf-8", "replace")))
    except urllib.error.URLError as e:
        raise ErroIATemporario(f"sem conexão com o serviço de IA ({e.reason}). Confira a internet e o endereço.")
    except (TimeoutError, ConnectionError) as e:
        raise ErroIATemporario(f"a IA demorou demais ou a conexão caiu ({e.__class__.__name__}). Tente de novo.")


def _amigavel(e: _ErroHTTP, quem: str, modelo: str = "") -> ErroIA:
    if e.codigo in (401, 403):
        return ErroIA(f"{quem} recusou a chave da API (HTTP {e.codigo}). Confira a chave em Ajustes > IA. "
                      f"Detalhe: {e.texto}")
    if e.codigo == 404:
        return ErroIA(f"{quem} não achou o modelo \"{modelo}\" (HTTP 404). Confira o nome em Ajustes > IA.")
    if e.codigo == 429:
        return ErroIATemporario(f"{quem}: limite de uso atingido (HTTP 429). Espere um ou dois minutos — no plano "
                                f"grátis há limite por minuto e por dia. Detalhe: {e.texto}")
    if e.codigo >= 500 or e.codigo in (408, 409, 425):
        return ErroIATemporario(f"{quem} está sobrecarregado agora (HTTP {e.codigo}{', ' + modelo if modelo else ''}). "
                                "Isso é do lado do serviço e costuma passar em minutos.")
    return ErroIA(f"{quem} recusou o pedido (HTTP {e.codigo}): {e.texto}")


def _temperatura(cfg: F.Cfg) -> float:
    return max(0.0, min(1.5, cfg.f("ia", "criatividade", 0.9)))


# ---------------------------------------------------------------- Gemini
def modelos_gemini(chave: str) -> list[str]:
    d = _http("https://generativelanguage.googleapis.com/v1beta/models?pageSize=200", None,
              {"x-goog-api-key": chave}, timeout=40)
    return [m.get("name", "") for m in d.get("models", [])
            if "generateContent" in (m.get("supportedGenerationMethods") or [])]


def ordenar_modelos_gemini(nomes: list[str]) -> list[str]:
    """Modelos 'flash' do melhor para o pior: estáveis mais novos, depois prévias e, por último, os 'lite'.
    Os nomes mudam com o tempo, por isso a lista vem do próprio Google."""
    ruins = ("image", "tts", "audio", "live", "embedding", "thinking", "8b", "exp", "robotics",
             "computer", "native", "agent")
    cands = []
    for n in nomes:
        base = n.split("/")[-1]
        if "flash" not in base or any(r in base for r in ruins):
            continue
        m = re.search(r"gemini-(\d+(?:\.\d+)?)", base)
        if not m:
            continue
        lite = 1 if "lite" in base else 0
        estavel = 0 if "preview" in base else 1
        cands.append((-lite, estavel, float(m.group(1)), 1 if base.endswith("latest") else 0, -len(base), n))
    out = [c[-1] for c in sorted(cands, reverse=True)]
    apelido = next((n for n in nomes if n.endswith("gemini-flash-latest")), "")
    if apelido:
        out.insert(min(1, len(out)), apelido)
    return out or ["models/gemini-flash-latest"]


def escolher_modelo_gemini(nomes: list[str]) -> str:
    """O 'flash' estável mais novo."""
    fortes = [n for n in ordenar_modelos_gemini(nomes) if "lite" not in n.split("/")[-1]]
    return fortes[0] if fortes else ordenar_modelos_gemini(nomes)[0]


def _lista_gemini(cfg: F.Cfg, chave: str, renovar: bool = False) -> list[str]:
    """Modelos para tentar, em ordem: o escolhido e, se ele estiver sobrecarregado, os reservas."""
    pedido = (cfg.s("ia", "gemini_modelo", "auto") or "auto").strip()
    manual = [] if pedido.lower() == "auto" else [pedido if pedido.startswith("models/") else f"models/{pedido}"]
    lista: list[str] = []
    if not renovar and ARQ_MODELO_GEMINI.exists():
        try:
            d = json.loads(ARQ_MODELO_GEMINI.read_text(encoding="utf-8"))
            if time.time() - float(d.get("quando", 0)) < 3 * 86400 and d.get("modelo"):
                lista = [str(d["modelo"])] + [str(x) for x in (d.get("reservas") or []) if x != d["modelo"]]
        except Exception:  # noqa: BLE001
            lista = []
    if not lista:
        try:
            ordem = ordenar_modelos_gemini(modelos_gemini(chave))
        except _ErroHTTP as e:
            if manual:
                return manual
            raise _amigavel(e, "O Gemini")
        principal = escolher_modelo_gemini([*ordem])
        lista = [principal] + [m for m in ordem if m != principal]
        F.P_CACHE.mkdir(parents=True, exist_ok=True)
        ARQ_MODELO_GEMINI.write_text(json.dumps({"modelo": principal, "reservas": lista[1:6], "quando": time.time()}),
                                     encoding="utf-8")
    return manual + [m for m in lista if m not in manual]


def _modelo_gemini(cfg: F.Cfg, chave: str, renovar: bool = False) -> str:
    return _lista_gemini(cfg, chave, renovar)[0]


def _gemini(prompt: str, cfg: F.Cfg, sistema: str, json_saida: bool) -> str:
    chave = cfg.s("ia", "gemini_chave")
    if not chave:
        raise ErroIA("falta a chave do Gemini (Ajustes > IA). É grátis em aistudio.google.com/apikey.")
    gen: dict[str, Any] = {"temperature": _temperatura(cfg), "maxOutputTokens": 8192}
    if json_saida:
        gen["responseMimeType"] = "application/json"
    corpo: dict[str, Any] = {"contents": [{"role": "user", "parts": [{"text": prompt}]}], "generationConfig": gen}
    if sistema:
        corpo["systemInstruction"] = {"parts": [{"text": sistema}]}
    lista = _lista_gemini(cfg, chave)
    d: Any = None
    erro: _ErroHTTP | None = None
    renovou = False
    i = 0
    while i < min(len(lista), 3) and d is None:
        modelo = lista[i]
        url = f"https://generativelanguage.googleapis.com/v1beta/{modelo}:generateContent"
        for tentativa in range(2):
            try:
                d = _http(url, corpo, {"x-goog-api-key": chave})
                break
            except _ErroHTTP as e:
                erro = e
                if e.codigo in (400, 401, 403):
                    raise _amigavel(e, "O Gemini", modelo.split("/")[-1])
                if e.codigo in (500, 502, 503, 504) and tentativa == 0 and i == 0:
                    _espera(3.0)                # sobrecarga costuma passar em segundos: tenta mais uma vez
                    continue
                break                           # 404 (saiu do ar) ou 429 (limite deste modelo): vai para o próximo
        if d is None and erro is not None and erro.codigo == 404 and not renovou:
            renovou = True
            lista = _lista_gemini(cfg, chave, renovar=True)
            i = 0
            continue
        if d is None:
            i += 1
            if i < min(len(lista), 3):
                F.msg(f"   ↪ o Gemini ({modelo.split('/')[-1]}) está sobrecarregado; tentando "
                      f"{lista[i].split('/')[-1]}…", "fraco")
    if d is None:
        if erro is None:
            raise ErroIATemporario("o Gemini não respondeu.")
        raise _amigavel(erro, "O Gemini", lista[min(i, len(lista)) - 1].split("/")[-1] if lista else "")
    cands = d.get("candidates") or []
    if not cands:
        motivo = (d.get("promptFeedback") or {}).get("blockReason") or "sem resposta"
        raise ErroIA(f"o Gemini não respondeu ({motivo}).")
    partes = (cands[0].get("content") or {}).get("parts") or []
    texto = "".join(p.get("text", "") for p in partes if not p.get("thought"))
    if not texto.strip():
        raise ErroIA(f"o Gemini respondeu vazio ({cands[0].get('finishReason', '?')}). Tente de novo.")
    return texto


def visao_gemini(prompt: str, imagens: list[bytes], cfg: F.Cfg) -> str:
    """Pergunta ao Gemini sobre imagens (JPEG). Usado para conferir se a foto mostra o que a frase fala."""
    import base64
    chave = cfg.s("ia", "gemini_chave")
    if not chave:
        raise ErroIA("falta a chave do Gemini.")
    partes: list[dict] = [{"inlineData": {"mimeType": "image/jpeg", "data": base64.b64encode(b).decode("ascii")}}
                          for b in imagens]
    partes.append({"text": prompt})
    corpo = {"contents": [{"role": "user", "parts": partes}],
             "generationConfig": {"temperature": 0.1, "maxOutputTokens": 1024, "responseMimeType": "application/json"}}
    lista = _lista_gemini(cfg, chave)
    ultimo: Exception | None = None
    for modelo in lista[:2]:
        url = f"https://generativelanguage.googleapis.com/v1beta/{modelo}:generateContent"
        try:
            d = _http(url, corpo, {"x-goog-api-key": chave}, timeout=90)
        except _ErroHTTP as e:
            ultimo = e
            if e.codigo == 429:
                raise ErroIATemporario("limite do Gemini atingido")
            if e.codigo in (500, 502, 503, 504, 404):
                continue
            raise _amigavel(e, "O Gemini", modelo.split("/")[-1])
        partes_r = (((d or {}).get("candidates") or [{}])[0].get("content") or {}).get("parts") or []
        texto = "".join(x.get("text", "") for x in partes_r if not x.get("thought"))
        if texto.strip():
            return texto
    raise ErroIATemporario(f"o Gemini não respondeu ({ultimo})" if ultimo else "o Gemini não respondeu")


# ---------------------------------------------------------------- Claude
def _claude(prompt: str, cfg: F.Cfg, sistema: str, max_tokens: int) -> str:
    chave = cfg.s("ia", "claude_chave")
    if not chave:
        raise ErroIA("falta a chave do Claude (Ajustes > IA). Crie em console.anthropic.com.")
    modelo = cfg.s("ia", "claude_modelo", "claude-sonnet-5-5") or "claude-sonnet-5-5"
    corpo: dict[str, Any] = {"model": modelo, "max_tokens": max_tokens,
                             "messages": [{"role": "user", "content": prompt}],
                             "temperature": min(1.0, _temperatura(cfg))}
    if sistema:
        corpo["system"] = sistema
    cab = {"x-api-key": chave, "anthropic-version": "2023-06-01"}
    try:
        d = _http("https://api.anthropic.com/v1/messages", corpo, cab)
    except _ErroHTTP as e:
        if e.codigo == 400 and "temperature" in e.texto.lower():
            corpo.pop("temperature", None)
            try:
                d = _http("https://api.anthropic.com/v1/messages", corpo, cab)
            except _ErroHTTP as e2:
                raise _amigavel(e2, "O Claude", modelo)
        else:
            raise _amigavel(e, "O Claude", modelo)
    texto = "".join(b.get("text", "") for b in d.get("content", []) if b.get("type") == "text")
    if not texto.strip():
        raise ErroIA(f"o Claude respondeu vazio ({d.get('stop_reason', '?')}).")
    return texto


# ---------------------------------------------------------------- compatível com OpenAI
def nome_servico(url: str) -> str:
    """'https://api.groq.com/openai/v1' -> 'Groq' (para as mensagens)."""
    host = urllib.parse.urlsplit(url or "").hostname or ""
    for chave_, nome in (("groq", "Groq"), ("openrouter", "OpenRouter"), ("openai.com", "OpenAI"),
                         ("deepseek", "DeepSeek"), ("mistral", "Mistral"), ("together", "Together"),
                         ("cerebras", "Cerebras"), ("localhost", "IA local"), ("127.0.0.1", "IA local")):
        if chave_ in host:
            return nome
    return "a IA compatível"


def _base_openai(cfg: F.Cfg) -> str:
    base = (cfg.s("ia", "openai_url") or "").strip().rstrip("/")
    return base[: -len("/chat/completions")] if base.endswith("/chat/completions") else base


def _modelo_openai(cfg: F.Cfg, base: str, cab: dict) -> str:
    """O modelo escrito em Ajustes > IA ou, se estiver vazio, um bom modelo que o serviço tenha (fica guardado)."""
    pedido = (cfg.s("ia", "openai_modelo") or "").strip()
    if pedido and pedido.lower() != "auto":
        return pedido
    try:
        d0 = json.loads(ARQ_MODELO_OPENAI.read_text(encoding="utf-8"))
        if d0.get("base") == base and d0.get("modelo") and time.time() - float(d0.get("quando", 0)) < 3 * 86400:
            return str(d0["modelo"])
    except Exception:  # noqa: BLE001
        pass
    try:
        d = _http(base + "/models", None, cab, timeout=40)
    except _ErroHTTP as e:
        raise _amigavel(e, nome_servico(base).capitalize())
    ids = [str(x.get("id")) for x in (d.get("data") or []) if isinstance(x, dict) and x.get("id")]
    modelo = next((m for m in PREFERIDOS_OPENAI if m in ids), "") or \
        next((m for m in ids if not any(r in m.lower() for r in _NAO_CONVERSA)), "")
    if not modelo:
        raise ErroIA(f"não achei um modelo de texto em {nome_servico(base)}. Escreva o nome do modelo em Ajustes > IA.")
    F.P_CACHE.mkdir(parents=True, exist_ok=True)
    ARQ_MODELO_OPENAI.write_text(json.dumps({"base": base, "modelo": modelo, "quando": time.time()}), encoding="utf-8")
    return modelo


def _openai(prompt: str, cfg: F.Cfg, sistema: str, max_tokens: int) -> str:
    base = _base_openai(cfg)
    if not base:
        raise ErroIA("preencha o endereço do serviço compatível com OpenAI (Conexões > Outra IA compatível).")
    url = base + "/chat/completions"
    chave = cfg.s("ia", "openai_chave")
    cab = {"Authorization": f"Bearer {chave}"} if chave else {}
    modelo = _modelo_openai(cfg, base, cab)
    quem = nome_servico(base)
    msgs = ([{"role": "system", "content": sistema}] if sistema else []) + [{"role": "user", "content": prompt}]
    corpo: dict[str, Any] = {"model": modelo, "messages": msgs, "temperature": _temperatura(cfg),
                             "max_tokens": max_tokens}
    if "gpt-oss" in modelo:
        corpo["reasoning_effort"] = "low"       # pensa menos e responde mais rápido (sobra limite no plano grátis)
    d: Any = None
    tentativas_ocupado = 0
    for _ in range(6):
        try:
            d = _http(url, corpo, cab)
            break
        except _ErroHTTP as e:
            t = e.texto.lower()
            if e.codigo == 400 and "max_tokens" in t and "max_tokens" in corpo:
                corpo["max_completion_tokens"] = corpo.pop("max_tokens")      # modelos novos da OpenAI
                continue
            if e.codigo == 400 and "temperature" in t and "temperature" in corpo:
                corpo.pop("temperature")
                continue
            if e.codigo == 400 and "reasoning" in t and "reasoning_effort" in corpo:
                corpo.pop("reasoning_effort")
                continue
            if e.codigo == 404 and not (cfg.s("ia", "openai_modelo") or "").strip():
                ARQ_MODELO_OPENAI.unlink(missing_ok=True)           # o modelo automático saiu do ar: escolhe outro
                corpo["model"] = modelo = _modelo_openai(cfg, base, cab)
                continue
            if e.codigo in (429, 500, 502, 503, 504) and tentativas_ocupado < 1:
                tentativas_ocupado += 1
                _espera(4.0)
                continue
            raise _amigavel(e, quem.capitalize() if quem[0].islower() else quem, modelo)
    if d is None:
        raise ErroIA("o serviço de IA recusou o pedido.")
    try:
        texto = d["choices"][0]["message"]["content"] or ""
    except (KeyError, IndexError, TypeError):
        raise ErroIA(f"resposta inesperada do serviço de IA: {str(d)[:200]}")
    if isinstance(texto, list):                       # alguns servidores mandam partes
        texto = "".join(p.get("text", "") for p in texto if isinstance(p, dict))
    if not str(texto).strip():
        raise ErroIA("o serviço de IA respondeu vazio.")
    return str(texto)


def _espera(seg: float) -> None:
    """Espera um pouco entre tentativas (dá para cancelar a produção no meio)."""
    fim = time.time() + seg
    while time.time() < fim:
        F.checar_cancelamento()
        time.sleep(min(0.25, max(0.0, fim - time.time())))


def configurado(p: str, cfg: F.Cfg) -> bool:
    """Esse serviço tem o que precisa para responder sozinho?"""
    if p == "gemini":
        return bool(cfg.s("ia", "gemini_chave"))
    if p == "claude":
        return bool(cfg.s("ia", "claude_chave"))
    if p == "openai":
        return bool(_base_openai(cfg))
    return False


def nome_curto(p: str, cfg: F.Cfg) -> str:
    return {"gemini": "Gemini", "claude": "Claude"}.get(p) or nome_servico(_base_openai(cfg))


def reservas(cfg: F.Cfg) -> list[str]:
    """As outras IAs configuradas, na ordem em que entram se a principal falhar."""
    if not cfg.b("ia", "reserva", True):
        return []
    principal = provedor(cfg)
    return [p for p in ("openai", "gemini", "claude") if p != principal and configurado(p, cfg)]


def quem_respondeu() -> str:
    """O serviço que respondeu o último pedido desta thread ("gemini", "openai"...)."""
    return getattr(_LOCAL, "quem", "")


def _chamar(p: str, prompt: str, cfg: F.Cfg, sistema: str, json_saida: bool, max_tokens: int) -> str:
    if p == "gemini":
        return _gemini(prompt, cfg, sistema, json_saida)
    if p == "claude":
        return _claude(prompt, cfg, sistema, max_tokens)
    if p == "openai":
        return _openai(prompt, cfg, sistema, max_tokens)
    raise ErroIA("a IA está no modo manual (copiar e colar). Para automático, escolha um serviço em Ajustes > IA.")


_FORA: dict[str, float] = {}         # serviço que acabou de falhar -> até quando a reserva vai na frente


def chamar_ia(prompt: str, cfg: F.Cfg, sistema: str = "", json_saida: bool = False, max_tokens: int = 4096) -> str:
    """Pede à IA principal; se ela falhar (sobrecarga, limite, chave...), passa para a reserva configurada.
    Depois de uma falha passageira, por 3 minutos a reserva vai na frente (não fica esperando à toa)."""
    p = provedor(cfg)
    _LOCAL.quem = ""
    if p == "manual":
        return _chamar(p, prompt, cfg, sistema, json_saida, max_tokens)
    ordem = [p] + reservas(cfg)
    if len(ordem) > 1 and _FORA.get(p, 0) > time.time():
        ordem = ordem[1:] + [p]
        F.msg(f"   ↪ {nome_curto(p, cfg)} falhou há pouco; usando a reserva primeiro: {nome_curto(ordem[0], cfg)}", "fraco")
    falhas: list[str] = []
    ultimo: ErroIA | None = None
    for k, q in enumerate(ordem):
        if k:
            F.msg(f"   ↪ {nome_curto(ordem[k - 1], cfg)} falhou ({str(ultimo)[:90]}); tentando "
                  f"{nome_curto(q, cfg)}{' (reserva)' if q != p else ''}…", "aviso")
        try:
            texto = _chamar(q, prompt, cfg, sistema, json_saida, max_tokens)
        except F.Cancelado:
            raise
        except ErroIA as e:
            ultimo = e
            falhas.append(f"{nome_curto(q, cfg)}: {e}")
            if isinstance(e, ErroIATemporario):
                _FORA[q] = time.time() + 180
            continue
        _FORA.pop(q, None)
        _LOCAL.quem = q
        if q != p:
            F.msg(f"   ✓ {nome_curto(q, cfg)} respondeu no lugar do {nome_curto(p, cfg)}.", "info")
        return texto
    if len(ordem) == 1 and ultimo is not None:
        if isinstance(ultimo, ErroIATemporario):
            outra = any(configurado(x, cfg) for x in ("openai", "gemini", "claude") if x != p)
            dica = ("Dica: ligue a \"IA reserva\" em Ajustes > IA para a Fábrica usar a outra IA nessas horas."
                    if outra else "Dica: conecte uma IA reserva grátis (Groq, em Conexões > Outra IA compatível) "
                                  "e a Fábrica passa para ela sozinha quando isso acontecer.")
            raise ErroIATemporario(f"{ultimo} {dica}")
        raise ultimo
    tipo = ErroIATemporario if all("HTTP 4" not in f or "429" in f for f in falhas) else ErroIA
    raise tipo("nenhuma IA conseguiu responder agora — " + " | ".join(falhas))


def _modelo_de(p: str, cfg: F.Cfg) -> str:
    try:
        if p == "gemini":
            return _modelo_gemini(cfg, cfg.s("ia", "gemini_chave")).split("/")[-1]
        if p == "claude":
            return cfg.s("ia", "claude_modelo") or "claude-sonnet-5-5"
        if p == "openai":
            chave = cfg.s("ia", "openai_chave")
            return _modelo_openai(cfg, _base_openai(cfg), {"Authorization": f"Bearer {chave}"} if chave else {})
    except Exception:  # noqa: BLE001
        pass
    return "?"


def testar(cfg: F.Cfg) -> str:
    """Pergunta rápida à IA principal e às reservas. Devolve uma frase para mostrar."""
    p = provedor(cfg)
    partes, alguma = [], False
    for q in ([p] if p != "manual" else []) + reservas(cfg):
        rot = nome_curto(q, cfg) + (" (reserva)" if q != p else "")
        try:
            resp = _chamar(q, "Responda apenas com a palavra OK.", cfg, "", False, 300).strip()
            partes.append(f"{rot} respondeu \"{F.remover_emojis(resp)[:20]}\" — modelo {_modelo_de(q, cfg)}")
            alguma = True
        except ErroIA as e:
            partes.append(f"{rot} falhou: {str(e).rstrip('. ')}")
    if p == "manual" and not partes:
        raise ErroIA("a IA está no modo manual (copiar e colar). Para automático, escolha um serviço em Ajustes > IA.")
    if not alguma:
        raise ErroIA(" | ".join(partes))
    return ". ".join(partes) + "."


# ======================================================================
#  Tarefas completas (usadas pela interface)
# ======================================================================
def conferir_fontes(temas: list[dict], cfg: F.Cfg | None = None) -> int:
    """Procura cada ideia na Wikipédia e guarda o link da fonte (t["fonte"]). Devolve quantas ficaram sem."""
    cfg = cfg or F.carregar_cfg()
    if not cfg.b("ia", "usar_fontes", True):
        return 0
    sem = 0
    for t in temas:
        F.checar_cancelamento()
        try:
            it = FT.achar_artigo(t["titulo"], t.get("wiki", ""))
        except Exception:  # noqa: BLE001
            it = None
        if it:
            t["fonte"], t["wiki"] = it["url"], it["titulo"]
        else:
            t["fonte"] = ""
            sem += 1
        t["conferido"] = time.strftime("%Y-%m-%d")
    return sem


def conferir_todas(cfg: F.Cfg | None = None, passo: Any = None) -> tuple[int, int]:
    """Confere na Wikipédia as ideias que ainda não foram conferidas. Devolve (conferidas, sem fonte)."""
    dados = carregar_temas()
    pend = [t for t in dados["temas"] if not t.get("conferido")]
    sem = 0
    for i, t in enumerate(pend, 1):
        if passo:
            passo(f"Conferindo {i}/{len(pend)}: {t['titulo']}")
        sem += conferir_fontes([t], cfg)
    atual = carregar_temas()                 # junta com o que a interface mudou enquanto isso
    por_id = {t["id"]: t for t in pend}
    for t in atual["temas"]:
        if t["id"] in por_id:
            for k in ("fonte", "wiki", "conferido"):
                t[k] = por_id[t["id"]].get(k, t.get(k, ""))
    salvar_temas(atual)
    return len(pend), sem


def gerar_temas(cfg: F.Cfg, n: int = 10, foco: str = "", serie: str = "", modo: str = "fatos") -> list[dict]:
    modo = F.modo_valido(modo)
    dados = carregar_temas()
    texto = chamar_ia(prompt_temas(dados, n, foco, serie if modo == "fatos" else "", modo), cfg, json_saida=True)
    novos = interpretar_temas(texto)
    for x in novos:
        x["modo"] = modo
        if serie and modo == "fatos":
            x["serie"] = serie
    sem = conferir_fontes(novos, cfg) if novos else 0
    dados = carregar_temas()                         # relê: a interface pode ter mudado algo enquanto isso
    entraram = adicionar_temas(dados, novos, "ia")
    for t in entraram:                               # adicionar_temas cria o registro: copia a fonte achada
        orig = next((x for x in novos if _norm(str(x.get("titulo") or "")) == _norm(t["titulo"])), None)
        if orig:
            t["fonte"], t["wiki"] = orig.get("fonte", ""), orig.get("wiki", t.get("wiki", ""))
            t["conferido"] = orig.get("conferido", "")
    if not entraram:
        if not novos:
            raise ErroIA("a IA não mandou ideias no formato esperado. Tente de novo.")
        raise ErroIA("a IA só repetiu ideias que você já tem. Tente com um foco diferente.")
    salvar_temas(dados)
    if sem:
        F.msg(f"   ⚠ {sem} ideia(s) sem artigo na Wikipédia (marcadas \"sem fonte\": confira se são reais)", "aviso")
    return entraram


def importar_temas_colados(texto: str, serie: str = "", modo: str = "") -> list[dict]:
    novos = interpretar_temas(texto)
    for x in novos:
        if serie:
            x["serie"] = serie
        if modo:
            x["modo"] = F.modo_valido(modo)
    dados = carregar_temas()
    entraram = adicionar_temas(dados, novos, "colado")
    if not entraram:
        raise ErroIA("não achei ideias novas no texto colado (cole a resposta inteira da IA).")
    salvar_temas(dados)
    return entraram


def _alongar(texto: str, pedido: str, cfg: F.Cfg) -> str:
    """Se a IA escreveu curto demais, pede de novo uma vez (fica com o mais comprido)."""
    _nome, tam = F.tamanho_roteiro(cfg)
    (p_min, p_max), (c_min, c_max) = tam["palavras"], tam["cenas"]
    est = F.estimar_roteiro(F.extrair_roteiro_ia(texto), cfg)
    if est["palavras"] < 0.8 * p_min or est["cenas"] < max(3, c_min - 2):
        texto2 = chamar_ia(pedido + f"\n\nATENÇÃO: uma versão anterior ficou curta demais ({est['palavras']} palavras, "
                           f"{est['cenas']} cenas). Escreva de {p_min} a {p_max} palavras de narração em "
                           f"{c_min} a {c_max} cenas.", cfg, max_tokens=4096)
        est2 = F.estimar_roteiro(F.extrair_roteiro_ia(texto2), cfg)
        if est2["palavras"] > est["palavras"]:
            return texto2
    return texto


def _checar(texto: str, mat: dict, cfg: F.Cfg) -> list[dict] | None:
    try:
        resp = chamar_ia(FT.prompt_checagem(F.extrair_roteiro_ia(texto), mat), cfg, json_saida=True, max_tokens=2048)
    except ErroIA:
        return None
    return FT.interpretar_checagem(resp)


def termos_do_texto(texto: str) -> list[str]:
    """3.3: os termos técnicos sem explicação no roteiro (a mesma conta da nota de retenção)."""
    import fabrica_retencao as FR
    try:
        r = F.ler_roteiro_texto(F.extrair_roteiro_ia(texto), "termos")
    except Exception:  # noqa: BLE001
        return []
    return FR.termos_sem_explicacao(r)


def prompt_explicar_termos(roteiro: str, termos: list[str]) -> str:
    return ("Este roteiro de vídeo curto usa termos que um jovem de 12 anos não conhece, sem explicar: "
            + ", ".join(termos) + ".\n\nReescreva SÓ as falas onde cada termo aparece pela primeira vez, explicando o "
            "termo na mesma fala, em até dez palavras, com uma comparação do dia a dia. Exemplo: \"A cidade sumiu no "
            "*smog* tóxico, uma névoa de fumaça e poluição que arde o nariz.\" Mantenha todo o resto exatamente igual: "
            "o cabeçalho, as linhas que começam com \">\" e \"@\", a ordem das cenas, as *palavras-chave* e o bloco "
            "POST. Devolva o roteiro inteiro, sem comentários antes ou depois.\n\nROTEIRO:\n" + roteiro)


def _explicar_termos(texto: str, cfg: F.Cfg, avisa: Any) -> str:
    """3.3 (item 4): com a IA ligada, pede a explicação dos termos difíceis que ficaram sem explicação."""
    if not cfg.b("ia", "explicar_termos", True):
        return texto
    termos = termos_do_texto(texto)
    if not termos:
        return texto
    avisa(f"📖 {len(termos)} termo(s) sem explicação ({', '.join(termos[:4])}): pedindo a explicação…")
    try:
        texto2 = chamar_ia(prompt_explicar_termos(F.extrair_roteiro_ia(texto), termos), cfg, max_tokens=4096)
    except ErroIA:
        return texto
    if not re.search(r"^\s*>", F.extrair_roteiro_ia(texto2), re.M):
        return texto
    return texto2 if len(termos_do_texto(texto2)) < len(termos) else texto


GANCHO_MAX = 12          # 3.3 (item 43): palavras no máximo na fala da cena 1


def palavras_do_gancho(texto: str) -> int:
    try:
        r = F.ler_roteiro_texto(F.extrair_roteiro_ia(texto), "gancho")
        return len(re.findall(r"[\wÀ-ÿ]+", (r.cenas[0].texto if r.cenas else "").replace("*", "")))
    except Exception:  # noqa: BLE001
        return 0


def prompt_gancho_curto(roteiro: str, n: int) -> str:
    import fabrica_direto as FD
    if FD.ligado():                          # 3.4.2: a 1ª fala é o título dito direto (sem gancho)
        regra = ("vai direto ao assunto (o título dito em voz alta), sem frase de efeito e sem dois pontos, e nada é "
                 "inventado")
    else:
        regra = "as DUAS PRIMEIRAS palavras levam o assunto e o impacto, o fato mais estranho continua lá e nada é inventado"
    return ("A primeira fala deste roteiro de vídeo curto (a cena 1) tem " + str(n) + " palavras. "
            f"Reescreva SÓ essa fala com no máximo {GANCHO_MAX} palavras: {regra}. O que sobrar pode ir para o começo "
            "da fala da cena 2. Não mude mais nada. Responda com o roteiro completo, no mesmo formato.\n\n"
            f"ROTEIRO:\n<<<\n{roteiro}\n>>>")


def _gancho_curto(texto: str, cfg: F.Cfg, avisa: Any) -> str:
    """3.3 (item 43): gancho comprido (mais de 12 palavras) passava sem correção: a IA encurta só ele.
    3.6: no começo sem gancho (já explicando), a 1ª fala é explicação: fica como a IA escreveu."""
    import fabrica_direto as FD
    m_ = re.search(r"^\s*MODO\s*:\s*(\S+)", F.extrair_roteiro_ia(texto), re.I | re.M)
    if FD.explicando(cfg, m_.group(1) if m_ else ""):
        return texto
    n = palavras_do_gancho(texto)
    if n <= GANCHO_MAX:
        return texto
    avisa(f"🪝 gancho com {n} palavras: pedindo uma versão de até {GANCHO_MAX}…")
    try:
        texto2 = chamar_ia(prompt_gancho_curto(F.extrair_roteiro_ia(texto), n), cfg, max_tokens=4096)
    except ErroIA:
        return texto
    if not re.search(r"^\s*>", F.extrair_roteiro_ia(texto2), re.M):
        return texto
    return texto2 if 0 < palavras_do_gancho(texto2) < n else texto


def escrever_com_fonte(pedido: str, tema: str, t: dict | None, cfg: F.Cfg,
                       passo: Any = None, base: str = "") -> tuple[str, list[str]]:
    """Escreve o roteiro em cima da fonte da Wikipédia e confere os fatos. Devolve (texto, notas //).
    3.3 (item 44): `base` (o rascunho, as ideias ou o roteiro antigo do Samuel) entra como fonte também: a IA só
    usa o que está nela ou na Wikipédia, e a checagem de fatos confere com as duas."""
    def avisa(txt: str) -> None:
        F.msg(f"   {txt}", "fraco")
        if passo:
            passo(txt)
    usar = cfg.b("ia", "usar_fontes", True)
    mat = None
    # 3.5: nas Histórias, só procura a fonte quando a ideia indicou o artigo (história real). Procurar pelo tema
    # achava artigos sem nada a ver ("O Agente Secreto" para "Avó acha receita secreta") e a checagem marcava a
    # história inventada inteira como "sem confirmação".
    hist = bool(re.search(r"^\s*MODO:\s*historias", pedido, re.I | re.M)) or F.e_historia((t or {}).get("modo", ""))
    sem_busca = hist and not str((t or {}).get("wiki") or "").strip() and not base.strip()
    if usar and not sem_busca:
        avisa("📚 procurando a fonte na Wikipédia…")
        mat = fonte_do_tema(t, tema, cfg)
        if mat:
            F.msg("   📚 fonte: " + "; ".join(a["titulo"] for a in mat["artigos"]), "fraco")
        elif not base.strip():
            F.msg("   ⚠ não achei esse tema na Wikipédia: o roteiro sai marcado para você conferir os fatos.", "aviso")
    if base.strip():
        mat = _mat_com_base(mat, base)
    pedido_final = pedido + (FT.bloco_prompt(mat) if mat else "")
    avisa("✎ escrevendo o roteiro…")
    texto = _alongar(chamar_ia(pedido_final, cfg, max_tokens=4096), pedido_final, cfg)
    texto = _explicar_termos(texto, cfg, avisa)                  # 3.3: termo difícil sempre explicado
    texto = _gancho_curto(texto, cfg, avisa)                     # 3.3 (item 43): gancho de até 12 palavras
    if not usar:
        return texto, []
    if hist and re.search(r"^\s*HISTORIA:\s*inventada", F.extrair_roteiro_ia(texto), re.I | re.M):
        return texto, ["// HISTÓRIA INVENTADA: é ficção, não passa pela checagem de fatos"]   # 3.5
    problemas: list[dict] | None = None
    if mat and cfg.b("ia", "checar_fatos", True):
        avisa("🔎 conferindo os fatos com a fonte…")
        problemas = _checar(texto, mat, cfg)
        if problemas:
            F.msg(f"   🔎 {len(problemas)} trecho(s) sem confirmação na fonte; pedindo a correção…", "aviso")
            try:
                texto2 = chamar_ia(FT.prompt_correcao(F.extrair_roteiro_ia(texto), problemas, mat), cfg, max_tokens=4096)
                if re.search(r"^\s*>", F.extrair_roteiro_ia(texto2), re.M):
                    prob2 = _checar(texto2, mat, cfg)
                    if prob2 is not None and len(prob2) < len(problemas):
                        texto, problemas = texto2, prob2
            except ErroIA:
                pass
        elif problemas is not None:
            F.msg("   ✓ fatos conferidos com a fonte", "ok")
    elif mat:
        return texto, [f"// FONTE: {u}" for u in mat["urls"][:2]]
    return texto, FT.notas_checagem(problemas, mat)


def _mat_com_base(mat: dict | None, base: str) -> dict:
    """3.3 (item 44): a base do Samuel entra como fonte (junto com a Wikipédia, se ela achou o tema)."""
    base = F.normalizar_linhas(base).strip()[:7000]
    item = {"titulo": "Base do roteiro (do Samuel)", "url": "base"}
    if mat:
        m = dict(mat)
        m["texto"] = f"[BASE DO ROTEIRO, do Samuel]\n{base}\n\n[WIKIPÉDIA]\n{mat['texto']}"
        m["artigos"] = [item] + list(mat.get("artigos") or [])
        return m
    return {"artigos": [item], "urls": [], "texto": base}


ACOES_BASE = ("zero", "base", "melhorar")
BLOCO_BASE = """

==================== BASE DO ROTEIRO ====================
O Samuel mandou uma base para este vídeo (ideias, tópicos, um texto ou um roteiro antigo). Ela vai no fim, junto da
FONTE. Use as ideias e os fatos dela: a ordem que ele pensou, os detalhes, os números. Complete só com a FONTE
(se houver). Não invente fato que não esteja na base nem na fonte. Tudo o mais segue as regras acima."""
BLOCO_MELHORAR = """

==================== MELHORAR ESTE ROTEIRO ====================
Abaixo está um roteiro pronto (o "ROTEIRO PARA MELHORAR"). Melhore: mantenha o que está bom (os fatos, as frases
fortes, a ordem que funciona) e reescreva o resto com as regras acima (gancho com duas palavras fortes, pequenas
missões, virada, escada, revelação na penúltima cena, números por extenso, termos explicados, nenhum pedido no
meio). Não invente fato que não esteja no roteiro nem na FONTE. Responda com o roteiro completo, no FORMATO.

ROTEIRO PARA MELHORAR:
<<<
{texto}
>>>"""


def titulo_da_base(base: str) -> str:
    """O assunto de uma base: o TITULO: de um roteiro colado, ou a primeira linha com texto."""
    m = re.search(r"^\s*t[ií]tulo\s*:\s*(.+)$", base or "", re.I | re.M)
    if m:
        return m.group(1).strip()[:90]
    for li in F.normalizar_linhas(base or "").split("\n"):
        li = re.sub(r"^[\s>\-*•#\d.)]+", "", li).strip()
        if len(li) >= 4:
            return li[:90]
    return ""


def pedido_com_base(tema: str, base: str, modo: str, cfg: F.Cfg, acao: str = "base",
                    dupla: tuple | None = None, formato: str = "", momento: str = "") -> str:
    """3.3 (item 44): o pedido completo (tema, base e regras), para a IA automática ou para colar na IA do Samuel.
    formato = o formato do Minuto Periódico (o pedido é o PROMPT do formato); momento = o assunto do momento."""
    acao = acao if acao in ACOES_BASE else "base"
    tema = (tema or "").strip() or titulo_da_base(base) or "o assunto da base"
    pedido = F.montar_prompt_ia(tema, cfg, modo, dupla, formato, momento)
    if acao == "melhorar" and base.strip():
        bloco = BLOCO_MELHORAR
        import fabrica_direto as FD
        if FD.explicando(cfg, modo):          # 3.6: começa explicando e recapitula no fim
            bloco = bloco.replace("(gancho com duas palavras fortes, pequenas",
                                  "(sem gancho: a 1ª fala já explica, sem pergunta e sem anunciar o tema; a última "
                                  "fala recapitula com o tema do vídeo; pequenas")
        elif FD.ligado(cfg):                 # 3.4.2: melhorar também tira o gancho
            bloco = bloco.replace("(gancho com duas palavras fortes, pequenas",
                                  "(começo direto: a 1ª fala é o título, sem gancho nem dois pontos; pequenas")
        return pedido + bloco.replace("{texto}", F.normalizar_linhas(base).strip()[:9000])
    if acao == "base" and base.strip():
        return pedido + BLOCO_BASE + "\n\nBASE:\n<<<\n" + F.normalizar_linhas(base).strip()[:7000] + "\n>>>"
    return pedido


def escrever_com_base(tema: str, base: str, cfg: F.Cfg, modo: str = "fatos", acao: str = "base",
                      formato: str = "", passo: Any = None, destino: Path | None = None, momento: str = "",
                      elenco: str = "") -> dict:
    """3.3 (item 44): "Escrever do zero" (só o tema), "Escrever a partir da base" (a IA usa as ideias e os fatos da
    base e completa com a fonte) ou "Melhorar este roteiro" (mantém o que está bom e reescreve o resto).
    A base passa pela checagem de fatos (junto com a fonte) e pela nota de retenção.
    destino = o roteiro salvo que está sendo melhorado: a versão nova NÃO substitui sozinha (fica em
    _cache/melhorias para o antes e depois); sem destino, salva um roteiro novo.
    Devolve {"arquivo", "antes", "depois", "nota_antes", "nota_depois", "titulo"}."""
    acao = acao if acao in ACOES_BASE else "base"
    if acao != "zero" and not (base or "").strip():
        raise ErroIA("cole a base do roteiro (ideias, tópicos, um texto ou o roteiro antigo).")
    modo = F.modo_valido(modo)
    tema_busca = (tema or "").strip() or titulo_da_base(base)
    if not tema_busca:
        raise ErroIA("escreva o tema do vídeo.")
    antes_r = None
    if acao == "melhorar":
        try:
            antes_r = F.ler_roteiro_texto(base, "antes")
        except Exception:  # noqa: BLE001
            antes_r = None
    import fabrica_formatos as FFMT
    if antes_r is not None and not formato:              # melhorar: o formato, o trio e o momento do roteiro
        formato = FFMT.do_roteiro(antes_r)
        momento = momento or getattr(antes_r, "momento", "")
    fmt = FFMT.formato_valido(formato, modo) if F.tem_elenco(modo) else ""
    if fmt:
        modo = "ciencia" if fmt == "ciencia" else FFMT.modo_do_formato(fmt)
    t = {"titulo": tema_busca, "modo": modo, "wiki": "", "serie": (antes_r.serie if antes_r else "") or "",
         "formato": fmt, "momento": (momento or "").strip(), "elenco": "trio" if str(elenco).lower() == "trio" else ""}
    dupla = None
    if F.tem_elenco(modo):
        dupla = tuple(antes_r.dupla) if antes_r is not None and antes_r.dupla else dupla_do_pedido(modo, cfg, elenco)
        if len(dupla) >= 3:
            t["elenco"] = "trio"
    pedido = pedido_com_base(tema_busca, base, modo, cfg, acao, dupla, fmt, momento)
    texto, notas = escrever_com_fonte(pedido, tema_busca, t, cfg, passo, base=base if acao != "zero" else "")
    origem = {"zero": _origem(cfg), "base": f"{_origem(cfg)} a partir da base",
              "melhorar": f"{_origem(cfg)}, melhorado"}[acao]
    if destino is not None:
        final = preparar_roteiro(texto, t if modo != F.MODO_PADRAO or t["serie"] or t["momento"] else None, origem,
                                 notas)
        pasta = F.P_CACHE / "melhorias"
        pasta.mkdir(parents=True, exist_ok=True)
        arq = pasta / destino.name
        arq.write_text(final, encoding="utf-8")
        antes_txt = F.ler_texto(destino)
    else:
        arq = salvar_roteiro_tema(carregar_temas(), t if modo != F.MODO_PADRAO or t["momento"] else None, texto,
                                  origem, notas)
        final = F.ler_texto(arq)
        antes_txt = base if acao == "melhorar" else ""
    return {"arquivo": arq, "antes": antes_txt, "depois": final, "titulo": F.titulo_rapido(arq),
            "nota_antes": nota_do_texto(antes_txt) if antes_txt else None, "nota_depois": nota_do_texto(final)}


def nota_do_texto(texto: str) -> int | None:
    """A nota de retenção (0 a 100) de um roteiro em texto."""
    try:
        import fabrica_retencao as FR
        return int(FR.analisar(texto, F.carregar_cfg())["nota"])
    except Exception:  # noqa: BLE001
        return None


def aplicar_melhoria(destino: Path) -> Path:
    """3.3 (item 44): troca o roteiro pela versão melhorada e guarda a anterior em roteiros/_versoes."""
    novo = F.P_CACHE / "melhorias" / destino.name
    if not novo.exists():
        raise ErroIA("a versão melhorada não existe mais: peça para melhorar de novo.")
    versoes = F.P_ROTEIROS / "_versoes"
    versoes.mkdir(parents=True, exist_ok=True)
    if destino.exists():
        (versoes / f"{destino.stem}_{time.strftime('%Y%m%d_%H%M%S')}.txt").write_text(F.ler_texto(destino),
                                                                                     encoding="utf-8")
    destino.write_text(F.ler_texto(novo), encoding="utf-8")
    novo.unlink(missing_ok=True)
    return destino


def gerar_roteiro(tid: str, cfg: F.Cfg, passo: Any = None) -> Path:
    dados = carregar_temas()
    t = achar_tema(dados, tid)
    if t is None:
        raise ErroIA("essa ideia não existe mais.")
    dupla = F.reservar_dupla(cfg) if F.tem_elenco(t.get("modo", "")) else None
    pedido = F.montar_prompt_ia(_descricao_tema(t), cfg, t.get("modo", ""), dupla, str(t.get("formato") or ""),
                                str(t.get("momento") or ""))
    texto, notas = escrever_com_fonte(pedido, t["titulo"], t, cfg, passo)
    dados = carregar_temas()
    t = achar_tema(dados, tid) or t
    return salvar_roteiro_tema(dados, t, texto, _origem(cfg), notas)


def dupla_do_pedido(modo: str, cfg: F.Cfg, elenco: str = "") -> tuple | None:
    """3.3 (item 41): a dupla do rodízio ou, com elenco "trio", os três apresentadores."""
    if not F.tem_elenco(modo):
        return None
    if str(elenco or "").strip().lower() == "trio":
        import fabrica_elenco as FE
        return FE.TRIO
    return F.reservar_dupla(cfg)


def gerar_roteiro_livre(tema: str, cfg: F.Cfg, modo: str = "fatos", passo: Any = None, formato: str = "",
                        momento: str = "", elenco: str = "") -> Path:
    """Roteiro sobre um assunto digitado na hora (sem passar pelo banco de ideias).
    3.3: formato (Ciência, Como construir, Quem ganha?, Sobrevivência), o assunto do momento e o trio."""
    import fabrica_formatos as FFMT
    modo = F.modo_valido(modo)
    fmt = FFMT.formato_valido(formato, modo) if F.tem_elenco(modo) else ""
    if fmt:
        modo = FFMT.modo_do_formato(fmt) if fmt != "ciencia" else "ciencia"
    t = {"titulo": tema, "modo": modo, "wiki": "", "serie": "", "formato": fmt, "momento": (momento or "").strip(),
         "elenco": "trio" if str(elenco).lower() == "trio" else ""}
    dupla = dupla_do_pedido(modo, cfg, elenco)
    texto, notas = escrever_com_fonte(F.montar_prompt_ia(tema, cfg, modo, dupla, fmt, momento), tema, t, cfg, passo)
    return salvar_roteiro_tema(carregar_temas(), t if t["modo"] != F.MODO_PADRAO or momento else None, texto,
                               _origem(cfg), notas)


def prompt_outra_historia(titulo: str, parecido: str, modo: str, recentes: list[str]) -> str:
    """3.3 (item 38): pede UM tema novo (outra história) no lugar de um roteiro parecido demais com outro do canal."""
    lista = "\n".join(f"- {x}" for x in recentes[:30])
    tipo = {"hipoteticos": "um \"E se...?\" (situação hipotética explicada com ciência)",
            "ciencia": "uma curiosidade científica real"}.get(F.modo_valido(modo), "um fato ou curiosidade real")
    return (f"Preciso de UM tema novo para um vídeo curto: {tipo}.\n"
            f"O roteiro \"{titulo}\" ficou parecido demais com \"{parecido}\", que o canal já tem. Escolha outra "
            "história: outro personagem, outro lugar, outro fato (não é reescrever o mesmo assunto com outras "
            "palavras). Pode manter o estilo (uma pessoa + um verbo simples, que qualquer um entende).\n"
            f"Não repita nenhum destes temas do canal:\n{lista}\n\n"
            "Responda só com JSON: {\"titulo\": \"o tema em até 50 caracteres\", \"wiki\": \"o nome do artigo "
            "da Wikipédia (ou vazio)\"}")


def reescrever_outra_historia(arq: Path, semelhanca: dict, cfg: F.Cfg, passo: Any = None) -> Path:
    """3.3 (item 38): troca o roteiro parecido demais por outro, com outra história, no mesmo arquivo (o texto
    antigo vai para a lixeira, _cache/lixeira). Mantém o modo, a série e a dupla."""
    import fabrica_aprovar as FAP
    antigo = F.ler_texto(arq)
    r = F.ler_roteiro_texto(antigo, arq.stem)
    modo = F.modo_valido(r.modo or F.modo_do_texto(antigo))
    recentes = [F.titulo_rapido(q) for q in FAP.ultimos_do_canal(F.canal_do_modo(modo), None)]
    resp = chamar_ia(prompt_outra_historia(r.titulo or arq.stem, semelhanca.get("titulo", ""), modo, recentes),
                     cfg, json_saida=True, max_tokens=400)
    try:
        j = json.loads(re.search(r"\{.*\}", resp, re.S).group(0))
        tema = str(j.get("titulo") or "").strip()
        wiki = str(j.get("wiki") or "").strip()
    except Exception:  # noqa: BLE001
        tema, wiki = resp.strip().split("\n")[0][:80], ""
    if len(tema) < 4:
        raise ErroIA("a IA não sugeriu outra história.")
    t = {"titulo": tema, "modo": modo, "wiki": wiki, "serie": r.serie or ""}
    dupla = tuple(r.dupla) if F.tem_elenco(modo) and r.dupla else None
    if F.tem_elenco(modo) and not dupla:
        dupla = F.reservar_dupla(cfg)
    texto, notas = escrever_com_fonte(F.montar_prompt_ia(tema, cfg, modo, dupla), tema, t, cfg, passo)
    final = preparar_roteiro(texto, t if modo != F.MODO_PADRAO or t["serie"] else None, _origem(cfg), notas)
    lixeira = F.P_CACHE / "lixeira"
    lixeira.mkdir(parents=True, exist_ok=True)
    (lixeira / f"{time.strftime('%Y%m%d_%H%M%S')}_parecido_{arq.name}").write_text(antigo, encoding="utf-8")
    arq.write_text(final, encoding="utf-8")
    return arq


def _origem(cfg: F.Cfg) -> str:
    """Quem escreveu (para o comentário no topo do roteiro): a principal ou a reserva que respondeu."""
    q = quem_respondeu() or provedor(cfg)
    if q == "openai":
        return nome_servico(_base_openai(cfg)) + " (" + _modelo_de("openai", cfg) + ")"
    return PROVEDORES.get(q, q)


# ======================================================================
#  Descrições dos posts (TikTok, Instagram, YouTube Shorts)
# ======================================================================
ARQ_MODELOS = F.BASE / "MODELOS_DE_DESCRICAO.txt"
AREAS = ("ciencia", "historia", "misterio", "animais", "espaco", "corpohumano", "tecnologia", "engenharia",
         "geografia", "games", "esporte")
SECOES_DESCRICAO = [("tiktok", "TIKTOK"), ("instagram", "INSTAGRAM"), ("youtube_titulo", "YOUTUBE TITULO"),
                    ("youtube_descricao", "YOUTUBE DESCRICAO")]
NOMES_SECAO = {"tiktok": "TikTok", "instagram": "Instagram", "youtube_titulo": "YouTube Shorts — título",
               "youtube_descricao": "YouTube Shorts — descrição"}
MODELOS_PADRAO = """// MODELOS DAS DESCRIÇÕES — a Fábrica usa estes textos para escrever a descrição de cada vídeo.
// Pode editar à vontade. Cada bloco começa com [NOME]. Linhas com // são ignoradas.
// Campos que a Fábrica preenche:
//   {titulo_post}  o título do post: até 50 caracteres, sem #, com UMA palavra-chave em MAIÚSCULAS
//   {busca}        a 1ª frase da descrição, do jeito que as pessoas pesquisam (ex.: "Por que o mappin faliu?")
//   {explicacao}   1 ou 2 frases sobre o fato          {pergunta}  pergunta fácil para comentarem
//   {pedido}       o pedido do fim do vídeo, com a mesma palavra (ex.: "💬 Comenta MÃE aqui embaixo!")
//   {fontes}       fatos e ciência: as fontes do roteiro com os links e o aviso de que os números são
//                  aproximados (YouTube); {fontes_curtas} = só os nomes (Instagram)
//   {perfil} {marca} {canal} {frase_canal} {emoji_canal}   os dados do canal do vídeo (Umbra ou Minuto
//                  Periódico; mude em Ajustes > Posts)
//   {hashtags_tiktok}  {hashtags_instagram}  {hashtags_youtube}   as hashtags de cada rede:
//        YouTube: #shorts + 2 do assunto + a marca do canal; TikTok: #foryou + 2 do assunto + a marca;
//        Instagram: 2 do assunto + a marca
//   {gancho} {titulo} {palavra} {area} {assunto1} {assunto2}   (dos modelos antigos; continuam funcionando)
//   {passos}       Sobrevivência e Como construir: os nomes dos passos ("✅ Passos: O teste do som · ...")
// Campo que ficar vazio some sozinho (e a linha também, se ficar sem nada).
// Os blocos [SOBREVIVENCIA ...] valem só para os vídeos do formato Sobrevivência (sem eles, vale o bloco normal).

[TIKTOK]
{titulo_post} {emoji_canal}
{busca} {explicacao}
{pergunta} 👇
{pedido}

{hashtags_tiktok}

[INSTAGRAM]
{titulo_post} {emoji_canal}

{busca} {explicacao}

{pergunta} 👇
{pedido}
➕ Segue @{perfil} {frase_canal}
{fontes_curtas}

{hashtags_instagram}

[YOUTUBE TITULO]
{titulo_post}

[YOUTUBE DESCRICAO]
{busca} {explicacao}

{pedido}
{emoji_canal} Se inscreve {frase_canal}

{fontes}

{hashtags_youtube}

[SOBREVIVENCIA TIKTOK]
{titulo_post} {emoji_canal}
{explicacao}
{passos}
{pergunta} 👇
{pedido}

{hashtags_tiktok}

[SOBREVIVENCIA INSTAGRAM]
{titulo_post} {emoji_canal}

{explicacao}
{passos}

{pergunta} 👇
{pedido}
➕ Segue @{perfil} {frase_canal}
{fontes_curtas}

{hashtags_instagram}

[SOBREVIVENCIA YOUTUBE DESCRICAO]
{titulo_post}
{explicacao}
{passos}

{pedido}
{emoji_canal} Se inscreve {frase_canal}

{fontes}

{hashtags_youtube}
"""
MODELOS_ANTIGOS = {"eee2326ead9dae02", "8042e776152b7356", "234d1cae2833b58b",   # padrões antigos (trocados pelo novo)
                   "740ec80a0e3897fe"}                       # 3.3: o da 3.3 antes da Sobrevivência
# palavras que não servem como hashtag de assunto (genéricas ou já fixas nos modelos)
_GENERICAS = {"curiosidades", "curiosidade", "fatos", "fato", "fatoscuriosos", "incrivel", "shorts", "short", "fyp",
              "foryou", "foryoupage", "paravoce", "viral", "reels", "reel", "tiktok", "brasil", "vocesabia",
              "umbrafatos", "nostalgia", "historiadobrasil", "misterios", "sabiaisso", "dark", "canaldark",
              "passo", "passos", "rodada", "rodadas", "veredito", "resumindo",     # 3.3: palavras dos formatos
              *AREAS}
_STOP = {"o", "a", "os", "as", "um", "uma", "de", "da", "do", "das", "dos", "em", "no", "na", "nos", "nas", "que",
         "e", "por", "para", "pra", "com", "sem", "se", "ao", "aos", "dia", "vez", "caso", "historia", "mistério",
         "misterio", "segredo", "verdade", "fim", "noite", "lugar", "cidade", "brasil", "quando", "como", "onde",
         # 3.3: palavras que abrem frase (e números por extenso) não viram hashtag
         "entao", "depois", "antes", "agora", "hoje", "ontem", "amanha", "nunca", "sempre", "tambem", "ainda",
         "mas", "porque", "assim", "isso", "isto", "aquilo", "ele", "ela", "eles", "elas", "todo", "toda", "todos",
         "todas", "cada", "ali", "aqui", "la", "ate", "aquela", "aquele", "esse", "essa", "este", "esta", "resumindo",
         "dois", "duas", "tres", "quatro", "cinco", "seis", "sete", "oito", "nove", "dez", "vinte", "trinta",
         "quarenta", "cinquenta", "cem", "mil", "primeiro", "segundo", "terceiro", "ultimo"}
_PALAVRAS_AREA = {
    "misterio": ("ovni", "ovnis", "et", "alien", "extraterrestre", "disco voador", "misterio", "misteriosa",
                 "misterioso", "lenda", "fantasma", "assombrad", "sobrenatural", "desaparec", "enigma", "criatura"),
    "animais": ("animal", "animais", "cobra", "serpente", "jararaca", "tubarao", "baleia", "onca", "macaco",
                "inseto", "aranha", "passaro", "ave", "peixe", "bicho"),
    "espaco": ("planeta", "estrela", "nasa", "espaco", "lua", "galaxia", "astronauta", "foguete", "satelite",
               "meteoro", "cometa", "universo"),
    "corpohumano": ("corpo humano", "cerebro", "sangue", "coracao", "doenca", "virus", "bacteria", "musculo",
                    "osso", "pele", "radioativ", "contamin"),
    "tecnologia": ("tecnologia", "computador", "internet", "celular", "robo", "inteligencia artificial",
                   "software", "aplicativo", "maquina"),
    "engenharia": ("ponte", "predio", "engenharia", "construcao", "represa", "barragem", "tunel", "usina",
                   "ferrovia", "estrada", "edificio", "arranha"),
    "geografia": ("ilha", "montanha", "deserto", "floresta", "rio ", "oceano", "praia", "serra", "vulcao",
                  "terremoto", "tsunami", "mar "),
    "ciencia": ("cientista", "experimento", "laboratorio", "quimica", "fisica", "descoberta cientifica"),
    "games": ("jogo ", "jogos", "game", "gta", "videogame", "console", "playstation", "xbox", "nintendo", "rockstar",
              "minecraft", "fortnite", "missao", "missoes", "easter egg", "vice city", "los santos"),
    "esporte": ("futebol", "copa do mundo", " gol", "clube", "estadio", "campeonato", "selecao", "jogador",
                "maracana", "torcida", "partida", "olimpiad", "camisa"),
}
_SERIE_AREA = {"misterios do brasil": "misterio", "arquivo perdido": "historia", "lugares proibidos": "misterio",
               "aconteceu de verdade": "historia"}


def _ler_modelos(texto: str) -> dict[str, str]:
    blocos: dict[str, list[str]] = {}
    atual = None
    for li in F.normalizar_linhas(texto).split("\n"):
        if li.strip().startswith("//"):
            continue
        m = re.match(r"^\s*\[\s*([^\]]+?)\s*\]\s*$", li)
        if m:
            nome = re.sub(r"[^a-z]+", " ", F.sem_acento(m.group(1)).lower()).strip()
            atual = {"tiktok": "tiktok", "instagram": "instagram", "youtube titulo": "youtube_titulo",
                     "youtube descricao": "youtube_descricao",
                     # 3.3 (item 46): os blocos do formato Sobrevivência
                     "sobrevivencia tiktok": "sobrevivencia_tiktok",
                     "sobrevivencia instagram": "sobrevivencia_instagram",
                     "sobrevivencia youtube titulo": "sobrevivencia_youtube_titulo",
                     "sobrevivencia youtube descricao": "sobrevivencia_youtube_descricao"}.get(nome)
            if atual:
                blocos[atual] = []
            continue
        if atual:
            blocos[atual].append(li.rstrip())
    return {k: "\n".join(v).strip("\n") for k, v in blocos.items()}


def carregar_modelos() -> dict[str, str]:
    """Lê MODELOS_DE_DESCRICAO.txt (cria o arquivo com o padrão se não existir; o padrão de uma versão
    antiga, sem mudanças da pessoa, vira o padrão novo)."""
    try:
        if not ARQ_MODELOS.exists() or F._impressao_digital(F.ler_texto(ARQ_MODELOS)) in MODELOS_ANTIGOS:
            ARQ_MODELOS.write_text(MODELOS_PADRAO, encoding="utf-8-sig")
    except OSError:
        pass
    modelos = _ler_modelos(MODELOS_PADRAO)
    if ARQ_MODELOS.exists():
        modelos.update({k: v for k, v in _ler_modelos(F.ler_texto(ARQ_MODELOS)).items() if v.strip()})
    return modelos


# hashtags por área: "amplas" (muito usadas) e "medias" (do nicho). A Fábrica mistura com as do assunto do
# vídeo e roda entre as opções para não repetir sempre o mesmo conjunto (o que parece "de molde").
BANCO_HASHTAGS = {
    "historia": (["historia", "curiosidades", "vocesabia"],
                 ["historiadobrasil", "fatoshistoricos", "curiosidadeshistoricas", "historiareal"]),
    "misterio": (["misterio", "curiosidades", "vocesabia"],
                 ["misteriosdobrasil", "casosreais", "misteriosreais", "historiasreais"]),
    "ciencia": (["ciencia", "curiosidades", "vocesabia"],
                ["fatoscientificos", "curiosidadescientificas", "divulgacaocientifica", "cienciadivertida"]),
    "animais": (["animais", "natureza", "curiosidades"],
                ["mundoanimal", "curiosidadesanimais", "vidaselvagem", "animaisselvagens"]),
    "espaco": (["espaco", "astronomia", "curiosidades"],
               ["universo", "curiosidadesdoespaco", "astronomiabrasil", "espacosideral"]),
    "corpohumano": (["corpohumano", "curiosidades", "saude"],
                    ["curiosidadesdocorpo", "biologia", "anatomia", "fatoscientificos"]),
    "tecnologia": (["tecnologia", "curiosidades", "tech"],
                   ["historiadatecnologia", "curiosidadestech", "inovacao", "techbrasil"]),
    "engenharia": (["engenharia", "curiosidades", "construcao"],
                   ["megaconstrucoes", "obrasincriveis", "engenhariacivil", "arquitetura"]),
    "geografia": (["geografia", "curiosidades", "viagem"],
                  ["lugaresincriveis", "lugaresabandonados", "geografiadobrasil", "conhecendoomundo"]),
    "games": (["games", "gamer", "curiosidades"],
              ["curiosidadesgames", "gamesbrasil", "videogames", "gamerbr"]),
    "esporte": (["futebol", "esporte", "curiosidades"],
                ["futebolbrasileiro", "historiadofutebol", "curiosidadesdofutebol", "futebolraiz"]),
}
_GENERICAS_MARCAS = {"umbrafatos", "umbra", "minutoperiodico"}   # 3.3: a marca de um canal não vai no outro
_PROIBIDAS = {"fyp", "foryou", "foryoupage", "fy", "viral", "viralizar", "reels", "reel", "explore", "explorar",
              "shorts", "short", "tiktok", "instagram", "youtube", "trending", "trend", "paravoce", "pravoce",
              "follow", "like", "seguidores", "likes"}
ARQ_HASHTAGS_USADAS = "hashtags_usadas.json"


def _usadas() -> list[dict]:
    arq = F.P_CACHE / ARQ_HASHTAGS_USADAS
    try:
        return json.loads(arq.read_text(encoding="utf-8")) if arq.exists() else []
    except Exception:  # noqa: BLE001
        return []


def registrar_hashtags(nome: str, tags: dict[str, str]) -> None:
    lista = [x for x in _usadas() if x.get("nome") != nome][-39:]
    todas = sorted({t.lstrip("#") for v in tags.values() for t in v.split() if t.startswith("#")})
    lista.append({"nome": nome, "tags": todas, "t": int(time.time())})
    try:
        (F.P_CACHE / ARQ_HASHTAGS_USADAS).write_text(json.dumps(lista, ensure_ascii=False), encoding="utf-8")
    except OSError:
        pass


def _menos_usada(opcoes: list[str], recentes: list[dict], evitar: set[str], nome: str) -> str:
    """A opção usada há mais tempo (ou nunca) nos últimos vídeos — roda as hashtags grandes e médias."""
    idade: dict[str, int] = {}
    for k, x in enumerate(reversed([r for r in recentes if r.get("nome") != nome])):
        for t in x.get("tags", []):
            idade.setdefault(t, k)
    livres = [o for o in opcoes if o not in evitar]
    if not livres:
        return ""
    return max(livres, key=lambda o: (idade.get(o, 999), -opcoes.index(o)))


def escolher_hashtags(campos: dict[str, str], area: str, nome: str = "", modo: str = "fatos",
                      cfg: F.Cfg | None = None, formato: str = "", momento: str = "") -> dict[str, str]:
    """Hashtags de cada rede: {"tiktok", "instagram", "youtube", "titulo"} (texto com #).
    3.3 (item 21): poucas e nesta ordem — YouTube: #shorts + 2 do assunto + a marca do canal; TikTok: #foryou +
    2 do assunto + a marca; Instagram: 2 do assunto + a marca. "shorts" e "foryou" só nessa 1ª posição fixa."""
    cfg = cfg or F.carregar_cfg()
    marca = F.dados_canal(F.canal_do_modo(modo), cfg)["marca"]
    amplas, medias = BANCO_HASHTAGS.get(area, BANCO_HASHTAGS["historia"])
    if F.tem_elenco(modo):                      # 3.3: a Ciência também
        medias = ["curiosidadescientificas", "fatoscientificos", "vocesabia"] + medias[:2]
    if F.e_historia(modo):                      # 3.3 (item 42): as Histórias
        medias = ["historia", "historiasemocionantes", "historiareal"] + medias[:2]
        if campos.get("ficcao"):                # 3.3: história inventada nunca ganha "#historiareal"
            medias = ["historia", "historiasemocionantes", "conto"] + medias[3:]
    reais = {"historiareal", "historiasreais", "historiaverdadeira", "fatoreal", "casoreal", "baseadoemfatosreais"}
    recentes = _usadas()[-10:]
    nomes = {hashtag(x) for x in str(campos.get("evitar_tags", "") or "").split("|") if x.strip()}
    nicho: list[str] = []
    for k in ("assunto1", "assunto2", "assunto3", "assunto4"):
        t = hashtag(campos.get(k, ""))
        if len(t) >= 3 and t not in nicho and t not in _PROIBIDAS and t != marca and t not in amplas \
                and t not in _GENERICAS_MARCAS and t not in nomes \
                and not (campos.get("ficcao") and t in reais):     # 3.3: nem nome de personagem nem "real" na ficção
            nicho.append(t)
    assunto = nicho[:2]
    evitar = set(nicho) | {marca} | _GENERICAS_MARCAS | (reais if campos.get("ficcao") else set())
    if len(assunto) < 2:                          # faltou assunto: entra a do nicho da área (rodando entre elas)
        media = _menos_usada(medias, recentes, evitar, nome)
        if media:
            assunto.append(media)
    if len(assunto) < 2:
        ampla = _menos_usada(amplas, recentes, evitar | set(assunto), nome)
        if ampla:
            assunto.append(ampla)
    tag_momento = hashtag(momento)
    if formato == "sobrevivencia":             # 3.3 (item 46): #sobrevivencia e #ese (ou o assunto do momento)
        assunto = ["sobrevivencia", tag_momento if len(tag_momento) >= 3 else "ese"]
    elif len(tag_momento) >= 3 and tag_momento not in assunto:     # 3.3 (item 44): o assunto do momento entra
        assunto = (assunto[:1] + [tag_momento])[:2]
    base = [t for t in assunto if t and t not in _PROIBIDAS][:2] + [marca]

    def junta(lista: list[str]) -> str:
        vistos: list[str] = []
        for t in lista:
            if t and t not in vistos:
                vistos.append(t)
        return " ".join("#" + t for t in vistos)
    return {"youtube": junta(["shorts"] + base), "tiktok": junta(["foryou"] + base), "instagram": junta(base),
            "titulo": "#" + (nicho[0] if nicho else (assunto[0] if assunto else marca))}


def hashtag(s: str) -> str:
    """'São Paulo' -> 'saopaulo' (sem #, sem acento, sem espaço)."""
    return re.sub(r"[^a-z0-9]", "", F.sem_acento(F.remover_emojis(s or "")).lower())[:30]


# ---------------------------------------------------------------- 3.3: o título (itens 18, 20 e 23)
TITULO_MAX = 50              # até 50 caracteres, contando espaços e emoji
_SIGLAS_TITULO = {"DNA", "RNA", "EUA", "SP", "RJ", "MG", "BA", "PR", "RS", "SC", "PE", "CE", "GO", "DF", "AM", "PA",
                  "BR", "TV", "PC", "OK", "ONU", "NASA", "FIFA", "PIX", "SUS", "CPF", "RG", "GPS", "ET", "UFO",
                  "OVNI", "USB", "WIFI", "CEO", "VIP", "FBI", "CIA", "UTI", "LED", "PS", "GTA", "NBA", "COVID", "AIDS",
                  "HIV", "IBGE", "INSS", "MEC", "STF", "UFC", "PIB", "URSS", "UK", "USA", "IA", "AI", "ONG", "USP",
                  "KGB", "MIT", "CBF", "PCC", "XP", "QI", "CO2", "ISS", "ABC", "BBC", "CNN", "UE", "OMS", "OTAN", "II"}
_RE_VOCE_SABIA = re.compile(r"^\W*(?:voc[eê]\s+)?sabia(?:\s+(?:que|disso|como|por\s*qu[eê]|qual|quem|onde|quando|"
                            r"o\s+que))?\b[\s,:!?…-]*", re.I)
_FRACAS_FIM = {"de", "do", "da", "dos", "das", "e", "o", "a", "os", "as", "que", "em", "no", "na", "nos", "nas", "com",
               "por", "para", "pra", "um", "uma", "ao", "aos", "seu", "sua", "se", "mas", "ou", "mais", "muito"}
_FORTES = {"faliu", "sumiu", "morreu", "explodiu", "apagou", "parou", "parada", "parado", "proibido", "proibida",
           "secreto", "secreta", "maldito", "maldita", "gigante", "perigoso", "perigosa", "mortal", "venenoso",
           "toxico", "tóxico", "feita", "feito", "real", "verdade", "nunca", "impossivel", "impossível", "bizarro",
           "bizarra", "acabou", "afundou", "desapareceu", "engoliu", "caiu", "quebrou", "fim", "segredo", "erro",
           "errado", "mentira", "falso", "falsa", "perdido", "perdida", "abandonado", "abandonada", "sozinho"}
_INICIOS_FRASE = {"foi", "era", "tudo", "quando", "depois", "hoje", "isso", "esse", "essa", "este", "esta", "so", "ate",
                  "ja", "ainda", "entao", "assim", "nunca", "ninguem", "todo", "toda", "cada", "dois", "duas", "tres",
                  "quase", "mais", "menos", "aqui", "ali", "la", "agora", "resumindo", "imagina", "existe", "existem"}
_VERBAL_TITULO = re.compile(r"(ou|iu|eu|ada|ado|ida|ido|adas|ados|idas|idos|aram|eram|iram|eita|eito|ita|ito)$")


def _sem(s: str) -> str:
    return F.sem_acento(s or "").lower()


def _nomes_e_siglas(r: F.Roteiro | None) -> tuple[dict[str, str], set[str]]:
    """Os nomes próprios (com maiúscula no meio das frases) e as siglas (sempre em maiúsculas) da narração."""
    nomes: dict[str, str] = {}
    siglas: set[str] = set()
    if r is None:
        return nomes, siglas
    narr = " ".join((c.texto or "") for c in r.cenas).replace("*", "")
    todas = re.findall(r"[A-Za-zÀ-ÿ0-9]+", narr)
    minusculas = {w for w in todas if w[:1].islower()}
    for frase in re.split(r"(?<=[.!?…:])\s+", narr):
        ws = re.findall(r"[A-Za-zÀ-ÿ0-9]+", frase)
        for i, w in enumerate(ws):
            if not w[:1].isupper() or w.isupper():
                continue
            if i > 0 or (w.lower() not in minusculas and _sem(w) not in _FRACAS_FIM and _sem(w) not in _INICIOS_FRASE
                         and not _VERBAL_TITULO.search(_sem(w))):
                nomes.setdefault(_sem(w), w)   # no meio da frase, ou no começo e nunca escrita em minúsculas
    for w in set(todas):
        if len(w) >= 2 and w.isupper() and not any(x.lower() == w.lower() and not x.isupper() for x in todas):
            siglas.add(w)
    return nomes, siglas


def _e_sigla(w: str, siglas: set[str]) -> bool:
    return w in _SIGLAS_TITULO or w in siglas or (len(w) <= 4 and not re.search(r"[AEIOUÁÉÍÓÚÂÊÔÃÕ]", w))


def _escolher_chave(palavras: list[str], r: F.Roteiro | None, siglas: set[str]) -> int | None:
    """A palavra-chave do título: a palavra-chave do gancho, um verbo forte ("FALIU", "PARADA") ou a mais marcante."""
    chaves_r: dict[str, float] = {}
    if r is not None:
        for k, c in enumerate(r.cenas):
            for m in re.findall(r"\*([^*]+)\*", c.texto or ""):
                for w in m.split():
                    chaves_r[_sem(w)] = max(chaves_r.get(_sem(w), 0), 4.0 if k == 0 else 2.0)
    melhor, nota_m = None, -1.0
    n = len(palavras)
    for i, w in enumerate(palavras):
        base = re.sub(r"[^A-Za-zÀ-ÿ]", "", w)
        if len(base) < 3 or _sem(base) in _FRACAS_FIM or _e_sigla(base.upper(), siglas) and base.isupper():
            continue
        if i == 0 and _sem(base) in ("se", "como", "quem", "qual", "onde", "quando", "por"):
            continue
        nota = chaves_r.get(_sem(base), 0.0)
        if _sem(base) in _FORTES:
            nota += 2.0
        if _VERBAL_TITULO.search(_sem(base)) and len(base) >= 4:
            nota += 2.5
        if re.search(r"(asse|esse|isse)$", _sem(base)):
            nota += 1.0
        nota += 0.5 if i < max(2, n / 2) else 0.0
        nota += min(len(base), 8) * 0.05
        if nota > nota_m:
            melhor, nota_m = i, nota
    return melhor


def _cortar_titulo(t: str, n: int = TITULO_MAX) -> str:
    """Corta numa palavra inteira, de preferência num ponto natural (antes de ":", "," ou de um "e"), sem deixar
    uma palavra solta no fim ("de", "que")."""
    if len(t) <= n:
        return t
    pergunta = t.rstrip().endswith("?")
    cortes = [m.start() for m in re.finditer(r"\s*[:;,—–]\s|\s-\s|\s(?=(e|se|mas|porque|quando|depois|onde|"
                                              r"enquanto|sem|com)\s)", t)]     # (antes de "que" sobra frase solta)
    bons = [c for c in cortes if 14 <= c <= n - (1 if pergunta else 0)]
    if bons:
        out = t[:max(bons)].rstrip(" ,;:—–-")
    else:
        out = t[:n + 1].rsplit(" ", 1)[0]
        ws = out.split()
        while len(ws) > 2 and _sem(ws[-1].strip(",;:")) in _FRACAS_FIM:
            ws.pop()
        out = " ".join(ws).rstrip(" ,;:—–-")
    if pergunta and not out.endswith("?") and len(out) < n and \
            re.match(r"(?i)\W*(e se|por que|como|o que|qual|quem|quando|onde|quanto)\b", out):
        out += "?"
    return out[:n].rstrip()


def ajustar_titulo(titulo: str, r: F.Roteiro | None = None) -> str:
    """As regras do título, sem IA: tira # e "Você sabia", começa pelo tema e deixa UMA palavra-chave em
    MAIÚSCULAS (no máximo duas seguidas; siglas como DNA e SP não contam). Não corta (veja validar_titulo)."""
    t = F.normalizar_linhas(titulo or "").replace("\n", " ")
    t = re.sub(r"(?<!\S)#[\wÀ-ÿ]*", " ", t).replace("#", " ")
    tirou_sabia = bool(_RE_VOCE_SABIA.match(t))
    t = _RE_VOCE_SABIA.sub("", t)
    t = re.sub(r"\s+", " ", t).strip(" -–—:,")
    if tirou_sabia and t.endswith("?"):
        t = t[:-1].rstrip()                      # "Você sabia que X?" -> "X"
    nomes, siglas = _nomes_e_siglas(r)
    import fabrica_direto as FD
    direto = FD.ligado()
    if tirou_sabia and not direto:
        m = re.match(r"(?i)(o|a|os|as)\s+([A-ZÁÉÍÓÚÂÊÔÃÕ]\S*)", t)
        if m and _sem(m.group(2)) in nomes:      # "o Mappin faliu" -> "Mappin faliu" (direto no tema)
            t = t[m.end(1):].lstrip()
    if not t:
        return ""
    if direto:
        # 3.4.2: título direto — sem a frase antes dos dois pontos e sem palavra em MAIÚSCULAS (a sigla fica)
        busca = ""
        if r is not None:
            try:
                busca = campos_do_roteiro(r).get("busca", "")
            except Exception:  # noqa: BLE001
                busca = ""
        t = FD.sem_prefixo(t, busca, _primeira_fala(r), nomes if r is not None else None)
        t = FD.sem_maiusculas(t, nomes, lambda w: _e_sigla(w, siglas)).strip(" -–—:,")
        if nomes:                                # o nome próprio da narração volta com a maiúscula ("mappin" -> "Mappin")
            t = re.sub(r"[A-Za-zÀ-ÿ0-9]+", lambda m: nomes.get(_sem(m.group(0)), m.group(0))
                       if m.group(0).islower() else m.group(0), t)
        if t and t[0].islower():
            t = t[0].upper() + t[1:]
        return re.sub(r"\s+", " ", t)
    partes = re.split(r"(\s+)", t)
    idx = [i for i, p in enumerate(partes) if re.search(r"[A-Za-zÀ-ÿ]", p)]
    limpa = lambda p: re.sub(r"[^A-Za-zÀ-ÿ0-9]", "", p)            # noqa: E731
    caps = [i for i in idx if len(limpa(partes[i])) >= 2 and limpa(partes[i]).isupper()
            and not _e_sigla(limpa(partes[i]), siglas)]

    def minuscula(i: int) -> None:
        w = limpa(partes[i])
        if not w or _e_sigla(w, siglas) and w.isupper():
            return
        novo = nomes.get(_sem(w)) or w.lower()
        partes[i] = partes[i].replace(w, novo, 1)
    if caps and len(caps) >= max(3, 0.6 * len(idx)):            # o título inteiro em maiúsculas
        for i in idx:
            minuscula(i)
        caps = []
    elif caps:
        grupo = [caps[0]]                                         # fica o 1º grupo (no máximo 2 palavras seguidas)
        for i in caps[1:]:
            if len(grupo) < 2 and i == grupo[-1] + 2:
                grupo.append(i)
        for i in caps:
            if i not in grupo:
                minuscula(i)
        caps = grupo
    if not caps:
        palavras = [partes[i] for i in idx]
        k = _escolher_chave(palavras, r, siglas)
        if k is not None:
            i = idx[k]
            w = limpa(partes[i])
            partes[i] = partes[i].replace(w, w.upper(), 1)
    t = "".join(partes).strip()
    if t and t[0].islower():
        t = t[0].upper() + t[1:]
    return re.sub(r"\s+", " ", t)


def _primeira_fala(r: F.Roteiro | None) -> str:
    """3.4.2: a 1ª fala do vídeo (ajuda a saber se o título sem a frase antes dos dois pontos ainda diz o assunto)."""
    try:
        return (r.cenas[0].texto or "") if r is not None and r.cenas else ""
    except Exception:  # noqa: BLE001
        return ""


def _encurtar_titulo_ia(t: str, cfg: F.Cfg) -> str:
    import fabrica_direto as FD
    if FD.ligado(cfg):                      # 3.4.2: o título direto
        regra = FD.REGRA_TITULO_IA + "; sem emoji"
    else:
        regra = ("Comece direto pelo tema, com duas palavras fortes; sem #, sem \"Você sabia\" e sem emoji; deixe UMA "
                 "palavra-chave em MAIÚSCULAS (no máximo duas seguidas)")
    pedido = (f"Encurte este título de vídeo curto para no máximo {TITULO_MAX} caracteres, contando os espaços, "
              f"sem mudar o sentido e sem inventar nada. {regra}. "
              f"Responda só com o título.\n\n{trocas_guia_texto('TITULO')}Título: {t}")
    resp = chamar_ia(pedido, cfg, max_tokens=200)
    linha = next((li.strip().strip('"“”') for li in resp.splitlines() if li.strip()), "")
    return re.sub(r"^(t[ií]tulo|resposta)\s*:\s*", "", linha, flags=re.I)


def trocas_guia_texto(bloco: str) -> str:
    """O bloco do GUIA_DE_VIRALIZACAO.txt (ex.: TITULO) para ir junto num pedido à IA."""
    try:
        g = F.trocas_guia().get(f"[GUIA_{bloco}]", "")
        return f"GUIA:\n{g}\n\n" if g.strip() else ""
    except Exception:  # noqa: BLE001
        return ""


def validar_titulo(titulo: str, r: F.Roteiro | None = None, cfg: F.Cfg | None = None,
                   usar_ia: bool | None = None, avisos: list | None = None) -> str:
    """O título dentro das regras (itens 18, 20 e 23). Passou de 50: pede à IA uma versão menor; sem IA (ou se a
    IA não acertar), corta numa palavra inteira sem quebrar o sentido.
    3.4.2: com o começo direto, o título com uma frase antes dos dois pontos que levava o assunto ("PIMENTA arde:
    por que queima a sua boca?") é reescrito pela IA ("Por que a pimenta queima a boca?")."""
    import fabrica_direto as FD
    bruto = re.sub(r"\s+", " ", F.normalizar_linhas(titulo or "")).strip()
    sep = FD.separar(bruto)
    if sep and FD.ligado(cfg) and not FD.autossuficiente(sep[1], sep[0], _primeira_fala(r)):
        cfg = cfg or F.carregar_cfg()
        if usar_ia is None:
            usar_ia = automatica(cfg)
        if usar_ia:
            try:
                d = FD.pela_ia(bruto, _primeira_fala(r), "", cfg)
                t_ia = ajustar_titulo(d.get("titulo", ""), r) if d.get("titulo") else ""
                if t_ia and FD._titulo_valido(t_ia, bruto, _primeira_fala(r)):
                    titulo = t_ia
            except ErroIA as e:
                if avisos is not None:
                    avisos.append(f"título: a IA não deixou o título direto ({e}); tirei a frase antes dos dois pontos")
    t = ajustar_titulo(titulo, r)
    if len(t) <= TITULO_MAX:
        return t
    cfg = cfg or F.carregar_cfg()
    if usar_ia is None:
        usar_ia = automatica(cfg)
    if usar_ia:
        try:
            t2 = ajustar_titulo(_encurtar_titulo_ia(t, cfg), r)
            if 8 <= len(t2) <= TITULO_MAX:
                return t2
        except ErroIA as e:
            if avisos is not None:
                avisos.append(f"título: a IA não encurtou ({e}); cortei numa palavra inteira")
    return ajustar_titulo(_cortar_titulo(t), r)


def titulo_ok(t: str, siglas: set[str] | None = None) -> list[str]:
    """O que está fora das regras no título (vazio = está certo)."""
    probs = []
    if len(t) > TITULO_MAX:
        probs.append(f"tem {len(t)} caracteres (até {TITULO_MAX})")
    if "#" in t:
        probs.append("tem #")
    if _RE_VOCE_SABIA.match(t):
        probs.append("começa com \"Você sabia\"")
    import fabrica_direto as FD
    if FD.ligado():                          # 3.4.2: o título direto
        if FD.tem_prefixo(t):
            probs.append("tem uma frase antes dos dois pontos")
        if FD.tem_maiuscula(t, lambda w: _e_sigla(w, siglas or set())):
            probs.append("tem palavra em MAIÚSCULAS")
        return probs
    ws = [re.sub(r"[^A-Za-zÀ-ÿ0-9]", "", w) for w in t.split()]
    caps = [w for w in ws if len(w) >= 2 and w.isupper() and not _e_sigla(w, siglas or set())]
    if not caps:
        probs.append("sem palavra-chave em MAIÚSCULAS")
    elif len(caps) > 2:
        probs.append("maiúsculas demais")
    return probs


def _narracao(r: F.Roteiro) -> str:
    """A narração da história (3.3: sem a apresentação e sem o pedido do fim, que a Fábrica põe sozinha)."""
    return re.sub(r"\s+", " ", " ".join(c.texto for c in r.cenas if not getattr(c, "apresentacao", False)
                                          and not getattr(c, "pedido_fim", "")).replace("*", "")).strip()


def _frases(texto: str) -> list[str]:
    return [f.strip() for f in re.split(r"(?<=[.!?…])\s+", texto) if f.strip()]


def _encurtar(s: str, n: int) -> str:
    s = s.strip()
    if len(s) <= n:
        return s
    corte = s[:n - 1].rsplit(" ", 1)[0].rstrip(",;:")
    return corte + "…"


def campos_do_roteiro(r: F.Roteiro) -> dict[str, str]:
    """Campos que o próprio roteiro traz no POST (GANCHO:, EXPLICACAO:, PERGUNTA:, AREA:, ASSUNTOS:)."""
    campos: dict[str, str] = {}
    for li in (r.post or "").split("\n"):
        m = re.match(r"^\s*[*_]*([A-Za-zÀ-ÿ ]+?)[*_]*\s*:\s*(.+)$", li)
        if not m:
            continue
        chave = re.sub(r"[^a-z]", "", F.sem_acento(m.group(1)).lower())
        valor = m.group(2).strip()
        if chave == "gancho":
            campos["gancho"] = valor
        elif chave in ("explicacao", "explicacoes", "resumo"):
            campos["explicacao"] = valor
        elif chave == "pergunta":
            campos["pergunta"] = valor
        elif chave == "area":
            campos["area"] = hashtag(valor)
        elif chave in ("assuntos", "assunto", "hashtags"):
            partes = [hashtag(x) for x in re.split(r"[,;#\s]+", valor) if hashtag(x)]
            for k, parte in enumerate(partes[:4], 1):
                campos[f"assunto{k}"] = parte
        elif chave == "busca":                     # 3.3: como as pessoas pesquisam o assunto
            campos["busca"] = valor
        elif chave == "titulos":                   # 3.3: as 3 opções de título (para o teste do Studio)
            campos["titulos"] = valor
    return campos


def _texto_post_livre(r: F.Roteiro) -> str:
    """O POST antigo (texto livre), sem as linhas de campos."""
    linhas = [li for li in (r.post or "").split("\n")
              if not re.match(r"^\s*[*_]*(gancho|explica[cç][aã]o|pergunta|[aá]rea|assuntos?|busca|t[ií]tulos)\b", li,
                              re.I)]
    return "\n".join(linhas).strip()


def _area_por_texto(r: F.Roteiro) -> str:
    serie = F.sem_acento(r.serie or "").lower().strip()
    if serie in _SERIE_AREA:
        return _SERIE_AREA[serie]
    texto = " " + F.sem_acento(f"{r.titulo} {_narracao(r)}").lower() + " "
    pontos = {a: sum(texto.count(p) for p in ps) for a, ps in _PALAVRAS_AREA.items()}
    melhor = max(pontos, key=lambda a: pontos[a])
    return melhor if pontos[melhor] >= 2 else "historia"


def _nomes_proprios(frase: str, pular_primeira: bool = True) -> list[str]:
    """Palavras com maiúscula em sequência viram um nome só: 'Praça Ramos' -> 'Praça Ramos'."""
    palavras = re.findall(r"[A-Za-zÀ-ÿ0-9]+", frase)
    grupos, atual = [], []
    for i, w in enumerate(palavras):
        comum = F.sem_acento(w).lower() in _STOP or w.lower() in _INICIOS_COMUNS
        nome = w[:1].isupper() and not w.isdigit() and not (i == 0 and pular_primeira and comum) and not comum
        if nome and not (i == 0 and pular_primeira and len(palavras) > 1 and comum):
            atual.append(w)
        elif atual:
            grupos.append(" ".join(atual))
            atual = []
    if atual:
        grupos.append(" ".join(atual))
    return grupos


def _assuntos_por_texto(r: F.Roteiro, area: str) -> list[str]:
    narr = _narracao(r)
    compacto = re.sub(r"[^a-z0-9]", "", F.sem_acento(f"{r.titulo} {narr}").lower())
    cands: dict[str, float] = {}

    def soma(tag: str, peso: float) -> None:
        if len(tag) < 3 or tag in _GENERICAS or tag == area or tag in _STOP:
            return
        cands[tag] = cands.get(tag, 0) + peso + (1.5 if tag in compacto else 0)
    for tag in re.findall(r"#(\w+)", _texto_post_livre(r)):       # hashtags que o roteiro já trazia
        soma(hashtag(tag), 3)
    for c in r.cenas:                                     # lugares dos mapas: "Varginha, MG" -> varginha
        tipo, termos, _i = F.interpretar_midia(c.midia)
        if tipo == "mapa" and termos:
            lugar = re.sub(r"@.*$", "", termos.split("|")[0]).strip()
            if F.sem_acento(lugar).lower() in ("mundo", "planeta", "terra", "globo", "mundo todo"):
                continue                                  # 3.2: o globo do mapa do desenho não vira hashtag
            partes = [p.strip() for p in re.split(r",|->|→", lugar) if p.strip()]
            if partes:
                cidade = partes[-1] if len(partes) > 1 and len(partes[-1]) > 2 else partes[0]
                soma(hashtag(cidade), 2)
                if cidade != partes[0]:
                    soma(hashtag(partes[0]), 1)
    for nome in _nomes_proprios(_busca_automatica(r)):    # nomes próprios do título (sem as MAIÚSCULAS de destaque)
        soma(hashtag(nome), 2)
    contagem: dict[str, int] = {}
    for frase in _frases(narr):                           # nomes próprios que se repetem na narração
        for nome in _nomes_proprios(frase):
            contagem[hashtag(nome)] = contagem.get(hashtag(nome), 0) + 1
    for tag, n in contagem.items():
        soma(tag, 0.6 * n)
    if not cands:
        for w in re.findall(r"[A-Za-zÀ-ÿ0-9]+", r.titulo or ""):
            if len(w) > 3 and F.sem_acento(w).lower() not in _STOP:
                soma(hashtag(w), 1)
    return [t for t, _p in sorted(cands.items(), key=lambda x: -x[1])][:4]


_INICIOS_COMUNS = {"o", "a", "os", "as", "um", "uma", "uns", "umas", "em", "no", "na", "nos", "nas", "ninguém",
                   "existe", "existem", "essa", "esse", "este", "esta", "isso", "quase", "mais", "durante",
                   "depois", "antes", "foi", "era", "há", "todo", "toda", "dois", "duas", "três", "nessa",
                   "nesse", "naquela", "naquele", "por", "para", "com", "sem", "até", "desde", "quando", "ele",
                   "ela", "eles", "elas", "tudo", "nada", "cada", "aqui", "ali", "lá", "só", "seu", "sua"}


def _como_gancho(frase: str, nomes: set[str] | frozenset[str] = frozenset()) -> str:
    """O gancho da descrição: uma frase curta com o tema. 3.3: não vira mais "Você sabia que...?" (e tira o
    "Você sabia" de quem já vier com ele). `nomes` fica por compatibilidade."""
    f = _RE_VOCE_SABIA.sub("", frase.strip()).strip().rstrip(".…!").strip()
    if not f:
        return ""
    return f[:1].upper() + f[1:]


def frase_busca(b: str) -> str:
    """'por que o mappin faliu' -> 'Por que o mappin faliu?' (a 1ª frase da descrição, com as palavras da busca)."""
    b = re.sub(r"\s+", " ", F.remover_emojis(b or "").replace("#", " ")).strip().strip(".!?…")
    if not b:
        return ""
    b = b[:1].upper() + b[1:]
    pergunta = re.match(r"(?i)(por ?qu[eê]|como|o que|qual|quais|quem|quando|onde|quanto|quantos|e se|existe|pode|"
                        r"d[aá] pra|[eé] verdade|do que|de que|pra que|para que|de onde|e agora)\b", b)   # 3.3: + do que
    return b + ("?" if pergunta else ".")


def _busca_automatica(r: F.Roteiro) -> str:
    """Sem a linha BUSCA: o título sem as maiúsculas de destaque (as palavras que alguém digitaria)."""
    t = re.sub(r"(?<!\S)#\S+", "", F.remover_emojis(r.titulo or "")).strip()
    nomes, siglas = _nomes_e_siglas(r)
    ws = []
    for w in t.split():
        base = re.sub(r"[^A-Za-zÀ-ÿ0-9]", "", w)
        if base.isupper() and len(base) >= 2 and not _e_sigla(base, siglas):
            w = w.replace(base, nomes.get(_sem(base)) or base.lower(), 1)
        ws.append(w)
    return " ".join(ws)


def campos_automaticos(r: F.Roteiro) -> dict[str, str]:
    """Sem IA: monta os campos a partir do próprio roteiro."""
    frases = _frases(_narracao(r))
    livre = F.remover_emojis(_texto_post_livre(r))
    perguntas_post = [f for f in _frases(re.sub(r"#\w+", "", livre)) if f.endswith("?")]
    padrao = ("E você, o que faria nessa situação?" if F.modo_valido(r.modo) == "hipoteticos"
              else "E você, já sabia disso?" if F.modo_valido(r.modo) == "ciencia"
              else "E você, já conhecia essa história?")
    # 3.3: a pergunta do gancho (a 1ª frase) não serve para comentar: ela é respondida no próprio vídeo
    pergunta = next((f for f in reversed(frases[1:]) if f.endswith("?")), "") or \
        (perguntas_post[0] if perguntas_post else padrao)
    corpo = [f for f in frases if f != pergunta]
    nomes = {hashtag(p) for fr in frases + [r.titulo or ""] for n in _nomes_proprios(fr) for p in n.split()}
    gancho = _como_gancho(corpo[0] if corpo else (r.titulo or ""), nomes)
    explic, n = "", 0
    for f in corpo[1:]:
        if (len(explic) + len(f) > 220 and explic) or n == 2:
            break
        explic = (explic + " " + f).strip()
        n += 1
        if len(explic) > 110:
            break
    area = _area_por_texto(r)
    assuntos = _assuntos_por_texto(r, area)
    saida = {"gancho": _encurtar(gancho, 110), "explicacao": _encurtar(explic, 260), "pergunta": _encurtar(pergunta, 120),
             "area": area, "busca": _busca_automatica(r)}
    for k in range(4):
        saida[f"assunto{k + 1}"] = assuntos[k] if len(assuntos) > k else ""
    return saida


def prompt_descricao(r: F.Roteiro) -> str:
    canal = F.dados_canal(F.canal_do_modo(r.modo))
    import fabrica_direto as FD
    if FD.ligado():                          # 3.4.2: sem gancho — a 1ª frase e os títulos diretos
        r_gancho = "- gancho: a 1ª frase do vídeo, dita direto (o assunto do título), até 12 palavras, sem dois pontos.\n"
        r_titulos = (f"- titulos: 3 títulos de até {TITULO_MAX} caracteres. {FD.REGRA_TITULO_IA} (ex.: Por que o Mappin "
                     "faliu?).\n")
    else:
        r_gancho = '- gancho: uma frase curta com o tema e as duas palavras fortes do vídeo, até 12 palavras (nunca "Você sabia").\n'
        r_titulos = (f"- titulos: 3 títulos de até {TITULO_MAX} caracteres, sem #, sem \"Você sabia\", começando pelo tema "
                     "com duas palavras fortes e com UMA palavra-chave em MAIÚSCULAS (ex.: Mappin FALIU: o fim de um "
                     "gigante de São Paulo).\n")
    return (
        f'Você escreve a descrição dos posts do perfil "{canal["rotulo"]}" (vídeos curtos no TikTok, Instagram Reels e '
        "YouTube Shorts), em português do Brasil, a partir do roteiro do vídeo.\n\n"
        + trocas_guia_texto("DESCRICAO") +
        "Responda SOMENTE com JSON válido, sem texto antes ou depois, neste formato:\n"
        '{"gancho": "...", "explicacao": "...", "pergunta": "...", "busca": "...", "titulos": ["...", "...", "..."], '
        '"area": "...", "assuntos": ["...", "...", "..."]}\n\n'
        "Regras:\n"
        + r_gancho +
        "- explicacao: 1 ou 2 frases curtas explicando o fato principal, só com fatos que estão no roteiro.\n"
        "- pergunta: uma pergunta fácil para as pessoas comentarem.\n"
        "- busca: como as pessoas pesquisariam esse assunto no YouTube, de 3 a 6 palavras, em minúsculas "
        "(ex.: por que o mappin faliu).\n"
        + r_titulos +
        f"- area: exatamente uma destas palavras: {', '.join(AREAS)}.\n"
        "- assuntos: 2 a 4 hashtags ESPECÍFICAS do assunto do vídeo (pessoa, lugar, coisa, jogo, evento), que "
        "alguém interessado procuraria; uma palavra cada, sem # e sem acento (ex.: egito, cleopatra, piramides). "
        "Nada genérico como fyp, viral, curiosidades.\n"
        "- Todo número tem o dono certo, sem exagero. Não use emojis nem hashtags nos textos.\n\n"
        f"TÍTULO: {r.titulo}\n" + (f"SÉRIE: {r.serie}\n" if r.serie else "") + f"NARRAÇÃO: {_narracao(r)}\n"
    )


def campos_por_ia(r: F.Roteiro, cfg: F.Cfg) -> dict[str, str]:
    d = _bloco_json(chamar_ia(prompt_descricao(r), cfg, json_saida=True, max_tokens=1024))
    if not isinstance(d, dict):
        raise ErroIA("a IA não mandou a descrição no formato esperado.")
    saida = {k: F.remover_emojis(str(d.get(k) or "")).strip() for k in ("gancho", "explicacao", "pergunta", "busca")}
    tits = d.get("titulos")
    if isinstance(tits, list):
        saida["titulos"] = " | ".join(str(x).strip() for x in tits if str(x).strip())
    saida["area"] = hashtag(str(d.get("area") or ""))
    lista = d.get("assuntos")
    if not isinstance(lista, list):
        lista = [d.get("assunto1"), d.get("assunto2"), d.get("assunto3"), d.get("assunto4")]
    lista = [hashtag(str(x or "")) for x in lista if hashtag(str(x or ""))]
    for k, v in enumerate(lista[:4], 1):
        saida[f"assunto{k}"] = v
    return {k: v for k, v in saida.items() if v}


def completar_campos(campos: dict[str, str], r: F.Roteiro, cfg: F.Cfg | None = None,
                     usar_ia: bool | None = None, avisos: list | None = None) -> dict[str, str]:
    """Completa o que faltar com o automático e escolhe as hashtags de cada rede.
    3.3: o título do post ({titulo_post}) dentro das regras, a frase da busca, os dados do canal (perfil, marca,
    frase) e o pedido do fim repetido ({pedido})."""
    cfg = cfg or F.carregar_cfg()
    auto = campos_automaticos(r)
    final = {k: (campos.get(k) or auto.get(k) or "").strip() for k in ("gancho", "explicacao", "pergunta", "area")}
    final["gancho"] = _como_gancho(final["gancho"]) or final["gancho"]
    if final["area"] not in AREAS:
        final["area"] = auto["area"]
    canal = F.dados_canal(F.canal_do_modo(r.modo), cfg)
    usados = {"curiosidades", canal["marca"], final["area"]} | _GENERICAS_MARCAS
    if F.e_historia(r.modo):                  # 3.3 (item 42): o nome dos personagens não vira hashtag
        import fabrica_historias as FH
        nomes_h = [n for nome in FH.tipos_do_roteiro(r) for n in [nome] + nome.split() if len(n) >= 3]
        final["evitar_tags"] = "|".join(nomes_h)
        usados |= {hashtag(n) for n in nomes_h}
    assuntos: list[str] = []
    for k in ("assunto1", "assunto2", "assunto3", "assunto4"):
        for fonte in (campos, auto):
            a = hashtag(fonte.get(k, ""))
            if len(a) >= 2 and a not in usados and a not in assuntos and a not in _PROIBIDAS:
                assuntos.append(a)
    # primeiro os que vieram do roteiro/IA, depois os automáticos
    principais = [hashtag(campos.get(f"assunto{k}", "")) for k in range(1, 5)]
    assuntos.sort(key=lambda a: (0 if a in principais else 1))
    for k in range(4):
        final[f"assunto{k + 1}"] = assuntos[k] if len(assuntos) > k else ""
    import fabrica_formatos as FFMT
    final["formato"] = FFMT.do_roteiro(r)                       # 3.3: o formato e o assunto do momento
    final["ficcao"] = "sim" if F.e_historia(r.modo) and \
        F.sem_acento(str(getattr(r, "historia", "") or "")).lower().startswith("invent") else ""   # 3.3 (item 42)
    tags = escolher_hashtags(final, final["area"], r.nome, r.modo, cfg, final["formato"],
                             str(getattr(r, "momento", "") or ""))
    final["hashtags_tiktok"], final["hashtags_instagram"] = tags["tiktok"], tags["instagram"]
    final["hashtags_youtube"], final["hashtag_titulo"] = tags["youtube"], tags["titulo"]
    final["titulo"] = r.titulo
    final["titulo_post"] = validar_titulo(r.titulo or final["gancho"], r, cfg, usar_ia, avisos)
    final["busca"] = frase_busca(campos.get("busca") or auto.get("busca") or "")
    final["titulos"] = campos.get("titulos", "")
    final.update(perfil=canal["perfil"], marca=canal["marca"], canal=canal["nome"], frase_canal=canal["frase"],
                 emoji_canal=canal["emoji"])
    try:
        import fabrica_pedido as FPED
        final["pedido"] = FPED.texto_post(r.nome, cfg)
        final["palavra"] = FPED.do_video(r.nome).get("palavra", "")
    except Exception:  # noqa: BLE001
        final["pedido"], final["palavra"] = "", ""
    final["fontes"], final["fontes_curtas"] = linhas_fontes(r)       # 3.3 (item 40)
    try:                                                     # 3.3: os nomes dos passos (Sobrevivência e Construir)
        pl = FFMT.plano(r)
        final["passos"] = ("✅ Passos: " + " · ".join(pl.passos)) if pl.passos else ""
        if final["formato"] == "quem_ganha" and len(pl.lados) == 2 and not campos.get("pergunta"):
            final["pergunta"] = f"Quem ganha: {pl.lados[0]} ou {pl.lados[1]}?"
    except Exception:  # noqa: BLE001
        final["passos"] = ""
    return final


def fontes_do_roteiro(r: F.Roteiro) -> list[str]:
    """3.3: os links das linhas "// FONTE:" do roteiro (as que a Fábrica põe quando acha o tema na Wikipédia)."""
    try:
        texto = F.ler_texto(r.arquivo)
    except Exception:  # noqa: BLE001
        return []
    urls = []
    for li in texto.split("\n"):
        m = re.match(r"^\s*//\s*FONTES?\s*:\s*(.+)$", li, re.I)
        if m:
            for u in re.findall(r"https?://\S+", m.group(1)):
                u = u.rstrip(".,;)")
                if u not in urls:
                    urls.append(u)
    return urls[:3]


def linhas_fontes(r: F.Roteiro) -> tuple[str, str]:
    """3.3 (item 40): nos fatos e na ciência, a descrição lista as fontes e avisa que os números são aproximados
    (como os canais de explicador). No E se (hipótese) não entra."""
    fmt = F.sem_acento(str(getattr(r, "formato", "") or "")).lower()
    if F.modo_valido(r.modo) == "hipoteticos" and not (fmt.startswith("ciencia") or fmt.startswith("sobreviv")):
        return "", ""                  # 3.3: a Sobrevivência (orientação oficial) também lista as fontes
    urls = fontes_do_roteiro(r)
    if not urls:
        return "", ""
    import urllib.parse as up

    def nome(u: str) -> str:
        pu = up.urlparse(u)
        if "wikipedia.org" in pu.netloc:
            return "Wikipédia (" + up.unquote(pu.path.rsplit("/", 1)[-1]).replace("_", " ") + ")"
        return pu.netloc.replace("www.", "")
    longa = "📚 Fontes: " + " · ".join(urls) + " (os números são aproximados)"
    curta = "📚 Fontes: " + ", ".join(nome(u) for u in urls) + " · números aproximados"
    return longa, curta


class _Seguro(dict):
    def __missing__(self, chave: str) -> str:
        return ""


def _limpar_texto(t: str) -> str:
    linhas = []
    for li in t.split("\n"):
        li = re.sub(r"(?<!\S)#(?=\s|$)", "", li)              # hashtag que ficou vazia
        vistas, partes = set(), []
        for tok in li.split(" "):                            # hashtag repetida na mesma linha
            if tok.startswith("#") and len(tok) > 1:
                if tok.lower() in vistas:
                    continue
                vistas.add(tok.lower())
            partes.append(tok)
        li = re.sub(r"[ \t]{2,}", " ", " ".join(partes)).strip()
        if not re.search(r"[0-9A-Za-zÀ-ÿ]", li):            # linha que sobrou só com o emoji (campo vazio)
            li = ""
        linhas.append(li)
    texto = re.sub(r"\n{3,}", "\n\n", "\n".join(linhas)).strip()
    return texto


def montar_descricoes(campos: dict[str, str], modelos: dict[str, str] | None = None) -> dict[str, str]:
    modelos = modelos or carregar_modelos()
    saida = {}
    sobrev = campos.get("formato") == "sobrevivencia"
    for chave, _rot in SECOES_DESCRICAO:
        modelo = modelos.get(chave, "")
        if sobrev and modelos.get("sobrevivencia_" + chave, "").strip():     # 3.3 (item 46): o modelo do formato
            modelo = modelos["sobrevivencia_" + chave]
        try:
            texto = _limpar_texto(modelo.format_map(_Seguro(campos)))
        except (ValueError, IndexError, KeyError, AttributeError):   # modelo editado com { } errado
            modelo = _ler_modelos(MODELOS_PADRAO).get(chave, "")
            texto = _limpar_texto(modelo.format_map(_Seguro(campos)))
        if not str(campos.get("perfil") or "").strip():     # 3.3: canal sem perfil (Histórias): sem "Segue @"
            texto = re.sub(r"(?m)^.*Segue @(?=\s|$).*\n?", "", texto).strip("\n")
        if campos.get("ficcao") and chave in ("tiktok", "instagram", "youtube_descricao") and texto:
            linhas = texto.split("\n")                      # 3.3 (item 42): história inventada nunca passa por real
            linhas.insert(1, "📖 História inventada (ficção).")
            texto = "\n".join(linhas)
        if chave == "youtube_titulo":
            # 3.3: o título do YouTube segue as regras (até 50 caracteres, sem #, uma palavra-chave em MAIÚSCULAS)
            texto = validar_titulo(" ".join(texto.split()), None, usar_ia=False) or campos.get("titulo_post", "")
        elif chave in ("tiktok", "instagram") and texto:
            # a 1ª linha do TikTok e do Instagram também não leva "Você sabia" nem #
            linhas = texto.split("\n")
            linhas[0] = _RE_VOCE_SABIA.sub("", linhas[0]).strip() or linhas[0]
            linhas[0] = linhas[0][:1].upper() + linhas[0][1:]
            texto = "\n".join(linhas)
        saida[chave] = texto
    return saida


def texto_descricao(r: F.Roteiro, descricoes: dict[str, str], origem: str, cabecalho: bool = False) -> str:
    # 3.4 (item 3): só a descrição de cada rede (sem o título e o modelo no topo, a não ser que você ligue)
    partes = [f"DESCRIÇÃO DOS POSTS — {r.titulo}", f"({origem} · {time.strftime('%d/%m/%Y %H:%M')})", ""] \
        if cabecalho else []
    for chave, rot in SECOES_DESCRICAO:
        partes += [f"==================== {rot} ====================", descricoes.get(chave, ""), ""]
    return "\n".join(partes).rstrip() + "\n"


def ler_descricao(p: Path) -> dict[str, str]:
    """Lê um _descricao.txt de volta: {tiktok, instagram, youtube_titulo, youtube_descricao}."""
    if not p.exists():
        return {}
    blocos: dict[str, list[str]] = {}
    atual = None
    nomes = {rot: chave for chave, rot in SECOES_DESCRICAO}
    for li in F.normalizar_linhas(F.ler_texto(p)).split("\n"):
        m = re.match(r"^=+\s*(.+?)\s*=+$", li.strip())
        if m:
            atual = nomes.get(m.group(1).strip().upper())
            if atual:
                blocos[atual] = []
            continue
        if atual:
            blocos[atual].append(li)
    return {k: "\n".join(v).strip() for k, v in blocos.items()}


ULTIMOS_CAMPOS: dict[str, dict] = {}        # 3.3: os campos da última descrição de cada vídeo (para o pacote)


def escrever_descricao(r: F.Roteiro, cfg: F.Cfg, destino: Path, avisos: list | None = None,
                       usar_ia: bool = True) -> dict[str, str]:
    """Escreve <nome>_descricao.txt com o texto pronto de cada rede. Devolve os textos."""
    campos = campos_do_roteiro(r)
    origem = "campos do roteiro"
    falta = [k for k in ("gancho", "explicacao", "pergunta") if not campos.get(k)]
    if falta and usar_ia and cfg.b("post", "descricao_com_ia", True) and automatica(cfg):
        try:
            campos = {**campos_por_ia(r, cfg), **campos}
            origem = f"escrita pela IA ({PROVEDORES[provedor(cfg)]})"
        except ErroIA as e:
            if avisos is not None:
                avisos.append(f"descrição: a IA falhou ({e}); montei a partir do roteiro")
            origem = "montada a partir do roteiro"
    elif falta:
        origem = "montada a partir do roteiro"
    final = completar_campos(campos, r, cfg, None if usar_ia else False, avisos)
    ULTIMOS_CAMPOS[r.nome] = final                # 3.3: o pacote de postagem usa os mesmos campos
    textos = montar_descricoes(final)
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(texto_descricao(r, textos, origem, cfg.b("post", "cabecalho_descricao", False)),
                       encoding="utf-8-sig")
    registrar_hashtags(r.nome, {k: final[k] for k in ("hashtags_tiktok", "hashtags_instagram", "hashtags_youtube")})
    return textos


def refazer_descricao(video: Path, cfg: F.Cfg) -> Path:
    """Reescreve a descrição de um vídeo pronto (usa o roteiro com o mesmo nome)."""
    rot = F.P_ROTEIROS / f"{video.stem}.txt"
    if not rot.exists():
        raise ErroIA(f"não achei o roteiro {rot.name} para refazer a descrição.")
    destino = F.destino_pronto(video.stem, "_descricao.txt")
    escrever_descricao(F.ler_roteiro(rot), cfg, destino)
    solto = F.P_PRONTOS / destino.name            # o antigo, de antes das subpastas
    if solto != destino and solto.exists():
        solto.unlink(missing_ok=True)
    return destino
