"""
==================================================================
 Fábrica Dark 3.6 — linguagem simples nas explicações
==================================================================
 O Samuel pediu "termos menos técnicos e mais fáceis de entender nas explicações". Duas partes:
   1. REGRAS: um bloco no fim do pedido da IA (palavras do dia a dia; termo técnico só explicado com uma
      comparação; números com comparação e sem unidade técnica).
   2. simplificar_texto(): depois que a IA escreve, as falas que ainda têm termo técnico sem explicação são
      reescritas (só elas, numa chamada só, em JSON) — a estrutura do roteiro (as linhas ">", quem fala, o POST)
      nunca muda. Sem IA configurada, nada muda (o roteiro só ganha o aviso).
 Liga/desliga: [roteiro] linguagem_simples (padrão: sim).
 3.7: mais direto (frases de até 15 palavras, uma ideia por frase, sem rodeio) e as Histórias também ganham regras.
==================================================================
"""
from __future__ import annotations

import json
import re
from typing import Any

import fabrica as F

MARCA = "// revisão: 3.6 — linguagem simples"

# termo técnico -> jeito simples (vai como dica para a IA; a chave também serve para achar o termo)
DIFICEIS: dict[str, str] = {
    "membros inferiores": "as pernas", "membros superiores": "os braços",
    "débito cardíaco": "o tanto de sangue que o coração bombeia", "retorno venoso": "o sangue voltando ao coração",
    "pressão sistólica": "a pressão do sangue", "pressão diastólica": "a pressão do sangue",
    "sistólica": "a pressão do sangue", "diastólica": "a pressão do sangue",
    "milímetros de mercúrio": "(tire a unidade; use uma comparação)", "mmhg": "(tire a unidade; use uma comparação)",
    "fluxo sanguíneo": "o sangue correndo", "circulação sanguínea": "o sangue correndo pelo corpo",
    "vasoconstrição": "os vasos apertando", "vasodilatação": "os vasos se abrindo",
    "hipotensão": "pressão baixa", "hipertensão": "pressão alta", "ortostática": "(ao levantar)",
    "glândulas lacrimais": "as glândulas que fazem a lágrima", "glândula lacrimal": "a glândula que faz a lágrima",
    "córnea": "a frente do olho", "retina": "o fundo do olho", "nervo óptico": "o fio que liga o olho ao cérebro",
    "composto sulfuroso": "um gás de enxofre", "compostos sulfurosos": "gases de enxofre",
    "sulfuroso": "de enxofre", "sulfúrico": "de enxofre", "sulfênico": "de enxofre", "propanotial": "um gás da cebola",
    "sulfóxido": "um gás da cebola", "capsaicina": "a substância que arde na pimenta",
    "terminações nervosas": "os sensores da pele", "receptores": "os sensores", "receptor": "o sensor",
    "impulso nervoso": "o sinal que vai para o cérebro", "impulsos nervosos": "os sinais que vão para o cérebro",
    "neurotransmissor": "o mensageiro do cérebro", "neurotransmissores": "os mensageiros do cérebro",
    "estímulo": "o aviso", "estímulos": "os avisos", "reação química": "uma mistura que vira outra coisa",
    "temperatura corporal": "a temperatura do corpo", "termorregulação": "o corpo controlando o calor",
    "força gravitacional": "a gravidade", "gravitacional": "da gravidade", "aceleração": "o aumento de velocidade",
    "velocidade angular": "a velocidade do giro", "translação": "a volta em torno do Sol",
    "eixo de rotação": "o eixo do giro", "massa corporal": "o peso do corpo", "aminoácido": "pedacinho de proteína",
    "aminoácidos": "pedacinhos de proteína", "hemoglobina": "a parte do sangue que leva o oxigênio",
    "plaquetas": "as pecinhas do sangue que fecham o machucado", "anticorpos": "os defensores do corpo",
    "patógeno": "o micróbio", "patógenos": "os micróbios", "microrganismo": "o micróbio",
    "microrganismos": "os micróbios", "fermentação": "o fermento trabalhando", "decomposição": "o apodrecimento",
    "alcalino": "o contrário de ácido", "solúvel": "que se mistura na água", "viscosidade": "o quanto é grosso",
    "condutividade": "o quanto deixa passar", "voltagem": "a força da eletricidade",
    "corrente elétrica": "a eletricidade passando", "decibéis": "o volume do som",
    "dióxido de carbono": "o gás que a gente solta quando respira", "monóxido de carbono": "um gás venenoso sem cheiro",
    "partículas": "pedacinhos", "oxigenação": "o oxigênio chegando", "contra-move": "equilibra",
    "propriedades": "o jeito que é", "mecanismo": "o jeito que funciona", "substância": "coisa",
    "fenômeno": "o que acontece", "processo fisiológico": "o que o corpo faz", "fisiológico": "do corpo",
    "organismo": "o corpo", "concentração": "o quanto tem", "proporção": "o quanto",
    "tecido muscular": "o músculo", "fibras musculares": "os fios do músculo", "ácido lático": "o cansaço do músculo",
}
# o termo vem explicado logo depois ("..., que são as torneirinhas do olho") — só com "é"/"são" de verdade (com acento):
# "e o débito cardíaco cai" não é explicação
_EXPLICA_DEPOIS = re.compile(r"\b(que é|que são|ou seja|isto é|quer dizer|uma espécie de|um tipo de|como se fosse|"
                             r"parecid[oa]s? com|funciona como|chamad[oa]s?|conhecid[oa]s? como)\b|[:—–(]", re.I)
