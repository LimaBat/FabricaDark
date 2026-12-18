#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
==================================================================
  FÁBRICA DARK — Histórias animadas com narrador (3.3, item 42)
  Vídeos 100% desenho 2D, só com a voz do narrador (sem laboratório e sem apresentadores), com começo, meio e fim
  e tom emocional. Este módulo tem:
    - a biblioteca de personagens desenhados em código (menino, menina, jovem, moça, mãe, pai, avô, avó, cachorro
      e gato), com expressões e poses, sempre iguais de um vídeo para o outro;
    - os cenários comuns (casa, rua, escola, hospital, praça e floresta; de dia ou de noite);
    - a leitura das cenas ("> cena: casa; Lucas triste; Bolinha deita", "> close: Lucas chorando") e os quadros.

  No roteiro (linhas do topo):
    MODO: historias
    PERSONAGENS: Lucas = menino | Dona Rosa = avó | Caramelo = cachorro
    HISTORIA: real | inventada        (história real tem // FONTE:, como nos fatos; inventada nunca é dita real)
  Cenas:
    > cena: casa; Lucas triste; Caramelo deita       o cenário, quem aparece (com a expressão e a ação) e objetos
    > close: Lucas chorando                         close no rosto (câmera lenta), para os momentos fortes
    > pausa: 1.5                                    pausa dramática no fim da cena anterior (a música cobre)
==================================================================
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Any, Iterator

from PIL import Image, ImageDraw, ImageFilter

import fabrica_cenas as FC
import fabrica_fantasia as FFA                         # 3.9: os lugares surreais das histórias de fantasia
from fabrica_cenas import TINTA, K, _el, _rr, _pol, _ln, _traco

W, H = 1080, 1920
Y_CHAO = 1290                 # onde os pés tocam o chão (a legenda fica embaixo, na faixa do chão)
Y_LEGENDA = 1470
FASES = 16                    # quadros do ciclo de animação de cada personagem (andar, acenar, piscar)
LARG_C, ALT_C = 300, 520      # a "folha" de cada personagem (coordenadas lógicas; desenhada em 2x)

# ======================================================================
#  A biblioteca de personagens (as cores e o cabelo de cada um nunca mudam)
# ======================================================================
TIPOS: dict[str, dict[str, Any]] = {
    "menino": {"rotulo": "Menino", "crianca": True, "pele": (198, 134, 92), "cabelo": (52, 34, 24),
               "penteado": "curto", "roupa": (66, 135, 245), "baixo": (52, 60, 92), "sapato": (240, 240, 240),
               "saia": False, "extras": ()},
    "menina": {"rotulo": "Menina", "crianca": True, "pele": (244, 200, 170), "cabelo": (150, 78, 36),
               "penteado": "chiquinha", "roupa": (244, 114, 182), "baixo": (124, 58, 237), "sapato": (250, 204, 21),
               "saia": True, "extras": ("laco",)},
    "jovem": {"rotulo": "Jovem", "crianca": False, "pele": (120, 80, 56), "cabelo": (28, 20, 18),
              "penteado": "black", "roupa": (34, 197, 94), "baixo": (40, 52, 80), "sapato": (250, 250, 250),
              "saia": False, "extras": ()},
    "moca": {"rotulo": "Moça", "crianca": False, "pele": (232, 182, 150), "cabelo": (40, 28, 22),
             "penteado": "longo", "roupa": (250, 204, 21), "baixo": (59, 130, 246), "sapato": (220, 38, 38),
             "saia": False, "extras": ()},
    "mae": {"rotulo": "Mãe", "crianca": False, "pele": (214, 160, 120), "cabelo": (70, 40, 24),
            "penteado": "medio", "roupa": (225, 64, 72), "baixo": (225, 64, 72), "sapato": (90, 50, 40),
            "saia": True, "extras": ()},
    "pai": {"rotulo": "Pai", "crianca": False, "pele": (150, 98, 64), "cabelo": (30, 22, 18),
            "penteado": "curto", "roupa": (59, 130, 246), "baixo": (60, 60, 70), "sapato": (70, 46, 34),
            "saia": False, "extras": ("barba",)},
    "avo": {"rotulo": "Avô", "crianca": False, "pele": (236, 190, 160), "cabelo": (228, 228, 234),
            "penteado": "careca", "roupa": (146, 108, 76), "baixo": (80, 80, 90), "sapato": (70, 46, 34),
            "saia": False, "extras": ("oculos", "bigode")},
    "avo_f": {"rotulo": "Avó", "crianca": False, "pele": (176, 120, 86), "cabelo": (236, 236, 240),
              "penteado": "coque", "roupa": (168, 85, 247), "baixo": (168, 85, 247), "sapato": (90, 50, 40),
              "saia": True, "extras": ("oculos",)},
    "cachorro": {"rotulo": "Cachorro", "bicho": "cachorro", "pelo": (205, 140, 70), "mancha": (240, 214, 170),
                 "coleira": (220, 38, 38)},
    "gato": {"rotulo": "Gato", "bicho": "gato", "pelo": (150, 150, 162), "mancha": (110, 110, 124),
             "coleira": (59, 130, 246)},
}
SIN_TIPOS = {
    "menino": ("menino", "garoto", "crianca", "filho", "neto", "aluno", "boy", "kid", "child", "son"),
    "menina": ("menina", "garota", "filha", "neta", "aluna", "girl", "daughter"),
    "jovem": ("jovem", "rapaz", "moco", "adolescente", "homem", "irmao", "amigo", "young", "teen", "principe",
              "estudante", "aprendiz", "monitor", "escoteiro"),
    "moca": ("moca", "mulher", "irma", "amiga", "professora", "enfermeira", "woman", "princesa", "estudante mulher",
             "aprendiz mulher", "monitora", "babá", "baba", "noiva"),
    "mae": ("mae", "mamae", "mother", "mom",
            # 3.9.1: as profissões e papéis de mulher adulta (antes a personagem sumia da cena)
            "adulta", "senhora", "dona", "tia", "vizinha", "medica", "doutora", "diretora", "cozinheira", "vendedora",
            "padeira", "fazendeira", "policial mulher", "guarda mulher", "bombeira", "cientista mulher", "rainha",
            "maga", "feiticeira", "bruxa", "inventora", "exploradora", "heroina", "prefeita", "patroa", "chefe mulher",
            "secretaria", "bibliotecaria", "costureira", "cantora", "veterinaria", "capita", "treinadora",
            "faxineira", "funcionaria"),
    "pai": ("pai", "papai", "father", "dad",
            # 3.9.1: as profissões e papéis de homem adulto ("Sr. Lima = professor", "Guarda = adulto")
            "adulto", "professor", "senhor", "tio", "vizinho", "guarda", "policial", "medico", "doutor", "diretor",
            "cozinheiro", "motorista", "bombeiro", "cientista", "carteiro", "vendedor", "padeiro", "jardineiro",
            "zelador", "porteiro", "treinador", "tecnico", "funcionario", "chefe", "rei", "mago", "feiticeiro",
            "pirata", "capitao", "fazendeiro", "pescador", "piloto", "seguranca", "dono", "patrao", "prefeito",
            "inventor", "explorador", "heroi", "soldado", "cavaleiro", "bibliotecario", "secretario", "veterinario",
            "cantor", "pintor", "engenheiro", "mecanico", "faxineiro", "marinheiro", "monge", "sabio", "mestre",
            "teacher", "man", "doctor"),
    "avo": ("avo", "vovo", "vo", "idoso", "velhinho", "grandpa", "grandfather"),
    "avo_f": ("avo_f", "avoa", "vovoa", "vó", "idosa", "velhinha", "grandma", "grandmother"),
    "cachorro": ("cachorro", "cachorrinho", "cao", "cadela", "cachorra", "vira-lata", "viralata", "dog", "puppy"),
    "gato": ("gato", "gata", "gatinho", "gatinha", "felino", "cat", "kitten"),
}
EXPRESSOES = ("neutro", "feliz", "triste", "surpreso", "assustado", "chorando", "emocionado", "bravo", "pensativo",
              "dormindo")
SIN_EXPR = {
    "feliz": ("feliz", "felizes", "alegre", "alegres", "sorri", "sorrindo", "sorriem", "rindo", "ri", "riem",
              "contente", "animado", "animada", "animados", "empolgado", "empolgada", "aliviado", "aliviada",
              "satisfeito", "satisfeita", "radiante", "determinado", "determinada", "confiante", "comemora",
              "comemoram", "celebra", "celebram", "happy", "smile"),                                   # 3.5: mais
    "triste": ("triste", "tristes", "tristeza", "sozinho", "sozinha", "cabisbaixo", "cabisbaixa", "preocupado",
               "preocupada", "cansado", "cansada", "decepcionado", "decepcionada", "magoado", "magoada", "sad"),
    "surpreso": ("surpreso", "surpresa", "surpresos", "espantado", "espantada", "chocado", "chocada",
                 "tonto", "tonta", "tontos", "tontura", "zonzo", "zonza", "confuso", "confusa",   # 3.7
                 "impressionado", "impressionada", "maravilhado", "maravilhada", "boquiaberto", "surprised"),
    "assustado": ("assustado", "assustada", "assustados", "medo", "com medo", "apavorado", "apavorada", "nervoso",
                  "nervosa", "ansioso", "ansiosa", "desesperado", "desesperada", "scared"),
    "chorando": ("chorando", "chora", "choram", "choro", "lagrimas", "crying", "cries"),
    "emocionado": ("emocionado", "emocionada", "emocionados", "comovido", "comovida", "saudade", "orgulho",
                   "orgulhoso", "orgulhosa", "grato", "grata", "agradecido", "agradecida", "moved"),
    "bravo": ("bravo", "brava", "zangado", "zangada", "raiva", "irritado", "irritada", "frustrado", "frustrada",
              "rosna", "rosnando", "late", "latindo", "angry"),
    "pensativo": ("pensativo", "pensativa", "pensa", "pensando", "lembra", "lembrando", "concentrado",
                  "concentrada", "curioso", "curiosa", "desconfiado", "desconfiada", "confuso", "confusa",
                  "intrigado", "intrigada", "thinking"),
    "dormindo": ("dormindo", "dorme", "sono", "cochila", "cochilando", "sleeping"),
}
POSES = ("parado", "acena", "anda", "corre", "abraca", "pula", "senta", "deita", "aponta", "abana",
         "segura")                                # 3.8: segura uma coisa na mão (o braço direito dobrado)
SIN_POSE = {
    "acena": ("acena", "acenando", "acenam", "tchau", "chama", "cumprimenta", "waves"),
    "anda": ("anda", "andando", "caminha", "caminhando", "chega", "chegando", "volta", "voltando", "entra",
             "entrando", "sai", "saindo", "levanta", "levantando", "vai", "segue", "walks"),
    "corre": ("corre", "correndo", "correm", "foge", "fugindo", "runs"),
    "abraca": ("abraca", "abracando", "abraco", "abracam", "hugs"),
    "pula": ("pula", "pulando", "pulam", "salta", "saltando", "tenta pular", "jumps"),
    "senta": ("senta", "sentado", "sentada", "sentados", "trabalha", "trabalhando", "estuda", "estudando", "le",
              "lendo", "escreve", "escrevendo", "assiste", "assistindo", "come", "comendo", "sits"),
    "deita": ("deita", "deitado", "deitada", "descansa", "descansando", "lies"),
    "aponta": ("aponta", "apontando", "mostra", "mostrando", "indica", "points"),
    "abana": ("abana", "abanando", "rabo"),
}
# 3.5: mais lugares — cada cômodo da casa tem o seu fundo (antes "casa" era sempre a mesma sala)
NOVOS_37 = ("banheiro", "quintal", "restaurante", "biblioteca", "parque", "rio", "montanha", "acampamento", "estacao",
            "aeroporto", "festa", "quadra", "castelo", "espaco", "fundo_mar", "deserto", "neve")
CENARIOS = NOVOS_37 + ("casa", "sala", "cozinha", "quarto", "escritorio", "sotao", "loja", "rua", "escola", "hospital", "praca",
            "floresta", "praia", "fazenda", "fundo")
SIN_CENARIO = {
    "cozinha": ("cozinha", "kitchen"),
    "quarto": ("quarto", "dormitorio", "bedroom"),
    "escritorio": ("escritorio", "firma", "empresa", "office"),
    "sotao": ("sotao", "porao", "garagem", "deposito", "despensa", "attic", "basement", "garage"),
    "loja": ("loja", "mercado", "mercearia", "padaria", "supermercado", "armazem", "feira", "shopping", "store", "shop",
             "market", "bakery"),
    "escola": ("escola", "sala de aula", "aula", "colegio", "school", "classroom",
               "sala de projetos", "sala dos professores", "sala de musica", "sala de artes", "sala de leitura",
               "sala de ciencias", "diretoria", "secretaria da escola", "unidade escolar", "laboratorio da escola",
               "auditorio", "corredor da escola", "corredor do colegio", "patio da escola", "patio do colegio",
               "recreio"),
    "sala": ("sala", "sala de estar", "casa", "lar", "home", "house", "room", "living"),
    "rua": ("rua", "calcada", "bairro", "cidade", "street", "city"),
    "hospital": ("hospital", "clinica", "enfermaria", "hospital"),
    "praca": ("praca", "parque", "jardim", "park", "square"),
    "floresta": ("floresta", "mata", "bosque", "trilha", "forest", "woods"),
    "praia": ("praia", "litoral", "areia", "beach"),
    "fazenda": ("fazenda", "sitio", "roca", "campo", "celeiro", "interior", "farm", "countryside"),
    # 3.7: mais lugares
    "banheiro": ("banheiro", "chuveiro", "banho", "banheira", "bathroom"),
    "quintal": ("quintal", "jardim de casa", "horta", "backyard", "yard"),
    "restaurante": ("restaurante", "lanchonete", "pizzaria", "cafeteria", "cafe", "restaurant", "diner",
                    "refeitorio", "cantina", "praca de alimentacao"),                                  # 3.9.1
    "biblioteca": ("biblioteca", "livraria", "library", "bookstore"),
    "parque": ("parque de diversoes", "parquinho", "playground", "balanco", "escorregador"),
    "rio": ("rio", "lago", "lagoa", "riacho", "cachoeira", "ponte", "river", "lake"),
    "montanha": ("montanha", "montanhas", "morro", "serra", "pico", "mountain", "hill"),
    "acampamento": ("acampamento", "acampar", "barraca", "fogueira", "camping", "camp"),
    "estacao": ("estacao", "rodoviaria", "plataforma", "trem", "metro", "station"),
    "aeroporto": ("aeroporto", "aviao", "voo", "embarque", "airport"),
    "festa": ("festa", "aniversario", "comemoracao", "festinha", "party", "birthday"),
    "quadra": ("quadra", "campo de futebol", "estadio", "jogo de futebol", "partida", "futebol", "stadium"),
    "castelo": ("castelo", "reino", "palacio", "torre do castelo", "castle", "kingdom"),
    "espaco": ("espaco", "foguete", "planeta", "lua cheia de crateras", "galaxia", "space", "outer space"),
    "fundo_mar": ("fundo do mar", "oceano", "debaixo d'agua", "debaixo da agua", "mergulho", "underwater"),
    "deserto": ("deserto", "dunas", "oasis", "desert"),
    "neve": ("neve", "nevando", "inverno", "boneco de neve", "snow", "winter"),
    "fundo": ("fundo", "nada", "vazio"),
}
# 3.9: os lugares de fantasia vêm antes ("castelo nas nuvens" não é o castelo; "trem das estrelas" não é a estação)
SIN_CENARIO = {**FFA.SIN, **SIN_CENARIO}
CENARIOS = CENARIOS + FFA.NOVOS
# o lugar mais específico ganha do mais geral ("casa, sótão" é o sótão)
GERAIS = {"sala", "casa", "rua", "fundo"}
# 3.9.1: palavras que dizem o lugar só quando nada mais diz (o pátio é ao ar livre; o corredor e o campus, a escola)
FRACOS = (("patio", "praca"), ("corredor", "escola"), ("corredores", "escola"), ("campus", "escola"),
          ("campi", "escola"), ("unidade", "escola"), ("varanda", "quintal"), ("terraco", "quintal"),
          ("entrada", "rua"), ("portao", "rua"), ("ponto de onibus", "rua"))
# 3.5: os nomes da história: "Celeste" é a "Dona Celeste"; "a avó" é ela também (se só ela é avó)
TITULOS_NOME = {"dona", "seu", "senhor", "senhora", "sr", "sra", "dr", "dra", "doutor", "doutora", "tio", "tia", "vo",
                "vovo", "vova", "professor", "professora", "dom", "padre", "mestre", "do", "da", "de", "dos", "das"}
GRUPO = re.compile(r"\b(todos|todas|todo mundo|toda a familia|a familia|familia|a turma|turma|os amigos|as amigas|"
                   r"juntos|juntas|os dois|as duas|os tres|as tres|everyone|all of them|family)\b")


def _sa(t: str) -> str:
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFD", str(t or "")) if unicodedata.category(c) != "Mn").lower()


def tipo_valido(t: str) -> str:
    """'avó' -> 'avo_f', 'vira-lata' -> 'cachorro', 'garota' -> 'menina'. Vazio se não for da biblioteca."""
    v = str(t or "").strip().lower()
    if v in ("avó", "vó", "vovó"):
        return "avo_f"
    s = _sa(v).replace("-", "").strip()
    for k, sins in SIN_TIPOS.items():
        if s == k or s in {_sa(x).replace("-", "") for x in sins}:
            return k
    return ""


# ======================================================================
#  O desenho dos personagens
# ======================================================================
ROUPAS_EXTRA = ((239, 68, 68), (16, 185, 129), (245, 158, 11), (99, 102, 241))
PELOS_EXTRA = ((60, 50, 46), (245, 245, 240), (120, 80, 50))


def _variante(tipo: str, variante: int = 0) -> dict:
    """O desenho de cada tipo é o da biblioteca, igual em todos os vídeos. Só quando a história tem dois do mesmo
    tipo (dois meninos, dois cachorros), o 2º ganha outra roupa (ou outro pelo), sempre a mesma para o 2º."""
    base = dict(TIPOS[tipo])
    if variante <= 0:
        return base
    if "bicho" in base:
        base["pelo"] = PELOS_EXTRA[(variante - 1) % len(PELOS_EXTRA)]
        return base
    base["roupa"] = ROUPAS_EXTRA[(variante - 1) % len(ROUPAS_EXTRA)]
    if base.get("saia"):
        base["baixo"] = base["roupa"]
    return base


def variantes(elenco: dict[str, str]) -> dict[str, int]:
    """{nome: 0, 1, 2...}: a ordem de cada personagem entre os do mesmo tipo (na ordem da linha PERSONAGENS)."""
    vistos: dict[str, int] = {}
    out: dict[str, int] = {}
    for nome, tipo in elenco.items():
        out[nome] = vistos.get(tipo, 0)
        vistos[tipo] = out[nome] + 1
    return out


def _olhos(d: ImageDraw.ImageDraw, cx: float, cy: float, R: float, expr: str, f: float, olhar: str,
           pele: tuple) -> None:
    """Os olhos, as sobrancelhas e a boca de cada expressão (no mesmo jeito dos ícones: tinta escura e brilho)."""
    dx = {"d": 5, "e": -5}.get(olhar, 0)
    ex, ey = R * 0.38, cy + R * 0.04
    pisca = (f * 3) % 1.0 < 0.06 and expr not in ("dormindo", "chorando", "feliz")
    boca_y = cy + R * 0.5
    for s in (-1, 1):
        x = cx + s * ex
        if expr in ("dormindo", "chorando") or pisca:
            curva = -1 if expr == "chorando" else 1
            d.arc([(x - 11) * K, (ey - 8 + 6 * curva) * K, (x + 11) * K, (ey + 8 + 6 * curva) * K],
                  200 if curva > 0 else 20, 340 if curva > 0 else 160, fill=TINTA, width=5 * K)
        elif expr == "feliz":
            d.arc([(x - 11) * K, (ey - 6) * K, (x + 11) * K, (ey + 14) * K], 200, 340, fill=TINTA, width=6 * K)
        elif expr in ("surpreso", "assustado"):
            _el(d, x, ey, 13, 15, (255, 255, 255), 3)
            p = 5 if expr == "assustado" else 7
            _el(d, x + dx * 0.6, ey + 2, p, p + 1, TINTA)
            _el(d, x + dx * 0.6 - 2, ey - 1, 2, 2, (255, 255, 255))
        elif expr == "emocionado":
            _el(d, x + dx * 0.5, ey, 10, 12, TINTA)
            _el(d, x + dx * 0.5 - 3, ey - 4, 4, 4, (255, 255, 255))
            _el(d, x + dx * 0.5 + 3, ey + 4, 2, 2, (255, 255, 255))
        else:
            _el(d, x + dx * 0.5, ey + (4 if expr in ("triste", "pensativo") else 0), 7, 9, TINTA)
            _el(d, x + dx * 0.5 - 2, ey - 3, 2.4, 2.4, (255, 255, 255))
        # as sobrancelhas
        by = ey - 19
        if expr in ("triste", "chorando", "emocionado"):      # a ponta de dentro (perto do nariz) mais alta
            _ln(d, [(x - s * 10, by - 5), (x + s * 10, by + 3)], 4, TINTA)
        elif expr == "bravo":
            _ln(d, [(x - s * 11, by - 5), (x + s * 8, by + 4)], 5, TINTA)
        elif expr in ("surpreso", "assustado"):
            d.arc([(x - 11) * K, (by - 12) * K, (x + 11) * K, (by + 4) * K], 200, 340, fill=TINTA, width=4 * K)
        elif expr == "pensativo" and s > 0:
            _ln(d, [(x - 9, by - 4), (x + 9, by - 7)], 4, TINTA)
        else:
            _ln(d, [(x - 9, by), (x + 9, by - 1)], 4, TINTA)
    # as bochechas
    if expr in ("feliz", "emocionado", "surpreso"):
        for s in (-1, 1):
            _el(d, cx + s * R * 0.58, cy + R * 0.3, 10, 6, (255, 140, 150, 150))
    # a boca
    if expr == "feliz":
        _pol(d, [(cx - 16, boca_y - 4), (cx + 16, boca_y - 4), (cx + 10, boca_y + 9), (cx, boca_y + 12),
                 (cx - 10, boca_y + 9)], (150, 40, 60), 2.4)
        _el(d, cx, boca_y + 6, 6, 4, (240, 110, 130))
    elif expr in ("triste", "pensativo"):
        d.arc([(cx - 12) * K, (boca_y) * K, (cx + 12) * K, (boca_y + 16) * K], 200, 340, fill=TINTA, width=5 * K)
    elif expr == "chorando":
        _el(d, cx, boca_y + 6, 11, 9, (150, 40, 60), 2.4)
    elif expr in ("surpreso", "assustado"):
        _el(d, cx, boca_y + 4, 7, 9 if expr == "surpreso" else 6, (150, 40, 60), 2.4)
    elif expr == "emocionado":
        d.arc([(cx - 12) * K, (boca_y - 10) * K, (cx + 12) * K, (boca_y + 6) * K], 20, 160, fill=TINTA, width=5 * K)
    elif expr == "bravo":
        _ln(d, [(cx - 11, boca_y + 4), (cx + 11, boca_y + 2)], 5, TINTA)
    elif expr == "dormindo":
        _el(d, cx, boca_y + 4, 5, 4, (150, 40, 60))
    else:
        d.arc([(cx - 10) * K, (boca_y - 8) * K, (cx + 10) * K, (boca_y + 4) * K], 30, 150, fill=TINTA, width=4 * K)
    # as lágrimas (caem sem parar quando chora; uma só quando se emociona)
    if expr in ("chorando", "emocionado"):
        n = 2 if expr == "chorando" else 1
        for s in (-1, 1)[:n] if expr == "chorando" else (1,):
            for k in range(n):
                u = (f * 2 + k / n + (0.5 if s > 0 else 0)) % 1.0
                x = cx + s * ex + s * 4
                y = ey + 10 + u * R * 0.9
                _pol(d, [(x, y - 7), (x + 5, y + 3), (x, y + 7), (x - 5, y + 3)], (120, 200, 255), 1.6)
    if expr == "assustado":                       # a gota de suor
        _pol(d, [(cx + R * 0.86, cy - R * 0.5), (cx + R * 0.95, cy - R * 0.3), (cx + R * 0.86, cy - R * 0.2),
                 (cx + R * 0.77, cy - R * 0.3)], (150, 210, 255), 2)
    if expr == "dormindo":
        for k in range(2):
            u = (f + k * 0.5) % 1.0
            alvo = FC._SOBRE[0] or d
            alvo.text(((cx + R * 0.9 + u * 26) * K, (cy - R * 0.9 - u * 40) * K), "z", fill=(255, 255, 255, 220))


def _cabelo_atras(d: ImageDraw.ImageDraw, p: dict, cx: float, cy: float, R: float) -> None:
    c = p["cabelo"]
    est = p["penteado"]
    if est == "black":
        _el(d, cx, cy - R * 0.25, R * 1.28, R * 1.12, c, 6)
    elif est == "longo":
        _rr(d, cx - R * 1.05, cy - R * 0.6, cx + R * 1.05, cy + R * 1.45, R * 0.6, c, 6)
    elif est == "medio":
        _rr(d, cx - R * 1.08, cy - R * 0.7, cx + R * 1.08, cy + R * 0.9, R * 0.7, c, 6)
    elif est == "chiquinha":
        for s in (-1, 1):
            _el(d, cx + s * R * 1.15, cy + R * 0.2, R * 0.36, R * 0.62, c, 6)
    elif est == "coque":
        _el(d, cx, cy - R * 1.08, R * 0.46, R * 0.4, c, 6)


def _cabelo_frente(d: ImageDraw.ImageDraw, p: dict, cx: float, cy: float, R: float) -> None:
    c = p["cabelo"]
    est = p["penteado"]
    if est == "careca":                            # o avô: careca em cima, cabelo branco dos lados
        for s in (-1, 1):
            _el(d, cx + s * R * 0.9, cy - R * 0.05, R * 0.24, R * 0.4, c, 4)
        FC._luz(d, cx - R * 0.3, cy - R * 0.62, R * 0.24, R * 0.12, 170)
        return
    if est == "black":
        return
    topo = [(cx - R * 1.02, cy - R * 0.1), (cx - R * 0.9, cy - R * 0.72), (cx - R * 0.4, cy - R * 1.04),
            (cx + R * 0.2, cy - R * 1.08), (cx + R * 0.8, cy - R * 0.8), (cx + R * 1.02, cy - R * 0.1),
            (cx + R * 0.7, cy - R * 0.5), (cx + R * 0.15, cy - R * 0.56), (cx - R * 0.35, cy - R * 0.44),
            (cx - R * 0.8, cy - R * 0.35)]
    _pol(d, topo, c, 5)
    if "laco" in p.get("extras", ()):
        for s in (-1, 1):
            _pol(d, [(cx + R * 0.55, cy - R * 0.9), (cx + R * 0.55 + s * R * 0.34, cy - R * 1.12),
                     (cx + R * 0.55 + s * R * 0.34, cy - R * 0.68)], (236, 72, 153), 3)
        _el(d, cx + R * 0.55, cy - R * 0.9, R * 0.1, R * 0.1, (236, 72, 153), 3)


def _extras_rosto(d: ImageDraw.ImageDraw, p: dict, cx: float, cy: float, R: float) -> None:
    ex = p.get("extras", ())
    if "oculos" in ex:
        for s in (-1, 1):
            d.ellipse([(cx + s * R * 0.38 - 17) * K, (cy - 14) * K, (cx + s * R * 0.38 + 17) * K, (cy + 20) * K],
                      outline=TINTA, width=4 * K)
        _ln(d, [(cx - R * 0.38 + 17, cy + 2), (cx + R * 0.38 - 17, cy + 2)], 4, TINTA)
    if "bigode" in ex:
        for s in (-1, 1):
            _el(d, cx + s * 11, cy + R * 0.36, 13, 6, p["cabelo"], 3)
    if "barba" in ex:
        d.chord([(cx - R * 0.92) * K, (cy - R * 0.2) * K, (cx + R * 0.92) * K, (cy + R * 1.02) * K], 15, 165,
                 fill=p["cabelo"])


def _membro(d: ImageDraw.ImageDraw, a: tuple, b: tuple, c: tuple, w: float, cor: tuple) -> None:
    _traco(d, [a, b, c], w, cor)


def _humano(d: ImageDraw.ImageDraw, p: dict, expr: str, pose: str, f: float, olhar: str) -> None:
    """Uma pessoa de frente (cabeça grande, jeito de desenho animado). Coordenadas da folha 300 x 520."""
    crianca = p.get("crianca", False)
    cx = LARG_C / 2
    R = 70 if crianca else 64                   # cabeça grande (jeito de desenho animado; criança mais ainda)
    y_quadril = 412 if crianca else 362
    y_ombro = 322 if crianca else 240
    larg = 96 if crianca else 112
    pe_y = 505
    fase = f * 2 * math.pi
    # o corpo "respira" e anda
    bob = 0.0
    if pose == "anda":
        bob = -6 * abs(math.sin(fase * 2))
    elif pose == "corre":
        bob = -12 * abs(math.sin(fase * 2.6))
    elif pose == "pula":
        bob = -60 * max(0.0, math.sin(fase * 2)) ** 1.4
    elif pose == "senta":
        bob = 70 if not crianca else 56
    y_quadril += bob
    y_ombro += bob
    cy = y_ombro - R * 0.88
    # as pernas (atrás do corpo)
    for s in (-1, 1):
        hx = cx + s * larg * 0.22
        if pose in ("anda", "corre"):
            amp = 0.42 if pose == "anda" else 0.75
            ang = math.sin(fase * (2 if pose == "anda" else 2.6) + (0 if s < 0 else math.pi)) * amp
            comp = pe_y - y_quadril + bob * 0.0
            px, py = hx + math.sin(ang) * comp * 0.8, y_quadril + math.cos(ang) * comp
            joelho = ((hx + px) / 2 + 6, (y_quadril + py) / 2)
            _membro(d, (hx, y_quadril), joelho, (px, py), 20, p["baixo"] if not p.get("saia") else p["pele"])
            _el(d, px + 8, py + 2, 16, 9, p["sapato"], 4)
        elif pose == "senta":
            jx = hx + s * 6
            _membro(d, (hx, y_quadril), (jx, y_quadril + 30), (jx, pe_y), 20, p["baixo"] if not p.get("saia") else
                    p["pele"])
            _el(d, jx + 4, pe_y, 16, 9, p["sapato"], 4)
        else:
            py = pe_y + min(0.0, bob)
            _membro(d, (hx, y_quadril), (hx + s * 2, (y_quadril + py) / 2), (hx + s * 3, py), 20,
                    p["baixo"] if not p.get("saia") else p["pele"])
            _el(d, hx + s * 7, py + 2, 16, 9, p["sapato"], 4)
    # os braços: ângulos (ombro->cotovelo e cotovelo->mão) de cada pose (3.8: a conta fica em _braco)
    for s in (-1, 1):
        ombro, cot, mao = _braco(crianca, larg, y_ombro, y_quadril, pose, fase, s)
        _membro(d, ombro, cot, mao, 17, p["roupa"])
        _el(d, mao[0], mao[1], 11, 11, p["pele"], 4)
    # o corpo (a saia por cima das pernas)
    if p.get("saia"):
        _pol(d, [(cx - larg / 2 + 8, y_ombro + 70), (cx + larg / 2 - 8, y_ombro + 70),
                 (cx + larg / 2 + 16, y_quadril + 46), (cx - larg / 2 - 16, y_quadril + 46)], p["baixo"], 6)
    _rr(d, cx - larg / 2, y_ombro, cx + larg / 2, y_quadril + 10, 30, p["roupa"], 6)
    _rr(d, cx - larg / 2 + 10, y_ombro + 10, cx + larg / 2 - 10, y_ombro + 30, 10,
        tuple(min(255, int(v * 1.12)) for v in p["roupa"]))
    # a cabeça
    _cabelo_atras(d, p, cx, cy, R)
    _rr(d, cx - 12, cy + R * 0.7, cx + 12, y_ombro + 6, 6, p["pele"], 4)          # o pescoço
    _el(d, cx, cy, R, R * 1.0, p["pele"], 6)
    for s in (-1, 1):                                                              # as orelhas
        _el(d, cx + s * R * 0.98, cy + R * 0.08, R * 0.16, R * 0.22, p["pele"], 4)
    _extras_rosto(d, p, cx, cy, R) if "barba" in p.get("extras", ()) else None
    _olhos(d, cx, cy, R, expr, f, olhar, p["pele"])
    _cabelo_frente(d, p, cx, cy, R)
    if "barba" not in p.get("extras", ()):
        _extras_rosto(d, p, cx, cy, R)
    else:
        _extras_rosto(d, {**p, "extras": tuple(x for x in p["extras"] if x != "barba")}, cx, cy, R)


def _braco(crianca: bool, larg: float, y_ombro: float, y_quadril: float, pose: str, fase: float, s: int
           ) -> tuple[tuple, tuple, tuple]:
    """3.8: (ombro, cotovelo, mão) do braço `s` (-1 esquerdo, 1 direito na tela), nas coordenadas da folha."""
    cx = LARG_C / 2
    braco = (y_quadril - y_ombro) * (0.62 if crianca else 0.66)
    ox, oy = cx + s * (larg / 2 - 6), y_ombro + 16
    if pose == "acena" and s > 0:
        onda = math.sin(fase * 4) * 0.35
        a1, a2 = -1.1, -1.75 + onda
    elif pose == "abraca":
        a1, a2 = 0.15, -0.35
    elif pose == "aponta" and s > 0:                  # 3.8.3: apontando para o alto (sem entrar em quem está do lado)
        a1, a2 = -0.9, -1.0
    elif pose == "segura" and s > 0:                  # 3.8.3: o antebraço vem para a frente da barriga (segurando
        a1, a2 = 1.4, 2.64                            # na frente do corpo, sem a coisa sumir atrás do vizinho)
    elif pose == "pula":
        a1, a2 = -1.2, -1.6
    elif pose in ("anda", "corre"):
        amp = 0.35 if pose == "anda" else 0.7
        balanco = math.sin(fase * (2 if pose == "anda" else 2.6) + (math.pi if s < 0 else 0)) * amp
        a1, a2 = 1.25 + balanco, 1.05 + balanco * (1.5 if pose == "corre" else 1)
    else:
        a1, a2 = 1.38, 1.5

    def ponto(x: float, y: float, ang: float, comp: float) -> tuple[float, float]:
        return (x + s * math.cos(ang) * comp, y + math.sin(ang) * comp)
    cot = ponto(ox, oy, a1, braco * 0.52)
    return (ox, oy), cot, ponto(cot[0], cot[1], a2, braco * 0.5)


def mao_na_folha(tipo: str, variante: int, pose: str, fase: int, lado: int = 1) -> tuple[float, float] | None:
    """3.8: onde fica a mão (lado 1 = a da direita na tela) na folha 300 x 520 do personagem, na pose e na fase
    dele (a mesma conta do desenho). None para os bichos."""
    p = _variante(tipo if tipo in TIPOS else "menino", int(variante))
    if "bicho" in p:
        return None
    crianca = p.get("crianca", False)
    y_quadril = 412 if crianca else 362
    y_ombro = 322 if crianca else 240
    larg = 96 if crianca else 112
    f = ((int(fase) % FASES) / FASES) * 2 * math.pi
    bob = 0.0
    if pose == "anda":
        bob = -6 * abs(math.sin(f * 2))
    elif pose == "corre":
        bob = -12 * abs(math.sin(f * 2.6))
    elif pose == "pula":
        bob = -60 * max(0.0, math.sin(f * 2)) ** 1.4
    elif pose == "senta":
        bob = 70 if not crianca else 56
    return _braco(crianca, larg, y_ombro + bob, y_quadril + bob, pose, f, lado)[2]


def mao_na_tela(tipo: str, variante: int, pose: str, fase: int, sprite: Image.Image, px: float, py: float,
                lado: int = 1) -> tuple[float, float] | None:
    """3.8: a mão do personagem desenhado em (px, py) (o canto de cima do `sprite`), em pixels da tela."""
    m = mao_na_folha(tipo, variante, pose, fase, lado)
    if m is None:
        return None
    return px + m[0] * sprite.width / LARG_C, py + m[1] * sprite.height / ALT_C


def _bicho(d: ImageDraw.ImageDraw, p: dict, expr: str, pose: str, f: float) -> None:
    """O cachorro (vira-lata caramelo) e o gato, de lado (olhando para a direita)."""
    gato = p["bicho"] == "gato"
    fase = f * 2 * math.pi
    pelo, mancha = p["pelo"], p["mancha"]
    cxb, cyb = 140, 420
    rx, ry = (78, 40) if gato else (92, 48)
    deitado = pose in ("deita", "senta") or expr == "dormindo"
    bob = 0.0
    if pose in ("anda", "corre"):
        bob = -5 * abs(math.sin(fase * 2))
    elif pose == "pula":
        bob = -70 * max(0.0, math.sin(fase * 2)) ** 1.4
    cyb += bob + (32 if deitado else 0)
    # o rabo
    abana = math.sin(fase * (6 if (pose == "abana" or expr == "feliz") else 1.5)) * (0.5 if not gato else 0.25)
    base_r = (cxb - rx + 6, cyb - 10)
    if gato:
        pts = [base_r, (base_r[0] - 34, base_r[1] - 20 + 8 * abana), (base_r[0] - 46, base_r[1] - 70 + 12 * abana),
               (base_r[0] - 30, base_r[1] - 104)]
        _traco(d, pts, 14, pelo)
    else:
        ang = -0.9 + abana
        pts = [base_r, (base_r[0] - 40 * math.cos(ang), base_r[1] + 40 * math.sin(ang)),
               (base_r[0] - 64 * math.cos(ang - 0.4), base_r[1] + 64 * math.sin(ang - 0.4))]
        _traco(d, pts, 18, pelo)
    # as pernas
    patas = ((cxb - rx * 0.62, 0), (cxb - rx * 0.32, math.pi), (cxb + rx * 0.4, math.pi), (cxb + rx * 0.7, 0))
    for x, ph in patas:
        if deitado:
            _el(d, x + 18, cyb + ry * 0.72, 22, 11, pelo, 4)
            continue
        ang = math.sin(fase * (2 if pose == "anda" else 3) + ph) * (0.35 if pose in ("anda", "corre") else 0.0)
        comp = 62 if not gato else 54
        px, py = x + math.sin(ang) * comp, cyb + ry * 0.5 + math.cos(ang) * comp
        _traco(d, [(x, cyb + ry * 0.3), (px, py)], 18 if not gato else 15, pelo)
        _el(d, px + 4, py + 3, 13, 8, mancha if not gato else pelo, 4)
    # o corpo
    _el(d, cxb, cyb, rx, ry, pelo, 6)
    _el(d, cxb + 8, cyb + ry * 0.35, rx * 0.62, ry * 0.5, mancha)
    if gato:                                                     # as listras do gato
        for k in range(3):
            x = cxb - 30 + k * 24
            _ln(d, [(x, cyb - ry + 6), (x + 6, cyb - ry * 0.3)], 6, mancha)
    # a cabeça
    hx, hy = cxb + rx * 0.98, cyb - ry * 1.05 + (14 if deitado else 0)
    R = 46 if gato else 52
    if gato:
        for s in (-1, 1):                                        # as orelhas pontudas
            _pol(d, [(hx + s * R * 0.75, hy - R * 0.4), (hx + s * R * 0.62, hy - R * 1.35),
                     (hx + s * R * 0.05, hy - R * 0.75)], pelo, 5)
            _pol(d, [(hx + s * R * 0.62, hy - R * 0.55), (hx + s * R * 0.56, hy - R * 1.08),
                     (hx + s * R * 0.22, hy - R * 0.74)], (240, 170, 180))
    _el(d, hx, hy, R, R * 0.92, pelo, 6)
    if not gato:                                                 # o focinho e a orelha caída do cachorro
        _el(d, hx + R * 0.62, hy + R * 0.32, R * 0.5, R * 0.36, mancha, 5)
        _el(d, hx + R * 1.0, hy + R * 0.16, R * 0.17, R * 0.13, TINTA)
        orelha_y = hy - R * (0.1 if expr in ("triste", "chorando") else 0.45)
        _el(d, hx - R * 0.42, orelha_y + R * 0.35, R * 0.28, R * 0.55, (150, 96, 46), 5)
    else:
        _el(d, hx + R * 0.18, hy + R * 0.36, R * 0.32, R * 0.22, mancha)
        _pol(d, [(hx + R * 0.14, hy + R * 0.22), (hx + R * 0.3, hy + R * 0.22), (hx + R * 0.22, hy + R * 0.32)],
             (240, 140, 160), 2)
        for s in (-1, 1):                                        # os bigodes
            _ln(d, [(hx + R * 0.36, hy + R * 0.36), (hx + R * 1.1, hy + R * (0.26 + s * 0.12))], 2.5, TINTA)
    # os olhos e a boca
    ox = hx + R * 0.26
    oy = hy - R * 0.12
    pisca = (f * 3) % 1.0 < 0.06
    for s in ((-1, 1) if gato else (1,)):
        x = ox + s * R * 0.32 if gato else ox
        if expr in ("dormindo",) or pisca:
            d.arc([(x - 9) * K, (oy - 6) * K, (x + 9) * K, (oy + 8) * K], 200, 340, fill=TINTA, width=4 * K)
        elif expr == "feliz":
            d.arc([(x - 9) * K, (oy - 4) * K, (x + 9) * K, (oy + 12) * K], 200, 340, fill=TINTA, width=5 * K)
        elif expr in ("surpreso", "assustado"):
            _el(d, x, oy, 10, 12, (255, 255, 255), 3)
            _el(d, x + 2, oy + 1, 5, 6, TINTA)
        else:
            _el(d, x, oy + (3 if expr in ("triste", "chorando") else 0), 7 if not gato else 6, 9,
                TINTA if not gato else (80, 160, 90))
            if gato:
                _ln(d, [(x, oy - 5), (x, oy + 5)], 3, TINTA)
            _el(d, x - 2, oy - 3, 2.2, 2.2, (255, 255, 255))
        if expr in ("triste", "chorando"):
            _ln(d, [(x - 10, oy - 18), (x + 8, oy - 12)], 4, TINTA)
    if not gato:
        if expr == "feliz":                                      # a língua de fora
            _el(d, hx + R * 0.7, hy + R * 0.72, R * 0.16, R * 0.24, (240, 110, 130), 3)
        elif expr in ("triste", "chorando"):
            d.arc([(hx + R * 0.4) * K, (hy + R * 0.55) * K, (hx + R * 0.86) * K, (hy + R * 0.82) * K], 200, 340,
                  fill=TINTA, width=4 * K)
    # a coleira
    _rr(d, hx - R * 0.62, hy + R * 0.66, hx + R * 0.32, hy + R * 0.84, 6, p["coleira"], 3)
    _el(d, hx - R * 0.14, hy + R * 0.95, 7, 7, (250, 204, 21), 3)
    if expr == "chorando":                                       # a lágrima
        u = (f * 2) % 1.0
        _pol(d, [(ox, oy + 12 + u * 30 - 6), (ox + 4, oy + 12 + u * 30 + 2), (ox, oy + 12 + u * 30 + 6),
                 (ox - 4, oy + 12 + u * 30 + 2)], (120, 200, 255), 1.6)
    FC._luz(d, hx - R * 0.3, hy - R * 0.5, R * 0.24, R * 0.14, 120)


def personagem(tipo: str, variante: int, expr: str, pose: str, fase: int, olhar: str = "", virado: bool = False,
               alt: int = 520) -> Image.Image:
    """O personagem pronto (RGBA), com os pés no rodapé da imagem e altura `alt` (proporção da folha 300x520).
    Mesmo tipo (e mesma variante) = o mesmo desenho, sempre (o que muda é só a expressão, a pose e a fase).
    3.3: só o desenho no tamanho da folha fica guardado (_desenho); o tamanho final é feito na hora. Antes, cada
    altura (que muda a cada quadro com a câmera chegando perto) guardava uma imagem nova, e a memória passava de 4 GB
    numa história de um minuto."""
    im = _desenho(tipo if tipo in TIPOS else "menino", int(variante), expr, pose, int(fase) % FASES, olhar,
                  bool(virado))
    alt = max(8, int(alt))
    larg = max(1, int(round(LARG_C * alt / ALT_C)))
    if (larg, alt) == im.size:
        return im.copy()
    return im.resize((larg, alt), Image.LANCZOS if alt < im.height else Image.BICUBIC)


@lru_cache(maxsize=96)
def _desenho(tipo: str, variante: int, expr: str, pose: str, fase: int, olhar: str, virado: bool) -> Image.Image:
    """O desenho do personagem no tamanho da folha (2x), guardado (no máximo 96, uns 240 MB)."""
    p = _variante(tipo, variante)
    im = Image.new("RGBA", (LARG_C * K, ALT_C * K), (0, 0, 0, 0))
    sobre = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(im, "RGBA")
    FC._SOBRE[0] = ImageDraw.Draw(sobre, "RGBA")
    f = (fase % FASES) / FASES
    try:
        if "bicho" in p:
            _bicho(d, p, expr, pose, f)
        else:
            _humano(d, p, expr, pose, f, olhar)
    finally:
        FC._SOBRE[0] = None
    from PIL import ImageChops
    sobre.putalpha(ImageChops.darker(sobre.getchannel("A"), im.getchannel("A")))
    im = FC._acabamento(Image.alpha_composite(im, sobre))
    if virado:
        im = im.transpose(Image.FLIP_LEFT_RIGHT)
    return im


# ======================================================================
#  Os cenários (tela cheia, 1080 x 1920; o chão em Y_CHAO)
# ======================================================================
def _degrade(d: ImageDraw.ImageDraw, y0: int, y1: int, c0: tuple, c1: tuple) -> None:
    for y in range(y0, y1, 4):
        k = (y - y0) / max(1, y1 - y0)
        d.rectangle([0, y, W, y + 4], fill=tuple(int(a + (b - a) * k) for a, b in zip(c0, c1)))


def _por(im: Image.Image, nome: str, tam: int, cx: float, base: float, fase: int = 3) -> None:
    """3.5: põe um desenho da biblioteca no fundo (um móvel), com a base em `base` (y do pé dele)."""
    try:
        ic = FC.icone(nome, tam, fase)
        im.alpha_composite(ic, (int(cx - tam / 2), int(base - tam * 0.92)))
    except Exception:  # noqa: BLE001
        pass


def _moveis(nome: str, noite: bool) -> Image.Image:
    """3.5: cada cômodo com os seus móveis (os desenhos da biblioteca), por cima da parede e do piso."""
    base = _cenario_base("sala" if nome in ("sala", "quarto", "escritorio") else nome, noite).convert("RGBA")
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))           # os móveis numa camada (de noite, mais escuros)
    d = ImageDraw.Draw(im, "RGBA")
    if nome == "sala":
        _por(im, "sofa", 560, 560, Y_CHAO - 30)
        _por(im, "tv", 300, 930, Y_CHAO - 200)
        d.rectangle([800, Y_CHAO - 220, 1060, Y_CHAO - 40], fill=(150, 98, 62), outline=TINTA, width=6)
        _por(im, "vaso", 230, 120, Y_CHAO - 30)            # 3.9.1: a planta no vaso (era uma flor solta no chão)
    elif nome == "quarto":
        _por(im, "cama", 620, 580, Y_CHAO - 10)
        d.rectangle([860, 560, 1060, Y_CHAO - 40], fill=(196, 132, 78), outline=TINTA, width=6)   # o armário
        d.line([(960, 580), (960, Y_CHAO - 60)], fill=TINTA, width=5)
        for x in (940, 980):
            d.ellipse([x - 8, 880, x + 8, 896], fill=(255, 214, 64), outline=TINTA, width=3)
        _por(im, "ursinho", 150, 110, Y_CHAO - 30)
    elif nome == "escritorio":
        _por(im, "mesa", 520, 760, Y_CHAO - 20)
        _por(im, "laptop", 220, 760, Y_CHAO - 300)
        d.rectangle([40, 300, 380, 330], fill=(160, 104, 58), outline=TINTA, width=5)           # a estante
        d.rectangle([40, 470, 380, 500], fill=(160, 104, 58), outline=TINTA, width=5)
        for k, cor in enumerate(((232, 60, 60), (64, 156, 255), (90, 190, 90), (255, 196, 40), (168, 85, 247))):
            d.rectangle([60 + k * 56, 210 + (k % 2) * 16, 104 + k * 56, 300], fill=cor, outline=TINTA, width=4)
        _por(im, "papeis", 130, 120, 470)
        _por(im, "cadeira", 300, 520, Y_CHAO - 10)
    elif nome == "cozinha":
        _por(im, "panela", 200, 330, 700)
        _por(im, "garrafa", 120, 720, 690)
        _por(im, "tigela", 140, 930, 372)          # 3.8.3: em cima da geladeira (antes flutuava na frente da porta)
    elif nome == "sotao":
        _por(im, "caixa", 300, 180, Y_CHAO - 10)
        _por(im, "caixa", 220, 330, Y_CHAO - 10)
        _por(im, "caixa", 200, 900, Y_CHAO - 10)
        _por(im, "retrato", 170, 950, 760)
    elif nome == "loja":
        for k, prod in enumerate(("garrafa", "leite", "pao", "maca", "chocolate", "queijo", "banana", "ovo")):
            x = 150 + (k % 4) * 260
            y = 520 + (k // 4) * 300
            _por(im, prod, 130, x, y)
    elif nome == "praia":
        _por(im, "palmeira", 460, 160, Y_CHAO + 40)
        _por(im, "guarda_chuva", 360, 880, Y_CHAO + 60)
    elif nome == "fazenda":
        _por(im, "vaca", 260, 880, Y_CHAO - 140)
        _por(im, "galinha", 140, 120, Y_CHAO + 40)
    if noite:
        r, g, b, a = im.split()
        rgb = Image.merge("RGB", (r, g, b)).point(lambda v: int(v * 0.55))
        im = Image.merge("RGBA", (*rgb.split(), a))
    base.alpha_composite(im)
    return base.convert("RGB")


def _ceu_chao(d: ImageDraw.ImageDraw, noite: bool, chao: tuple, y_chao: int = Y_CHAO - 60) -> None:
    _degrade(d, 0, y_chao, *(((22, 28, 66), (60, 54, 110)) if noite else ((120, 190, 245), (214, 236, 252))))
    d.rectangle([0, y_chao, W, H], fill=tuple(int(v * (0.55 if noite else 1)) for v in chao))


def _estrelas(d: ImageDraw.ImageDraw, n: int = 60, y_max: int = 900, semente: int = 5) -> None:
    import random as _r
    rnd = _r.Random(semente)
    for _ in range(n):
        x, y, r = rnd.uniform(0, W), rnd.uniform(0, y_max), rnd.uniform(2, 5)
        d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 250, 220))


