# -*- coding: utf-8 -*-
"""
==================================================================
 FÁBRICA DARK — o pacote de postagem (3.3, item 36)
==================================================================
O que vem antes do play decide o clique. Para cada vídeo, a Fábrica junta num arquivo (textos\\<nome>_pacote.txt):

  - 3 títulos dentro das regras, para o "Testar e comparar" do Studio;
  - 3 capas (thumbs\\<nome>_capa.jpg, _capa2.jpg e _capa3.jpg), no modelo fixo do canal;
  - a legenda em português (.srt), feita dos tempos das palavras (textos\\<nome>_legenda.srt);
  - a primeira frase da descrição, do jeito que as pessoas pesquisam;
  - o texto do comentário fixado (uma pergunta fácil) — só dá para fixar com o vídeo já no ar;
  - a sugestão de um vídeo relacionado do mesmo canal;
  - se o vídeo precisa ou não do aviso de conteúdo feito por IA (e por quê);
  - a lembrança de sempre agendar (o YouTube processa o HD antes de publicar).

O que a API não faz (testar títulos e capas, fixar o comentário, sugerir o relacionado) vira a lista de tarefas que
aparece no lembrete do horário (fabrica_cronograma).
==================================================================
"""
from __future__ import annotations

import json
import re
import time
from pathlib import Path
from typing import Any

import fabrica as F


# ---------------------------------------------------------------- legenda .srt
def _ts_srt(t: float) -> str:
    ms = int(round(max(0.0, t) * 1000))
    return f"{ms // 3600000:02d}:{(ms // 60000) % 60:02d}:{(ms // 1000) % 60:02d},{ms % 1000:03d}"


def blocos_legenda(r: Any, max_palavras: int = 7, max_letras: int = 42) -> list[tuple[float, float, str]]:
    """As palavras faladas (com os tempos da voz) em blocos curtos: quebra na pontuação, numa pausa ou quando a
    linha fica comprida."""
    blocos: list[tuple[float, float, str]] = []
    atual: list[tuple[float, float, str]] = []

    def fecha() -> None:
        if atual:
            txt = " ".join(w for _a, _b, w in atual)
            blocos.append((atual[0][0], atual[-1][1], txt))
            atual.clear()
    for c in r.cenas:
        for a, b, w in getattr(c, "palavras", None) or []:
            w = re.sub(r"[*_]", "", str(w)).strip()
            if not w:
                continue
            if atual and (a - atual[-1][1] > 0.45 or len(atual) >= max_palavras or
                          len(" ".join(x for _a, _b, x in atual)) + len(w) + 1 > max_letras):
                fecha()
            atual.append((float(a), float(b), w))
            if re.search(r"[.!?…]$", w):
                fecha()
        fecha()                                           # cada cena começa um bloco novo
    # sem sobrepor: cada bloco termina antes do próximo começar
    out = []
    for i, (a, b, t) in enumerate(blocos):
        prox = blocos[i + 1][0] if i + 1 < len(blocos) else None
        fim = max(b + 0.15, a + 0.5)
        if prox is not None:
            fim = min(fim, prox - 0.02)
        out.append((a, max(a + 0.2, fim), t))
    return out


def texto_srt(r: Any) -> str:
    linhas = []
    for i, (a, b, t) in enumerate(blocos_legenda(r), 1):
        linhas += [str(i), f"{_ts_srt(a)} --> {_ts_srt(b)}", t, ""]
    return "\n".join(linhas)


# ---------------------------------------------------------------- títulos, comentário, relacionado, IA
def _falas_da_historia(r: Any) -> list[Any]:
    """As cenas da história (sem a apresentação e sem o pedido do fim, que a Fábrica põe sozinha)."""
    return [c for c in r.cenas if not getattr(c, "apresentacao", False) and not getattr(c, "pedido_fim", "")]


