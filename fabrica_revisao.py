# -*- coding: utf-8 -*-
"""
==================================================================
 FÁBRICA DARK — revisão de 48 horas e vencedores (3.3, itens 32 e 33)
==================================================================
- 48 horas depois de postado, o Cronograma lembra de abrir o vídeo no YouTube Studio e digitar três números:
  quantos continuaram assistindo (em vez de deslizar), a duração média e o segundo da maior queda (e as views).
  A Fábrica mostra a cena e a fala daquele segundo (do medidor) e o diagnóstico:
    1º número baixo  -> o começo (gancho, 1º quadro, capa)
    2º número baixo  -> a curva (a cena da queda)
    os dois bons com poucas views -> o tema
  Com a conta do YouTube ligada e a permissão de ler as análises, as views e a duração média vêm sozinhas.
  Vídeo que travou não é apagado.
- Vencedores: com as views de 48 horas, o "normal" de cada canal é a mediana; vencedor é quem fez 3 vezes o normal
  ou mais e passou de 80% de quem continuou. "Gerar 5 variações" pede à IA cinco temas novos com a mesma estrutura
  (depois da mãe, o pai, a avó, a professora) e põe no banco de ideias. O 2º horário do dia puxa primeiro essas
  variações (fabrica_cronograma).
Os números ficam em revisoes.json, na pasta da Fábrica.
==================================================================
"""
from __future__ import annotations

import datetime as dt
import json
import statistics
import time
from typing import Any

import fabrica as F

ARQ = F.BASE / "revisoes.json"
HORAS = 48
META_CONTINUARAM = 75.0          # % de quem continuou assistindo (meta de 75 a 80%)
META_DURACAO = 0.80              # duração média boa: 80% do vídeo ou mais (o loop pode passar de 100%)
VENCEDOR_VEZES = 3.0             # vencedor: 3x o normal do canal...
VENCEDOR_CONTINUARAM = 80.0      # ...e mais de 80% de quem continuou
MINIMO_PARA_MEDIANA = 3          # com menos revisões o "normal" ainda não vale


# ---------------------------------------------------------------- dados
def carregar() -> dict:
    try:
        d = json.loads(ARQ.read_text(encoding="utf-8")) if ARQ.exists() else {}
    except Exception:  # noqa: BLE001
        d = {}
    if not isinstance(d, dict):
        d = {}
    d.setdefault("videos", {})
    return d


def salvar(d: dict) -> None:
    tmp = ARQ.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(ARQ)


def _quando_postado(nome: str, postados: dict | None = None) -> dt.datetime | None:
    """Quando o vídeo foi (ou vai ser) publicado: no YouTube, se tiver; senão, a primeira rede."""
    postados = F.ler_postados() if postados is None else postados
    redes = F.redes_postadas(postados.get(f"{nome}.mp4"))
    if not redes:
        return None
    txt = redes.get("youtube") or min(redes.values())
    try:
        return dt.datetime.strptime(txt[:16], "%Y-%m-%d %H:%M")
    except ValueError:
        try:
            return dt.datetime.strptime(txt[:10], "%Y-%m-%d")
        except ValueError:
            return None


def _titulo(nome: str) -> str:
    try:
        import fabrica_thumb as TH
        return TH.meta_do_video(nome).get("titulo") or nome.replace("_", " ")
    except Exception:  # noqa: BLE001
        return nome.replace("_", " ")


def pendentes(agora: dt.datetime | None = None, dias: int = 30) -> list[dict]:
    """Vídeos postados há 48 horas ou mais (até `dias` dias) que ainda não têm a revisão."""
    agora = agora or dt.datetime.now()
    d = carregar()
    postados = F.ler_postados()
    out = []
    for v in F.videos_prontos():
        nome = v.stem
        if nome in d["videos"]:
            continue
        q = _quando_postado(nome, postados)
        if q is None:
            continue
        horas = (agora - q).total_seconds() / 3600
        if HORAS <= horas <= dias * 24:
            out.append({"nome": nome, "titulo": _titulo(nome), "postado_em": q.strftime("%Y-%m-%d %H:%M"),
                        "horas": int(horas), "canal": F.canal_do_modo(F.modo_do_arquivo(v))})
    out.sort(key=lambda x: x["postado_em"])
    return out


