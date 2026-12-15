# -*- coding: utf-8 -*-
"""
==================================================================
 FÁBRICA DARK — o pedido no fim do vídeo (3.3: itens 1, 16, 17 e 30)
==================================================================
Todo vídeo, dos dois canais, termina com um pedido curto e falado, logo depois da revelação:

  palavra    "Se você curtiu, comenta *mãe* aí embaixo!" (o padrão). A palavra vem da própria história (a linha
             "PALAVRA:" do roteiro); sem uma boa, a Fábrica sorteia uma curta e fácil de digitar (jabuticaba,
             pinguim, foguete...), sem repetir as dos últimos 30 vídeos. A palavra aparece grande na tela.
  seguir     "Curtiu? Deixa o like e segue o *Umbra* pra mais fatos assim!", com o botão de seguir e o coração do
             like aparecendo junto com as palavras.
  alternar   um vídeo de cada.
  nao        sem pedido.

Cada canal tem a sua opção: [retencao] pedido_fim (Umbra) e pedido_fim_animados (Minuto Periódico).
Nos fatos quem fala é o narrador, com a caixa de comentário (a palavra sendo digitada) ou o botão e o coração na
tela; nos animados, um dos apresentadores, na lousa de perto: a mão digita a palavra num painel de comentário, ou
aperta o botão de seguir. O pedido dura até 2,5 s e entra antes da última frase (o fecho que leva de volta ao
começo), sem "tchau". Se o roteiro já tem um pedido no fim, a Fábrica não põe outro; pedido no meio do roteiro sai.
==================================================================
"""
from __future__ import annotations

import json
import random
import re
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import fabrica as F

TIPOS = ("palavra", "seguir", "alternar", "nao")
DUR_MAX = 2.5                    # o pedido falado dura até 2,5 s
ACELERA_MAX = 1.55               # se a voz passar de 2,5 s, ela é acelerada (sem mudar o tom) até 55%
GUARDA = 30                      # a palavra sorteada não repete as dos últimos 30 vídeos
ARQ = "pedidos_fim.json"         # em _cache: o pedido de cada vídeo (o mesmo vídeo refeito mantém a palavra)
FALA_COMENTAR = "Se você curtiu, comenta *{palavra}* aí embaixo!"
FALA_SEGUIR = "Curtiu? Deixa o like e segue o *{canal}* pra mais fatos assim!"
FALA_QUEM_GANHA = "E aí, quem *ganha* essa? Comenta aí embaixo!"   # 3.3 (item 45): o pedido do Quem ganha?
PALAVRA_QUEM_GANHA = "QUEM GANHA?"

# palavras curtas, divertidas e fáceis de digitar no celular (sem acento)
SORTEIO = (
    "jabuticaba", "pinguim", "foguete", "abacaxi", "coxinha", "capivara", "pipoca", "brigadeiro", "tucano",
    "girafa", "cometa", "tatu", "pastel", "biscoito", "melancia", "panqueca", "pamonha", "sorvete", "dinossauro",
    "polvo", "cogumelo", "tapioca", "caju", "goiaba", "pitanga", "baleia", "coruja", "flamingo", "lhama", "panda",
    "canguru", "foca", "pudim", "meteoro", "astronauta", "morango", "banana", "abacate", "rapadura", "cuscuz",
    "quindim", "jabuti", "arara", "lontra", "pepino", "batata", "mandioca", "chocolate", "bolacha", "lasanha",
    "pizza", "axolote", "esquilo", "tartaruga", "golfinho", "papagaio", "minhoca", "vagalume", "joaninha",
    "caracol", "amora", "cereja", "pirulito", "chiclete", "gelatina",
)

