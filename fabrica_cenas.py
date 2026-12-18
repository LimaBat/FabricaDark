"""Fábrica Dark 2.1 — cenas animadas do quadro dos bonecos (parte "E se...?").

Na parte E se...? nada é foto nem desenho de IA: o quadro em cima dos bonecos mostra um CENÁRIO animado
(espaço, mar, cidade...) com ÍCONES que se mexem (a Terra gira, a Lua some, o carro atravessa...).
Tudo é desenhado aqui, em vetor, no mesmo estilo dos bonecos (contorno escuro grosso, cores chapadas).

No roteiro:   > boneco: B pensativo | cena: espaço; terra gira; lua some
A IA de texto escreve a "cena:" com o vocabulário abaixo. Sem "cena:", a Fábrica monta uma sozinha a partir
da fala (procura as coisas citadas: Lua, mar, carro, pessoas...).
"""
from __future__ import annotations

import os
import math
import random
import re
import unicodedata
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any, Callable, Sequence

from PIL import Image, ImageChops, ImageDraw, ImageFilter
import fabrica_texto as FTX  # noqa: F401  (3.3: texto seguro e centralizado no Pillow)

PW, PH = 920, 660                    # tamanho do quadro (o mesmo QUADRO dos bonecos)
EXTRA_TELA_CHEIA = 1.5               # 2.2: na tela cheia os ícones ficam maiores
K = 2                                # desenha os ícones em 2x e reduz (bordas lisas)
TINTA = (36, 22, 44)                 # contorno (o mesmo dos bonecos)
BRANCO = (255, 255, 255)


def _sa(s: str) -> str:
    return "".join(ch for ch in unicodedata.normalize("NFD", s or "") if unicodedata.category(ch) != "Mn").lower()


# ====================================================================== vocabulário
ICONES_SIN: dict[str, tuple[str, ...]] = {
    "terra": ("terra", "planeta terra", "mundo", "globo", "earth", "world", "globe"),
    "lua": ("lua", "luas", "moon"),
    "sol": ("sol", "sun"),
    "estrela": ("estrela", "estrelas", "star", "stars"),
    "planeta": ("planeta", "planetas", "saturno", "jupiter", "marte", "netuno", "planet", "saturn", "mars"),
    "foguete": ("foguete", "foguetes", "nave", "naves", "rocket", "spaceship"),
    "meteoro": ("meteoro", "meteoros", "meteorito", "asteroide", "asteroides", "cometa", "meteor", "asteroid", "comet"),
    "ovni": ("ovni", "disco voador", "alien", "aliens", "alienigena", "extraterrestre", "et", "ufo"),
    "nuvem": ("nuvem", "nuvens", "cloud", "clouds", "ar", "vento", "wind"),
    "chuva": ("chuva", "chover", "chovendo", "rain", "raining"),
    "raio": ("raio", "raios", "trovao", "tempestade", "relampago", "eletricidade", "energia", "bateria",
             "lightning", "storm", "electricity", "energy"),
    "neve": ("neve", "nevando", "floco", "snow", "snowflake"),
    "gota": ("gota", "gotas", "agua", "copo", "beber", "water", "drop", "drink"),
    "onda": ("onda", "ondas", "tsunami", "mare", "wave", "waves", "tide"),
    "arvore": ("arvore", "arvores", "tree", "trees", "madeira", "wood"),
    "flor": ("flor", "flores", "planta", "plantas", "flower", "plant", "plants"),
    "montanha": ("montanha", "montanhas", "morro", "everest", "mountain", "mountains"),
    "vulcao": ("vulcao", "vulcoes", "lava", "magma", "volcano"),
    "fogo": ("fogo", "chama", "chamas", "incendio", "queimar", "queimando", "fire", "flame", "burn", "burning"),
    "gelo": ("gelo", "geleira", "iceberg", "congelado", "ice", "frozen", "glacier"),
    "pessoa": ("pessoa", "homem", "mulher", "humano", "voce", "alguem", "astronauta", "crianca", "bebe",
               "person", "human", "man", "woman", "astronaut", "kid", "you"),
    "multidao": ("pessoas", "gente", "humanos", "humanidade", "multidao", "populacao", "todo mundo", "todos",
                 "people", "humans", "humanity", "crowd", "everyone", "population"),
    "peixe": ("peixe", "peixes", "tubarao", "baleia", "fish", "shark", "whale"),
    "passaro": ("passaro", "passaros", "ave", "aves", "pombo", "bird", "birds"),
    "dinossauro": ("dinossauro", "dinossauros", "tiranossauro", "dino", "dinosaur", "dinosaurs", "t-rex", "rex"),
    "cachorro": ("cachorro", "cachorros", "cao", "gato", "gatos", "bicho", "bichos", "animal", "animais",
                 "dog", "dogs", "cat", "cats", "pet"),
    "casa": ("casa", "casas", "lar", "house", "home"),
    "predio": ("predio", "predios", "edificio", "arranha-ceu", "arranha ceu", "building", "skyscraper"),
    "carro": ("carro", "carros", "transito", "onibus", "car", "cars", "traffic", "bus"),
    "aviao": ("aviao", "avioes", "voo", "plane", "airplane", "flight"),
    "navio": ("navio", "navios", "barco", "barcos", "ship", "boat"),
    "relogio": ("relogio", "tempo", "hora", "horas", "minuto", "minutos", "segundo", "segundos", "clock", "time",
                "hour", "minute", "second"),
    "termometro": ("termometro", "temperatura", "graus", "thermometer", "temperature", "degrees"),
    "dinheiro": ("dinheiro", "reais", "real", "dolar", "dolares", "grana", "rico", "ricos", "money", "cash", "rich",
                 "dollar", "dollars"),
    "moeda": ("moeda", "moedas", "ouro", "coin", "coins", "gold"),
    "coracao": ("coracao", "amor", "heart", "love"),
    "lampada": ("lampada", "ideia", "luz", "light", "idea", "bulb"),
    "celular": ("celular", "telefone", "smartphone", "internet", "computador", "phone", "computer"),
    "livro": ("livro", "livros", "escola", "estudar", "historia", "book", "books", "school"),
    "maca": ("maca", "comida", "comer", "fome", "alimento", "fruta", "food", "apple", "eat", "hungry"),
    "trofeu": ("trofeu", "recorde", "campeao", "vencer", "ganhar", "trophy", "record", "win", "champion"),
    "coroa": ("coroa", "rei", "rainha", "reino", "crown", "king", "queen"),
    "bomba": ("bomba", "bombas", "dinamite", "bomb", "dynamite"),
    "explosao": ("explosao", "explosoes", "boom", "bum", "explosion", "blast"),
    "lupa": ("lupa", "investigar", "procurar", "pesquisa", "cientista", "magnifier", "search", "scientist"),
    "cerebro": ("cerebro", "mente", "pensar", "inteligencia", "memoria", "brain", "mind", "think"),
    "olho": ("olho", "olhos", "ver", "enxergar", "visao", "eye", "eyes", "see", "vision"),
    "alerta": ("alerta", "perigo", "cuidado", "risco", "perigoso", "warning", "danger", "dangerous"),
    "interrogacao": ("pergunta", "duvida", "misterio", "question", "mystery", "?"),
    "exclamacao": ("exclamacao", "surpresa", "!"),
    "check": ("certo", "correto", "verdade", "sim", "check", "true", "yes"),
    "xis": ("errado", "mentira", "falso", "proibido", "wrong", "false"),       # 3.3: sem "no" (no olho, no mar)
    "terremoto": ("terremoto", "terremotos", "sismo", "abalo", "earthquake", "quake"),               # 3.2
    "furacao": ("furacao", "furacoes", "tufao", "ciclone", "hurricane", "typhoon", "cyclone"),     # 3.2
    "tornado": ("tornado", "tornados", "redemoinho", "twister"),                                    # 3.2
    # 3.3 (item 24): o corpo e a ciência do dia a dia
    "neuronio": ("neuronio", "neuronios", "nervo", "nervos", "sinapse", "sinapses", "neural", "neuron", "neurons",
                 "nerve", "nerves"),
    "celula": ("celula", "celulas", "cell", "cells"),
    "bacteria": ("bacteria", "bacterias", "germe", "germes", "microbio", "microbios", "microrganismo",
                 "microrganismos", "virus", "fungo", "fungos", "bacterium", "germ", "germs", "microbe"),
    "dna": ("dna", "gene", "genes", "genetica", "genetico", "cromossomo", "cromossomos", "genetics"),
    "dente": ("dente", "dentes", "dentista", "molar", "mordida", "tooth", "teeth"),
    "osso": ("osso", "ossos", "esqueleto", "cranio", "femur", "bone", "bones", "skeleton", "skull"),
    "musculo": ("musculo", "musculos", "musculatura", "biceps", "diafragma", "caibra", "caimbra", "muscle",
                "muscles", "cramp"),
    "estomago": ("estomago", "barriga", "intestino", "intestinos", "digestao", "suco gastrico", "stomach", "belly",
                 "gut", "digestion"),
    "pulmao": ("pulmao", "pulmoes", "respirar", "respiracao", "respirando", "folego", "soluco", "solucos",
               "solucar", "lung", "lungs", "breath", "breathe", "breathing", "hiccup", "hiccups"),
    "nariz": ("nariz", "narina", "narinas", "cheiro", "cheirar", "olfato", "espirro", "espirrar", "nose", "smell",
              "sneeze"),
    "orelha": ("orelha", "orelhas", "ouvido", "ouvidos", "ouvir", "escutar", "audicao", "barulho", "barulhos", "ear",
               "ears", "hear", "hearing", "noise"),
    "mao": ("mao", "maos", "dedo", "dedos", "palma", "hand", "hands", "finger", "fingers"),
}
CENARIOS_SIN: dict[str, tuple[str, ...]] = {
    "espaco": ("espaco", "universo", "galaxia", "cosmos", "orbita", "space", "universe", "galaxy", "orbit"),
    "ceu": ("ceu", "dia", "sky", "day", "atmosfera", "atmosphere"),
    "noite": ("noite", "escuro", "escuridao", "night", "dark", "darkness"),
    "mar": ("mar", "oceano", "oceanos", "praia", "fundo do mar", "sea", "ocean", "beach"),
    "cidade": ("cidade", "cidades", "rua", "ruas", "city", "street", "town"),
    "natureza": ("natureza", "floresta", "campo", "selva", "mato", "fazenda", "nature", "forest", "jungle", "farm"),
    "gelo": ("frio", "polo", "antartida", "artico", "inverno", "congelar", "cold", "winter", "arctic", "antarctica"),
    "calor": ("calor", "deserto", "quente", "inferno", "seca", "heat", "desert", "hot"),
    "laboratorio": ("laboratorio", "ciencia", "experimento", "quimica", "lab", "science", "experiment"),
    "lousa": ("lousa", "aula", "matematica", "conta", "calculo", "formula", "chalkboard", "math", "class"),
    "fundo": ("fundo", "nada", "vazio", "plain"),
}
ACOES_SIN: dict[str, tuple[str, ...]] = {
    "sumir": ("some", "somem", "sumir", "sumindo", "sumiu", "sumisse", "sumiram", "desaparece", "desaparecer", "desaparecendo",
              "desapareceu", "desaparecesse", "desaparecem", "vanish", "vanishes", "disappear", "disappears", "gone"),
    "parar": ("para", "param", "parar", "parou", "parasse", "parando", "stop", "stops"),
    "girar": ("gira", "giram", "girar", "girando", "roda", "rodam", "rodar", "rodando", "spin", "spins", "rotate", "spinning"),
    "explodir": ("explode", "explodem", "explodir", "explodindo", "explodiu", "explodisse", "explodes", "exploding"),
    "cair": ("cai", "caem", "cair", "caindo", "caiu", "caisse", "despenca", "despencam", "fall", "falls", "falling", "crash"),
    "subir": ("sobe", "sobem", "subir", "subindo", "decola", "decolam", "decolar", "decolando", "levanta", "rise", "launch", "lift"),
    "voar": ("voa", "voam", "voar", "voando", "voasse", "atravessa", "passa", "saem voando", "fly", "flies", "flying"),
    "crescer": ("cresce", "crescem", "crescer", "crescendo", "crescesse", "aumenta", "aumentam", "aumentar", "gigante", "enorme", "maior",
                "grow", "grows", "bigger", "huge", "giant"),
    "encolher": ("encolhe", "encolhem", "encolher", "encolhendo", "diminui", "diminuem", "diminuir", "pequeno", "pequena", "minusculo",
                 "shrink", "shrinks", "tiny", "smaller"),
    "derreter": ("derrete", "derretem", "derreter", "derretendo", "derretesse", "melt", "melts", "melting"),
    "tremer": ("treme", "tremem", "tremer", "tremendo", "terremoto", "chacoalha", "shake", "shakes", "earthquake"),
    "pulsar": ("bate", "batendo", "pulsa", "pulsar", "beat", "beats", "pulse"),
    "orbitar": ("orbita", "orbitam", "orbitar", "orbitando", "em volta", "ao redor", "orbits", "around"),
    "acender": ("acende", "acendem", "acender", "brilha", "brilham", "brilhar", "brilhando", "ilumina", "shine", "glow", "lights"),
    "apagar": ("apaga", "apagam", "apagar", "apagou", "apagasse", "escurece", "turns off", "dims"),
    "congelar": ("congela", "congelam", "congelar", "congelando", "congelasse", "freeze", "freezes", "freezing"),
    "esquentar": ("esquenta", "esquentam", "esquentar", "ferve", "fervem", "ferver", "aquece", "aquecer", "heat up", "boil", "boils"),
    "multiplicar": ("muitos", "muitas", "milhoes", "bilhoes", "mil", "varios", "varias", "multiplica", "many",
                    "millions", "billions", "thousands", "lots"),
}
ACOES = tuple(ACOES_SIN) + ("entrar", "flutuar")
# coisas do céu pedem o cenário do espaço; peixe pede o mar...
CENARIO_DO_ICONE = {"terra": "espaco", "lua": "espaco", "planeta": "espaco", "foguete": "espaco", "meteoro": "espaco",
                    "ovni": "espaco", "estrela": "espaco", "peixe": "mar", "navio": "mar", "onda": "mar",
                    "predio": "cidade", "carro": "cidade", "arvore": "natureza", "flor": "natureza",
                    "dinossauro": "natureza", "passaro": "ceu", "aviao": "ceu", "nuvem": "ceu", "chuva": "ceu",
                    "raio": "noite", "neve": "gelo", "gelo": "gelo", "fogo": "calor", "vulcao": "calor",
                    "termometro": "calor", "lupa": "laboratorio", "cerebro": "laboratorio", "livro": "lousa",
                    # 3.3: as coisas bem pequenas ficam no laboratório
                    "neuronio": "laboratorio", "celula": "laboratorio", "bacteria": "laboratorio",
                    "dna": "laboratorio"}


def _tabela(sin: dict[str, tuple[str, ...]]) -> list[tuple[str, str]]:
    """[(sinônimo sem acento, chave)], do mais comprido para o mais curto (casa 'planeta terra' antes de 'terra')."""
    out = [(_sa(s), k) for k, lista in sin.items() for s in lista]
    out += [(_sa(k), k) for k in sin if all(_sa(k) != x for x, _k in out)]     # o próprio nome também vale
    return sorted(out, key=lambda x: -len(x[0]))


_T_ICONES, _T_CENARIOS, _T_ACOES = _tabela(ICONES_SIN), _tabela(CENARIOS_SIN), _tabela(ACOES_SIN)


def _achar(texto: str, tabela: list[tuple[str, str]]) -> list[tuple[int, str]]:
    """Todas as ocorrências (posição, chave) de palavras da tabela no texto (palavras inteiras)."""
    t = " " + re.sub(r"([?!])", r" \1 ", re.sub(r"[^a-z0-9?!\- ]+", " ", _sa(texto))) + " "   # 3.2: "sol?" acha "sol"
    achados, ocupado = [], [False] * len(t)
    for sin, chave in _tabela_iter(tabela):
        for m in re.finditer(r"(?<=[ ])" + re.escape(sin) + r"(?=[ ])", t):
            if any(ocupado[m.start():m.end()]):
                continue
            for i in range(m.start(), m.end()):
                ocupado[i] = True
            achados.append((m.start(), chave))
    return sorted(achados)


def _faixas(texto: str, tabela: list[tuple[str, str]]) -> list[tuple[int, int, str]]:
    """3.7: como o _achar, mas com o fim de cada achado: [(início, fim, chave)]."""
    t = " " + re.sub(r"([?!])", r" \1 ", re.sub(r"[^a-z0-9?!\- ]+", " ", _sa(texto))) + " "
    achados, ocupado = [], [False] * len(t)
    for sin, chave in _tabela_iter(tabela):
        for m in re.finditer(r"(?<=[ ])" + re.escape(sin) + r"(?=[ ])", t):
            if any(ocupado[m.start():m.end()]):
                continue
            for i in range(m.start(), m.end()):
                ocupado[i] = True
            achados.append((m.start(), m.end(), chave))
    return sorted(achados)


def _tabela_iter(tabela: list[tuple[str, str]]):
    return iter(tabela)


def _tempo_fala(palavras: list, chaves: Sequence[str], desde: float) -> float | None:
    """3.2: quando a fala diz uma das palavras (palavras = [(ini, fim, palavra)] em segundos da cena)."""
    if not chaves:
        return None
    for ini, _fim, w in palavras:
        if ini < desde:
            continue
        p = _sa(re.sub(r"[^\wÀ-ú]", "", str(w)))
        if len(p) < 2:
            continue
        for ch in chaves:
            if len(ch) >= 3 and (p.startswith(ch) or (len(p) >= 4 and ch.startswith(p[:6]))):
                return ini
    return None


# ====================================================================== a cena
@dataclass
class Item:
    icone: str
    acao: str = "entrar"
    qtd: int = 1
    rotulo: str = ""                                # 3.6: a palavra da fala/cena, escrita embaixo do desenho


@dataclass
class Cena2D:
    cenario: str = "fundo"
    itens: list[Item] = field(default_factory=list)
    texto: str = ""
    setas: list = field(default_factory=list)       # 3.2: [(de, para)] setas entre os desenhos ("sol -> terra")
    itens2: list[Item] = field(default_factory=list)  # 3.3: a fala cita mais de 4 coisas: a 2ª composição
    relacoes: list = field(default_factory=list)      # 3.7: [(a, b, tipo, verbo)] o que a fala diz que acontece

    def chave(self) -> str:
        return (self.cenario + "|" + ";".join(f"{i.icone}:{i.acao}:{i.qtd}" for i in self.itens) + "|" + self.texto
                + "|" + ",".join(f"{a}>{b}" for a, b in self.setas)
                + "|" + ";".join(f"{i.icone}:{i.acao}" for i in self.itens2)
                + "|" + ",".join(f"{a}{t}{b}" for a, b, t, _v in self.relacoes))


MAX_ITENS = 4                                       # 3.2: até 4 desenhos por cena (antes 3)
_SETA_CENA = re.compile(r"\s*(?:->|→|=>|➜|➔)\s*")


# 3.9: a "onda" de cada assunto (antes toda onda era a do mar): o resto da frase e da cena diz qual é
CONTEXTO_ONDA = (
    ("onda", r"\b(mar|mares|praia|oceano|surf|surfista|tsunami|mare|barco|navio|litoral|maremoto)"),
    ("onda_sonora", r"\b(som|sons|sonor|ouvi|ouvid|escut|eco|barulh|vibra|alto-falante|musica|grit|voz|vozes|ultrass|"
                    r"orelha|decibe|fala|falar)"),
    ("onda_luz", r"\b(luz|luzes|lumin|cores|arco-iris|prisma|espectro|brilh|enxerg|visivel|lampada)"),
    ("onda_radio", r"\b(radio|sinal|sinais|antena|wi-?fi|celular|transmiss|internet)"),
    ("onda_eletromagnetica", r"\b(eletromagn|micro-?ondas|raio-?x|raios x|radiac|infraverm|ultraviol|eletric|magnet)"),
    ("onda_sismica", r"\b(terremot|sism|tremor|abalo|tectonic)"),
    ("onda_choque", r"\b(explos|choque|estrond|bomba)"),
    ("onda_cerebral", r"\b(cerebr|neuroni|mente)"),
    ("onda_gravitacional", r"\b(gravitac|buraco negro|buracos negros|espaco-tempo)"),
    ("onda_calor", r"\b(calor|quente|temperatura)"),
    ("onda_senoidal", r"\b(frequenc|amplitud|comprimento de onda|oscila|fisica|hertz|energia|vacuo|propag)"),
)


def onda_certa(texto: str) -> str:
    """3.9: o desenho da "onda" pelo assunto ("ondas" com som = onda sonora; com mar = a onda do mar)."""
    s_ = " " + _sa(texto or "") + " "
    for ic, rx in CONTEXTO_ONDA:
        if re.search(rx, s_) and (ic == "onda" or ic in DESENHOS):
            return ic
    return "onda"


def ajustar_ondas(cena: "Cena2D", texto: str) -> "Cena2D":
    """3.9: troca a onda do mar pela onda do assunto da cena (som, luz, rádio, terremoto...)."""
    if any(it.icone == "onda" for it in cena.itens + cena.itens2):
        certo = onda_certa(texto)
        if certo != "onda":
            for it in cena.itens + cena.itens2:
                if it.icone == "onda":
                    it.icone = certo
    return cena


def interpretar(spec: str, fala: str = "", expr: str = "", texto: str = "") -> Cena2D:
    """'espaço; terra gira; lua some' -> Cena2D. Sem spec (ou sem nada reconhecido), monta pela fala."""
    cena = Cena2D(texto=texto)
    pedacos = []
    for p0 in [p.strip() for p in re.split(r"[;,\n]|\s+e\s+|\s+and\s+", spec or "") if p.strip()]:
        sub = [x.strip() for x in _SETA_CENA.split(p0) if x.strip()]
        for k, x in enumerate(sub):                    # 3.2: "sol -> terra": uma seta entre os dois
            pedacos.append((x, k > 0))
    ultimo_do_anterior = None
    lugar_icone = ""                                   # 3.7: o lugar que também é desenho ("vulcão"), se nada mais vier
    for p, depois_da_seta in pedacos:
        cen = _achar(p, _T_CENARIOS)
        ics = _achar(p, _T_ICONES)
        acs = _achar(p, _T_ACOES)
        if cen and ics:          # 3.7: o desenho que é só um pedaço do nome do lugar ("mundo" em "mundo microscópico") sai
            fx = [(a, b) for a, b, _c in _faixas(p, _T_CENARIOS)]
            ics = [(a, c) for a, b, c in _faixas(p, _T_ICONES)
                   if not any(fa <= a and b <= fb and (fb - fa) > (b - a) for fa, fb in fx)]
            if len(ics) == 1 and ics[0][0] == cen[0][0] and not acs and cena.cenario == "fundo" and not cena.itens:
                lugar_icone = ics[0][1]
                ics = []         # 3.7: "> cena: montanha; ...": a 1ª palavra é o lugar (o desenho grande já é o fundo)
        if cen and not ics:
            cena.cenario = cen[0][1]
            continue
        if any(ic == "terra" for _pos, ic in ics) and \
                re.search(r"\b(na|pela|sobre a|sob a|da|com|no chao de|de) terra\b", _sa(p)) and \
                not re.search(r"\b(planeta|mundo|globo|gira|orbita|espaco)\b", _sa(p)):
            ics = [(pos, ic) for pos, ic in ics if ic != "terra"]   # 3.9.1: "rola na terra" é o chão, não o planeta
        antes = len(cena.itens)
        primeiro_aqui = None
        for k, (pos, ic) in enumerate(ics[:3]):
            # o verbo mais perto deste ícone (dentro do mesmo pedaço)
            acao = min(acs, key=lambda a: abs(a[0] - pos))[1] if acs else "entrar"
            qtd = 1
            if acao == "multiplicar":
                qtd, acao = 9, "entrar"
            if ic == "multidao":
                ic, qtd = "pessoa", max(qtd, 5)
            ja = next((i for i in cena.itens if i.icone == ic), None)
            if ja is None:
                cena.itens.append(Item(ic, acao, qtd))
                idx = len(cena.itens) - 1
            else:
                idx = cena.itens.index(ja)
                if acao != "entrar" and ja.acao == "entrar":    # "gelo; gelo derrete": o 2º diz o que acontece
                    ja.acao, ja.qtd = acao, max(ja.qtd, qtd)
            if primeiro_aqui is None:
                primeiro_aqui = idx
        if depois_da_seta and ultimo_do_anterior is not None and primeiro_aqui is not None \
                and primeiro_aqui != ultimo_do_anterior:
            cena.setas.append((ultimo_do_anterior, primeiro_aqui))
        if len(cena.itens) > antes or primeiro_aqui is not None:
            ultimo_do_anterior = primeiro_aqui if len(cena.itens) == antes else len(cena.itens) - 1
        if cen and ics:
            # 3.7: "natureza; vulcão explode": a palavra que é desenho E lugar ("vulcão", "montanha") não troca o
            # lugar que a cena já escolheu
            iguais = {p0 for p0, _c in ics} & {p0 for p0, _c in cen}
            if cena.cenario == "fundo" or not all(p0 in iguais for p0, _c in cen):
                cena.cenario = next((c for p0, c in cen if p0 not in iguais), cen[0][1])
    if not cena.itens and lugar_icone:                       # 3.7: "> cena: vulcão; lava desce": o vulcão aparece
        cena.itens = [Item(lugar_icone)]
    if not cena.itens:
        auto = da_fala(fala, expr)
        cena.itens = auto.itens
        if cena.cenario == "fundo":
            cena.cenario = auto.cenario
    if cena.cenario == "fundo" and cena.itens:
        cena.cenario = next((CENARIO_DO_ICONE[i.icone] for i in cena.itens if i.icone in CENARIO_DO_ICONE), "fundo")
    cena.itens2 = cena.itens[MAX_ITENS:MAX_ITENS * 2]        # 3.3: o que não cabe vai para a 2ª composição
    cena.itens = cena.itens[:MAX_ITENS]
    cena.setas = [(a, b) for a, b in cena.setas if a < len(cena.itens) and b < len(cena.itens)]
    rotular(cena, spec, fala)                                # 3.6: o nome de cada coisa embaixo do desenho
    if ACOES_VIVAS[0] and not cena.setas:                    # 3.7: "gás sobe até o olho" na cena: a ação acontece
        for a, b, tipo, verbo in relacoes_do_texto(cena, re.sub(r"[;,]", ".", spec or "")):
            if tipo != "seta":
                cena.relacoes.append((a, b, tipo, verbo))
    return cena


# ====================================================================== 3.6: nomes e setas que explicam
ROTULOS = [True]                    # [cenas] nomes_nos_desenhos (o motor liga/desliga antes de desenhar)
_SEM_ROTULO = {"pessoa", "multidao", "interrogacao", "exclamacao", "check", "xis", "alerta"}
# 3.7: as palavras de gente que caem no desenho do hospital (o prédio): com as pessoas desenhadas, viram gente
_GENTE_DO_HOSPITAL = {"medico", "medica", "medicos", "medicas", "enfermeira", "enfermeiro", "enfermeiras", "enfermeiros",
                      "doutor", "doutora", "doutores", "cirurgiao", "cirurgia", "dentista", "veterinario", "veterinaria",
                      "doctor", "doctors", "nurse", "nurses"}
_GENTE_F = {"medica", "medicas", "enfermeira", "enfermeiras", "doutora", "mulher", "mulheres", "moca", "mocas", "garota",
            "senhora", "cientista", "professora", "mergulhadora", "veterinaria"}
_GENTE_M = {"medico", "medicos", "enfermeiro", "enfermeiros", "doutor", "homem", "homens", "rapaz", "garoto", "senhor",
            "cirurgiao", "professor", "mergulhador", "veterinario", "dentista"}
_TIPO_DA_FALA = (("menina", "menina"), ("menino", "menino"), ("crianca", "menino"), ("filha", "menina"),
                 ("filho", "menino"), ("mae ", "mae"), ("pai ", "pai"), ("idos", "avo"), ("velhinh", "avo"),
                 ("mulher", "moca"), ("homem", "jovem"))
_PROPRIOS = {"terra", "sol", "lua"}


