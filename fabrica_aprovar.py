#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
3.3 (item 38): nada de produção em massa.

1. Semelhança: antes de renderizar, o roteiro novo é comparado com os últimos 30 roteiros do mesmo canal (Umbra =
   fatos; Minuto Periódico = E se e Ciência). A conta junta três medidas, de 0 a 100%:
     - frases repetidas: quantos trechos de 3 palavras do roteiro menor também estão no outro;
     - mesmas palavras: as palavras que importam, pesadas pela raridade entre os roteiros;
     - mesma história: os nomes, lugares e números (Mappin, Praça Ramos, 1999) que os dois contam.
   O que aparece em muitos roteiros do canal (o jeito do canal falar, "Terra" num canal de "E se") não conta.
   Passou do limite ([roteiro] semelhanca_maxima, 60% como padrão): com IA automática, ela reescreve com outra história;
   sem IA, o roteiro fica barrado até você trocar a história (ou aprovar assim mesmo na tela de aprovação).

2. Aprovação: com "Aprovar roteiro antes de renderizar" ([roteiro] aprovar_antes = sim, o padrão), um roteiro
   só vira vídeo depois de aprovado na tela rápida (aprovar, editar ou descartar). Clicar em "Gerar vídeo" no editor,
   com o roteiro aberto, também conta como aprovar. A aprovação vale para aquele texto: se ele mudar, aprova de novo.
   Os roteiros que já viraram vídeo antes da 3.3 continuam valendo como aprovados.