# ---------------------------------------------------------------- diagnóstico
def _num(v: Any) -> float | None:
    if v is None or v == "":
        return None
    try:
        return float(str(v).replace(",", ".").replace("%", "").strip())
    except ValueError:
        return None


def diagnostico(continuaram: float | None, media: float | None, duracao: float | None, views: float | None,
                normal: float | None) -> dict:
    """{"aponta": comeco | curva | tema | bom | falta, "texto": ...}"""
    if continuaram is None and media is None:
        return {"aponta": "falta", "texto": "Digite pelo menos o 1º número (quantos continuaram assistindo)."}
    comeco_ruim = continuaram is not None and continuaram < META_CONTINUARAM
    curva_ruim = media is not None and duracao and media / duracao < META_DURACAO
    if comeco_ruim:
        return {"aponta": "comeco", "texto": f"Só {continuaram:.0f}% continuaram (meta {META_CONTINUARAM:.0f}–80%): o "
                "problema é o COMEÇO. Reveja o gancho (duas palavras fortes, sem enrolar), o 1º quadro (rosto "
                "grande nos animados, a imagem mais forte nos fatos) e a capa."}
    if curva_ruim:
        return {"aponta": "curva", "texto": f"Ficaram em média {media:.0f} s de {duracao:.0f} s: o problema é a CURVA. "
                "A pessoa entrou e saiu no meio: veja a cena da queda (abaixo) e corte, encurte ou troque o que "
                "vem nela."}
    poucas = views is not None and normal is not None and views < normal
    if poucas:
        return {"aponta": "tema", "texto": "Começo e curva estão bons, mas vieram poucas views: o problema é o TEMA. "
                "Tente um assunto com porta de entrada (uma pessoa + um verbo simples) ou uma variação de um "
                "vencedor. O vídeo continua no ar (vídeo que travou não é apagado)."}
    return {"aponta": "bom", "texto": "Começo e curva dentro da meta."}


def normal_do_canal(canal: str, d: dict | None = None) -> float | None:
    """A mediana das views de 48 horas do canal (com 3 revisões ou mais)."""
    d = d or carregar()
    vs = [r["views"] for r in d["videos"].values() if r.get("canal") == canal and isinstance(r.get("views"), (int, float))]
    return float(statistics.median(vs)) if len(vs) >= MINIMO_PARA_MEDIANA else None


def e_vencedor(r: dict, normal: float | None) -> bool:
    return (normal is not None and normal > 0 and isinstance(r.get("views"), (int, float))
            and r["views"] >= VENCEDOR_VEZES * normal
            and isinstance(r.get("continuaram"), (int, float)) and r["continuaram"] > VENCEDOR_CONTINUARAM)


def recalcular(d: dict) -> dict:
    """Refaz o normal de cada canal e a marcação de vencedor de todos."""
    for canal in {r.get("canal") for r in d["videos"].values()}:
        normal = normal_do_canal(canal, d)
        for r in d["videos"].values():
            if r.get("canal") == canal:
                r["vencedor"] = e_vencedor(r, normal)
                r["normal"] = normal
    return d


def cena_da_queda(nome: str, segundo: float | None) -> dict | None:
    """A cena e a fala que estavam na tela no segundo da maior queda (do medidor do vídeo)."""
    if segundo is None:
        return None
    try:
        import fabrica_medidor as FMED
        med = FMED.ler(nome)
        return FMED.cena_no_segundo(med, segundo) if med else None
    except Exception:  # noqa: BLE001
        return None