def _rotulo(icone: str, *textos: str, so: set | None = None) -> str:
    """A palavra que o texto usou para este desenho ("gás" para a nuvem, "lágrima" para a gota), como foi escrita.
    3.7: `so` = procurar só estas palavras (o médico, e não o "hospital", dentro do hospital)."""
    base = icone.replace("_", " ")                    # o próprio nome (e o plural) vem antes: "lágrimas", não "lacrimais"
    sins = sorted({sn for sn, c in _T_ICONES if c == icone} if so is None else set(so),
                  key=lambda x: (x not in (base, base + "s", base + "es"), -len(x.split()), -len(x)))
    for tx in textos:
        if not tx:
            continue
        ws = re.findall(r"[0-9A-Za-zÀ-ÿ-]+", tx.replace("*", ""))
        norm = [re.sub(r"[^a-z0-9-]+", "", _sa(w)) for w in ws]
        for sn in sins:
            partes = sn.split()
            n = len(partes)
            for i in range(len(norm) - n + 1):
                if norm[i:i + n] == partes:
                    pal = " ".join(ws[i:i + n])
                    if pal.isupper() and len(pal) > 1:            # "PRESSÃO" -> "pressão"
                        pal = pal.lower()
                    if icone in _PROPRIOS:                        # a Terra, o Sol, a Lua
                        pal = pal[:1].upper() + pal[1:]
                    elif i == 0:                                  # 1ª palavra da frase: minúscula
                        pal = pal[:1].lower() + pal[1:]
                    return pal if len(pal) <= 16 else ""
    return ""


def rotular(cena: "Cena2D", *textos: str) -> None:
    for it in list(cena.itens) + list(cena.itens2):
        if not it.rotulo and it.icone not in _SEM_ROTULO:
            it.rotulo = _rotulo(it.icone, *textos)
            if it.icone == "hospital" and cena.cenario == "hospital" and _sa(it.rotulo) not in _GENTE_DO_HOSPITAL:
                it.rotulo = _rotulo(it.icone, *textos, so=_GENTE_DO_HOSPITAL)   # 3.7: lá dentro é a pessoa


# a fala liga duas coisas com um verbo de causa ("o gás SOBE até o olho", "a cebola SOLTA um gás"): uma seta
_CAUSA = re.compile(r"\b(vira|viram|virar|vai|vao|ir|sobe|sobem|subir|desce|descem|descer|chega|chegam|chegar|"
                    r"entra|entram|entrar|passa|passam|passar|leva|levam|levar|empurra|empurram|puxa|puxam|solta|"
                    r"soltam|soltar|libera|liberam|causa|causam|gera|geram|produz|produzem|forma|formam|transforma|"
                    r"transformam|manda|mandam|joga|jogam|corre|correm|escorre|escorrem|cai|caem|atinge|atingem|"
                    r"bate|batem|esquenta|esquentam|derrete|derretem|ate|para o|para a|pro|pra)\b")


# 3.7: o que acontece ENTRE as coisas, pelo verbo que a liga (a coisa anda até a outra, vira a outra, sai de dentro
# dela, bate nela, é engolida por ela ou é empurrada). "seta" = só a seta de antes (causa sem movimento).
_REL = (("vira", r"vira|viram|virou|transforma|transformam|transformou|se torna|se tornam|torna|tornam"),
        ("solta", r"solta|soltam|soltou|libera|liberam|liberou|produz|produzem|gera|geram|cria|criam|joga|jogam|"
                  r"manda|mandam|mandou|expele|expelem|espirra|espalha|espalham|emite|emitem|faz sair|bota|botam|"
                  r"poe|poem|deixa cair|derrama|derramam|pinga|pingam|deu|deram|entrega|entregam|entregou|oferece|"
                  r"oferecem|ofereceu"),
        ("bate", r"bate|batem|bateu|atinge|atingem|atingiu|acerta|acertam|choca|chocam|explode|explodem|destroi|"
                 r"destroem|quebra|quebram|racha|rachou|fura|furam|corta|cortam|morde|mordem|pica|picam"),
        ("come", r"come|comem|comeu|engole|engolem|absorve|absorvem|suga|sugam|puxa|puxam|captura|capturam|segura|"
                 r"seguram|prende|prendem|filtra|filtram|bebe|bebem|recebe|recebem|guarda|guardam|pega|pegam"),
        ("empurra", r"empurra|empurram|empurrou|afasta|afastam|expulsa|expulsam|chuta|chutam|lanca|lancam"),
        ("vai", r"vai|vao|foi|sobe|sobem|subiu|desce|descem|desceu|chega|chegam|chegou|entra|entram|entrou|"
                r"corre|correm|escorre|escorrem|cai|caem|caiu|passa|passam|viaja|viajam|voa|voam|voou|segue|seguem|"
                r"anda|andam|percorre|percorrem|atravessa|atravessam|invade|invadem|leva|levam|levou|volta|voltam|"
                r"gira em volta|orbita|ate o|ate a|ate os|ate as|para dentro|em direcao|rumo"),
        ("seta", r"causa|causam|faz com que|provoca|provocam|ajuda|ajudam|aquece|aquecem|esfria|esfriam|ilumina|"
                 r"iluminam|alimenta|alimentam|protege|protegem|avisa|avisam|liga|ligam|para o|para a|pro|pra"))
_RE_REL = [(tipo, re.compile(r"(?<![\w-])(" + pad + r")(?![\w-])")) for tipo, pad in _REL]   # 3.8.1: sem pegar
#                                                     "guarda" em "guarda-chuva"
ACOES_VIVAS = [True]                 # [elenco] acoes_entre_coisas (o motor liga/desliga antes de desenhar)
# 3.7: a cena como ANIMAÇÃO, e não desenhos flutuando: cada coisa entra do jeito dela (a pessoa e os bichos andando,
# o carro chegando, o avião voando, o peixe nadando, o sol descendo do céu, a árvore brotando do chão, o objeto
# caindo e quicando), fica no chão do lugar (com sombra) e se mexe do jeito dela quando está parada. As ideias
# (molécula, coração, vírus, ponto de interrogação...) continuam aparecendo no ar, como num esquema.
ANIMAR = [True]                      # [elenco] cenas_animadas
ENCAIXAR = [True]                    # 3.8: [elenco] encaixe_logico (o fogo embaixo da panela, a lanterna na mão...)
TRANSICAO_SUAVE = [True]             # 3.8: [elenco] transicao_suave (a montagem continua de uma fala para a outra)
DESLIZE = 0.7                        # 3.8: quanto tempo o que continua leva para chegar ao lugar novo
SAIDA = 0.6                          # 3.8: quanto tempo o que sai leva para ir embora
CHAO_DO_CENARIO = {"cidade": 0.66, "natureza": 0.70, "ceu": 0.74, "gelo": 0.68, "calor": 0.70, "noite": 0.74,
                   "cozinha": 0.69, "quarto": 0.76, "laboratorio": 0.69, "fundo_mar": 0.78, "caverna": 0.79,
                   "tempestade": 0.79, "hospital": 0.76, "estrada": 0.74, "vulcao": 0.73, "montanha": 0.79,
                   "industria": 0.72, "pre_historia": 0.76, "cidade_futuro": 0.68}
# 3.9: o que o fundo do lugar já desenha não vira outro desenho na frente dele (o prédio e a janela na cidade, que
# ficavam em cima da multidão); se a fala diz que isso treme, quem treme é o próprio fundo
FUNDO_JA_TEM = {"cidade": {"predio", "janela", "poste"}, "cidade_futuro": {"predio", "janela"},
                "estrada": {"poste"}}
SAIDA_TROCA = 0.42                   # 3.9: na troca de montagem, o que sai vai embora antes do que entra aparecer
ENTRA_DEPOIS = 0.32


def _sem_os_do_fundo(cena: "Cena2D") -> tuple["Cena2D", bool]:
    """3.9: a cena sem os desenhos que o fundo já mostra (com as setas e as relações renumeradas) e se o fundo
    treme. Só tira quando sobra pelo menos outro desenho."""
    tirar = FUNDO_JA_TEM.get(cena.cenario, set())
    if not tirar or not any(it.icone in tirar for it in cena.itens + cena.itens2):
        return cena, False
    fica = [i for i, it in enumerate(cena.itens) if it.icone not in tirar]
    if not fica:
        return cena, False
    treme = any(it.icone in tirar and it.acao == "tremer" for it in cena.itens + cena.itens2)
    novo_i = {velho: k for k, velho in enumerate(fica)}
    c2 = Cena2D(cena.cenario, [cena.itens[i] for i in fica], cena.texto,
                [(novo_i[a], novo_i[b]) for a, b in cena.setas if a in novo_i and b in novo_i],
                [it for it in cena.itens2 if it.icone not in tirar],
                [(novo_i[a], novo_i[b], t_, v) for a, b, t_, v in cena.relacoes if a in novo_i and b in novo_i])
    return c2, treme


# 3.8: lugares em que o "chão" é um balcão (as coisas ficam em cima dele; gente e bicho ficam ATRÁS dele, com as pernas
# escondidas pela frente do balcão, e não em pé em cima)
BALCAO = {"cozinha", "laboratorio"}
_ANDAM = {"pessoa", "multidao", "cachorro", "gato", "vaca", "galinha", "porco", "cavalo", "leao", "macaco", "elefante",
          "coelho", "rato", "urso", "pinguim", "dinossauro", "robo", "formiga", "aranha", "tartaruga", "cobra",
          "caranguejo", "fantasma"}
_RODAM = {"carro", "caminhao", "onibus", "moto", "bicicleta", "trem"}
_VOAM = {"aviao", "passaro", "helicoptero", "ovni", "borboleta", "abelha", "mosquito", "satelite", "balao"}
_NADAM = {"peixe", "polvo", "tubarao", "baleia", "submarino"}
_DO_CEU = {"sol", "lua", "nuvem", "estrela", "raio", "chuva", "neve", "meteoro", "arcoiris"}
_BROTAM = {"arvore", "flor", "casa", "predio", "montanha", "vulcao", "fabrica", "castelo", "hospital", "piramide",
           "palmeira", "cacto", "cogumelo", "ponte", "escada", "porta"}
_IDEIAS = {"molecula", "atomo", "dna", "celula", "virus", "bacteria", "neuronio", "interrogacao", "exclamacao", "alerta",
           "check", "xis", "lampada", "som", "sinal", "velocidade", "pressao", "alegria", "tristeza", "raiva", "medo",
           "sono", "dor", "nota", "explosao", "fogo", "onda", "coracao", "cerebro", "pulmao", "estomago", "figado", "rim",
           "musculo", "osso", "sangue", "terremoto", "tornado", "furacao", "suor", "lagrima", "gota", "ima", "grafico",
           "olho", "nariz", "orelha", "boca", "lingua", "mao", "dente", "cabelo", "engrenagem", "galaxia",
           "buraco_negro", "planeta", "terra", "calendario", "dinheiro", "moeda", "estrela"}
PESSOAS_VIVAS = [True]               # [elenco] pessoas_desenhadas: "pessoa" vira um personagem fazendo a ação


# 3.8: o ENCAIXE (onde uma coisa fica em relação à outra, para a montagem fazer sentido): o fogo embaixo da panela,
# o medidor de pressão e o vapor em cima dela, o ovo dentro, a lanterna na mão da pessoa, a ideia em cima da cabeça.
# Vem da fala ("em cima de", "embaixo de", "dentro de", "ao lado de") e, sem ela, do jeito de sempre das coisas.
_RE_ENCAIXE = (("em_cima", re.compile(r"\b(em cima d[aeo]s?|sobre [ao]s?|no topo d[aeo]s?|por cima d[aeo]s?|"
                                     r"na tampa d[aeo]s?)\s*$")),
               ("embaixo", re.compile(r"\b(embaixo d[aeo]s?|debaixo d[aeo]s?|sob [ao]s?|por baixo d[aeo]s?|"
                                     r"abaixo d[aeo]s?)\s*$")),
               ("dentro", re.compile(r"\b(dentro d[aeo]s?|no fundo d[aeo]s?|cheia de|cheio de)\s*$")),
               ("lado", re.compile(r"\b(ao lado d[aeo]s?|do lado d[aeo]s?|perto d[aeo]s?|junto d[aeo]s?|"
                                  r"encostad[oa]s? n[ao]s?)\s*$")))
CALOR = {"fogo", "vela"}
RECIPIENTES = {"panela", "tigela", "cafe", "garrafa", "tubo_ensaio", "prato", "caixa"}
MEDIDORES = {"termometro", "pressao"}
VAPORES = {"nuvem", "molecula"}
COMIDAS = {"ovo", "cebola", "tomate", "cenoura", "carne", "gelo", "gota", "sal", "pipoca", "leite", "queijo", "pao",
           "maca", "banana", "limao", "laranja", "uva", "chocolate", "mel", "oleo", "pimenta"}
DE_SEGURAR = {"lanterna", "celular", "carta", "livro", "chave", "flor", "sorvete", "presente", "guarda_chuva", "cafe",
              "pizza", "maca", "banana", "bola", "mochila", "sacola", "dinheiro", "moeda", "remedio", "escova", "lupa",
              "camera", "microfone", "violao", "vela", "trofeu", "medalha", "faca", "martelo", "garrafa", "pao",
              "chocolate", "megafone", "mapa_papel", "balao", "hamburguer", "papeis", "sino", "bandeira", "laranja",
              "limao", "termometro", "tubo_ensaio", "ima", "pilha", "oculos", "sorvete", "lampada"}
NA_CABECA = {"interrogacao", "exclamacao", "alegria", "tristeza", "raiva", "medo", "sono", "dor"}
ORGAOS = {"estomago", "coracao", "cerebro", "pulmao", "figado", "rim", "intestino", "dente", "osso", "olho", "orelha",
          "nariz", "boca", "pele", "musculo", "garganta", "bexiga"}                     # 3.9.1: onde a dor fica


def encaixes_da_cena(cena: "Cena2D", *textos: str) -> dict[int, tuple[int, str]]:
    """3.8: {coisa: (onde ela encaixa, como)} entre os desenhos da 1ª composição: em_cima, embaixo, dentro, lado,
    na_mao (a pessoa segura) e cabeca (em cima da cabeça da pessoa)."""
    its = cena.itens
    out: dict[int, tuple[int, str]] = {}
    idx = {}
    for i, it in enumerate(its):
        idx.setdefault(it.icone, i)
    gente = [i for i, it in enumerate(its) if it.icone == "pessoa" and it.qtd <= 1]
    # 1) o que a fala diz ("o fogo embaixo da panela")
    for tx in textos:
        for frase in re.split(r"[.!?;\n]+", tx or ""):
            t = " " + re.sub(r"[^a-z0-9\- ]+", " ", _sa(frase)) + " "
            achados = []
            vistos = set()
            for pz, ic in _achar(frase, _T_ICONES):
                if ic in idx and ic not in vistos:
                    vistos.add(ic)
                    achados.append((pz, ic))
            for (pa, a), (pb, b) in zip(achados, achados[1:]):
                meio = t[pa:pb]
                ia, ib = idx[a], idx[b]
                if ia in out or pb - pa > 70:
                    continue
                for tipo, rx in _RE_ENCAIXE:
                    m = rx.search(meio)
                    if m:
                        if tipo == "em_cima" and its[ia].icone in RECIPIENTES and its[ib].icone in CALOR:
                            out[ib] = (ia, "embaixo")          # "a panela em cima do fogo" = o fogo embaixo dela
                        else:
                            out[ia] = (ib, tipo)
                        break
    # 2) o jeito de sempre das coisas
    orgao = next((j for j, o in enumerate(its) if o.icone in ORGAOS and o.qtd == 1), None)
    for i, it in enumerate(its):
        if i in out or it.qtd > 1:
            continue
        a = it.icone
        rec = next((j for j, o in enumerate(its) if o.icone in RECIPIENTES and j != i and j not in out), None)
        if a in CALOR and rec is not None:
            out[i] = (rec, "embaixo")
        elif a in MEDIDORES and rec is not None:
            out[i] = (rec, "em_cima")
        elif a in VAPORES and rec is not None:
            out[i] = (rec, "em_cima")
        elif a in COMIDAS and rec is not None and its[rec].icone in ("panela", "tigela", "cafe", "prato"):
            out[i] = (rec, "em_cima" if its[rec].icone == "prato" else "dentro")
        elif a in DE_SEGURAR and len(gente) >= 1 and a not in RECIPIENTES | CALOR:
            dono = next((g for g in gente if not any(v == (g, "na_mao") for v in out.values())), None)
            if dono is not None:
                out[i] = (dono, "na_mao")
        elif a == "dor" and orgao is not None and orgao != i:     # 3.9.1: a dor é do órgão (o estômago dói)
            out[i] = (orgao, "em_cima")
        elif a in NA_CABECA and gente:
            out[i] = (gente[0], "cabeca")
    # sem ciclos (a em b e b em a) e sem encaixe em quem já está encaixado em outro de um jeito que se move
    for a, (b, _tp) in list(out.items()):
        if b in out and out[b][0] == a:
            out.pop(a, None)
    return out