_UNIDADES = re.compile(r"(?i)\b\d+[.,]?\d*\s*(mmhg|ml|kpa|hz|khz|mhz|nm|µm|mg|kcal|psi|ppm|mol)\b")


def ligado(cfg: Any = None) -> bool:
    try:
        return (cfg or F.carregar_cfg()).b("roteiro", "linguagem_simples", True)
    except Exception:  # noqa: BLE001
        return True


def _termos_base() -> tuple[str, ...]:
    try:
        import fabrica_retencao as FR
        return tuple(FR.TERMOS_TECNICOS)
    except Exception:  # noqa: BLE001
        return ()


def termos_dificeis(fala: str) -> list[str]:
    """Os termos técnicos de uma fala que não vêm explicados logo depois (na mesma fala)."""
    texto = (fala or "").replace("*", "")
    baixa = texto.lower()
    achados: list[tuple[int, str]] = []
    ocupado: list[tuple[int, int]] = []
    for termo in sorted(set(DIFICEIS) | set(_termos_base()), key=len, reverse=True):
        for m in re.finditer(rf"(?<![\wÀ-ú]){re.escape(termo)}", baixa):
            if any(not (m.end() <= a or m.start() >= b) for a, b in ocupado):
                continue
            ocupado.append((m.start(), m.end()))
            janela = " ".join(texto[m.end():m.end() + 140].split()[:12])
            if not _EXPLICA_DEPOIS.search(janela) and not re.match(r"^\s*,\s*(as?|os?|um|uma)\s", janela):
                achados.append((m.start(), termo))
    for m in _UNIDADES.finditer(texto):
        achados.append((m.start(), m.group(0).strip()))
    vistos, out = set(), []
    for _p, t in sorted(achados):
        if t not in vistos:
            vistos.add(t)
            out.append(t)
    return out