def registrar(nome: str, continuaram: Any = None, media: Any = None, queda: Any = None, views: Any = None) -> dict:
    """Guarda os números da revisão de 48 horas e devolve o resultado (cena da queda, diagnóstico, vencedor)."""
    v = F.arquivo_pronto(nome, ".mp4")
    canal = F.canal_do_modo(F.modo_do_arquivo(v)) if v.exists() else "umbra"
    duracao = None
    try:
        import fabrica_medidor as FMED
        med = FMED.ler(nome) or {}
        duracao = med.get("duracao") or (F.duracao_midia(v) if v.exists() else None)
    except Exception:  # noqa: BLE001
        pass
    d = carregar()
    r = {"canal": canal, "continuaram": _num(continuaram), "media": _num(media), "queda": _num(queda),
         "views": _num(views), "duracao": duracao, "data": time.strftime("%Y-%m-%d %H:%M"),
         "titulo": _titulo(nome)}
    d["videos"][nome] = r
    recalcular(d)
    r = d["videos"][nome]
    r["diagnostico"] = diagnostico(r["continuaram"], r["media"], duracao, r["views"], r.get("normal"))
    cena = cena_da_queda(nome, r["queda"])
    r["cena_queda"] = {k: cena.get(k) for k in ("num", "inicio", "fim", "fala", "tela")} if cena else None
    salvar(d)
    return {"nome": nome, **r}


def resumo(canal: str | None = None) -> dict:
    """As revisões feitas (as mais novas primeiro), o normal de cada canal e os vencedores."""
    d = recalcular(carregar())
    itens = [{"nome": n, **r} for n, r in d["videos"].items() if canal is None or r.get("canal") == canal]
    itens.sort(key=lambda x: x.get("data", ""), reverse=True)
    normais = {c: normal_do_canal(c, d) for c in F.CANAIS}
    return {"revisoes": itens, "normais": normais, "vencedores": [x["nome"] for x in itens if x.get("vencedor")],
            "metas": {"continuaram": META_CONTINUARAM, "vezes": VENCEDOR_VEZES,
                      "continuaram_vencedor": VENCEDOR_CONTINUARAM}}


# ---------------------------------------------------------------- variações (item 33)
def _tema_do_video(nome: str) -> dict | None:
    import fabrica_ia as IA
    for t in IA.carregar_temas().get("temas", []):
        if t.get("roteiro") == f"{nome}.txt":
            return t
    return None


def prompt_variacoes(nome: str, n: int = 5) -> str:
    """O pedido à IA: n temas novos com a mesma estrutura do vencedor (depois da mãe, o pai, a avó...)."""
    import fabrica_ia as IA
    import fabrica_thumb as TH
    meta = TH.meta_do_video(nome)
    v = F.arquivo_pronto(nome, ".mp4")
    modo = F.modo_do_arquivo(v) if v.exists() else "fatos"
    dados = IA.carregar_temas()
    existentes = "\n".join(f"- {t['titulo']}" for t in dados["temas"][:150]) or "- (nenhuma ainda)"
    narr = " ".join(meta.get("narracao") or [])[:1200]
    return (
        f"Este vídeo curto foi um VENCEDOR do canal (fez 3 vezes ou mais as views normais e quase todo mundo "
        f"continuou assistindo):\n\nTÍTULO: {meta.get('titulo', '')}\nNARRAÇÃO: {narr}\n\n"
        f"Crie {n} temas NOVOS com a MESMA estrutura e o mesmo tipo de gancho, trocando só o assunto (ex.: se o "
        "vencedor era sobre a mãe, os próximos são sobre o pai, a avó, a professora...). Mesmo formato, mesma "
        "duração, mesma promessa; nada de assunto do momento fora do formato.\n"
        + IA.PORTA_DE_ENTRADA +
        ("- Só fatos reais e documentados, com artigo na Wikipédia.\n" if F.modo_valido(modo) == "fatos" else
         "- A resposta vem da ciência real.\n") +
        "- titulo: até 50 caracteres, sem # e sem \"Você sabia\", com UMA palavra-chave em MAIÚSCULAS.\n"
        "- gancho: a primeira fala (até 15 palavras), começando por duas palavras fortes.\n"
        "- por_que: em poucas palavras, por que vai prender como o vencedor.\n"
        "- wiki: o título EXATO de um artigo da Wikipédia sobre o assunto.\n"
        f"- Não repita estas ideias, que já existem:\n{existentes}\n\n"
        "Responda SOMENTE com JSON válido, neste formato:\n"
        '{"ideias": [{"titulo": "...", "gancho": "...", "por_que": "...", "wiki": "..."}]}\n'
    )