Os dados ficam em aprovacoes.json, na pasta da Fábrica.
"""
from __future__ import annotations

import json
import math
import re
import threading
import time
from collections import Counter
from difflib import SequenceMatcher
from pathlib import Path

import fabrica as F

ARQ = F.BASE / "aprovacoes.json"
ULTIMOS = 30                              # compara com os últimos 30 roteiros do mesmo canal
LIMITE_PADRAO = 60                        # % de semelhança a partir do qual o roteiro é barrado
_TRAVA = threading.RLock()

_PARADAS = set("""
a o as os um uma uns umas de do da dos das d em no na nos nas num numa por pelo pela pelos pelas para pra pro pros
pras com sem que e ou mas se nao sim ja mais menos muito muita muitos muitas pouco pouca ele ela eles elas isso isto
esse essa esses essas este esta estes estas aquele aquela aqueles aquelas aquilo seu sua seus suas meu minha meus
minhas teu tua voce voces gente ao aos como quando onde porque por que entao tambem so ate ainda depois antes sobre
entre foi era eram sao ser sera seria estar esta estava estavam tem tinha tinham ter teve ha havia vai vao ia iam
fica ficou faz fez fazer todo toda todos todas cada outro outra outros outras mesmo mesma aqui ali la agora hoje
nunca sempre quem qual quais quanto quanta quantos quantas dele dela deles delas lhe me te nos vos tudo nada algo
alguem ninguem coisa coisas vez vezes bem mal assim tao tanto tanta qualquer pode podem poderia sabe saber sabia
olha veja ve viu diz disse dizer acontece aconteceu vamos vem foram serem sendo sido estao estou sou somos
pedron elinton neytron narrador minuto periodico umbra
""".split())


# ======================================================================
#  Texto que conta (só a fala)
# ======================================================================
def fala_do_texto(texto: str, nome: str = "roteiro") -> tuple[str, str, str]:
    """(título, fala de todas as cenas, modo) de um roteiro, sem o cabeçalho, as linhas de tela (> e @) e o POST."""
    try:
        r = F.ler_roteiro_texto(texto, nome)
        fala = " ".join(c.texto for c in r.cenas if c.texto)
        return r.titulo or "", fala, F.modo_valido(r.modo or F.modo_do_texto(texto))
    except Exception:  # noqa: BLE001 — roteiro estranho: usa as linhas que não são de tela nem cabeçalho
        linhas = [x.strip() for x in F.normalizar_linhas(texto).split("\n")]
        corpo = [x for x in linhas if x and not x.startswith((">", "@", "#")) and not F.RE_CAB.match(x)]
        tit = next((F.RE_CAB.match(x).group(2) for x in linhas
                    if F.RE_CAB.match(x) and F.sem_acento(F.RE_CAB.match(x).group(1)).lower() == "titulo"), "")
        return tit, " ".join(corpo), F.modo_do_texto(texto)


def palavras(texto: str) -> list[str]:
    """As palavras que importam, em ordem (sem acento, minúsculas, sem as palavras de ligação)."""
    t = F.sem_acento(re.sub(r"\*", "", str(texto or ""))).lower()
    t = re.sub(r"(?<=\d)[.,](?=\d)", "", t)             # 1.200 e 1,2 viram 1200 e 12 (o número fica junto)
    return [w for w in re.findall(r"[a-z0-9]+", t) if (len(w) >= 3 or w.isdigit()) and w not in _PARADAS]


def entidades(texto: str) -> set[str]:
    """Os nomes próprios, siglas e números de 2+ dígitos de um texto (sem acento, minúsculos): o "DNA" da história."""
    t = re.sub(r"\*", "", str(texto or ""))
    t = re.sub(r"(?<=\d)[.,](?=\d)", "", t)
    frases = [re.findall(r"[A-Za-zÀ-ÖØ-öø-ÿ0-9]+", f) for f in re.split(r"(?<=[.!?…:;])\s+|\n+", t)]
    meio = {w for ws in frases for i, w in enumerate(ws) if i and w[:1].isupper()}
    out = set()
    for ws in frases:
        for i, w in enumerate(ws):
            n = F.sem_acento(w).lower()
            if w.isdigit():
                if len(w) >= 2:
                    out.add(n)
            elif w.isupper() and 2 <= len(w) <= 4:                 # sigla (NASA, USP)
                out.add(n)
            elif w[:1].isupper() and not w.isupper() and n not in _PARADAS and len(n) >= 3 and (i or w in meio):
                out.add(n)
    return out


def _trincas(ps: list[str]) -> set[tuple[str, str, str]]:
    return {(ps[i], ps[i + 1], ps[i + 2]) for i in range(len(ps) - 2)}


# ======================================================================
#  Semelhança
# ======================================================================
def canal_do_roteiro(p: Path, texto: str | None = None) -> str:
    try:
        return F.canal_do_modo(F.modo_do_texto(F.ler_texto(p) if texto is None else texto))
    except Exception:  # noqa: BLE001
        return "umbra"


def ultimos_do_canal(canal: str, excluir: Path | None = None, n: int = ULTIMOS) -> list[Path]:
    """Os n roteiros mais recentes do canal (os da pasta roteiros), sem o que está sendo conferido."""
    out = []
    for p in F.todos_roteiros():
        if excluir is not None and p.name == excluir.name:
            continue
        try:
            if canal_do_roteiro(p) == canal:
                out.append((p.stat().st_mtime, p))
        except OSError:
            continue
    out.sort(key=lambda x: -x[0])
    return [p for _, p in out[:n]]


def _vetor(ps: list[str], idf: dict[str, float]) -> dict[str, float]:
    c = Counter(ps)
    return {w: (1 + math.log(k)) * idf.get(w, 1.0) for w, k in c.items()}


def _cos(a: dict[str, float], b: dict[str, float]) -> float:
    if not a or not b:
        return 0.0
    na = math.sqrt(sum(v * v for v in a.values()))
    nb = math.sqrt(sum(v * v for v in b.values()))
    comum = sum(v * b[w] for w, v in a.items() if w in b)
    return comum / (na * nb) if na and nb else 0.0


def comparar(texto: str, outros: list[tuple[str, str]], nome: str = "roteiro") -> list[dict]:
    """Semelhança (0 a 1) do roteiro com cada um dos outros [(nome, texto)], do mais parecido para o menos."""
    tit, fala, _ = fala_do_texto(texto, nome)
    novo = palavras(tit + " " + fala)
    e_novo = entidades(fala)
    docs = []
    for n, t in outros:
        ti, fa, _ = fala_do_texto(t, n)
        docs.append({"nome": n, "titulo": ti or n.replace("_", " "), "ps": palavras(ti + " " + fa),
                     "ents": entidades(fa)})
    if not novo or not docs:
        return []
    k = len(docs)
    df: Counter = Counter()
    for d in docs:
        df.update(set(d["ps"]))
    # o jeito do canal falar (palavra ou trecho que está em quase todo roteiro) não conta
    comuns = {w for w, c in df.items() if k >= 5 and c / k >= 0.6}
    df_tri: Counter = Counter()
    for d in docs:
        df_tri.update(_trincas(d["ps"]))
    tri_comuns = {t for t, c in df_tri.items() if k >= 5 and c / k >= 0.4}
    df_ent: Counter = Counter()
    for d in docs:
        df_ent.update(d["ents"])
    ent_comuns = {e for e, c in df_ent.items() if k >= 5 and c >= 2 and c / k >= 0.2}
    idf_ent = {e: math.log((2 + k) / (1 + c)) + 1 for e, c in df_ent.items()}
    e_novo = e_novo - ent_comuns
    df.update(set(novo))
    idf = {w: math.log((2 + k) / (1 + c)) + 1 for w, c in df.items()}
    v_novo = _vetor([w for w in novo if w not in comuns], idf)
    t_novo = _trincas(novo) - tri_comuns
    out = []
    for d in docs:
        v = _vetor([w for w in d["ps"] if w not in comuns], idf)
        cos = _cos(v_novo, v)
        t = _trincas(d["ps"]) - tri_comuns
        menor = min(len(t_novo), len(t))
        frases = len(t_novo & t) / menor if menor >= 3 else 0.0
        ti = SequenceMatcher(None, " ".join(palavras(tit)), " ".join(palavras(d["titulo"]))).ratio() if tit else 0.0
        # mesma história: pelo menos 2 nomes/lugares/números raros em comum
        e_doc = d["ents"] - ent_comuns
        comuns_e = e_novo & e_doc
        historia = 0.0
        if len(comuns_e) >= 2 and len(e_novo) >= 2 and len(e_doc) >= 2:
            def peso(es: set[str]) -> float:
                return sum(idf_ent.get(e, math.log(2 + k) + 1) for e in es)
            historia = peso(comuns_e) / min(peso(e_novo), peso(e_doc))
        nota = max(cos, frases, (cos + historia) / 2)
        if ti >= 0.85:                                  # mesmo título: pesa um pouco mais
            nota = max(nota, (nota + ti) / 2)
        out.append({"nome": d["nome"], "titulo": d["titulo"], "nota": round(min(1.0, nota), 3),
                    "frases": round(frases, 3), "assunto": round(cos, 3), "historia": round(historia, 3),
                    "titulo_igual": round(ti, 3)})
    out.sort(key=lambda x: -x["nota"])
    return out


def limite(cfg: F.Cfg | None = None) -> int:
    """O limite de semelhança (%). 0 desliga a checagem."""
    cfg = cfg or F.carregar_cfg()
    return max(0, min(100, cfg.i("roteiro", "semelhanca_maxima", LIMITE_PADRAO)))


def checar(p: Path, cfg: F.Cfg | None = None, texto: str | None = None) -> dict:
    """{"pct", "com", "titulo", "limite", "passou", "canal"}: o roteiro comparado com os últimos 30 do canal."""
    cfg = cfg or F.carregar_cfg()
    lim = limite(cfg)
    texto = F.ler_texto(p) if texto is None else texto
    canal = canal_do_roteiro(p, texto)
    res = {"pct": 0, "com": "", "titulo": "", "limite": lim, "passou": True, "canal": canal}
    if not lim:
        return res
    outros = []
    for q in ultimos_do_canal(canal, p):
        try:
            outros.append((q.stem, F.ler_texto(q)))
        except OSError:
            continue
    comp = comparar(texto, outros, p.stem)
    if comp:
        top = comp[0]
        res.update(pct=round(top["nota"] * 100), com=top["nome"], titulo=top["titulo"])
        res["passou"] = res["pct"] < lim
    return res


# ======================================================================
#  Aprovação
# ======================================================================
def _ler() -> dict:
    try:
        d = json.loads(ARQ.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) and isinstance(d.get("roteiros"), dict) else {"roteiros": {}}
    except Exception:  # noqa: BLE001
        return {"roteiros": {}}


def _gravar(d: dict) -> None:
    tmp = ARQ.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(ARQ)


def _impressao(texto: str) -> str:
    return F.sha(F.normalizar_linhas(texto).strip())


def ligada(cfg: F.Cfg | None = None) -> bool:
    cfg = cfg or F.carregar_cfg()
    return cfg.b("roteiro", "aprovar_antes", False)        # 3.4: desligado por padrão


def aprovado(p: Path, texto: str | None = None) -> bool:
    """O roteiro (com este texto) foi aprovado? Os que já viraram vídeo antes da 3.3 contam como aprovados."""
    try:
        texto = F.ler_texto(p) if texto is None else texto
    except OSError:
        return False
    reg = _ler()["roteiros"].get(p.name) or {}
    if reg.get("sha") == _impressao(texto):
        return True
    return not reg and F.arquivo_pronto(p.stem, ".mp4").exists() and F.status_roteiro(p) == "pronto"


def aprovar(p: Path, texto: str | None = None, ciente: bool = False) -> dict:
    """Aprova o roteiro (gravando antes o texto editado, se veio). `ciente` = aprovado mesmo parecido com outro."""
    with _TRAVA:
        if texto is not None:
            novo = F.normalizar_linhas(texto)
            p.write_text(novo if novo.endswith("\n") else novo + "\n", encoding="utf-8")
        atual = F.ler_texto(p)
        d = _ler()
        d["roteiros"][p.name] = {"sha": _impressao(atual), "quando": time.strftime("%Y-%m-%d %H:%M"),
                                 "ciente": bool(ciente)}
        # guarda só os da pasta (os descartados saem)
        nomes = {q.name for q in F.todos_roteiros()}
        d["roteiros"] = {k: v for k, v in d["roteiros"].items() if k in nomes}
        _gravar(d)
        return d["roteiros"][p.name]


def aprovado_ciente(p: Path, texto: str | None = None) -> bool:
    """Aprovado na tela já sabendo que estava parecido com outro (aí a checagem não barra mais)."""
    try:
        texto = F.ler_texto(p) if texto is None else texto
    except OSError:
        return False
    reg = _ler()["roteiros"].get(p.name) or {}
    return bool(reg.get("ciente")) and reg.get("sha") == _impressao(texto)


def descartar(p: Path) -> Path:
    """Descartar não apaga: o roteiro vai para a lixeira (_cache/lixeira) e a ideia volta a ser só ideia."""
    with _TRAVA:
        d = _ler()
        d["roteiros"].pop(p.name, None)
        _gravar(d)
    return F.excluir_roteiro(p)


def esperando(cfg: F.Cfg | None = None) -> list[Path]:
    """Os roteiros que ainda não viraram vídeo (ou mudaram depois) e esperam a aprovação."""
    if not ligada(cfg):
        return []
    out = []
    for p in F.pendentes():
        try:
            if aprovado(p) or F.roteiro_ainda_e_modelo(F.ler_roteiro(p)):
                continue
        except Exception:  # noqa: BLE001
            pass
        out.append(p)
    return out


def info(p: Path, cfg: F.Cfg | None = None) -> dict:
    """O que a tela de aprovação mostra de um roteiro."""
    cfg = cfg or F.carregar_cfg()
    texto = F.ler_texto(p)
    try:
        est = F.estimar_roteiro(texto, cfg)
    except Exception:  # noqa: BLE001
        est = {"segundos": 0, "cenas": 0}
    modo = F.modo_do_texto(texto)
    return {"nome": p.stem, "titulo": F.titulo_rapido(p), "modo": modo, "canal": F.canal_do_modo(modo),
            "texto": texto, "segundos": round(est.get("segundos", 0)), "cenas": est.get("cenas", 0),
            "semelhanca": checar(p, cfg, texto), "ciente": aprovado_ciente(p, texto)}


# ======================================================================
#  Na hora de renderizar
# ======================================================================
def revisar_novo(p: Path, cfg: F.Cfg, tentativas: int = 2) -> dict:
    """Logo depois que a IA escreve um roteiro (antes de você ver): parecido demais = ela reescreve com outra
    história (até 2 vezes). Não barra: o resultado vai para a tela de aprovação (ou para a checagem do render)."""
    res = checar(p, cfg)
    import fabrica_ia as IA
    if res["passou"] or not IA.automatica(cfg):
        return res
    for _ in range(tentativas):
        F.msg(f"   ♻ roteiro parecido ({res['pct']}%) com \"{res['titulo']}\": a IA vai reescrever com outra "
              "história…", "aviso")
        try:
            IA.reescrever_outra_historia(p, res, cfg)
        except Exception as e:  # noqa: BLE001
            F.msg(f"   ♻ não deu para reescrever: {e}", "aviso")
            break
        res = checar(p, cfg)
        if res["passou"]:
            break
    return res


def garantir_original(p: Path, cfg: F.Cfg, avisos: list | None = None, reescrever: bool = True,
                      tentativas: int = 2) -> dict:
    """Barra (ou manda reescrever) um roteiro parecido demais com um dos últimos 30 do canal.
    Devolve o resultado da checagem final. Lança ErroUsuario quando não dá para seguir.
    Com a aprovação ligada, a IA não reescreve aqui (o texto novo não teria sido aprovado): o roteiro fica barrado
    até você reescrever ou aprovar assim mesmo na tela de aprovação."""
    res = checar(p, cfg)
    if res["passou"] or aprovado_ciente(p):
        if not res["passou"] and avisos is not None:
            avisos.append(f"semelhança de {res['pct']}% com \"{res['titulo']}\" (aprovado assim mesmo)")
        return res
    import fabrica_ia as IA
    pode_ia = reescrever and IA.automatica(cfg) and not ligada(cfg)
    for _ in range(tentativas if pode_ia else 0):
        F.msg(f"   ♻ roteiro parecido ({res['pct']}%) com \"{res['titulo']}\": a IA vai reescrever com outra "
              "história…", "aviso")
        IA.reescrever_outra_historia(p, res, cfg)
        res = checar(p, cfg)
        if res["passou"]:
            if avisos is not None:
                avisos.append("a IA reescreveu o roteiro com outra história (estava parecido com outro do canal)")
            return res
    raise F.ErroUsuario(
        f"o roteiro \"{F.titulo_rapido(p)}\" está {res['pct']}% parecido com \"{res['titulo']}\" (o limite é "
        f"{res['limite']}%). Troque a história (outro personagem, outro lugar, outro fato) "
        + ("ou, na tela de aprovação (Roteiros › Revisar), peça à IA outra história ou aprove assim mesmo."
           if ligada(cfg) else "ou suba o limite em Ajustes › Geral › Vídeos › Semelhança máxima."))