REGRAS = """
LINGUAGEM SIMPLES E DIRETA (3.7 — a Fábrica acrescentou; vale mais do que o que estiver escrito acima sobre as palavras)
- Escreva como quem explica, falando, para um amigo de 10 anos: palavras do dia a dia, frases curtas (até 15
  palavras), uma ideia por frase, na ordem em que as coisas acontecem.
- Vá direto ao ponto: nada de introdução, rodeio ou frase vazia ("curiosamente", "vale lembrar", "é importante
  destacar", "de fato"). Cada fala diz uma coisa nova e concreta.
- Troque o termo técnico pela palavra comum: "membros inferiores" = "pernas"; "débito cardíaco" = "o tanto de
  sangue que o coração bombeia"; "composto sulfuroso" = "um gás de enxofre"; "receptores" = "sensores".
- Se o termo técnico for o próprio assunto e não der para tirar, explique na mesma fala com uma comparação do
  cotidiano ("as glândulas lacrimais, as torneirinhas de lágrima do olho").
- Explique o "como" com uma imagem que dá para ver na cabeça ("é como apertar uma esponja molhada"): é ela que a
  cena vai mostrar.
- Números arredondados e comparados com algo conhecido ("quase uma garrafa de água", "do tamanho de três campos de
  futebol"). Nada de unidade técnica (mmHg, mL, kPa, nm...), nem na fala nem na lousa.
- Na lousa e no experimento valem as mesmas palavras simples.
"""

REGRAS_HISTORIAS = """
LINGUAGEM SIMPLES (3.7 — a Fábrica acrescentou; vale mais do que o que estiver escrito acima sobre as palavras)
- Conte como quem conta uma história para uma criança de 10 anos: frases curtas, palavras do dia a dia, uma ação
  por frase, na ordem em que acontece.
- Direto ao ponto: nada de rodeio, palavra difícil ou frase de efeito vazia. Mostre o que os personagens FAZEM e
  SENTEM (é isso que a animação vai mostrar).
"""


def regras(cfg: Any = None, modo: str = "") -> str:
    """O bloco do pedido da IA. 3.7: as Histórias também ganham o delas (frases curtas, uma ação por frase)."""
    if not ligado(cfg):
        return ""
    return REGRAS_HISTORIAS if F.e_historia(modo) else REGRAS


def _falas(linhas: list[str]) -> list[tuple[int, str, str]]:
    """(linha, quem fala + espaço, a fala) de cada fala do roteiro (sem os cabeçalhos, as linhas > e o POST)."""
    import fabrica_elenco as FE
    out = []
    viu_cena = False
    for i, li in enumerate(linhas):
        s = li.strip()
        if not s or s.startswith("//"):
            continue
        if re.match(r"(?i)^[*_]*post[*_]*\s*:", s):
            break
        if s.startswith(">"):
            viu_cena = True
            continue
        if not viu_cena:
            continue
        m = FE.RE_FALA.match(li)
        if m:
            out.append((i, li[:m.start(4)], m.group(4).strip()))
        elif not re.match(r"^[A-ZÇÃÕÁÉÍÓÚÂÊÔ_ ]{2,}\s*:", s):
            out.append((i, re.match(r"^\s*", li).group(0), s))
    return out


def _prompt(itens: list[dict]) -> str:
    dicas = "; ".join(f"\"{k}\" = \"{v}\"" for k, v in list(DIFICEIS.items())[:40] if not v.startswith("("))
    return (
        "Reescreva estas falas de um vídeo curto para ficarem fáceis de entender para qualquer pessoa (como se "
        "explicasse para um amigo de 12 anos).\n"
        "Regras:\n"
        "- troque cada termo técnico por palavras do dia a dia (dicas: " + dicas + ");\n"
        "- se o termo for o assunto e não der para tirar, explique na mesma frase com uma comparação do cotidiano;\n"
        "- tire unidades técnicas (mmHg, mL...): diga o número de um jeito simples ou compare com algo conhecido;\n"
        "- mesmo sentido, mesmos fatos (não invente nada), mesmo tom e mais ou menos o mesmo tamanho (até 25 "
        "palavras);\n"
        "- números escritos como estão; UMA palavra (a mais forte) entre *asteriscos*;\n"
        "- não ponha o nome de quem fala nem aspas em volta da fala.\n"
        "Responda só com JSON, uma entrada para cada fala, no mesmo i: [{\"i\": 0, \"fala\": \"...\"}]\n\n"
        "FALAS:\n" + json.dumps(itens, ensure_ascii=False))


def _boa(nova: str, velha: str) -> bool:
    n_n, n_v = len(nova.split()), len(velha.split())
    return 2 <= n_n <= max(28, int(n_v * 1.6) + 6) and "\n" not in nova and not re.match(r"^\s*\w{1,10}\s*:", nova)