def _lugar_37(nome: str, noite: bool) -> Image.Image:
    """3.7: os lugares novos das Histórias (o fundo e as coisas que moram nele)."""
    im = Image.new("RGBA", (W, H), (30, 24, 40, 255))
    d = ImageDraw.Draw(im, "RGBA")
    yc = Y_CHAO - 60
    if nome == "banheiro":
        d.rectangle([0, 0, W, Y_CHAO], fill=(214, 238, 246))
        for y in range(0, Y_CHAO, 80):
            for x in range(0, W, 80):
                d.rectangle([x + 3, y + 3, x + 77, y + 77], outline=(186, 220, 232), width=3)
        d.rectangle([0, Y_CHAO, W, H], fill=(236, 236, 244))
        d.rounded_rectangle([600, 900, 1060, Y_CHAO - 10], 60, fill=(250, 250, 255), outline=TINTA, width=8)  # banheira
        d.rectangle([980, 520, 1000, 900], fill=(170, 176, 190))
        d.ellipse([930, 480, 1040, 540], fill=(200, 206, 220), outline=TINTA, width=6)      # o chuveiro
        _por(im, "espelho", 300, 230, 820)
        _por(im, "escova", 120, 120, 980)
    elif nome == "quintal":
        _ceu_chao(d, noite, (110, 190, 96))
        for x in range(0, W, 90):                                                   # a cerca
            d.rectangle([x, yc - 230, x + 60, yc + 20], fill=(250, 246, 236), outline=TINTA, width=4)
        d.rectangle([0, yc - 170, W, yc - 140], fill=(250, 246, 236), outline=TINTA, width=4)
        _por(im, "arvore", 560, 170, yc + 60)
        for k, x in enumerate((640, 760, 880, 1000)):
            _por(im, "flor", 150, x, yc + 50 + (k % 2) * 30)
        _por(im, "casa", 360, 880, yc - 120)
    elif nome == "restaurante":
        d.rectangle([0, 0, W, Y_CHAO], fill=(250, 224, 190))
        d.rectangle([0, 0, W, 120], fill=(200, 60, 50))
        for x in range(0, W, 120):
            d.rectangle([x, 120, x + 60, 170], fill=(200, 60, 50))
        for y in range(Y_CHAO, H, 80):                                              # o piso xadrez
            for x in range(0, W, 80):
                if ((x + y) // 80) % 2:
                    d.rectangle([x, y, x + 80, y + 80], fill=(60, 56, 70))
                else:
                    d.rectangle([x, y, x + 80, y + 80], fill=(240, 240, 240))
        d.rectangle([60, 300, 460, 620], fill=(150, 210, 255), outline=TINTA, width=8)  # a janela
        for x0 in (140, 820):                                                       # as mesas com toalha
            d.rectangle([x0 - 150, 1000, x0 + 150, 1060], fill=(230, 70, 70), outline=TINTA, width=6)
            d.rectangle([x0 - 20, 1060, x0 + 20, Y_CHAO - 10], fill=(120, 80, 60))
        _por(im, "prato", 150, 140, 1010)
        _por(im, "pizza", 160, 820, 1010)
        _por(im, "garrafa", 110, 900, 1000)
    elif nome == "biblioteca":
        d.rectangle([0, 0, W, Y_CHAO], fill=(120, 80, 56))
        cores = [(230, 70, 70), (70, 150, 240), (90, 190, 100), (255, 200, 60), (170, 110, 220), (240, 140, 60)]
        for linha, y in enumerate(range(120, Y_CHAO - 200, 230)):                 # as estantes cheias
            d.rectangle([20, y + 190, W - 20, y + 215], fill=(90, 58, 40), outline=TINTA, width=4)
            x = 40
            k = linha * 3
            while x < W - 60:
                larg = 34 + (k * 7) % 26
                alt = 140 + (k * 13) % 50
                d.rectangle([x, y + 190 - alt, x + larg, y + 190], fill=cores[k % len(cores)], outline=TINTA,
                            width=3)
                x += larg + 4
                k += 1
        d.rectangle([0, Y_CHAO, W, H], fill=(150, 104, 70))
        _por(im, "mesa", 460, 540, Y_CHAO + 10)
        _por(im, "livro", 140, 540, Y_CHAO - 300)
    elif nome == "parque":
        _ceu_chao(d, noite, (110, 190, 96))
        d.line([(120, 420), (120, yc + 10)], fill=TINTA, width=14)                  # o balanço
        d.line([(420, 420), (420, yc + 10)], fill=TINTA, width=14)
        d.line([(100, 420), (440, 420)], fill=(230, 70, 70), width=20)
        for x in (200, 340):
            d.line([(x, 420), (x, 800)], fill=(90, 90, 100), width=6)
        d.rectangle([180, 800, 360, 830], fill=(255, 200, 60), outline=TINTA, width=5)
        d.polygon([(640, 500), (700, 500), (1040, yc), (960, yc)], fill=(70, 150, 240), outline=TINTA)  # o escorregador
        d.line([(660, 500), (660, yc)], fill=TINTA, width=12)
        _por(im, "arvore", 420, 900, yc + 40)
        _por(im, "balao", 170, 820, 360)
    elif nome == "rio":
        _ceu_chao(d, noite, (110, 190, 96))
        _por(im, "montanha", 520, 260, 860)
        d.rectangle([0, 980, W, 1240], fill=(64, 150, 230) if not noite else (30, 60, 110))       # a água
        for k in range(10):
            y = 1010 + k * 24
            d.line([(60 + (k % 2) * 90, y), (300 + (k % 2) * 90, y)], fill=(200, 236, 255, 150), width=5)
            d.line([(560 - (k % 2) * 60, y + 8), (860, y + 8)], fill=(200, 236, 255, 130), width=5)
        _por(im, "ponte", 640, 660, 1110)
        _por(im, "peixe", 120, 200, 1150)
        _por(im, "arvore", 360, 120, 990)
    elif nome == "montanha":
        _ceu_chao(d, noite, (120, 170, 100))
        for x0, alt, cor in ((-200, 900, (120, 130, 150)), (300, 1100, (100, 110, 132)), (700, 860, (130, 140, 160))):
            d.polygon([(x0, yc), (x0 + 450, yc - alt * 0.75), (x0 + 900, yc)], fill=cor, outline=TINTA)
            d.polygon([(x0 + 450, yc - alt * 0.75), (x0 + 380, yc - alt * 0.6), (x0 + 450, yc - alt * 0.63),
                       (x0 + 520, yc - alt * 0.6)], fill=(250, 250, 255))                 # o pico de neve
        d.line([(200, H), (420, yc + 40), (640, yc)], fill=(200, 170, 120), width=40)   # a trilha
        _por(im, "arvore", 300, 940, yc + 80)
    elif nome == "acampamento":
        _ceu_chao(d, True if noite or True else noite, (60, 110, 64))
        _estrelas(d, 70, 700)
        _por(im, "lua", 200, 860, 360)
        for x in (60, 980):
            _por(im, "arvore", 480, x, yc + 40)
        d.polygon([(280, yc + 20), (520, yc - 340), (760, yc + 20)], fill=(240, 140, 60), outline=TINTA)  # a barraca
        d.polygon([(470, yc + 20), (520, yc - 240), (570, yc + 20)], fill=(120, 60, 30))
        _por(im, "fogo", 220, 540, Y_CHAO + 120)
    elif nome == "estacao":
        d.rectangle([0, 0, W, Y_CHAO], fill=(214, 220, 232))
        d.rectangle([0, 0, W, 160], fill=(90, 96, 120))
        for x in range(60, W, 240):
            d.rectangle([x, 160, x + 30, Y_CHAO], fill=(120, 126, 150), outline=TINTA, width=3)
        d.rectangle([0, Y_CHAO - 40, W, Y_CHAO], fill=(255, 214, 60))                     # a faixa amarela
        d.rectangle([0, Y_CHAO, W, H], fill=(150, 150, 160))
        _por(im, "trem", 700, 540, Y_CHAO - 80)
        _por(im, "relogio", 180, 540, 330)
    elif nome == "aeroporto":
        _ceu_chao(d, noite, (150, 150, 160), Y_CHAO - 160)
        d.rectangle([0, Y_CHAO - 160, W, Y_CHAO - 20], fill=(80, 84, 96))
        for x in range(0, W, 160):
            d.rectangle([x + 40, Y_CHAO - 96, x + 120, Y_CHAO - 84], fill=(250, 250, 250))
        d.rectangle([760, 520, 860, Y_CHAO - 160], fill=(220, 224, 236), outline=TINTA, width=6)  # a torre
        d.rectangle([720, 440, 900, 540], fill=(120, 190, 240), outline=TINTA, width=6)
        _por(im, "aviao", 520, 360, 760)
    elif nome == "festa":
        d.rectangle([0, 0, W, Y_CHAO], fill=(255, 236, 214))
        d.rectangle([0, Y_CHAO, W, H], fill=(220, 180, 140))
        cores = [(230, 70, 70), (70, 150, 240), (90, 190, 100), (255, 200, 60), (170, 110, 220)]
        for fila, y0 in enumerate((120, 260)):                                      # as bandeirinhas
            for k in range(12):
                x = k * 96 + fila * 48
                d.polygon([(x, y0), (x + 80, y0), (x + 40, y0 + 80)], fill=cores[(k + fila) % 5], outline=TINTA)
            d.line([(0, y0), (W, y0)], fill=TINTA, width=4)
        for k, x in enumerate((110, 970, 220)):
            _por(im, "balao", 220, x, 640 + (k % 2) * 120)
        d.rectangle([300, 1000, 780, 1060], fill=(255, 255, 255), outline=TINTA, width=6)
        d.rectangle([340, 1060, 380, Y_CHAO], fill=(150, 104, 70))
        d.rectangle([700, 1060, 740, Y_CHAO], fill=(150, 104, 70))
        _por(im, "bolo", 260, 540, 1010)
        _por(im, "presente", 150, 380, 1010)
    elif nome == "quadra":
        _ceu_chao(d, noite, (70, 170, 80), 700)
        for y in range(700, H, 120):
            d.rectangle([0, y, W, y + 60], fill=(80, 184, 90) if not noite else (40, 90, 48))
        d.line([(0, 1100), (W, 1100)], fill=(250, 250, 250), width=8)
        d.ellipse([340, 960, 740, 1240], outline=(250, 250, 250), width=8)
        d.rectangle([380, 520, 700, 720], outline=(250, 250, 250), width=14)       # a trave
        for x in range(390, 700, 30):
            d.line([(x, 530), (x, 710)], fill=(230, 230, 236, 120), width=2)
        _por(im, "bola", 150, 760, Y_CHAO + 60)
    elif nome == "castelo":
        _ceu_chao(d, noite, (110, 180, 96))
        _por(im, "castelo", 900, 540, yc + 80)
        _por(im, "bandeira", 150, 870, 420)
    elif nome == "espaco":
        d.rectangle([0, 0, W, H], fill=(14, 12, 34))
        _estrelas(d, 140, H, 9)
        d.ellipse([-300, Y_CHAO - 80, W + 300, H + 900], fill=(150, 140, 170), outline=TINTA, width=8)  # o chão da lua
        for x, y, r in ((200, 1420, 60), (700, 1520, 90), (920, 1380, 40)):
            d.ellipse([x - r, y - r * 0.4, x + r, y + r * 0.4], fill=(120, 110, 140))
        _por(im, "planeta", 360, 800, 560)
        _por(im, "foguete", 260, 180, 700)
    elif nome == "fundo_mar":
        _degrade(d, 0, H, (40, 150, 210), (10, 40, 90))
        d.rectangle([0, Y_CHAO, W, H], fill=(214, 190, 130))
        for x in (60, 180, 900, 1010):                                              # as algas
            pts = [(x + 20 * math.sin(k / 2), Y_CHAO - k * 40) for k in range(14)]
            d.line(pts, fill=(60, 160, 90), width=22)
        _por(im, "peixe", 160, 820, 520)
        _por(im, "polvo", 220, 230, Y_CHAO + 40)
        _por(im, "caranguejo", 140, 960, Y_CHAO + 60)
    elif nome == "deserto":
        _ceu_chao(d, noite, (240, 206, 130), 1000)
        d.ellipse([-400, 900, 700, 1500], fill=(236, 196, 118))
        d.ellipse([400, 960, 1500, 1500], fill=(244, 210, 140))
        d.ellipse([780, 160, 940, 320], fill=(255, 220, 120) if not noite else (250, 245, 220))
        _por(im, "cacto", 300, 160, Y_CHAO + 20)
        _por(im, "cacto", 220, 960, Y_CHAO - 30)
        _por(im, "piramide", 420, 720, 1010)
    elif nome == "neve":
        _ceu_chao(d, noite, (246, 248, 255), 1000)
        d.ellipse([-300, 900, 700, 1400], fill=(236, 242, 252))
        d.ellipse([500, 940, 1400, 1400], fill=(250, 252, 255))
        for x, alt in ((120, 420), (960, 520)):                                    # os pinheiros
            d.polygon([(x - 150, 1100), (x, 1100 - alt), (x + 150, 1100)], fill=(40, 110, 70), outline=TINTA)
            d.polygon([(x - 60, 1100 - alt * 0.55), (x, 1100 - alt), (x + 60, 1100 - alt * 0.55)],
                      fill=(250, 252, 255))
        for cy, r in ((1140, 110), (980, 80), (860, 56)):                            # o boneco de neve
            d.ellipse([560 - r, cy - r, 560 + r, cy + r], fill=(255, 255, 255), outline=TINTA, width=6)
        d.polygon([(560, 860), (620, 870), (560, 880)], fill=(255, 140, 40))
        d.ellipse([536, 840, 548, 852], fill=TINTA)
        d.ellipse([572, 840, 584, 852], fill=TINTA)
    if noite and nome not in ("espaco", "acampamento", "fundo_mar"):
        im.alpha_composite(Image.new("RGBA", (W, H), (20, 24, 70, 80)))
    return im.convert("RGB")


@lru_cache(maxsize=24)
def cenario(nome: str, noite: bool = False) -> Image.Image:
    """O fundo da cena, desenhado em código (sempre igual para o mesmo cenário).
    3.5: mais lugares (sala, cozinha, quarto, escritório, sótão, loja, praia e fazenda), com móveis."""
    nome = "sala" if nome == "casa" else nome
    if nome in FFA.NOVOS:                                 # 3.9: os lugares de fantasia
        try:
            return FFA.lugar(nome, noite).filter(ImageFilter.SMOOTH)
        except Exception:  # noqa: BLE001
            nome = "fundo"
    if nome in NOVOS_37:                                  # 3.7: os lugares novos
        try:
            return _lugar_37(nome, noite).filter(ImageFilter.SMOOTH)
        except Exception:  # noqa: BLE001
            nome = "fundo"
    if nome in ("sala", "quarto", "escritorio", "cozinha", "sotao", "loja", "praia", "fazenda"):
        try:
            return _moveis(nome, noite).filter(ImageFilter.SMOOTH)
        except Exception:  # noqa: BLE001 — sem os móveis, a sala de sempre
            nome = "sala"
    return _cenario_base(nome, noite).filter(ImageFilter.SMOOTH)


def _cenario_base(nome: str, noite: bool = False) -> Image.Image:
    """As paredes, o chão e o céu de cada lugar (sem os móveis da biblioteca)."""
    nome = "sala" if nome == "casa" else nome
    nome = nome if nome in CENARIOS else "fundo"
    im = Image.new("RGB", (W, H), (30, 24, 40))
    d = ImageDraw.Draw(im, "RGBA")
    ceu = ((22, 28, 66), (60, 54, 110)) if noite else ((120, 190, 245), (214, 236, 252))
    if nome == "cozinha":                                            # 3.5: azulejo, bancada e geladeira
        d.rectangle([0, 0, W, Y_CHAO], fill=(236, 240, 226) if not noite else (110, 116, 110))
        for y in range(0, 760, 70):
            for x in range(0, W, 70):
                d.rectangle([x + 3, y + 3, x + 67, y + 67], outline=(210, 220, 206), width=3)
        d.rectangle([0, 700, 760, 760], fill=(200, 200, 210), outline=TINTA, width=6)        # a bancada
        d.rectangle([0, 760, 760, Y_CHAO], fill=(176, 118, 70), outline=TINTA, width=6)
        for x in (0, 253, 506):
            d.rectangle([x + 20, 800, x + 233, Y_CHAO - 30], outline=TINTA, width=5)
            d.rectangle([x + 110, 840, x + 140, 852], fill=(220, 220, 230), outline=TINTA, width=3)
        d.rectangle([240, 640, 420, 700], fill=(60, 64, 80), outline=TINTA, width=5)        # o fogão
        d.rectangle([800, 360, 1060, Y_CHAO], fill=(240, 244, 250), outline=TINTA, width=7)  # a geladeira
        d.line([(800, 640), (1060, 640)], fill=TINTA, width=6)
        d.rectangle([830, 420, 846, 600], fill=(170, 176, 190))
        d.rectangle([830, 680, 846, 860], fill=(170, 176, 190))
        d.rectangle([0, Y_CHAO, W, H], fill=(214, 214, 222) if not noite else (110, 110, 120))   # o piso
        for x in range(0, W, 120):
            d.line([(x, Y_CHAO), (x - 60, H)], fill=(190, 190, 200), width=3)
    elif nome == "sotao":                                            # 3.5: telhado inclinado e luz fraca
        d.rectangle([0, 0, W, H], fill=(120, 90, 66) if not noite else (70, 54, 44))
        d.polygon([(0, 0), (W, 0), (W, 220), (0, 620)], fill=(90, 64, 46))
        for k in range(8):
            y0 = 620 - k * 52
            d.line([(0, y0), (W, y0 - 400 + k * 0)], fill=(70, 50, 36), width=10)
        d.ellipse([430, 300, 650, 520], fill=(150, 210, 250) if not noite else (40, 50, 90), outline=TINTA, width=10)
        d.line([(540, 300), (540, 520)], fill=TINTA, width=8)
        d.line([(430, 410), (650, 410)], fill=TINTA, width=8)
        d.polygon([(500, 520), (580, 520), (760, Y_CHAO), (320, Y_CHAO)], fill=(255, 240, 180, 40))
        d.rectangle([0, Y_CHAO, W, H], fill=(140, 100, 66))
        for y in range(Y_CHAO + 40, H, 70):
            d.line([(0, y), (W, y)], fill=(110, 78, 52), width=4)
    elif nome == "loja":                                             # 3.5: prateleiras e balcão
        d.rectangle([0, 0, W, Y_CHAO], fill=(250, 236, 214) if not noite else (120, 110, 100))
        d.rectangle([0, 0, W, 140], fill=(230, 60, 60))
        for k in range(0, W, 120):
            d.rectangle([k, 140, k + 60, 200], fill=(230, 60, 60))
            d.rectangle([k + 60, 140, k + 120, 200], fill=(250, 250, 250))
        for y in (540, 840):
            d.rectangle([40, y, 1040, y + 26], fill=(176, 118, 70), outline=TINTA, width=5)
        d.rectangle([0, Y_CHAO - 260, W, Y_CHAO - 230], fill=(150, 98, 62), outline=TINTA, width=5)   # o balcão
        d.rectangle([0, Y_CHAO - 230, W, Y_CHAO], fill=(196, 132, 78), outline=TINTA, width=5)
        d.rectangle([0, Y_CHAO, W, H], fill=(210, 200, 186))
        for x in range(0, W, 140):
            d.line([(x, Y_CHAO), (x, H)], fill=(190, 180, 166), width=3)
    elif nome == "praia":                                            # 3.5: céu, mar e areia
        _degrade(d, 0, 900, *ceu)
        d.ellipse([780, 160, 940, 320], fill=(255, 220, 120) if not noite else (250, 245, 220))
        d.rectangle([0, 900, W, 1180], fill=(54, 140, 220) if not noite else (24, 50, 100))
        for k in range(9):
            y = 940 + k * 28
            d.line([(40 + (k % 2) * 60, y), (300 + (k % 2) * 60, y)], fill=(200, 236, 255, 140), width=5)
            d.line([(560 - (k % 2) * 40, y + 10), (820, y + 10)], fill=(200, 236, 255, 120), width=5)
        d.rectangle([0, 1180, W, H], fill=(246, 216, 150) if not noite else (120, 110, 90))
        for k in range(40):
            x, y = (k * 137) % W, 1200 + (k * 89) % 700
            d.ellipse([x, y, x + 6, y + 6], fill=(220, 186, 120))
    elif nome == "fazenda":                                          # 3.5: morros, cerca e celeiro
        _degrade(d, 0, Y_CHAO, *ceu)
        d.ellipse([780, 160, 940, 320], fill=(255, 220, 120) if not noite else (250, 245, 220))
        verde = (96, 176, 86) if not noite else (40, 80, 50)
        d.ellipse([-300, 860, 700, 1500], fill=tuple(max(0, v - 20) for v in verde))
        d.ellipse([400, 820, 1400, 1500], fill=verde)
        d.rectangle([0, Y_CHAO - 60, W, H], fill=verde)
        d.rectangle([90, 560, 430, Y_CHAO - 60], fill=(200, 60, 50), outline=TINTA, width=7)     # o celeiro
        d.polygon([(60, 560), (260, 400), (460, 560)], fill=(160, 44, 40), outline=TINTA)
        d.rectangle([200, 820, 320, Y_CHAO - 60], fill=(120, 40, 36), outline=TINTA, width=5)
        d.line([(200, 820), (320, Y_CHAO - 60)], fill=(250, 250, 250), width=6)
        d.line([(320, 820), (200, Y_CHAO - 60)], fill=(250, 250, 250), width=6)
        for x in range(0, W, 110):                                   # a cerca
            d.rectangle([x, Y_CHAO - 150, x + 18, Y_CHAO - 40], fill=(230, 214, 180), outline=TINTA, width=3)
        for y in (Y_CHAO - 130, Y_CHAO - 80):
            d.rectangle([0, y, W, y + 14], fill=(230, 214, 180), outline=TINTA, width=3)
    elif nome == "sala":
        parede = (226, 196, 160) if not noite else (120, 96, 98)
        d.rectangle([0, 0, W, Y_CHAO], fill=parede)
        for x in range(0, W, 90):                                    # o papel de parede
            d.line([(x, 0), (x, Y_CHAO)], fill=tuple(max(0, v - 10) for v in parede), width=3)
        jx0, jy0, jx1, jy1 = 120, 380, 520, 820                      # a janela
        d.rectangle([jx0 - 18, jy0 - 18, jx1 + 18, jy1 + 18], fill=(250, 250, 245), outline=TINTA, width=8)
        for y in range(jy0, jy1 + 1):
            k = (y - jy0) / (jy1 - jy0)
            d.line([(jx0, y), (jx1, y)], fill=tuple(int(a + (b - a) * k) for a, b in zip(*ceu)), width=1)
        if noite:
            d.ellipse([jx1 - 130, jy0 + 50, jx1 - 60, jy0 + 120], fill=(250, 245, 220))
        else:
            d.ellipse([jx0 + 40, jy0 + 70, jx0 + 190, jy0 + 120], fill=(255, 255, 255, 230))
        d.line([((jx0 + jx1) / 2, jy0), ((jx0 + jx1) / 2, jy1)], fill=(250, 250, 245), width=12)
        d.line([(jx0, (jy0 + jy1) / 2), (jx1, (jy0 + jy1) / 2)], fill=(250, 250, 245), width=12)
        d.rectangle([640, 430, 920, 640], fill=(250, 240, 220), outline=TINTA, width=8)     # o quadro
        d.ellipse([700, 470, 780, 550], fill=(255, 196, 94))
        d.polygon([(660, 620), (760, 520), (840, 600), (900, 560), (900, 620)], fill=(74, 160, 110))
        d.rectangle([0, Y_CHAO - 40, W, Y_CHAO], fill=(176, 124, 84))                     # o rodapé
        d.rectangle([0, Y_CHAO, W, H], fill=(150, 98, 62) if not noite else (96, 64, 44))     # o piso de madeira
        for y in range(Y_CHAO + 40, H, 70):
            d.line([(0, y), (W, y)], fill=(120, 78, 50), width=4)
        d.ellipse([140, Y_CHAO + 60, 940, Y_CHAO + 260], fill=(200, 80, 90, 200))          # o tapete
        d.rectangle([900, 410, 920, 440], fill=(120, 90, 60), outline=TINTA, width=4)     # 3.8: a arandela
        d.polygon([(866, 330), (954, 330), (980, 410), (840, 410)], fill=(255, 226, 150) if noite else (250, 236, 200),
                  outline=TINTA)
        if noite:
            d.ellipse([820, 290, 1000, 470], fill=(255, 220, 140, 90))                       # acesa de noite
    elif nome in ("rua", "praca", "floresta"):
        _degrade(d, 0, Y_CHAO, *ceu)
        if noite:
            for k in range(60):
                x, y = (k * 197) % W, (k * 131) % 900
                d.ellipse([x, y, x + 4, y + 4], fill=(255, 255, 255, 200))
            d.ellipse([780, 180, 900, 300], fill=(250, 245, 220))
        else:
            d.ellipse([800, 160, 960, 320], fill=(255, 220, 120))
        if nome == "rua":
            cores = ((244, 114, 182), (250, 204, 21), (96, 165, 250), (74, 222, 128), (251, 146, 60))
            x = -40
            k = 0
            while x < W:                                             # as casinhas coloridas
                larg = 230
                alt = 360 + (k % 3) * 70
                y0 = Y_CHAO - 120 - alt
                cor = cores[k % len(cores)]
                cor = tuple(int(v * (0.55 if noite else 1.0)) for v in cor)
                d.rectangle([x, y0, x + larg, Y_CHAO - 120], fill=cor, outline=TINTA, width=6)
                d.polygon([(x - 14, y0), (x + larg / 2, y0 - 90), (x + larg + 14, y0)], fill=(176, 72, 66),
                          outline=TINTA)
                for jx in (x + 40, x + 140):
                    luz = (255, 214, 120) if noite else (190, 226, 250)
                    d.rectangle([jx, y0 + 60, jx + 50, y0 + 130], fill=luz, outline=TINTA, width=4)
                d.rectangle([x + 90, Y_CHAO - 250, x + 140, Y_CHAO - 120], fill=(110, 70, 50), outline=TINTA,
                            width=4)
                x += larg + 10
                k += 1
            d.rectangle([0, Y_CHAO - 120, W, Y_CHAO], fill=(180, 180, 186))                  # a calçada
            d.rectangle([0, Y_CHAO, W, H], fill=(70, 72, 80))                                # a rua
            for x in range(40, W, 220):
                d.rectangle([x, Y_CHAO + 260, x + 120, Y_CHAO + 280], fill=(240, 240, 240))
            d.rectangle([940, Y_CHAO - 620, 956, Y_CHAO - 120], fill=(60, 60, 70))           # o poste
            d.ellipse([900, Y_CHAO - 660, 1000, Y_CHAO - 590], fill=(255, 230, 150) if noite else (230, 230, 230),
                      outline=TINTA, width=5)
        else:
            verde = (74, 160, 90) if nome == "praca" else (40, 110, 60)
            verde = tuple(int(v * (0.5 if noite else 1.0)) for v in verde)
            d.rectangle([0, Y_CHAO - 60, W, H], fill=verde)                                   # a grama
            n_arv = 3 if nome == "praca" else 7
            for k in range(n_arv):                                   # as árvores
                x = 90 + k * (W - 180) / max(1, n_arv - 1)
                alt = 520 if nome == "praca" else 640 + (k % 2) * 120
                tronco = (110, 70, 44)
                d.rectangle([x - 26, Y_CHAO - alt * 0.45, x + 26, Y_CHAO - 40], fill=tronco, outline=TINTA, width=6)
                cor = (46, 140, 70) if nome == "praca" else (30, 100, 56)
                cor = tuple(int(v * (0.55 if noite else 1.0)) for v in cor)
                for dx, dy, r in ((0, -alt * 0.62, 150), (-90, -alt * 0.48, 110), (90, -alt * 0.48, 110)):
                    d.ellipse([x + dx - r, Y_CHAO + dy - r, x + dx + r, Y_CHAO + dy + r], fill=cor, outline=TINTA,
                              width=6)
            if nome == "praca":
                d.rectangle([380, Y_CHAO - 140, 700, Y_CHAO - 110], fill=(170, 110, 70), outline=TINTA, width=5)
                d.rectangle([390, Y_CHAO - 110, 410, Y_CHAO - 50], fill=(90, 90, 100))
                d.rectangle([670, Y_CHAO - 110, 690, Y_CHAO - 50], fill=(90, 90, 100))
                for k in range(14):                                  # as flores
                    x = (k * 173) % W
                    y = Y_CHAO + 80 + (k * 61) % 300
                    d.ellipse([x, y, x + 22, y + 22], fill=((250, 204, 21), (244, 114, 182), (255, 255, 255))[k % 3])
            else:
                d.polygon([(470, Y_CHAO - 60), (610, Y_CHAO - 60), (900, H), (180, H)], fill=(150, 110, 70))
    elif nome == "escola":                           # 3.9.1: a sala de aula completa (janela, estante, mesas...)
        parede = (250, 232, 190) if not noite else (130, 116, 100)
        d.rectangle([0, 0, W, Y_CHAO], fill=parede)
        d.rectangle([0, Y_CHAO - 300, W, Y_CHAO - 40], fill=(226, 198, 150) if not noite else (108, 94, 78))
        d.line([(0, Y_CHAO - 300), (W, Y_CHAO - 300)], fill=(176, 136, 92), width=10)          # o lambri
        jx0, jy0, jx1, jy1 = JANELA["escola"]                                                  # a janela
        d.rectangle([jx0, jy0, jx1, jy1], fill=(176, 216, 250) if not noite else (28, 36, 84))
        if not noite:
            for cx_, cy_, r_ in ((90, 380, 30), (120, 372, 36), (152, 382, 28), (196, 500, 22), (218, 496, 26)):
                d.ellipse([cx_ - r_, cy_ - r_ * 0.7, cx_ + r_, cy_ + r_ * 0.7], fill=(255, 255, 255))
        mx_, my_ = (jx0 + jx1) / 2, (jy0 + jy1) / 2
        d.rectangle([jx0, jy0, jx1, jy1], outline=(250, 250, 252), width=14)
        d.line([(mx_, jy0), (mx_, jy1)], fill=(250, 250, 252), width=12)
        d.line([(jx0, my_), (jx1, my_)], fill=(250, 250, 252), width=12)
        d.rectangle([jx0 - 18, jy1, jx1 + 18, jy1 + 20], fill=(232, 232, 238), outline=TINTA, width=4)
        cores_b = ((239, 68, 68), (250, 204, 21), (59, 130, 246), (34, 197, 94), (236, 72, 153), (249, 115, 22))
        for k in range(12):                                        # as bandeirinhas
            u0, u1 = k / 12, (k + 0.8) / 12
            xa, xb = 290 + u0 * 770, 290 + u1 * 770
            ya, yb = 110 + 46 * math.sin(math.pi * u0), 110 + 46 * math.sin(math.pi * u1)
            d.polygon([(xa, ya), (xb, yb), ((xa + xb) / 2, (ya + yb) / 2 + 58)], fill=cores_b[k % 6], outline=TINTA)
        d.line([(290 + 770 * u / 40, 110 + 46 * math.sin(math.pi * u / 40)) for u in range(41)], fill=TINTA,
               width=3)
        d.rectangle([280, 280, 860, 690], fill=(46, 110, 80), outline=(150, 100, 60), width=22)   # o quadro
        giz = (236, 240, 236)
        d.line([(340, 360), (370, 430), (400, 360)], fill=giz, width=7)                          # "V" de visto
        for y_ in (380, 440, 500):
            d.line([(430, y_), (660 + (y_ % 3) * 30, y_)], fill=giz, width=7)
        d.ellipse([700, 340, 780, 420], outline=giz, width=7)                                    # o solzinho
        for k in range(8):
            a_ = k * math.pi / 4
            d.line([(740 + 52 * math.cos(a_), 380 + 52 * math.sin(a_)), (740 + 70 * math.cos(a_),
                                                                      380 + 70 * math.sin(a_))], fill=giz, width=5)
        d.polygon([(360, 620), (420, 560), (480, 620)], outline=giz, width=6)                     # a casinha
        d.rectangle([370, 620, 470, 660], outline=giz, width=6)
        d.rectangle([300, 690, 840, 708], fill=(150, 100, 60), outline=TINTA, width=3)            # a canaleta
        d.rectangle([700, 676, 770, 692], fill=(90, 90, 110), outline=TINTA, width=3)              # o apagador
        d.rectangle([600, 682, 640, 690], fill=(250, 250, 250))                                     # o giz
        d.ellipse([900, 160, 1020, 280], fill=(255, 255, 255), outline=TINTA, width=6)            # o relógio
        d.line([(960, 220), (960, 182)], fill=TINTA, width=6)
        d.line([(960, 220), (990, 230)], fill=TINTA, width=6)
        sx0, sx1 = 900, 1062                                                                       # a estante
        d.rectangle([sx0, 560, sx1, Y_CHAO - 40], fill=(150, 98, 60), outline=TINTA, width=6)
        cores_l = ((220, 60, 60), (60, 120, 210), (240, 190, 40), (60, 160, 90), (150, 80, 190), (240, 120, 40))
        for j, y_ in enumerate((700, 860, 1020, 1180)):
            d.rectangle([sx0 + 8, y_, sx1 - 8, y_ + 12], fill=(120, 76, 46))
            xl = sx0 + 14
            k = 0
            while xl < sx1 - 30:
                lg = 18 + (k * 7 + j * 5) % 14
                alt_l = 90 + (k * 13 + j * 7) % 40
                d.rectangle([xl, y_ - alt_l, xl + lg, y_], fill=cores_l[(k + j) % 6], outline=TINTA, width=3)
                xl += lg + 4
                k += 1
        d.rectangle([958, 532, 1002, 560], fill=(150, 100, 60), outline=TINTA, width=4)          # o globo
        d.line([(980, 532), (980, 512)], fill=TINTA, width=5)
        d.ellipse([934, 420, 1026, 512], fill=(70, 150, 230), outline=TINTA, width=5)
        d.polygon([(952, 450), (980, 438), (990, 466), (962, 482)], fill=(90, 190, 100))
        d.polygon([(996, 474), (1014, 470), (1008, 494)], fill=(90, 190, 100))
        d.rectangle([600, Y_CHAO - 214, 890, Y_CHAO - 186], fill=(176, 116, 70), outline=TINTA, width=5)  # a mesa
        d.rectangle([614, Y_CHAO - 186, 876, Y_CHAO - 40], fill=(150, 98, 60), outline=TINTA, width=5)
        d.rectangle([630, Y_CHAO - 260, 700, Y_CHAO - 214], fill=(60, 120, 210), outline=TINTA, width=4)  # livros
        d.rectangle([636, Y_CHAO - 290, 694, Y_CHAO - 260], fill=(220, 60, 60), outline=TINTA, width=4)
        d.ellipse([820, Y_CHAO - 262, 868, Y_CHAO - 214], fill=(220, 40, 50), outline=TINTA, width=4)     # a maçã
        d.line([(844, Y_CHAO - 262), (850, Y_CHAO - 280)], fill=(90, 60, 40), width=5)
        for x0 in (40, 270):                                       # as carteiras dos alunos (atrás)
            d.rectangle([x0, Y_CHAO - 158, x0 + 180, Y_CHAO - 140], fill=(190, 130, 80), outline=TINTA, width=4)
            d.rectangle([x0 + 14, Y_CHAO - 140, x0 + 28, Y_CHAO - 40], fill=(90, 90, 100))
            d.rectangle([x0 + 152, Y_CHAO - 140, x0 + 166, Y_CHAO - 40], fill=(90, 90, 100))
            d.rectangle([x0 + 186, Y_CHAO - 240, x0 + 200, Y_CHAO - 110], fill=(70, 110, 190), outline=TINTA, width=3)
            d.rectangle([x0 + 150, Y_CHAO - 116, x0 + 214, Y_CHAO - 100], fill=(70, 110, 190), outline=TINTA, width=3)
        d.rectangle([0, Y_CHAO - 40, W, Y_CHAO], fill=(150, 106, 70))                          # o rodapé
        d.rectangle([0, Y_CHAO, W, H], fill=(190, 190, 200) if not noite else (110, 110, 120))   # o piso
        for i_, y_ in enumerate(range(Y_CHAO, H, 110)):
            for x_ in range(-110 if i_ % 2 else 0, W, 220):
                d.rectangle([x_, y_, x_ + 110, y_ + 110], fill=(170, 170, 182) if not noite else (96, 96, 106))
    elif nome == "hospital":
        d.rectangle([0, 0, W, Y_CHAO], fill=(200, 232, 226) if not noite else (90, 110, 120))
        d.rectangle([80, 260, 420, 620], fill=(190, 226, 250), outline=(250, 250, 250), width=16)    # a janela
        d.rectangle([700, 260, 980, 520], fill=(40, 46, 56), outline=TINTA, width=8)               # o monitor
        pts = []
        for k in range(30):
            x = 720 + k * 8.6
            y = 390 - (60 if k % 10 == 5 else 0) + (24 if k % 10 == 6 else 0)
            pts.append((x, y))
        d.line(pts, fill=(80, 230, 120), width=5)
        d.rectangle([0, Y_CHAO, W, H], fill=(220, 226, 232))
        for x in range(0, W, 140):
            d.line([(x, Y_CHAO), (x, H)], fill=(200, 206, 214), width=3)
        d.rectangle([560, Y_CHAO - 260, 1080, Y_CHAO - 170], fill=(250, 250, 255), outline=TINTA, width=6)  # a cama
        d.rectangle([560, Y_CHAO - 170, 1080, Y_CHAO - 120], fill=(150, 190, 230), outline=TINTA, width=6)
        d.rectangle([580, Y_CHAO - 120, 600, Y_CHAO], fill=(120, 120, 130))
    else:
        _degrade(d, 0, H, (58, 44, 86), (24, 20, 36)) if not noite else _degrade(d, 0, H, (20, 18, 40), (8, 8, 16))
        d.rectangle([0, Y_CHAO, W, H], fill=(0, 0, 0, 60))
    if noite and nome in ("sala", "escola", "hospital", "cozinha", "sotao", "loja"):
        veu = Image.new("RGBA", (W, H), (20, 24, 70, 70))
        im = Image.alpha_composite(im.convert("RGBA"), veu).convert("RGB")
    return im


# ======================================================================
#  A leitura das cenas
# ======================================================================
@dataclass
class Figura:
    nome: str
    tipo: str
    expr: str = "neutro"
    pose: str = "parado"
    variante: int = 0                             # o 2º menino da história (outra roupa)
    mov: str = ""                                 # 3.7: "sai" = vai embora no fim da cena


@dataclass
class CenaHistoria:
    cenario: str = "fundo"
    noite: bool = False
    figuras: list[Figura] = field(default_factory=list)
    objetos: list[str] = field(default_factory=list)
    close: str = ""                              # o nome de quem ganha o close
    clima: str = ""                              # 3.7: "chuva" ou "neve" caindo por cima da cena
    lembranca: bool = False                      # 3.7: lembrança/antigamente: a cena fica em sépia
    pensa: dict = field(default_factory=dict)    # 3.7: {nome: [objetos]} o balão de pensamento em cima da cabeça
    entrega: tuple = ()                          # 3.7: (objeto, de, para) o objeto passa de uma mão para a outra
    fala_de: list = field(default_factory=list)  # 3.7: quem está falando (o balão de fala em cima da cabeça)
    mao: dict = field(default_factory=dict)      # 3.8: {nome: objeto} o que cada um segura na mão
    cabeca: dict = field(default_factory=dict)   # 3.8: {nome: objeto} o coração, a ideia... em cima da cabeça
    perto: dict = field(default_factory=dict)    # 3.8: {nome: objeto} o objeto no chão, encostado no bicho
    explica: dict = field(default_factory=dict)  # 3.8.3: {nome: [objetos]} o balão com o que a cena explica
    dono: dict = field(default_factory=dict)     # 3.8.3: {objeto: nome} quem foi citado junto com cada objeto
    mostra: list = field(default_factory=list)   # 3.8.3: quem fala, explica, mostra ou aponta (balão de fala)
    som_de: str = ""                             # 3.8.3: quem faz o som (as ondinhas saem do que ele segura)
    sem_balao: bool = False                      # 3.8.3: o pedido do fim: a cena continua sem balão nem símbolo
    detalhe: tuple = ()                          # 3.9: (parte, nome, de, até, jeito) a câmera chega perto das mãos,
    detalhe_cena: bool = False                   # dos pés ou dos olhos (a cena "> detalhe:" inteira, ou um pedaço)


_RE_MULHER = re.compile(r"^(sra|srta|dona|dna|tia|vo|vovo|madame|irma|dra|doutora|professora|rainha|princesa)\b")
_RE_HOMEM = re.compile(r"^(sr|seu|tio|dr|doutor|professor|rei|principe|mestre|capitao|frei|padre)\b")
BICHOS_PALAVRAS = {"passaro", "peixe", "papagaio", "coelho", "rato", "hamster", "tartaruga", "cavalo", "vaca", "porco",
                   "galinha", "pato", "leao", "tigre", "urso", "macaco", "elefante", "dragao", "unicornio", "dinossauro",
                   "sapo", "cobra", "lobo", "raposa", "coruja", "abelha", "borboleta", "formiga", "aranha"}


def _de_mulher(nome: str, tipo: str) -> bool:
    """3.9.1: 'Sra. Lima', 'Dona Rosa', 'a dentista Ana' -> mulher (pelo título, senão pelo nome terminado em a)."""
    n = _sa(nome).replace(".", " ").strip()
    if _RE_MULHER.match(n) or re.search(r"\b(mulher|moca|menina|senhora)\b", _sa(tipo)):
        return True
    if _RE_HOMEM.match(n):
        return False
    primeiro = n.split()[0] if n.split() else ""
    return primeiro.endswith("a") and primeiro not in ("luca", "joshua", "nikita", "jonas")


def ler_personagens(texto: str) -> dict[str, str]:
    """'Lucas = menino | Dona Rosa = avó | Caramelo = cachorro' -> {'lucas': 'menino', ...} (nome sem acento,
    minúsculo -> tipo). Nome que já é um tipo ("a mãe") também vale.
    3.9.1: profissão ou papel que não é um dos desenhos ("Sr. Lima = professor", "Guarda = adulto", "Bia =
    dentista") vira o adulto (homem ou mulher, pelo título e pelo nome), em vez de o personagem sumir."""
    out: dict[str, str] = {}
    for parte in re.split(r"[|;,]", str(texto or "")):
        if "=" not in parte:
            continue
        nome, tipo = (x.strip() for x in parte.split("=", 1))
        t = tipo_valido(tipo)
        if not t and nome and tipo:
            tp = _sa(tipo)
            if not any(w in BICHOS_PALAVRAS for w in re.findall(r"[a-z]+", tp)):
                crianca = re.search(r"\b(crianca|menin|garot|filh|net[oa]|alun[oa]|bebe|pequen)", tp)
                t = ("menina" if _de_mulher(nome, tipo) else "menino") if crianca else \
                    ("mae" if _de_mulher(nome, tipo) else "pai")
        if nome and t:
            out[_sa(nome)] = t
            if _sa(tipo) and _sa(tipo) != t:
                PAPEIS[_sa(nome)] = _sa(tipo)              # 3.9.1: "o professor" chama o Sr. Lima
    return out


PAPEIS: dict[str, str] = {}


def apelidos(elenco: dict[str, str]) -> dict[str, str]:
    """3.5: {jeito de chamar (sem acento): nome}. O nome inteiro, cada palavra dele sem "Dona", "Seu"... ("Celeste"
    é a "Dona Celeste") e o tipo, quando só um personagem é daquele tipo ("a avó", "o cachorro")."""
    out: dict[str, str] = {}
    for nome in elenco:
        out.setdefault(nome, nome)
    for nome in elenco:
        for w in nome.split():
            if len(w) >= 3 and w not in TITULOS_NOME:
                out.setdefault(w, nome)
    papeis = [PAPEIS.get(n, "") for n in elenco]
    for nome in elenco:                                  # 3.9.1: o papel de cada um ("o professor", "o guarda")
        pp = PAPEIS.get(nome, "")
        if pp and len(pp) >= 3 and papeis.count(pp) == 1:
            out.setdefault(pp, nome)
    por_tipo: dict[str, list[str]] = {}
    for nome, tipo in elenco.items():
        por_tipo.setdefault(tipo, []).append(nome)
    for tipo, nomes in por_tipo.items():
        if len(nomes) == 1:
            for w in SIN_TIPOS.get(tipo, ()) + (tipo, TIPOS.get(tipo, {}).get("rotulo", "")):
                if w and len(_sa(w)) >= 2:
                    out.setdefault(_sa(w), nomes[0])
    return out


def _achar_figura(txt: str, elenco: dict[str, str]) -> tuple[str, str, str] | None:
    """'Lucas triste' -> ('lucas', 'menino', 'triste'); 'a mãe chora' -> ('mae', 'mae', 'chora')."""
    figs = _figuras_do_texto(txt, elenco)
    return figs[0] if figs else None


def _figuras_do_texto(txt: str, elenco: dict[str, str]) -> list[tuple[str, str, str]]:
    """3.5: TODOS os personagens citados num pedaço da cena, cada um com o seu trecho (o que vem depois do nome até
    o próximo nome): "Rex abana, Ana trabalha no laptop" -> [(rex, cachorro, "abana,"), (ana, mae, "trabalha...")]."""
    s = _sa(txt)
    ap = apelidos(elenco)
    achados: list[tuple[int, int, str, str]] = []
    for a in sorted(ap, key=len, reverse=True):
        for m in re.finditer(rf"(?<![a-z0-9_]){re.escape(a)}(?![a-z0-9_])", s):
            if any(not (m.end() <= x0 or m.start() >= x1) for x0, x1, _n, _t in achados):
                continue
            if a in NOMES_VERBO:                           # 3.9.1: "Pedro guarda a meia" (verbo, não o Guarda)
                antes_ = re.findall(r"[a-z]+", s[:m.start()])
                if antes_ and (antes_[-1] in ap or antes_[-1] in ("ele", "ela", "eles", "elas", "que", "se", "nao",
                                                                  "tambem", "logo", "sempre")):
                    continue
            achados.append((m.start(), m.end(), ap[a], elenco[ap[a]]))
    for m in re.finditer(r"[a-z_-]+", s) if not elenco else ():   # sem PERSONAGENS: "um menino", "a mãe"
        if any(not (m.end() <= x0 or m.start() >= x1) for x0, x1, _n, _t in achados):
            continue
        t = tipo_valido(m.group(0))
        if t and m.group(0) not in ("todos", "todas"):
            achados.append((m.start(), m.end(), m.group(0), t))
    achados.sort()
    out, vistos = [], set()
    for i, (x0, x1, nome, tipo) in enumerate(achados):
        if nome in vistos:
            continue
        vistos.add(nome)
        ate = achados[i + 1][0] if i + 1 < len(achados) else len(s)
        antes = s[:x0] if i == 0 else ""                  # o que vem antes de um nome é de quem veio antes dele
        out.append((nome, tipo, s[x1:ate] + " | " + antes))
    # 3.7: "Lia e Pipoca correm felizes": quem só tem "e" (ou ",", "com") até o próximo nome usa o trecho dele
    for i in range(len(out) - 2, -1, -1):
        depois = out[i][2].partition(" | ")[0]
        if not re.sub(r"\b(e|com|tambem|junto|juntos|juntas|,)\b|[^a-z]", "", depois):
            out[i] = (out[i][0], out[i][1], out[i + 1][2].partition(" | ")[0] + " | " + out[i][2].partition(" | ")[2])
    return out


# 3.9.1: nomes (ou papéis) que também são verbos: depois de outro nome, são o verbo ("Pedro guarda a meia")
NOMES_VERBO = {"guarda", "vigia", "ajuda", "cura", "sonha", "canta", "luta", "caca", "pesca", "chefe", "conta",
               "aponta", "rei", "sorriso", "esperanca", "graca", "flor", "mar", "sol", "luz", "lua", "estrela",
               "rosa", "paz", "vitoria", "alegria", "angel"}


def _palavra(resto: str, sin: dict[str, tuple[str, ...]]) -> str:
    for k, ws in sin.items():
        for w in ws:
            if re.search(rf"\b{re.escape(_sa(w))}\b", resto):
                return k
    return ""


def _jeito(trecho: str) -> tuple[str, str]:
    """(expressão, pose) de um trecho; o que vem depois do nome vale mais do que o que vem antes."""
    depois, _, antes = trecho.partition(" | ")
    m = re.search(r"\bexpressao\s+(?:de\s+)?([a-z]+)", depois)
    expr = (_palavra(m.group(1), SIN_EXPR) if m else "") or _palavra(depois, SIN_EXPR) or _palavra(antes, SIN_EXPR)
    pose = _palavra(depois, SIN_POSE) or _palavra(antes, SIN_POSE)
    return expr, pose


# 3.5: objetos da cena e onde cada um fica (os móveis no chão, as coisas do céu lá em cima, o resto na mão)
NAO_OBJETO = {"pessoa", "multidao", "cachorro", "gato", "interrogacao", "exclamacao", "check", "xis",
              # 3.7: a emoção já está no rosto, a chuva e a neve caem por cima, o sono é a cara dormindo
              "alegria", "tristeza", "raiva", "medo", "chuva", "neve", "sono", "dor"}
MOVEIS = {"sofa", "cama", "mesa", "cadeira", "porta", "tv", "caixa", "lixo", "bicicleta", "moto", "carro", "arvore",
          "vaso", "armario",                                                      # 3.9.1
          "flor", "casa", "predio", "onibus", "caminhao", "trem", "fabrica", "ponte", "castelo", "hospital", "piramide",
          "palmeira", "cacto", "montanha", "vulcao", "navio", "janela", "guarda_chuva", "vaca", "cavalo", "porco",
          "galinha", "elefante", "leao", "urso",
          "unicornio", "portal", "bau", "alien"}            # 3.9: os de fantasia ficam no chão, do lado
CEU = {"sol", "lua", "estrela", "nuvem", "chuva", "neve", "raio", "aviao", "passaro", "balao", "foguete", "arcoiris",
       "helicoptero", "meteoro", "ovni", "borboleta", "abelha", "nota", "fantasma", "coracao", "lampada",
       "interrogacao", "exclamacao", "satelite", "planeta",
       "dragao", "fada", "cometa", "floco"}                 # 3.9: voam
TAM_MOVEL = {"vaso": 230, "armario": 600, "porta": 560, "arvore": 600, "casa": 560, "predio": 660, "castelo": 600, "fabrica": 560, "hospital": 560,
             "ponte": 560, "piramide": 520, "palmeira": 600, "montanha": 560, "vulcao": 560, "carro": 440,
             "onibus": 540, "caminhao": 540, "trem": 540, "navio": 520, "cama": 500, "sofa": 500, "mesa": 420,
             "cadeira": 320, "tv": 340, "caixa": 280, "lixo": 260, "flor": 240, "bicicleta": 400, "moto": 420,
             "janela": 380, "guarda_chuva": 400, "cacto": 340, "vaca": 380, "cavalo": 420, "porco": 300,
             "galinha": 220, "elefante": 480, "leao": 380, "urso": 420,
             "unicornio": 400, "portal": 460, "bau": 230, "alien": 280}          # 3.9
MAX_OBJETOS = 4
# 3.5: quando a cena não diz o lugar (e não há cena antes), os objetos dizem
LUGAR_DO_OBJETO = {"sofa": "sala", "tv": "sala", "cama": "quarto", "ursinho": "quarto", "panela": "cozinha",
                   "tigela": "cozinha", "prato": "cozinha", "faca": "cozinha", "bolo": "cozinha", "laptop": "escritorio",
                   "papeis": "escritorio", "caixa": "sotao", "sacola": "loja", "palmeira": "praia",
                   "guarda_chuva": "praia", "vaca": "fazenda", "galinha": "fazenda", "porco": "fazenda",
                   "cavalo": "fazenda", "arvore": "floresta", "onibus": "rua", "carro": "rua", "bicicleta": "rua",
                   "hospital": "hospital", "remedio": "hospital",
                   "alien": "planeta_alien", "unicornio": "floresta_encantada", "fada": "floresta_encantada",
                   "dragao": "castelo", "floco": "reino_gelo", "pirulito": "reino_doce"}   # 3.9


# ======================================================================
#  3.8: cada objeto no lugar que faz sentido (na mão, na parede, na mesa, na janela, em cima da cabeça, no chão do
#  lado de quem está) e nada repetido do que o cenário já desenha
# ======================================================================
PORTATEIS = {"lanterna", "celular", "carta", "livro", "chave", "flor", "sorvete", "presente", "guarda_chuva", "cafe",
             "pizza", "maca", "banana", "laranja", "limao", "bola", "mochila", "sacola", "dinheiro", "moeda", "remedio",
             "escova", "garrafa", "lupa", "camera", "microfone", "violao", "vela", "trofeu", "medalha", "faca",
             "martelo", "ursinho", "pao", "leite", "chocolate", "megafone", "mapa_papel", "balao", "pipoca",
             "hamburguer", "papeis", "sino", "bandeira", "ovo", "queijo", "tomate", "cenoura", "cebola", "uva",
             "prato", "tigela", "caixa", "laptop", "oculos", "chapeu", "sapato", "camiseta", "carne", "osso",
             "panela", "pilha", "ima", "tubo_ensaio", "gota", "folha", "pedra", "concha", "peixe", "diamante",
             "coroa", "mapa", "bussola", "telefone", "relogio_pulso", "bolo", "cha", "xicara", "rosa", "pincel",
             "copo",                                              # 3.8.3: o copo
             "meia", "diploma", "bolsa",                          # 3.9.1
             "varinha", "pocao", "pluma", "pirulito"}             # 3.9: as coisas mágicas ficam na mão
CABECA = {"coracao", "lampada", "interrogacao", "exclamacao", "nota", "alerta"}   # 3.8.3: sem o som (ia flutuando)
PAREDE = {"relogio", "retrato", "espelho", "calendario", "janela"}
INTERNOS = {"sala", "casa", "quarto", "escritorio", "cozinha", "sotao", "loja", "banheiro", "restaurante",
            "biblioteca", "festa", "escola", "hospital", "estacao"}
# o que cada lugar já desenha (não aparece de novo solto; na mão de alguém pode)
JA_NO_CENARIO = {
    "sala": {"sofa", "tv", "flor", "vaso", "janela", "retrato"},
    "casa": {"sofa", "tv", "flor", "vaso", "janela", "retrato"},
    "quarto": {"cama", "ursinho", "janela", "retrato"},
    "escritorio": {"mesa", "laptop", "papeis", "cadeira", "livro", "janela", "retrato"},
    "cozinha": {"panela", "garrafa", "tigela"}, "sotao": {"caixa", "retrato", "janela"},
    "loja": {"garrafa", "leite", "pao", "maca", "chocolate", "queijo", "banana", "ovo"},
    "praia": {"palmeira", "guarda_chuva", "sol"}, "fazenda": {"vaca", "galinha", "sol", "casa"},
    "banheiro": {"espelho", "escova"}, "quintal": {"arvore", "flor", "casa"},
    "restaurante": {"prato", "pizza", "garrafa", "mesa", "janela"}, "biblioteca": {"mesa", "livro"},
    "parque": {"arvore", "balao"}, "rio": {"montanha", "ponte", "peixe", "arvore"},
    "montanha": {"arvore", "montanha"}, "acampamento": {"lua", "arvore", "fogo"},
    "estacao": {"trem", "relogio"}, "aeroporto": {"aviao"}, "festa": {"balao", "bolo", "presente"},
    "quadra": {"bola"}, "castelo": {"castelo", "bandeira"}, "espaco": {"planeta", "foguete", "estrela"},
    "fundo_mar": {"peixe", "polvo", "caranguejo"}, "deserto": {"cacto", "piramide", "sol"},
    "floresta": {"arvore"}, "praca": {"arvore"}, "rua": {"casa"},
    "escola": {"retrato", "relogio", "globo", "lousa", "quadro_negro"},   # 3.9.1: já estão na sala
}
JA_NO_CENARIO.update(FFA.JA_NO_CENARIO)                  # 3.9
# 3.9.1: o que é de fora de casa: dentro de um lugar fechado aparece pela janela (ou no balão), nunca no meio da sala
FORA_DE_CASA = {"arvore", "palmeira", "cacto", "montanha", "vulcao", "predio", "casa", "castelo", "fabrica",
                "hospital", "ponte", "piramide", "navio", "onibus", "caminhao", "carro", "moto", "trem", "cavalo", "vaca",
                "porco", "galinha", "elefante", "leao", "urso", "unicornio", "alien", "portal"}
# 3.9.1: onde a mão segura cada coisa (no desenho de 200 x 200): a bandeira pelo mastro, o balão pela linha, a
# lupa pelo cabo... O resto, pelo meio (um pouco abaixo do centro)
PEGA = {"bandeira": (38, 160), "guarda_chuva": (102, 168), "balao": (100, 186), "lanterna": (52, 100),
        "varinha": (50, 168), "pirulito": (100, 180), "pluma": (54, 170), "sorvete": (100, 172), "lupa": (166, 170),
        "martelo": (106, 172), "microfone": (100, 170), "megafone": (34, 104), "chave": (46, 100), "flor": (100, 182),
        "rosa": (100, 182), "escova": (32, 176), "faca": (166, 46), "vela": (100, 160), "violao": (120, 62),
        "mochila": (100, 32), "sacola": (100, 48), "trofeu": (100, 156), "medalha": (100, 22), "sino": (110, 28),
        "tubo_ensaio": (100, 120), "pocao": (100, 132), "copo": (100, 132), "garrafa": (100, 132),
        "celular": (100, 132), "meia": (97, 26), "diploma": (100, 106), "bolsa": (100, 34)}


VIRA_NA_MAO = {"bandeira", "guarda_chuva", "lanterna", "varinha", "megafone", "martelo", "lupa", "escova", "faca",
               "pluma", "violao", "chave"}


def _pega(o: str) -> tuple[float, float]:
    """3.9.1: o ponto de segurar a coisa (no desenho de 200 x 200)."""
    return PEGA.get(o, (100.0, 136.0))


def _vidros(lugar: str) -> list[tuple[float, float, float, float]]:
    """3.9.1: os quatro vidros da janela do lugar (em cima à direita, em cima à esquerda, embaixo à direita, embaixo
    à esquerda), um pouco para dentro (sem passar do caixilho nem da cruz do meio)."""
    if lugar not in JANELA:
        return []
    x0, y0, x1, y1 = JANELA[lugar]
    mx, my, f = (x0 + x1) / 2, (y0 + y1) / 2, 9
    return [(mx + f, y0 + f, x1 - f, my - f), (x0 + f, y0 + f, mx - f, my - f),
            (mx + f, my + f, x1 - f, y1 - f), (x0 + f, my + f, mx - f, y1 - f)]
# o sol (de dia) e a lua (de noite) que o céu do lugar já tem
SOL_E_LUA = {"rua", "praca", "floresta", "praia", "fazenda", "deserto", "acampamento"}
# a janela de cada lugar de dentro (x0, y0, x1, y1): as coisas do céu aparecem nela, pequenas
JANELA = {"sala": (120, 380, 520, 820), "casa": (120, 380, 520, 820), "quarto": (120, 380, 520, 820),
          "escritorio": (120, 500, 520, 820), "restaurante": (60, 300, 460, 620), "sotao": (450, 320, 630, 500),
          "escola": (40, 300, 240, 620)}                                    # 3.9.1: a janela da sala de aula
# os lugares da parede (x, y do meio, tamanho)
NA_PAREDE = {"sala": ((590, 250, 150), (330, 250, 140), (1010, 220, 120)),          # 3.8: longe da arandela
             "quarto": ((590, 250, 150), (330, 250, 140)),
             "escritorio": ((590, 250, 150), (1010, 220, 120)),
             "cozinha": ((560, 300, 170), (120, 300, 150)), "sotao": ((880, 620, 150),),
             "loja": ((540, 300, 150),), "banheiro": ((560, 420, 160), (770, 420, 150)),
             "restaurante": ((760, 380, 170), (980, 380, 150)), "biblioteca": ((540, 150, 150),),
             "festa": ((540, 380, 160),), "estacao": ((200, 460, 160), (880, 460, 160)),
             "escola": ((140, 200, 120), (960, 380, 110))}                 # 3.9.1: em cima da janela e da estante
NA_PAREDE_PADRAO = ((200, 380, 160), (880, 380, 160))
# as mesas e bancadas (x0, x1, y de cima): o objeto fica em pé em cima delas, onde não tem ninguém na frente
MESAS = {"cozinha": ((40, 200, 700), (450, 640, 700)), "escritorio": ((560, 620, 990), (900, 960, 990)),
         "loja": ((60, 200, 1030), (880, 1020, 1030), (470, 610, 1030)),
         "restaurante": ((220, 290, 1000), (690, 750, 1000)), "biblioteca": ((380, 440, 990), (640, 700, 990)),
         "festa": ((690, 770, 1000),),
         "escola": ((620, 880, 1076), (50, 210, 1132))}                         # 3.9.1: a mesa e a carteira


# 3.8.3: o que a história cita e não é uma coisa do lugar (o gráfico, a onda, o termômetro, o som...) vai num balão
# de quem está falando, explicando ou pensando, e não solto na cena. Parte do corpo não vira objeto (o personagem já
# tem mão, orelha, olho...) e só as coisas de verdade do céu ficam no céu ou na janela.
CORPO = {"mao", "olho", "orelha", "boca", "nariz", "lingua", "dedo", "pe", "perna", "braco", "cerebro", "pulmao",
         "estomago", "musculo", "neuronio", "lagrima", "suor", "sangue"}
CEU_NATURAL = {"sol", "lua", "estrela", "nuvem", "raio", "aviao", "passaro", "balao", "foguete", "arcoiris",
               "helicoptero", "meteoro", "ovni", "borboleta", "abelha", "satelite", "planeta",
               "dragao", "fada", "cometa", "floco"}           # 3.9
MAX_BALAO = 3
_RE_MOSTRA = re.compile(r"\b(mostra|mostrou|mostrando|ensina|ensinou|ensinando|aponta|apontou|apontando|explica|"
                        r"explicou|explicando|desenha|desenhou|desenhando|apresenta|apresentou)\b")
_RE_DE = re.compile(r"^\s+(de|do|da|dos|das)(\s+(um|uma|uns|umas))?\s+$")


def _icones_do_trecho(texto: str) -> list[str]:
    """3.8.3: os desenhos citados num pedaço, na ordem, sem o complemento de outro: "copo de água" é o copo,
    "caixa de som de brinquedo" é a caixa de som e "foto de família" é a foto."""
    t = " " + re.sub(r"([?!])", r" \1 ", re.sub(r"[^a-z0-9?!\- ]+", " ", FC._sa(texto))) + " "
    out: list[str] = []
    fim_ant = -1
    for a, b, ic in FC._faixas(texto, FC._T_ICONES):
        complemento = fim_ant >= 0 and bool(_RE_DE.match(t[fim_ant:a]))
        fim_ant = b
        if not complemento:
            out.append(ic)
    return out


def lugar_dos_objetos(objetos: list[str]) -> str:
    return next((LUGAR_DO_OBJETO[o] for o in objetos if o in LUGAR_DO_OBJETO), "")


def interpretar(termos: str, elenco: dict[str, str], close: bool = False) -> CenaHistoria:
    """'casa; Lucas triste; Caramelo deita; carta' -> o cenário, as figuras (com expressão e pose) e os objetos.
    3.5: todos os personagens de cada pedaço (também separados por vírgula), "Celeste" = "Dona Celeste", "todos"
    e "a família" chamam o elenco todo, e todos os objetos que têm desenho (até 4)."""
    ch = CenaHistoria()
    partes = [p.strip() for p in re.split(r"[;|]", str(termos or "")) if p.strip()]
    for p in partes:
        s = _sa(p)
        if re.search(r"\b(noite|madrugada|escuro|escurecer)\b", s):
            ch.noite = True
        figs = _figuras_do_texto(p, elenco)
        cen = _palavra(s, SIN_CENARIO)
        if cen and (ch.cenario in GERAIS or ch.cenario == "fundo") and (cen not in GERAIS or ch.cenario == "fundo"):
            ch.cenario = "sala" if cen == "casa" else cen
        for nome, tipo, trecho in figs:
            ja = next((f for f in ch.figuras if f.nome == nome), None)
            if ja is not None:                                # 3.7: aparece de novo ("...para Lia; Lia feliz")
                expr, pose = _jeito(trecho)
                if expr and ja.expr == "neutro":
                    ja.expr = expr
                if pose and ja.pose == "parado":
                    ja.pose = pose
                continue
            expr, pose = _jeito(trecho)
            ch.figuras.append(Figura(nome=nome, tipo=tipo, expr=expr or "neutro", pose=pose or "parado",
                                     variante=variantes(elenco).get(nome, 0)))
            if close and not ch.close:
                ch.close = nome
        # o que não tem nome no pedaço ("expressão concentrada") vale para quem veio antes
        if ch.figuras and not figs:
            expr, pose = _palavra(s, SIN_EXPR), _palavra(s, SIN_POSE)
            if expr and ch.figuras[-1].expr == "neutro":
                ch.figuras[-1].expr = expr
            if pose and ch.figuras[-1].pose == "parado":
                ch.figuras[-1].pose = pose
        if GRUPO.search(s) and not close:                 # "todos riem", "a família reunida"
            expr, pose = _palavra(s, SIN_EXPR), _palavra(s, SIN_POSE)
            for nome, tipo in elenco.items():
                if not any(f.nome == nome for f in ch.figuras):
                    ch.figuras.append(Figura(nome=nome, tipo=tipo, expr=expr or "feliz", pose="parado",
                                             variante=variantes(elenco).get(nome, 0)))
            for f in ch.figuras:
                if expr and f.expr == "neutro":
                    f.expr = expr
        # os objetos: sem os nomes ("Rex" não é o T-rex) e sem as palavras do lugar ("casa, sótão")
        limpo = " " + re.sub(r"[^a-z0-9 -]+", " ", s) + " "
        for a in sorted(set(apelidos(elenco)) | {w for ws in SIN_CENARIO.values() for w in map(_sa, ws)},
                        key=len, reverse=True):
            limpo = re.sub(rf"(?<![a-z0-9]){re.escape(a)}(?![a-z0-9])", " ", limpo)
        for ic in _icones_do_trecho(limpo):                   # 3.8.3: sem o complemento ("copo de água")
            if ic in NAO_OBJETO or ic in CORPO or ic in ch.objetos:   # 3.8.3: nem parte do corpo
                continue
            ch.objetos.append(ic)
    ch.figuras = ch.figuras[:4]
    if ch.cenario == "fundo":                                 # 3.9.1: o pátio, o corredor, o campus...
        tudo = " " + _sa(" ".join(partes)) + " "
        for w, lugar in FRACOS:
            if re.search(rf"(?<![a-z]){re.escape(w)}(?![a-z])", tudo):
                ch.cenario = lugar
                break
    _acontecimentos(ch, partes, elenco)                       # 3.7: chuva, lembrança, pensamento, entrega, sai
    ch.objetos = ch.objetos[:MAX_OBJETOS]
    _de_quem(ch, partes, elenco)                              # 3.8: na mão, em cima da cabeça, perto do bicho
    _donos(ch, partes, elenco)                                # 3.8.3: de quem é o balão do que a cena explica
    if "lua" in ch.objetos and ch.cenario not in INTERNOS:    # 3.8: a lua no céu = é de noite
        ch.noite = True
    return ch


_RE_CHUVA = re.compile(r"\b(chuva|chovendo|chove|choveu|temporal|tempestade|garoa|chuvoso)\b")
_RE_NEVE = re.compile(r"\b(neve|nevando|neva|nevou|nevasca)\b")
# 3.8.3: sem "memória" e sem "passado" sozinho ("fica gravada na memória" não é uma lembrança em sépia)
_RE_LEMBRA = re.compile(r"\b(lembra|lembrou|lembranca|lembrando|lembrancas|antigamente|anos atras|quando era|"
                        r"flashback|no passado|do passado|recorda|recordando)\b")
_RE_PENSA = re.compile(r"\b(pensa|pensando|pensou|sonha|sonhando|sonhou|imagina|imaginando|imaginou|deseja|desejando|"
                       r"sente falta|sentindo falta|saudade|saudades|quer muito)\b")
_RE_ENTREGA = re.compile(r"\b(entrega|entregou|entregam|da para|deu para|da a|deu a|passa para|passou para|joga para|"
                         r"jogou para|oferece|ofereceu|empresta|emprestou|devolve|devolveu|mostra para|mostrou para|"
                         r"leva para|levou para|presenteia|presenteou)\b")
_RE_FALA = re.compile(r"\b(diz|disse|dizem|disseram|fala|falou|falam|falaram|pergunta|perguntou|perguntam|responde|"
                      r"respondeu|grita|gritou|gritam|conta|contou|explica|explicou|chama|chamou|sussurra|sussurrou|"
                      r"canta|cantou|cantam|conversa|conversam|conversando|conversaram|avisa|avisou|pede|pediu|"
                      r"reclama|reclamou|agradece|agradeceu)\b")
_RE_SAI = re.compile(r"\b(sai|saiu|saem|vai embora|foi embora|vao embora|foge|fugiu|fogem|parte|partiu|despede|"
                     r"despediu|se despede|corre para fora)\b")


def _de_quem(ch: CenaHistoria, partes: list[str], elenco: dict[str, str]) -> None:
    """3.8: o objeto citado junto com alguém fica com ele: na mão (pessoa), em cima da cabeça (coração, ideia...) ou
    no chão encostado (bicho). Sem dono na frase e com uma pessoa só na cena, a coisa de segurar fica na mão dela."""
    humanos = [f.nome for f in ch.figuras if "bicho" not in TIPOS.get(f.tipo, {})]
    bichos = [f.nome for f in ch.figuras if "bicho" in TIPOS.get(f.tipo, {})]
    usados = set(sum((list(v) for v in ch.pensa.values()), [])) | ({ch.entrega[0]} if ch.entrega else set())
    for p in partes:
        sp = _sa(p)
        limpo = " " + re.sub(r"[^a-z0-9 -]+", " ", sp) + " "
        figs = [n for n, _t, _tr in _figuras_do_texto(p, elenco) if any(f.nome == n for f in ch.figuras)]
        if not figs:
            continue
        for _pos, o in FC._achar(limpo, FC._T_ICONES):
            if o not in ch.objetos or o in usados:
                continue
            if o in CABECA:
                quem = next((n for n in figs if n not in ch.cabeca), None)
                if quem:
                    ch.cabeca[quem] = o
                    usados.add(o)
            elif o in PORTATEIS:
                quem = next((n for n in figs if n in humanos and n not in ch.mao), None)
                if quem:
                    ch.mao[quem] = o
                    usados.add(o)
                else:
                    bicho = next((n for n in figs if n in bichos and n not in ch.perto), None)
                    if bicho:
                        ch.perto[bicho] = o
                        usados.add(o)
    lugar = "sala" if ch.cenario == "casa" else ch.cenario
    sobra = [o for o in ch.objetos if o not in usados and o not in JA_NO_CENARIO.get(lugar, set())]
    for o in sobra:
        if o in PORTATEIS and len(humanos) == 1 and humanos[0] not in ch.mao and o not in MOVEIS:
            ch.mao[humanos[0]] = o
        elif o in CABECA and ch.figuras:
            quem = next((f.nome for f in ch.figuras if f.nome not in ch.cabeca), None)
            if quem:
                ch.cabeca[quem] = o


def _donos(ch: CenaHistoria, partes: list[str], elenco: dict[str, str]) -> None:
    """3.8.3: quem foi citado junto com cada objeto (o 1º personagem do pedaço) e quem fala, explica, mostra ou
    aponta na cena. Serve para saber de quem é o balão com o que a cena explica."""
    nomes = [f.nome for f in ch.figuras]
    for p in partes:
        sp = _sa(p)
        figs = [n for n, _t, _tr in _figuras_do_texto(p, elenco) if n in nomes]
        if not figs:
            continue
        if (_RE_MOSTRA.search(sp) or _RE_FALA.search(sp)) and figs[0] not in ch.mostra:
            ch.mostra.append(figs[0])
        for ic in _icones_do_trecho(" " + re.sub(r"[^a-z0-9 -]+", " ", sp) + " "):
            if ic in ch.objetos:
                ch.dono.setdefault(ic, figs[0])


def _dono_do_balao(ch: CenaHistoria, coisas: list[str]) -> str:
    """3.8.3: de quem é o balão: quem foi citado junto com a coisa, senão quem fala/explica/mostra, senão a 1ª
    pessoa da cena (ou o bicho, se só tem bicho)."""
    nomes = [f.nome for f in ch.figuras]
    for o in coisas:
        if ch.dono.get(o) in nomes:
            return ch.dono[o]
    for n in list(ch.fala_de) + list(ch.mostra):
        if n in nomes:
            return n
    humanos = [f.nome for f in ch.figuras if "bicho" not in TIPOS.get(f.tipo, {})]
    return (humanos or nomes or [""])[0]


def _acontecimentos(ch: CenaHistoria, partes: list[str], elenco: dict[str, str]) -> None:
    """3.7: o que a cena diz que acontece, além de quem está e onde: o tempo (chuva, neve), a lembrança (sépia),
    o pensamento (o objeto vai para o balão em cima da cabeça), a entrega (o objeto passa de um para o outro) e
    quem vai embora."""
    tudo = _sa(" ; ".join(partes))
    if _RE_CHUVA.search(tudo):
        ch.clima = "chuva"
    elif _RE_NEVE.search(tudo) or ch.cenario == "neve":
        ch.clima = "neve"
    ch.lembranca = bool(_RE_LEMBRA.search(tudo))
    nomes = [f.nome for f in ch.figuras]
    for p in partes:
        sp = _sa(p)
        figs = [n for n, _t, _tr in _figuras_do_texto(p, elenco) if n in nomes]
        obs = []
        limpo = " " + re.sub(r"[^a-z0-9 -]+", " ", sp) + " "
        for _pos, ic in FC._achar(limpo, FC._T_ICONES):
            if ic in ch.objetos and ic not in obs:
                obs.append(ic)
        if figs and _RE_PENSA.search(sp) and not ch.close:        # 3.9.1: mesmo sem objeto: a nuvem
            ch.pensa.setdefault(figs[0], [])
            for o in obs[:2]:
                ch.pensa[figs[0]].append(o)
                ch.objetos.remove(o)
        elif len(figs) >= 2 and obs and _RE_ENTREGA.search(sp) and not ch.entrega:
            ch.entrega = (obs[0], figs[0], figs[1])
            ch.objetos.remove(obs[0])
        if figs and _RE_FALA.search(sp) and not ch.close:        # 3.7: quem fala ganha o balão de fala
            for n_ in (figs if re.search(r"\bconvers", sp) else figs[:1]):
                if n_ not in ch.fala_de and n_ not in ch.pensa:
                    ch.fala_de.append(n_)
        for f in ch.figuras:
            if f.expr == "pensativo" and not ch.close and f.nome not in ch.pensa and f.nome not in ch.fala_de:
                ch.pensa[f.nome] = []                                   # 3.9.1: o pensativo também pensa
            if f.nome in figs and _RE_SAI.search(sp):
                trecho = next((tr for n, _t, tr in _figuras_do_texto(p, elenco) if n == f.nome), "")
                if _RE_SAI.search(trecho.partition(" | ")[0]) or len(figs) == 1:
                    f.mov = "sai"
                    if f.pose == "parado":
                        f.pose = "anda"


# ======================================================================
#  3.9.1: o que a narração diz (quem fala, no que se pensa, o lugar de verdade citado)
# ======================================================================
_RE_FALA_NARRA = re.compile(r"\b(diz|disse|dizia|falou|fala|falava|perguntou|pergunta|respondeu|responde|gritou|"
                            r"grita|explicou|explica|contou|conta|sussurrou|sussurra|chamou|avisou|avisa|comentou|"
                            r"exclamou|anunciou|anuncia|declarou|lembrou|brincou|riu e disse|ensinou|ensina)\b")
_PREP_LUGAR = r"(?:em|no|na|nos|nas|para|pra|pro|de|do|da|dos|das|ao|aos|a|ate|pelo|pela|desde|rumo a|perto de)"
LUGARES_AMBIGUOS = {"natal", "vitoria", "salvador", "lima", "belem", "fortaleza", "palmas", "esperanca", "serra",
                    "londrina", "franca", "santos", "sobral", "mar", "rio", "cruz", "paz", "amparo", "ilheus"}


def quem_fala(texto: str, elenco: dict[str, str]) -> list[str]:
    """3.9.1: os personagens que FALAM na narração ("o professor disse", "perguntou a Ana", "Bia: — Vem!"). Quem
    fala é o primeiro personagem da frase antes do verbo (o sujeito) ou o que vem logo depois dele."""
    def sem_ponto(x: str) -> str:
        return re.sub(r"\b(sr|sra|srta|dr|dra|prof|profa|st)\.", r"\1", x)
    s = " " + sem_ponto(_sa(texto or "")) + " "
    ap = {sem_ponto(a): n for a, n in apelidos(elenco).items() if len(a) >= 3}
    mencoes: list[tuple[int, int, str]] = []
    for a in sorted(ap, key=len, reverse=True):
        for m in re.finditer(rf"(?<![a-z]){re.escape(a)}(?![a-z])", s):
            if not any(not (m.end() <= x0 or m.start() >= x1) for x0, x1, _n in mencoes):
                mencoes.append((m.start(), m.end(), ap[a]))
    mencoes.sort()
    out: list[str] = []
    for mv in _RE_FALA_NARRA.finditer(s):
        ini_frase = max(s.rfind(".", 0, mv.start()), s.rfind("!", 0, mv.start()), s.rfind("?", 0, mv.start()),
                        mv.start() - 120)
        antes = [n for x0, _x1, n in mencoes if ini_frase < x0 < mv.start()]
        depois = [n for x0, _x1, n in mencoes if mv.end() <= x0 <= mv.end() + 16]
        quem = antes[0] if antes else (depois[0] if depois else None)
        if quem and quem not in out:
            out.append(quem)
    for x0, x1, n in mencoes:                                   # "Bia: — Vem!"
        if n not in out and re.match(r"\s*:\s*[\"“—-]", s[x1:x1 + 6]):
            out.append(n)
    return out


def icones_da_fala(texto: str, sem: set | None = None) -> list[str]:
    """3.9.1: os desenhos que a narração cita (para a nuvem de quem pensa), sem partes do corpo nem gente."""
    sem = set(sem or ()) | set(CORPO) | {"pessoa", "menino", "menina", "mulher", "homem", "multidao", "bebe", "familia"}
    out: list[str] = []
    limpo = " " + re.sub(r"[^a-z0-9 -]+", " ", _sa(texto or "")) + " "
    for _pos, ic in FC._achar(limpo, FC._T_ICONES):
        if ic in FC.DESENHOS and ic not in sem and ic not in out:
            out.append(ic)
    return out


def lugar_citado(texto: str, elenco: dict[str, str]) -> tuple[str, str] | None:
    """3.9.1: o lugar DE VERDADE que a narração cita ("no Rio de Janeiro", "em Paris", "na Bahia") e que a Fábrica
    conhece: (nome para o mapa, palavra da fala onde ele aparece). Nome de personagem não conta ("Sr. Lima")."""
    try:
        import fabrica_mapa as FMAP
    except Exception:  # noqa: BLE001
        return None
    nomes = set(apelidos(elenco)) | {w for n in elenco for w in n.split()}
    bruto = str(texto or "")
    for m in re.finditer(r"(?<![\wÀ-ú])((?:[A-ZÀ-Ú][\wÀ-ú'-]+)(?:\s+(?:de|do|da|dos|das|del|e)?\s*[A-ZÀ-Ú][\wÀ-ú'-]+){0,3})",
                         bruto):
        cand = m.group(1)
        antes = _sa(bruto[max(0, m.start() - 14):m.start()])
        if not re.search(rf"(?<![a-z]){_PREP_LUGAR}\s+(?:o|a|os|as)?\s*$", antes) and \
                not re.search(r"(?<![a-z])(?:ver|via|viu|visitar|visitou|visita|conhecer|conheceu|explorar|explorou|"
                              r"sobrevoar|sobrevoou|cruzar|cruzou|atravessar|atravessou)\s+(?:o|a|os|as)?\s*$", antes):
            continue
        palavras = cand.split()
        for k in range(len(palavras), 0, -1):              # o pedaço mais comprido que a Fábrica conhece
            pedaco = " ".join(palavras[:k]).strip(" ,.;:!?")
            ch_ = _sa(pedaco)
            if ch_ in nomes or ch_.split()[0] in nomes:
                break
            kn = FMAP.achar_conhecido(pedaco)
            if kn is None:
                continue
            if ch_ in LUGARES_AMBIGUOS and not re.search(r"\b(cidade|estado|pais)\s+d[eoa]s?\s*$", antes):
                break
            return kn.nome, palavras[0]
    return None


def tipos_do_roteiro(r: Any) -> dict[str, str]:
    return ler_personagens(getattr(r, "personagens", "") or "")


# ======================================================================
#  Os quadros
# ======================================================================
POS_X = {1: (540,), 2: (330, 750), 3: (230, 540, 850), 4: (170, 410, 670, 910)}


def _altura(tipo: str) -> int:
    """A altura da folha do personagem na tela (a figura ocupa uns 3/4 dela; os bichos, menos)."""
    t = TIPOS.get(tipo, {})
    if "bicho" in t:
        return 620 if t["bicho"] == "gato" else 700
    return 900


def _largura(f: Figura) -> tuple[int, int]:
    """3.5: até onde o desenho do personagem vai para a esquerda e para a direita do meio (em pixels da tela)."""
    try:
        im = personagem(f.tipo, f.variante, f.expr, f.pose, 0, "", False, _altura(f.tipo))
        bb = im.getchannel("A").getbbox() or (0, 0, im.width, im.height)
        return int(im.width / 2 - bb[0]), int(bb[2] - im.width / 2)
    except Exception:  # noqa: BLE001
        return 200, 200


def _posicoes(ch: CenaHistoria, xs: tuple) -> dict[str, tuple[float, float, float, str]]:
    """3.8.3: {nome: (x, y do alto da folha, altura da folha, tipo)} de cada personagem parado no lugar dele."""
    out = {}
    for k, f in enumerate(ch.figuras):
        alt = _altura(f.tipo)
        out[f.nome] = (xs[k] if k < len(xs) else W / 2, Y_CHAO - alt + 8, alt, f.tipo)
    return out


def _lista_baloes(ch: CenaHistoria) -> list[tuple[str, list, bool]]:
    """3.8.3: os balões da cena, na ordem em que entram: (nome, desenhos dentro, é de fala?). Primeiro o de
    pensamento, depois o do que a pessoa explica, por último o de quem só fala (as bolinhas pulando)."""
    baloes: list[tuple[str, list, bool]] = []
    if getattr(ch, "sem_balao", False):
        return baloes
    for nome, obs in (getattr(ch, "pensa", {}) or {}).items():
        obs_ = [o for o in obs if o in FC.DESENHOS][:MAX_BALAO]
        baloes.append((nome, obs_, False))              # 3.9.1: quem pensa sempre tem a nuvem (sem nada: as bolinhas)
    for nome, obs in (getattr(ch, "explica", {}) or {}).items():
        obs_ = [o for o in obs if o in FC.DESENHOS][:MAX_BALAO]
        if obs_ and not any(b[0] == nome for b in baloes):
            fala = nome in (getattr(ch, "fala_de", []) or []) or nome in (getattr(ch, "mostra", []) or [])
            baloes.append((nome, obs_, fala))
    for nome in getattr(ch, "fala_de", []) or []:
        if not any(b[0] == nome for b in baloes):
            baloes.append((nome, [], True))
    return baloes


def _caixas_dos_baloes(ch: CenaHistoria, pos: dict, obstaculos: list | tuple = (),
                       so_conteudo: bool = False) -> dict[str, tuple]:
    """3.8.3: {nome: (x0, y0, x1, y1, lado)} de cada balão, um sem cobrir o outro. O balão só de bolinhas também
    desvia do que está na parede (`obstaculos`); sem lugar livre, ele não aparece."""
    feitos: dict[str, tuple] = {}
    for nome, itens, _fala in _lista_baloes(ch):
        if nome not in pos or (so_conteudo and not itens):
            continue
        x, py, alt, tipo = pos[nome]
        topo_cab = py + alt * _cabeca_y(tipo) - alt * 0.17
        lado = 1 if x < W / 2 else -1
        evitar = [b[:4] for b in feitos.values()] + ([] if itens else list(obstaculos))
        for lado_, subir in ((lado, 0.0), (-lado, 0.0), (lado, 260.0), (-lado, 260.0)):
            cx_ = _caixa_balao(x, topo_cab, len(itens), lado_, subir)
            if cx_[1] >= 30 and not any(_cruza(cx_, b) for b in evitar):
                feitos[nome] = cx_ + (lado_,)
                break
    return feitos


def arrumar_objetos(ch: CenaHistoria, xs: tuple) -> list[tuple[str, float, float, int, str]]:
    """Onde cada objeto fica: (nome, x, y do meio, tamanho, camada).
    3.8: no lugar que faz sentido, sem flutuar e sem passar por cima de ninguém: o que alguém segura vai na mão dele
    (desenhado junto com ele), o coração e a ideia em cima da cabeça, o relógio e o quadro na parede, o sol e a lua
    no céu (ou na janela, dentro de casa), os móveis no chão atrás, o resto em cima da mesa ou no chão, do lado de
    quem está na cena. O que o cenário já desenha (a TV da sala, o laptop do escritório) não aparece de novo.
    3.8.3: nada solto no chão nem no ar sem motivo e nada em cima de outra coisa. O que não é uma coisa do lugar (o
    gráfico, a onda, o termômetro, a nuvem dentro de casa...) vai para o balão de quem fala, explica ou pensa
    (ch.explica); o som sai do que alguém segura (ch.som_de); o que é da parede ou do céu não fica embaixo do
    balão; a coisa de segurar que não coube na mão nem na mesa e o móvel que não coube no chão saem da cena (em
    vez de ir para o canto)."""
    lugar = "sala" if ch.cenario == "casa" else ch.cenario
    ch.explica, ch.som_de = {}, ""
    na_mao = set(ch.mao.values()) | set(ch.cabeca.values()) | set(ch.perto.values())
    obs = [o for o in ch.objetos if o in FC.DESENHOS and o not in na_mao and o not in CORPO][:MAX_OBJETOS]
    out: list[tuple[str, float, float, int, str]] = []
    ja = JA_NO_CENARIO.get(lugar, set())
    obs = [o for o in obs if o not in ja]
    if "som" in obs and any(f.nome in ch.mao for f in ch.figuras):
        ch.som_de = next(f.nome for f in ch.figuras if f.nome in ch.mao)    # 3.8.3: as ondinhas saem da mão dele
        obs.remove("som")
    dentro = lugar in INTERNOS
    if not dentro and lugar in SOL_E_LUA:
        obs = [o for o in obs if not ((o == "sol" and not ch.noite) or (o == "lua" and ch.noite))]
    obs = [o for o in obs if not (o in PAREDE and not dentro and o != "relogio")]
    if dentro and "flor" in obs and "vaso" in FC.DESENHOS:     # 3.9.1: dentro de casa, a flor está num vaso
        obs = ["vaso" if o == "flor" else o for o in obs]
    if not obs:
        return out
    if not ch.figuras:                                   # só os objetos: grandes, no meio da tela
        lug = {1: ((540, 820, 460),), 2: ((310, 820, 380), (770, 820, 380)),
               3: ((290, 700, 330), (790, 700, 330), (540, 1060, 340)),
               4: ((300, 680, 320), (780, 680, 320), (300, 1060, 320), (780, 1060, 320))}[len(obs)]
        return [(o, x, y, t, "frente") for o, (x, y, t) in zip(obs, lug)]
    # 1) o que vai para onde
    parede, ceu_dentro, ceu_fora, moveis, portateis, conceitos = [], [], [], [], [], []
    pela_janela: list[str] = []
    for o in obs:
        if o in PAREDE:
            parede.append(o)
        elif o in CEU:
            if o not in CEU_NATURAL:                      # coração, ideia, nota soltos: no balão
                conceitos.append(o)
            elif not dentro:
                ceu_fora.append(o)
            elif lugar not in JANELA:                     # dentro, sem janela: no balão
                conceitos.append(o)
            elif not (o == "lua" and ch.noite and lugar in ("sala", "casa", "quarto", "escritorio")):
                ceu_dentro.append(o)                      # (a janela de noite já tem a lua)
        elif o in MOVEIS:
            if dentro and o in FORA_DE_CASA:              # 3.9.1: a árvore, o carro... lá fora, pela janela
                (pela_janela if lugar in JANELA else conceitos).append(o)
            else:
                moveis.append(o)
        elif o in PORTATEIS:
            portateis.append(o)
        else:
            conceitos.append(o)                           # o gráfico, a onda, o termômetro...
    # 2) o balão primeiro: nada do que vem depois pode ficar embaixo dele
    if conceitos and not ch.sem_balao:
        dono = _dono_do_balao(ch, conceitos)
        if dono:
            if dono in ch.cabeca and ch.cabeca[dono] in FC.DESENHOS:   # o símbolo da cabeça entra no balão
                conceitos.insert(0, ch.cabeca[dono])       # (e não é desenhado em cima da cabeça: _por_cima)
            if dono in ch.pensa:                           # quem já pensa: tudo no mesmo balão de pensamento
                ch.pensa[dono] = list(dict.fromkeys(list(ch.pensa[dono]) + conceitos))[:MAX_BALAO]
            else:
                ch.explica[dono] = list(dict.fromkeys(conceitos))[:MAX_BALAO]
    caixas: list[tuple[float, float, float, float]] = \
        [b[:4] for b in _caixas_dos_baloes(ch, _posicoes(ch, xs), so_conteudo=True).values()]
    ocupado = []
    for k, f in enumerate(ch.figuras):
        x = xs[k] if k < len(xs) else W / 2
        e, d = _largura(f)
        ocupado.append((x - e - 12, x + d + 12))
    so_gente = list(ocupado)

    def livre(tam: int, perto_de: float | None = None) -> float | None:
        """O meio de um espaço livre (entre 40 e W-40) que cabe `tam`; com `perto_de`, o mais perto desse x."""
        cortes = sorted(ocupado)
        x0, achados = 40.0, []
        for a_, b_ in cortes + [(W - 40, W - 40)]:
            if a_ - x0 >= tam:
                achados.append((x0, a_))
            x0 = max(x0, b_)
        if not achados:
            return None
        if perto_de is None:
            x0, a_ = max(achados, key=lambda r: r[1] - r[0])
            return (x0 + a_) / 2
        x0, a_ = min(achados, key=lambda r: min(abs(perto_de - (r[0] + tam / 2)), abs(perto_de - (r[1] - tam / 2))))
        return min(max(perto_de, x0 + tam / 2), a_ - tam / 2)

    def livre_em(x0: float, x1: float) -> bool:
        return all(b_ < x0 or a_ > x1 for a_, b_ in so_gente)

    def cabe(x: float, y: float, tam: float) -> bool:
        c = (x - tam / 2, y - tam / 2, x + tam / 2, y + tam / 2)
        return all(c[2] <= b[0] or c[0] >= b[2] or c[3] <= b[1] or c[1] >= b[3] for b in caixas)

    def por(o: str, x: float, y: float, tam: int, cam: str) -> None:
        caixas.append((x - tam / 2, y - tam / 2, x + tam / 2, y + tam / 2))
        out.append((o, x, y, tam, cam))

    # 3) a parede (fora: o relógio num poste da praça), a janela, o céu, os móveis e a mesa
    paredes = list(NA_PAREDE.get(lugar, NA_PAREDE_PADRAO))
    for o in parede:
        if not dentro:
            x = livre(120) or 90
            ocupado.append((x - 60, x + 60))
            por(o, x, 560, 170, "poste")
            continue
        for k_, (x, y, tam) in enumerate(paredes):
            for tam_ in ((int(tam * 1.6), tam) if o == "janela" else (tam,)):   # a janela do tamanho de uma janela
                y_ = max(y, tam_ / 2 + 30)
                if cabe(x, y_, tam_):
                    por(o, x, y_, tam_, "atras")
                    break
            else:
                continue
            paredes.pop(k_)
            break
    if ceu_dentro:
        # 3.9.1: o que é do céu fica DENTRO do vidro (atrás do caixilho), não na frente da janela
        vidros = _vidros(lugar)
        cima = [0, 1]
        for o in ceu_dentro:
            if not cima:
                break
            k_ = cima.pop(0)
            x0, y0, x1, y1 = vidros[k_]
            tam = int(min(x1 - x0, y1 - y0) * 0.78)
            por(o, (x0 + x1) / 2, (y0 + y1) / 2, tam, f"janela{k_}")
    if lugar in JANELA:
        vidros = _vidros(lugar)
        livres_v = [2, 3, 0, 1]
        livres_v = [k_ for k_ in livres_v if not any(a[4] == f"janela{k_}" for a in out)]
        for o in pela_janela:                            # a árvore lá fora: só o alto dela aparece no vidro
            if not livres_v:
                break
            k_ = livres_v.pop(0)
            x0, y0, x1, y1 = vidros[k_]
            tam = int((x1 - x0) * 1.15)
            por(o, (x0 + x1) / 2, y1 + tam * 0.12 - tam / 2, tam, f"janela{k_}")
    ceu_x = [200, 880, 540, 380, 720]
    for o in ceu_fora:
        tam_c = {"dragao": 340, "fada": 300, "cometa": 260}.get(o, 210)     # 3.9: os seres que voam, grandes
        while ceu_x:
            x = ceu_x.pop(0)
            y = (300 if tam_c == 210 else 400) + 50 * (len(out) % 2)
            if cabe(x, y, tam_c):
                por(o, x, y, tam_c, "ceu")
                break
    for o in moveis:
        tam = TAM_MOVEL.get(o, 380)
        x = livre(int(tam * 0.7))
        if x is None:                                  # sem espaço: menor, no maior vão (ou atrás, no canto)
            for menor in (0.75, 0.55):
                x = livre(int(tam * menor * 0.7))
                if x is not None:
                    tam = int(tam * menor)
                    break
        if x is None:                                  # 3.9.1: sem vão livre, não aparece (nada de canto cortado)
            continue
        tam = int(min(tam, 2 * (x - 12), 2 * (W - 12 - x)))   # inteiro dentro da tela
        y = Y_CHAO + 20 - tam * 0.42
        if not cabe(x, y, tam * 0.7):                  # o canto já tem outra coisa: este sai
            continue
        ocupado.append((x - tam * 0.35, x + tam * 0.35))
        por(o, x, y, tam, "atras")
    mesas = list(MESAS.get(lugar, ()))
    for o in portateis:                                # em pé em cima da mesa, onde ninguém tampa
        mesa = next((m for m in mesas if livre_em(m[0] - 60, m[1] + 60)), None)
        if mesa is not None:
            mesas.remove(mesa)
            tam = 150
            por(o, (mesa[0] + mesa[1]) / 2, mesa[2] - tam * 0.40, tam, "atras")
            continue
        tam = 170                                      # no chão, num vão livre do lado de quem está na cena
        x = livre(tam, perto_de=xs[0] if xs else None)
        y = Y_CHAO + 10 - tam * 0.40
        if x is not None and cabe(x, y, tam):
            ocupado.append((x - tam / 2, x + tam / 2))
            por(o, x, y, tam, "atras")
        # 3.8.3: sem mesa, sem mão e sem vão livre, a coisa sai (não vai mais para o canto, por cima de alguém)
    return out



# ======================================================================
#  3.9: a história sempre em ação: o detalhe (as mãos, os pés, os olhos), quem entra e sai andando, a íris na
#  troca de lugar e os efeitos de cada ação (poeira, velocidade, vapor, suor, susto, corações e brilhos)
# ======================================================================
PARTES_DETALHE = {
    "olhos": ("olho", "olhos", "olhinhos", "olhar", "espia", "espiando", "eye", "eyes"),
    "pes": ("pe", "pes", "pezinho", "pezinhos", "passo", "passos", "sapato", "sapatos", "tenis", "pata", "patas",
            "patinha", "patinhas", "feet", "foot", "paw", "paws"),
    "maos": ("mao", "maos", "maozinha", "maozinhas", "dedo", "dedos", "hand", "hands"),
    "rosto": ("rosto", "cara", "boca", "sorriso", "face"),
}
_RE_ACAO_PES = re.compile(r"\b(corre|correndo|correu|correm|anda|andando|andou|caminha|caminhando|caminhou|pula|"
                          r"pulando|pulou|salta|saltando|saltou|sobe|subindo|subiu|desce|descendo|desceu|pisa|pisando|"
                          r"pisou|foge|fugindo|fugiu|danca|dancando|dancou|run|runs|running|walk|walks|walking|jump|"
                          r"jumps|jumping)\b")
_RE_ACAO_MAOS = re.compile(r"\b(pega|pegou|pegando|segura|segurou|segurando|abre|abriu|abrindo|entrega|entregou|"
                           r"entregando|usa|usou|usando|acende|acendeu|levanta|levantou|ergue|ergueu|mexe|mexeu|agarra|"
                           r"agarrou|aperta|apertou|toca|tocou|escreve|escreveu|joga|jogou|guarda|guardou|esconde|"
                           r"escondeu|tira|tirou|balanca|balancou|sacode|sacudiu|grab|grabs|holds|opens|gives)\b")
_RE_CORRE = re.compile(r"\b(corre|correndo|correu|correm|foge|fugindo|fugiu|disparou|dispara|run|runs|running)\b")
_RE_PULA = re.compile(r"\b(pula|pulando|pulou|salta|saltando|saltou|jump|jumps|jumping)\b")
# o que brilha (as coisas mágicas e os tesouros ganham brilhinhos em volta)
BRILHAM = {"varinha", "pocao", "portal", "fada", "pluma", "bau", "diamante", "coroa", "cometa", "floco", "trofeu",
           "medalha", "estrela"}
T_ENTRA, T_SAI, T_IRIS_ABRE, T_IRIS_FECHA = 1.0, 0.9, 0.45, 0.4


def _cabeca(tipo: str) -> tuple[float, float]:
    """(y do meio da cabeça, raio) em fração da altura da folha (a mesma conta do desenho)."""
    t = TIPOS.get(tipo, {})
    if "bicho" in t:
        return 0.62, 0.10
    if t.get("crianca"):
        return (322 - 70 * 0.88) / ALT_C, 70 / ALT_C
    return (240 - 64 * 0.88) / ALT_C, 64 / ALT_C


def marcar_detalhe(ch: CenaHistoria, termos: str) -> None:
    """3.9: "> detalhe: Lia mãos segurando a chave" (ou "pés correndo", "olhos"): a cena inteira é o detalhe."""
    s = _sa(termos)
    parte = _palavra(s, PARTES_DETALHE)
    if not parte:
        parte = "pes" if _RE_ACAO_PES.search(s) else ("maos" if (_RE_ACAO_MAOS.search(s) or ch.mao or ch.entrega)
                                                      else "olhos")
    jeito = "corre" if _RE_CORRE.search(s) else ("pula" if _RE_PULA.search(s) else "anda")
    nome = ch.entrega[1] if (parte == "maos" and ch.entrega) else (ch.figuras[0].nome if ch.figuras else "")
    ch.detalhe = (parte, nome, 0.0, None, "entrega" if (parte == "maos" and ch.entrega) else jeito)
    ch.detalhe_cena = True


def detalhe_automatico(ch: CenaHistoria, termos: str, texto: str, dur: float, palavras: list) -> None:
    """3.9: numa cena com ação e tempo para isso, um corte rápido para o detalhe (uns 1,3 s): as mãos passando o
    objeto ou pegando a coisa, os pés correndo ou pulando, os olhos no susto. Entra na palavra da ação."""
    if ch.close or ch.detalhe or not ch.figuras or dur < 3.2:
        return
    s = _sa(termos) + " | " + _sa(texto)
    humanos = [f for f in ch.figuras if "bicho" not in TIPOS.get(f.tipo, {})]
    escolha = None
    if len(ch.entrega) == 3 and any(f.nome == ch.entrega[1] for f in humanos) and \
            any(f.nome == ch.entrega[2] for f in ch.figuras):
        escolha = ("maos", ch.entrega[1], "entrega")
    elif any(f.pose in ("corre", "pula") for f in ch.figuras):
        f = next(f for f in ch.figuras if f.pose in ("corre", "pula"))
        escolha = ("pes", f.nome, f.pose)
    elif ch.mao and any(f.nome in ch.mao for f in humanos) and _RE_ACAO_MAOS.search(s):
        escolha = ("maos", next(f.nome for f in humanos if f.nome in ch.mao), "")
    elif dur >= 3.6 and any(f.pose == "anda" for f in ch.figuras):
        escolha = ("pes", next(f.nome for f in ch.figuras if f.pose == "anda"), "anda")
    elif dur >= 3.6 and any(f.expr in ("surpreso", "assustado") for f in humanos):
        escolha = ("olhos", next(f.nome for f in humanos if f.expr in ("surpreso", "assustado")), "")
    if escolha is None:
        return
    lg = min(1.4, max(1.1, dur * 0.3))
    t0 = dur * 0.35
    rx = _RE_ACAO_PES if escolha[0] == "pes" else (_RE_ACAO_MAOS if escolha[0] == "maos" else None)
    if rx is not None:
        for a, _b, w in palavras or ():
            if rx.search(_sa(str(w))):
                t0 = float(a)
                break
    t0 = max(0.9, min(t0, dur - lg - 0.5))
    if t0 + lg > dur - 0.4:
        return
    ch.detalhe = (escolha[0], escolha[1], t0, t0 + lg, escolha[2])


def _pedaco(f: Figura, expr: str, pose: str, fase: int, alt: float, y0f: float = 0.0, y1f: float = 1.0,
            virado: bool = False, olhar: str = "") -> tuple[Image.Image, float]:
    """3.9: um pedaço do personagem (de y0f a y1f da folha) na altura `alt` — mais barato do que o corpo inteiro
    quando a câmera está bem perto. Devolve o pedaço e onde ele começa (em px, a partir do alto da figura)."""
    folha = _desenho(f.tipo if f.tipo in TIPOS else "menino", int(f.variante), expr, pose, int(fase) % FASES, olhar,
                     bool(virado))
    a, b = int(folha.height * y0f), int(folha.height * y1f)
    esc = alt / folha.height
    pd = folha.crop((0, a, folha.width, b))
    return pd.resize((max(1, int(folha.width * esc)), max(1, int((b - a) * esc))), Image.BICUBIC), a * esc


def _nuvem_poeira(d: ImageDraw.ImageDraw, x: float, y: float, r: float, a: int) -> None:
    for dx, dy, k in ((-0.6, 0.1, 0.7), (0.0, -0.2, 1.0), (0.6, 0.05, 0.75)):
        rr = r * k
        d.ellipse([x + dx * r - rr, y + dy * r - rr, x + dx * r + rr, y + dy * r + rr], fill=(236, 226, 210, a))


def _poeira(d: ImageDraw.ImageDraw, x: float, y: float, t: float, escala: float = 1.0, lado: int = -1,
            periodo: float = 0.28) -> None:
    """3.9: as nuvenzinhas de poeira nos pés de quem anda ou corre (nascem no pé e ficam para trás)."""
    for k in range(3):
        q = ((t / periodo) + k / 3) % 1.0
        _nuvem_poeira(d, x + lado * q * 70 * escala, y - q * 26 * escala, (10 + 22 * q) * escala,
                      int(200 * (1 - q) ** 1.3))


def _linhas_velocidade(d: ImageDraw.ImageDraw, x0: float, x1: float, y0: float, y1: float, t: float,
                       cor: tuple = (255, 255, 255), n: int = 6) -> None:
    """3.9: os riscos de velocidade (atrás de quem corre)."""
    for k in range(n):
        y = y0 + (y1 - y0) * ((k * 0.618 + 0.13) % 1.0)
        fase = (t * 3.2 + k * 0.37) % 1.0
        lg = (x1 - x0) * (0.35 + 0.4 * ((k * 0.43) % 1.0))
        xa = x0 + (x1 - x0 - lg) * fase
        d.line([(xa, y), (xa + lg, y)], fill=tuple(cor[:3]) + (int(200 * math.sin(math.pi * fase)),), width=6)


def _brilhinhos(d: ImageDraw.ImageDraw, cx: float, cy: float, raio: float, t: float, n: int = 4,
                semente: int = 0) -> None:
    """3.9: estrelinhas piscando em volta das coisas mágicas."""
    for k in range(n):
        a = (semente * 1.7 + k * 2 * math.pi / n + t * 0.6) % (2 * math.pi)
        b = abs(math.sin(t * 3.1 + k * 1.9 + semente))
        rr = raio * (0.85 + 0.25 * math.sin(k * 2.3 + semente))
        x, y = cx + math.cos(a) * rr, cy + math.sin(a) * rr
        r = (6 + 12 * b) * max(0.6, raio / 160)
        if b < 0.15:
            continue
        k_ = 0.28
        d.polygon([(x, y - r), (x + r * k_, y - r * k_), (x + r, y), (x + r * k_, y + r * k_), (x, y + r),
                   (x - r * k_, y + r * k_), (x - r, y), (x - r * k_, y - r * k_)], fill=(255, 246, 190, int(255 * b)))


def _coracao(d: ImageDraw.ImageDraw, x: float, y: float, r: float, a: int) -> None:
    cor = (240, 70, 110, a)
    d.ellipse([x - r, y - r * 0.6, x, y + r * 0.35], fill=cor)
    d.ellipse([x, y - r * 0.6, x + r, y + r * 0.35], fill=cor)
    d.polygon([(x - r * 0.96, y), (x + r * 0.96, y), (x, y + r * 1.05)], fill=cor)


def _gota(d: ImageDraw.ImageDraw, x: float, y: float, r: float, a: int, cor: tuple = (110, 190, 255)) -> None:
    d.polygon([(x, y - r * 1.8), (x + r * 0.9, y - r * 0.1), (x - r * 0.9, y - r * 0.1)], fill=tuple(cor) + (a,))
    d.ellipse([x - r, y - r, x + r, y + r], fill=tuple(cor) + (a,), outline=TINTA + (a,), width=3)


def _efeitos_da_cara(d: ImageDraw.ImageDraw, f: Figura, hx: float, hy: float, hr: float, t: float) -> None:
    """3.9: o efeito de cada emoção, perto da cabeça: vapor (bravo), suor e tremidinha (assustado), riscos de susto
    (surpreso), corações (emocionado)."""
    if f.expr == "bravo":
        for k, s_ in enumerate((-1, 1)):
            q = (t / 1.1 + k * 0.5) % 1.0
            _nuvem_poeira(d, hx + s_ * hr * (0.95 + 0.4 * q), hy - hr * (0.7 + 0.9 * q), hr * (0.12 + 0.18 * q),
                          int(220 * (1 - q)))
    elif f.expr == "assustado":
        q = (t / 1.3) % 1.0
        _gota(d, hx + hr * 0.92, hy - hr * 0.35 + q * hr * 0.5, hr * 0.11, int(255 * min(1.0, (1 - q) * 3)))
        for k in range(3):
            y = hy - hr * 0.4 + k * hr * 0.32
            off = 3 * math.sin(t * 40 + k)
            d.line([(hx - hr * 1.32 + off, y), (hx - hr * 1.12 + off, y - hr * 0.06)], fill=TINTA + (200,), width=5)
    elif f.expr == "surpreso":
        q = (t / 1.5) % 1.0
        a = int(255 * (1 - q))
        for k, ang in enumerate((-1.25, -0.85, -0.45)):
            r0, r1 = hr * (1.18 + 0.12 * q), hr * (1.42 + 0.18 * q)
            d.line([(hx + math.cos(ang) * r0, hy + math.sin(ang) * r0), (hx + math.cos(ang) * r1,
                                                                         hy + math.sin(ang) * r1)],
                   fill=(255, 200, 40, a), width=8)
    elif f.expr == "emocionado":
        for k in range(2):
            q = (t / 1.6 + k * 0.5) % 1.0
            _coracao(d, hx + (k * 2 - 1) * hr * (0.9 + 0.2 * math.sin(q * 6)), hy - hr * (0.5 + 1.1 * q),
                     hr * (0.12 + 0.08 * q), int(240 * (1 - q)))


def _iris(fr: Image.Image, cx: float, cy: float, r: float) -> Image.Image:
    """3.9: a íris do desenho animado: tudo preto fora de um círculo (abrindo no começo de um lugar novo, fechando
    no fim, antes de mudar de lugar)."""
    if r >= math.hypot(max(cx, W - cx), max(cy, H - cy)):
        return fr
    m = Image.new("L", (W // 4, H // 4), 0)
    if r > 1:
        ImageDraw.Draw(m).ellipse([(cx - r) / 4, (cy - r) / 4, (cx + r) / 4, (cy + r) / 4], fill=255)
    m = m.resize(fr.size, Image.BILINEAR)
    return Image.composite(fr, Image.new(fr.mode, fr.size, (10, 8, 18) if fr.mode == "RGB" else (10, 8, 18, 255)),
                           m)


def _camera_ok(cx: float, cy: float, z: float) -> tuple[float, float, float]:
    """3.9.1: a câmera (o ponto do cenário no meio da tela e o zoom), sem sair do cenário."""
    z = max(1.0, float(z))
    hw, hh = W / (2 * z), H / (2 * z)
    return min(max(cx, hw), W - hw), min(max(cy, hh), H - hh), z


def _na_tela(cam: tuple | None, x: float, y: float) -> tuple[float, float]:
    """3.9.1: onde o ponto (x, y) do cenário aparece na tela com a câmera."""
    if cam is None:
        return x, y
    cx, cy, z = cam
    return (x - cx) * z + W / 2, (y - cy) * z + H / 2


def _fundo_da_camera(base: Image.Image, cam: tuple | None, cache: dict) -> Image.Image:
    """3.9.1: o cenário visto pela câmera: o pedaço em volta do ponto, z vezes maior (um pouco desfocado quando a
    câmera chega bem perto: o foco é o personagem). É o MESMO zoom das figuras e das coisas: tudo condiz."""
    if cam is None:
        return base.convert("RGBA")
    cx, cy, z = cam
    chave = (round(cx), round(cy), round(z, 3))
    if chave not in cache:
        if len(cache) > 3:
            cache.clear()
        hw, hh = W / (2 * z), H / (2 * z)
        im = base.resize((W, H), Image.BICUBIC, box=(cx - hw, cy - hh, cx + hw, cy + hh))
        if z >= 1.6:
            im = im.filter(ImageFilter.GaussianBlur(min(7.0, 1.3 * z)))
        cache[chave] = im.convert("RGBA")
    return cache[chave]


def _boneco(f: Figura, expr: str, pose: str, fase: int, olhar: str, virado: bool, alt: float, px: float,
            py: float) -> tuple[Image.Image, float, float] | None:
    """3.9.1: o personagem com o alto em (px, py) e altura `alt`. Bem de perto, só o pedaço que aparece na tela
    (o resto não é desenhado). Devolve a imagem e onde colar."""
    if py > H or py + alt < 0:
        return None
    if alt <= 1700:
        im = personagem(f.tipo, f.variante, expr, pose, fase, olhar, virado, int(alt))
        return im, px, py
    y0f = max(0.0, -py / alt - 0.01)
    y1f = min(1.0, (H - py) / alt + 0.01)
    if y1f <= y0f:
        return None
    pd, topo = _pedaco(f, expr, pose, fase, alt, y0f, y1f, virado=virado, olhar=olhar)
    return pd, px, py + topo


def _brilho_redondo(fr: Image.Image, x: float, y: float, r: float, cor: tuple, a: int) -> None:
    t_ = int(r * 4)
    cam = Image.new("RGBA", (t_, t_), (0, 0, 0, 0))
    ImageDraw.Draw(cam).ellipse([t_ / 2 - r, t_ / 2 - r, t_ / 2 + r, t_ / 2 + r], fill=tuple(cor[:3]) + (a,))
    _colar_cortado(fr, cam.filter(ImageFilter.GaussianBlur(r * 0.4)), x - t_ / 2, y - t_ / 2)


def _colar_cortado(fr: Image.Image, cam: Image.Image, x: float, y: float) -> None:
    x, y = int(x), int(y)
    x0, y0, x1, y1 = max(0, x), max(0, y), min(fr.width, x + cam.width), min(fr.height, y + cam.height)
    if x1 > x0 and y1 > y0:
        fr.alpha_composite(cam.crop((x0 - x, y0 - y, x1 - x, y1 - y)), (x0, y0))


def quadros(c: Any, n: int, ca: Any, ch: CenaHistoria, lento: bool = False, titulo: str = "",
            anterior: CenaHistoria | None = None, titulo_ate: float = 0.0, depois: CenaHistoria | None = None,
            acao: bool = True, iris: bool = True, inserto: tuple | None = None) -> Iterator[Image.Image]:
    """Os quadros de uma cena da história: o cenário, as figuras no chão (cada uma com a sua expressão e pose,
    olhando para as outras) e os objetos.
    3.5: os objetos têm lugar certo (móveis no chão atrás, coisas do céu em cima, o resto nas mãos ou no chão).
    3.8.3: `titulo_ate` = até quando o título da história ocupa o alto da tela: o balão e o que fica lá em cima
    (na parede, no céu) só aparecem depois dele.
    3.9: `depois` = a cena seguinte. Com `acao`: quem chega no mesmo lugar entra andando pelo lado mais perto, quem
    não está na próxima cena sai andando, o que some da próxima cena encolhe; o corte para o detalhe (mãos, pés,
    olhos); os efeitos das ações e das emoções. Com `iris`: a íris abre num lugar novo e fecha antes de mudar.
    3.9.1: o close e o detalhe são uma CÂMERA de verdade: o cenário, as figuras e as coisas crescem juntos (o fundo
    do zoom é o mesmo lugar, na mesma escala). A coisa na mão fica pelo ponto de segurar (a bandeira pelo mastro).
    `inserto` = (de, até, quadro(t)): o mapa do lugar citado, no meio da cena."""
    import fabrica_anim as FA
    fps = ca.fps
    base = cenario(ch.cenario, ch.noite)
    figs = ch.figuras
    xs = POS_X.get(len(figs), POS_X[4])
    arranjo = arrumar_objetos(ch, xs)                    # 3.9.1: também no close (o zoom mostra o mesmo lugar)
    obst = [(x_ - t_ / 2, y_ - t_ / 2, x_ + t_ / 2, y_ + t_ / 2) for _n, x_, y_, t_, cam_ in arranjo
            if cam_ in ("atras", "poste", "ceu")]
    caixas_b = {} if (ch.close or ch.detalhe_cena) else _caixas_dos_baloes(ch, _posicoes(ch, xs), obst)   # 3.8.3
    dur_c = n / max(1, fps)

    ja_tinha = set(getattr(anterior, "objetos", []) or []) if anterior is not None and \
        getattr(anterior, "cenario", "") == ch.cenario else set()          # 3.8: o que já estava não pula de novo
    if ch.close or ch.detalhe_cena:                      # 3.9.1: a câmera chegou perto do que já estava lá
        ja_tinha |= set(ch.objetos) | set(ch.mao.values())

    # 3.9: quem entra, quem sai, o que some e a íris (o lugar muda antes ou depois desta cena)
    def normal(h: CenaHistoria | None) -> bool:
        """Uma cena aberta (nem close nem detalhe)."""
        return h is not None and not h.close and not getattr(h, "detalhe_cena", False)
    lugar_novo = anterior is not None and anterior.cenario != ch.cenario
    entra: set[str] = set()
    if acao and normal(anterior) and not lugar_novo and normal(ch):
        antes = {g.nome for g in anterior.figuras}
        entra = {f.nome for f in figs if f.nome not in antes}
    sai: set[str] = set()
    some: set[str] = set()
    if acao and normal(depois) and depois.cenario == ch.cenario and normal(ch):
        depois_n = {g.nome for g in depois.figuras}
        sai = {f.nome for f in figs if f.nome not in depois_n}
        some = {o for o in (x[0] for x in arranjo) if o not in depois.objetos}
    abre = iris and lugar_novo
    fecha = iris and depois is not None and depois.cenario != ch.cenario
    det = ch.detalhe if (acao or ch.detalhe_cena) and ch.detalhe and figs else ()
    det_ini = float(det[2]) if det else 0.0
    det_fim = (float(det[3]) if det[3] is not None else dur_c) if det else 0.0
    ent = ch.entrega if len(getattr(ch, "entrega", ()) or ()) == 3 else ()
    ent_ini = 0.8 + (T_ENTRA if ent and (ent[1] in entra or ent[2] in entra) else 0.0)
    fundos: dict = {}

    def objetos(fr: Image.Image, t: float, camadas: tuple, cam: tuple | None) -> None:
        z = cam[2] if cam else 1.0
        d_ = ImageDraw.Draw(fr, "RGBA")
        for k, (nome, ox, oy, tam, camada) in enumerate(arranjo):
            if camada not in camadas and not (camada.startswith("janela") and "janela" in camadas):
                continue
            t0 = titulo_ate if (oy - tam / 2) < 520 else 0.0     # 3.8.3: lá em cima, depois do título
            e = 1.0 if nome in ja_tinha else FA.ease_out_back(min(1.0, max(0.0, (t - t0 - 0.12 * k) / 0.4)))
            if nome in some:                                     # 3.9: não está na próxima cena: encolhe e some
                e *= 1.0 - FA.ease_in_out_cubic(min(1.0, max(0.0, (t - (dur_c - 0.38)) / 0.3)))
            if e <= 0.05:
                continue
            boia = 4 * math.sin(t * 2.2 + k) if camada == "ceu" else 0.0   # 3.8.3: o que está parado fica parado
            vai = 0.0
            if camada == "ceu" and nome in ("dragao", "fada"):  # 3.9: os seres que voam voam de verdade
                boia, vai = 16 * math.sin(t * 3.0 + k), 34 * math.sin(t * 1.1 + k)
            tt = max(1, int(tam * e))
            topo = (oy + tam / 2 - tt) if camada in ("atras", "poste") else (oy - tt / 2)   # cresce do chão
            x_t, y_t = _na_tela(cam, ox - tt / 2 + vai, topo + boia)
            ttz = max(1, int(tt * z))
            if x_t > W or y_t > H or x_t + ttz < 0 or y_t + ttz < 0:
                continue
            if camada == "poste":                            # 3.8: o relógio da praça, num poste
                ax, ay = _na_tela(cam, ox - 10, oy)
                bx_, by_ = _na_tela(cam, ox + 10, Y_CHAO + 6)
                d_.rectangle([ax, ay, bx_, by_], fill=(70, 70, 86), outline=TINTA, width=max(2, int(4 * z)))
            ic = FC.icone(nome, max(1, int(tam * z)) if z > 1.01 else tam, int(t * 8) % 16)
            if ic.width != ttz:
                ic = ic.resize((ttz, ttz), Image.LANCZOS)
            if camada.startswith("janela"):                  # 3.9.1: só no vidro (atrás do caixilho)
                k_ = int(camada[6:] or 0)
                vx0, vy0, vx1, vy1 = _vidros(ch.cenario if ch.cenario != "casa" else "sala")[k_]
                (a0, b0), (a1, b1) = _na_tela(cam, vx0, vy0), _na_tela(cam, vx1, vy1)
                masc = Image.new("L", (ttz, ttz), 0)
                ImageDraw.Draw(masc).rectangle([a0 - x_t, b0 - y_t, a1 - x_t, b1 - y_t], fill=255)
                ic = ic.copy()
                ic.putalpha(Image.composite(ic.getchannel("A"), Image.new("L", ic.size, 0), masc))
            _colar_cortado(fr, ic, x_t, y_t)
            if acao and nome in BRILHAM and e > 0.9 and not camada.startswith("janela"):   # 3.9: o mágico brilha
                _brilhinhos(d_, x_t + ttz / 2, y_t + ttz / 2, ttz * 0.62, t, 4, k)

    def na_mao(fr: Image.Image, f: Figura, alt: float, px: float, py: float, pose: str, fase_: int, t: float,
               virado: bool, o: str | None = None) -> tuple | None:
        """3.8: o objeto na mão. 3.8.1: na FRENTE do personagem, com a mão desenhada por cima dele (segurando).
        3.8.3: devolve onde ficou (x, y, lado, tamanho), para o som sair dali.
        3.9.1: preso pelo ponto de segurar (a bandeira pelo mastro, o balão pela linha, a lanterna pelo cabo)."""
        o = ch.mao.get(f.nome) if o is None else o
        if not o or o not in FC.DESENHOS:
            return None
        lado = -1 if pose in ("acena", "aponta") else 1
        m = mao_na_folha(f.tipo, f.variante, pose, fase_, lado)
        if m is None:
            return None
        larg = alt * LARG_C / ALT_C
        mx = (LARG_C - m[0]) if virado else m[0]
        hx, hy = px + mx * larg / LARG_C, py + m[1] * alt / ALT_C
        e = 1.0 if (o in ja_tinha or (ent and o == ent[0])) else \
            FA.ease_out_back(min(1.0, max(0.0, (t - 0.2) / 0.4)))
        tam0 = max(8, int(alt * 0.15))                 # 3.8.3: do tamanho de uma coisa de segurar
        tam = max(1, int(tam0 * e))
        ic = FC.icone(o, tam0, int(t * 8) % 16)
        gx, gy = _pega(o)
        if (lado < 0) != virado and o in VIRA_NA_MAO:   # na mão do outro lado, a coisa vira (o mastro do lado da mão)
            ic = ic.transpose(Image.FLIP_LEFT_RIGHT)
            gx = 200 - gx
        if tam != ic.width:
            ic = ic.resize((tam, tam), Image.LANCZOS)
        _colar_cortado(fr, ic, hx - gx / 200 * tam, hy - gy / 200 * tam)
        esc_ = alt / ALT_C                             # a mão por cima do objeto (segurando)
        r, b_ = 11 * esc_, 4 * esc_
        pele = _variante(f.tipo, f.variante).get("pele", (240, 200, 160))
        dm = ImageDraw.Draw(fr, "RGBA")
        dm.ellipse([hx - r - b_, hy - r - b_, hx + r + b_, hy + r + b_], fill=TINTA + (255,))
        dm.ellipse([hx - r, hy - r, hx + r, hy + r], fill=tuple(pele[:3]) + (255,))
        cx_o, cy_o = hx + (100 - gx) / 200 * tam0, hy + (100 - gy) / 200 * tam0
        if acao and o in BRILHAM:
            _brilhinhos(dm, cx_o, cy_o, tam0 * 0.7, t, 4, 2)
        return (cx_o, cy_o, lado, tam0)

    def centro_iris(onde: dict) -> tuple[float, float]:
        if onde:
            x_, py_, a_, tp_ = next(iter(onde.values()))
            return x_, py_ + a_ * _cabeca(tp_)[0]
        return W / 2, H * 0.45

    vel = 0.5 if lento else 1.0                  # 3.3: câmera lenta nos momentos fortes
    ult_onde: dict[str, tuple] = {}

    def no_cenario(k: int, f: Figura) -> tuple[float, float, float]:
        """(x do meio, y do alto, altura) da figura no plano aberto, parada."""
        x = xs[k] if k < len(xs) else W / 2
        alt = _altura(f.tipo)
        return x, Y_CHAO - alt + 8, alt

    def quadro_aberto(t: float, fase: int, cam: tuple | None = None, forca: dict | None = None) -> Image.Image:
        """O cenário, as figuras (entrando, saindo, com o que seguram) e o que vai por cima, visto pela câmera.
        `forca` = {nome: (pose, dx, objeto na mão)} durante o detalhe (os pés correndo, a mão segurando)."""
        z = cam[2] if cam else 1.0
        fr = _fundo_da_camera(base, cam, fundos).copy()
        objetos(fr, t, ("atras", "poste", "ceu", "janela"), cam)
        onde_fig: dict[str, tuple] = {}
        maos: dict[str, tuple] = {}
        efeitos: list[tuple] = []
        # 3.9: o objeto da entrega fica na mão de quem dá, voa e fica na mão de quem recebe (depois de chegar)
        q_ent = min(1.0, max(0.0, (t - ent_ini) / 1.0)) if ent else 0.0
        for k, f in enumerate(figs):
            x, py0, alt = no_cenario(k, f)
            outros = [xs[j] for j in range(len(figs)) if j != k]
            olhar = "d" if outros and sum(outros) / len(outros) > x else ("e" if outros else "")
            bicho = "bicho" in TIPOS.get(f.tipo, {})
            virado = olhar == "e" and bicho
            dx = 0.0
            pose_mov = ""
            lado = -1 if x < W / 2 else 1
            rumo = -lado                                 # 3.9: para onde anda (entra para o meio, sai para o lado)
            if f.nome in entra and t < (0.6 if f.pose == "corre" else T_ENTRA):   # 3.9: chega pelo lado mais perto
                q = t / (0.6 if f.pose == "corre" else T_ENTRA)
                larg_ = 300 if not bicho else 380
                dx0 = -(x + larg_) if lado < 0 else (W - x + larg_)
                dx = dx0 * (1 - FA.ease_out_cubic(q))
                pose_mov = "corre" if f.pose == "corre" else "anda"
                virado = bicho and lado > 0
                olhar = "e" if lado > 0 else "d"
            elif f.nome not in entra and f.pose == "anda" and cam is None:
                dx = (1 - min(1.0, t / 1.6)) * (-140 if x < W / 2 else 140)
            elif f.nome not in entra and f.pose == "corre" and cam is None:
                dx = (1 - min(1.0, t / 0.9)) * (-320 if x < W / 2 else 320)
            elif f.pose == "abraca" and len(figs) >= 2:
                dx = (40 if x < W / 2 else -40) * min(1.0, t / 0.8)
            if getattr(f, "mov", "") == "sai" or f.nome in sai:   # 3.7: vai embora no fim (3.9: andando)
                t_s = 1.2 if getattr(f, "mov", "") == "sai" else T_SAI
                q = min(1.0, max(0.0, (t - (dur_c - t_s)) / max(0.3, t_s - 0.1)))
                if q > 0:
                    dx += (q * q) * (W * 0.78) * lado
                    pose_mov, rumo = "anda", lado
                    virado = bicho and lado < 0
                    olhar = "d" if lado > 0 else "e"
            o_forca = None
            mexe_forca = False
            if forca and f.nome in forca:                # 3.9.1: no detalhe (os pés, as mãos)
                pf, dxf, of_, mexe_forca = forca[f.nome]
                pose_mov, dx, o_forca = pf or pose_mov, dxf if dxf is not None else dx, of_
            o_mao: str | None = o_forca
            if o_mao is None and ent and f.nome == ent[1]:
                o_mao = ent[0] if q_ent <= 0 else ""
            elif o_mao is None and ent and f.nome == ent[2]:
                o_mao = ent[0] if q_ent >= 1 else (ch.mao.get(f.nome) or "")
            segura = (ch.mao.get(f.nome) if o_mao is None else o_mao)
            pose = pose_mov or ("segura" if f.pose == "parado" and segura else f.pose)   # 3.8: segura o que tem
            alt_z = alt * z
            px_c, py_c = _na_tela(cam, x + dx - alt * LARG_C / ALT_C / 2, py0)
            bn = _boneco(f, f.expr, pose, fase, olhar if not bicho else "", virado, alt_z, px_c, py_c)
            if bn is not None:
                _colar_cortado(fr, bn[0], bn[1], bn[2])
            mo = na_mao(fr, f, alt_z, px_c, py_c, pose, fase, t, virado, o_mao)   # 3.8.1: na frente
            if mo is not None:
                maos[f.nome] = mo
            o = ch.perto.get(f.nome)                       # 3.8: o objeto encostado no bicho, no chão
            if o and o in FC.DESENHOS and bn is not None:
                lado_b = -1 if virado else 1
                tam_o = int(alt_z * 0.22)
                larg_z = alt_z * LARG_C / ALT_C
                ox = px_c + (larg_z * 0.82 if lado_b > 0 else larg_z * 0.18) + lado_b * tam_o * 0.15
                e = 1.0 if o in ja_tinha else FA.ease_out_back(min(1.0, max(0.0, (t - 0.25) / 0.4)))
                if e > 0.05:
                    tt = max(1, int(tam_o * e))
                    _colar_cortado(fr, FC.icone(o, tt, int(t * 8) % 16), ox - tt / 2, py_c + alt_z - tt * 0.9)
            onde_fig[f.nome] = (px_c + alt_z * LARG_C / ALT_C / 2, py_c, alt_z, f.tipo)
            if acao:
                efeitos.append((f, px_c + alt_z * LARG_C / ALT_C / 2, py_c, alt_z, pose, abs(dx) > 2 or mexe_forca,
                                rumo))
        objetos(fr, t, ("frente", "chao"), cam)
        if acao and efeitos:                                   # 3.9: os efeitos de cada ação e emoção
            d = ImageDraw.Draw(fr, "RGBA")
            for f, x, py, alt_, pose, mexendo, lado in efeitos:
                pe_y = py + alt_ - 14 * (alt_ / 900)
                if mexendo and pose in ("anda", "corre"):
                    _poeira(d, x - lado * alt_ * 0.08, pe_y, t, alt_ / 900 * (1.4 if pose == "corre" else 1.0),
                            -lado, 0.22 if pose == "corre" else 0.3)
                    if pose == "corre":
                        _linhas_velocidade(d, x - lado * alt_ * 0.75 - alt_ * 0.18, x - lado * alt_ * 0.75 +
                                           alt_ * 0.18, py + alt_ * 0.3, py + alt_ * 0.85, t, (255, 255, 255), 5)
                elif pose == "pula" and math.sin(fase / FASES * 2 * math.pi * 2) <= 0.05:
                    _nuvem_poeira(d, x - alt_ * 0.12, pe_y + 6, alt_ * 0.04, 170)
                    _nuvem_poeira(d, x + alt_ * 0.12, pe_y + 6, alt_ * 0.04, 170)
                if "bicho" not in TIPOS.get(f.tipo, {}):
                    cy_, r_ = _cabeca(f.tipo)
                    _efeitos_da_cara(d, f, x, py + alt_ * cy_, alt_ * r_, t)
        if ent and ent[1] in onde_fig and ent[2] in onde_fig and 0 < q_ent < 1:   # 3.9: de mão em mão
            def mao_de(nome: str) -> tuple[float, float, float]:
                g = next(f for f in figs if f.nome == nome)
                x_, py_, a_, _tp = onde_fig[nome]
                m = mao_na_folha(g.tipo, g.variante, "segura", fase, 1) or (LARG_C * 0.6, ALT_C * 0.7)
                w_ = a_ * LARG_C / ALT_C
                gx, gy = _pega(ent[0])
                tam_ = a_ * 0.15
                return (x_ - w_ / 2 + m[0] * w_ / LARG_C + (100 - gx) / 200 * tam_,
                        py_ + m[1] * a_ / ALT_C + (100 - gy) / 200 * tam_, tam_)
            (x0_, y0_, t0_), (x1_, y1_, _t1) = mao_de(ent[1]), mao_de(ent[2])
            q = q_ent * q_ent * (3 - 2 * q_ent)
            x_o = x0_ + (x1_ - x0_) * q
            y_o = y0_ + (y1_ - y0_) * q - math.sin(q * math.pi) * 150 * z
            tam_ = max(1, int(t0_))
            _colar_cortado(fr, FC.icone(ent[0], tam_, int(t * 8) % 16), x_o - tam_ / 2, y_o - tam_ / 2)
            if acao:
                _brilhinhos(ImageDraw.Draw(fr, "RGBA"), x_o, y_o, tam_ * 0.7, t, 4, 5)
        if ch.som_de in maos:                                  # 3.8.3: o som sai do que a pessoa segura
            _ondas_de_som(fr, maos[ch.som_de], t)
        if z < 1.15:                                           # o balão e o tempo só no plano aberto
            _por_cima(fr, ch, onde_fig, t, titulo_ate, caixas_b, entrega=not ent)   # 3.7: balão, chuva/neve
        out = fr.convert("RGB")
        if getattr(ch, "lembranca", False):                    # 3.7: a lembrança em sépia
            out = _sepia(out)
        ult_onde.clear()
        ult_onde.update(onde_fig)
        return out

    def camera_do_detalhe(parte: str, nome: str, jeito: str, t_rel: float, dur_d: float) -> tuple[tuple, dict]:
        """3.9.1: para onde a câmera olha (e quanto chega perto) no detalhe: as mãos, os pés, os olhos ou o rosto."""
        k = next((i for i, g in enumerate(figs) if g.nome == nome), 0)
        f = figs[k]
        bicho = "bicho" in TIPOS.get(f.tipo, {})
        x, py0, alt = no_cenario(k, f)
        cab_y, cab_r = _cabeca(f.tipo)
        if bicho and parte in ("maos", "olhos"):
            parte = "rosto"
        forca: dict = {}
        if parte == "pes":                   # os pés correndo no lugar (a poeira e os riscos mostram a corrida;
            pose = jeito if jeito in ("corre", "pula", "anda") else (f.pose if f.pose in ("corre", "pula") else "anda")
            z = 2.6 if bicho else 3.0        # a câmera não leva ninguém para cima de quem está do lado)
            forca[f.nome] = (pose, 0.0, None, pose in ("corre", "anda"))
            cam = _camera_ok(x, Y_CHAO - alt * 0.12, z)
        elif parte == "olhos":
            cam = _camera_ok(x, py0 + alt * (cab_y + cab_r * 0.05), 5.0)
        elif parte == "rosto":
            z = 2.2 if bicho else 3.0
            cy = py0 + alt * cab_y + (H / (2 * z)) * 0.24
            cam = _camera_ok(x - (alt * LARG_C / ALT_C * 0.08 if bicho else 0), cy, z)
        else:                                                   # as mãos
            o = (ent[0] if ent and jeito == "entrega" else "") or ch.mao.get(f.nome, "") or \
                next((x_ for x_ in ch.objetos if x_ in PORTATEIS), "")
            if ent and jeito == "entrega" and any(g.nome == ent[2] for g in figs):
                k2 = next(i for i, g in enumerate(figs) if g.nome == ent[2])
                x2 = no_cenario(k2, figs[k2])[0]
                m = mao_na_folha(f.tipo, f.variante, "segura", 0, 1) or (LARG_C * 0.6, ALT_C * 0.7)
                hy = py0 + m[1] * alt / ALT_C
                z = max(1.6, min(2.4, W * 0.78 / max(160.0, abs(x2 - x) + alt * 0.3)))
                cam = _camera_ok((x + x2) / 2, hy - 40, z)
            else:
                m = mao_na_folha(f.tipo, f.variante, "segura", 0, 1) or (LARG_C * 0.6, ALT_C * 0.7)
                hx = x - alt * LARG_C / ALT_C / 2 + m[0] * alt / ALT_C
                hy = py0 + m[1] * alt / ALT_C
                cam = _camera_ok(hx, hy - alt * 0.05, 2.6)
                if o:
                    forca[f.nome] = ("segura", None, o, False)
        # o "soco" do corte: a câmera chega um pouquinho mais perto e assenta
        soco = 1.0 + 0.08 * (1 - FA.ease_out_cubic(min(1.0, t_rel / 0.18)))
        return _camera_ok(cam[0], cam[1], cam[2] * soco), forca

    for i in range(n):
        t = i / fps
        fase = int(t * 8 * vel) % FASES
        if inserto is not None and inserto[0] <= t < inserto[1]:     # 3.9.1: o mapa do lugar citado
            try:
                out = inserto[2](t - inserto[0])
                cx_i, cy_i = W / 2, H * 0.45
                yield out
                continue
            except Exception:  # noqa: BLE001 — sem o mapa, a cena continua
                inserto = None
        if ch.close:
            alvo = next((f for f in figs if f.nome == ch.close), figs[0] if figs else None)
            if alvo is None:
                out = base.convert("RGB")
                cx_i, cy_i = W / 2, H * 0.45
            else:
                cam, forca = camera_do_detalhe("rosto", alvo.nome, "", 1.0, dur_c)
                out = quadro_aberto(t, fase, cam, forca)
                cx_i, cy_i = W / 2, H * 0.35
        elif det and det_ini <= t < det_fim:                     # 3.9: o corte para o detalhe
            jeito = det[4] if len(det) > 4 else ""
            cam, forca = camera_do_detalhe(det[0], det[1], jeito, t - det_ini, det_fim - det_ini)
            out = quadro_aberto(t, int(t * (13 if det[0] == "pes" else 8) * vel) % FASES, cam, forca)
            cx_i, cy_i = W / 2, H * 0.45
        else:
            out = quadro_aberto(t, fase)
            cx_i, cy_i = centro_iris(ult_onde)
        if abre and t < T_IRIS_ABRE:                             # 3.9: a íris abrindo no lugar novo
            out = _iris(out, cx_i, cy_i, 2300 * FA.ease_in_out_cubic(t / T_IRIS_ABRE))
        if fecha and t > dur_c - T_IRIS_FECHA:                   # ... e fechando antes de mudar de lugar
            q = (t - (dur_c - T_IRIS_FECHA)) / T_IRIS_FECHA
            out = _iris(out, cx_i, cy_i, 2300 * (1 - FA.ease_in_out_cubic(min(1.0, q * 1.08))))
        yield out


def _ondas_de_som(fr: Image.Image, mao: tuple, t: float) -> None:
    """3.8.3: o som saindo do que a pessoa segura: três arcos que abrem e somem, do lado de fora da mão."""
    x, y, lado, tam = mao
    d = ImageDraw.Draw(fr, "RGBA")
    cx = x + lado * tam * 0.3
    for k in range(3):
        q = (t * 1.3 + k / 3) % 1.0
        r = tam * (0.3 + 0.45 * q)                      # pequenas: não chegam em quem está do lado
        a = int(235 * (1 - q) ** 0.8)
        if a < 10:
            continue
        ang0, ang1 = (-40, 40) if lado > 0 else (140, 220)
        d.arc([cx - r, y - r, cx + r, y + r], ang0, ang1, fill=TINTA[:3] + (a,), width=max(5, int(tam * 0.06)))


def _caixa_balao(x: float, topo_cab: float, n: int, lado: int, subir: float = 0.0) -> tuple:
    """3.8.3: a caixa do balão (x0, y0, x1, y1): em cima da cabeça, puxada para o meio da tela, dentro dela."""
    tam = 150 if n <= 2 else 132
    larg = (n * tam + (n - 1) * 26 + 2 * 46) if n else 300
    alto = (tam + 2 * 44) if n else 184
    cx = min(max(x + lado * (larg / 2 - 70), larg / 2 + 24), W - larg / 2 - 24)
    cy = max(alto / 2 + 40, topo_cab - 70 - alto / 2 - subir)
    return (cx - larg / 2, cy - alto / 2, cx + larg / 2, cy + alto / 2)


def _cruza(a: tuple, b: tuple, folga: float = 12) -> bool:
    return not (a[2] + folga <= b[0] or a[0] >= b[2] + folga or a[3] + folga <= b[1] or a[1] >= b[3] + folga)


def _desenhar_balao(fr: Image.Image, cx_: tuple, x: float, topo_cab: float, itens: list, fala: bool, e: float,
                    t: float, lado: int) -> None:
    """3.8.3: o balão de fala (caixa com a pontinha) ou de pensamento (nuvem com as bolinhas) com os desenhos do
    que a pessoa está falando ou pensando, parados, lado a lado. Com `itens` vazio: as bolinhas pulando."""
    d = ImageDraw.Draw(fr, "RGBA")
    x0, y0, x1, y1 = cx_
    mx, my = (x0 + x1) / 2, (y0 + y1) / 2
    s_ = 0.55 + 0.45 * e
    bx0, by0 = mx - (mx - x0) * s_, my - (my - y0) * s_
    bx1, by1 = mx + (x1 - mx) * s_, my + (y1 - my) * s_
    branco = (255, 255, 255, 250)
    if fala:
        pe = min(max(x + lado * 40, bx0 + 60), bx1 - 60)
        ponta = (x + lado * 12, topo_cab - 14)
        d.polygon([(pe - 34, by1 - 8), (pe + 34, by1 - 8), ponta], fill=TINTA)
        d.rounded_rectangle([bx0 - 6, by0 - 6, bx1 + 6, by1 + 6], radius=int(58 * s_), fill=TINTA)
        d.polygon([(pe - 26, by1 - 14), (pe + 26, by1 - 14), (ponta[0], ponta[1] - 9)], fill=branco)
        d.rounded_rectangle([bx0, by0, bx1, by1], radius=int(52 * s_), fill=branco)
    else:
        for k, rr in enumerate((15, 24)):                  # as bolinhas da cabeça até o balão
            px_ = x + (mx - x) * (0.25 + 0.3 * k)
            py_ = topo_cab - 26 + ((by1 + 6) - (topo_cab - 26)) * (0.35 + 0.35 * k)
            d.ellipse([px_ - rr * s_, py_ - rr * s_, px_ + rr * s_, py_ + rr * s_], fill=branco, outline=TINTA, width=5)
        d.ellipse([bx0 - 10, by0 - 6, bx1 + 10, by1 + 6], fill=TINTA)
        d.ellipse([bx0 - 4, by0, bx1 + 4, by1], fill=branco)
    if e < 0.6:
        return
    if not itens:
        for j in range(3):
            pulo = max(0.0, math.sin(t * 7 - j * 0.9)) * 16
            cx = mx + (j - 1) * 66
            d.ellipse([cx - 18, my - 18 - pulo, cx + 18, my + 18 - pulo], fill=TINTA)
        return
    n = len(itens)
    tam = 150 if n <= 2 else 132
    passo = tam + 26
    for j, o in enumerate(itens):
        ox = mx + (j - (n - 1) / 2) * passo
        ic = FC.icone(o, tam, 3)
        fr.alpha_composite(ic, (int(ox - tam / 2), int(my - tam / 2)))


def _por_cima(fr: Image.Image, ch: CenaHistoria, onde: dict, t: float, desde: float = 0.0,
              caixas: dict | None = None, entrega: bool = True) -> None:
    """3.7: o que vai por cima das figuras: o balão de pensamento, o objeto passando de mão em mão e o tempo.
    3.8.3: o balão mostra o que a pessoa fala, explica ou pensa (os desenhos ficam dentro dele, parados); um balão
    não cobre o outro nem o que está na parede, e o símbolo em cima da cabeça não fica por baixo de balão.
    `desde`: o título da história ainda está no alto da tela até esse segundo. `caixas`: onde fica cada balão
    (_caixas_dos_baloes)."""
    import fabrica_anim as FA
    d = ImageDraw.Draw(fr, "RGBA")
    tb = t - desde
    if caixas is None:
        caixas = _caixas_dos_baloes(ch, onde)
    baloes = [b for b in _lista_baloes(ch) if b[0] in onde and b[0] in caixas]
    feitos: list[tuple] = []
    for k, (nome, obs_, fala) in enumerate(baloes):
        e = FA.ease_out_back(min(1.0, max(0.0, (tb - 0.3 - 0.35 * k) / 0.35)))
        if e <= 0.02:
            continue
        x, py, alt, tipo = onde[nome]
        topo_cab = py + alt * _cabeca_y(tipo) - alt * 0.17
        cx_ = caixas[nome]
        feitos.append(cx_[:4])
        _desenhar_balao(fr, cx_[:4], x, topo_cab, obs_, fala, min(1.0, e), t, cx_[4])
    no_balao = {(b[0], o) for b in baloes for o in b[1]}
    for k, (nome, o) in enumerate((getattr(ch, "cabeca", {}) or {}).items()):   # 3.8: em cima da cabeça
        if nome not in onde or o not in FC.DESENHOS or (nome, o) in no_balao or getattr(ch, "sem_balao", False):
            continue                                                               # 3.8.3: já está no balão
        x, py, alt, tipo = onde[nome]
        e = min(1.0, max(0.0, (tb - 0.3 - 0.2 * k) / 0.35))
        if e <= 0:
            continue
        cab = py + alt * _cabeca_y(tipo)
        tam = int(140 * (1 + 0.2 * (1 - e)))
        topo = cab - alt * 0.30 - tam * 0.55 + 3 * math.sin(t * 2.4 + k)   # 3.8.3: perto da cabeça, quase parado
        if any(_cruza((x - tam / 2, topo, x + tam / 2, topo + tam), b, 0) for b in feitos):
            continue
        ic = FC.icone(o, tam, int(t * 8) % 16)
        if e < 1:
            a_ = ic.getchannel("A").point(lambda v, e=e: int(v * e))
            ic.putalpha(a_)
        fr.alpha_composite(ic, (int(x - tam / 2), int(topo)))
    ent = getattr(ch, "entrega", ()) or ()
    if entrega and len(ent) == 3 and ent[1] in onde and ent[2] in onde:   # (3.9: quadros() passa de mão em mão)
        o, de, para = ent
        x0, py0, a0, _t0 = onde[de]
        x1, py1, a1, _t1 = onde[para]
        y0, y1 = py0 + a0 * 0.55, py1 + a1 * 0.55
        q = min(1.0, max(0.0, (t - 0.8) / 1.0))
        q = q * q * (3 - 2 * q)
        x = x0 + (x1 - x0) * q + (60 if x1 > x0 else -60) * (1 - q)
        y = y0 + (y1 - y0) * q - math.sin(q * math.pi) * 160
        ic = FC.icone(o, 150, int(t * 8) % 16)
        fr.alpha_composite(ic, (int(x - 75), int(y - 75)))
    clima = getattr(ch, "clima", "")
    if clima == "chuva":
        fr.alpha_composite(Image.new("RGBA", fr.size, (40, 50, 80, 50)))
        for k in range(140):
            x = (k * 137) % W
            y = ((k * 211) + t * 1700) % (H + 120) - 60
            d.line([(x, y), (x - 14, y + 46)], fill=(210, 225, 255, 170), width=4)
    elif clima == "neve":
        for k in range(110):
            x = ((k * 137) + 40 * math.sin(t * 1.3 + k)) % W
            y = ((k * 173) + t * 160) % (H + 60) - 30
            r = 5 + (k % 4) * 2
            d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 255, 220))


def _sepia(im: Image.Image) -> Image.Image:
    """3.7: a lembrança: sépia e as bordas mais escuras."""
    from PIL import ImageOps
    s = ImageOps.colorize(im.convert("L"), black=(46, 30, 16), white=(252, 236, 206))
    s = Image.blend(im, s, 0.82)
    m = Image.new("L", im.size, 0)
    ImageDraw.Draw(m).ellipse([-W * 0.2, -H * 0.1, W * 1.2, H * 1.1], fill=255)
    m = m.filter(ImageFilter.GaussianBlur(140))
    return Image.composite(s, Image.blend(s, Image.new("RGB", im.size, (30, 20, 10)), 0.5), m)


# ======================================================================
#  3.5: a capa das Histórias (o fundo da thumb, sem o texto: o título entra por cima, no estilo do desenho)
# ======================================================================
EXPR_CAPA = ("surpreso", "assustado", "emocionado", "chorando", "feliz", "bravo", "triste", "pensativo", "dormindo",
             "neutro")
# o que não serve de "objeto da história" na capa (partes do corpo e sinais)
NAO_CAPA = {"olho", "boca", "mao", "nariz", "orelha", "lingua", "dente", "cabelo", "coracao", "lagrima", "suor",
            "sangue", "interrogacao", "exclamacao", "check", "xis", "alerta", "pessoa", "multidao"}


def _cenas_da_historia(r: Any) -> list[tuple[Any, CenaHistoria]]:
    """As cenas com o desenho da história: a de cada cena (depois de produzir) ou lida de novo do roteiro."""
    out = []
    elenco = tipos_do_roteiro(r)
    anterior = None
    for c in getattr(r, "cenas", []) or []:
        ch = getattr(c, "historia", None)
        if ch is None:
            m = re.match(r"\s*(cena|close)\s*:\s*(.+)$", str(getattr(c, "midia", "") or ""), re.I | re.S)
            if not m:
                continue
            ch = interpretar(m.group(2), elenco, close=m.group(1).lower() == "close")
            if anterior is not None and ch.cenario == "fundo":
                ch.cenario, ch.noite = anterior.cenario, anterior.noite or ch.noite
            if ch.cenario == "fundo":
                ch.cenario = lugar_dos_objetos(ch.objetos) or "fundo"
            anterior = ch
        out.append((c, ch))
    return out


def escolhas_da_capa(r: Any) -> dict:
    """O que vai na capa: o lugar (o da cena do PICO), o protagonista (o 1º de PERSONAGENS) com a expressão mais
    forte dele, quem mais aparece com ele e o objeto mais importante (o do PICO ou o que mais aparece)."""
    from collections import Counter
    elenco = tipos_do_roteiro(r)
    cenas = _cenas_da_historia(r)
    if not cenas:
        return {}
    pico = str(getattr(r, "pico", "") or "").strip()
    no_pico = next((ch for c, ch in cenas if str(getattr(c, "num", "")) == pico and not ch.close), None)
    vezes = Counter(f.nome for _c, ch in cenas for f in ch.figuras)
    tipos = {f.nome: (f.tipo, f.variante) for _c, ch in cenas for f in ch.figuras}
    for nome, tipo in elenco.items():
        tipos.setdefault(nome, (tipo, variantes(elenco).get(nome, 0)))
    ordem = [n for n in elenco if n in tipos] + [n for n, _k in vezes.most_common() if n not in elenco]
    if not ordem:
        return {}
    prot = ordem[0]
    seg = next((n for n, _k in vezes.most_common() if n != prot), None) or (ordem[1] if len(ordem) > 1 else None)
    # o lugar: onde o protagonista mais aparece (empate: o da cena do PICO)
    lugares = Counter(ch.cenario for _c, ch in cenas if not ch.close and ch.cenario != "fundo"
                      and any(f.nome == prot for f in ch.figuras)) or \
        Counter(ch.cenario for _c, ch in cenas if not ch.close and ch.cenario != "fundo")
    lugar = "sala"
    if lugares:
        topo = lugares.most_common(1)[0][1]
        empatados = [k for k, v in lugares.items() if v == topo]
        lugar = no_pico.cenario if no_pico is not None and no_pico.cenario in empatados else empatados[0]
    noite = bool(no_pico.noite) if no_pico is not None and no_pico.cenario == lugar else False

    def expr_de(nome: str) -> str:
        if no_pico is not None:
            f = next((f for f in no_pico.figuras if f.nome == nome and f.expr not in ("neutro",)), None)
            if f is not None:
                return f.expr
        exprs = [f.expr for _c, ch in cenas for f in ch.figuras if f.nome == nome]
        exprs = [e for e in exprs if e in EXPR_CAPA]
        return min(exprs, key=EXPR_CAPA.index) if exprs else "surpreso"
    # o objeto: o que o título cita, senão o que mais aparece (2 vezes ou mais), senão o da cena do PICO
    def serve(o: str) -> bool:
        return o in FC.DESENHOS and o not in MOVEIS and o not in NAO_CAPA and o not in elenco.values()
    objs = Counter(o for _c, ch in cenas for o in ch.objetos if serve(o))
    do_titulo = [ic for _p, ic in FC._achar(re.sub(r"(?i)\b(" + "|".join(map(re.escape, apelidos(elenco))) + r")\b",
                                                   " ", _sa(getattr(r, "titulo", "") or "")) if elenco else
                                            getattr(r, "titulo", "") or "", FC._T_ICONES) if serve(ic)]
    obj = (do_titulo[0] if do_titulo else "") or \
        (objs.most_common(1)[0][0] if objs and objs.most_common(1)[0][1] >= 2 else "") or \
        next((o for o in (no_pico.objetos if no_pico is not None else []) if serve(o)), "") or \
        (objs.most_common(1)[0][0] if objs else "")
    return {"lugar": lugar, "noite": noite, "prot": (prot, *tipos[prot], expr_de(prot)),
            "seg": (seg, *tipos[seg], "surpreso" if expr_de(prot) != "surpreso" else "feliz") if seg else None,
            "objeto": obj}


def _cabeca_y(tipo: str) -> float:
    """Onde fica o meio da cabeça na folha do personagem (fração da altura), como no close."""
    t = TIPOS.get(tipo, {})
    return 0.62 if "bicho" in t else (0.42 if t.get("crianca") else 0.30)


def capa_fundo(r: Any, destino: Any = None, tam: tuple[int, int] = (W, H), destaque: tuple = (255, 214, 10)
               ) -> Image.Image | None:
    """3.5: o fundo da capa de uma História: o lugar do PICO, o protagonista ENORME com a cara mais forte, quem mais
    aparece com ele (menor, atrás) e o objeto da história brilhando. O alto fica livre para o título."""
    e = escolhas_da_capa(r)
    if not e:
        return None
    w, h = tam
    bg = cenario(e["lugar"], e["noite"]).resize((w, h), Image.LANCZOS).filter(ImageFilter.GaussianBlur(3))
    fr = bg.convert("RGBA")
    fr.alpha_composite(Image.new("RGBA", (w, h), (20, 10, 40, 40)))
    seg, obj = e.get("seg"), e.get("objeto")
    x_prot = w * (0.36 if (seg or obj) else 0.5)
    # a luz atrás do protagonista (separa do fundo)
    luz = Image.new("L", (w, h), 0)
    ImageDraw.Draw(luz).ellipse([x_prot - w * 0.42, h * 0.40, x_prot + w * 0.42, h * 0.92], fill=150)
    luz = luz.filter(ImageFilter.GaussianBlur(90))
    halo = Image.new("RGBA", (w, h), tuple(destaque[:3]) + (0,))
    halo.putalpha(luz)
    fr.alpha_composite(halo)

    def por(nome: str, tipo: str, var: int, expr: str, cx: float, cabeca: float, alt: int, sombra: bool) -> None:
        bicho = "bicho" in TIPOS.get(tipo, {})
        im = personagem(tipo, var, expr, "parado", 3, "", False, alt)
        px = int(cx - im.width / 2 - (im.width * 0.16 if bicho else 0))
        py = int(cabeca - im.height * _cabeca_y(tipo))
        if sombra:
            som = Image.new("L", im.size, 0)
            som.paste(im.getchannel("A"), (0, 0))
            som = som.filter(ImageFilter.GaussianBlur(20)).point(lambda v: v * 140 // 255)
            fr.paste(Image.new("RGBA", im.size, (0, 0, 0, 255)), (px + 14, py + 18), som)
        fr.alpha_composite(im, (px, py))
    if seg:
        nome2, tipo2, var2, expr2 = seg
        bicho2 = "bicho" in TIPOS.get(tipo2, {})
        por(nome2, tipo2, var2, expr2, w * 0.84, h * 0.76, int(h * (0.50 if bicho2 else 0.62)), True)
    nome1, tipo1, var1, expr1 = e["prot"]
    bicho1 = "bicho" in TIPOS.get(tipo1, {})
    por(nome1, tipo1, var1, expr1, x_prot - (w * 0.02 if bicho1 else 0), h * (0.68 if bicho1 else 0.645),
        int(h * (0.86 if bicho1 else 0.92)), True)         # o bicho também com a cara grande (o corpo sai da tela)
    if obj:
        lado = int(w * 0.32)
        cx, cy = (w * 0.80, h * 0.53) if seg else (w * 0.79, h * 0.60)
        brilho = Image.new("L", (lado * 2, lado * 2), 0)
        ImageDraw.Draw(brilho).ellipse([lado * 0.4, lado * 0.4, lado * 1.6, lado * 1.6], fill=230)
        brilho = brilho.filter(ImageFilter.GaussianBlur(lado * 0.2))
        glow = Image.new("RGBA", brilho.size, (255, 246, 190, 0))
        glow.putalpha(brilho)
        fr.alpha_composite(glow, (int(cx - lado), int(cy - lado)))
        d = ImageDraw.Draw(fr, "RGBA")
        for k in range(10):                                      # os raios de brilho em volta
            a = k * math.pi / 5 + 0.2
            r0, r1 = lado * 0.62, lado * (0.86 if k % 2 else 0.98)
            d.line([(cx + r0 * math.cos(a), cy + r0 * math.sin(a)), (cx + r1 * math.cos(a), cy + r1 * math.sin(a))],
                   fill=(255, 250, 210, 230), width=10)
        ic = FC.icone(obj, lado, 1).rotate(-8, resample=Image.BICUBIC, expand=True)
        fr.alpha_composite(ic, (int(cx - ic.width / 2), int(cy - ic.height / 2)))
    out = fr.convert("RGB")
    if destino is not None:
        out.save(destino, "JPEG", quality=93)
    return out



def com_titulo(quadros_: Iterator[Image.Image], titulo: str, ca: Any, dur: float) -> Iterator[Image.Image]:
    """O título da história no começo (o mesmo letreiro do Minuto, sem os apresentadores embaixo)."""
    import fabrica_letreiro as FLT
    try:
        fonte = str(ca.fonte or "")
        linhas, tam = FLT.quebrar((titulo or "").upper(), fonte, 960 * 0.92, 118, 56, 3)
        t = FLT.letreiro(linhas, fonte, tam, tuple(ca.destaque))
        k = min(1.0, 960 / t.width, 320 / t.height)
        if k < 1:
            t = t.resize((int(t.width * k), int(t.height * k)), Image.LANCZOS)
        pecas = (t, Image.new("RGBA", (1, 1), (0, 0, 0, 0)))
    except Exception:  # noqa: BLE001 — sem título, a cena sai igual
        yield from quadros_
        return
    for i, fr in enumerate(quadros_):
        T = i / ca.fps
        yield FLT.compor_titulo(fr, T, dur, pecas, y_topo=150) if T < dur else fr


# ======================================================================
#  O pedido para a IA (PROMPT_HISTORIA.txt, na pasta da Fábrica)
# ======================================================================
PROMPT_HISTORIA = """Este é o pedido que a Fábrica manda para a IA escrever um roteiro das Histórias animadas.
Pode editar à vontade: a Fábrica usa tudo o que estiver ABAIXO da linha de ====. Os campos entre [ ] são trocados
sozinhos: [TEMA] vira o assunto, [BIBLIOTECA] vira a lista de personagens desenhados, [GUIA_ROTEIRO] e
[GUIA_TITULO] viram os blocos do GUIA_DE_VIRALIZACAO.txt.
=====================================================================

Você é roteirista de "Histórias animadas", vídeos curtos (TikTok, Reels e Shorts) em português do Brasil: histórias
100% em desenho 2D, contadas por UM narrador, com tom emocional. Não há apresentadores nem laboratório.

Escreva um roteiro sobre: [TEMA]

ARCO (com começo, meio e fim, em 45 a 90 segundos)
1. GANCHO (1ª frase, até 12 palavras): o personagem e o desejo ou o problema dele, já no primeiro segundo.
2. OS OBSTÁCULOS crescem (2 a 4 cenas): cada um pior que o anterior.
3. A VIRADA (1 cena): o que muda tudo.
4. O FIM que emociona (alívio, saudade, orgulho ou surpresa) e uma ÚLTIMA FRASE curta que fica na cabeça.
   Antes do fim a Fábrica coloca sozinha o pedido para comentarem a PALAVRA (ou uma pergunta pessoal, como
   "você já viveu algo assim?").

FRASES
- Frases curtas, como quem conta uma história em voz alta. Nada de "Era uma vez" nem de "Você sabia".
- Uma palavra de destaque por fala, entre *asteriscos*.
- História REAL: só fatos que estão na fonte (escreva // FONTE: link no topo) e HISTORIA: real.
- História INVENTADA: escreva HISTORIA: inventada e nunca diga que aconteceu de verdade.
- Nada de violência mostrada, sangue nem tragédia recente; morte e doença só com delicadeza (saudade).

[GUIA_ROTEIRO]
[GUIA_TITULO]

FORMATO (obrigatório)
TITULO: título curto (até 50 caracteres, UMA palavra-chave em MAIÚSCULAS)
MODO: historias
HISTORIA: real ou inventada
PERSONAGENS: Nome = tipo | Nome = tipo     (os tipos da biblioteca abaixo; no máximo 4 personagens)
PICO: o número da cena mais forte (a câmera fica lenta nela)
PALAVRA: a palavra para comentar no fim

Depois, as cenas. Cada cena tem a linha da imagem (começando com ">") e a fala do narrador embaixo:
> cena: o cenário; TODOS os personagens que aparecem, cada um com a expressão e a ação; 1 a 3 objetos
Fala do narrador.

> close: Nome expressão          (close no rosto, câmera lenta: use nos 1 ou 2 momentos mais fortes)
Fala do narrador.

> pausa: 1.5                     (pausa dramática de 1 a 2 segundos depois da fala de antes; use no máximo 1)

Cenários: casa, sala, cozinha, quarto, banheiro, quintal, escritório, sótão, loja, restaurante, biblioteca, rua,
escola, hospital, praça, parque, floresta, rio, montanha, acampamento, praia, fazenda, estação, aeroporto, festa,
quadra, castelo, espaço, fundo do mar, deserto e neve (escreva "noite" para a cena de noite; "chuva" ou "neve"
para o tempo; "lembrança" para a cena de antigamente, em sépia).
Expressões: feliz, triste, surpreso, assustado, chorando, emocionado, bravo, pensativo, dormindo.
Ações: anda, corre, acena, abraça, pula, senta, deita, aponta, abana (o rabo), lê, come, trabalha, dorme, vai
embora, entrega (algo para alguém), pensa em (algo), pergunta, conversa.
Objetos (desenhos prontos): a lista está no fim deste pedido (use de 1 a 3 por cena).

BIBLIOTECA DE PERSONAGENS (sempre os mesmos desenhos)
[BIBLIOTECA]

No fim, uma linha "POST:" e embaixo:
GANCHO: a 1ª frase
EXPLICACAO: a história numa frase (sem contar o fim)
PERGUNTA: uma pergunta pessoal (ex.: "Você já viveu algo assim?")
BUSCA: as palavras que alguém digitaria para achar essa história
TITULOS: 3 títulos separados por " | "

EXEMPLO DO FORMATO (só o começo)
TITULO: O cachorro que ESPERAVA na estação
MODO: historias
HISTORIA: inventada
PERSONAGENS: Caramelo = cachorro | Seu João = avô
PICO: 5
PALAVRA: SAUDADE

> cena: rua; Caramelo abana; Seu João feliz acena; relógio
Todo dia, às cinco da tarde, o Caramelo esperava o *Seu João* na esquina.

> cena: rua de noite; Caramelo triste
Um dia, o Seu João não *voltou*.
"""


def lista_biblioteca() -> str:
    return "\n".join(f"- {k}: {v['rotulo']}" for k, v in TIPOS.items())


def texto_prompt(base: Any) -> str:
    """O pedido das Histórias: o arquivo PROMPT_HISTORIA.txt da pasta (criado com o padrão na 1ª vez)."""
    from pathlib import Path
    arq = Path(base) / "PROMPT_HISTORIA.txt"
    try:
        if not arq.exists():
            arq.write_text(PROMPT_HISTORIA, encoding="utf-8")
        return arq.read_text(encoding="utf-8-sig")
    except OSError:
        return PROMPT_HISTORIA


def previa(destino: Any) -> None:
    """A folha da biblioteca: cada personagem em algumas expressões (para conferir que saem sempre iguais)."""
    tipos = list(TIPOS)
    exprs = ("neutro", "feliz", "triste", "chorando", "surpreso")
    cel_w, cel_h = 200, 300
    fol = Image.new("RGB", (cel_w * len(exprs) + 20, cel_h * len(tipos) + 20), (34, 28, 44))
    for i, tp in enumerate(tipos):
        for j, ex in enumerate(exprs):
            im = personagem(tp, 0, ex, "parado", 3, "", False, cel_h - 20)
            fol.paste(im, (10 + j * cel_w + (cel_w - im.width) // 2, 10 + i * cel_h), im)
    fol.save(destino, quality=90)