_STOP = {
    "a", "o", "as", "os", "um", "uma", "uns", "umas", "de", "da", "do", "das", "dos", "em", "no", "na", "nos", "nas",
    "que", "e", "ou", "mas", "por", "para", "pra", "com", "sem", "se", "ao", "aos", "ele", "ela", "eles", "elas",
    "isso", "isto", "aquilo", "esse", "essa", "este", "esta", "seu", "sua", "meu", "minha", "nosso", "nossa", "voce",
    "voces", "quem", "qual", "quando", "como", "onde", "porque", "por", "quanto", "muito", "muita", "pouco", "mais",
    "menos", "tudo", "nada", "todo", "toda", "todos", "todas", "sempre", "nunca", "ainda", "ja", "so", "aqui", "ali",
    "la", "hoje", "agora", "entao", "tambem", "depois", "antes", "ate", "sobre", "entre", "cada", "outro", "outra",
    "mesmo", "mesma", "vez", "vezes", "dia", "coisa", "coisas", "gente", "jeito", "fim", "parte", "tipo", "e se",
    "era", "foi", "ser", "ter", "tem", "tinha", "fica", "ficou", "vai", "vira", "virou", "faz", "fez", "pode",
}
_VERBAL = re.compile(r"(ou|iu|eu|ava|avam|aram|eram|iram|ando|endo|indo|asse|esse|isse|aria|eria|iria|amos|emos|"
                     r"imos|ado|ido|ada|ida|ados|idos|adas|idas|eita|eito|ita|ito|osta|osto)$")


# ---------------------------------------------------------------- o que já está no roteiro
def tem_pedido(texto: str) -> bool:
    """A frase já pede para seguir, curtir, se inscrever ou comentar?"""
    import fabrica_programa as FP
    t = texto or ""
    return bool(FP._PEDE_SEGUIR.search(t) or re.search(r"\b[Cc]oment[ae] [A-ZÁÉÍÓÚÂÊÔÃÕÇ]{3,}\b", t))


def _e_de_comentar(texto: str) -> bool:
    return bool(re.search(r"\bcoment[ae]\b|\bcoment[aá]rios\b", texto or "", re.I))


def _frases(texto: str) -> list[str]:
    return [f for f in re.split(r"(?<=[.!?…])\s+", (texto or "").strip()) if f.strip()]


def tirar_pedidos_do_meio(r: Any) -> int:
    """Tira os pedidos (segue, curte, se inscreve, comenta) que estão antes do fim do roteiro: nenhum pedido no meio
    do vídeo, em nenhum modo. Só sai a frase do pedido (curta); a cena que ficar sem fala sai junto.
    Devolve quantas frases saíram."""
    fim = max(0, len(r.cenas) - 2)                 # as 2 últimas cenas são o fim (a revelação e o fecho)
    tirados, vazias = 0, []
    for c in r.cenas[:fim]:
        frases = _frases(c.texto)
        manter = [f for f in frases if not (tem_pedido(f) and len(f.split()) <= 16)]
        if len(manter) != len(frases):
            tirados += len(frases) - len(manter)
            c.texto = " ".join(manter).strip()
            if not c.texto:
                vazias.append(c)
    if vazias:
        r.cenas = [c for c in r.cenas if c not in vazias]
        for i, c in enumerate(r.cenas, 1):
            c.num = i
    return tirados


def pedido_existente(r: Any) -> int | None:
    """Índice da cena do fim (uma das duas últimas) que já traz um pedido, ou None."""
    for i in range(len(r.cenas) - 1, max(-1, len(r.cenas) - 3), -1):
        if tem_pedido(r.cenas[i].texto):
            return i
    return None


# ---------------------------------------------------------------- guardado por vídeo
def _arq() -> Path:
    return F.P_CACHE / ARQ


def _ler() -> dict:
    try:
        d = json.loads(_arq().read_text(encoding="utf-8")) if _arq().exists() else {}
    except Exception:  # noqa: BLE001
        d = {}
    if not isinstance(d, dict):
        d = {}
    d.setdefault("videos", {})
    d.setdefault("ordem", [])
    return d


def do_video(nome: str) -> dict:
    """O pedido usado no vídeo: {"tipo", "palavra", "canal", "fala"} (vazio se o vídeo ainda não foi feito)."""
    return dict(_ler()["videos"].get(str(nome), {}))