def _suave(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def relacoes_do_texto(cena: "Cena2D", texto: str, maximo: int = 3) -> list[tuple[int, int, str, str]]:
    """3.7: [(a, b, tipo, verbo)] entre os desenhos da 1ª composição, frase por frase: "a cebola SOLTA um gás que
    SOBE até o olho" -> (cebola, gás, solta), (gás, olho, vai)."""
    if len(cena.itens) < 2 or not texto:
        return []
    idx = {it.icone: i for i, it in enumerate(cena.itens)}
    out: list[tuple[int, int, str, str]] = []
    movidos: set[int] = set()
    for frase in re.split(r"[.!?;\n]+", texto):
        t = " " + re.sub(r"([?!])", r" \1 ", re.sub(r"[^a-z0-9?!\- ]+", " ", _sa(frase))) + " "
        onde: dict[str, int] = {}
        for pos, ic in _achar(frase, _T_ICONES):
            onde.setdefault("pessoa" if ic == "multidao" else ic, pos)
        ordem = sorted((pz, ic) for ic, pz in onde.items() if ic in idx and ic not in _SEM_ROTULO)
        for (pa, a), (pb, b) in zip(ordem, ordem[1:]):
            meio = t[pa:pb]
            if pb - pa > 80:
                continue
            if " e " in meio:          # 3.7: "o polvo solta tinta E o peixe foge": a 2ª coisa já é outra frase
                meio = " " + meio.rsplit(" e ", 1)[1]
            achado = None
            for tipo, rx in _RE_REL:
                m = rx.search(meio)
                if m and (achado is None or m.start() < achado[2]):
                    achado = (tipo, m.group(1), m.start())
            if achado is None:
                continue
            tipo, verbo, _p = achado
            if tipo == "solta" and re.search(r"\b" + re.escape(verbo) + r"\s+(?:em|na|no|nas|nos|sobre|dentro)\b", meio):
                tipo = "vai"           # 3.7: "a gota PINGA NA pedra": a gota vai até a pedra (não sai de dentro dela)
            ia, ib = idx[a], idx[b]
            mover = {"vai": ia, "vira": ia, "solta": ib, "bate": ia, "come": ib, "empurra": ib}.get(tipo)
            some = {"vira": ia, "come": ib}                     # depois de virar/ser engolida, a coisa não anda mais
            if mover is not None and (mover in movidos or any(some.get(t2) == mover for _x, _y, t2, _v in out)):
                tipo = "seta"
            if mover is not None and tipo != "seta" and tipo in ("vira", "come"):
                movidos.add(mover)
            if not any((x, y) == (ia, ib) for x, y, _t, _v in out):
                out.append((ia, ib, tipo, verbo))
            if len(out) >= maximo:
                return out
    return out


def setas_da_fala(cena: "Cena2D", fala: str, maximo: int = 2) -> None:
    """3.7: as ligações da fala viram ações (a coisa vai até a outra, vira a outra...); a "seta" fica para a causa
    sem movimento (e para tudo, se as ações estiverem desligadas)."""
    if cena.setas or cena.relacoes or len(cena.itens) < 2 or not fala:
        return
    for a, b, tipo, verbo in relacoes_do_texto(cena, fala):
        if tipo == "seta" or not ACOES_VIVAS[0]:
            if len(cena.setas) < maximo:
                cena.setas.append((a, b))
        else:
            cena.relacoes.append((a, b, tipo, verbo))


def completar(cena: Cena2D, fala: str, maximo: int = MAX_ITENS) -> Cena2D:
    """3.2: põe na cena as coisas que a fala cita e que a "cena:" esqueceu (até `maximo` desenhos), cada uma com
    o que ela faz na frase. Assim o desenho mostra tudo o que está sendo dito."""
    if len(cena.itens) + len(cena.itens2) >= maximo * 2:
        return cena
    auto = Cena2D()
    # "para" só é o verbo parar em "para de..." (não em "para chegar", que é o "para" de sempre)
    fala_v = re.sub(r"(?i)\bpara\b(?!\s+(?:de|do|da|tudo)\b|\s*[.,!?;]|\s*$)", "pra", fala or "")
    ics = _achar(fala, _T_ICONES)
    acs = _achar(fala_v, _T_ACOES)
    s_fala = " " + _sa(fala) + " "
    ja = {i.icone for i in cena.itens} | {i.icone for i in cena.itens2}
    cen_atual = cena.cenario
    for pos, ic in ics:
        nome = "pessoa" if ic == "multidao" else ic
        if nome in ja or ic in ("interrogacao", "exclamacao", "check", "xis"):
            continue
        if nome == "lampada" and " lampada" not in s_fala and " ideia" not in s_fala:
            continue                                       # "a luz do Sol" não é uma lâmpada
        if CENARIO_DO_ICONE.get(nome) == cen_atual and nome in ("onda",) and cen_atual == "mar":
            continue                                       # o mar já tem onda
        perto = sorted((abs(p - pos), a) for p, a in acs if abs(p - pos) < 40)
        acao = perto[0][1] if perto else "entrar"
        qtd = 1
        if acao == "multiplicar" or ic == "multidao":
            qtd = 9 if acao == "multiplicar" else 5
            acao = "entrar"
        auto.itens.append(Item(nome, acao, qtd))
        ja.add(nome)
        if len(cena.itens) + len(cena.itens2) + len(auto.itens) >= maximo * 2:
            break
    junto = cena.itens + auto.itens                           # 3.3: mais de 4 coisas: a cena troca de composição
    cena.itens, cena.itens2 = junto[:maximo], (cena.itens2 + junto[maximo:])[:maximo]
    rotular(cena, fala)                                       # 3.6: os nomes e as setas de causa e efeito
    setas_da_fala(cena, fala)
    return cena


def da_fala(fala: str, expr: str = "") -> Cena2D:
    """Monta a cena sozinha pela narração: as coisas citadas viram ícones; o verbo perto delas vira o movimento."""
    cena = Cena2D()
    ics = _achar(fala, _T_ICONES)
    acs = _achar(fala, _T_ACOES)
    cen = _achar(fala, _T_CENARIOS)
    vistos: list[str] = []
    for pos, ic in ics:
        if ic in vistos or ic in ("interrogacao", "exclamacao", "check", "xis"):
            continue
        vistos.append(ic)
        perto = sorted((abs(p - pos), a) for p, a in acs if abs(p - pos) < 40)
        acao = perto[0][1] if perto else "entrar"
        qtd = 1
        if acao == "multiplicar" or ic == "multidao":
            qtd = 9 if acao == "multiplicar" else 5
            acao = "entrar"
        cena.itens.append(Item("pessoa" if ic == "multidao" else ic, acao, qtd))
        if len(cena.itens) == 2:
            break
    if cen:
        cena.cenario = cen[0][1]
    if not cena.itens:                       # nada citado: um sinal que combina com a reação
        sinal = {"surpreso": "exclamacao", "assustado": "alerta", "pensativo": "interrogacao", "confuso": "interrogacao",
                 "feliz": "estrela", "rindo": "estrela", "triste": "nuvem", "bravo": "explosao"}.get(expr, "lampada")
        cena.itens = [Item(sinal, "pulsar")]
    rotular(cena, fala)                                       # 3.6: o nome embaixo de cada desenho
    return cena


# ====================================================================== desenho (helpers, em 2x)
def _el(d: ImageDraw.ImageDraw, cx: float, cy: float, rx: float, ry: float, fill: Any, b: float = 0) -> None:
    if b:
        d.ellipse([(cx - rx - b) * K, (cy - ry - b) * K, (cx + rx + b) * K, (cy + ry + b) * K], fill=TINTA)
    d.ellipse([(cx - rx) * K, (cy - ry) * K, (cx + rx) * K, (cy + ry) * K], fill=fill)


def _rr(d: ImageDraw.ImageDraw, x0: float, y0: float, x1: float, y1: float, r: float, fill: Any, b: float = 0) -> None:
    if b:
        d.rounded_rectangle([(x0 - b) * K, (y0 - b) * K, (x1 + b) * K, (y1 + b) * K], radius=(r + b) * K, fill=TINTA)
    d.rounded_rectangle([x0 * K, y0 * K, x1 * K, y1 * K], radius=max(0, r) * K, fill=fill)


def _pol(d: ImageDraw.ImageDraw, pts: Sequence[tuple[float, float]], fill: Any, b: float = 0) -> None:
    p2 = [(x * K, y * K) for x, y in pts]
    d.polygon(p2, fill=fill)
    if b:
        d.line(p2 + [p2[0]], fill=TINTA, width=int(b * K * 1.6), joint="curve")
        for x, y in p2:
            r = b * K * 0.8
            d.ellipse([x - r, y - r, x + r, y + r], fill=TINTA)
        d.polygon(p2, fill=fill)


def _ln(d: ImageDraw.ImageDraw, pts: Sequence[tuple[float, float]], w: float, cor: Any) -> None:
    p2 = [(x * K, y * K) for x, y in pts]
    d.line(p2, fill=cor, width=int(w * K), joint="curve")
    r = w * K / 2
    for x, y in (p2[0], p2[-1]):
        d.ellipse([x - r, y - r, x + r, y + r], fill=cor)


def _traco(d: ImageDraw.ImageDraw, pts: Sequence[tuple[float, float]], w: float, cor: Any) -> None:
    """Linha com contorno (ex.: galho, cabo, perna)."""
    _ln(d, pts, w + 9, TINTA)
    _ln(d, pts, w, cor)


_SOBRE: list[ImageDraw.ImageDraw | None] = [None]     # camada dos brilhos (misturada por cima no fim)


def _luz(d: ImageDraw.ImageDraw, cx: float, cy: float, rx: float, ry: float, a: int = 150) -> None:
    alvo = _SOBRE[0] or d
    alvo.ellipse([(cx - rx) * K, (cy - ry) * K, (cx + rx) * K, (cy + ry) * K], fill=(255, 255, 255, a))


def _estrela_pts(cx: float, cy: float, r1: float, r2: float, n: int = 5, giro: float = -math.pi / 2):
    return [(cx + (r1 if i % 2 == 0 else r2) * math.cos(giro + math.pi * i / n),
             cy + (r1 if i % 2 == 0 else r2) * math.sin(giro + math.pi * i / n)) for i in range(2 * n)]


def _circulo_pts(cx: float, cy: float, rx: float, ry: float, n: int = 40, a0: float = 0, a1: float = 2 * math.pi):
    return [(cx + rx * math.cos(a0 + (a1 - a0) * i / n), cy + ry * math.sin(a0 + (a1 - a0) * i / n)) for i in range(n + 1)]


# Cada ícone é desenhado numa tela de 200x200 (coordenadas lógicas; o desenho real é K vezes maior).
# `f` (0..1) é a fase da animação interna (o fogo tremula, o relógio anda, a Terra gira...).
def _terra(d, f):
    _el(d, 100, 100, 78, 78, (64, 156, 255), 7)
    # continentes que andam (a Terra girando): manchas presas a uma faixa que desliza
    rnd = random.Random(3)
    blobs = [(rnd.uniform(0, 1), rnd.uniform(40, 160), rnd.uniform(14, 30)) for _ in range(9)]
    for u, y, r in blobs:
        x = 22 + ((u + f) % 1.0) * 156 * 1.4 - 20
        dy = y - 100
        larg = math.sqrt(max(0.0, 78 ** 2 - dy ** 2))
        if abs(x - 100) < larg - 6:
            esc = math.sqrt(max(0.05, 1 - ((x - 100) / max(1, larg)) ** 2))
            _el(d, x, y, r * esc, r * 0.8, (88, 196, 96))
    _luz(d, 72, 66, 20, 13, 120)
    if _SOBRE[0] is not None:                 # o lado da noite, um pouco mais escuro
        _SOBRE[0].chord([22 * K, 22 * K, 178 * K, 178 * K], -60, 60, fill=(10, 10, 60, 70))


def _lua(d, f):
    _el(d, 100, 100, 74, 74, (226, 226, 214), 7)
    for x, y, r in ((70, 76, 16), (124, 66, 11), (118, 120, 20), (74, 130, 10), (148, 104, 8)):
        _el(d, x, y, r, r, (196, 196, 184))
        _el(d, x - 2, y - 2, r * 0.7, r * 0.7, (206, 206, 194))
    _luz(d, 70, 60, 16, 10, 110)


def _sol(d, f):
    for i in range(12):
        a = 2 * math.pi * i / 12 + f * 2 * math.pi / 12
        r1, r2 = 70, 94 + (6 if i % 2 else 0)
        pts = [(100 + r1 * math.cos(a - 0.13), 100 + r1 * math.sin(a - 0.13)), (100 + r2 * math.cos(a), 100 + r2 * math.sin(a)),
               (100 + r1 * math.cos(a + 0.13), 100 + r1 * math.sin(a + 0.13))]
        _pol(d, pts, (255, 176, 46), 4)
    _el(d, 100, 100, 62, 62, (255, 214, 64), 7)
    _luz(d, 80, 76, 18, 12, 130)


def _estrela(d, f):
    _pol(d, _estrela_pts(100, 106, 84, 38), (255, 216, 64), 7)
    _luz(d, 82, 86, 12, 8, 140)


def _planeta(d, f):
    d.ellipse([10 * K, 78 * K, 190 * K, 122 * K], outline=TINTA, width=11 * K)
    d.ellipse([10 * K, 78 * K, 190 * K, 122 * K], outline=(250, 190, 120), width=6 * K)
    _el(d, 100, 100, 56, 56, (236, 150, 88), 7)
    _rr(d, 50, 86, 150, 96, 5, (214, 118, 70))
    _rr(d, 56, 108, 146, 116, 4, (214, 118, 70))
    # o anel passa na frente da metade de baixo
    d.arc([10 * K, 78 * K, 190 * K, 122 * K], 10, 170, fill=TINTA, width=11 * K)
    d.arc([10 * K, 78 * K, 190 * K, 122 * K], 10, 170, fill=(250, 190, 120), width=6 * K)
    _luz(d, 80, 72, 14, 9, 120)


def _foguete(d, f):
    chama = 1 + 0.25 * math.sin(f * 2 * math.pi * 3)
    _pol(d, [(84, 150), (116, 150), (100, 150 + 40 * chama)], (255, 150, 40), 5)
    _pol(d, [(92, 150), (108, 150), (100, 150 + 24 * chama)], (255, 230, 120))
    _pol(d, [(70, 120), (52, 156), (80, 148)], (230, 60, 70), 6)
    _pol(d, [(130, 120), (148, 156), (120, 148)], (230, 60, 70), 6)
    _pol(d, [(100, 16), (130, 60), (130, 150), (70, 150), (70, 60)], (240, 240, 248), 7)
    _el(d, 100, 84, 17, 17, (90, 200, 255), 6)
    _luz(d, 94, 78, 6, 4, 170)
    _pol(d, [(100, 16), (122, 48), (78, 48)], (230, 60, 70))


def _meteoro(d, f):
    for i, (dx, dy, w) in enumerate(((-60, -46, 22), (-44, -66, 14), (-72, -22, 12))):
        _ln(d, [(110, 110), (110 + dx * 1.2, 110 + dy * 1.2)], w, (255, 170, 60, 200))
    _el(d, 118, 116, 46, 42, (150, 120, 106), 7)
    for x, y, r in ((104, 104, 9), (132, 126, 7), (124, 100, 5)):
        _el(d, x, y, r, r, (122, 96, 86))
    _luz(d, 104, 94, 10, 6, 100)


def _ovni(d, f):
    luz = 90 + int(40 * math.sin(f * 2 * math.pi * 2))
    d.polygon([(80 * K, 128 * K), (120 * K, 128 * K), (150 * K, 196 * K), (50 * K, 196 * K)], fill=(190, 255, 170, luz))
    _el(d, 100, 88, 36, 30, (150, 230, 255), 6)
    _luz(d, 90, 78, 9, 6, 170)
    _el(d, 100, 112, 84, 24, (176, 182, 200), 7)
    for i in range(5):
        x = 44 + i * 28
        acesa = (int(f * 10) + i) % 2 == 0
        _el(d, x, 114, 6, 6, (255, 230, 90) if acesa else (120, 110, 70))



def _nuvem(d, f):
    for cx, cy, r in ((60, 120, 34), (100, 98, 46), (142, 118, 36), (100, 132, 34)):
        _el(d, cx, cy, r, r, TINTA)
    for cx, cy, r in ((60, 120, 28), (100, 98, 40), (142, 118, 30), (100, 132, 28)):
        _el(d, cx, cy, r, r, (246, 248, 255))
    _rr(d, 40, 116, 160, 150, 16, (246, 248, 255))
    _luz(d, 88, 80, 14, 8, 160)


def _chuva(d, f):
    for i, x in enumerate((64, 100, 136)):
        y = 140 + ((f * 3 + i * 0.33) % 1.0) * 44
        _pol(d, [(x, y - 14), (x - 8, y + 4), (x + 8, y + 4)], (90, 170, 255), 3)
        _el(d, x, y + 4, 8, 8, (90, 170, 255))
    for cx, cy, r in ((60, 92, 30), (100, 72, 40), (142, 90, 32)):
        _el(d, cx, cy, r + 6, r + 6, TINTA)
    for cx, cy, r in ((60, 92, 30), (100, 72, 40), (142, 90, 32)):
        _el(d, cx, cy, r, r, (200, 210, 228))
    _rr(d, 36, 88, 164, 120, 14, (200, 210, 228))


def _raio(d, f):
    _pol(d, [(118, 10), (52, 108), (96, 108), (72, 190), (150, 82), (104, 82), (134, 10)], (255, 220, 60), 7)
    _luz(d, 110, 40, 8, 14, 120)


def _neve(d, f):
    for i in range(6):
        a = math.pi / 3 * i + f * math.pi / 3
        x1, y1 = 100 + 80 * math.cos(a), 100 + 80 * math.sin(a)
        _traco(d, [(100, 100), (x1, y1)], 10, (220, 240, 255))
        for s in (0.55,):
            bx, by = 100 + 80 * s * math.cos(a), 100 + 80 * s * math.sin(a)
            for da in (-0.7, 0.7):
                _traco(d, [(bx, by), (bx + 24 * math.cos(a + da), by + 24 * math.sin(a + da))], 7, (220, 240, 255))
    _el(d, 100, 100, 14, 14, (220, 240, 255), 5)


def _gota(d, f):
    pts = _circulo_pts(100, 122, 54, 54, 30, math.radians(-30), math.radians(210))
    _pol(d, [(100, 16)] + pts, (80, 168, 255), 7)
    _luz(d, 80, 112, 10, 18, 150)


def _onda(d, f):
    pts: list[tuple[float, float]] = [(10, 190)]
    for i in range(41):
        x = 10 + i * 4.5
        y = 120 - 70 * math.exp(-((x - 110) / 52) ** 2) + 6 * math.sin(i * 0.6 + f * 2 * math.pi)
        pts.append((x, y))
    pts += [(190, 190)]
    _pol(d, pts, (44, 130, 230), 7)
    pts2 = [(x, y + 26) for x, y in pts[1:-1]]
    _ln(d, pts2, 6, (120, 190, 255))
    for x, y in pts[16:30:4]:
        _el(d, x, y + 4, 8, 6, (230, 246, 255))


def _arvore(d, f):
    bal = 4 * math.sin(f * 2 * math.pi)
    _rr(d, 88, 120, 112, 190, 6, (140, 90, 50), 6)
    for cx, cy, r in ((100 + bal, 70, 50), (64 + bal, 104, 38), (136 + bal, 104, 38)):
        _el(d, cx, cy, r + 7, r + 7, TINTA)
    for cx, cy, r in ((100 + bal, 70, 50), (64 + bal, 104, 38), (136 + bal, 104, 38)):
        _el(d, cx, cy, r, r, (72, 176, 84))
    _luz(d, 84 + bal, 52, 14, 9, 110)


def _flor(d, f):
    _traco(d, [(100, 110), (100, 190)], 8, (70, 170, 80))
    _el(d, 124, 160, 18, 9, (90, 190, 90), 5)
    for i in range(6):
        a = 2 * math.pi * i / 6 + f * 0.5
        _el(d, 100 + 34 * math.cos(a), 78 + 34 * math.sin(a), 24, 24, (255, 120, 170), 6)
    _el(d, 100, 78, 22, 22, (255, 210, 70), 6)


def _montanha(d, f):
    _pol(d, [(4, 180), (70, 60), (120, 130), (140, 104), (196, 180)], (120, 130, 160), 7)
    _pol(d, [(70, 60), (88, 92), (76, 86), (64, 98), (54, 86)], (250, 250, 255))
    _pol(d, [(140, 104), (152, 124), (140, 118), (130, 126)], (250, 250, 255))


def _vulcao(d, f):
    for i in range(3):
        y = 40 - ((f + i / 3) % 1.0) * 30
        _el(d, 86 + i * 14, y, 12 + i * 3, 12 + i * 3, (130, 120, 130, 160))
    _pol(d, [(10, 186), (76, 70), (124, 70), (190, 186)], (140, 96, 80), 7)
    _pol(d, [(76, 70), (124, 70), (114, 100), (104, 84), (92, 108), (84, 86)], (255, 110, 40))
    _el(d, 100, 70, 24, 8, (255, 160, 60), 4)


def _fogo(d, f):
    w = math.sin(f * 2 * math.pi * 2)
    _pol(d, [(100, 14 + 6 * w), (150, 92), (156, 136), (132, 178), (68, 178), (44, 136), (52, 96), (74, 116), (78, 70)],
         (255, 104, 40), 7)
    _pol(d, [(102, 64 - 4 * w), (134, 120), (124, 168), (78, 168), (68, 130), (86, 110)], (255, 186, 60))
    _pol(d, [(100, 112 + 3 * w), (116, 144), (108, 166), (90, 166), (86, 146)], (255, 240, 170))


def _gelo(d, f):
    _pol(d, [(40, 70), (120, 40), (170, 70), (170, 160), (90, 186), (40, 156)], (170, 226, 255), 7)
    _pol(d, [(40, 70), (120, 40), (170, 70), (90, 98)], (214, 244, 255))
    _ln(d, [(90, 98), (90, 186)], 5, (130, 196, 240))
    _luz(d, 76, 70, 12, 6, 170)


def _pessoa(d, f, cor=(255, 140, 90)):
    _el(d, 100, 52, 30, 30, (255, 214, 176), 7)
    _el(d, 90, 50, 4, 5, TINTA)
    _el(d, 110, 50, 4, 5, TINTA)
    d.arc([88 * K, 50 * K, 112 * K, 68 * K], 20, 160, fill=TINTA, width=4 * K)
    _rr(d, 64, 88, 136, 160, 26, cor, 7)
    bal = 10 * math.sin(f * 2 * math.pi)
    _traco(d, [(68, 100), (44, 128 + bal)], 12, cor)
    _traco(d, [(132, 100), (156, 128 - bal)], 12, cor)
    _traco(d, [(84, 160), (82, 192)], 12, (70, 80, 120))
    _traco(d, [(116, 160), (118, 192)], 12, (70, 80, 120))


def _peixe(d, f):
    cauda = 8 * math.sin(f * 2 * math.pi * 2)
    _pol(d, [(150, 100), (190, 70 + cauda), (186, 134 + cauda)], (255, 150, 60), 6)
    _el(d, 96, 100, 66, 46, (255, 170, 70), 7)
    _pol(d, [(84, 58), (120, 40), (126, 62)], (255, 150, 60), 5)
    _el(d, 62, 92, 10, 10, (255, 255, 255), 4)
    _el(d, 64, 93, 4, 5, TINTA)
    d.arc([96 * K, 66 * K, 130 * K, 134 * K], -60, 60, fill=TINTA, width=5 * K)
    _luz(d, 84, 74, 16, 7, 110)


def _passaro(d, f):
    asa = math.sin(f * 2 * math.pi * 2)
    _pol(d, [(56, 112), (16, 92), (24, 132)], (60, 140, 220), 5)
    _el(d, 100, 112, 54, 40, (90, 170, 240), 7)
    _el(d, 146, 84, 30, 30, (90, 170, 240), 7)
    _pol(d, [(170, 78), (196, 88), (170, 98)], (255, 190, 50), 5)
    _el(d, 154, 78, 5, 6, TINTA)
    _luz(d, 136, 72, 8, 5, 140)
    # asa: uma "folha" que bate para cima e para baixo
    ang = -0.9 * asa
    pts = []
    for k in range(21):
        u = k / 20
        larg = 22 * math.sin(math.pi * u)
        px, py = 60 * u, larg
        pts.append((px, py))
    pts += [(60 * (1 - k / 20), -22 * math.sin(math.pi * (1 - k / 20)) * 0.35) for k in range(21)]
    rot = [(84 + x * math.cos(ang) - y * math.sin(ang) * 1.0, 104 - x * math.sin(ang) - y * math.cos(ang)) for x, y in pts]
    _pol(d, rot, (60, 140, 220), 6)


def _dinossauro(d, f):
    passo = 6 * math.sin(f * 2 * math.pi * 2)
    _pol(d, [(20, 150), (60, 110), (80, 140)], (110, 200, 90), 6)
    _rr(d, 60, 96, 150, 160, 30, (110, 200, 90), 7)
    _rr(d, 120, 40, 186, 92, 22, (110, 200, 90), 7)
    _rr(d, 120, 76, 150, 112, 10, (110, 200, 90))
    _el(d, 162, 60, 6, 7, TINTA)
    _ln(d, [(150, 80), (180, 80)], 4, TINTA)
    for x, s in ((80, 1), (128, -1)):
        _rr(d, x, 150, x + 22, 186 + s * passo, 6, (90, 180, 76), 6)
    for i, x in enumerate((76, 98, 120)):
        _pol(d, [(x, 98), (x + 10, 78), (x + 20, 98)], (255, 150, 60), 4)


def _cachorro(d, f):
    rabo = 14 * math.sin(f * 2 * math.pi * 3)
    _traco(d, [(150, 120), (176, 92 + rabo)], 10, (210, 150, 90))
    _rr(d, 50, 100, 160, 156, 26, (210, 150, 90), 7)
    for x in (62, 92, 122, 146):
        _rr(d, x, 140, x + 18, 188, 7, (190, 130, 76), 5)
    _el(d, 62, 78, 42, 38, (210, 150, 90), 7)
    _el(d, 34, 66, 14, 26, (150, 96, 60), 5)
    _el(d, 92, 64, 14, 26, (150, 96, 60), 5)
    _el(d, 50, 72, 5, 6, TINTA)
    _el(d, 74, 72, 5, 6, TINTA)
    _el(d, 60, 94, 12, 9, TINTA)


def _casa(d, f):
    _rr(d, 40, 92, 160, 186, 6, (255, 220, 160), 7)
    _pol(d, [(22, 100), (100, 26), (178, 100)], (226, 80, 70), 7)
    _rr(d, 86, 132, 116, 186, 4, (160, 100, 60), 5)
    _rr(d, 54, 112, 76, 134, 3, (130, 210, 255), 4)
    _rr(d, 128, 112, 150, 134, 3, (130, 210, 255), 4)


def _predio(d, f):
    _rr(d, 46, 18, 154, 190, 6, (120, 140, 190), 7)
    for r in range(6):
        for c in range(3):
            aceso = (r * 3 + c + int(f * 6)) % 5 != 0
            _rr(d, 60 + c * 30, 32 + r * 26, 80 + c * 30, 48 + r * 26, 2, (255, 230, 120) if aceso else (70, 84, 130))


def _carro(d, f):
    roda = f * 2 * math.pi * 3
    _rr(d, 14, 96, 186, 150, 18, (232, 64, 70), 7)
    _pol(d, [(50, 98), (74, 58), (130, 58), (154, 98)], (232, 64, 70), 7)
    _pol(d, [(62, 96), (80, 68), (100, 68), (100, 96)], (150, 220, 255))
    _pol(d, [(108, 96), (108, 68), (126, 68), (142, 96)], (150, 220, 255))
    for x in (52, 148):
        _el(d, x, 152, 22, 22, (50, 50, 60), 6)
        _el(d, x, 152, 9, 9, (200, 200, 210))
        _ln(d, [(x, 152), (x + 14 * math.cos(roda), 152 + 14 * math.sin(roda))], 4, (120, 120, 130))
    _el(d, 176, 112, 8, 6, (255, 240, 150))


def _aviao(d, f):
    _pol(d, [(90, 96), (60, 40), (80, 36), (124, 96)], (200, 210, 230), 6)
    _pol(d, [(90, 110), (60, 164), (80, 168), (124, 110)], (200, 210, 230), 6)
    _rr(d, 14, 88, 186, 118, 15, (240, 244, 252), 7)
    _pol(d, [(20, 92), (14, 54), (40, 56), (52, 92)], (226, 70, 70), 6)
    for x in range(80, 170, 16):
        _el(d, x, 100, 4, 4, (90, 170, 240))
    _el(d, 176, 103, 9, 9, (90, 170, 240))


def _navio(d, f):
    bal = 4 * math.sin(f * 2 * math.pi)
    _pol(d, [(14, 110 + bal), (186, 110 + bal), (160, 160 + bal), (40, 160 + bal)], (220, 70, 70), 7)
    _rr(d, 56, 70 + bal, 144, 112 + bal, 6, (250, 250, 250), 6)
    _rr(d, 106, 36 + bal, 130, 74 + bal, 4, (60, 60, 70), 5)
    for x in (70, 92, 114):
        _el(d, x, 90 + bal, 6, 6, (90, 170, 240))


def _relogio(d, f):
    _el(d, 100, 104, 80, 80, (255, 255, 255), 8)
    _el(d, 100, 104, 70, 70, (255, 250, 236))
    for i in range(12):
        a = 2 * math.pi * i / 12
        _ln(d, [(100 + 58 * math.cos(a), 104 + 58 * math.sin(a)), (100 + 66 * math.cos(a), 104 + 66 * math.sin(a))], 4, TINTA)
    am = -math.pi / 2 + f * 2 * math.pi
    ah = -math.pi / 2 + f * 2 * math.pi / 12 + 1.2
    _ln(d, [(100, 104), (100 + 54 * math.cos(am), 104 + 54 * math.sin(am))], 7, TINTA)
    _ln(d, [(100, 104), (100 + 36 * math.cos(ah), 104 + 36 * math.sin(ah))], 9, (230, 70, 70))
    _el(d, 100, 104, 7, 7, TINTA)
    _rr(d, 88, 8, 112, 26, 5, (230, 70, 70), 5)


def _termometro(d, f):
    nivel = 0.35 + 0.55 * f
    _rr(d, 80, 14, 120, 150, 20, (255, 255, 255), 7)
    _el(d, 100, 160, 32, 32, (232, 60, 60), 7)
    topo = 140 - 116 * nivel
    _rr(d, 90, topo, 110, 160, 9, (232, 60, 60))
    for i in range(5):
        _ln(d, [(122, 40 + i * 22), (134, 40 + i * 22)], 4, TINTA)
    _luz(d, 92, 152, 7, 9, 150)


def _dinheiro(d, f):
    _rr(d, 12, 52, 188, 150, 12, (110, 200, 120), 7)
    _rr(d, 24, 64, 176, 138, 8, (150, 222, 150))
    _el(d, 100, 101, 30, 30, (110, 200, 120), 5)
    d.text((100 * K, 102 * K), "$", fill=TINTA, anchor="mm", font=_fonte_icone(46 * K))


def _moeda(d, f):
    larg = abs(math.cos(f * 2 * math.pi)) * 72 + 8
    _el(d, 100, 100, larg, 72, (255, 196, 40), 7)
    if larg > 30:
        _el(d, 100, 100, larg * 0.72, 52, (255, 220, 90))
        d.text((100 * K, 102 * K), "$", fill=(200, 140, 20), anchor="mm", font=_fonte_icone(int(52 * K * larg / 80) + 2))


def _coracao(d, f):
    pts = []
    for i in range(60):
        a = 2 * math.pi * i / 60
        x = 16 * math.sin(a) ** 3
        y = 13 * math.cos(a) - 5 * math.cos(2 * a) - 2 * math.cos(3 * a) - math.cos(4 * a)
        pts.append((100 + x * 5.2, 96 - y * 5.2))
    _pol(d, pts, (240, 70, 100), 7)
    _luz(d, 70, 66, 14, 9, 150)


def _lampada(d, f):
    _el(d, 100, 80, 62, 62, (255, 230, 90), 7)
    _rr(d, 76, 128, 124, 170, 8, (170, 176, 190), 6)
    for y in (140, 154):
        _ln(d, [(80, y), (120, y)], 4, TINTA)
    _ln(d, [(86, 100), (100, 80), (114, 100)], 5, (230, 150, 40))
    _luz(d, 76, 56, 14, 10, 160)


def _celular(d, f):
    _rr(d, 54, 14, 146, 188, 18, (60, 64, 80), 7)
    _rr(d, 64, 32, 136, 166, 6, (110, 190, 255))
    for i in range(3):
        _rr(d, 74, 44 + i * 36, 126, 68 + i * 36, 6, (226, 242, 255))
    _el(d, 100, 176, 5, 5, (150, 150, 160))


def _livro(d, f):
    _pol(d, [(16, 60), (100, 76), (100, 182), (16, 166)], (90, 150, 240), 7)
    _pol(d, [(184, 60), (100, 76), (100, 182), (184, 166)], (70, 130, 220), 7)
    _pol(d, [(26, 66), (96, 80), (96, 170), (26, 156)], (255, 255, 250))
    _pol(d, [(174, 66), (104, 80), (104, 170), (174, 156)], (250, 250, 244))
    for i in range(4):
        _ln(d, [(38, 92 + i * 16), (84, 100 + i * 16)], 3, (170, 170, 190))
        _ln(d, [(116, 100 + i * 16), (162, 92 + i * 16)], 3, (170, 170, 190))


def _maca(d, f):
    _traco(d, [(100, 52), (106, 24)], 7, (130, 90, 50))
    _el(d, 126, 34, 22, 11, (90, 190, 90), 5)
    _el(d, 76, 110, 50, 56, TINTA)
    _el(d, 124, 110, 50, 56, TINTA)
    _el(d, 76, 110, 43, 49, (232, 60, 60))
    _el(d, 124, 110, 43, 49, (232, 60, 60))
    _rr(d, 70, 70, 130, 150, 30, (232, 60, 60))
    _luz(d, 74, 84, 12, 16, 150)


def _trofeu(d, f):
    d.arc([18 * K, 40 * K, 78 * K, 110 * K], 90, 270, fill=TINTA, width=16 * K)
    d.arc([122 * K, 40 * K, 182 * K, 110 * K], -90, 90, fill=TINTA, width=16 * K)
    d.arc([18 * K, 40 * K, 78 * K, 110 * K], 90, 270, fill=(255, 196, 40), width=8 * K)
    d.arc([122 * K, 40 * K, 182 * K, 110 * K], -90, 90, fill=(255, 196, 40), width=8 * K)
    _pol(d, [(46, 28), (154, 28), (144, 96), (100, 124), (56, 96)], (255, 196, 40), 7)
    _rr(d, 88, 120, 112, 150, 4, (230, 160, 30), 5)
    _rr(d, 60, 150, 140, 180, 8, (140, 96, 70), 6)
    _pol(d, _estrela_pts(100, 66, 20, 9), (255, 240, 160))


def _coroa(d, f):
    _pol(d, [(20, 150), (20, 60), (60, 104), (100, 40), (140, 104), (180, 60), (180, 150)], (255, 196, 40), 7)
    for x, y in ((20, 58), (100, 38), (180, 58)):
        _el(d, x, y, 12, 12, (255, 220, 90), 5)
    for x, c in ((60, (230, 60, 80)), (100, (90, 170, 255)), (140, (110, 200, 120))):
        _el(d, x, 126, 12, 12, c, 4)


def _bomba(d, f):
    _el(d, 92, 118, 66, 66, (60, 64, 80), 7)
    _rr(d, 112, 48, 146, 74, 6, (100, 104, 120), 6)
    pts = [(130, 50), (146, 30), (166, 34)]
    _ln(d, pts, 6, (190, 150, 100))
    ch = 1 + 0.4 * math.sin(f * 2 * math.pi * 4)
    _pol(d, _estrela_pts(170, 30, 18 * ch, 7, 6), (255, 210, 60))
    _luz(d, 68, 92, 14, 9, 120)


def _explosao(d, f):
    ch = 1 + 0.08 * math.sin(f * 2 * math.pi * 3)
    _pol(d, _estrela_pts(100, 100, 94 * ch, 50, 11, f), (255, 130, 40), 7)
    _pol(d, _estrela_pts(100, 100, 66 * ch, 36, 11, f + 0.3), (255, 210, 60))
    _el(d, 100, 100, 26, 26, (255, 250, 200))


def _lupa(d, f):
    _traco(d, [(128, 128), (180, 180)], 18, (140, 96, 70))
    _el(d, 86, 86, 62, 62, (190, 232, 255), 8)
    _luz(d, 66, 66, 16, 10, 170)


def _cerebro(d, f):
    pul = 1 + 0.04 * math.sin(f * 2 * math.pi * 2)
    for cx, cy, r in ((66, 84, 40), (104, 64, 42), (140, 88, 40), (80, 122, 40), (128, 124, 40)):
        _el(d, cx, cy, r * pul, r * pul, (255, 160, 190), 7)
    for cx, cy, r in ((66, 84, 40), (104, 64, 42), (140, 88, 40), (80, 122, 40), (128, 124, 40)):
        _el(d, cx, cy, r * pul - 2, r * pul - 2, (255, 170, 198))
    for pts in ([(70, 70), (84, 90), (74, 108)], [(110, 50), (104, 78), (120, 96)], [(140, 76), (130, 100), (146, 120)]):
        _ln(d, pts, 5, (220, 110, 150))


def _olho(d, f):
    abre = 1.0 if f % 1 > 0.05 else 0.15         # 3.5: pisca uma vez a cada volta (antes eram 4: parecia fechado)
    _el(d, 100, 100, 90, 54 * abre, (255, 255, 255), 7)
    if abre > 0.5:
        _el(d, 100, 100, 36, 36, (90, 170, 120))
        _el(d, 100, 100, 18, 18, TINTA)
        _luz(d, 90, 90, 7, 7, 220)


def _alerta(d, f):
    _pol(d, [(100, 16), (190, 176), (10, 176)], (255, 206, 50), 8)
    _rr(d, 92, 64, 108, 130, 8, TINTA)
    _el(d, 100, 152, 10, 10, TINTA)


def _interrogacao(d, f):
    d.text((100 * K, 104 * K), "?", fill=(130, 228, 255), anchor="mm", font=_fonte_icone(200 * K),
           stroke_width=9 * K, stroke_fill=TINTA)


def _exclamacao(d, f):
    d.text((100 * K, 104 * K), "!", fill=(255, 214, 64), anchor="mm", font=_fonte_icone(200 * K),
           stroke_width=9 * K, stroke_fill=TINTA)


def _check(d, f):
    _el(d, 100, 100, 82, 82, (80, 200, 110), 7)
    _ln(d, [(58, 104), (88, 134), (144, 72)], 18, (255, 255, 255))


def _xis(d, f):
    _el(d, 100, 100, 82, 82, (235, 70, 80), 7)
    _ln(d, [(66, 66), (134, 134)], 18, (255, 255, 255))
    _ln(d, [(134, 66), (66, 134)], 18, (255, 255, 255))


def _terremoto(d, f):
    """3.2: o chão rachando (dois blocos de terra separados por uma fenda em zigue-zague)."""
    tr = 3 * math.sin(f * 2 * math.pi * 4)
    _pol(d, [(8, 96 + tr), (92, 90 + tr), (80, 118 + tr), (98, 140 + tr), (84, 190), (8, 190)], (176, 122, 82), 7)
    _pol(d, [(8, 96 + tr), (92, 90 + tr), (89, 106 + tr), (8, 112 + tr)], (112, 196, 92))
    _pol(d, [(108, 104 - tr), (192, 110 - tr), (192, 190), (100, 190), (114, 150 - tr), (98, 126 - tr)],
         (164, 112, 76), 7)
    _pol(d, [(108, 104 - tr), (192, 110 - tr), (192, 126 - tr), (104, 120 - tr)], (104, 186, 86))
    for x, y, r in ((40, 150, 9), (150, 160, 8), (60, 176, 6)):
        _el(d, x, y, r, r * 0.7, (140, 96, 64))
    for k, (x, y) in enumerate(((34, 64), (166, 70), (100, 44))):     # tracinhos de tremor
        dy = 4 * math.sin(f * 2 * math.pi * 3 + k)
        _ln(d, [(x - 16, y + dy), (x - 4, y - 6 + dy), (x + 6, y + 4 + dy), (x + 16, y - 4 + dy)], 6, (255, 255, 255))


def _furacao(d, f):
    """3.2: o furacão visto de cima (braços de nuvem girando em volta do olho)."""
    for k in range(3):
        a0 = f * 2 * math.pi / 3 + k * 2 * math.pi / 3
        pts = []
        for i in range(14):
            th = i / 13 * 2.6
            r = 16 + th * 30
            pts.append((100 + r * math.cos(a0 + th), 100 + r * math.sin(a0 + th)))
        _ln(d, pts, 36, TINTA)
    for k in range(3):
        a0 = f * 2 * math.pi / 3 + k * 2 * math.pi / 3
        pts = []
        for i in range(14):
            th = i / 13 * 2.6
            r = 16 + th * 30
            pts.append((100 + r * math.cos(a0 + th), 100 + r * math.sin(a0 + th)))
        _ln(d, pts, 24, (236, 244, 255))
    _el(d, 100, 100, 22, 22, (236, 244, 255), 6)
    _el(d, 100, 100, 11, 11, (70, 120, 200))
    _luz(d, 78, 74, 12, 7, 120)


def _tornado(d, f):
    """3.2: o funil do tornado, balançando, com pedacinhos voando em volta."""
    for i in range(7):
        y = 36 + i * 22
        larg = 80 - i * 10
        x = 100 + 10 * math.sin(f * 2 * math.pi + i * 0.6) * (i / 6)
        _el(d, x, y, larg, 13, (170, 176, 196), 6)
    for i in range(7):
        y = 36 + i * 22
        larg = 80 - i * 10
        x = 100 + 10 * math.sin(f * 2 * math.pi + i * 0.6) * (i / 6)
        _el(d, x, y, larg - 4, 8, (196, 202, 220))
        _ln(d, [(x - larg * 0.6, y - 2), (x + larg * 0.3, y + 3)], 4, (150, 156, 178))
    for k in range(3):
        a = f * 2 * math.pi + k * 2.1
        _rr(d, 100 + 70 * math.cos(a) - 6, 120 + 40 * math.sin(a) - 4, 100 + 70 * math.cos(a) + 6,
            120 + 40 * math.sin(a) + 4, 2, (140, 100, 70), 3)

# ---------------------------------------------------------------- 3.3 (item 24): o corpo e a ciência do dia a dia
PELE = (255, 204, 166)
PELE_SOMBRA = (236, 168, 132)


def _neuronio(d, f):
    """O neurônio: o corpo com os dendritos, o axônio com a bainha e um sinal elétrico correndo por ele."""
    for a, comp in ((-2.5, 48), (-1.7, 54), (-0.9, 46), (2.6, 44), (3.3, 40)):
        x1, y1 = 74 + comp * math.cos(a), 74 + comp * math.sin(a)
        _traco(d, [(74, 74), ((74 + x1) / 2 + 6 * math.sin(a * 3), (74 + y1) / 2), (x1, y1)], 9, (196, 140, 255))
        for b in (-0.5, 0.5):
            _traco(d, [(x1, y1), (x1 + 16 * math.cos(a + b), y1 + 16 * math.sin(a + b))], 5, (196, 140, 255))
    pts = [(74, 74), (104, 104), (132, 128), (160, 156), (182, 180)]
    _traco(d, pts, 12, (196, 140, 255))
    for k in range(3):                                  # a bainha de mielina, em gomos
        t = 0.28 + k * 0.24
        x, y = 74 + (182 - 74) * t, 74 + (180 - 74) * t
        _el(d, x, y, 15, 15, (255, 236, 170), 5)
    _el(d, 74, 74, 32, 30, (176, 118, 246), 7)
    _el(d, 76, 74, 13, 12, (120, 70, 200))
    _luz(d, 62, 62, 9, 6, 150)
    u = (f * 2) % 1.0                                   # o sinal elétrico descendo pelo axônio
    x, y = 74 + (182 - 74) * u, 74 + (180 - 74) * u
    _el(d, x, y, 9, 9, (255, 246, 120), 3)
    _luz(d, x, y, 6, 6, 200)


def _celula(d, f):
    """A célula: a membrana, o núcleo e as organelas (a borda ondula devagar)."""
    pts = []
    for i in range(48):
        a = 2 * math.pi * i / 48
        r = 80 + 4 * math.sin(a * 5 + f * 2 * math.pi)
        pts.append((100 + r * math.cos(a), 100 + r * 0.92 * math.sin(a)))
    _pol(d, pts, (150, 226, 186), 7)
    pts2 = [(100 + (x - 100) * 0.86, 100 + (y - 100) * 0.86) for x, y in pts]
    _pol(d, pts2, (176, 238, 204))
    _el(d, 92, 96, 32, 28, (156, 100, 214), 6)
    _el(d, 98, 90, 10, 9, (110, 60, 170))
    for x, y in ((140, 80), (136, 132), (58, 140)):    # as mitocôndrias
        _el(d, x, y, 15, 8, (255, 150, 90), 4)
        _ln(d, [(x - 8, y), (x - 3, y - 3), (x + 2, y + 3), (x + 8, y)], 2, (200, 90, 50))
    for x, y in ((60, 64), (120, 150), (150, 108)):
        _el(d, x, y, 5, 5, (90, 170, 130))
    _luz(d, 60, 52, 16, 9, 120)


def _bacteria(d, f):
    """A bactéria: a cápsula com pintinhas, os pelinhos em volta e os flagelos balançando."""
    for k, y0 in enumerate((80, 100, 120)):
        pts = [(150 + i * 6, y0 + 8 * math.sin(i * 0.9 + f * 2 * math.pi * 2 + k)) for i in range(8)]
        _traco(d, pts, 4, (110, 190, 80))
    for x, y, dx, dy in ((54, 62, -6, -14), (96, 58, 0, -15), (134, 62, 6, -14), (54, 138, -6, 14),
                         (96, 142, 0, 15), (134, 138, 6, 14), (30, 100, -15, 0)):
        _traco(d, [(x, y), (x + dx, y + dy)], 3, (110, 190, 80))
    _rr(d, 30, 62, 160, 138, 38, (130, 214, 96), 7)
    _rr(d, 40, 70, 150, 130, 30, (152, 226, 116))
    for x, y, r in ((62, 88, 8), (100, 114, 10), (126, 86, 7), (86, 76, 5), (134, 116, 6)):
        _el(d, x, y, r, r, (96, 170, 70))
    _el(d, 58, 106, 6, 7, TINTA)                        # os olhinhos (é um desenho animado)
    _el(d, 76, 106, 6, 7, TINTA)
    _luz(d, 60, 74, 18, 6, 140)


def _dna(d, f):
    """O DNA: a dupla hélice girando, com os degraus coloridos."""
    fase = f * 2 * math.pi
    passos = 30
    cores = ((255, 110, 110), (110, 190, 255), (255, 210, 80), (120, 220, 130))
    for i in range(passos + 1):
        y = 14 + i * (172 / passos)
        a = y / 28 + fase
        x1, x2 = 100 + 46 * math.sin(a), 100 - 46 * math.sin(a)
        if i % 3 == 0:
            _ln(d, [(x1, y), (x2, y)], 6, TINTA)
            _ln(d, [(x1, y), ((x1 + x2) / 2, y)], 3, cores[(i // 3) % 4])
            _ln(d, [((x1 + x2) / 2, y), (x2, y)], 3, cores[(i // 3 + 2) % 4])
    for sinal, cor in ((1, (90, 140, 255)), (-1, (255, 120, 180))):
        pts = [(100 + sinal * 46 * math.sin((14 + i * 172 / 60) / 28 + fase), 14 + i * 172 / 60) for i in range(61)]
        _ln(d, pts, 16, TINTA)
        _ln(d, pts, 9, cor)


def _dente(d, f):
    """O dente (molar): a coroa branca com duas raízes e um brilho que pisca."""
    _pol(d, [(40, 62), (52, 30), (78, 24), (100, 36), (122, 24), (148, 30), (160, 62), (152, 104), (140, 176),
             (118, 178), (108, 122), (92, 122), (82, 178), (60, 176), (48, 104)], (250, 250, 244), 7)
    _ln(d, [(70, 44), (100, 58), (130, 44)], 4, (214, 214, 204))
    _luz(d, 66, 54, 12, 16, 180)
    if (f * 2) % 1 < 0.5:                                # a estrelinha do brilho
        _pol(d, _estrela_pts(150, 40, 14, 5, 4), (255, 255, 255), 3)


def _osso(d, f):
    """O osso: o cano com as duas pontas arredondadas (balança de leve)."""
    gira = 0.06 * math.sin(f * 2 * math.pi)
    c, s = math.cos(-0.7 + gira), math.sin(-0.7 + gira)

    def P(x: float, y: float) -> tuple[float, float]:
        return (100 + x * c - y * s, 100 + x * s + y * c)
    cor = (246, 240, 222)
    for x in (-58, 58):
        for y in (-16, 16):
            px, py = P(x, y)
            _el(d, px, py, 22, 22, cor, 7)
    _pol(d, [P(-58, -14), P(58, -14), P(58, 14), P(-58, 14)], cor, 7)
    for x in (-58, 58):
        for y in (-16, 16):
            px, py = P(x, y)
            _el(d, px, py, 22, 22, cor)
    _pol(d, [P(-60, -13), P(60, -13), P(60, 13), P(-60, 13)], cor)
    _ln(d, [P(-40, -6), P(32, -6)], 5, (255, 255, 255))
    _ln(d, [P(-32, 8), P(40, 8)], 4, (220, 210, 186))


def _musculo(d, f):
    """O músculo: a barriga vermelha com as fibras e os tendões brancos nas pontas (contrai e relaxa)."""
    k = 1 + 0.08 * math.sin(f * 2 * math.pi)
    _traco(d, [(22, 150), (48, 128)], 12, (250, 246, 236))
    _traco(d, [(178, 50), (152, 72)], 12, (250, 246, 236))
    pts = []
    for i in range(40):
        a = 2 * math.pi * i / 40
        x = 66 * math.cos(a)
        y = 30 * k * math.sin(a) * (1.1 - 0.35 * abs(math.cos(a)))
        pts.append((100 + x * 0.78 - y * 0.62, 100 - x * 0.62 - y * 0.78))
    _pol(d, pts, (226, 76, 84), 7)
    for off in (-14, 0, 14):
        a0 = (100 - 44 * 0.78 - off * 0.62, 100 + 44 * 0.62 - off * 0.78)
        a1 = (100 + 44 * 0.78 - off * 0.62, 100 - 44 * 0.62 - off * 0.78)
        _ln(d, [a0, a1], 3, (186, 50, 64))
    _luz(d, 88, 84, 18, 8, 130)


def _estomago(d, f):
    """O estômago (em J), com o tubo que vem de cima e as bolhas do ronco."""
    _traco(d, [(84, 10), (86, 40), (92, 58)], 16, (246, 150, 160))
    pts = [(92, 52), (130, 50), (166, 70), (178, 104), (170, 140), (140, 168), (98, 176), (64, 164), (52, 140),
           (72, 136), (100, 140), (124, 128), (128, 100), (110, 82), (90, 72)]
    _pol(d, pts, (246, 150, 160), 7)
    _ln(d, [(104, 64), (140, 74), (158, 104), (150, 138), (120, 158), (84, 160)], 4, (222, 112, 130))
    for k in range(3):                                   # as bolhas subindo (o ronco da barriga)
        u = (f * 2 + k / 3) % 1.0
        x = 140 + 10 * math.sin(u * 6 + k)
        y = 150 - u * 70
        r = 5 + 5 * u
        _el(d, x, y, r, r, (255, 220, 228), 3)
    _luz(d, 120, 66, 18, 8, 130)


def _pulmao(d, f):
    """Os dois pulmões com a traqueia: enchem e esvaziam (a respiração)."""
    k = 1 + 0.06 * math.sin(f * 2 * math.pi)
    for lado in (-1, 1):
        pts = []
        for i in range(30):
            a = math.pi * i / 29
            x = 100 + lado * (8 + 62 * k * math.sin(a) ** 0.8)
            y = 56 + 124 * k * (1 - math.cos(a)) / 2
            pts.append((x, y))
        pts.append((100 + lado * 8, 182))
        _pol(d, pts, (248, 146, 168), 7)
    for lado in (-1, 1):
        _ln(d, [(100 + lado * 22, 96), (100 + lado * 44, 122), (100 + lado * 40, 154)], 4, (218, 104, 136))
        _ln(d, [(100 + lado * 44, 122), (100 + lado * 62, 138)], 3, (218, 104, 136))
        _luz(d, 100 + lado * 46, 82, 10, 14, 120)
    _traco(d, [(100, 8), (100, 70)], 14, (236, 236, 244))
    _traco(d, [(100, 66), (78, 92)], 8, (236, 236, 244))
    _traco(d, [(100, 66), (122, 92)], 8, (236, 236, 244))
    for y in (20, 34, 48):                               # os anéis da traqueia
        _ln(d, [(95, y), (105, y)], 3, (190, 190, 206))


def _nariz(d, f):
    """O nariz de frente: a ponta redonda e as narinas que abrem (fungando)."""
    abre = 1 + 0.25 * max(0.0, math.sin(f * 2 * math.pi * 2))
    _pol(d, [(84, 18), (116, 18), (130, 110), (100, 120), (70, 110)], PELE, 7)
    _el(d, 62, 138, 30, 26, PELE, 7)
    _el(d, 138, 138, 30, 26, PELE, 7)
    _el(d, 100, 132, 40, 38, PELE, 7)
    _pol(d, [(86, 22), (114, 22), (126, 108), (74, 108)], PELE)
    _el(d, 62, 138, 30, 26, PELE)
    _el(d, 138, 138, 30, 26, PELE)
    _el(d, 100, 132, 40, 38, PELE)
    _el(d, 78, 156, 11 * abre, 7 * abre, (120, 70, 60))
    _el(d, 122, 156, 11 * abre, 7 * abre, (120, 70, 60))
    _luz(d, 104, 118, 12, 9, 170)
    _ln(d, [(110, 34), (118, 96)], 4, PELE_SOMBRA)


def _orelha(d, f):
    """A orelha (com a dobra, a concha e o lóbulo), com as ondas do som chegando."""
    _el(d, 110, 90, 54, 72, PELE, 7)
    _el(d, 102, 156, 26, 22, PELE, 7)
    _el(d, 110, 90, 54, 72, PELE)
    _el(d, 102, 156, 26, 22, PELE)
    d.arc([70 * K, 30 * K, 150 * K, 140 * K], 190, 60, fill=PELE_SOMBRA, width=12 * K)
    _el(d, 116, 104, 20, 26, PELE_SOMBRA)
    _el(d, 118, 110, 8, 10, (150, 90, 80))
    _el(d, 100, 114, 9, 11, PELE)
    _luz(d, 84, 50, 10, 18, 140)
    for k in range(2):                                   # as ondas do som chegando (da esquerda)
        u = (f * 2 + k / 2) % 1.0
        r = 24 + u * 26
        if u < 0.9:
            d.arc([(-6 - r) * K, (96 - r) * K, (-6 + r) * K, (96 + r) * K], 318, 42, fill=(170, 220, 255),
                  width=6 * K)


def _mao(d, f):
    """A mão aberta, dando tchauzinho."""
    giro = 8 * math.sin(f * 2 * math.pi)
    dedos = ((64, 62), (88, 42), (112, 40), (136, 52))
    polegar = [(142, 150), (164, 124), (176, 100)]
    for x, y in dedos:                                   # 1ª passada: os contornos
        _rr(d, x + giro * 0.3 - 11, y, x + giro * 0.3 + 11, 124, 11, PELE, 7)
    _ln(d, polegar, 24 + 14, TINTA)
    _rr(d, 50, 96, 156, 178, 34, PELE, 7)
    for x, y in dedos:                                   # 2ª passada: a pele por cima (a mão vira uma peça só)
        _rr(d, x + giro * 0.3 - 11, y, x + giro * 0.3 + 11, 124, 11, PELE)
    _ln(d, polegar, 24, PELE)
    _rr(d, 50, 96, 156, 178, 34, PELE)
    for x, y in dedos:
        _ln(d, [(x + giro * 0.3, y + 12), (x + giro * 0.3, y + 18)], 3, PELE_SOMBRA)
    _ln(d, [(74, 142), (116, 152)], 3, PELE_SOMBRA)
    _luz(d, 74, 114, 14, 10, 130)


DESENHOS: dict[str, Callable] = {
    "terra": _terra, "lua": _lua, "sol": _sol, "estrela": _estrela, "planeta": _planeta, "foguete": _foguete,
    "meteoro": _meteoro, "ovni": _ovni, "nuvem": _nuvem, "chuva": _chuva, "raio": _raio, "neve": _neve, "gota": _gota,
    "onda": _onda, "arvore": _arvore, "flor": _flor, "montanha": _montanha, "vulcao": _vulcao, "fogo": _fogo,
    "gelo": _gelo, "pessoa": _pessoa, "peixe": _peixe, "passaro": _passaro, "dinossauro": _dinossauro,
    "cachorro": _cachorro, "casa": _casa, "predio": _predio, "carro": _carro, "aviao": _aviao, "navio": _navio,
    "relogio": _relogio, "termometro": _termometro, "dinheiro": _dinheiro, "moeda": _moeda, "coracao": _coracao,
    "lampada": _lampada, "celular": _celular, "livro": _livro, "maca": _maca, "trofeu": _trofeu, "coroa": _coroa,
    "bomba": _bomba, "explosao": _explosao, "lupa": _lupa, "cerebro": _cerebro, "olho": _olho, "alerta": _alerta,
    "interrogacao": _interrogacao, "exclamacao": _exclamacao, "check": _check, "xis": _xis,
    "terremoto": _terremoto, "furacao": _furacao, "tornado": _tornado,
    # 3.3 (item 24): o corpo e a ciência do dia a dia
    "neuronio": _neuronio, "celula": _celula, "bacteria": _bacteria, "dna": _dna, "dente": _dente, "osso": _osso,
    "musculo": _musculo, "estomago": _estomago, "pulmao": _pulmao, "nariz": _nariz, "orelha": _orelha, "mao": _mao,
}
FASES = 16          # quantas fases de animação interna ficam guardadas por ícone
CORES_PESSOA = [(255, 140, 90), (90, 170, 240), (120, 200, 110), (240, 110, 170), (255, 200, 70), (170, 120, 230)]

_FONTE_ICONE: list[Path | None] = [None]


def usar_fonte(caminho: Path | None) -> None:
    """A fonte dos textos dos ícones ($, ?, !) e da etiqueta: a mesma das legendas."""
    _FONTE_ICONE[0] = caminho


@lru_cache(maxsize=64)
def _fonte_cache(caminho: str, tam: int):
    from PIL import ImageFont
    try:
        return ImageFont.truetype(caminho, tam) if caminho else ImageFont.load_default(tam)
    except Exception:  # noqa: BLE001
        return ImageFont.load_default()


def _fonte_icone(tam: int):
    return _fonte_cache(str(_FONTE_ICONE[0] or ""), max(8, int(tam)))


def _acabamento(im: Image.Image) -> Image.Image:
    """2.2: o acabamento dos experimentos em todos os desenhos: contorno grosso escuro em volta, sombra chapada
    embaixo/à direita e um brilho na borda de cima/à esquerda (luz vindo de cima, à esquerda)."""
    a = im.getchannel("A")
    solido = a.point(lambda v: 255 if v > 90 else 0)
    passo = max(2, im.width // 130)                       # ~3 px no ícone de 400
    contorno = solido.filter(ImageFilter.GaussianBlur(passo * 1.6)).point(lambda v: 255 if v > 14 else 0)
    out = Image.new("RGBA", im.size, TINTA + (0,))
    out.putalpha(contorno.filter(ImageFilter.GaussianBlur(0.8)))
    d = passo * 4
    sombra = ImageChops.subtract(solido, ImageChops.offset(solido, -d, -d)).filter(ImageFilter.GaussianBlur(passo))
    brilho = ImageChops.subtract(solido, ImageChops.offset(solido, d // 2, d // 2)).filter(ImageFilter.GaussianBlur(passo * 0.7))
    sh = Image.new("RGBA", im.size, (30, 14, 54, 0))
    sh.putalpha(ImageChops.multiply(sombra.point(lambda v: v * 78 // 255), a))
    hl = Image.new("RGBA", im.size, (255, 255, 255, 0))
    hl.putalpha(ImageChops.multiply(brilho.point(lambda v: v * 86 // 255), a))
    im = Image.alpha_composite(Image.alpha_composite(im, sh), hl)
    return Image.alpha_composite(out, im)


@lru_cache(maxsize=512)     # 3.3: eram 1024 (a memória crescia a cada vídeo numa sessão longa)
def icone(nome: str, tam: int, fase: int = 0, variante: int = 0) -> Image.Image:
    """O ícone pronto (RGBA, tam x tam). fase: 0..FASES-1 (animação interna)."""
    fn = DESENHOS.get(nome) or _interrogacao
    im = Image.new("RGBA", (200 * K, 200 * K), (0, 0, 0, 0))
    sobre = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(im, "RGBA")
    f = (fase % FASES) / FASES
    _SOBRE[0] = ImageDraw.Draw(sobre, "RGBA")
    try:
        if nome == "pessoa":
            _pessoa(d, f, CORES_PESSOA[variante % len(CORES_PESSOA)])
        else:
            fn(d, f)
    finally:
        _SOBRE[0] = None
    # o brilho só aparece onde já tem desenho (não vaza para fora do contorno)
    sobre.putalpha(ImageChops.darker(sobre.getchannel("A"), im.getchannel("A")))
    im = _acabamento(Image.alpha_composite(im, sobre))
    return im.resize((tam, tam), Image.LANCZOS)


# ====================================================================== cenários
@dataclass(frozen=True)
class Palco:
    """Onde a cena é desenhada. O desenho original é um quadro de 920x660 (PW x PH); na tela cheia (2.2) o
    mesmo quadro vira o "palco" no meio da tela, um pouco maior, e o cenário (céu, chão, mar...) continua até as
    bordas. Coordenadas do quadro -> tela: X(x), Y(y); tamanhos: S(v)."""
    w: int = PW
    h: int = PH
    x0: float = 0.0
    y0: float = 0.0
    k: float = 1.0

    def X(self, x: float) -> float:
        return self.x0 + x * self.k

    def Y(self, y: float) -> float:
        return self.y0 + y * self.k

    def S(self, v: float) -> float:
        return v * self.k

    @property
    def cheia(self) -> bool:
        return (self.w, self.h) != (PW, PH)


QUADRO_PADRAO = Palco()


def palco_tela_cheia(w: int = 1080, h: int = 1920, centro: float = 0.47) -> Palco:
    """O palco ocupando a largura da tela, com o centro a `centro` da altura (a legenda fica embaixo dele)."""
    k = w / PW
    return Palco(w, h, 0.0, h * centro - PH * k / 2, k)


def _degrade(c1: tuple, c2: tuple, w: int = PW, h: int = PH) -> Image.Image:
    g = Image.linear_gradient("L").resize((w, h))
    return Image.composite(Image.new("RGB", (w, h), c2), Image.new("RGB", (w, h), c1), g)


@lru_cache(maxsize=10)      # 3.3: eram 24 (cada fundo tem uns 8 MB)
def _base_cenario(nome: str, acento: tuple, semente: int, p: Palco = QUADRO_PADRAO) -> Image.Image:
    """A parte parada do cenário (desenhada uma vez por cena)."""
    rnd = random.Random(semente)
    w, h, X, Y, S = p.w, p.h, p.X, p.Y, p.S
    area = (w * h) / (PW * PH)
    if nome == "espaco":
        im = _degrade((14, 10, 40), (40, 18, 70), w, h)
        d = ImageDraw.Draw(im, "RGBA")
        for _ in range(int(5 * min(3.0, area))):
            x, y, r = rnd.uniform(0, w), rnd.uniform(0, h), S(rnd.uniform(90, 220))
            d.ellipse([x - r, y - r, x + r, y + r], fill=acento + (14,))
        return im.filter(ImageFilter.GaussianBlur(S(30)))
    if nome == "ceu":
        return _degrade((90, 170, 255), (190, 230, 255), w, h)
    if nome == "noite":
        return _degrade((10, 16, 46), (40, 40, 90), w, h)
    if nome == "mar":
        return _degrade((110, 190, 255), (200, 236, 255), w, h)
    if nome == "cidade":
        im = _degrade((60, 40, 110), (250, 140, 110), w, h)
        d = ImageDraw.Draw(im)
        x = -S(20)
        while x < w:
            bw, bh = S(rnd.randint(60, 130)), S(rnd.randint(150, 330))
            d.rectangle([x, Y(PH - 60) - bh, x + bw, h], fill=(70, 50, 110))
            x += bw + S(rnd.randint(-10, 10))
        return im
    if nome == "natureza":
        im = _degrade((110, 196, 255), (210, 240, 255), w, h)
        d = ImageDraw.Draw(im)
        d.rectangle([0, Y(PH - 40), w, h], fill=(96, 180, 86))
        d.ellipse([X(-200), Y(PH - 210), X(520), Y(PH + 300)], fill=(120, 200, 100))
        d.ellipse([X(380), Y(PH - 170), X(1200), Y(PH + 320)], fill=(96, 180, 86))
        if p.cheia:
            d.rectangle([0, Y(PH + 120), w, h], fill=(88, 168, 80))
        return im
    if nome == "gelo":
        im = _degrade((150, 200, 240), (226, 244, 255), w, h)
        d = ImageDraw.Draw(im)
        d.rectangle([0, Y(PH - 20), w, h], fill=(226, 242, 255))
        d.ellipse([X(-120), Y(PH - 130), X(600), Y(PH + 200)], fill=(240, 250, 255))
        d.ellipse([X(360), Y(PH - 110), X(1100), Y(PH + 220)], fill=(226, 242, 255))
        return im
    if nome == "calor":
        im = _degrade((255, 150, 70), (255, 220, 140), w, h)
        d = ImageDraw.Draw(im)
        d.rectangle([0, Y(PH - 30), w, h], fill=(226, 160, 84))
        d.ellipse([X(-200), Y(PH - 150), X(600), Y(PH + 260)], fill=(240, 180, 100))
        d.ellipse([X(340), Y(PH - 120), X(1200), Y(PH + 280)], fill=(226, 160, 84))
        return im
    if nome == "laboratorio":
        im = _degrade((18, 60, 70), (30, 100, 110), w, h)
        d = ImageDraw.Draw(im, "RGBA")
        passo = max(20, int(S(46)))
        for x in range(0, w, passo):
            d.line([x, 0, x, h], fill=(255, 255, 255, 22), width=max(2, int(S(2))))
        for y in range(0, h, passo):
            d.line([0, y, w, y], fill=(255, 255, 255, 22), width=max(2, int(S(2))))
        return im
    if nome == "lousa":
        im = _degrade((30, 70, 56), (22, 54, 44), w, h)
        d = ImageDraw.Draw(im, "RGBA")
        for _ in range(int(40 * min(3.0, area))):
            x, y = rnd.uniform(0, w), rnd.uniform(0, h)
            d.line([x, y, x + S(rnd.uniform(-40, 40)), y + S(rnd.uniform(-8, 8))], fill=(255, 255, 255, 12),
                   width=max(2, int(S(3))))
        return im
    # fundo neutro na cor da parte
    topo = tuple(min(255, int(c * 0.35) + 30) for c in acento)
    return _degrade(topo, (26, 18, 44), w, h)


@lru_cache(maxsize=10)      # 3.3: eram 24 (cada fundo tem uns 8 MB)
def base_cenario(nome: str, acento: tuple, semente: int, p: Palco = QUADRO_PADRAO, sem: tuple = ()) -> Image.Image:
    """O cenário parado. 2.2: na tela cheia, a arte nova (fabrica_cenarios: contorno, sombra, camadas); `sem` são
    os desenhos que já são itens da cena (a lua de enfeite não aparece quando a cena é "a Lua some")."""
    if p.cheia:
        try:
            import fabrica_cenarios as FCN
            return FCN.desenhar(nome, acento, semente, p.w, p.h, sem, Path(os.environ.get("FABRICA_RAIZ") or Path(__file__).resolve().parent) / "bonecos")
        except Exception:  # noqa: BLE001
            pass
    im = _base_cenario(nome, acento, semente, p)
    if not p.cheia:
        return im
    im = im.copy()
    d = ImageDraw.Draw(im, "RGBA")
    rnd = random.Random(semente * 11 + 5)
    w, h, Y, S = p.w, p.h, p.Y, p.S
    chao = Y(PH)
    if nome == "natureza":
        for _ in range(70):
            x, y = rnd.uniform(0, w), rnd.uniform(chao, h)
            k = 0.6 + 0.8 * (y - chao) / max(1, h - chao)
            for dx in (-6, 0, 6):
                d.line([x + S(dx) * k, y, x + S(dx * 1.6) * k, y - S(16) * k], fill=(70, 150, 66, 200), width=max(2, int(3 * k)))
        for _ in range(16):
            x, y = rnd.uniform(0, w), rnd.uniform(chao + S(40), h)
            r = S(7)
            cor = rnd.choice([(255, 214, 64), (255, 120, 170), (255, 255, 255), (170, 140, 255)])
            for a2 in range(5):
                ang = a2 * 2 * math.pi / 5
                d.ellipse([x + r * math.cos(ang) - r * 0.7, y + r * math.sin(ang) - r * 0.7,
                           x + r * math.cos(ang) + r * 0.7, y + r * math.sin(ang) + r * 0.7], fill=cor + (240,))
            d.ellipse([x - r * 0.5, y - r * 0.5, x + r * 0.5, y + r * 0.5], fill=(255, 200, 60, 255))
    elif nome == "cidade":
        d.rectangle([0, Y(PH - 60), w, h], fill=(40, 30, 60))
        d.rectangle([0, Y(PH - 60), w, Y(PH - 32)], fill=(64, 50, 92))
        d.line([0, Y(PH - 32), w, Y(PH - 32)], fill=(90, 74, 126), width=max(2, int(S(4))))
        y_faixa = Y(PH + 40)
        for x in range(0, w + 1, int(S(120))):
            d.rounded_rectangle([x, y_faixa, x + S(64), y_faixa + S(12)], radius=S(5), fill=(255, 214, 100, 170))
    elif nome == "gelo":
        for _ in range(40):
            x, y = rnd.uniform(0, w), rnd.uniform(Y(PH - 40), h)
            r = S(rnd.uniform(3, 7))
            d.line([x - r, y, x + r, y], fill=(255, 255, 255, 220), width=max(2, int(S(2))))
            d.line([x, y - r, x, y + r], fill=(255, 255, 255, 220), width=max(2, int(S(2))))
        for k in range(3):
            y = Y(PH + 60 + k * 110)
            d.arc([-S(200), y - S(60), w + S(200), y + S(60)], 0, 180, fill=(200, 226, 250, 200), width=max(2, int(S(4))))
    elif nome == "calor":
        for k in range(4):
            y = Y(PH + 20 + k * 100)
            d.arc([-S(300) + k * S(90), y - S(70), w + S(200), y + S(70)], 180, 360, fill=(206, 140, 70, 200),
                  width=max(2, int(S(5))))
        for _ in range(26):
            x, y = rnd.uniform(0, w), rnd.uniform(chao, h)
            d.ellipse([x - S(3), y - S(2), x + S(3), y + S(2)], fill=(190, 120, 60, 200))
    return im


def _cenario(im: Image.Image, nome: str, t: float, rnd_base: int, p: Palco = QUADRO_PADRAO) -> None:
    """A parte que se mexe do cenário (estrelas piscando, nuvens, ondas...)."""
    d = ImageDraw.Draw(im, "RGBA")
    rnd = random.Random(rnd_base)
    w, h, X, Y, S = p.w, p.h, p.X, p.Y, p.S
    area = min(3.0, (w * h) / (PW * PH))
    if nome in ("espaco", "noite"):
        for i in range(int(70 * area)):
            x, y = rnd.uniform(0, w), rnd.uniform(0, h * (1 if nome == "espaco" else 0.75))
            r = S(rnd.uniform(1.2, 3.4))
            a = int(120 + 120 * math.sin(t * rnd.uniform(1.5, 4) + i))
            d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 255, max(30, a)))
        ciclo = (t % 4.0) / 4.0                        # estrela cadente a cada 4 s
        if ciclo < 0.25:
            q = ciclo / 0.25
            x0, y0 = X(PW * (0.15 + 0.6 * q)), Y(PH * (0.08 + 0.25 * q))
            d.line([x0, y0, x0 - S(90), y0 - S(36)], fill=(255, 255, 255, int(200 * (1 - q))), width=max(2, int(S(4))))
        if nome == "noite" and not p.cheia:       # na tela cheia a lua é do cenário (e some se a cena for a lua)
            mx, my = X(60), Y(50)
            d.ellipse([mx, my, mx + S(90), my + S(90)], fill=(250, 244, 220, 230))
            d.ellipse([mx + S(26), my - S(10), mx + S(116), my + S(80)], fill=(18, 22, 54, 255))
    elif nome in ("ceu", "natureza", "montanha", "estrada"):     # 3.7: as nuvens passam na montanha e na estrada
        n_nuvens = 3
        for i in range(n_nuvens):
            v = S(rnd.uniform(14, 30))
            x = (rnd.uniform(0, w) + t * v) % (w + S(260)) - S(130)
            y = rnd.uniform(Y(40), Y(PH * 0.4)) if not p.cheia else rnd.uniform(h * 0.05, h * 0.3)
            bolas = ((0, 0, 40), (44, -18, 50), (92, 0, 40))
            if p.cheia:                            # 2.2: com contorno, como o resto do desenho
                b = S(4)
                for dx, dy, r in bolas:
                    d.ellipse([x + S(dx - r) - b, y + S(dy - r) - b, x + S(dx + r) + b, y + S(dy + r) + b], fill=TINTA)
            for dx, dy, r in bolas:
                d.ellipse([x + S(dx - r), y + S(dy - r), x + S(dx + r), y + S(dy + r)],
                          fill=(255, 255, 255, 255 if p.cheia else 210))
            if p.cheia:
                d.ellipse([x + S(30), y + S(8), x + S(120), y + S(36)], fill=(214, 230, 252))
        if nome == "natureza" and not p.cheia:
            for i, xx in enumerate((90, 230, 700, 830)):
                bal = S(6 * math.sin(t * 1.6 + i))
                base_y = Y(PH - (150 if xx < 500 else 120))
                x = X(xx)
                d.rectangle([x - S(8), base_y - S(50), x + S(8), base_y], fill=(130, 90, 50))
                d.ellipse([x - S(44) + bal, base_y - S(120), x + S(44) + bal, base_y - S(30)], fill=(70, 160, 76))
    elif nome == "mar":
        for k, (cor, alt) in enumerate((((40, 120, 220), 0.52), ((30, 100, 200), 0.64))):
            pts: list[tuple[float, float]] = [(0, h)]
            passo = S(40)
            i = 0.0
            while i <= w + passo:
                y = Y(PH * alt + 14 * math.sin((i / p.k) / 70 + t * (1.6 + 0.4 * k) + k))
                pts.append((i, y))
                i += passo
            pts.append((w, h))
            if p.cheia:                            # 2.2: só a faixa da onda, com contorno e crista clara
                crista = pts[1:-1]
                faixa = crista + [(x, y + S(70 if k == 0 else 54)) for x, y in crista[::-1]]
                d.polygon(faixa, fill=cor + (235,))
                d.line(crista, fill=TINTA, width=max(3, int(S(5))), joint="curve")
                d.line([(x, y + S(6)) for x, y in crista], fill=(150, 210, 255, 255), width=max(2, int(S(4))))
            else:
                d.polygon(pts, fill=cor + (255,))
        for i in range(int(10 * area)):
            x, y = rnd.uniform(0, w), rnd.uniform(Y(PH * 0.55), min(h, Y(PH * 0.95)) if not p.cheia else h * 0.97)
            a = int(140 + 110 * math.sin(t * 3 + i * 1.7))
            d.line([x - S(10), y, x + S(10), y], fill=(255, 255, 255, max(0, a)), width=max(2, int(S(3))))
    elif nome == "cidade" and p.cheia:
        rua = h * 0.635
        for i in range(4):                         # faróis dos carros passando
            x = (t * S(260) + i * S(300)) % (w + S(200)) - S(100)
            yy = rua + S(70) + (i % 2) * S(110)
            d.ellipse([x - S(10), yy - S(6), x + S(10), yy + S(6)], fill=(255, 240, 160, 240))
            d.ellipse([x + S(30), yy - S(6), x + S(50), yy + S(6)], fill=(255, 240, 160, 240))
    elif nome == "cidade":
        for i in range(int(60 * min(2.0, area))):
            x, y = rnd.uniform(S(10), w - S(10)), rnd.uniform(Y(PH * 0.45), Y(PH - 70))
            if math.sin(t * rnd.uniform(0.3, 1.2) + i) > -0.2:
                d.rectangle([x, y, x + S(10), y + S(14)], fill=(255, 220, 120, 210))
        if not p.cheia:                            # na tela cheia o chão (com calçada e faixas) já está no cenário
            d.rectangle([0, Y(PH - 60), w, h], fill=(40, 30, 60))
        for i in range(4):
            x = (t * S(220) + i * S(260)) % (w + S(200)) - S(100)
            d.ellipse([x - S(8), Y(PH - 40), x + S(8), Y(PH - 28)], fill=(255, 240, 160, 230))
    elif nome == "gelo":
        for i in range(int(60 * area)):
            v = S(rnd.uniform(40, 90))
            x = (rnd.uniform(0, w) + S(18) * math.sin(t + i)) % w
            y = (rnd.uniform(0, h) + t * v) % h
            r = S(rnd.uniform(2, 5))
            d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 255, 220))
    elif nome == "calor":
        if not p.cheia:
            sx0, sy0 = X(PW - 230), Y(30)
            d.ellipse([sx0, sy0, sx0 + S(160), sy0 + S(160)], fill=(255, 236, 140, 230))
        for i in range(5):
            y = Y(PH * 0.35 + i * 40)
            pts = [(x, y + S(6) * math.sin(x / S(40) + t * 4 + i)) for x in range(0, w + 1, max(10, int(S(30))))]
            d.line(pts, fill=(255, 255, 255, 40), width=max(2, int(S(3))))
    elif nome == "corpo":                          # 3.5: glóbulos vermelhos passando
        for i in range(int(12 * area)):
            v = S(rnd.uniform(30, 70))
            x = (rnd.uniform(0, w) + t * v) % (w + S(80)) - S(40)
            y = rnd.uniform(0, h) + S(14) * math.sin(t * 1.3 + i)
            r = S(rnd.uniform(10, 18))
            d.ellipse([x - r, y - r * 0.8, x + r, y + r * 0.8], fill=(230, 70, 90, 200))
            d.ellipse([x - r * 0.45, y - r * 0.32, x + r * 0.45, y + r * 0.32], fill=(186, 40, 64, 200))
    elif nome == "cozinha":                        # 3.5: o vapor subindo do fogão
        for i in range(5):
            fase = (t * 0.45 + i / 5) % 1.0
            x0 = w * (0.62 + 0.035 * (i % 3)) + S(18) * math.sin(t * 2 + i)
            y0 = h * 0.69 - fase * h * 0.22
            r = S(10 + 22 * fase)
            d.ellipse([x0 - r, y0 - r, x0 + r, y0 + r], fill=(255, 255, 255, int(90 * (1 - fase))))
    elif nome == "laboratorio":
        for i in range(int(24 * area)):
            v = S(rnd.uniform(30, 80))
            x = rnd.uniform(0, w) + S(8) * math.sin(t * 2 + i)
            y = h - ((rnd.uniform(0, h) + t * v) % (h + S(40)))
            r = S(rnd.uniform(5, 14))
            d.ellipse([x - r, y - r, x + r, y + r], outline=(160, 255, 240, 120), width=max(2, int(S(3))))
    elif nome in _CENARIOS_37:                     # 3.7: o que se mexe nos lugares novos
        _cenario_37(d, nome, t, rnd, w, h, p, area)
    else:   # fundo / lousa: bolinhas que flutuam devagar
        for i in range(int(14 * area)):
            x = (rnd.uniform(0, w) + S(10) * math.sin(t * 0.7 + i)) % w
            y = (rnd.uniform(0, h) - t * S(rnd.uniform(6, 16))) % h
            r = S(rnd.uniform(6, 18))
            d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 255, 18))


_CENARIOS_37 = {"fundo_mar", "caverna", "tempestade", "hospital", "estrada", "micro", "vulcao", "industria",
                "pre_historia", "cidade_futuro"}


def _cenario_37(d: ImageDraw.ImageDraw, nome: str, t: float, rnd: random.Random, w: int, h: int, p: Palco,
                area: float) -> None:
    """3.7: as partes que se mexem dos lugares novos (no mesmo lugar do desenho parado do fabrica_cenarios)."""
    u = w / 1080
    if nome == "fundo_mar":                       # as bolhas subindo e os peixinhos passando
        for i in range(int(22 * area)):
            v = u * rnd.uniform(40, 110)
            x = rnd.uniform(0, w) + 10 * u * math.sin(t * 2 + i)
            y = h - ((rnd.uniform(0, h) + t * v) % (h + 40 * u))
            r = u * rnd.uniform(4, 12)
            d.ellipse([x - r, y - r, x + r, y + r], outline=(220, 245, 255, 170), width=max(2, int(3 * u)))
            d.ellipse([x - r * 0.45, y - r * 0.6, x - r * 0.05, y - r * 0.2], fill=(255, 255, 255, 150))
        for i in range(3):
            v = u * rnd.uniform(40, 90) * (1 if i % 2 == 0 else -1)
            y = rnd.uniform(h * 0.2, h * 0.5)
            x = (rnd.uniform(0, w) + t * v) % (w + 200 * u) - 100 * u
            s = u * rnd.uniform(16, 26)
            cor = rnd.choice([(255, 180, 60), (255, 120, 150), (120, 220, 255)])
            o = 1 if v > 0 else -1
            d.polygon([(x - o * s * 1.1, y), (x - o * s * 2.1, y - s * 0.7), (x - o * s * 2.1, y + s * 0.7)], fill=cor + (230,))
            d.ellipse([x - s * 1.3, y - s * 0.7, x + s * 1.3, y + s * 0.7], fill=cor + (235,))
            d.ellipse([x + o * s * 0.6 - 4 * u, y - 5 * u, x + o * s * 0.6 + 4 * u, y + 3 * u], fill=TINTA + (255,))
    elif nome == "caverna":                       # as gotas pingando e os cristais piscando
        for i in range(5):
            x = rnd.uniform(w * 0.15, w * 0.85)
            per = rnd.uniform(1.6, 2.6)
            q = ((t + i * 0.7) % per) / per
            y = h * 0.1 + q * q * h * 0.72
            r = 6 * u
            d.ellipse([x - r, y - r * 1.4, x + r, y + r], fill=(170, 220, 255, 230))
        for i, (fx, fy) in enumerate(((0.12, 0.89), (0.86, 0.9), (0.94, 0.57), (0.16, 0.92))):
            a = max(0.0, math.sin(t * 3 + i * 1.9))
            x, y, r = w * fx, h * fy, 16 * u * a
            if r > 1:
                d.polygon([(x, y - r), (x + r * 0.25, y - r * 0.25), (x + r, y), (x + r * 0.25, y + r * 0.25), (x, y + r),
                           (x - r * 0.25, y + r * 0.25), (x - r, y), (x - r * 0.25, y - r * 0.25)], fill=(255, 255, 255, 235))
    elif nome == "tempestade":                    # a chuva forte e o raio que pisca de vez em quando
        for i in range(int(90 * area)):
            x = (rnd.uniform(0, w) - t * 260 * u) % (w + 60 * u)
            y = (rnd.uniform(0, h) + t * u * rnd.uniform(1100, 1500)) % (h + 80 * u) - 40 * u
            d.line([x, y, x - 16 * u, y + 50 * u], fill=(200, 215, 255, 150), width=max(2, int(3 * u)))
        ciclo = t % 3.4
        if 0.6 < ciclo < 0.95:
            q = (ciclo - 0.6) / 0.35
            a = int(150 * (1 - q))
            d.rectangle([0, 0, w, h], fill=(255, 255, 255, a // 2))
            rr = random.Random(int(t / 3.4) + 7)
            x, y = w * rr.uniform(0.25, 0.75), h * 0.16
            pts = [(x, y)]
            while y < h * 0.6:
                y += u * rr.uniform(50, 110)
                x += u * rr.uniform(-60, 60)
                pts.append((x, y))
            d.line(pts, fill=(255, 246, 170, min(255, a + 100)), width=max(3, int(12 * u)), joint="curve")
            d.line(pts, fill=(255, 255, 255, 255), width=max(2, int(4 * u)), joint="curve")
    elif nome == "hospital" and p.cheia:          # a linha do coração no monitor e a gota do soro
        mx, my = w * 0.84, h * 0.42
        pts = []
        for k in range(61):
            f = k / 60
            ph = (f * 1.6 - t * 0.9) % 1.0
            g = 0.0
            if 0.08 < ph < 0.16:
                g = -7 * math.sin((ph - 0.08) / 0.08 * math.pi)
            elif 0.28 < ph < 0.31:
                g = -48 * (ph - 0.28) / 0.03
            elif 0.31 <= ph < 0.34:
                g = -48 + 74 * (ph - 0.31) / 0.03
            elif 0.34 <= ph < 0.37:
                g = 26 - 26 * (ph - 0.34) / 0.03
            elif 0.5 < ph < 0.64:
                g = -12 * math.sin((ph - 0.5) / 0.14 * math.pi)
            pts.append((mx - 98 * u + f * 196 * u, my - 10 * u + g * u))
        d.line(pts, fill=(120, 255, 160, 255), width=max(2, int(5 * u)), joint="curve")
        q = (t % 1.4) / 1.4
        sx = w * 0.07 + 44 * u
        d.ellipse([sx - 5 * u, h * 0.335 + q * 60 * u, sx + 5 * u, h * 0.335 + q * 60 * u + 12 * u], fill=(150, 210, 255, 230))
    elif nome == "estrada" and p.cheia:           # as faixas do meio vindo (como se a câmera fosse pela estrada)
        hz, vx = h * 0.5, w * 0.5
        for k in range(9):
            q0 = (k + (t * 0.9) % 1.0) / 9
            q1 = min(1.0, q0 + 0.05)
            y0, y1 = hz + (h - hz) * q0 ** 1.7, hz + (h - hz) * q1 ** 1.7
            l0, l1 = (2 + 20 * q0 ** 1.7) * u, (2 + 20 * q1 ** 1.7) * u
            d.polygon([(vx - l0, y0), (vx + l0, y0), (vx + l1, y1), (vx - l1, y1)], fill=(255, 214, 90, 255))
    elif nome == "micro":                         # as partículas e as células passando devagar
        for i in range(int(30 * area)):
            x = (rnd.uniform(0, w) + t * u * rnd.uniform(-30, 30)) % w
            y = (rnd.uniform(0, h) + t * u * rnd.uniform(-20, 20) + 10 * u * math.sin(t + i)) % h
            r = u * rnd.uniform(3, 7)
            d.ellipse([x - r, y - r, x + r, y + r], fill=(230, 255, 240, 120))
        for i in range(3):
            x = (rnd.uniform(0, w) + t * u * 22 * (1 if i % 2 else -1)) % (w + 300 * u) - 150 * u
            y = rnd.uniform(h * 0.15, h * 0.85) + 20 * u * math.sin(t * 0.8 + i)
            r = u * rnd.uniform(60, 90)
            d.ellipse([x - r, y - r * 0.85, x + r, y + r * 0.85], fill=(170, 240, 210, 70), outline=(200, 255, 230, 150),
                      width=max(2, int(3 * u)))
            d.ellipse([x - r * 0.3, y - r * 0.3, x + r * 0.15, y + r * 0.1], fill=(90, 120, 200, 110))
    elif nome == "vulcao":                        # a fumaça saindo da cratera e as faíscas subindo
        vx, vy = w * 0.74, h * 0.3
        for i in range(6):
            f = (t * 0.25 + i / 6) % 1.0
            x = vx + 40 * u * math.sin(t + i) + f * 120 * u
            y = vy - 30 * u - f * h * 0.25
            r = u * (30 + 90 * f)
            d.ellipse([x - r, y - r, x + r, y + r], fill=(110, 90, 100, int(170 * (1 - f))))
        for i in range(int(20 * area)):
            v = u * rnd.uniform(60, 160)
            x = rnd.uniform(0, w) + 14 * u * math.sin(t * 2 + i)
            y = h - ((rnd.uniform(0, h) + t * v) % (h * 0.7))
            r = u * rnd.uniform(2.5, 5)
            d.ellipse([x - r, y - r, x + r, y + r], fill=(255, rnd.randint(150, 220), 80, 220))
    elif nome == "industria":                     # a fumaça das chaminés e o vapor da torre
        for j, (cx, cy, cor) in enumerate(((w * 0.18, h * 0.3 - 20 * u, (120, 116, 120)),
                                           (w * 0.3, h * 0.26 - 20 * u, (120, 116, 120)),
                                           (w * 0.78, h * 0.42 - 10 * u, (245, 245, 250)))):
            for i in range(5):
                f = (t * 0.3 + i / 5 + j * 0.13) % 1.0
                x = cx + f * 160 * u + 16 * u * math.sin(t * 1.5 + i)
                y = cy - f * h * 0.2
                r = u * ((24 if j < 2 else 50) + (70 if j < 2 else 110) * f)
                d.ellipse([x - r, y - r, x + r, y + r], fill=cor + (int(190 * (1 - f)),))
    elif nome == "pre_historia":                  # o pterossauro planando
        for i in range(2):
            x = (t * 120 * u + i * w * 0.6) % (w + 300 * u) - 150 * u
            y = h * (0.16 + 0.12 * i) + 20 * u * math.sin(t * 1.2 + i)
            bat = math.sin(t * 5 + i) * 18 * u
            s = u * (1.0 if i == 0 else 0.7)
            cor = (90, 60, 70, 235)
            d.polygon([(x - 70 * s, y - bat), (x, y - 4 * s), (x + 70 * s, y - bat), (x, y + 14 * s)], fill=cor)
            d.polygon([(x + 4 * s, y - 8 * s), (x + 46 * s, y - 12 * s), (x + 8 * s, y + 6 * s)], fill=cor)
    elif nome == "cidade_futuro":                 # os carros voadores passando
        for i in range(5):
            v = u * rnd.uniform(160, 320) * (1 if i % 2 == 0 else -1)
            y = h * rnd.uniform(0.18, 0.55)
            x = (rnd.uniform(0, w) + t * v) % (w + 300 * u) - 150 * u
            cor = rnd.choice([(90, 220, 240), (255, 120, 220), (255, 210, 90)])
            o = 1 if v > 0 else -1
            d.line([x - o * 160 * u, y, x, y], fill=cor + (90,), width=max(2, int(6 * u)))
            d.rounded_rectangle([x - 34 * u, y - 12 * u, x + 34 * u, y + 12 * u], radius=12 * u, fill=(230, 236, 255, 240),
                                outline=TINTA + (255,), width=max(2, int(3 * u)))
            d.rounded_rectangle([x - 14 * u, y - 22 * u, x + 18 * u, y - 4 * u], radius=8 * u, fill=cor + (230,))


def _frente_mar(im: Image.Image, t: float, p: Palco = QUADRO_PADRAO) -> None:
    d = ImageDraw.Draw(im, "RGBA")
    pts: list[tuple[float, float]] = [(0, p.h)]
    passo = p.S(40)
    i = 0.0
    while i <= p.w + passo:
        pts.append((i, p.Y(PH * 0.78 + 16 * math.sin((i / p.k) / 70 + t * 2.4 + 2))))
        i += passo
    pts.append((p.w, p.h))
    if p.cheia:                                   # 2.2: a parte de baixo dos ícones fica "dentro d'água"
        crista = pts[1:-1]
        d.polygon(crista + [(x, y + p.S(40)) for x, y in crista[::-1]], fill=(24, 92, 190, 245))
        d.polygon([(x, y + p.S(40)) for x, y in crista] + [(x, y + p.S(220)) for x, y in crista[::-1]],
                  fill=(24, 92, 190, 120))
        d.line(crista, fill=TINTA, width=max(3, int(p.S(5))), joint="curve")
        d.line([(x, y + p.S(6)) for x, y in crista], fill=(150, 214, 255, 255), width=max(3, int(p.S(5))))
    else:
        d.polygon(pts, fill=(20, 80, 170, 255))
        d.line(pts[1:-1], fill=(120, 190, 255, 255), width=max(3, int(p.S(6))))
    if p.cheia:                                   # 2.2: o fundo do mar (bolhas subindo e algas)
        rnd = random.Random(7)
        topo = p.Y(PH * 0.86)
        for i in range(26):
            v = p.S(rnd.uniform(30, 70))
            x = rnd.uniform(0, p.w) + p.S(8) * math.sin(t * 2 + i)
            y = p.h - ((rnd.uniform(0, p.h - topo) + t * v) % (p.h - topo))
            r = p.S(rnd.uniform(4, 10))
            d.ellipse([x - r, y - r, x + r, y + r], outline=(170, 220, 255, 150), width=max(2, int(p.S(3))))
        for i, xx in enumerate((0.3, 0.42, 0.62, 0.72)):
            x0 = p.w * xx
            pts2 = [(x0 + p.S(14) * math.sin(t * 1.5 + i + k * 0.6), p.h * 0.93 - k * p.S(30)) for k in range(8)]
            d.line(pts2, fill=TINTA, width=max(6, int(p.S(20))), joint="curve")
            d.line(pts2, fill=(60, 176, 120, 255), width=max(4, int(p.S(12))), joint="curve")


# ====================================================================== movimento dos ícones
def _ease_back(x: float, s: float = 1.7) -> float:
    x = max(0.0, min(1.0, x)) - 1
    return x * x * ((s + 1) * x + s) + 1


def _ease_out(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return 1 - (1 - x) ** 3


def _quique(x: float) -> float:
    """Cai e quica (0..1)."""
    x = max(0.0, min(1.0, x))
    n1, d1 = 7.5625, 2.75
    if x < 1 / d1:
        return n1 * x * x
    if x < 2 / d1:
        x -= 1.5 / d1
        return n1 * x * x + 0.75
    if x < 2.5 / d1:
        x -= 2.25 / d1
        return n1 * x * x + 0.9375
    x -= 2.625 / d1
    return n1 * x * x + 0.984375


def _posicoes(n: int, com_texto: bool, p: Palco = QUADRO_PADRAO, extra: float = 1.0) -> list[tuple[float, float, int]]:
    """(x, y, tamanho) de cada ícone, conforme quantos são."""
    if p.cheia:                                  # 2.2: tela cheia (em pé): maiores e em diagonal
        w, yc = p.w, p.Y(PH * 0.5)
        if n <= 1:
            return [(w / 2, yc, int(p.S(300) * extra))]
        if n == 2:
            return [(w * 0.28, yc - p.S(50), int(p.S(250) * extra)), (w * 0.72, yc + p.S(50), int(p.S(250) * extra))]
        if n == 3:
            return [(w * 0.22, yc + p.S(60), int(p.S(205) * extra)), (w * 0.5, yc - p.S(95), int(p.S(205) * extra)),
                    (w * 0.78, yc + p.S(60), int(p.S(205) * extra))]
        return [(w * 0.27, yc - p.S(120), int(p.S(180) * extra)), (w * 0.73, yc - p.S(60), int(p.S(180) * extra)),
                (w * 0.27, yc + p.S(150), int(p.S(180) * extra)), (w * 0.73, yc + p.S(210), int(p.S(180) * extra))]
    yc = PH * (0.42 if com_texto else 0.5)
    if n <= 1:
        base = [(PW / 2, yc, 300)]
    elif n == 2:
        base = [(PW * 0.3, yc, 250), (PW * 0.7, yc, 250)]
    elif n == 3:
        base = [(PW * 0.2, yc + 30, 210), (PW * 0.5, yc - 40, 210), (PW * 0.8, yc + 30, 210)]
    else:
        base = [(PW * 0.15, yc + 20, 180), (PW * 0.38, yc - 40, 180), (PW * 0.62, yc + 20, 180), (PW * 0.85, yc - 40, 180)]
    return [(p.X(x), p.Y(y), int(p.S(tam) * extra)) for x, y, tam in base]


# ---------------------------------------------------------------------- 3.3: planejador de espaço (item 9)
# Cada desenho ganha uma caixa que cobre todo o caminho dele durante a cena (cresce, cai, voa, gira...) e as
# caixas não se cruzam. Se não couber: os desenhos diminuem, vão para uma grade e, no fim, os maiores ficam atrás.
OBJETOS_FUNDO = {"casa", "predio", "montanha", "vulcao", "arvore", "navio", "terra", "lua", "sol", "planeta", "nuvem",
                 "gelo", "onda"}
SERES_FRENTE = {"pessoa", "cachorro", "peixe", "passaro", "dinossauro", "ovni"}
EFEITOS = {"raio", "explosao", "fogo", "meteoro", "chuva", "neve"}


def _envelope(it: Item) -> tuple[float, float, float, float]:
    """Quanto o desenho ocupa em volta do centro (esquerda, direita, cima, baixo), em múltiplos do tamanho."""
    a = it.acao
    h = 0.58                                         # metade do desenho + o quique da entrada
    if a == "crescer":
        h = 0.88
    elif a in ("explodir",):
        h = 0.78
    elif a == "girar":
        h = 0.72
    elif a in ("pulsar", "tremer"):
        h = 0.64
    if a == "derreter":
        return 0.72, 0.72, 0.58, 0.64
    return h, h, h, h


def depth(it: Item) -> int:
    """Ordem de desenho: objetos grandes atrás, seres na frente."""
    return 0 if it.icone in OBJETOS_FUNDO else (2 if it.icone in SERES_FRENTE else 1)


def planejar(cena: Cena2D, p: Palco, com_texto: bool, extra: float, alt_etiqueta: float = 0.0,
             mar: bool = False, topo_livre: float = 0.0, encaixe: dict | None = None
             ) -> tuple[list[tuple[float, float, int]], list[tuple[float, float, float, float]]]:
    """(x, y, tamanho) de cada desenho e a caixa reservada para ele (em pixels da tela), sem um cruzar o outro.
    3.8.3: `topo_livre` (pixels) = o alto da tela que fica para o título (os desenhos começam embaixo dele).
    3.9.1: `encaixe` = o que fica preso em outro desenho (na mão, na cabeça, em cima, dentro): não ganha um lugar
    próprio na grade (antes sobrava um buraco e os outros ficavam um em cima do outro); quem leva algo na cabeça
    ganha espaço em cima dela."""
    n = len(cena.itens)
    if n == 0:
        return [], []
    # a área livre (em coordenadas do quadro 920x660)
    if p.cheia:
        ax0, ax1, ay0, ay1 = PW * 0.03, PW * 0.97, -PH * 0.06, PH * 0.98
        if topo_livre:
            ay0 = max(ay0, (topo_livre - p.y0) / max(p.k, 1e-6))
    else:
        ax0, ax1 = PW * 0.03, PW * 0.97
        ay0 = PH * 0.04
        ay1 = PH - (alt_etiqueta / max(p.k, 1e-6) + 30 if com_texto and alt_etiqueta else (PH * 0.18 if com_texto else
                                                                                          PH * 0.04))
    if mar:
        ay0 += PH * 0.10
    base_tam = {1: 300, 2: 250, 3: 210}.get(n, 180)
    # quem orbita fica em volta do primeiro (não ganha caixa própria)
    orbita = [i for i, it in enumerate(cena.itens) if it.acao == "orbitar" and i > 0]
    # efeito ligado por seta a outro desenho ("raio -> casa"): encosta nele (encontro pedido)
    gruda: dict[int, int] = {}
    for a, b in cena.setas:
        if a < n and b < n and cena.itens[a].icone in EFEITOS and a not in orbita and b not in orbita:
            gruda[a] = b
    presos = {a: b for a, (b, _tp) in (encaixe or {}).items() if a < n and b < n and a != b}
    na_cabeca = {b for a, (b, tp) in (encaixe or {}).items() if tp == "cabeca" and b < n}
    livres = [i for i in range(n) if i not in orbita and i not in gruda and i not in presos]
    voa = [i for i in livres if cena.itens[i].acao == "voar"]
    resto = [i for i in livres if i not in voa]
    vertical = any(cena.itens[i].acao in ("cair", "subir") for i in resto)
    caixas_q: dict[int, tuple[float, float, float, float]] = {}
    # 2) os outros em linhas: uma linha só se alguém cai ou sobe (cada um na sua coluna); a multidão ganha uma
    #    linha inteira embaixo; 3 desenhos em triângulo (o principal em cima); 4 numa grade 2 x 2
    linhas_q: list[list[int]] = []
    if resto:
        m = len(resto)
        multidao = [i for i in resto if cena.itens[i].qtd > 1]
        if vertical or m <= 2:
            linhas_q = [resto]
        elif multidao and m >= 2:
            outros = [i for i in resto if i not in multidao]
            linhas_q = [outros, multidao] if outros else [multidao]
        elif m == 3:
            linhas_q = [resto[:1], resto[1:]]
        else:
            linhas_q = [resto[:2], resto[2:4]]
    # 1) quem voa atravessa a tela: uma faixa só para ele, no alto
    y_topo = ay0
    if voa:
        alt_faixa = (ay1 - ay0) * (0.30 if resto else 1.0) / len(voa)
        for k, i in enumerate(voa):
            caixas_q[i] = (ax0, y_topo + k * alt_faixa, ax1, y_topo + (k + 1) * alt_faixa)
        y_topo += alt_faixa * len(voa)
    if resto:
        ch = (ay1 - y_topo) / len(linhas_q)
        for l, lin in enumerate(linhas_q):
            cw = (ax1 - ax0) / max(1, len(lin))
            for c, i in enumerate(lin):
                caixas_q[i] = (ax0 + c * cw, y_topo + l * ch, ax0 + (c + 1) * cw, y_topo + (l + 1) * ch)
    # tamanho de cada um: o maior que cabe na caixa com o caminho todo (sem passar do tamanho de antes)
    pos: dict[int, tuple[float, float, int]] = {}
    caixas: dict[int, tuple[float, float, float, float]] = {}
    folga = 10.0
    for i, (x0, y0, x1, y1) in caixas_q.items():
        it = cena.itens[i]
        el, er, eu, ed = _envelope(it)
        extra_orb = 0.0
        if i == 0 and orbita:
            extra_orb = 1.0                             # a órbita precisa de espaço em volta
        if i in gruda.values():
            eu += 0.9                                  # o efeito encosta por cima
        if i in na_cabeca:
            eu += 0.55                                 # 3.9.1: a emoção fica em cima da cabeça
        if any(b == i for b in presos.values()):
            el, er = el + 0.12, er + 0.12              # 3.9.1: o que ele segura ou tem do lado
        if it.qtd > 1:
            tam_q = min(x1 - x0, y1 - y0) - 2 * folga
            cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        else:
            larg_util, alt_util = (x1 - x0) - 2 * folga, (y1 - y0) - 2 * folga
            if it.acao in ("cair", "subir"):
                alt_util = (y1 - y0) - 2 * folga       # cai/sobe dentro da própria coluna
            tam_q = min(base_tam * extra, larg_util / (el + er + 2.2 * extra_orb),
                        alt_util / (eu + ed + 1.0 * extra_orb))
            cx = (x0 + x1) / 2
            cy = (y0 + y1) / 2 + (eu - ed) * tam_q / 2
            if it.acao in ("cair",):
                cy = y1 - folga - ed * tam_q             # cai até o chão da coluna
        tam_q = max(60.0, tam_q)
        pos[i] = (p.X(cx), p.Y(cy), int(p.S(tam_q)))
        caixas[i] = (p.X(x0), p.Y(y0), p.X(x1), p.Y(y1))
    # o efeito grudado: em cima do alvo, encostando
    for a, b in gruda.items():
        bx, by, bt = pos.get(b, (p.X(PW / 2), p.Y(PH / 2), int(p.S(base_tam))))
        ta = int(bt * 0.62)
        pos[a] = (bx, by - bt * 0.5 - ta * 0.42, ta)
        caixas[a] = caixas.get(b, (0, 0, 0, 0))
    for i in orbita:                                    # quem orbita: o tamanho da órbita, em volta do primeiro
        bx, by, bt = pos.get(0, (p.X(PW / 2), p.Y(PH / 2), int(p.S(base_tam))))
        pos[i] = (bx, by, bt)
        caixas[i] = caixas.get(0, (0, 0, 0, 0))
    for a, b in presos.items():                         # 3.9.1: no lugar do dono (o encaixe põe no ponto certo)
        if a not in pos:
            pos[a] = pos.get(b, (p.X(PW / 2), p.Y(PH / 2), int(p.S(base_tam))))
            caixas[a] = caixas.get(b, (0, 0, 0, 0))
    for i in range(n):
        if i not in pos:
            pos[i] = (p.X(PW / 2), p.Y(PH / 2), int(p.S(base_tam)))
            caixas[i] = (0, 0, 0, 0)
    return [pos[i] for i in range(n)], [caixas[i] for i in range(n)]


@dataclass
class _Particula:
    x: float
    y: float
    vx: float
    vy: float
    r: float
    cor: tuple
    t0: float
    vida: float


class Painel:
    """Desenha o quadro de uma cena em qualquer instante t (segundos desde o começo da cena)."""

    def __init__(self, cena: Cena2D, dur: float, acento: tuple = (168, 85, 247), semente: int = 1,
                 fonte: Path | None = None, entrada: bool = True, palco: Palco | None = None,
                 palavras: list | None = None, camera: bool = False, fala: str = "",
                 anterior: "Painel | None" = None, semente_fundo: int | None = None, t0_fundo: float = 0.0,
                 topo_livre: float = 0.0, lim_plaquinha: float = 0.0):
        """3.8: `anterior` = a montagem de antes no mesmo lugar: o que continua desliza para o lugar novo, o que sai
        vai embora aos poucos e só o que é novo entra. `semente_fundo` e `t0_fundo` deixam o fundo igual e as partes
        que se mexem (nuvens, bolhas) continuando de uma fala para a outra."""
        self.camera = camera                             # 3.3: zoom/deslize leve até o que está sendo falado
        self.segunda: Painel | None = None
        self.t_troca = 0.0
        cena, self.treme_fundo = _sem_os_do_fundo(cena)  # 3.9: o prédio da cidade é o fundo (que treme, se for o caso)
        sem_segunda = False
        self.anterior = anterior if (anterior is not None and anterior.cena.cenario == cena.cenario
                                     and TRANSICAO_SUAVE[0]) else None
        self.t0_fundo = float(t0_fundo or 0.0)
        self.semente_fundo = (semente_fundo if semente_fundo is not None else
                              (self.anterior.semente_fundo if self.anterior is not None else semente))
        if cena.itens2:                                  # 3.3: mais de 4 coisas: troca de composição no meio
            pal = palavras or []
            t_ = None
            for it in cena.itens2:
                ch = sorted({sin[:6] for sin, c_ in _T_ICONES if c_ == it.icone and " " not in sin and len(sin) >= 3})
                tq = _tempo_fala(pal, ch, 0.0) if pal else None
                if tq is not None:
                    t_ = tq if t_ is None else min(t_, tq)
            # 3.9: a 1ª montagem fica pelo menos uns 2 s (ou 40% da fala) na tela: trocar logo depois de aparecer
            # parecia coisa surgindo e sumindo; numa fala curta, não troca (fica só a montagem da cena)
            minimo = max(1.8, 0.4 * dur)
            self.t_troca = max(minimo, min(dur - 1.2, (t_ - 0.15) if t_ is not None else dur / 2))
            sem_segunda = self.t_troca > dur - 1.2
        self.cena, self.dur, self.acento = cena, max(0.5, dur), tuple(acento)
        self.semente = semente
        self.entrada = entrada
        self.p = palco or QUADRO_PADRAO
        extra = EXTRA_TELA_CHEIA if self.p.cheia else 1.0
        self.esc = self.p.k * extra                    # tamanho dos detalhes (partículas, órbitas...)
        usar_fonte(fonte)
        self.base = base_cenario(cena.cenario, self.acento, self.semente_fundo, self.p,
                                 tuple(sorted({it.icone for it in cena.itens})))
        com_texto = bool(cena.texto) and not self.p.cheia
        # na tela cheia a legenda já mostra a palavra: sem etiqueta
        self.etiqueta = _etiqueta(cena.texto, fonte) if com_texto else None
        # 3.3: cada desenho com a sua caixa, sem um em cima do outro (no mar, mais baixos: meio dentro da água)
        self.topo_livre = float(topo_livre or 0.0)       # 3.8.3: o alto fica para o título (recapitulação)
        self.lim_plaquinha = float(lim_plaquinha or 0.0)  # 3.8.3: até onde a plaquinha desce (acima da legenda)
        self.encaixe = encaixes_da_cena(cena, fala) if (self.p.cheia and ENCAIXAR[0]) else {}   # 3.8
        self.pos, self.caixas = planejar(cena, self.p, com_texto, extra,
                                         self.etiqueta.height if self.etiqueta is not None else 0.0,
                                         mar=cena.cenario == "mar", topo_livre=self.topo_livre,
                                         encaixe=self.encaixe)                 # 3.9.1: sem buraco na grade
        self.gruda = {a for a, b in cena.setas if a < len(cena.itens) and cena.itens[a].icone in EFEITOS}
        self.jeitos = [self._jeito(it) for it in cena.itens]       # 3.7: como cada coisa entra e se mexe
        for a in self.encaixe:
            if a < len(self.jeitos):
                self.jeitos[a] = "ideia"                  # 3.8: quem encaixa aparece no lugar dele
        self.no_chao: set[int] = set()
        self._topos: dict[int, float] = {}
        self._feito: dict[int, tuple] = {}
        self._mao_atual: dict[int, tuple] = {}
        self._larg: dict[int, float] = {}
        self._pessoa_info: dict[int, tuple] = {}
        self.fila: dict[int, int] = {}                  # 3.9: a multidão em pé no chão, uma do lado da outra
        if ANIMAR[0] and self.p.cheia and entrada:
            self._arrumar_animacao()
        if self.encaixe:
            self._aplicar_encaixes()
        self.ordem = self._ordem_de_desenho()
        self.parts: list[_Particula] = []
        self.rnd = random.Random(semente * 7 + 3)
        self._estouros: set[int] = set()
        self.t_item, self.t_acao = self._tempos(palavras or [])
        self.fala = fala or ""
        self.rels = self._relacoes(palavras or []) if ACOES_VIVAS[0] else []     # 3.7: o que acontece entre as coisas
        self.sem_entrada = {b for _a, b, tipo, _tv in self.rels if tipo == "solta"}
        self.vem_de: dict[int, tuple] = {}             # 3.8: o que continua da montagem de antes (de onde vem)
        self.saem: list[int] = []                      # 3.8: o que estava antes e sai agora
        if self.anterior is not None:
            self._continuar_de(self.anterior)
            if self.saem:                                # 3.9: o novo só aparece quando o que sai já quase foi embora
                self.t_item = [v if (i in self.vem_de or v < -1) else max(v, ENTRA_DEPOIS)
                               for i, v in enumerate(self.t_item)]
        self.t_corte = self.dur                          # 3.8: até quando esta montagem fica na tela
        if cena.itens2 and not sem_segunda and self.t_troca < dur - 0.6:   # 3.3: a 2ª composição (3.8: continuando)
            self.t_corte = self.t_troca
            c2 = Cena2D(cena.cenario, list(cena.itens2), cena.texto)
            self.segunda = Painel(c2, dur - self.t_troca, acento, semente + 101, fonte, True, palco,
                                  [(a - self.t_troca, b - self.t_troca, w) for a, b, w in (palavras or [])],
                                  camera, fala, anterior=self, semente_fundo=self.semente_fundo,
                                  t0_fundo=self.t0_fundo + self.t_troca, topo_livre=self.topo_livre,
                                  lim_plaquinha=self.lim_plaquinha)
        # 3.3: a fala conta passos ("primeiro... depois... no fim"): cada desenho ganha o número do passo
        marcas = re.findall(r"(?i)\b(primeir[oa]|depois|em seguida|ent[aã]o|por fim|no fim|no final|por [uú]ltimo|"
                            r"segund[oa]|terceir[oa])\b", fala or "")
        self.passos = len(marcas) >= 2 and len(cena.itens) >= 2

    def _personagem(self, i: int) -> bool:
        """3.8.1: o desenho é um personagem das Histórias (gente ou o cachorro/gato), que já se mexe sozinho."""
        if i >= len(self.cena.itens) or not PESSOAS_VIVAS[0]:
            return False
        it = self.cena.itens[i]
        return self._gente(it) or it.icone in ("cachorro", "gato")

    def _gente(self, it: Item) -> bool:
        return it.icone == "pessoa" or (it.icone == "hospital" and (self.cena.cenario == "hospital"
                                                                    or _sa(it.rotulo) in _GENTE_DO_HOSPITAL))

    def _jeito(self, it: Item) -> str:
        """3.7: anda, roda, voa, nada, ceu, brota, objeto (cai e quica) ou ideia (aparece no ar, como antes)."""
        if not ANIMAR[0] or it.qtd > 1:
            return "ideia"
        ic = it.icone
        tem_chao = self.cena.cenario in CHAO_DO_CENARIO
        if self._gente(it) or ic in _ANDAM:
            return "anda"
        if ic in _RODAM:
            return "roda"
        if ic in _VOAM:
            return "voa"
        if ic in _NADAM:
            return "nada"
        if ic in _DO_CEU:
            return "ceu" if tem_chao else "ideia"
        if ic in _BROTAM:
            return "brota" if tem_chao else "ideia"
        if ic in _IDEIAS or not tem_chao:
            return "ideia"
        return "objeto"

    def _arrumar_animacao(self) -> None:
        """3.7: quem anda, roda, brota ou é objeto fica no chão do lugar (lado a lado, sem um em cima do outro); as
        coisas do céu sobem para o céu; as ideias ficam no ar, acima de quem está no chão."""
        chao = CHAO_DO_CENARIO.get(self.cena.cenario)
        if not chao:
            return
        w, h = self.p.w, self.p.h
        ychao = h * chao
        self.y_chao = ychao
        terra = [i for i, j in enumerate(self.jeitos) if j in ("anda", "roda", "brota", "objeto")
                 and self.cena.itens[i].acao not in ("voar", "orbitar") and i not in getattr(self, "encaixe", {})]
        for i, it in enumerate(self.cena.itens):           # 3.9: a multidão (gente, bicho) fica em pé no chão, em fila
            if it.qtd > 1 and (self._gente(it) or it.icone in _ANDAM) and it.acao not in ("voar", "orbitar") \
                    and i not in terra:
                terra.append(i)
                self.fila[i] = min(5, max(2, it.qtd))
        for a, (b, tipo) in getattr(self, "encaixe", {}).items():     # 3.8: a coisa que segura outra vai ao chão
            if tipo in ("embaixo", "em_cima", "dentro", "lado") and b not in terra and b < len(self.jeitos) and \
                    self.cena.itens[b].acao not in ("voar", "orbitar") and self.jeitos[b] in ("objeto", "ideia") and \
                    self.cena.itens[b].icone in RECIPIENTES:
                terra.append(b)
        n = len(terra)
        self.atras_do_balcao: set[int] = set()
        # 3.9: cada um ganha um pedaço do chão do tamanho dele (a fila da multidão ocupa mais) e nada fica gigante
        peso = {i: (self.fila[i] * 0.55 if i in self.fila else 1.0) for i in terra}
        total = sum(peso.values()) + 0.5
        ja_foi = 0.25
        for k, i in enumerate(sorted(terra, key=lambda i: self.pos[i][0])):
            x, y, tam = self.pos[i]
            vaga = w * peso[i] / total
            cx_ = w * (ja_foi + peso[i] / 2) / total
            ja_foi += peso[i]
            if i in self.fila:                            # o tamanho de cada pessoa da fila
                tam = int(min(tam, vaga * 1.05 / (self.fila[i] * 0.6), w * 0.72 / (self.fila[i] * 0.6), h * 0.17))
            else:
                tam = int(min(tam * (1.15 if n <= 2 else 1.1 if n == 3 else 1.05), vaga * 1.3, w * 0.40))
            pe = ychao
            if self.cena.cenario in BALCAO and self.jeitos[i] == "anda":   # 3.8: atrás do balcão (pernas escondidas)
                pe = ychao + tam * 0.28
                self.atras_do_balcao.add(i)
            self.pos[i] = (cx_, pe - tam * 0.40, tam)
            self.no_chao.add(i)
        topo_terra = min((self.pos[i][1] - self.pos[i][2] * 0.6 for i in terra), default=h)
        for i, j in enumerate(self.jeitos):
            if i in self.no_chao:
                continue
            x, y, tam = self.pos[i]
            if j == "ceu":
                self.pos[i] = (x, min(y, h * 0.27), tam)
            elif terra and y + tam * 0.5 > topo_terra - 30:     # 3.9: com uma folga (a câmera chega perto)
                self.pos[i] = (x, max(tam * 0.6, topo_terra - 30 - tam * 0.5), tam)

    def _aplicar_encaixes(self) -> None:
        """3.8: põe cada coisa encaixada no lugar dela em relação à outra (o fogo embaixo da panela, o medidor em cima,
        o ovo dentro, a lanterna na mão)."""
        ychao = getattr(self, "y_chao", None)
        em_cima: dict[int, int] = {}
        ordem_tipos = {"embaixo": 0, "lado": 1, "em_cima": 2, "dentro": 2, "na_mao": 3, "cabeca": 3}
        for a, (b, tipo) in sorted(self.encaixe.items(), key=lambda kv: ordem_tipos.get(kv[1][1], 9)):
            if a >= len(self.pos) or b >= len(self.pos):
                continue
            ax, ay, at = self.pos[a]
            bx, by, bt = self.pos[b]
            if tipo == "embaixo":
                if b in self.no_chao and ychao is not None:      # a pilha (fogo + panela) não passa da metade da tela
                    bt = int(bt * 0.8)
                at = int(min(at, bt * 0.75))
                if b in self.no_chao and ychao is not None:      # no chão: o fogo fica no chão e a panela em cima dele
                    ay = ychao - at * 0.40
                    by = ay - at * 0.40 - bt * 0.36
                    self.pos[b] = (bx, by, bt)
                    self.no_chao.discard(b)
                    self.no_chao.add(a)
                else:
                    ay = by + bt * 0.40 + at * 0.36
                self.pos[a] = (bx, ay, at)
            elif tipo == "em_cima":
                k = em_cima.get(b, 0)
                em_cima[b] = k + 1
                at = int(min(at, bt * (0.5 if self.cena.itens[a].icone in MEDIDORES else 0.72)))
                desvio = (0.0, 0.36, -0.36)[k % 3] * bt
                if self.cena.itens[a].icone in MEDIDORES and k == 0 and \
                        any(self.cena.itens[o].icone in VAPORES and v == (b, "em_cima") for o, v in self.encaixe.items()):
                    desvio = 0.36 * bt                    # o medidor de lado; o vapor no meio
                self.pos[a] = (bx + desvio, by - bt * 0.38 - at * 0.34, at)
                self.no_chao.discard(a)
            elif tipo == "dentro":
                self.pos[a] = (bx, by + bt * 0.02, int(bt * 0.45))
                self.no_chao.discard(a)
            elif tipo == "lado":
                lado = 1 if bx < self.p.w / 2 else -1
                ax = bx + lado * (bt + at) * 0.46
                ay = (ychao - at * 0.40) if (b in self.no_chao and ychao is not None) else by
                self.pos[a] = (ax, ay, at)
                if b in self.no_chao:
                    self.no_chao.add(a)
            elif tipo in ("na_mao", "cabeca"):
                self.pos[a] = (bx, by, int(min(at, bt * (0.42 if tipo == "na_mao" else 0.4))))
                self.no_chao.discard(a)

    def _grupo_encaixe(self, i: int) -> list[int]:
        """3.8: as coisas ligadas a `i` pelo encaixe (o fogo, a panela e o medidor), em ordem."""
        enc = getattr(self, "encaixe", {})
        if not enc:
            return [i]
        grupo, mudou = {i}, True
        while mudou:
            mudou = False
            for a, (b, _t) in enc.items():
                if (a in grupo) != (b in grupo):
                    grupo |= {a, b}
                    mudou = True
        return sorted(grupo)

    def _ordem_de_desenho(self) -> list[int]:
        """3.8: grandes atrás e seres na frente (3.3); o que fica embaixo vem antes da coisa e o que fica em cima,
        dentro ou na mão vem depois."""
        chave = {i: (depth(it), float(i)) for i, it in enumerate(self.cena.itens)}
        for _ in range(2):
            for a, (b, tipo) in self.encaixe.items():
                if a in chave and b in chave:
                    chave[a] = (chave[b][0], chave[b][1] + (-0.5 if tipo == "embaixo" else 0.5))
        return sorted(chave, key=lambda i: chave[i])

    def _continuar_de(self, ant: "Painel") -> None:
        """3.8: o que estava na montagem de antes e continua nesta sai de onde estava e desliza até o lugar novo (sem
        entrar de novo); o que só estava antes vai embora aos poucos."""
        t_fim = max(0.0, float(getattr(ant, "t_corte", ant.dur)))
        parados = ("entrar", "flutuar", "pulsar", "girar", "crescer", "encolher", "tremer", "acender", "apagar",
                   "congelar", "esquentar", "parar", "cair")
        fim: dict[str, tuple] = {}
        for j, it in enumerate(ant.cena.itens):
            if it.acao not in parados or it.qtd > 1:
                continue
            x, y, tam = ant._onde(j, t_fim)
            if tam > 0:
                fim.setdefault(it.icone, (j, x, y, tam))
        usados = set()
        for i, it in enumerate(self.cena.itens):
            v = fim.get(it.icone)
            if v is not None and it.qtd <= 1 and v[0] not in usados:
                usados.add(v[0])
                self.vem_de[i] = v[1:]
                if i < len(self.t_item):
                    self.t_item[i] = -5.0                # já está na tela (sem entrar, com o nome já escrito)
        self.saem = [j for _ic, (j, *_r) in fim.items() if j not in usados]

    def _desenhar_saindo(self, im: Image.Image, t: float) -> None:
        """3.8: o que só estava na montagem de antes vai embora aos poucos (some e diminui; quem anda sai andando)."""
        ant = self.anterior
        if ant is None or not self.saem or t >= SAIDA_TROCA:
            return
        q = _suave(t / SAIDA_TROCA)                      # 3.9: mais rápido (o novo só entra depois)
        camada = Image.new("RGBA", im.size, (0, 0, 0, 0))
        t_ant = float(getattr(ant, "t_corte", ant.dur)) + t
        for j in self.saem:
            x, y, tam = ant._onde(j, t_ant)
            if tam <= 0:
                continue
            jeito = ant.jeitos[j] if j < len(ant.jeitos) else "ideia"
            if jeito in ("anda", "roda", "nada"):
                x += (1 if x > self.p.w / 2 else -1) * q * self.p.w * 0.55
            else:
                y += q * tam * 0.25
                tam = max(1, int(tam * (1 - 0.35 * q)))
            try:
                ant._item(camada, ant.cena.itens[j], j, x, y, tam, t_ant)
            except Exception:  # noqa: BLE001 — sem a saída, o resto da cena continua
                continue
        a = camada.getchannel("A").point(lambda v: int(v * (1 - q)))
        camada.putalpha(a)
        im.alpha_composite(camada) if im.mode == "RGBA" else im.paste(camada, (0, 0), camada)

    def _entrada(self, jeito: str, u: float, x: float, y: float, tam: int, i: int) -> tuple[float, float, float, float]:
        """3.7: (x, y, escala, inclinação) da coisa entrando, `u` segundos depois da hora dela."""
        w, h = self.p.w, self.p.h
        if jeito in ("anda", "roda", "nada"):
            dur = {"anda": 1.0, "roda": 0.75, "nada": 1.1}[jeito]
            lado = -1 if (jeito != "anda" or x < w / 2) else 1     # carro e peixe vêm da esquerda (o desenho olha
            borda = -tam * 0.7 if lado < 0 else w + tam * 0.7      # para a direita); gente vem do lado mais perto
            p = _ease_out(u / dur) if jeito == "roda" else _suave(u / dur)
            nx, ny = borda + (x - borda) * p, y
            if jeito == "anda" and p < 1 and not self._personagem(i):
                ny -= abs(math.sin(u * 9)) * tam * 0.03          # 3.8.1: o personagem desenhado já anda sozinho
            elif jeito == "nada":
                ny += math.sin(u * 4 + i) * tam * 0.12 * (1 - p)
            return nx, ny, 1.0, (-4.0 * (1 - p) if jeito == "roda" and p < 1 else 0.0)
        if jeito == "voa":
            p = _suave(u / 1.1)
            lado = -1 if x < w / 2 else 1
            sx, sy = (-tam if lado < 0 else w + tam), y - h * 0.18
            return (sx + (x - sx) * p, sy + (y - sy) * p + math.sin(p * math.pi * 2) * tam * 0.15, 1.0,
                    8.0 * (1 - p) * -lado)
        if jeito == "ceu":
            p = _ease_out(u / 0.9)
            return x, -tam + (y + tam) * p, 1.0, 0.0
        if jeito == "brota":
            e = _ease_back(u / 0.7)
            return x, y + tam * 0.40 * (1 - e), max(0.0, e), 0.0       # cresce a partir do chão
        p = _suave(u / 0.5)                                           # objeto: pousa no lugar (3.8.1: suave)
        e = 0.7 + 0.3 * _ease_back(u / 0.5, 1.2)
        return x, y - (1 - p) * tam * 0.18, max(0.0, e if u > 0 else 0.0), 0.0

    def _parado(self, jeito: str, u: float, i: int) -> tuple[float, float, float]:
        """3.7: (dx, dy, inclinação) de quem já entrou: a pessoa respira, o carro treme, o pássaro plana..."""
        e = self.esc
        if jeito == "anda":                              # 3.8.1: o personagem respira sozinho (sem balançar inteiro)
            if self._personagem(i):
                return 0.0, 0.0, 0.0
            return 0.0, -abs(math.sin(u * 3.2 + i)) * 4 * e, 0.8 * math.sin(u * 1.6 + i)
        if jeito == "roda":
            return 0.0, 1.2 * e * math.sin(u * 12 + i), 0.0
        if jeito == "voa":
            return 10 * e * math.sin(u * 1.1 + i), 14 * e * math.sin(u * 2.6 + i), 4 * math.sin(u * 2.0 + i)
        if jeito == "nada":
            return 14 * e * math.sin(u * 1.3 + i), 9 * e * math.sin(u * 2.1 + i), 5 * math.sin(u * 2.1 + i)
        if jeito == "ceu":
            return 0.0, 6 * e * math.sin(u * 1.2 + i), 0.0
        if jeito == "brota":
            return 0.0, 0.0, 1.5 * math.sin(u * 1.4 + i)
        if jeito == "objeto":
            return 0.0, 0.0, 0.0
        return 0.0, 7 * math.sin(u * 2.0 + i), 1.5 * math.sin(u * 1.4 + i)

    def _tempos(self, palavras: list) -> tuple[list[float], list[float | None]]:
        """3.2: cada desenho entra quando a fala diz o nome dele, e o que ele faz (some, explode, cai...) acontece
        quando a fala diz o verbo. Sem a fala (ou sem achar a palavra), o jeito de antes."""
        t_it: list[float] = []
        t_ac: list[float | None] = []
        ult = 0.0
        for i, it in enumerate(self.cena.itens):
            padrao = 0.08 + 0.14 * i
            chaves = sorted({sin[:6] for sin, ch in _T_ICONES if ch == it.icone and " " not in sin and len(sin) >= 3}
                            | ({"pessoa", "gente", "popula"} if it.icone == "pessoa" else set()))
            tq = _tempo_fala(palavras, chaves, ult) if palavras and self.entrada else None
            if tq is None:
                t0 = max(padrao, (t_it[-1] + 0.14) if t_it else padrao)
            else:
                t0 = max(0.05, tq - 0.12)
                if i == 0:
                    t0 = min(t0, 0.6)                    # o primeiro desenho não demora para aparecer
                ult = tq + 0.05
            t0 = min(t0, max(0.05, self.dur - 0.6))
            t_it.append(t0)
            ac = None
            if it.acao not in ("entrar", "flutuar") and palavras:
                verbos = sorted({sin[:5] for sin, ch in _T_ACOES if ch == it.acao and " " not in sin and len(sin) >= 3})
                tv = _tempo_fala(palavras, verbos, t0 - 0.3)
                if tv is not None:
                    ac = max(t0 + 0.3, tv - 0.05)
            t_ac.append(ac)
        return t_it, t_ac

    def _relacoes(self, palavras: list) -> list[tuple[int, int, str, float]]:
        """3.7: a hora de cada ação entre as coisas (quando a fala diz o verbo) e quem entra junto com ela."""
        out = []
        n = len(self.cena.itens)
        livre: dict[int, float] = {}                 # quando cada coisa termina a ação anterior (uma depois da outra)
        dura = {"vai": 0.95, "vira": 0.65, "solta": 0.85, "bate": 1.0, "come": 0.75, "empurra": 1.0}
        for a, b, tipo, verbo in getattr(self.cena, "relacoes", []) or []:
            if a >= n or b >= n or a == b or a >= len(self.t_item) or b >= len(self.t_item):
                continue
            base = (self.t_item[a] if tipo == "solta" else max(self.t_item[a], self.t_item[b])) + 0.45
            tv = _tempo_fala(palavras, [_sa(verbo)[:5]], max(0.0, base - 0.6)) if palavras and verbo else None
            if tv is None:
                tv = max(base, self.dur * 0.4)
            mover = {"vai": a, "vira": a, "solta": b, "bate": a, "come": b, "empurra": a}.get(tipo, a)
            tv = max(tv, livre.get(mover, 0.0), livre.get(a, 0.0) if tipo == "solta" else 0.0)
            tv = min(max(tv, base - 0.2), max(0.35, self.dur - 1.0))
            livre[mover] = tv + dura.get(tipo, 0.9)
            if tipo == "solta":                     # o que sai de dentro aparece na hora em que sai
                self.t_item[b] = max(self.t_item[a] + 0.25, tv - 0.05)
            elif tipo == "vira":                    # o que a coisa vira aparece quando ela chega
                self.t_item[b] = max(self.t_item[b], tv + 0.5)
            out.append((a, b, tipo, tv))
        return out

    def _onde(self, i: int, t: float) -> tuple[float, float, int]:
        """3.7: onde o desenho i está agora (a posição dele, ou no caminho de uma ação); tamanho 0 = sumiu.
        3.8: o que continua da montagem de antes desliza até o lugar novo; o que está na mão ou em cima da cabeça
        de alguém acompanha essa pessoa."""
        x, y, tam = self.pos[i]
        enc = getattr(self, "encaixe", {}).get(i)
        if enc is not None and enc[1] in ("na_mao", "cabeca"):
            b, tipo = enc
            if tipo == "na_mao":
                v = self._mao_atual.get(b)
                if v is None or abs(v[2] - t) > 1e-6:
                    return x, y, 0                            # a pessoa ainda não apareceu neste quadro
                return v[0] + tam * 0.22, v[1] - tam * 0.08, tam   # 3.8.1: a mão pega no lado do objeto
            v = self._feito.get(b)
            if v is None or abs(v[2] - t) > 1e-6:
                return x, y, 0
            topo = self._topos.get(b, v[1] - tam)
            return v[0], topo - tam * 0.55 + 8 * math.sin(t * 2.4), tam
        vd = getattr(self, "vem_de", {}).get(i)
        if vd is not None:
            q = _suave(max(0.0, t) / DESLIZE)
            x, y = vd[0] + (x - vd[0]) * q, vd[1] + (y - vd[1]) * q
            if abs(tam - vd[2]) <= vd[2] * 0.35:               # 3.8.1: o mesmo tamanho de antes (sem encolher)
                y += (tam - vd[2]) * 0.40 * q if i in self.no_chao else 0.0
                tam = vd[2]
            else:
                tam = int(vd[2] + (tam - vd[2]) * q)
        k = 1.0
        for a, b, tipo, tv in getattr(self, "rels", []):
            if i not in (a, b) or t < tv - 0.05:
                continue
            ax, ay, at = self.pos[a]
            bx, by, bt = self.pos[b]
            if tipo == "vai" and i == a:
                p = _suave((t - tv) / 0.9)
                fx = min(max(bx + bt * 0.34, at * 0.4), self.p.w - at * 0.4)
                fy = by - bt * 0.3
                x, y = ax + (fx - ax) * p, ay + (fy - ay) * p - math.sin(p * math.pi) * max(at, bt) * 0.45
                tam = int(at * (1 - 0.3 * p))
            elif tipo == "vira" and i == a:
                p = _suave((t - tv) / 0.6)
                x, y = ax + (bx - ax) * p, ay + (by - ay) * p
                k = 1 - p
            elif tipo == "solta" and i == b:
                p = _suave((t - tv) / 0.8)
                x, y = ax + (bx - ax) * p, ay + (by - ay) * p - math.sin(p * math.pi) * at * 0.3
                tam = int(bt * (0.35 + 0.65 * p))
            elif tipo == "bate" and i == a:
                ida = min(1.0, max(0.0, (t - tv) / 0.4)) ** 2
                p = ida * (1 - 0.75 * _suave((t - tv - 0.45) / 0.5))
                x, y = ax + (bx - ax) * p * 0.8, ay + (by - ay) * p * 0.8
            elif tipo == "bate" and i == b and tv + 0.4 <= t <= tv + 1.0:
                x += 14 * self.esc * math.sin(t * 70) * (1 - (t - tv - 0.4) / 0.6)
            elif tipo == "come" and i == b:
                p = _suave((t - tv) / 0.7)
                x, y = bx + (ax - bx) * p, by + (ay - by) * p
                k = 1 - p
            elif tipo == "empurra" and i == a:
                p = _suave((t - tv) / 0.35) * (1 - _suave((t - tv - 0.5) / 0.5))
                x, y = ax + (bx - ax) * 0.4 * p, ay + (by - ay) * 0.4 * p
            elif tipo == "empurra" and i == b:
                q = _suave((t - tv - 0.3) / 0.6)
                x, y = bx + (bx - ax) * 0.25 * q, by + (by - ay) * 0.25 * q
        return x, y, (int(tam * k) if k > 0.03 else 0)

    def _efeitos_relacoes(self, im: Image.Image, t: float) -> None:
        """3.7: o rastro de quem está indo e o estouro de quem bate, vira ou é engolido."""
        d = ImageDraw.Draw(im, "RGBA")
        for a, b, tipo, tv in getattr(self, "rels", []):
            mover = {"vai": a, "solta": b, "bate": a}.get(tipo)
            if mover is not None and tv < t < tv + 0.95:
                for k in range(1, 7):
                    xk, yk, tk = self._onde(mover, t - 0.05 * k)
                    r = max(2.0, 7 * self.esc * (1 - k / 7))
                    d.ellipse([xk - r, yk - r, xk + r, yk + r], fill=self.acento + (int(150 * (1 - k / 7)),))
            chave = (a, b, tipo)
            if tipo == "bate" and t >= tv + 0.4 and chave not in self._estouros:
                self._estouros.add(chave)
                bx, by, _bt = self.pos[b]
                self._puff(bx, by, t, [(255, 214, 64), (255, 140, 40), (255, 255, 255)], 22, 320)
            elif tipo == "vira" and t >= tv + 0.5 and chave not in self._estouros:
                self._estouros.add(chave)
                bx, by, _bt = self.pos[b]
                self._puff(bx, by, t, [(255, 255, 255), (200, 230, 255), self.acento], 16, 220)
            elif tipo == "come" and t >= tv + 0.65 and chave not in self._estouros:
                self._estouros.add(chave)
                ax, ay, _at = self.pos[a]
                self._puff(ax, ay, t, [(255, 255, 255), (220, 220, 230)], 10, 160)

    def _bicho(self, tipo: str, tam: int, t: float, i: int, andando: bool, da_esquerda: bool) -> Image.Image | None:
        """3.7: o cachorro e o gato das Histórias (andando quando entram, abanando o rabo parados)."""
        try:
            import fabrica_historias as FH
            sf = _sa(self.fala or "")
            expr = FH._palavra(sf, FH.SIN_EXPR) or "feliz"
            pose = "anda" if andando else ("abana" if tipo == "cachorro" else "parado")
            return FH.personagem(tipo, (self.semente + i) % 3, expr, pose, int(t * 8) % 16, "",
                                 andando and not da_esquerda, max(40, int(tam * 0.95)))
        except Exception:  # noqa: BLE001
            return None

    def _pessoa(self, tam: int, t: float, i: int = 0, rotulo: str = "", andando: bool = False,
                segura: bool = False) -> Image.Image | None:
        """3.7: a "pessoa" da cena é um personagem de verdade (o das Histórias), com a cara e a pose da fala. Cada
        pessoa da cena é um personagem diferente; "médica"/"médico" escolhem mulher/homem."""
        try:
            import fabrica_historias as FH
            jeitos = self.__dict__.setdefault("_jeitos_pessoa", {})
            if i not in jeitos:
                sf = _sa(self.fala or "")
                r = _sa(rotulo or "")
                usados = {v[0] for v in jeitos.values()}
                tipo = "moca" if r in _GENTE_F else ("jovem" if r in _GENTE_M else "")
                if not tipo:
                    tipo = next((tp for w, tp in _TIPO_DA_FALA if w in sf + " " and tp not in usados), "")
                if not tipo or tipo in usados:
                    livres = [x for x in ("moca", "jovem", "mae", "pai", "menina", "menino") if x not in usados] or ["moca"]
                    tipo = livres[(self.semente + i) % min(2, len(livres))]
                expr = FH._palavra(sf, FH.SIN_EXPR) or ("surpreso" if "?" in (self.fala or "") else "feliz")
                pose = FH._palavra(sf, FH.SIN_POSE) or "parado"
                jeitos[i] = (tipo, expr, pose, (self.semente + i) % 3)
            tipo, expr, pose, var = jeitos[i]
            pose = "anda" if andando else ("segura" if segura and pose == "parado" else pose)   # 3.8: segura na mão
            fase = int(t * 8) % 16
            self._pessoa_info[i] = (tipo, var, pose, t, fase)
            return FH.personagem(tipo, var, expr, pose, fase, "", False, max(40, int(tam * 1.45)))
        except Exception:  # noqa: BLE001 — sem o personagem, o desenho de sempre
            return None

    # quando cada ação acontece (fração da cena)
    def _momento(self, acao: str, i: int = -1) -> float:
        if 0 <= i < len(getattr(self, "t_acao", [])) and self.t_acao[i] is not None:
            return float(self.t_acao[i])                # 3.2: na hora em que a fala diz
        base = {"sumir": 0.45, "explodir": 0.4, "parar": 0.45, "apagar": 0.35, "congelar": 0.3,
                "esquentar": 0.3}.get(acao, 0.3) * self.dur
        if 0 <= i < len(getattr(self, "t_item", [])):
            return max(base, self.t_item[i] + 0.35)
        return base

    def _puff(self, x: float, y: float, t: float, cores: list[tuple], n: int = 18, forca: float = 260) -> None:
        for _ in range(n):
            a = self.rnd.uniform(0, 2 * math.pi)
            v = self.rnd.uniform(0.4, 1.0) * forca * self.esc
            self.parts.append(_Particula(x, y, v * math.cos(a), v * math.sin(a), self.rnd.uniform(6, 16) * self.esc,
                                         self.rnd.choice(cores), t, self.rnd.uniform(0.5, 0.9)))

    def quadro(self, t: float) -> Image.Image:
        if self.segunda is not None and t >= self.t_troca:       # 3.3: a 2ª composição (as coisas que sobraram)
            im2 = self.segunda.quadro(t - self.t_troca)
            k = (t - self.t_troca) / 0.18
            if k < 1 and self.segunda.anterior is None:         # um "flash" rápido na troca (3.8: só sem a transição)
                im2 = Image.blend(im2, Image.new(im2.mode, im2.size, (255, 255, 255)), 0.55 * (1 - k))
            return im2
        im = self._quadro_cena(t)
        cam = None
        if self.camera and self.p.cheia:
            cam = self._camera_params(t, im.width, im.height)
            if cam is not None:
                x0, y0, z = cam
                im = im.transform(im.size, Image.EXTENT, (x0, y0, x0 + im.width / z, y0 + im.height / z),
                                  Image.BILINEAR)
        if self.p.cheia and ROTULOS[0]:      # 3.8.3: as plaquinhas depois da câmera (o zoom não as leva para a legenda)
            self._rotulos(im, t, cam)
        return im

    def _camera(self, im: Image.Image, t: float) -> Image.Image:
        """3.3: um zoom leve e contínuo (nenhum quadro fica parado) e um empurrão até o desenho na hora em que a
        fala diz o nome dele."""
        cam = self._camera_params(t, im.width, im.height)
        if cam is None:
            return im
        x0, y0, z = cam
        return im.transform(im.size, Image.EXTENT, (x0, y0, x0 + im.width / z, y0 + im.height / z), Image.BILINEAR)

    def _camera_params(self, t: float, W_: int, H_: int) -> tuple[float, float, float] | None:
        """3.8.3: o recorte da câmera no instante t: (x0, y0, zoom); None = sem zoom."""
        if not any(0 <= (t - ti) / 1.1 <= 1 for ti in self.t_item):
            return None                                  # (só mexe na câmera quando algo entra: mais rápido)
        z = 1.0
        cx, cy = W_ / 2, H_ * 0.45
        peso_tot, ax, ay = 0.0, 0.0, 0.0
        for i, ti in enumerate(self.t_item):
            u = (t - ti) / 1.1
            if 0 <= u <= 1 and i < len(self.pos):
                b = math.sin(math.pi * u) ** 2                   # sobe e volta
                z += 0.06 * b
                ax += (self.pos[i][0] - W_ / 2) * b
                ay += (self.pos[i][1] - H_ * 0.45) * b
                peso_tot += b
        if peso_tot > 0:
            cx += 0.35 * ax / max(1.0, peso_tot)
            cy += 0.35 * ay / max(1.0, peso_tot)
        cw, ch = W_ / z, H_ / z
        x0 = min(max(0.0, cx - cw / 2), W_ - cw)
        y0 = min(max(0.0, cy - ch / 2), H_ - ch)
        return x0, y0, z

    def _quadro_cena(self, t: float) -> Image.Image:
        im = self.base.copy()
        _cenario(im, self.cena.cenario, self.t0_fundo + t, self.semente_fundo, self.p)   # 3.8: o fundo continua
        if getattr(self, "treme_fundo", False) and t > 0.25:   # 3.9: "os prédios tremem": a cidade inteira treme
            from PIL import ImageChops
            im = ImageChops.offset(im, int(6 * math.sin(t * 53)), int(3 * math.sin(t * 41 + 1)))
        self._desenhar_saindo(im, t)                     # 3.8: o que estava antes vai embora aos poucos
        alvo = {i: it for i, it in enumerate(self.cena.itens)}
        centro_orbita = None
        if self.pos:
            centro_orbita = self.pos[0]
        ordem = getattr(self, "ordem", None) or sorted(alvo, key=lambda i: (depth(alvo[i]), i))
        for i in ordem:                                  # 3.3: grandes atrás, seres na frente (3.8: e o encaixe)
            it = alvo[i]
            x, y, tam = self._onde(i, t)                 # 3.7: no caminho da ação, se a fala disser
            if (it.acao == "orbitar" and i > 0) or tam <= 0:
                continue
            self._item(im, it, i, x, y, tam, t)
        if getattr(self, "atras_do_balcao", None):       # 3.8: a frente do balcão por cima das pernas
            yb = int(getattr(self, "y_chao", self.p.h * 0.69)) - 2
            for i in self.atras_do_balcao:
                v = self._feito.get(i)
                if v is None or abs(v[2] - t) > 1e-6:
                    continue
                lw = self._larg.get(i, 300.0)
                x0, x1 = max(0, int(v[0] - lw * 0.6)), min(im.width, int(v[0] + lw * 0.6))
                if x1 > x0:
                    im.paste(self.base.crop((x0, yb, x1, im.height)), (x0, yb))
        if getattr(self, "rels", None):
            self._efeitos_relacoes(im, t)
        for i, it in alvo.items():           # quem orbita gira em volta do primeiro
            if it.acao == "orbitar" and i > 0 and centro_orbita:
                cx, cy, ct = centro_orbita
                a = t * 1.6 + i
                rx, ry = ct * 0.95 + 80 * self.esc, ct * 0.42 + 30 * self.esc
                x, y = cx + rx * math.cos(a), cy + ry * math.sin(a)
                self._item(im, it, i, x, y, int(self.pos[i][2] * 0.6), t, frente=math.sin(a) > 0)
        if getattr(self, "passos", False):           # 3.3: o número de cada passo, na ordem em que a fala conta
            self._numeros_passos(im, t)
        for a, b in self.cena.setas:                 # 3.2: a seta de um desenho para o outro (por cima deles)
            if a in getattr(self, "gruda", set()):
                continue                              # 3.3: o raio já encosta na casa: a seta sobra
            self._seta(im, a, b, t)
        # 3.6: o nome de cada coisa embaixo do desenho (3.8.3: desenhado no quadro(), depois da câmera)
        self._desenhar_particulas(im, t)
        if self.cena.cenario == "mar":            # a onda da frente passa na frente dos ícones (eles "boiam")
            _frente_mar(im, t, self.p)
        if self.etiqueta is not None:
            e = _ease_back((t - 0.25) / 0.35) if self.entrada else 1.0
            if e > 0.01:
                et = self.etiqueta
                if e < 0.999:
                    et = et.resize((max(1, int(et.width * e)), max(1, int(et.height * e))), Image.BILINEAR)
                cy = PH - 18 - self.etiqueta.height / 2
                im.paste(et, (int(PW / 2 - et.width / 2), int(cy - et.height / 2)), et)
        return im

    def _medida_plaquinha(self, txt: str, tam: float, d: ImageDraw.ImageDraw) -> tuple[int, float, float, float]:
        fz = max(int(22 * self.p.k), min(int(46 * self.p.k), int(tam * 0.17)))
        f = _fonte_cache(str(_FONTE_ICONE[0] or ""), fz)
        return fz, d.textlength(txt, font=f), fz * 0.45, fz * 0.22

    @staticmethod
    def _caixa_plaquinha(lado: str, x: float, y: float, tam: float, larg: float, alt_r: float, fz: float,
                         w_tela: float, cima: float | None = None) -> tuple[float, float, float, float] | None:
        """3.8.3: a caixa (x0, y0, x1, y1) da plaquinha de um lado do desenho (None: sai da tela)."""
        if lado in ("baixo", "cima"):
            cx = min(max(x, larg / 2 + 8), w_tela - larg / 2 - 8)
            if lado == "baixo":
                topo = y + tam * 0.5 + fz * 0.2
            else:
                topo = (y - tam * 0.5 if cima is None else cima) - fz * 0.3 - alt_r
            return (cx - larg / 2, topo, cx + larg / 2, topo + alt_r)
        cx = x + (1 if lado == "dir" else -1) * (tam * 0.5 + larg / 2 + 10)
        if cx - larg / 2 < 6 or cx + larg / 2 > w_tela - 6:
            return None
        return (cx - larg / 2, y - alt_r / 2, cx + larg / 2, y + alt_r / 2)

    def _plano_plaquinhas(self, im: Image.Image, d: ImageDraw.ImageDraw) -> dict[int, str]:
        """3.8.3: de que lado do desenho fica a plaquinha de cada um (baixo, cima, dir, esq), escolhido uma vez com
        os lugares finais dos desenhos: uma plaquinha nunca cobre a outra nem outro desenho. Se não couber em lugar
        nenhum sem cobrir outra plaquinha, o desenho fica sem ela (melhor do que uma por cima da outra)."""
        def cruza(a: tuple, b: tuple) -> bool:
            return not (a[2] + 4 <= b[0] or a[0] >= b[2] + 4 or a[3] + 4 <= b[1] or a[1] >= b[3] + 4)
        gruda = getattr(self, "gruda", set())
        desenhos = {}
        for j in range(min(len(self.cena.itens), len(self.pos))):
            xj, yj, tj = self.pos[j]
            if j in getattr(self, "fila", {}):            # 3.9: a fila da multidão ocupa a largura dela toda
                meia = tj * 0.6 * (self.fila[j] - 1) / 2 + tj * 0.32
                desenhos[j] = (xj - meia, yj - tj * 0.45, xj + meia, yj + tj * 0.42)
            elif self.cena.itens[j].acao != "orbitar":
                desenhos[j] = (xj - tj * 0.42, yj - tj * 0.42, xj + tj * 0.42, yj + tj * 0.42)
        lim_baixo, lim_cima = (self.lim_plaquinha or im.height * 0.62), self.topo_livre + 6
        plano: dict[int, str] = {}
        postas: list[tuple] = []
        # de baixo para cima: a linha de baixo (sem espaço embaixo, por causa da legenda) fica com o vão entre as
        # linhas e a de cima põe o nome em cima do desenho (todos do mesmo jeito, nenhum cobrindo o outro)
        ordem = sorted(range(min(len(self.cena.itens), len(self.pos))), key=lambda j: -self.pos[j][1])
        for i in ordem:
            it = self.cena.itens[i]
            txt = (getattr(it, "rotulo", "") or "").strip()
            if not txt or it.icone in _SEM_ROTULO or it.acao == "orbitar" or i in gruda or i >= len(self.pos):
                continue
            x, y, tam = self.pos[i]
            fz, w, pad_x, pad_y = self._medida_plaquinha(txt, tam, d)
            larg, alt_r = w + 2 * pad_x, fz + 2 * pad_y
            grupo = self._grupo_encaixe(i)
            lados = ["baixo", "cima", "dir", "esq"]
            if len(grupo) > 1:                            # 3.8: no grupo encaixado, o nome vai do lado
                pos_g = grupo.index(i)
                lado = (-1 if x >= im.width / 2 else 1) * (1 if pos_g % 2 == 0 else -1)
                lados = (["dir", "esq"] if lado > 0 else ["esq", "dir"]) + ["baixo", "cima"]
            escolha = None
            for rigor in (2, 1):                          # 2: sem cobrir nada; 1: pode encostar em desenho
                for lado_ in lados:
                    cx_ = self._caixa_plaquinha(lado_, x, y, tam, larg, alt_r, fz, im.width)
                    if cx_ is None or cx_[3] > lim_baixo or cx_[1] < lim_cima:
                        continue
                    if any(cruza(cx_, b) for b in postas):
                        continue
                    if rigor == 2 and any(cruza(cx_, b) for j, b in desenhos.items() if j != i and j not in grupo):
                        continue
                    escolha = (lado_, cx_)
                    break
                if escolha:
                    break
            if escolha:
                plano[i] = escolha[0]
                postas.append(escolha[1])
        return plano

    def _rotulos(self, im: Image.Image, t: float, cam: tuple | None = None) -> None:
        """3.6: uma plaquinha com o nome (a palavra da fala) embaixo de cada desenho, entrando junto com ele.
        3.8.3: o lado de cada plaquinha vem do _plano_plaquinhas (nenhuma cobre a outra); com a câmera, ela vai
        para onde o desenho está na tela (do mesmo tamanho) e nunca desce até a legenda."""
        d = ImageDraw.Draw(im, "RGBA")
        if getattr(self, "_plano_rot", None) is None:
            self._plano_rot = self._plano_plaquinhas(im, d)
        lim_baixo = self.lim_plaquinha or im.height * 0.62
        for i, it in enumerate(self.cena.itens):
            txt = (getattr(it, "rotulo", "") or "").strip()
            if not txt or it.icone in _SEM_ROTULO or it.acao == "orbitar" or i in getattr(self, "gruda", set()) \
                    or i >= len(self.pos) or getattr(self, "encaixe", {}).get(i, (0, ""))[1] in ("na_mao", "dentro"):
                continue                                    # 3.9.1: o que está na mão ou dentro não tem plaquinha
            t0 = self.t_item[i] if i < len(self.t_item) else 0.0
            k = min(1.0, (t - t0 - 0.3) / 0.3) if self.entrada else 1.0
            if k <= 0:
                continue
            if it.acao in ("sumir", "explodir", "apagar") and t > self._momento(it.acao, i) + 0.15:
                continue
            x, y, tam = self._onde(i, t)
            if tam <= 0:
                continue
            feito = getattr(self, "_feito", {}).get(i)
            if ANIMAR[0] and i < len(getattr(self, "jeitos", [])) and self.jeitos[i] != "ideia":
                if feito is None or abs(feito[2] - t) > 1e-6:
                    continue                                # 3.7: ainda não entrou (ou está fora deste quadro)
                x = feito[0]                                # a plaquinha anda junto com o desenho
                if x < tam * 0.22 or x > im.width - tam * 0.22:
                    continue                                # 3.9.1: ainda entrando pelo lado: sem plaquinha
            lado_r = self._plano_rot.get(i)
            if lado_r is None:                              # 3.8.3: não coube sem cobrir outra: sem plaquinha
                continue
            fz, w, pad_x, pad_y = self._medida_plaquinha(txt, self.pos[i][2], d)   # o tamanho de sempre
            f = _fonte_cache(str(_FONTE_ICONE[0] or ""), fz)
            alt_r = fz + 2 * pad_y
            cima = min(y - tam * 0.5, getattr(self, "_topos", {}).get(i, y - tam * 0.5)) if lado_r == "cima" else None
            if cam is not None:                             # onde o desenho está na tela depois do zoom
                x0c, y0c, zc = cam
                x, y, tam = (x - x0c) * zc, (y - y0c) * zc, tam * zc
                cima = (cima - y0c) * zc if cima is not None else None
            cx_r = self._caixa_plaquinha(lado_r, x, y, tam, w + 2 * pad_x, alt_r, fz, im.width, cima)
            if cx_r is None:
                continue
            cx, topo = (cx_r[0] + cx_r[2]) / 2, max(8.0, min(cx_r[1], lim_baixo - alt_r))
            a = int(225 * k)
            d.rounded_rectangle([cx - w / 2 - pad_x, topo, cx + w / 2 + pad_x, topo + fz + 2 * pad_y],
                                radius=int(fz * 0.5), fill=(22, 18, 38, a), outline=(255, 255, 255, int(a * 0.5)),
                                width=max(2, int(fz * 0.06)))
            d.text((cx, topo + pad_y + fz * 0.5), txt, font=f, fill=(255, 255, 255, int(255 * k)), anchor="mm")

    def _numeros_passos(self, im: Image.Image, t: float) -> None:
        ordem = sorted(range(len(self.cena.itens)), key=lambda i: self.t_item[i] if i < len(self.t_item) else i)
        d = ImageDraw.Draw(im, "RGBA")
        for n, i in enumerate(ordem, 1):
            if i >= len(self.pos) or t < self.t_item[i] + 0.15:
                continue
            x, y, tam = self.pos[i]
            k = _ease_back((t - self.t_item[i] - 0.15) / 0.3)
            r = max(18.0, tam * 0.13) * k
            bx, by = x - tam * 0.46, y - tam * 0.46
            d.ellipse([bx - r - 5, by - r - 5, bx + r + 5, by + r + 5], fill=TINTA + (255,))
            d.ellipse([bx - r, by - r, bx + r, by + r], fill=(255, 214, 72, 255))
            if k > 0.6:
                f = _fonte_cache(str(_FONTE_ICONE[0] or ""), max(10, int(r * 1.3)))
                d.text(FTX.origem_centrada(str(n), f, bx, by), str(n), font=f, fill=TINTA, anchor="la")

    def _item(self, im: Image.Image, it: Item, i: int, x: float, y: float, tam: int, t: float, frente: bool = True) -> None:
        a = it.acao
        atraso = self.t_item[i] if i < len(self.t_item) else 0.08 + 0.14 * i
        ent = _ease_back((t - atraso) / 0.4) if self.entrada else 1.0
        jeito = self.jeitos[i] if i < len(getattr(self, "jeitos", [])) else "ideia"
        if i in getattr(self, "vem_de", {}):            # 3.8: já estava na tela: sem entrar de novo
            ent = 1.0
        anim = (ANIMAR[0] and self.p.cheia and self.entrada and jeito != "ideia" and a not in ("cair", "voar", "orbitar")
                and i not in getattr(self, "sem_entrada", set()) and i not in getattr(self, "vem_de", {}))
        andando = False
        ang_e = 0.0
        if anim:                                        # 3.7: entra do jeito dela (andando, rodando, caindo...)
            u = t - atraso
            if u < 0:
                return
            dur_e = {"anda": 1.0, "roda": 0.75, "nada": 1.1, "voa": 1.1, "ceu": 0.9, "brota": 0.7}.get(jeito, 0.85)
            andando = jeito == "anda" and u < dur_e
            x, y, ent, ang_e = self._entrada(jeito, u, x, y, tam, i)
        if a == "cair":
            p = _quique((t - atraso) / 0.9)
            y = -tam + (y + tam) * p
            ent = 1.0 if t >= atraso else 0.0
        esc, ang, alfa, dx, dy = ent, 0.0, 1.0, 0.0, 0.0
        fase = int(t * FASES / 1.6) % FASES             # animação interna (um ciclo a cada 1,6 s)
        tm = self._momento(a, i)
        brilho_cor: tuple | None = None
        escurece = 0.0
        if anim:
            ang = ang_e
        if a in ("entrar", "flutuar", "cair") and t > atraso + 0.4:
            if anim:                                    # 3.7: parado, cada um se mexe do seu jeito
                if not andando and ang_e == 0.0:
                    dx, dy, ang = self._parado(jeito, t - atraso, i)
            else:
                dy = 8 * math.sin((t - atraso) * 2.2 + i)
                ang = 3 * math.sin((t - atraso) * 1.6 + i)
        elif a == "girar":
            if it.icone in ("terra", "moeda", "sol", "neve"):
                fase = int(t * FASES / 1.2) % FASES
            else:
                ang = -(t * 140) % 360
        elif a == "parar":
            if t < tm:
                fase = int(t * FASES / 0.9) % FASES
            else:
                dx = 10 * math.sin(t * 60) * max(0.0, 1 - (t - tm) / 0.5)
                fase = int(tm * FASES / 0.9) % FASES
        elif a == "pulsar":
            esc *= 1 + 0.08 * math.sin(t * 7)
        elif a == "tremer":
            dx, dy = 7 * math.sin(t * 53 + i), 5 * math.cos(t * 41 + i)
        elif a == "crescer":
            esc *= 1 + 0.55 * _ease_out((t - 0.3) / max(0.5, self.dur * 0.7))
        elif a == "encolher":
            esc *= 1 - 0.6 * _ease_out((t - 0.3) / max(0.5, self.dur * 0.7))
        elif a == "subir":
            p = min(1.0, ((t - tm) / max(0.8, self.dur * 0.65)) ** 2) if t > tm else 0.0    # começa devagar e acelera
            dy = -(y + tam) * p * 1.1
            dx = 6 * math.sin(t * 30) * (1 if 0 < p < 0.2 else 0)
            if p > 0 and self.rnd.random() < 0.6:
                e = self.esc
                self.parts.append(_Particula(x + dx, y + dy + tam * 0.45, self.rnd.uniform(-40, 40) * e,
                                             self.rnd.uniform(40, 120) * e, self.rnd.uniform(10, 22) * e, (230, 230, 236),
                                             t, 0.9))
        elif a == "voar":
            per = max(2.4, self.dur)
            p = ((t - atraso) / per) % 1.0
            x = -tam + (self.p.w + 2 * tam) * p
            dy = 14 * math.sin(t * 3)
            ent = 1.0
            esc = 1.0
        elif a == "sumir":
            if t >= tm:
                p = (t - tm) / 0.35
                if i not in self._estouros:
                    self._estouros.add(i)
                    self._puff(x, y, t, [(255, 255, 255), (220, 220, 235), self.acento], 22, 220)
                esc *= max(0.0, 1 - _ease_out(p)) * (1 + 0.2 * p)
                alfa = max(0.0, 1 - p)
                if alfa <= 0.01:
                    d = ImageDraw.Draw(im, "RGBA")           # o lugar vazio, tracejado
                    r = tam * 0.38
                    for k in range(24):
                        a0 = 360 * k / 24
                        d.arc([x - r, y - r, x + r, y + r], a0, a0 + 7, fill=(255, 255, 255, 150),
                              width=max(3, int(5 * self.esc)))
                    return
        elif a == "explodir":
            if t < tm:
                dx = 6 * math.sin(t * 70) * (t / tm)
            else:
                if i not in self._estouros:
                    self._estouros.add(i)
                    self._puff(x, y, t, [(255, 210, 60), (255, 130, 40), (255, 250, 200), (120, 110, 120)], 34, 420)
                p = (t - tm) / 0.25
                if p < 1:
                    flash = icone("explosao", int(tam * (0.6 + 0.9 * p)), int(t * 20) % FASES)
                    _colar(im, flash, x, y, 1.0, 0.0, 1 - p)
                return
        elif a == "derreter":
            p = _ease_out((t - 0.2) / max(0.5, self.dur * 0.8))
            sx, sy = 1 + 0.35 * p, 1 - 0.55 * p
            spr = icone(it.icone, tam, fase)
            spr = spr.resize((max(1, int(tam * sx * ent)), max(1, int(tam * sy * ent))), Image.BILINEAR)
            e12 = 12 * self.esc
            ImageDraw.Draw(im, "RGBA").ellipse([x - tam * 0.5 * sx, y + tam * 0.42 - e12, x + tam * 0.5 * sx,
                                                y + tam * 0.42 + e12], fill=(150, 210, 255, int(160 * p)))
            im.paste(spr, (int(x - spr.width / 2), int(y + tam / 2 - spr.height)), spr)
            return
        elif a == "acender":
            brilho_cor = (255, 240, 150)
        elif a == "apagar":
            escurece = _ease_out((t - tm) / 0.6) if t > tm else 0.0
        elif a == "congelar":
            if t > tm:
                brilho_cor = (170, 230, 255)
                escurece = -_ease_out((t - tm) / 0.6)
        elif a == "esquentar":
            if t > tm:
                brilho_cor = (255, 120, 60)
                if self.rnd.random() < 0.35:
                    e = self.esc
                    self.parts.append(_Particula(x + self.rnd.uniform(-tam / 3, tam / 3), y - tam * 0.4,
                                                 self.rnd.uniform(-20, 20) * e, self.rnd.uniform(-90, -50) * e,
                                                 self.rnd.uniform(10, 18) * e, (240, 240, 245), t, 1.0))
        if esc <= 0.01 or alfa <= 0.01:
            return
        if brilho_cor is not None:
            pul = 0.6 + 0.4 * math.sin(t * 5)
            halo = _halo(int(tam * 1.5), brilho_cor)
            _colar(im, halo, x + dx, y + dy, esc, 0.0, 0.75 * pul * alfa)
        if it.qtd > 1:
            self._muitos(im, it, x, y, tam, t, atraso, i)
            return
        gente = self._gente(it)
        segura = any(v == (i, "na_mao") for v in getattr(self, "encaixe", {}).values())
        spr = self._pessoa(tam, t, i, it.rotulo, andando, segura) if gente and PESSOAS_VIVAS[0] else None   # 3.7
        if spr is None and it.icone in ("cachorro", "gato") and PESSOAS_VIVAS[0]:
            spr = self._bicho(it.icone, tam, t, i, andando, x < self.p.w / 2)               # 3.7: o bicho de verdade
        if spr is None:
            spr = icone(it.icone, tam, fase, i)
        elif i in self.no_chao:                         # 3.7: o personagem pisa no chão (o desenho é mais alto)
            y += tam * 0.40 - spr.height * esc / 2
        if i in getattr(self, "no_chao", set()) and alfa > 0.05:   # 3.7: a sombra no chão (mais forte perto do chão)
            yc = getattr(self, "y_chao", y + tam * 0.4)
            perto = max(0.0, min(1.0, 1 - (yc - (y + dy + tam * 0.4 * esc)) / (self.p.h * 0.25)))
            rx, ry = tam * 0.36 * max(0.3, esc) * (0.6 + 0.4 * perto), tam * 0.06 * (0.6 + 0.4 * perto)
            ImageDraw.Draw(im, "RGBA").ellipse([x + dx - rx, yc - ry, x + dx + rx, yc + ry],
                                               fill=(20, 12, 30, int(70 * perto * alfa)))
        self._topos[i] = y + dy - spr.height * esc / 2
        self._feito[i] = (x + dx, y + dy, t)                 # 3.7: a plaquinha acompanha quem está andando
        self._larg[i] = spr.width * esc
        info = self._pessoa_info.get(i) if gente else None
        if info is not None and info[3] == t:                # 3.8: onde está a mão (para o que ela segura)
            try:
                import fabrica_historias as FH
                w_s, h_s = spr.width * esc, spr.height * esc
                m = FH.mao_na_folha(info[0], info[1], info[2], info[4], 1)
                if m is not None:
                    self._mao_atual[i] = (x + dx - w_s / 2 + m[0] * w_s / FH.LARG_C,
                                          y + dy - h_s / 2 + m[1] * h_s / FH.ALT_C, t, h_s / FH.ALT_C,
                                          FH._variante(info[0], info[1]).get("pele", (240, 200, 160)))
            except Exception:  # noqa: BLE001
                pass
        if escurece > 0:
            spr = _escurecer(spr, 1 - 0.6 * escurece)
        elif escurece < 0:
            spr = _azular(spr, -escurece)
        self._marcas(im, a, x + dx, y + dy, tam * esc, t, tm, atraso, i)
        _colar(im, spr, x + dx, y + dy, esc, ang, alfa)
        enc = getattr(self, "encaixe", {}).get(i)
        if enc is not None and enc[1] == "na_mao":       # 3.8.1: a mão por cima do objeto (está segurando)
            v = self._mao_atual.get(enc[0])
            if v is not None and len(v) >= 5 and abs(v[2] - t) <= 1e-6:
                r, b_ = 11 * v[3], 4 * v[3]
                dm = ImageDraw.Draw(im, "RGBA")
                dm.ellipse([v[0] - r - b_, v[1] - r - b_, v[0] + r + b_, v[1] + r + b_], fill=TINTA + (255,))
                dm.ellipse([v[0] - r, v[1] - r, v[0] + r, v[1] + r], fill=tuple(v[4][:3]) + (255,))

    def _seta(self, im: Image.Image, a: int, b: int, t: float) -> None:
        """3.2: seta curva de desenho animado (por cima dos dois desenhos), com tracinhos andando de um para o outro."""
        if a >= len(self.pos) or b >= len(self.pos):
            return
        t0 = max(self.t_item[a] if a < len(self.t_item) else 0.0, self.t_item[b] if b < len(self.t_item) else 0.0)
        k = _ease_out((t - t0 - 0.15) / 0.45)
        if k <= 0.01:
            return
        (x1, y1, s1), (x2, y2, s2) = self.pos[a][:3], self.pos[b][:3]
        dist = math.hypot(x2 - x1, y2 - y1) or 1.0
        mx, my = (x1 + x2) / 2, min(y1, y2) - max(s1, s2) * 0.95 - dist * 0.12
        def bez(u: float) -> tuple[float, float]:
            return ((1 - u) ** 2 * x1 + 2 * (1 - u) * u * mx + u * u * x2,
                    (1 - u) ** 2 * y1 + 2 * (1 - u) * u * my + u * u * y2)
        # começa e termina fora dos desenhos
        u0 = next((j / 60 for j in range(61) if math.hypot(bez(j / 60)[0] - x1, bez(j / 60)[1] - y1) > s1 * 0.45), 0.2)
        u1 = next((1 - j / 60 for j in range(61) if math.hypot(bez(1 - j / 60)[0] - x2, bez(1 - j / 60)[1] - y2)
                   > s2 * 0.5), 0.8)
        if u1 - u0 < 0.08:
            return
        u1 = u0 + (u1 - u0) * k
        pts = [bez(u0 + (u1 - u0) * j / 30) for j in range(31)]
        d = ImageDraw.Draw(im, "RGBA")
        e = self.esc
        lw = max(8, int(15 * e))
        cab = 30 * e
        bx, by = pts[-1]
        ux, uy = bx - pts[-3][0], by - pts[-3][1]
        n_ = math.hypot(ux, uy) or 1.0
        ux, uy = ux / n_, uy / n_
        px, py = -uy, ux
        corpo = pts[:-2]
        d.line(corpo, fill=TINTA + (255,), width=lw + int(10 * e), joint="curve")
        d.line(corpo, fill=(255, 255, 255, 255), width=lw, joint="curve")
        ponta = [(bx + ux * cab * 0.4, by + uy * cab * 0.4), (bx - ux * cab * 1.2 + px * cab, by - uy * cab * 1.2 + py * cab),
                 (bx - ux * cab * 1.2 - px * cab, by - uy * cab * 1.2 - py * cab)]
        d.polygon(ponta, fill=TINTA + (255,))
        c0 = (sum(p[0] for p in ponta) / 3, sum(p[1] for p in ponta) / 3)
        d.polygon([(c0[0] + (p[0] - c0[0]) * 0.62, c0[1] + (p[1] - c0[1]) * 0.62) for p in ponta], fill=(255, 214, 72, 255))
        fase = (t * 1.6) % 1.0                         # os tracinhos andando dentro da seta
        for j in range(4):
            f = (fase + j / 4) % 1.0
            i0 = int(f * (len(corpo) - 2))
            if 0 <= i0 < len(corpo) - 1:
                d.line([corpo[i0], corpo[i0 + 1]], fill=(255, 214, 72, 255), width=max(3, lw // 3))

    def _marcas(self, im: Image.Image, a: str, x: float, y: float, tam: float, t: float, tm: float, atraso: float,
                i: int) -> None:
        """3.0: os sinais de desenho animado que explicam o movimento: linhas de velocidade em quem voa ou cai,
        setas girando em volta de quem gira, setas para fora/dentro em quem cresce/encolhe, os tracinhos de quem
        treme e as ondas de calor de quem esquenta."""
        if t < atraso + 0.15:
            return
        d = ImageDraw.Draw(im, "RGBA")
        e = self.esc
        lw = max(3, int(7 * e))
        branco = (255, 255, 255)
        if a == "voar":                                  # linhas de velocidade atrás (ele vai para a direita)
            for k, off in enumerate((-0.22, 0.0, 0.22)):
                yy = y + tam * off + 6 * math.sin(t * 9 + k)
                x1 = x - tam * 0.5
                comp = tam * (0.9 if k == 1 else 0.6)
                for s_ in range(4):                      # some aos poucos (4 pedaços)
                    xa, xb = x1 - comp * s_ / 4, x1 - comp * (s_ + 1) / 4
                    d.line([(xa, yy), (xb, yy)], fill=branco + (int(170 * (1 - s_ / 4)),), width=lw)
        elif a == "cair" and t < atraso + 0.9:           # linhas de queda em cima de quem cai
            for k, off in enumerate((-0.25, 0.0, 0.25)):
                xx = x + tam * off
                y1 = y - tam * 0.55
                comp = tam * (0.8 if k == 1 else 0.5)
                for s_ in range(4):
                    ya, yb = y1 - comp * s_ / 4, y1 - comp * (s_ + 1) / 4
                    d.line([(xx, ya), (xx, yb)], fill=branco + (int(160 * (1 - s_ / 4)),), width=lw)
        elif a == "girar":                               # duas setas curvas girando em volta
            r = tam * 0.66
            base = (t * 90) % 360
            for k in range(2):
                a0 = base + 180 * k
                d.arc([x - r, y - r, x + r, y + r], a0, a0 + 70, fill=branco + (190,), width=lw)
                fim = math.radians(a0 + 70)
                px, py = x + r * math.cos(fim), y + r * math.sin(fim)
                tx, ty = -math.sin(fim), math.cos(fim)          # a direção do giro na ponta
                nx, ny = math.cos(fim), math.sin(fim)
                L = 16 * e + lw
                d.polygon([(px + tx * L, py + ty * L), (px + nx * L * 0.6, py + ny * L * 0.6),
                           (px - nx * L * 0.6, py - ny * L * 0.6)], fill=branco + (200,))
        elif a in ("crescer", "encolher"):               # setas nas diagonais (para fora ou para dentro)
            k_ap = min(1.0, (t - atraso - 0.15) / 0.4)
            pul = 0.5 + 0.5 * math.sin(t * 6)
            for sx, sy in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
                r0, r1 = (tam * 0.62, tam * 0.86) if a == "crescer" else (tam * 0.9, tam * 0.66)
                r0 += 6 * e * pul
                r1 += 6 * e * pul
                ax, ay = x + sx * r0 * 0.7071, y + sy * r0 * 0.7071
                bx, by = x + sx * r1 * 0.7071, y + sy * r1 * 0.7071
                cor = branco + (int(200 * k_ap),)
                d.line([(ax, ay), (bx, by)], fill=cor, width=lw)
                ux, uy = (bx - ax), (by - ay)
                n_ = math.hypot(ux, uy) or 1
                ux, uy = ux / n_, uy / n_
                L = 15 * e + lw
                d.polygon([(bx + ux * L * 0.6, by + uy * L * 0.6), (bx - uy * L * 0.6, by + ux * L * 0.6),
                           (bx + uy * L * 0.6, by - ux * L * 0.6)], fill=cor)
        elif a == "tremer":                              # os tracinhos de quem treme
            for sx in (-1, 1):
                for k in range(2):
                    r = tam * (0.6 + 0.12 * k)
                    a0 = (180 if sx < 0 else 0) - 28
                    al = int(170 * (0.6 + 0.4 * math.sin(t * 20 + k)))
                    d.arc([x - r, y - r, x + r, y + r], a0, a0 + 56, fill=branco + (al,), width=max(2, lw - 2))
        elif a == "esquentar" and t > tm:                # ondas de calor subindo
            for k, off in enumerate((-0.25, 0.0, 0.25)):
                pts = []
                for j in range(9):
                    v = j / 8
                    yy = y - tam * 0.6 - v * tam * 0.55
                    pts.append((x + tam * off + 9 * e * math.sin(v * 9 - t * 8 + k), yy))
                d.line(pts, fill=(255, 235, 200, 150), width=max(2, lw - 2), joint="curve")

    def _muitos(self, im: Image.Image, it: Item, x: float, y: float, tam: int, t: float, atraso: float,
                i: int = -1) -> None:
        """Vários iguais surgindo um atrás do outro (ex.: milhões de pessoas). 3.3: a multidão fica dentro da caixa
        dela (antes ia para o meio da tela, com até 90% da largura, por cima dos outros desenhos).
        3.9: num lugar com chão, a multidão fica em pé no chão, uma pessoa do lado da outra (uma fileira um pouco
        atrás), sem flutuar nem se amontoar."""
        if i in getattr(self, "fila", {}) and i < len(self.pos):
            n_f = self.fila[i]
            cx_, cy_, pt0 = self.pos[i]
            pe = cy_ + pt0 * 0.40
            passo = pt0 * 0.6
            x0 = cx_ - passo * (n_f - 1) / 2
            for k in sorted(range(n_f), key=lambda k: (k % 2 == 0, k)):   # os de trás primeiro
                atras = k % 2 == 1
                p_ = int(pt0 * (0.9 if atras else 1.0))
                e = _ease_back((t - atraso - 0.09 * k) / 0.3)
                if e > 0.01:
                    spr = icone(it.icone, p_, int(t * 10 + k) % FASES, k)
                    _colar(im, spr, x0 + passo * k + (x - cx_), pe - p_ * 0.40 - (pt0 * 0.05 if atras else 0), e,
                           0.0, 1.0)
            return
        n = min(12, max(2, it.qtd))
        cols = 4 if n > 6 else 3
        linhas = math.ceil(n / cols)
        P = self.p
        if 0 <= i < len(getattr(self, "caixas", [])):
            bx0, by0, bx1, by1 = self.caixas[i]
            larg_util, alt_util = (bx1 - bx0) * 0.92, (by1 - by0) * 0.92
            cx, cy = (bx0 + bx1) / 2, (by0 + by1) / 2
        else:
            larg_util = P.S(PW * 0.9)
            alt_util = P.S(PH * (0.62 if self.etiqueta is not None else 0.8))
            cx, cy = x, P.Y(PH * (0.44 if self.etiqueta is not None else 0.5))
        # cada boneco ocupa ~0.85 x 0.78 do tamanho (mais o quique): a grade inteira cabe na caixa
        pt = int(min(tam * (0.62 if n > 6 else 0.75), alt_util / (linhas * 0.78 + 0.45),
                     larg_util / (cols * 0.85 + 0.85)))
        larg_total = cols * pt * 0.85
        y0 = cy - (linhas - 1) * pt * 0.78 / 2
        for k in range(n):
            c, l = k % cols, k // cols
            px = cx - larg_total / 2 + pt * 0.85 * (c + 0.5) + (pt * 0.4 if l % 2 else 0) - (pt * 0.2)
            py = y0 + l * pt * 0.78
            e = _ease_back((t - atraso - 0.07 * k) / 0.3)
            if e > 0.01:
                spr = icone(it.icone, pt, int(t * 10 + k) % FASES, k)
                _colar(im, spr, px, py + 4 * math.sin(t * 3 + k), e, 0.0, 1.0)

    def _desenhar_particulas(self, im: Image.Image, t: float) -> None:
        if not self.parts:
            return
        d = ImageDraw.Draw(im, "RGBA")
        vivas = []
        for p in self.parts:
            idade = t - p.t0
            if idade < 0 or idade > p.vida:
                if idade <= p.vida:
                    vivas.append(p)
                continue
            vivas.append(p)
            x = p.x + p.vx * idade
            y = p.y + p.vy * idade + 160 * self.esc * idade * idade * (0 if p.vy < 0 and p.cor == (240, 240, 245) else 1)
            r = p.r * (1 - 0.5 * idade / p.vida)
            a = int(230 * (1 - idade / p.vida))
            d.ellipse([x - r, y - r, x + r, y + r], fill=tuple(p.cor[:3]) + (max(0, a),))
        self.parts = vivas


def _colar(im: Image.Image, spr: Image.Image, x: float, y: float, esc: float, ang: float, alfa: float) -> None:
    if esc <= 0.01 or alfa <= 0.01:
        return
    if abs(esc - 1) > 0.01:
        spr = spr.resize((max(1, int(spr.width * esc)), max(1, int(spr.height * esc))), Image.BILINEAR)
    if abs(ang) > 0.5:
        spr = spr.rotate(ang, resample=Image.BICUBIC, expand=True)
    if alfa < 0.999:
        a = spr.getchannel("A").point(lambda v: int(v * alfa))
        spr = spr.copy()
        spr.putalpha(a)
    im.paste(spr, (int(x - spr.width / 2), int(y - spr.height / 2)), spr)


@lru_cache(maxsize=32)
def _halo(tam: int, cor: tuple) -> Image.Image:
    im = Image.new("RGBA", (tam, tam), (0, 0, 0, 0))
    ImageDraw.Draw(im).ellipse([tam * 0.15, tam * 0.15, tam * 0.85, tam * 0.85], fill=cor + (200,))
    return im.filter(ImageFilter.GaussianBlur(tam * 0.12))


def _escurecer(spr: Image.Image, k: float) -> Image.Image:
    from PIL import ImageEnhance
    rgb = ImageEnhance.Brightness(spr.convert("RGB")).enhance(max(0.2, k))
    rgb.putalpha(spr.getchannel("A"))
    return rgb


def _azular(spr: Image.Image, k: float) -> Image.Image:
    azul = Image.new("RGB", spr.size, (150, 210, 255))
    rgb = Image.blend(spr.convert("RGB"), azul, 0.55 * max(0.0, min(1.0, k)))
    rgb.putalpha(spr.getchannel("A"))
    return rgb


def _etiqueta(texto: str, fonte: Path | None) -> Image.Image:
    """A palavra-chave numa etiqueta branca na parte de baixo do quadro (cabe sempre: diminui/quebra)."""
    texto = re.sub(r"\s+", " ", texto or "").strip().upper()
    d0 = ImageDraw.Draw(Image.new("L", (8, 8)))
    tam = 66
    while True:
        f = _fonte_cache(str(fonte or ""), tam)
        linhas, atual = [], ""
        for p in texto.split():
            teste = (atual + " " + p).strip()
            if not atual or d0.textlength(teste, font=f) <= PW - 170:
                atual = teste
            else:
                linhas.append(atual)
                atual = p
        if atual:
            linhas.append(atual)
        largo = max((d0.textlength(li, font=f) for li in linhas), default=0)
        if (len(linhas) <= 2 and largo <= PW - 170) or tam <= 34:
            break
        tam -= 4
    alt = int(len(linhas) * tam * 1.12 + 34)
    larg = int(largo + 70)
    im = Image.new("RGBA", (larg + 16, alt + 16), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([8, 12, larg + 8, alt + 12], radius=min(alt // 2, 40), fill=(0, 0, 0, 90))
    d.rounded_rectangle([4, 4, larg + 4, alt + 4], radius=min(alt // 2, 40), fill=(255, 255, 255, 255), outline=TINTA, width=6)
    # 3.3: o bloco de linhas no meio da etiqueta pela tinta (antes, pela caixa da fonte)
    for li, xy in zip(linhas, FTX.origens_bloco(linhas, f, 4 + larg / 2, 4 + alt / 2, tam * 1.12)):
        d.text(xy, li, font=f, fill=TINTA, anchor="la")
    return im


# ====================================================================== folha para conferir (Ajustes / testes)
def folha_icones(destino: Path, fonte: Path | None = None) -> Path:
    usar_fonte(fonte)
    bonito = getattr(_FD, "NOME_BONITO", {})          # 3.5: em ordem alfabética, com o nome escrito para gente
    nomes = sorted(DESENHOS, key=lambda n: _sa(bonito.get(n, n)))
    cols = 10
    lin = math.ceil(len(nomes) / cols)
    folha = Image.new("RGB", (cols * 170, lin * 190), (34, 26, 50))
    d = ImageDraw.Draw(folha)
    try:
        from PIL import ImageFont
        f_nome = ImageFont.truetype(str(fonte), 22) if fonte else None
    except Exception:  # noqa: BLE001
        f_nome = None
    for i, n in enumerate(nomes):
        c, l = i % cols, i // cols
        ic = icone(n, 140, 3)
        folha.paste(ic, (c * 170 + 15, l * 190 + 8), ic)
        d.text((c * 170 + 85, l * 190 + 166), bonito.get(n, n.replace("_", " ")), fill=(230, 230, 240), anchor="mm",
               font=f_nome)
    folha.save(destino)
    return destino


# ====================================================================== 3.5: mais desenhos
import fabrica_desenhos as _FD   # noqa: E402 — depois de tudo daqui (ele usa os ajudantes acima)
_FD.registrar()
