#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
==================================================================
  FÁBRICA DARK — fontes dos fatos (v1.8)
  Antes de escrever um roteiro, a Fábrica procura o tema na Wikipédia (em português e em inglês)
  e entrega o texto do artigo para a IA escrever SÓ com o que está ali. Depois, uma segunda
  passada confere se a IA inventou nome, número, data ou acontecimento que não está na fonte.
  Grátis e sem chave.

  Por quê: vídeo com fato inventado leva "isso é fake" nos comentários, faz a pessoa passar o
  vídeo e pode ficar fora do Para Você (o TikTok tira do feed o que não consegue confirmar).
==================================================================
"""
from __future__ import annotations

import json
import re
import time
import urllib.parse
from pathlib import Path
from typing import Any, Callable

import fabrica as F

LINGUAS = ("pt", "en")
MAX_TEXTO = 9000              # letras da fonte mandadas para a IA (cabe folgado em qualquer modelo)
MIN_PALAVRAS = 150            # artigo menor que isso é pouco para um roteiro: junta o artigo em inglês
HORAS_CACHE = 24 * 30
_SECOES_FORA = re.compile(
    r"^(refer[eê]ncias|notas( e refer[eê]ncias)?|liga[cç][oõ]es externas|bibliografia|ver tamb[eé]m|fontes|"
    r"leitura (adicional|complementar)|galeria|references|notes|external links|bibliography|see also|"
    r"further reading|sources|gallery|footnotes|citations)\s*$", re.I)
_VAZIAS = {"o", "a", "os", "as", "um", "uma", "de", "da", "do", "das", "dos", "e", "em", "no", "na", "nos",
           "nas", "que", "por", "para", "pra", "com", "sem", "se", "ao", "the", "of", "and", "in", "on", "dia",
           "vez", "caso", "historia", "misterio", "segredo", "verdade", "fim", "noite", "lugar", "cidade",
           "brasil", "quando", "como", "onde", "quem", "qual", "sobre", "ate", "mais", "foi", "era", "nunca",
           "ninguem", "todo", "toda", "tudo", "esse", "essa", "este", "esta", "isso", "seu", "sua"}


# ---------------------------------------------------------------- utilidades
def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", F.sem_acento(s or "").lower()).strip()


def _fortes(s: str) -> set[str]:
    return {w for w in _norm(s).split() if len(w) >= 3 and w not in _VAZIAS}


def _parecidas(a: str, b: str) -> bool:
    """Mesma palavra ou o mesmo começo comprido (maracana / maracanaco, goiania / goianiense)."""
    if a == b:
        return True
    n = min(len(a), len(b))
    return n >= 5 and a[:max(5, n - 2)] == b[:max(5, n - 2)]


def relevante(tema: str, titulo: str) -> bool:
    """O artigo fala do tema? (pelo menos uma palavra forte do título do artigo aparece no tema)"""
    t, a = _fortes(tema), _fortes(titulo)
    if not t or not a:
        return False
    return any(_parecidas(x, y) for x in a for y in t)


def _arq_cache(chave: str) -> Path:
    return F.P_CACHE / "fontes" / (F.sha(chave) + ".json")


def _lembrar(chave: str, func: Callable[[], Any]) -> Any:
    arq = _arq_cache(chave)
    if arq.exists() and time.time() - arq.stat().st_mtime < HORAS_CACHE * 3600:
        try:
            return json.loads(arq.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            pass
    valor = func()
    try:
        arq.parent.mkdir(parents=True, exist_ok=True)
        arq.write_text(json.dumps(valor, ensure_ascii=False), encoding="utf-8")
    except OSError:
        pass
    return valor


def _api(lingua: str, params: dict) -> Any:
    q = {**params, "format": "json", "formatversion": "2", "utf8": "1"}
    return F.http_json(f"https://{lingua}.wikipedia.org/w/api.php?" + urllib.parse.urlencode(q), timeout=25)


def url_artigo(lingua: str, titulo: str) -> str:
    return f"https://{lingua}.wikipedia.org/wiki/" + urllib.parse.quote(titulo.replace(" ", "_"))


# ---------------------------------------------------------------- busca e texto
def buscar(termo: str, lingua: str = "pt", n: int = 5) -> list[dict]:
    """Artigos da Wikipédia para um termo: [{lingua, titulo, palavras, url}] (vazio se der erro)."""
    termo = re.sub(r"\s+", " ", termo or "").strip()[:200]
    if not termo:
        return []

    def consulta() -> list[dict]:
        d = _api(lingua, {"action": "query", "list": "search", "srsearch": termo, "srlimit": str(n),
                          "srprop": "wordcount"})
        return [{"lingua": lingua, "titulo": x.get("title", ""), "palavras": int(x.get("wordcount") or 0)}
                for x in ((d or {}).get("query") or {}).get("search", []) if x.get("title")]
    try:
        itens = _lembrar(f"busca|{lingua}|{termo.lower()}|{n}", consulta)
    except Exception:  # noqa: BLE001 — sem internet ou Wikipédia fora: segue sem fonte
        return []
    for it in itens:
        it["url"] = url_artigo(it["lingua"], it["titulo"])
    return itens


def limpar_texto(bruto: str, maximo: int = MAX_TEXTO) -> str:
    """Tira as seções de referências/links e corta no fim de uma frase."""
    linhas, fora = [], False
    for li in (bruto or "").replace("\r", "").split("\n"):
        m = re.match(r"^\s*(=+)\s*(.+?)\s*=+\s*$", li)
        if m:
            fora = bool(_SECOES_FORA.match(m.group(2).strip()))
            if not fora:
                linhas.append(f"\n[{m.group(2).strip()}]")
            continue
        if not fora and li.strip():
            linhas.append(li.strip())
    texto = re.sub(r"\n{3,}", "\n\n", "\n".join(linhas)).strip()
    if len(texto) > maximo:
        corte = texto[:maximo]
        fim = max(corte.rfind(". "), corte.rfind(".\n"))
        texto = (corte[:fim + 1] if fim > maximo * 0.6 else corte).rstrip() + "\n[...]"
    return texto


def artigo(lingua: str, titulo: str) -> dict | None:
    """{lingua, titulo, url, texto, palavras} de um artigo (segue redirecionamentos). None se não existir."""
    titulo = (titulo or "").strip()
    if not titulo:
        return None

    def consulta() -> dict | None:
        d = _api(lingua, {"action": "query", "prop": "extracts|info", "explaintext": "1",
                          "exsectionformat": "wiki", "titles": titulo, "redirects": "1", "inprop": "url"})
        pags = ((d or {}).get("query") or {}).get("pages") or []
        if not pags or pags[0].get("missing") or pags[0].get("invalid"):
            return None
        p = pags[0]
        return {"lingua": lingua, "titulo": p.get("title", titulo), "bruto": p.get("extract") or "",
                "url": p.get("fullurl") or url_artigo(lingua, p.get("title", titulo))}
    try:
        a = _lembrar(f"artigo|{lingua}|{titulo.lower()}", consulta)
    except Exception:  # noqa: BLE001
        return None
    if not a or not a.get("bruto"):
        return None
    if re.search(r"\b(pode referir-se a|may refer to|desambigua)", a["bruto"][:400], re.I):
        return None                                     # página de desambiguação: não serve de fonte
    texto = limpar_texto(a["bruto"])
    return {"lingua": a["lingua"], "titulo": a["titulo"], "url": a["url"], "texto": texto,
            "palavras": len(texto.split())}


def achar_artigo(tema: str, dica: str = "") -> dict | None:
    """O artigo que conta o tema (sem baixar o texto): {lingua, titulo, url}. Usa a dica (título exato que a
    IA sugeriu) e, se não der, a busca da Wikipédia com o próprio tema."""
    for ling in LINGUAS:
        if dica.strip():
            for it in buscar(dica, ling, 3):
                if _norm(it["titulo"]) == _norm(dica) or relevante(dica, it["titulo"]):
                    return it
    for ling in LINGUAS:
        for it in buscar(tema, ling, 5):
            if relevante(tema + " " + dica, it["titulo"]) and it["palavras"] >= 80:
                return it
    return None


def material(tema: str, dica: str = "") -> dict | None:
    """Junta a fonte do tema: {"artigos": [...], "texto": "...", "urls": [...]} ou None se nada confiável.

    Pega o melhor artigo em português; se ele for curto, junta o artigo em inglês do mesmo assunto."""
    principal = achar_artigo(tema, dica)
    if principal is None:
        return None
    art = artigo(principal["lingua"], principal["titulo"])
    if art is None:
        return None
    artigos = [art]
    if art["palavras"] < MIN_PALAVRAS * 3:
        outra = "en" if art["lingua"] == "pt" else "pt"
        for it in buscar(art["titulo"] if outra == "pt" else (dica or art["titulo"]), outra, 3) or \
                buscar(tema, outra, 3):
            if relevante(art["titulo"] + " " + tema, it["titulo"]):
                extra = artigo(outra, it["titulo"])
                if extra and extra["palavras"] >= 60:
                    artigos.append(extra)
                break
    if sum(a["palavras"] for a in artigos) < 60:
        return None
    partes, sobra = [], MAX_TEXTO
    for a in artigos:
        pedaco = a["texto"][:sobra]
        sobra -= len(pedaco)
        partes.append(f"### {a['titulo']} (Wikipédia em {'português' if a['lingua'] == 'pt' else 'inglês'})\n{pedaco}")
        if sobra < 800:
            break
    return {"artigos": [{k: a[k] for k in ("lingua", "titulo", "url", "palavras")} for a in artigos],
            "texto": "\n\n".join(partes), "urls": [a["url"] for a in artigos]}


# ---------------------------------------------------------------- pedidos para a IA
def bloco_prompt(mat: dict) -> str:
    """Trecho acrescentado ao pedido do roteiro: a fonte e as regras para não inventar."""
    lista = "\n".join(f"- {a['titulo']} — {a['url']}" for a in mat["artigos"])
    return (
        "\n\n==================== FONTE DOS FATOS ====================\n"
        f"Artigos da Wikipédia sobre o tema:\n{lista}\n\n"
        "REGRAS DA FONTE (obrigatórias):\n"
        "- Use SOMENTE fatos que estão no texto abaixo: nomes, números, datas, lugares, citações e acontecimentos.\n"
        "- Não invente nada e não complete com o que você acha que sabe. Se faltar informação, deixe de fora.\n"
        "- Lendas, boatos e versões não confirmadas só entram se o texto disser que são lendas/boatos, e a narração\n"
        "  deve dizer isso também (\"dizem que\", \"segundo relatos\").\n"
        "- Os termos de busca das imagens (wiki:, foto:, video:, jogo:, mapa:) devem mostrar o que a frase fala.\n"
        + (f"- Na linha // FONTE: escreva {mat['urls'][0]}\n\n" if mat.get("urls") else
           "- A fonte é a base do roteiro (texto do Samuel): não escreva a linha // FONTE.\n\n")
        + f"TEXTO DA FONTE:\n<<<\n{mat['texto']}\n>>>\n"
    )


def _narracao_por_cena(roteiro: str) -> list[str]:
    cenas: list[str] = []
    no_post = False
    for li in F.normalizar_linhas(roteiro).split("\n"):
        s = li.strip()
        if re.match(r"^(post|descri[cç][aã]o)\s*:", s, re.I):
            no_post = True
        if no_post or not s or s.startswith("//") or s.startswith("@"):
            continue
        if s.startswith(">"):
            cenas.append("")
        elif cenas:
            cenas[-1] = (cenas[-1] + " " + s.replace("*", "")).strip()
    return cenas


def prompt_checagem(roteiro: str, mat: dict) -> str:
    cenas = "\n".join(f"{i}. {t}" for i, t in enumerate(_narracao_por_cena(roteiro), 1) if t)
    return (
        "Você é um checador de fatos rigoroso. Compare a NARRAÇÃO de um vídeo com a FONTE.\n"
        "Liste cada afirmação da narração que NÃO aparece na fonte ou que a contradiz: nomes, números, datas,\n"
        "lugares, quantidades, citações e acontecimentos. Arredondamentos honestos (\"quase 200 mil\" para 199.854)\n"
        "e frases de clima sem fato (\"e o pior ainda estava por vir\") estão OK. Uma afirmação apresentada como\n"
        "lenda (\"dizem que\") só está OK se a fonte também falar dessa lenda.\n\n"
        "Responda SOMENTE com JSON válido, sem texto fora dele:\n"
        '{"problemas": [{"cena": 3, "trecho": "trecho exato da narração", "motivo": "não está na fonte"}]}\n'
        'Se estiver tudo certo: {"problemas": []}\n\n'
        f"NARRAÇÃO (por cena):\n{cenas}\n\n"
        f"FONTE:\n<<<\n{mat['texto']}\n>>>\n")


def interpretar_checagem(resposta: str) -> list[dict] | None:
    """Lista de problemas (vazia = tudo certo) ou None se a resposta não veio no formato."""
    txt = (resposta or "").strip()
    m = re.search(r"```(?:json)?\s*\n(.*?)```", txt, re.S)
    if m:
        txt = m.group(1)
    i, j = txt.find("{"), txt.rfind("}")
    if i == -1 or j <= i:
        return None
    try:
        d = json.loads(txt[i:j + 1])
    except json.JSONDecodeError:
        return None
    probs = d.get("problemas") if isinstance(d, dict) else None
    if not isinstance(probs, list):
        return None
    saida = []
    for p in probs:
        if not isinstance(p, dict):
            continue
        trecho = str(p.get("trecho") or "").strip()
        if not trecho:
            continue
        try:
            cena = int(p.get("cena") or 0)
        except (TypeError, ValueError):
            cena = 0
        saida.append({"cena": cena, "trecho": trecho[:200], "motivo": str(p.get("motivo") or "").strip()[:160]})
    return saida


def prompt_correcao(roteiro: str, problemas: list[dict], mat: dict) -> str:
    lista = "\n".join(f"- cena {p['cena']}: \"{p['trecho']}\" ({p['motivo'] or 'não está na fonte'})" for p in problemas)
    return (
        "Corrija o roteiro abaixo. Os trechos listados NÃO estão na fonte (foram inventados ou estão errados).\n"
        "Troque cada um por um fato verdadeiro da FONTE ou corte a frase. Não acrescente nenhum fato novo que\n"
        "não esteja na fonte. Mantenha EXATAMENTE o mesmo formato (TITULO:, linhas //, cenas com \">\", narração\n"
        "embaixo de cada cena, palavras-chave entre *asteriscos* e o POST no fim). Responda só com o roteiro.\n\n"
        f"TRECHOS PARA CORRIGIR:\n{lista}\n\n"
        f"ROTEIRO:\n{roteiro.strip()}\n\n"
        f"FONTE:\n<<<\n{mat['texto']}\n>>>\n")


def notas_checagem(problemas: list[dict] | None, mat: dict | None) -> list[str]:
    """Linhas // que vão para o topo do roteiro (o editor e a nota de retenção leem)."""
    if mat is None:
        return ["// SEM FONTE: a Fábrica não achou este tema na Wikipédia. Confira cada fato antes de postar."]
    notas = [f"// FONTE CONFERIDA: {u}" for u in mat["urls"][:2]]
    if problemas is None:
        notas.append("// checagem: a IA não conseguiu conferir os fatos desta vez — confira antes de postar")
    elif not problemas:
        notas.append("// checagem: tudo o que é narrado está na fonte")
    else:
        notas.append(f"// checagem: {len(problemas)} trecho(s) sem confirmação na fonte — confira antes de postar:")
        notas += [f"//   cena {p['cena']}: \"{p['trecho'][:90]}\"" for p in problemas[:5]]
    return notas