def registrar(nome: str, canal: str, tipo: str, palavra: str = "", fala: str = "") -> None:
    d = _ler()
    nome = str(nome)
    d["videos"][nome] = {"tipo": tipo, "palavra": palavra, "canal": canal, "fala": fala, "t": int(time.time())}
    d["ordem"] = [n for n in d["ordem"] if n != nome] + [nome]
    for velho in d["ordem"][:-200]:                # guarda só os últimos 200
        d["videos"].pop(velho, None)
    d["ordem"] = d["ordem"][-200:]
    try:
        _arq().parent.mkdir(parents=True, exist_ok=True)
        tmp = _arq().with_suffix(".tmp")
        tmp.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
        tmp.replace(_arq())
    except OSError:
        pass


def _norm(w: str) -> str:
    return F.sem_acento(w or "").lower().strip()


def palavras_recentes(n: int = GUARDA, exceto: str = "") -> list[str]:
    """As palavras dos últimos n vídeos (a mais recente primeiro), sem acento e em minúsculas."""
    d = _ler()
    out = []
    for nome in reversed(d["ordem"]):
        if nome == exceto:
            continue
        p = _norm(d["videos"].get(nome, {}).get("palavra", ""))
        if p:
            out.append(p)
        if len(out) >= n:
            break
    return out


def _ultimo_tipo(canal: str, exceto: str = "") -> str:
    d = _ler()
    for nome in reversed(d["ordem"]):
        v = d["videos"].get(nome, {})
        if nome != exceto and v.get("canal") == canal and v.get("tipo") in ("palavra", "seguir"):
            return v["tipo"]
    return ""


# ---------------------------------------------------------------- qual pedido
def tipo_escolhido(r: Any, cfg: Any) -> str:
    """A opção do canal do vídeo: palavra | seguir | alternar | nao."""
    canal = F.canal_do_modo(getattr(r, "modo", ""))
    if canal == "minuto" and not cfg.b("programa", "pedido_seguir", True):
        return "nao"                                 # 3.0: a "tela final" desligada nos Ajustes
    if canal != "minuto" and not cfg.b("retencao", "cta", True):
        return "nao"
    v = re.sub(r"[^a-z ]", "", _norm(F.opcao_canal(cfg, "retencao", "pedido_fim", canal, "palavra"))).strip()
    if v.startswith("segu") or v.startswith("curt"):
        return "seguir"
    if v.startswith("altern"):
        return "alternar"
    if v in ("nao", "nenhum", "desligado", "off", "0", "sem"):
        return "nao"
    return "palavra"


def tipo_do_video(r: Any, cfg: Any) -> str:
    """palavra | seguir | nao ("alternar" vira um dos dois: o contrário do último vídeo do canal)."""
    t = tipo_escolhido(r, cfg)
    if t != "alternar":
        return t
    salvo = do_video(r.nome).get("tipo")
    if salvo in ("palavra", "seguir"):
        return salvo
    return "seguir" if _ultimo_tipo(F.canal_do_modo(r.modo), r.nome) == "palavra" else "palavra"


def palavra_ok(w: str) -> bool:
    """Serve para comentar: uma palavra só, de 2 a 12 letras, sem número e que não é uma palavra vazia ("que")."""
    w = (w or "").strip()
    return bool(re.fullmatch(r"[A-Za-zÀ-ÿ]{2,12}", w)) and _norm(w) not in _STOP


