#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
==================================================================
  FÁBRICA DARK — retenção (v1.8)
  Nota do roteiro antes de produzir: o que faz a pessoa ficar até o fim e o que faz ela passar o vídeo.
  Cada item tem uma dica do que mudar. Também escolhe o "pico" do vídeo, onde entra o pedido de seguir.

  As regras vêm do que as redes medem:
    - YouTube Shorts: "visualizações engajadas" = quem passou dos primeiros segundos (o "viu x passou").
    - TikTok (Recompensas): só conta visualização qualificada = do Para Você, com mais de 5 s, em
      vídeos ORIGINAIS de 1 minuto ou mais.
    - Os dois cortam do feed conteúdo "de molde" (repetitivo) e informação que não dá para confirmar.
==================================================================
"""
from __future__ import annotations

import json
import re
import time
from typing import Any

import fabrica as F

ARQ_ESTRUTURAS = "estruturas_recentes.json"     # em _cache: sequência de tipos de cena dos últimos vídeos
_CURIOSIDADE = re.compile(
    r"(segred|escondid|proibid|esquecid|sumi[ru]|desaparec|estranh|bizarr|misteri|inexplic|ningu[eé]m (sabe|explic)|"
    r"por que|como (ele|ela|eles|isso)|primeir|maior|menor|mais (caro|antigo|perigos|rápid|rapid|alto|fundo)|"
    r"acabou|faliu|morreu|explodiu|caiu|afundou|engoliu|apagou|aconteceu|descobr|ningu[eé]m|nunca|jamais|"
    r"\?|e se )", re.I)
_VIRADA = re.compile(r"\b(s[oó] que|mas|por[eé]m|at[eé] que|o pior|de repente|foi a[ií] que|o detalhe|a verdade|"
                     r"o que ningu[eé]m|só depois|anos depois|at[eé] hoje)\b", re.I)
_CTA_NA_FALA = re.compile(r"(se inscrev|deixa (o|seu) like|deixe (o|seu) like|curte o v[ií]deo|compartilh|"
                          r"me segue|segue o perfil|segue a p[aá]gina|ativa o sininho|olá pessoal|ol[aá], pessoal|"
                          r"neste v[ií]deo|nesse v[ií]deo|hoje eu vou)", re.I)
_TIPOS_FRACOS_GANCHO = {"frase", "escuro"}

# ---------------------------------------------------------------- 3.3: termos, densidade e enchimento (itens 4 e 12)
# termos que um jovem de 12 anos não conhece: precisam de explicação na mesma fala (em até dez palavras)
TERMOS_TECNICOS = (
    "smog", "efeito estufa", "órbita", "orbita", "dna", "rna", "fotossíntese", "átomo", "molécula", "isótopo",
    "radiação", "radioativ", "entropia", "relatividade", "supernova", "nebulosa", "exoplaneta", "magnetosfera",
    "ionosfera", "troposfera", "estratosfera", "placa tectônica", "placas tectônicas", "tectônic", "erosão",
    "sedimento", "metabolismo", "enzima", "hormônio", "neurônio", "sinapse", "dopamina", "serotonina", "cortisol",
    "mitocôndria", "anticorpo", "genoma", "cromossomo", "mutação", "fóton", "comprimento de onda", "refração",
    "difração", "espectro", "infravermelho", "ultravioleta", "ozônio", "combustível fóssil", "combustíveis fósseis",
    "hidrocarboneto", "hiperinflação", "inflação", "recessão", "deflação", "monopólio", "pib", "juros compostos",
    "hipotermia", "hipóxia", "asfixia", "sonar", "velocidade terminal", "força centrífuga", "inércia",
    "pressão atmosférica", "vácuo", "plasma", "fusão nuclear", "fissão nuclear", "fissão", "meia-vida",
    "decaimento", "carbono 14", "carbono-14", "paleontolog", "endemia", "chuva ácida", "el niño", "la niña",
    "epicentro", "hipocentro", "escala richter", "sismógrafo", "magma", "astrofísic", "quântic", "neutrino",
    "matéria escura", "energia escura", "big bang", "horizonte de eventos", "raio de schwarzschild",
    "glicose", "insulina", "colesterol", "bactéria anaeróbica", "anaeróbic", "aeróbic", "osmose", "difusão",
    "catalisador", "oxidação", "corrosão", "ebulição", "condensação", "sublimação", "crediário",
)
_RE_EXPLICA = re.compile(r"(,\s*(um|uma|o que|que [eé]|que s[aã]o|ou seja|isto [eé]|tipo)\b|\bou seja\b|\bisto [eé]\b|"
                         r"\bque [eé]\b|\bque s[aã]o\b|\bque significa|\bchamad[oa]s?\b|\bconhecid[oa]s? como\b|"
                         r"\b[eé] (um|uma|o|a) |\bs[aã]o (os|as|uns|umas) |\buma esp[eé]cie de\b|\bum tipo de\b|"
                         r"\bcomo se fosse\b|\bparecid[oa] com\b|\bfunciona como\b|\bquer dizer\b|[:—–(])",
                         re.I)
SIGLAS_CONHECIDAS = {"EUA", "SP", "RJ", "MG", "BR", "TV", "PC", "OK", "ONU", "NASA", "FIFA", "PIX", "SUS", "CPF",
                     "RG", "GPS", "ET", "UFO", "OVNI", "USB", "WIFI", "CEO", "VIP", "FBI", "CIA", "UTI", "LED", "PS",
                     "GTA", "NBA", "COVID", "AIDS", "HIV", "IBGE", "INSS", "MEC", "STF", "UFC", "PIB"}
FRASES_ENCHIMENTO = ("isso é muito interessante", "isso e muito interessante", "vamos descobrir", "fica até o final",
                     "fique até o final", "fica ate o final", "você não vai acreditar", "voce nao vai acreditar",
                     "olha que interessante", "é muito curioso", "isso é incrível", "sem mais delongas",
                     "vamos lá", "vamos ver", "prepare-se", "se liga nessa", "presta atenção", "neste vídeo",
                     "nesse vídeo", "no vídeo de hoje", "e aí, pessoal", "fica comigo", "assiste até o fim",
                     "isso é muito louco", "é muito interessante", "curiosidade interessante")


def termos_sem_explicacao(r: F.Roteiro) -> list[str]:
    """Os termos técnicos (e as siglas pouco conhecidas) que aparecem pela 1ª vez sem explicação na mesma fala."""
    vistos: set[str] = set()
    faltam: list[str] = []
    for c in r.cenas:
        fala = (c.texto or "").replace("*", "")
        baixa = fala.lower()
        achados: list[tuple[int, str]] = []
        for termo in TERMOS_TECNICOS:
            m = re.search(rf"(?<![\wÀ-ú]){re.escape(termo)}", baixa)
            if m:
                achados.append((m.start(), termo))
        for m in re.finditer(r"(?<![\w])([A-Z]{2,5}\d?)(?![\w])", fala):
            if m.group(1) not in SIGLAS_CONHECIDAS or m.group(1) in ("DNA", "RNA", "PIB"):
                achados.append((m.start(), m.group(1).lower()))
        for pos, termo in sorted(achados):
            chave = termo.rstrip("s")
            if chave in vistos:
                continue
            vistos.add(chave)
            depois = fala[pos:pos + 140]
            palavras = depois.split()
            janela = " ".join(palavras[:12])
            if not _RE_EXPLICA.search(janela[len(termo):] if len(janela) > len(termo) else ""):
                faltam.append(termo)
    return faltam


_RE_FATO = re.compile(r"(\d|\b(mil|milh|bilh|trilh|metade|dobro|triplo|dois|duas|tr[eê]s|quatro|cinco|seis|sete|oito|"
                      r"nove|dez|vinte|cem|cento|primeir|[uú]ltim|maior|menor|porque|por causa|por isso|ent[aã]o|"
                      r"causa|faz com que|resultado|acaba|vira|virou|fica|ficou|derrete|explode|cai|some|morre|"
                      r"graus|quil[oô]metros|metros|anos|s[eé]culo|dias|horas|segundos)\w*)", re.I)


def falas_sem_fato(r: F.Roteiro) -> list[int]:
    """Cenas cuja fala não traz nenhum fato concreto (número, nome, lugar, causa ou consequência)."""
    ruins = []
    for i, c in enumerate(r.cenas):
        fala = (c.texto or "").replace("*", "").strip()
        if not fala or getattr(c, "apresentacao", False) or getattr(c, "pedido_seguir", False):
            continue
        nomes = [w for w in re.findall(r"(?<![.!?]\s)(?<!^)\b([A-ZÁÉÍÓÚÂÊÔÃÕ][a-záéíóúâêôãõç]{2,})", fala)]
        if not (_RE_FATO.search(fala) or nomes):
            ruins.append(i + 1)
    return ruins


def frases_de_enchimento(r: F.Roteiro) -> list[str]:
    narr = " ".join((c.texto or "") for c in r.cenas).lower().replace("*", "")
    return [f for f in FRASES_ENCHIMENTO if f in narr]


def numeros_com_algarismo(r: F.Roteiro) -> list[int]:
    """Cenas com número escrito com algarismos na FALA (a fala vem escrita como se lê; algarismo só na tela)."""
    return [i + 1 for i, c in enumerate(r.cenas) if re.search(r"\d", (c.texto or "").replace("*", ""))]


def _pal(texto: str) -> int:
    return sum(1 for w in F.tokens(texto or "") if F.limpar_palavra(w))


def tipos_cenas(r: F.Roteiro) -> list[str]:
    tipos = []
    for c in r.cenas:
        tipo = F.interpretar_midia(c.midia)[0] if c.midia not in ("", "@titulo") else ""
        tipos.append(tipo or "auto")
    return tipos


def segundos_por_palavra(cfg: F.Cfg) -> float:
    pct = int(re.sub(r"[^\d-]", "", F.norm_pct(cfg.s("narracao", "velocidade", "+0%"))) or 0)
    return 1 / (2.6 * (1 + pct / 100))


def duracoes_estimadas(r: F.Roteiro, cfg: F.Cfg) -> list[float]:
    spp = segundos_por_palavra(cfg)
    pausa = max(0.0, cfg.f("narracao", "pausa_entre_cenas", 0.2))
    return [max(0.8, _pal(c.texto) * spp + pausa) for c in r.cenas]


# ---------------------------------------------------------------- pico (a revelação; o pedido de seguir era aqui até a 2.3)
def cena_pico(r: F.Roteiro) -> int:
    """Índice (0 = primeira cena) da cena do pico: a que o roteiro marcou com PICO:, ou a revelação
    (penúltima), ou a última virada ("só que", "mas") do meio do vídeo. Nunca a 1ª nem a última cena.
    2.3: nunca a abertura do programa (o gancho e a apresentação)."""
    k = _cena_pico(r)
    n = len(r.cenas)
    while 0 <= k < n - 1 and (getattr(r.cenas[k], "apresentacao", False)
                              or getattr(r.cenas[k], "lousa_abertura", False)):
        k += 1
    return k


def _cena_pico(r: F.Roteiro) -> int:
    n = len(r.cenas)
    if n <= 2:
        return max(0, n - 1)
    m = re.search(r"\d+", r.pico or "")
    if m:
        k = int(m.group(0)) - 1
        if 1 <= k <= n - 2:
            return k
        if k == n - 1:                       # a última cena é o fecho do loop: usa a de antes
            return n - 2
    meio = range(max(1, int(n * 0.4)), max(2, n - 1))
    viradas = [i for i in meio if _VIRADA.search(r.cenas[i].texto or "")]
    if viradas:
        return viradas[-1]
    return n - 2


def tempos_cta(r: F.Roteiro, cfg: F.Cfg) -> tuple[float, float] | None:
    """(início, duração) do botão de seguir + coração na tela, ou None se desligado/sem espaço.
    3.0: o pedido saiu do meio do vídeo (o pico) e foi para o fim: na tela final da lousa, quando o vídeo tem uma
    (o botão aparece quando "SEGUE A GENTE!" acaba de ser escrito); senão, nos últimos segundos.
    3.3: junto com o pedido do fim (fabrica_pedido). No "seguir e curtir" o botão e o coração entram com as
    palavras; no "comenta a palavra" não tem botão (a caixa de comentário entra no lugar)."""
    if not cfg.b("retencao", "cta", True) or not r.cenas:
        return None
    for c in r.cenas:
        pf = getattr(c, "pedido_fim", "")
        if pf in ("palavra", "proprio"):
            return None
        if (getattr(c, "pedido_seguir", False) or pf == "seguir") and c.duracao > 0:
            fim_c = c.inicio + c.duracao
            rel = getattr(c, "cta_rel", None)
            if not isinstance(rel, (int, float)):
                if getattr(c, "anim", "") == "lousa" or str(getattr(c, "midia", "")).strip().lower().startswith("lousa"):
                    import fabrica_lousa as FLS
                    rel = FLS.inicio_botao(c, c.duracao)
                else:                                  # 3.3: nos fatos, o botão entra um pouco antes do "like"
                    import fabrica_pedido as FPED
                    mo = FPED.momentos(c)
                    primeiro = min([v[0] for k, v in mo.items() if k in ("like", "segue", "curti")] or
                                   [c.inicio + 0.45])
                    rel = max(0.05, primeiro - c.inicio - 0.3)
            ini = c.inicio + float(rel)
            return ini, max(1.3, min(2.6, fim_c - ini - 0.05))
    if len(r.cenas) < 2:
        return None
    try:                                               # 3.3: pedido desligado no canal do vídeo
        import fabrica_pedido as FPED
        if FPED.tipo_escolhido(r, cfg) == "nao":
            return None
    except Exception:  # noqa: BLE001
        pass
    fim_video = r.cenas[-1].inicio + r.cenas[-1].duracao
    dur = 2.4
    ini = fim_video - dur - 0.3
    if ini < r.cenas[0].inicio + 2.0:
        return None
    return ini, dur


# ---------------------------------------------------------------- estruturas recentes (anti-"molde")
def guardar_estrutura(r: F.Roteiro) -> None:
    arq = F.P_CACHE / ARQ_ESTRUTURAS
    try:
        dados = json.loads(arq.read_text(encoding="utf-8")) if arq.exists() else []
    except Exception:  # noqa: BLE001
        dados = []
    dados = [d for d in dados if d.get("nome") != r.nome][-29:]
    dados.append({"nome": r.nome, "tipos": tipos_cenas(r), "t": int(time.time())})
    try:
        arq.parent.mkdir(parents=True, exist_ok=True)
        arq.write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")
    except OSError:
        pass


def _parecida(a: list[str], b: list[str]) -> float:
    """0 a 1: quanto duas sequências de tipos de cena são iguais (posição por posição, nas primeiras 6)."""
    a, b = a[:6], b[:6]
    if not a or not b:
        return 0.0
    return sum(1 for x, y in zip(a, b) if x == y) / max(len(a), len(b))


def estruturas_parecidas(r: F.Roteiro) -> list[str]:
    arq = F.P_CACHE / ARQ_ESTRUTURAS
    try:
        dados = json.loads(arq.read_text(encoding="utf-8")) if arq.exists() else []
    except Exception:  # noqa: BLE001
        return []
    mine = tipos_cenas(r)
    return [d["nome"] for d in dados[-8:] if d.get("nome") != r.nome and _parecida(mine, d.get("tipos") or []) >= 0.83]


# ---------------------------------------------------------------- nota
def analisar(texto: str, cfg: F.Cfg | None = None, nome: str = "roteiro") -> dict[str, Any]:
    """Nota de 0 a 100 e a lista de itens: [{id, ok, titulo, dica, peso}]."""
    cfg = cfg or F.carregar_cfg()
    try:
        r = F.ler_roteiro_texto(texto, nome)
    except F.ErroUsuario:
        return {"nota": 0, "itens": [], "segundos": 0.0}
    itens: list[dict] = []

    def item(id_: str, ok: bool | None, peso: int, titulo: str, dica: str = "") -> None:
        itens.append({"id": id_, "ok": ok, "peso": peso, "titulo": titulo, "dica": "" if ok else dica})

    tipos = tipos_cenas(r)
    durs = duracoes_estimadas(r, cfg)
    total = sum(durs) + max(0.0, cauda_final(cfg))
    gancho = (r.cenas[0].texto or "").replace("*", "") if r.cenas else ""
    n_g = _pal(gancho)

    import fabrica_direto as FD
    explicando = FD.explicando(cfg, r.modo)          # 3.6: sem gancho, já começa explicando
    # 1. gancho curto e com curiosidade (3.6: no começo explicando, a 1ª fala já explica, sem pergunta)
    if explicando:
        pergunta = "?" in gancho
        item("comeco_explicando", not pergunta and 0 < n_g <= 22, 15,
             "Começa explicando, sem gancho" if not pergunta else "A 1ª fala é uma pergunta (parece gancho)",
             "No começo sem gancho, a 1ª fala já explica um pedaço do assunto, com um fato concreto, sem pergunta "
             "e sem anunciar o tema (Ajustes > Geral > Começo do vídeo).")
    else:
        item("gancho_curto", 0 < n_g <= 12 or None if 12 < n_g <= 16 else 0 < n_g <= 12, 15,
             f"Gancho com {n_g} palavras" + (" (ótimo)" if 0 < n_g <= 12 else ""),
             "Corte a primeira frase para até 12 palavras: no Shorts a pessoa decide nos 2 primeiros segundos "
             "se fica (é o \"viu x passou\" do YouTube Studio).")
    tem_curiosidade = bool(_CURIOSIDADE.search(gancho) or re.search(r"\d", gancho)
                           or any(w[:1].isupper() for w in gancho.split()[1:]))
    item("gancho_curioso", tem_curiosidade, 10,
         "Começo com um fato concreto" if explicando else "Gancho abre uma curiosidade",
         "Comece pelo fato mais estranho, com nome, número ou lugar (\"Em 1999, a loja mais famosa de "
         "São Paulo faliu…\"). Nada de introdução.")
    # 2. primeira imagem forte
    t1 = tipos[0] if tipos else ""
    item("gancho_visual", t1 not in _TIPOS_FRACOS_GANCHO, 15,
         "Primeira cena com imagem forte" if t1 not in _TIPOS_FRACOS_GANCHO else f"Primeira cena é \"{t1}\"",
         "Troque a cena 1 por wiki:, jogo:, video:, foto: ou mapa:. Texto em tela preta no primeiro segundo é o "
         "que mais faz a pessoa passar o vídeo.")
    # 3. ritmo das imagens
    a_cada = cfg.f("imagens", "trocar_imagem_a_cada", 3)
    tomadas = sum(F.tomadas_desejadas(d, cfg) for d in durs) or 1
    media = (total / tomadas) if tomadas else total
    item("ritmo", media <= 3.2, 10, f"Imagem nova a cada ~{media:.1f} s",
         "Mantenha uma troca de imagem a cada 2–3 s (Ajustes > Vídeos > \"Trocar a imagem a cada\" = 2,5) e "
         "cenas de 1 frase só." if a_cada > 3 or a_cada <= 0 else "Divida as cenas longas em duas.")
    # 4. duração certa para as redes
    redes = set(F.redes_ativas())
    tamanho, info = F.tamanho_roteiro(cfg)
    lo, hi = info["meta"]
    if "tiktok" in redes and tamanho == "longo":
        ok_dur = total >= 61
        titulo = f"Duração ~{total:.0f} s" + (" (conta no Recompensas do TikTok)" if ok_dur else "")
        dica = "Para o TikTok contar visualizações qualificadas o vídeo precisa ter 1 minuto ou mais: acrescente 1 ou 2 cenas."
    else:
        ok_dur = lo <= total <= hi
        titulo = f"Duração ~{total:.0f} s (meta {lo}–{hi} s)"
        dica = ("Ajuste o número de cenas para cair na meta do tamanho escolhido em Ajustes."
                + (" Para ganhar no TikTok (Recompensas) use o tamanho Longo: ele só conta vídeos de 1 minuto ou mais."
                   if "tiktok" in redes and total < 61 else ""))
    item("duracao", ok_dur, 15, titulo, dica)
    # 5. final
    ultima = (r.cenas[-1].texto or "") if r.cenas else ""
    loop = cfg.b("retencao", "final_em_loop", True)
    if F.tem_elenco(getattr(r, "modo", "")):       # 3.0: o E se...? (e a Ciência) termina com a resposta
        fim_ruim = bool(_CTA_NA_FALA.search(ultima)) or ultima.strip().endswith("?")
        item("final", not fim_ruim, 10, "Final com a resposta",
             "Termine com a resposta da pergunta do vídeo, numa frase curta (o pedido do fim entra sozinho, antes "
             "dela).")
    else:
        fim_ruim = bool(_CTA_NA_FALA.search(ultima)) or (loop and ultima.strip().endswith("?"))
        item("final", not fim_ruim, 10, "Final " + ("emenda no começo (loop)" if loop else "prende o comentário"),
             ("O fecho deve se encaixar na primeira frase (o vídeo recomeça e a pessoa assiste de novo). "
              "Deixe a pergunta para a descrição.") if loop else "Termine com uma pergunta curta, sem \"segue/curte\".")
    # 6. sem vícios na fala
    narr = " ".join(c.texto for c in r.cenas)
    vicio = _CTA_NA_FALA.search(narr)
    item("vicios", vicio is None, 5, "Sem \"olá pessoal\" / \"se inscreva\" na fala" if vicio is None
         else f"Tem \"{vicio.group(0)}\" na fala",
         "Tire isso da narração: o pedido de seguir entra sozinho, no fim do vídeo.")
    # 7. palavras-chave
    sem_chave = [i + 1 for i, c in enumerate(r.cenas) if c.texto and "*" not in c.texto]
    item("chaves", not sem_chave, 5, "Palavra-chave em todas as cenas" if not sem_chave
         else f"{len(sem_chave)} cena(s) sem *palavra-chave*",
         "Use o botão Revisar: ele marca a palavra mais forte de cada cena (zoom + destaque na tela).")
    # 8. fatos com fonte
    bruto = texto or ""
    conferida = bool(re.search(r"^\s*//\s*FONTE CONFERIDA\s*:", bruto, re.I | re.M))
    com_link = bool(re.search(r"^\s*//\s*FONTE\s*:.*https?://", bruto, re.I | re.M))
    da_ia = bool(re.search(r"^\s*//\s*GERADO POR IA", bruto, re.I | re.M))
    sem_fonte = bool(re.search(r"^\s*//\s*SEM FONTE", bruto, re.I | re.M))
    duvidas = re.search(r"^\s*//\s*checagem:\s*(\d+) trecho", bruto, re.I | re.M)
    ficcao = bool(re.search(r"^\s*HISTORIA\s*:\s*inventada", bruto, re.I | re.M))   # 3.5: história inventada
    if ficcao:
        ok_fonte, tit_fonte = True, "História inventada (ficção): sem fatos para conferir"
    elif sem_fonte or duvidas:
        ok_fonte, tit_fonte = False, ("Sem fonte para os fatos" if sem_fonte
                                      else f"{duvidas.group(1) if duvidas else '?'} trecho(s) sem confirmação na fonte")
    elif conferida:
        ok_fonte, tit_fonte = True, "Fatos conferidos com a Wikipédia"
    elif com_link and not da_ia:
        ok_fonte, tit_fonte = True, "Fatos com fonte"
    elif da_ia:
        ok_fonte, tit_fonte = None, "Fatos da IA sem conferência"
    else:
        ok_fonte, tit_fonte = None, "Sem link de fonte"
    item("fonte", ok_fonte, 10, tit_fonte,
         "Fato inventado leva \"fake\" nos comentários e o TikTok tira do Para Você o que não dá para confirmar. "
         "Gere o roteiro de novo (a Fábrica 1.8 escreve em cima da Wikipédia e confere cada fato) ou corrija "
         "os trechos marcados.")
    # 9. variedade / anti-molde
    seguidas = any(a == b and a not in ("auto", "boneco") for a, b in zip(tipos, tipos[1:]))   # bonecos: é uma conversa
    parecidas = estruturas_parecidas(r)
    item("variedade", not seguidas and len(set(tipos)) >= 3 and not parecidas, 5,
         "Cenas variadas" if not parecidas else "Mesma sequência de cenas de vídeos recentes",
         ("Igual a: " + ", ".join(parecidas[:2]) + ". Conteúdo \"de molde\" perde alcance e não monetiza no YouTube "
          "(política de conteúdo inautêntico). Mude a ordem dos tipos de cena." if parecidas else
          "Não repita o mesmo tipo de cena duas vezes seguidas e use pelo menos 3 tipos diferentes."))
    # 10. legenda fora da área dos botões
    pos = cfg.i("estilo", "posicao_legenda", 60)
    layout = F.layout_video(cfg)
    ok_pos = layout != "tela_cheia" or 40 <= pos <= 74
    item("legenda", ok_pos, 5, f"Legenda a {pos}% da altura" if layout == "tela_cheia" else "Legenda embaixo do cartão",
         "Acima de ~75% a legenda fica atrás da descrição e dos botões do TikTok/Reels: use entre 50% e 72%.")
    # 11. pedido de seguir (3.0: no fim do vídeo)
    try:                                         # 3.3: o pedido no fim (comentar a palavra ou seguir e curtir)
        import fabrica_pedido as FPED
        tipo_p = FPED.tipo_escolhido(r, cfg)
    except Exception:  # noqa: BLE001
        tipo_p = "palavra"
    nomes_p = {"palavra": "comentar a palavra", "seguir": "seguir e curtir", "alternar": "alterna (palavra / seguir)",
               "nao": "desligado"}
    item("cta", tipo_p != "nao", 0, "Pedido no fim: " + nomes_p.get(tipo_p, tipo_p), "Ligue em Ajustes > Retenção.")

    # ---- 3.3: as regras do guia e do Celtic que dá para medir
    import fabrica_programa as FP
    if r.cenas and explicando:                      # 3.6: a recapitulação no fim diz o tema do vídeo
        c_rec = FP.cena_da_recapitulacao(r)
        rec = c_rec is not None and FD.tem_recapitulacao(c_rec.texto or "", r.titulo or "")
        item("recapitulacao", rec, 10, "A última fala recapitula com o tema do vídeo" if rec
             else "Falta a recapitulação com o tema no fim",
             "Termine com \"Então, <a pergunta do título>? <a resposta numa frase>\": quem assistiu sai sabendo do que "
             "era o vídeo (a Fábrica põe a pergunta na frente da última fala se faltar).")
    if r.cenas:
        if not explicando:                         # 3.6: no começo explicando, o tema aparece aos poucos
            fortes = FP.duas_fortes(gancho)
            item("duas_fortes", fortes, 10, "Começa com duas palavras fortes" if fortes else "Começo com palavra fraca",
                 "As duas primeiras palavras faladas levam o assunto e o impacto (\"Smog tóxico...\", \"Terra parada: e "
                 "se ela parasse?\"). Nada de \"Você sabia\", \"Olha\", \"Hoje\", \"Gente\" ou \"Então\".")
            pal_tit = {w for w in FP._simples(r.titulo).split() if len(w) > 3 and w not in FP.PALAVRAS_FRACAS_INICIO}
            comeco = " ".join(FP._simples(c.texto) for c in r.cenas[:2])
            tema_ok = not pal_tit or bool(pal_tit & set(comeco.split()))
            item("tema_comeco", tema_ok, 5, "O tema aparece nos primeiros segundos" if tema_ok
                 else "O tema do título demora a aparecer",
                 "O que o título e a capa prometem tem que aparecer na primeira frase: a pessoa sai se não vê logo.")
        n = len(r.cenas)
        meio = r.cenas[max(1, n // 3):max(2, (2 * n) // 3 + 1)]
        virada = any(_VIRADA.search(c.texto or "") for c in meio)
        item("virada", virada or n < 4, 5, "Tem uma virada no meio" if virada else "Sem virada no meio",
             "Perto da metade, uma surpresa (\"só que...\", \"mas o pior...\", \"até que...\") segura quem ia sair.")
        p_ = cena_pico(r)
        escada = n < 4 or p_ >= int(n * 0.55)
        item("escada", escada, 5, "A revelação mais forte fica perto do fim" if escada
             else "A revelação mais forte vem cedo demais",
             "Consequências em ordem crescente, a maior na penúltima cena (escada de intensidade).")
        ult = (r.cenas[-1].texto or "").replace("*", "").strip()
        fim_seco = _pal(ult) <= 16 and not re.search(r"\b(tchau|é isso|e é isso|at[eé] a pr[oó]xima|at[eé] mais|"
                                                      r"fica at[eé] o final|valeu)\b", ult, re.I)
        item("fim_seco", fim_seco, 5, "Fim curto e seco" if fim_seco else "Fim longo ou com despedida",
             "Feche logo depois da revelação, numa frase curta, sem \"tchau\" nem \"é isso\".")
        termos = termos_sem_explicacao(r)
        item("termos", not termos, 5, "Termos difíceis explicados" if not termos
             else f"{len(termos)} termo(s) sem explicação: " + ", ".join(termos[:4]),
             "Explique cada termo na mesma fala, em até dez palavras, com uma comparação do dia a dia (\"o smog "
             "tóxico, uma névoa de fumaça e poluição que arde o nariz\").")
        sem_fato = falas_sem_fato(r)
        falas_n = sum(1 for c in r.cenas if (c.texto or "").strip())
        denso = len(sem_fato) <= max(1, falas_n // 5)
        item("densidade", denso, 5, "Um fato concreto por fala" if denso
             else f"{len(sem_fato)} fala(s) sem fato concreto (cenas {', '.join(map(str, sem_fato[:5]))})",
             "Cada fala traz um fato novo: número, nome, lugar, causa ou consequência. Densidade é mais fato por "
             "segundo, não palavra difícil.")
        enche = frases_de_enchimento(r)
        item("enchimento", not enche, 5, "Sem frases de enchimento" if not enche
             else "Tem enchimento: " + ", ".join(f"\"{x}\"" for x in enche[:3]),
             "Tire as frases que não dizem nada (\"isso é muito interessante\", \"vamos descobrir\", \"fica até o final\").")
        alg = numeros_com_algarismo(r)
        item("extenso", not alg, 3, "Números por extenso na fala" if not alg
             else f"{len(alg)} fala(s) com número em algarismos",
             "Escreva a fala como se lê (\"dois mil\", \"três vezes\", \"um sexto\"). Algarismo só nas linhas de "
             "tela (> numero:, lousa, mapa e @). A Fábrica converte o que sobrar, mas pode ler diferente do que você quer.")

    soma = sum(i["peso"] for i in itens if i["peso"])
    pontos = sum(i["peso"] * (1.0 if i["ok"] else 0.5 if i["ok"] is None else 0.0) for i in itens if i["peso"])
    nota = int(round(100 * pontos / soma)) if soma else 0
    return {"nota": nota, "itens": itens, "segundos": round(total, 1), "pico": cena_pico(r) + 1 if r.cenas else 0}


def cauda_final(cfg: F.Cfg) -> float:
    """Tempo da última imagem depois da última fala (curto quando o vídeo emenda no começo)."""
    cauda = max(0.0, cfg.f("narracao", "cauda_final", 1.0))
    if cfg.b("retencao", "final_em_loop", True):
        cauda = min(cauda, 0.35)
    return cauda


def resumo(texto: str, cfg: F.Cfg | None = None) -> str:
    """Uma linha para o registro: 'Retenção 82/100 — falta: gancho curto, fonte'."""
    a = analisar(texto, cfg)
    faltam = [i["titulo"] for i in a["itens"] if i["peso"] and not i["ok"]]
    return f"Retenção {a['nota']}/100" + (" — melhorar: " + "; ".join(faltam[:3]) if faltam else " — tudo certo")