def _primeira_frase(texto: str) -> str:
    t = re.sub(r"[*]", "", texto or "").strip()
    return re.split(r"(?<=[.!?…])\s+", t)[0].rstrip(".…!") if t else ""


def titulos_por_ia(r: Any, cfg: Any) -> list[str]:
    """3 títulos pedidos à IA (com o bloco [TITULO] do guia), quando o roteiro não trouxe a linha TITULOS."""
    import fabrica_ia as IA
    narr = " ".join(_primeira_frase(c.texto) for c in _falas_da_historia(r))[:900]
    import fabrica_direto as FD
    if FD.ligado(cfg):                       # 3.4.2: títulos diretos, sem gancho
        regra = FD.REGRA_TITULO_IA
    else:
        regra = "sem #; sem \"Você sabia\"; começando direto pelo tema, com duas palavras fortes; UMA palavra-chave em MAIÚSCULAS"
    pedido = (f"Escreva 3 títulos para um vídeo curto, em português do Brasil.\n\n{IA.trocas_guia_texto('TITULO')}"
              f"Regras: até {IA.TITULO_MAX} caracteres contando os espaços; {regra}; só fatos que estão no vídeo; "
              "três jeitos diferentes de contar a mesma história. Responda só com JSON: [\"...\", \"...\", \"...\"]\n\n"
              f"Título atual: {r.titulo}\nNarração: {narr}")
    dados = IA._bloco_json(IA.chamar_ia(pedido, cfg, json_saida=True, max_tokens=400))
    if isinstance(dados, dict):
        dados = next((v for v in dados.values() if isinstance(v, list)), [])
    return [str(x).strip() for x in dados or [] if str(x).strip()][:3] if isinstance(dados, list) else []


def tres_titulos(r: Any, campos: dict, cfg: Any, avisos: list | None = None) -> list[str]:
    """3 títulos dentro das regras: o do vídeo, os do POST (TITULOS:) ou da IA e, faltando, variações sem IA (a
    parte depois dos dois-pontos, a frase da revelação, o gancho e o padrão "E se" nos animados)."""
    import fabrica_ia as IA
    cands: list[str] = [campos.get("titulo_post") or r.titulo or ""]
    cands += [x.strip() for x in re.split(r"\s*\|\s*", campos.get("titulos") or "") if x.strip()]
    if len(cands) < 3 and IA.automatica(cfg):
        try:
            cands += titulos_por_ia(r, cfg)
        except Exception as e:  # noqa: BLE001
            if avisos is not None:
                avisos.append(f"pacote: a IA não sugeriu os títulos ({e}); fiz variações do título")
    historia = _falas_da_historia(r)
    if F.modo_valido(r.modo) == "hipoteticos" and not any(re.match(r"(?i)\W*e se\b", x) for x in cands):
        for c in historia:                                # o padrão "E se" + quem + a ideia
            m = re.search(r"(?i)\b(e se\b[^?]*\?)", (c.texto or "").replace("*", ""))
            if m:
                cands.append(m.group(1)[:1].upper() + m.group(1)[1:])
                break
    tit = r.titulo or ""
    if ":" in tit and len(tit.split(":", 1)[1].split()) >= 3:
        depois = tit.split(":", 1)[1].strip()
        if not re.search(r"(?i)\b(ela|ele|elas|eles|isso|dela|dele|nela|nele)\b", depois):   # sem o tema, não serve
            cands.append(depois[:1].upper() + depois[1:])
    pico = str(r.pico or "").strip()
    rev = next((c for c in historia if str(c.num) == pico), None)
    for c in ([rev] if rev is not None else []) + historia[-1:] + historia[:1]:     # revelação, fecho, gancho
        f = re.sub(r"(?i)^\W*(resumindo|ou seja|enfim|no fim|e até hoje|e foi assim que)\s*[:,]?\s*", "",
                   _primeira_frase(c.texto))
        if 12 <= len(f) <= 90:
            cands.append(f[:1].upper() + f[1:])
    if campos.get("busca"):
        cands.append(campos["busca"].rstrip(".?") + ("?" if campos["busca"].endswith("?") else ""))
    out: list[str] = []
    vistos: set[str] = set()
    for c in cands:
        t = IA.validar_titulo(c, r, cfg, usar_ia=False if out else None, avisos=avisos)
        k = re.sub(r"[^a-z0-9]", "", F.sem_acento(t).lower())
        parecido = any((k in v or v in k) and min(len(k), len(v)) >= 0.85 * max(len(k), len(v)) for v in vistos)
        if t and len(t) >= 10 and k not in vistos and not parecido:
            vistos.add(k)
            out.append(t)
        if len(out) >= 3:
            break
    return out