def candidatas_da_historia(r: Any) -> list[str]:
    """Palavras da própria história, da melhor para a pior (em MAIÚSCULAS): a linha PALAVRA:, os nomes do título
    que a narração repete, a palavra-chave do título (se não for verbo) e a do gancho."""
    import fabrica_retencao as FR
    cands: list[str] = []

    def add(w: str) -> None:
        w = (w or "").strip(" *.,!?:;\"'“”()[]")
        if palavra_ok(w) and w.upper() not in cands:
            cands.append(w.upper())
    if (r.palavra or "").strip():
        add(r.palavra.split()[0] if len(r.palavra.split()) == 1 else "")
    titulo = re.sub(r"\s+", " ", r.titulo or "")
    narr = _norm(" ".join((c.texto or "") for c in r.cenas).replace("*", ""))
    for w in re.findall(r"\b[A-ZÁÉÍÓÚÂÊÔÃÕ][a-záéíóúâêôãõç]{2,11}\b", titulo[1:] if titulo else ""):
        if re.search(rf"\b{re.escape(_norm(w))}\b", narr) and not _VERBAL.search(_norm(w)):
            add(w)
    for w in re.findall(r"\b[A-ZÁÉÍÓÚÂÊÔÃÕÇ]{3,12}\b", titulo):
        if w not in FR.SIGLAS_CONHECIDAS and not _VERBAL.search(_norm(w)):
            add(w)
    m = re.match(r"\s*([A-ZÁÉÍÓÚÂÊÔÃÕ][a-záéíóúâêôãõç]{2,11})\b", titulo)
    if m and re.search(rf"\b{re.escape(_norm(m.group(1)))}\b", narr) and not _VERBAL.search(_norm(m.group(1))) \
            and _norm(m.group(1)) not in ("se", "como", "por", "quem", "qual"):
        add(m.group(1))                              # "Mappin faliu..." (o nome é a 1ª palavra)
    if r.cenas:
        for k in re.findall(r"\*([^*]+)\*", r.cenas[0].texto or ""):
            if len(k.split()) == 1 and not _VERBAL.search(_norm(k)):
                add(k)
    return cands


def sortear(nome: str, evitar: list[str]) -> str:
    livres = [w for w in SORTEIO if _norm(w) not in set(evitar)] or list(SORTEIO)
    return random.Random(f"{nome}|{len(evitar)}").choice(livres).upper()


def escolher_palavra(r: Any) -> tuple[str, str]:
    """(PALAVRA, de onde veio). O mesmo vídeo refeito mantém a palavra (a descrição pode já ter sido postada)."""
    salvo = do_video(r.nome)
    if salvo.get("palavra"):
        return salvo["palavra"].upper(), "a mesma da primeira vez"
    usadas = palavras_recentes(GUARDA, exceto=r.nome)
    cabecalho = _norm(r.palavra.split()[0]) if (r.palavra or "").strip() else ""
    for w in candidatas_da_historia(r):
        janela = usadas[:5] if _norm(w) == cabecalho else usadas    # a do roteiro só não repete as 5 últimas
        if _norm(w) not in janela:
            return w, ("a do roteiro (PALAVRA:)" if _norm(w) == cabecalho else "da história")
    return sortear(r.nome, usadas), "sorteada"


def _nome_falado(canal: str, cfg: Any) -> str:
    return F.dados_canal(canal, cfg)["nome"]


def montar_fala(tipo: str, palavra: str, r: Any, cfg: Any, quem: str = "") -> str:
    """A fala do pedido. Nunca a voz lendo "@umbra.fatos": o perfil vira o nome falado do canal."""
    import fabrica_programa as FP
    canal = F.canal_do_modo(r.modo)
    nome = _nome_falado(canal, cfg)
    if tipo == "palavra" and palavra.upper() == PALAVRA_QUEM_GANHA:    # 3.3: "comenta quem ganha"
        t = FALA_QUEM_GANHA
    elif tipo == "palavra":
        modelo = (cfg.s("retencao", "fala_comentar", FALA_COMENTAR) or "").strip()
        if "{palavra}" not in modelo:
            modelo = FALA_COMENTAR                  # sem a palavra o pedido não serve
        t = modelo.replace("{palavra}", palavra.lower())
    elif canal == "minuto":
        modelo = (cfg.s("programa", "fala_seguir", FP.FALA_SEGUIR) or "").strip() or FP.FALA_SEGUIR
        t = FP.preencher(modelo, quem or "P", cfg)
    else:
        modelo = (cfg.s("retencao", "fala_seguir", FALA_SEGUIR) or "").strip() or FALA_SEGUIR
        t = modelo
    t = t.replace("{canal}", nome).replace("{programa}", nome)
    t = re.sub(r"@[\w.]+", nome, t)
    return re.sub(r"\s+", " ", t).strip()