def simplificar_texto(texto: str, cfg: Any = None, usar_ia: bool | None = None,
                      falas_gravadas: bool = False) -> tuple[str, list[str]]:
    """As falas com termo técnico sem explicação são reescritas pela IA (numa chamada só). Devolve (texto, avisos);
    sem mudança, o texto igual e a lista vazia."""
    cfg = cfg or F.carregar_cfg()
    if falas_gravadas or not ligado(cfg) or MARCA in texto:
        return texto, []
    m_modo = re.search(r"(?im)^\s*MODO\s*:\s*(\S+)", texto)
    if F.e_historia(m_modo.group(1) if m_modo else ""):
        return texto, []
    import fabrica_ia as IA
    if usar_ia is None:
        usar_ia = IA.automatica(cfg)
    nl = "\r\n" if "\r\n" in texto else "\n"
    linhas = texto.replace("\r\n", "\n").split("\n")
    alvo = []
    for i, pref, fala in _falas(linhas):
        termos = termos_dificeis(fala)
        if termos:
            alvo.append({"i": len(alvo), "linha": i, "pref": pref, "fala": fala, "termos": termos})
    if not alvo or not usar_ia:
        return texto, []
    try:
        resp = IA.chamar_ia(_prompt([{"i": a["i"], "fala": a["fala"]} for a in alvo[:14]]), cfg, json_saida=True,
                            max_tokens=4096)
        dados = IA._bloco_json(resp)
    except Exception as e:  # noqa: BLE001 — sem a IA, as falas ficam como estão
        F.registrar_falha("linguagem simples (IA)", e)
        return texto, []
    if isinstance(dados, dict):
        dados = dados.get("falas") or dados.get("itens") or []
    if not isinstance(dados, list):
        return texto, []
    import fabrica_direto as FD
    trocadas, termos_t = 0, []
    por_i = {a["i"]: a for a in alvo}
    for d in dados:
        if not isinstance(d, dict):
            continue
        try:
            a = por_i.get(int(d.get("i")))
        except (TypeError, ValueError):
            continue
        nova = re.sub(r"\s+", " ", F.remover_emojis(str(d.get("fala") or ""))).strip().strip("\"“”")
        if a is None or not nova or not _boa(nova, a["fala"]):
            continue
        if len(termos_dificeis(nova)) >= len(a["termos"]):     # não ficou mais simples: fica a de antes
            continue
        if "*" not in nova:
            nova = FD._marcar_chave(nova, a["fala"])
        linhas[a["linha"]] = a["pref"] + nova
        trocadas += 1
        termos_t += [t for t in a["termos"] if t not in termos_t]
    if not trocadas:
        return texto, []
    i_tit = next((i for i, li in enumerate(linhas) if re.match(r"(?i)^\s*titulo\s*:", li)), 0)
    linhas.insert(i_tit + 1, MARCA)
    return nl.join(linhas), [f"linguagem simples: {trocadas} fala(s) reescritas com palavras do dia a dia "
                             f"({', '.join(termos_t[:4])})"]


def simplificar_arquivo(arq: Any, cfg: Any = None, falas_gravadas: bool = False) -> tuple[list[str], str]:
    """Na hora de gerar: o roteiro da IA (de antes da 3.6) ganha as falas simples (e o arquivo é atualizado). Roteiro
    escrito por você (sem "GERADO POR IA") fica como está. Devolve (o que mudou, o texto novo); sem mudança, ([], "")."""
    texto = F.ler_texto(arq)
    if "GERADO POR IA" not in texto:
        return [], ""
    novo, avisos = simplificar_texto(texto, cfg, falas_gravadas=falas_gravadas)
    if not avisos:
        return [], ""
    try:
        arq.write_text(novo, encoding="utf-8")
    except OSError as e:
        avisos.append(f"não consegui atualizar o arquivo do roteiro ({e}); o vídeo sai com as falas simples mesmo assim")
    return avisos, novo