def comentario_fixado(campos: dict, nome: str) -> str:
    """O comentário fixado: uma pergunta fácil (e, no pedido de palavra, a lembrança da palavra)."""
    import fabrica_pedido as FPED
    perg = (campos.get("pergunta") or "E você, já conhecia essa história?").strip()
    p = FPED.do_video(nome)
    if p.get("tipo") == "palavra" and p.get("palavra"):
        return f"{perg} (E quem assistiu até o fim já sabe: comenta {p['palavra'].upper()}!)"
    return perg


def relacionado(r: Any) -> str:
    """Um vídeo antigo do mesmo canal para sugerir: o que mais divide assunto com este (hashtags e título)."""
    import fabrica_ia as IA
    import fabrica_thumb as TH
    canal = F.canal_do_modo(r.modo)
    meu = {t for t in re.findall(r"[a-z0-9]+", F.sem_acento(r.titulo or "").lower()) if len(t) >= 4}
    usadas = {x.get("nome"): set(x.get("tags") or []) for x in IA._usadas()}
    minhas = usadas.get(r.nome, set())
    melhor, nota_m = "", 0.0
    for v in F.videos_prontos():
        if v.stem == r.nome or F.canal_do_modo(F.modo_do_arquivo(v)) != canal:
            continue
        tit = TH.meta_do_video(v.stem).get("titulo") or v.stem.replace("_", " ")
        pal = {t for t in re.findall(r"[a-z0-9]+", F.sem_acento(tit).lower()) if len(t) >= 4}
        nota = 2.0 * len(minhas & usadas.get(v.stem, set()) - {"shorts", "foryou"}) + len(meu & pal)
        nota += 0.1                                         # qualquer vídeo do canal serve, se nada combinar
        if nota > nota_m:
            melhor, nota_m = f"{tit} ({v.stem})", nota
    return melhor


def aviso_ia(r: Any, ctx: Any) -> tuple[bool, str]:
    """Marcar "conteúdo alterado ou sintético"? Desenho animado: não. Fotos e vídeos reais sem alteração: não.
    Imagem realista gerada por IA: sim."""
    creditos = " ".join(getattr(ctx, "creditos", []) or [])
    if getattr(ctx, "ilustracoes_ia", 0) or "gerada por IA" in creditos:
        return True, "tem imagem realista gerada por IA (marque \"conteúdo alterado ou sintético\")"
    if any(getattr(c, "anim", "") in F.ANIM_ELENCO for c in r.cenas):
        return False, "é desenho animado (personagens e cenas desenhados pela Fábrica)"
    return False, "só fotos e vídeos reais, sem alteração, e animações de texto e mapa"


def _capas(nome: str) -> list[str]:
    out = []
    for suf in ("_capa.jpg", "_capa2.jpg", "_capa3.jpg"):
        if F.arquivo_pronto(nome, suf).exists():
            out.append(f"{nome}{suf}")
    return out