@dataclass
class Resultado:
    cena: Any = None             # a cena do pedido (None: não entrou nenhuma)
    tipo: str = "nao"            # palavra | seguir | nao | proprio (o roteiro já tinha)
    palavra: str = ""
    origem: str = ""             # de onde veio a palavra
    tirados: int = 0             # pedidos que saíram do meio do roteiro
    existente: bool = False      # o roteiro já trazia o pedido no fim


def _palavra_do_texto(texto: str) -> str:
    """'comenta *MÃE* aí embaixo' -> 'MÃE' (o pedido que o roteiro já trazia)."""
    m = re.search(r"\bcoment[ae]\s+(?:a palavra\s+)?[*\"“]?([A-Za-zÀ-ÿ]{2,12})[*\"”]?", texto or "", re.I)
    return m.group(1).upper() if m and palavra_ok(m.group(1)) else ""


def adicionar(r: Any, cfg: Any, registrar_uso: bool = True) -> Resultado:
    """Põe o pedido no fim do vídeo (antes do fecho). Chamado em produzir(), antes da narração."""
    import fabrica_programa as FP
    res = Resultado()
    if not r.cenas or F.achar_narracao_propria(r):     # narração gravada: não dá para pôr fala nova
        return res
    if any(getattr(c, "pedido_fim", "") for c in r.cenas):
        return res
    res.tirados = tirar_pedidos_do_meio(r)
    canal = F.canal_do_modo(r.modo)
    i = pedido_existente(r)
    if i is not None:                                  # o roteiro já pede no fim: nada de pedido duplicado
        c = r.cenas[i]
        if _e_de_comentar(c.texto):
            palavra = _palavra_do_texto(c.texto)
            c.pedido_fim, c.palavra_comentario = ("palavra", palavra) if palavra else ("proprio", "")
        else:
            c.pedido_fim, palavra = "seguir", ""
        res.tipo, res.palavra, res.existente = c.pedido_fim, palavra, True
        if registrar_uso:
            registrar(r.nome, canal, c.pedido_fim, palavra, c.texto)
        return res
    tipo = tipo_do_video(r, cfg)
    if tipo == "nao":
        return res
    palavra, origem = escolher_palavra(r) if tipo == "palavra" else ("", "")
    try:
        import fabrica_formatos as FFMT
        if tipo == "palavra" and FFMT.do_roteiro(r) == "quem_ganha":   # 3.3 (item 45): o duelo pede o palpite
            palavra, origem = PALAVRA_QUEM_GANHA, "o formato Quem ganha?"
    except Exception:  # noqa: BLE001
        pass
    elenco = (F.tem_elenco(r.modo) and getattr(r, "dupla", None) and FP.usa_elenco(r))
    pos = len(r.cenas)
    if len(r.cenas) >= 3 and cfg.b("retencao", "final_em_loop", True):
        pico = int(r.pico) if str(r.pico or "").strip().isdigit() else 0
        if pico != len(r.cenas):
            pos = len(r.cenas) - 1                     # antes do fecho (a última frase leva de volta ao começo)
    if elenco:
        import fabrica_programa as FPR
        dupla = tuple(str(x) for x in tuple(r.dupla)[:3])        # 3.3: a dupla ou o trio
        antes = r.cenas[pos - 1] if pos - 1 >= 0 else r.cenas[-1]
        q = FPR.proximo_do_elenco(dupla, antes.falante)
        fala = montar_fala(tipo, palavra, r, cfg, q)
        midia = "lousa: @seguir" if tipo == "seguir" else f"lousa: @comentar {palavra}"
        c = F.Cena(num=0, midia=midia, texto=fala, falante=q, pedido_seguir=(tipo == "seguir"), pedido_fim=tipo,
                   palavra_comentario=palavra)
    else:
        fala = montar_fala(tipo, palavra, r, cfg)
        c = F.Cena(num=0, midia="", texto=fala, narrador=F.tem_elenco(r.modo), pedido_fim=tipo,
                   palavra_comentario=palavra)
    r.cenas.insert(pos, c)
    for k, cc in enumerate(r.cenas, 1):
        cc.num = k
    res.cena, res.tipo, res.palavra, res.origem = c, tipo, palavra, origem
    if registrar_uso:
        registrar(r.nome, canal, tipo, palavra, fala)
    return res