def guardar_variacoes(nome: str, texto_ia: str) -> list[dict]:
    """Põe no banco de ideias as variações (resposta da IA ou colada), marcadas como variação do vencedor."""
    import fabrica_ia as IA
    v = F.arquivo_pronto(nome, ".mp4")
    modo = F.modo_do_arquivo(v) if v.exists() else "fatos"
    base = _tema_do_video(nome) or {}
    novos = IA.interpretar_temas(texto_ia)
    for x in novos:
        x["modo"] = modo
        x.setdefault("serie", base.get("serie", ""))
        if not x.get("serie"):
            x["serie"] = base.get("serie", "")
    dados = IA.carregar_temas()
    # as repetidas (a própria mãe, ou uma ideia que já está no banco) saem antes de contar as 5
    ja = {IA._norm(t["titulo"]) for t in dados["temas"]}
    unicos = []
    for x in novos:
        k = IA._norm(str(x.get("titulo") or "").strip().strip('"“”'))
        if len(k) >= 4 and k not in ja:
            unicos.append(x)
            ja.add(k)
    entraram = IA.adicionar_temas(dados, unicos[:5], f"variação de {_titulo(nome)}")
    for t in entraram:
        t["variacao_de"] = nome                         # o 2º horário do dia puxa primeiro estas
        t["titulo"] = IA.validar_titulo(t["titulo"], None, usar_ia=False) or t["titulo"]
    IA.salvar_temas(dados)
    return entraram


def gerar_variacoes(nome: str, cfg: Any) -> list[dict]:
    """O botão "Gerar 5 variações" (com uma IA automática; sem ela, a interface mostra o pedido para copiar)."""
    import fabrica_ia as IA
    resp = IA.chamar_ia(prompt_variacoes(nome), cfg, json_saida=True, max_tokens=2048)
    entraram = guardar_variacoes(nome, resp)
    if not entraram:
        raise IA.ErroIA("a IA não mandou temas novos (ou eram repetidos). Tente de novo.")
    return entraram


def e_variacao(nome_video: str, temas: list[dict] | None = None) -> bool:
    """O vídeo saiu de uma variação de vencedor? (o 2º horário do dia puxa primeiro estes)"""
    if temas is None:
        try:
            import fabrica_ia as IA
            temas = IA.carregar_temas().get("temas", [])
        except Exception:  # noqa: BLE001
            return False
    return any(t.get("roteiro") == f"{nome_video}.txt" and t.get("variacao_de") for t in temas)


# ---------------------------------------------------------------- números vindos do YouTube (opcional)
def numeros_do_youtube(nome: str) -> dict:
    """Views e duração média das primeiras 48 horas, pela API de análises do YouTube (precisa da permissão de
    leitura das análises em Conexões). "Quantos continuaram" e a queda não vêm pela API: esses são digitados."""
    import fabrica_postar as FPO
    reg = FPO.carregar_postagens().get(f"{nome}.mp4", {}).get("youtube", {})
    vid = reg.get("id")
    if not vid:
        raise F.ErroUsuario("este vídeo não foi enviado pela Fábrica para o YouTube (digite os números do Studio).")
    q = _quando_postado(nome) or dt.datetime.now() - dt.timedelta(days=2)
    fim = min(dt.date.today(), (q + dt.timedelta(hours=HORAS)).date())
    return FPO.analises_youtube(vid, q.date().isoformat(), fim.isoformat(), F.canal_do_modo(
        F.modo_do_arquivo(F.arquivo_pronto(nome, ".mp4"))))