def tarefas(nome: str) -> list[str]:
    """O que a API não faz: vai no lembrete do horário (Cronograma)."""
    dados = ler(nome)
    if not dados:
        return []
    out = []
    if len(dados.get("titulos", [])) > 1 or len(dados.get("capas", [])) > 1:
        out.append("testar os títulos e as capas em \"Testar e comparar\" (YouTube Studio)")
    if dados.get("comentario"):
        out.append(f"fixar o comentário (com o vídeo já no ar): {dados['comentario']}")
    if dados.get("relacionado"):
        out.append(f"sugerir o vídeo relacionado: {dados['relacionado']}")
    if dados.get("ia"):
        out.append("marcar \"conteúdo alterado ou sintético\" (tem imagem de IA)")
    return out


def _arq_dados(nome: str) -> Path:
    return F.P_CACHE / "pacotes" / f"{F.slug(nome)}.json"


def ler(nome: str) -> dict:
    try:
        return json.loads(_arq_dados(nome).read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return {}


# ---------------------------------------------------------------- o arquivo
def escrever(r: Any, cfg: Any, ctx: Any, campos: dict, modo: str | None = None) -> Path | None:
    """Grava textos\\<nome>_pacote.txt e textos\\<nome>_legenda.srt. Devolve o caminho do pacote."""
    if not cfg.b("post", "pacote", True):
        return None
    modo = modo or r.modo
    avisos = getattr(ctx, "avisos", None)
    canal = F.dados_canal(F.canal_do_modo(r.modo), cfg)
    titulos = tres_titulos(r, campos, cfg, avisos)
    srt = F.destino_pronto(r.nome, "_legenda.srt", modo=modo)
    srt.write_text(texto_srt(r), encoding="utf-8-sig")
    comentario = comentario_fixado(campos, r.nome)
    rel = relacionado(r)
    ia, motivo_ia = aviso_ia(r, ctx)
    capas = _capas(r.nome)
    busca = campos.get("busca") or ""
    dados = {"titulos": titulos, "capas": capas, "srt": srt.name, "busca": busca, "comentario": comentario,
             "relacionado": rel, "ia": ia, "motivo_ia": motivo_ia, "canal": canal["rotulo"],
             "feito": time.strftime("%Y-%m-%d %H:%M")}
    try:
        _arq_dados(r.nome).parent.mkdir(parents=True, exist_ok=True)
        _arq_dados(r.nome).write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")
    except OSError:
        pass
    L = [f"PACOTE DE POSTAGEM — {r.titulo}", f"(canal {canal['rotulo']} · {time.strftime('%d/%m/%Y %H:%M')})", ""]
    L += ["TÍTULOS PARA TESTAR (YouTube Studio > Testar e comparar)"] + [f"  {i}. {t}  ({len(t)} letras)"
                                                                       for i, t in enumerate(titulos, 1)] + [""]
    L += ["CAPAS PARA TESTAR (pasta thumbs)"] + [f"  {i}. {c}" for i, c in enumerate(capas, 1)] + [""]
    L += ["LEGENDA EM PORTUGUÊS (envie no YouTube em Legendas > Enviar arquivo)", f"  {srt.name}", ""]
    if busca:
        L += ["1ª FRASE DA DESCRIÇÃO (as palavras de quem pesquisa)", f"  {busca}", ""]
    L += ["COMENTÁRIO PARA FIXAR (só dá para fixar com o vídeo já no ar)", f"  {comentario}", ""]
    if rel:
        L += ["VÍDEO RELACIONADO PARA SUGERIR", f"  {rel}", ""]
    L += ["CONTEÚDO ALTERADO OU SINTÉTICO (aviso de IA)", f"  {'SIM' if ia else 'NÃO'} — {motivo_ia}", ""]
    L += ["POSTAGEM", "  Sempre agendada: o YouTube processa o HD antes de publicar. Nunca publique na hora.", ""]
    L += ["O QUE FAZER À MÃO (vai também no lembrete do horário)"] + [f"  [ ] {t}" for t in tarefas(r.nome)]
    destino = F.destino_pronto(r.nome, "_pacote.txt", modo=modo)
    destino.write_text("\n".join(L).rstrip() + "\n", encoding="utf-8-sig")
    return destino