def acelerar_se_preciso(wav: Path, dur: float) -> float:
    """O pedido falado dura até 2,5 s: se a voz passar disso, acelera (sem mudar o tom; a voz da Microsoft quase
    nunca precisa de mais de 10%).
    Devolve o fator usado (1.0 = não mexeu)."""
    if dur <= DUR_MAX + 0.02:
        return 1.0
    fator = min(ACELERA_MAX, dur / (DUR_MAX - 0.05))
    tmp = wav.with_name(wav.stem + "_rapido.wav")
    F.rodar([F.FFMPEG, "-y", "-loglevel", "error", "-i", wav, "-af", f"atempo={fator:.4f}", "-ar", str(F.TAXA),
             "-ac", "2", "-c:a", "pcm_s16le", tmp])     # o mesmo formato do para_wav
    if not tmp.exists() or tmp.stat().st_size < 1000:
        return 1.0
    tmp.replace(wav)
    return fator


def texto_post(nome: str, cfg: Any) -> str:
    """3.3 (item 17): a descrição repete o pedido com a mesma palavra ("💬 Comenta MÃE aqui embaixo!"), para quem lê
    antes de assistir. Vazio no "seguir" (os modelos já têm o "Segue @perfil") ou se desligado nos Ajustes."""
    if not cfg.b("post", "repetir_pedido", True):
        return ""
    p = do_video(nome)
    if p.get("tipo") == "palavra" and str(p.get("palavra") or "").upper() == PALAVRA_QUEM_GANHA:
        lados = ""
        try:                                         # 3.3: "Comenta quem ganha: Presos ou Cadeia?"
            m = re.search(r"^\s*lados\s*:\s*(.+)$", F.ler_texto(F.P_ROTEIROS / f"{nome}.txt")[:3000], re.I | re.M)
            if m:
                partes = [x.strip() for x in m.group(1).split("|") if x.strip()][:2]
                lados = " ou ".join(partes) if len(partes) == 2 else ""
        except OSError:
            pass
        return f"💬 Comenta quem ganha{': ' + lados if lados else ''}?"
    if p.get("tipo") == "palavra" and p.get("palavra"):
        return f"💬 Comenta {p['palavra'].upper()} aqui embaixo!"
    return ""


def momentos(c: Any) -> dict:
    """Quando cada parte do pedido é falada (segundos do vídeo): {"curti", "like", "segue", "comenta", "palavra"}
    -> (início, fim). Serve para o botão, o coração e a palavra digitada aparecerem junto com as palavras."""
    out: dict[str, tuple[float, float]] = {}
    alvo = _norm(getattr(c, "palavra_comentario", "") or "")
    for a, b, w in getattr(c, "palavras", None) or []:
        n = _norm(F.limpar_palavra(w))
        chave = ""
        if n.startswith("curti"):
            chave = "curti"
        elif n in ("like", "laique", "curtida"):
            chave = "like"
        elif n in ("segue", "siga", "seguir", "segue-nos"):
            chave = "segue"
        elif n.startswith("coment"):
            chave = "comenta"
        elif alvo and n == alvo:
            chave = "palavra"
        if chave and chave not in out:
            out[chave] = (float(a), float(b))
    return out
