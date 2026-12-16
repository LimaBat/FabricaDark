# -*- coding: utf-8 -*-
"""
Thumbs (capas) dos vídeos da Fábrica Dark.

- Ao produzir, a Fábrica guarda alguns quadros LIMPOS (sem legenda) de cada cena e os dados do roteiro, e já
  faz uma capa automática no estilo que você usou por último.
- Na aba Thumbs você escolhe o fundo (quadro do vídeo ou imagem do PC), o texto (com *destaque*), o estilo e
  salva a capa vertical (Reels/TikTok/Shorts) e/ou a horizontal (YouTube).
"""
from __future__ import annotations

import base64
import json
from typing import Any
import math
import re
import shutil
import time
from pathlib import Path

import fabrica as F
import fabrica_texto as FTX  # noqa: F401  (3.3: texto seguro e centralizado no Pillow)

FORMATOS = {"vertical": (1080, 1920), "youtube": (1280, 720)}
ESTILOS = ("impacto", "faixa", "misterio", "contraste", "desenho")
POSICOES = ("auto", "topo", "meio", "baixo")
MARCADORES = ("nenhum", "circulo", "seta")
PADRAO = {"formato": "vertical", "estilo": "impacto", "texto": "", "selo": "", "selo_on": True, "cor": "amarelo",
          "tamanho": 100, "posicao": "auto", "escurecer": 35, "realce": True, "brilho": True, "maiusculas": True,
          "zoom": 1.0, "fx": 0.5, "fy": 0.45, "fundo": "", "marcador": "nenhum", "mx": 0.62, "my": 0.42,
          "fonte": "auto", "linhas": 0}          # 3.3: linhas = o máximo de linhas do texto (0 = automático)
# o que vira "o seu estilo" (usado nas capas automáticas dos próximos vídeos)
CAMPOS_ESTILO = ("estilo", "cor", "tamanho", "posicao", "escurecer", "realce", "brilho", "maiusculas", "selo_on",
                 "fonte")
SUFIXO = {"vertical": "_capa.jpg", "youtube": "_thumb_youtube.jpg"}


# ---------------------------------------------------------------- pastas e dados guardados
def pasta_base() -> Path:
    p = F.P_CACHE / "thumbs"
    p.mkdir(parents=True, exist_ok=True)
    return p


def pasta_video(nome: str) -> Path:
    p = pasta_base() / F.slug(Path(str(nome)).name)
    p.mkdir(parents=True, exist_ok=True)
    return p


def _ler_json(p: Path, padrao):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return padrao


def estilo_padrao() -> dict:
    """O estilo das capas automáticas: o último que você salvou na aba Thumbs."""
    salvo = _ler_json(pasta_base() / "_padrao.json", {})
    o = {**PADRAO, **{k: salvo[k] for k in CAMPOS_ESTILO if k in salvo}}
    if o.get("estilo") == "desenho":                      # o do desenho é só dos vídeos animados
        o["estilo"] = PADRAO["estilo"]
    return o


def normalizar(op: dict | None) -> dict:
    o = {**PADRAO, **(op or {})}
    o["formato"] = o["formato"] if o["formato"] in FORMATOS else "vertical"
    o["estilo"] = o["estilo"] if o["estilo"] in ESTILOS else "impacto"
    o["posicao"] = o["posicao"] if o["posicao"] in POSICOES else "auto"
    o["marcador"] = o["marcador"] if o["marcador"] in MARCADORES else "nenhum"
    num = lambda k, a, b: max(a, min(b, float(o.get(k) or 0)))  # noqa: E731
    o["tamanho"], o["escurecer"] = num("tamanho", 50, 160), num("escurecer", 0, 90)
    o["zoom"], o["fx"], o["fy"] = num("zoom", 1, 4), num("fx", 0, 1), num("fy", 0, 1)
    o["mx"], o["my"] = num("mx", 0, 1), num("my", 0, 1)
    for k in ("realce", "brilho", "maiusculas", "selo_on"):
        v = o.get(k)
        o[k] = v if isinstance(v, bool) else str(v).lower() in ("1", "sim", "true", "on")
    try:
        o["linhas"] = max(0, min(4, int(float(o.get("linhas") or 0))))
    except (TypeError, ValueError):
        o["linhas"] = 0
    o["texto"] = str(o.get("texto") or "")[:140]
    o["selo"] = str(o.get("selo") or "")[:40]
    return o


# ---------------------------------------------------------------- dados do vídeo
def guardar_meta(r: F.Roteiro) -> None:
    """Chamado ao produzir: título, série e narração ficam guardados (o roteiro pode ser apagado depois).
    3.3: também as cenas (para a capa escolher o quadro que mostra o assunto), o PICO, o assunto e o número."""
    meta = {"titulo": r.titulo, "serie": r.serie,
            "narracao": [c.texto for c in r.cenas if c.texto.strip() and not getattr(c, "apresentacao", False)
                         and not getattr(c, "pedido_fim", "")],
            "data": time.strftime("%Y-%m-%d %H:%M"), "modo": F.modo_valido(r.modo), "desenho": e_desenho(r),
            "pico": str(r.pico or "").strip(),
            "cenas": [{"num": c.num, "fala": c.texto, "midia": c.midia, "tipo": c.tipo_midia, "anim": c.anim,
                       "pedido": bool(getattr(c, "pedido_fim", "")) or bool(getattr(c, "apresentacao", False))}
                      for c in r.cenas]}        # "pedido": a cena que a Fábrica pôs (o pedido ou a apresentação)
    meta["icone"] = icone_do_assunto(meta)
    meta["numero"] = numero_forte(meta)
    if F.e_historia(r.modo):                     # 3.5: as Histórias: quem é o protagonista e a palavra do fim
        nomes = [p.split("=")[0].strip() for p in re.split(r"[|;]", getattr(r, "personagens", "") or "")
                 if "=" in p and p.split("=")[0].strip()]
        meta["protagonista"] = nomes[0] if nomes else ""
        meta["palavra"] = str(getattr(r, "palavra", "") or "").strip()
        meta["numero"] = ""
    try:                                         # 3.3: o formato do Minuto Periódico (a capa de cada um)
        import fabrica_formatos as FFMT
        pl = FFMT.plano(r)
        meta.update(formato=FFMT.do_roteiro(r), lados=pl.lados, passos=pl.passos, prazo=pl.prazo_txt)
    except Exception:  # noqa: BLE001
        pass
    (pasta_video(r.nome) / "meta.json").write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")


def meta_do_video(nome: str) -> dict:
    """Título, série, gancho e narração do vídeo (do que foi guardado, do roteiro, da lixeira ou do nome)."""
    meta = _ler_json(pasta_video(nome) / "meta.json", {})
    if not meta.get("titulo"):
        cands = [F.P_ROTEIROS / f"{nome}.txt"]
        lixo = F.P_CACHE / "lixeira"
        if lixo.exists():
            cands += sorted(lixo.glob(f"*_{nome}.txt"), reverse=True)
        for p in cands:
            if p.exists():
                try:
                    r = F.ler_roteiro(p)
                    meta = {"titulo": r.titulo, "serie": r.serie,
                            "narracao": [c.texto for c in r.cenas if c.texto.strip()]}
                    break
                except Exception:  # noqa: BLE001
                    continue
    if not meta.get("titulo"):
        try:
            import fabrica_ia as IA
            for t in IA.carregar_temas().get("temas", []):
                if t.get("roteiro") == f"{nome}.txt":
                    meta = {"titulo": t.get("titulo", ""), "serie": t.get("serie", ""),
                            "narracao": [t.get("gancho", "")] if t.get("gancho") else []}
                    break
        except Exception:  # noqa: BLE001
            pass
    meta.setdefault("titulo", nome.replace("_", " ").strip().capitalize())
    meta.setdefault("serie", "")
    meta.setdefault("narracao", [])
    narr = [x for x in meta["narracao"] if x]
    meta["gancho"] = re.sub(r"\s+", " ", narr[0]).strip() if narr else ""
    return meta


# ---------------------------------------------------------------- 3.3: o assunto do vídeo (item 3)
_SEM_ICONE = ("interrogacao", "exclamacao", "check", "xis")
_VAZIAS = {"o", "a", "os", "as", "um", "uma", "de", "da", "do", "das", "dos", "em", "no", "na", "nos", "nas", "que",
           "e", "se", "por", "para", "pra", "com", "sem", "ao", "como", "quando", "onde", "qual", "quem", "ela",
           "ele", "isso", "seu", "sua", "mais", "muito", "fim", "dia", "vez", "coisa", "por que", "era", "foi"}


def _sem(t: str) -> str:
    return F.sem_acento(t or "").lower()


def palavras_do_titulo(meta: dict) -> set[str]:
    """As palavras que contam do título (sem acento, sem as vazias), para ver o que fala do assunto."""
    return {w for w in re.findall(r"[a-z0-9]+", _sem(meta.get("titulo", ""))) if len(w) >= 3 and w not in _VAZIAS}


# 3.4.2: o título direto começa por "E se", "Por que", "Do que", "Quem ganha"...: essas palavras não são o assunto
_NAO_ASSUNTO = {"ganha", "ganham", "acontece", "aconteceria", "aconteceu", "existe", "existem", "seria", "fica",
                "ficaria", "pode", "podia", "consegue", "conseguem", "faz", "fazer", "nunca", "sempre", "quanto",
                "quantos", "porque", "voce", "pra", "tem", "teria", "dentro", "entre"}


def assunto_do_titulo(meta: dict) -> str:
    """O assunto: o tema com que o título começa ("Mappin", "Terra", "Remela") ou a palavra-chave dele.
    3.4.2: no título direto ("E se a água nunca congelasse?"), a 1ª palavra que diz a coisa ("água")."""
    tit = re.sub(r"\s+", " ", meta.get("titulo") or "").strip()
    ws = re.findall(r"[A-Za-zÀ-ÿ0-9]+", tit)
    for w in ws[:3]:
        if _sem(w) not in _VAZIAS and _sem(w) not in _NAO_ASSUNTO and len(w) >= 3 and \
                not (w.isupper() and len(ws) > 1 and w == ws[1]):
            return w if not w.isupper() else w.capitalize()
    caps = [w for w in ws if w.isupper() and len(w) >= 3]
    if caps:
        return caps[0].capitalize()
    fortes = [w for w in ws if _sem(w) not in _VAZIAS and _sem(w) not in _NAO_ASSUNTO and len(w) >= 3]
    return fortes[0] if fortes else (ws[0] if ws else "")


def icone_do_assunto(meta: dict) -> str:
    """O desenho que mostra o assunto do título (remela -> olho, Terra parada -> terra); vazio se não tiver."""
    try:
        import fabrica_cenas as FC
    except Exception:  # noqa: BLE001
        return ""
    narr = meta.get("narracao") or []
    for texto in (meta.get("titulo", ""), narr[0] if narr else ""):
        for _pos, ic in FC._achar(texto or "", FC._T_ICONES):
            if ic not in _SEM_ICONE:
                return ic
    return ""


def numero_forte(meta: dict) -> str:
    """O número mais forte do vídeo para a capa: o da cena "numero:", o da revelação ou o primeiro que valha."""
    cenas = meta.get("cenas") or []
    for c in cenas:
        m = re.match(r"\s*n[uú]mero\s*:\s*([^|]+)", c.get("midia") or "", re.I)
        if m and re.search(r"\d", m.group(1)):
            return m.group(1).strip()
    try:
        import fabrica_bonecos as FB
    except Exception:  # noqa: BLE001
        return ""
    pico = str(meta.get("pico") or "")
    ordem = sorted(cenas, key=lambda c: 0 if str(c.get("num")) == pico else 1)
    for c in ordem:
        if c.get("pedido"):
            continue
        t = FB.numero_selo(c.get("fala") or "")
        if t:
            return t
    return ""


def _cena_do_fundo(meta: dict, fid: str) -> dict | None:
    m = re.match(r"limpo_(\d+)\.jpg$", fid or "")
    if not m:
        return None
    n = int(m.group(1))
    return next((c for c in meta.get("cenas") or [] if int(c.get("num") or -1) == n), None)


def nota_relevancia(meta: dict, fid: str) -> float:
    """Quanto o quadro mostra o assunto: palavras do título na fala e na busca da cena, a cena do PICO e a do
    gancho. Quadro de frase solta, tela escura ou da cena do pedido não serve (-10)."""
    if fid in ("limpo_00.jpg", "limpo_00s.jpg"):
        return 3.0 if meta.get("icone") else 0.5          # o fundo desenhado dos animados (com o assunto)
    c = _cena_do_fundo(meta, fid)
    if c is None:
        return 0.0
    midia = (c.get("midia") or "").strip().lower()
    if c.get("pedido") or midia.startswith(("frase", "escuro")):
        return -10.0
    tit = palavras_do_titulo(meta)
    falas = set(re.findall(r"[a-z0-9]+", _sem((c.get("fala") or "") + " " + (c.get("midia") or ""))))
    nota = 2.0 * len(tit & falas)
    if str(c.get("num")) == str(meta.get("pico") or ""):
        nota += 2.0
    if int(c.get("num") or 0) == 1:
        nota += 1.5
    return nota


def fundos_por_relevancia(nome: str, lista: list[dict], meta: dict | None = None) -> list[tuple[str, float]]:
    """Os fundos da melhor para a pior capa: primeiro o que mostra o assunto; a nitidez só desempata.
    Quadro escuro demais não entra."""
    from PIL import Image, ImageStat
    meta = meta or meta_do_video(nome)
    pref = [x for x in lista if x["origem"] == "upload"]
    cand = [x for x in lista if x["origem"] == "limpo"] or [x for x in lista if x["origem"] != "upload"]
    notas = []
    for x in cand[:14]:
        try:
            with Image.open(pasta_video(nome) / x["id"]) as im:
                nit = _nota_quadro(im)
                luz = ImageStat.Stat(im.convert("L").resize((90, 160))).mean[0] / 255
        except Exception:  # noqa: BLE001
            continue
        rel = nota_relevancia(meta, x["id"])
        if luz < 0.10 and x["id"] != "limpo_00.jpg":
            rel -= 10.0                                     # quase preto
        notas.append((x["id"], rel + min(nit, 80.0) / 100.0))
    notas.sort(key=lambda t: -t[1])
    return [(x["id"], 99.0) for x in pref] + notas


def _monta_texto(meta: dict) -> list[str]:
    """Sem IA: textos de capa a partir do assunto e do número do roteiro (2 a 4 palavras, uma em destaque)."""
    out: list[str] = []
    assunto = assunto_do_titulo(meta)
    tit = palavras_do_titulo(meta)
    titulo = _sem(meta.get("titulo", ""))

    def conta(t: str) -> int:                             # "R$" não conta como palavra
        return len([w for w in re.sub(r"[*]", "", t).split() if not re.fullmatch(r"(R|US|U)\$", w)])
    if meta.get("modo") == "historias":                   # 3.5: as Histórias: sem número, sem contar o fim
        return _textos_historia(meta)
    fmt = meta.get("formato") or ""                       # 3.3: os textos próprios dos formatos vêm primeiro
    lados = [x for x in (meta.get("lados") or []) if x][:2]
    if fmt == "quem_ganha" and len(lados) == 2:
        out.append(f"*{lados[0].upper()}* x {lados[1].upper()}")
    elif fmt == "sobrevivencia" and assunto:
        prazo = re.sub(r"\s+", " ", str(meta.get("prazo") or "")).strip()
        if prazo and conta(prazo) <= 3:
            out.append(f"*{assunto}*: {prazo}")
        if meta.get("passos"):
            out.append(f"*{assunto}*: {len(meta['passos'])} passos")
    elif fmt == "construir" and assunto and meta.get("passos"):
        out.append(f"*{assunto}*: {len(meta['passos'])} passos")
    for c in meta.get("cenas") or []:                     # "> numero: R$ 1,2 bilhão | em dívidas"
        m = re.match(r"\s*n[uú]mero\s*:\s*([^|]+)\|?\s*(.*)$", c.get("midia") or "", re.I)
        if m and re.search(r"\d", m.group(1)):
            num = m.group(1).strip()
            leg = m.group(2).split()
            while leg and conta(f"{num} {' '.join(leg)}") > 4:
                leg.pop()
            while leg and _sem(leg[-1]) in _VAZIAS:
                leg.pop()
            out.append(f"*{num}* {' '.join(leg)}".strip())
            break
    num = numero_forte(meta) if fmt not in ("sobrevivencia", "quem_ganha") else ""   # 3.3: número solto confunde
    if num and not _numero_bom_capa(num):
        num = ""
    if num and assunto and not any(_sem(num.split()[0]) in _sem(o) for o in out):
        out.append(f"{assunto}: *{num}*")
    anos = [a for a in re.findall(r"\b(1[5-9]\d\d|20\d\d)\b",
                                  " ".join(c.get("midia") or "" for c in meta.get("cenas") or []) + " " +
                                  " ".join(meta.get("narracao") or [])) if a not in titulo]
    if anos and assunto:
        out.append(f"*{assunto}* em {anos[0]}")
    pico = str(meta.get("pico") or "")
    for c in sorted(meta.get("cenas") or [], key=lambda c: 0 if str(c.get("num")) == pico else 1):
        if c.get("pedido"):
            continue
        for k in re.findall(r"\*([^*]+)\*", c.get("fala") or ""):
            sk = _sem(k)
            verbo = re.search(r"(ou|iu|eu|ava|aram|eram|iram|ando|endo|indo|asse|esse|isse|ado|ido|ada|ida|ar|er|ir)$",
                              sk) and len(sk) >= 4
            numero = sk in ("um", "uma", "dois", "duas", "tres", "quatro", "cinco", "seis", "sete", "oito", "nove",
                            "dez", "cem", "mil", "reais", "metade", "dobro")
            if len(k.split()) == 1 and sk not in tit and sk not in _VAZIAS and len(k) >= 4 and assunto \
                    and not verbo and not numero:
                out.append(f"{assunto}: *{k}*")
                break
        if len(out) >= 4:
            break
    return out


def _textos_historia(meta: dict) -> list[str]:
    """3.5: textos de capa das Histórias sem IA: o pedaço do título depois do verbo ("Avó acha RECEITA secreta" ->
    "Receita *secreta*"), "E agora, *Rex*?" e a palavra do fim."""
    out: list[str] = []
    prot = (meta.get("protagonista") or "").strip()
    ws = re.findall(r"[A-Za-zÀ-ÿ0-9-]+", meta.get("titulo") or "")
    nomes = {_sem(w) for w in prot.split()} | {"avo", "vovo", "mae", "pai", "menino", "menina", "cachorro", "gato",
                                                "cao", "filho", "filha", "neto", "neta", "dona", "seu"}
    i = 0
    while i < len(ws) and (_sem(ws[i]) in nomes or _sem(ws[i]) in _VAZIAS):
        i += 1
    i += 1                                                    # o verbo ("acha", "tenta", "descobre")
    resto = ws[i:]
    while resto and (_sem(resto[0]) in _VAZIAS or re.search(r"(ar|er|ir)$", _sem(resto[0]))):
        resto = resto[1:]
    resto = resto[:3]
    while resto and _sem(resto[-1]) in _VAZIAS:
        resto = resto[:-1]
    if resto:
        forte = max(range(len(resto)), key=lambda k: len(resto[k]))
        pal = [(w.lower() if k else w.capitalize()) for k, w in enumerate(resto)]
        pal[forte] = f"*{pal[forte]}*"
        out.append(" ".join(pal))
    if prot and len(prot) <= 14:
        out.append(f"E agora, *{prot}*?")
    palavra = re.sub(r"[^A-Za-zÀ-ÿ ]", "", meta.get("palavra") or "").strip()
    if palavra and len(palavra) <= 14:
        out.append(f"*{palavra.capitalize()}*")
    return out


def _numero_bom_capa(num: str) -> bool:
    """3.3: na capa, o número precisa dizer o que é: "35" sozinho ou "15 vezes" não dizem nada (ficam de fora);
    "5.500 °C", "R$ 1,2 bilhão" e "8 bilhões" dizem."""
    n = re.sub(r"\s+", " ", num or "").strip()
    if re.fullmatch(r"[\d.,]+", n):
        return False
    return not re.fullmatch(r"(?i)[\d.,]+\s*(vez|vezes|x)", n)


def _texto_bom(t: str, meta: dict) -> bool:
    """2 a 4 palavras (até umas 22 letras), sem repetir o título inteiro, citando o assunto ou um número."""
    limpo = re.sub(r"[*]", "", t or "").strip()
    ws = limpo.split()
    if not 1 <= len(ws) <= 4 or len(limpo) > 24:
        return False
    tit = palavras_do_titulo(meta)
    pal = {w for w in re.findall(r"[a-z0-9]+", _sem(limpo)) if len(w) >= 3 and w not in _VAZIAS}
    if pal and tit and len(pal & tit) == len(pal) and len(pal) >= 2:
        return False                                      # só repete o título
    return True


def cita_assunto(t: str, meta: dict) -> bool:
    a = _sem(assunto_do_titulo(meta))
    limpo = _sem(re.sub(r"[*]", "", t or ""))
    return bool(re.search(r"\d", limpo)) or (bool(a) and a in limpo) or \
        any(w in limpo for w in palavras_do_titulo(meta) if len(w) >= 4)


def textos_capa(meta: dict, cfg: F.Cfg | None = None, usar_ia: bool | None = None, avisos: list | None = None
                ) -> list[str]:
    """Os textos de capa, do melhor para o pior. Com IA, as sugestões dela (com o bloco [CAPA] do guia); sem IA,
    montados a partir do assunto e do número do roteiro. Sem frases genéricas."""
    cfg = cfg or F.carregar_cfg()
    cands: list[str] = []
    if usar_ia is None:
        import fabrica_ia as IA
        usar_ia = IA.automatica(cfg)
    if usar_ia:
        try:
            cands += sugestoes_ia(meta, cfg)
        except Exception as e:  # noqa: BLE001
            if avisos is not None:
                avisos.append(f"capa: a IA não sugeriu o texto ({e}); montei com o assunto e o número")
    cands += _monta_texto(meta)
    vistos, out = set(), []
    for t in cands:
        k = _sem(re.sub(r"[*]", "", t))
        if t and k not in vistos and _texto_bom(t, meta):
            vistos.add(k)
            out.append(t)
    out.sort(key=lambda t: 0 if cita_assunto(t, meta) else 1)
    if not out:
        a = assunto_do_titulo(meta)
        out = [f"*{a}*"] if a else [meta.get("titulo") or ""]
    return out


# ---------------------------------------------------------------- fundos (quadros)
def _nota_quadro(im) -> float:
    """Quadro bom para capa: nítido (bordas), nem escuro nem estourado."""
    from PIL import ImageFilter, ImageStat
    p = im.convert("L").resize((180, 320))
    bordas = ImageStat.Stat(p.filter(ImageFilter.FIND_EDGES)).var[0] ** 0.5
    media = ImageStat.Stat(p).mean[0] / 255
    return bordas * (1.0 - min(0.85, abs(media - 0.42) * 1.6))


def e_desenho(r: F.Roteiro) -> bool:
    """2.2: vídeo animado com o elenco (E se...?): as capas usam o estilo do desenho."""
    if F.e_historia(r.modo):                     # 3.3 (item 42): as Histórias também são desenho (sem o elenco)
        return True
    return F.tem_elenco(r.modo) and any(getattr(c, "anim", "") in F.ANIM_ELENCO for c in r.cenas)


def _meta_do_roteiro(r: F.Roteiro) -> dict:
    return {"titulo": r.titulo, "narracao": [c.texto for c in r.cenas if c.texto.strip()], "pico": str(r.pico or ""),
            "cenas": [{"num": c.num, "fala": c.texto, "midia": c.midia, "tipo": getattr(c, "tipo_midia", ""),
                       "anim": getattr(c, "anim", ""), "pedido": bool(getattr(c, "pedido_fim", "")) or
                       bool(getattr(c, "apresentacao", False))} for c in r.cenas]}


def _fundo_desenhado(r: F.Roteiro, destino: Path, perigo: bool = False) -> bool:
    """2.2: o fundo das capas do E se...?: o cenário do vídeo, o desenho principal e a dupla reagindo.
    3.3 (item 3): o desenho principal é o ASSUNTO do título, grande (remela vira olho; Terra parada vira a Terra),
    com a dupla em choque e o selo do número, se houver. Sem desenho para o assunto, não faz: a capa usa o quadro
    da cena mais forte (cena, mapa ou experimento)."""
    import fabrica_lab as FL
    meta = _meta_do_roteiro(r)
    item = icone_do_assunto(meta)
    if not item and perigo:                       # 3.3 (item 46): o perigo que aparece nos passos da Sobrevivência
        for c in r.cenas:
            c2 = getattr(c, "cena2d", None)
            if c2 is not None and (getattr(c, "formato_info", None) or {}).get("tipo") == "passo":
                ics = [getattr(x, "icone", "") for x in (getattr(c2, "itens", None) or [])]
                ics = [x for x in ics if x and x not in ("pessoa", "multidao") + _SEM_ICONE]
                if ics:
                    item = ics[0]
                    break
    if not item:
        return False
    cenario = ""
    for c in r.cenas:
        c2 = getattr(c, "cena2d", None)
        if getattr(c, "anim", "") == "cena" and c2 is not None:
            itens = [getattr(x, "icone", "") for x in (getattr(c2, "itens", None) or [])]
            if item in itens or not cenario:
                cenario = getattr(c2, "cenario", "") or cenario
            if item in itens:
                break
    dupla = tuple(r.dupla or ("P", "E"))
    try:
        fonte = F.achar_fonte(F.carregar_cfg())
    except Exception:  # noqa: BLE001
        fonte = None
    selo = numero_forte(meta)
    if selo and not _numero_bom_capa(selo):                  # 3.3: "35" ou "15 vezes" sozinhos não vão no selo
        selo = ""
    elenco = tuple(str(q) for q in tuple(dupla)[:3])         # 3.3: a dupla ou o trio (item 41)
    selo = "" if perigo else selo                            # 3.3: na Sobrevivência, o círculo no lugar do selo
    extras = () if perigo else _extras_da_capa(r, item)      # 3.5: mais 2 desenhos do vídeo, atrás do principal
    FL.fundo_thumb(elenco, cenario, item, selo=selo,
                   fonte=fonte, perigo=perigo, extras=extras).save(destino, "JPEG", quality=93)
    if selo:                                              # sem o selo: para a capa cujo texto já traz o número
        FL.fundo_thumb(elenco, cenario, item,
                       fonte=fonte, perigo=perigo, extras=extras).save(destino.with_name("limpo_00s.jpg"), "JPEG",
                                                                       quality=93)
    return destino.exists()


def _fundo_historia(r: F.Roteiro, destino: Path) -> bool:
    """3.5: a capa das Histórias: o lugar da cena mais forte, o protagonista enorme com a cara mais forte, quem
    mais aparece com ele e o objeto da história brilhando (o título entra por cima)."""
    import fabrica_historias as FH
    try:
        cfg = F.carregar_cfg()
        destaque = tuple(F.cor_rgb(cfg.s("estilo", "cor_destaque", "amarelo")))[:3]
    except Exception:  # noqa: BLE001
        destaque = (255, 214, 10)
    im = FH.capa_fundo(r, destino, destaque=destaque)
    return im is not None and destino.exists()


def _extras_da_capa(r: F.Roteiro, item: str) -> tuple[str, ...]:
    """3.5: os 2 desenhos que mais aparecem no vídeo (além do principal), para a capa ficar mais cheia."""
    from collections import Counter
    vezes: Counter = Counter()
    for c in r.cenas:
        c2 = getattr(c, "cena2d", None)
        if c2 is None:
            continue
        for x in list(getattr(c2, "itens", None) or []) + list(getattr(c2, "itens2", None) or []):
            ic = getattr(x, "icone", "")
            if ic and ic != item and ic not in ("pessoa", "multidao") + _SEM_ICONE:
                vezes[ic] += 1
    return tuple(ic for ic, _n in vezes.most_common(2))


def _fundo_do_formato(r: F.Roteiro, destino: Path) -> bool:
    """3.3: a capa de cada formato do Minuto Periódico. Quem ganha?: a tela dividida com o placar zerado (o
    resultado não aparece na capa); Como construir: a obra pronta, em corte; Sobrevivência: o perigo bem grande,
    o apresentador com cara de susto e o círculo vermelho com a seta (item 46)."""
    import fabrica_formatos as FFMT
    fmt = FFMT.do_roteiro(r)
    if fmt == "sobrevivencia":
        return _fundo_desenhado(r, destino, perigo=True)
    alvo, t = None, 0.0
    if fmt == "quem_ganha":
        rod = [c for c in r.cenas if getattr(c, "anim", "") == "rodada" and c.clips]
        alvo, t = (rod[0], 0.04) if rod else (None, 0.0)
    elif fmt == "construir":
        obra = [c for c in r.cenas if getattr(c, "anim", "") == "construir" and c.clips]
        alvo = obra[-1] if obra else None
        t = max(0.1, (alvo.duracao if alvo else 1.0) * 0.85)
    if alvo is None:
        return False
    try:
        F.rodar([F.FFMPEG, "-y", "-ss", f"{min(t, max(0.05, alvo.duracao - 0.1)):.2f}", "-i", alvo.clips[0],
                 "-frames:v", "1", "-q:v", "2", destino])
    except Exception:  # noqa: BLE001
        return False
    return destino.exists()


def garantir_fundo_desenho(nome: str) -> bool:
    """2.2: vídeos animados feitos antes desta versão: monta o fundo desenhado a partir do roteiro (se ainda
    existir) para a aba Thumbs oferecer o estilo do desenho."""
    d = pasta_video(nome)
    if (d / "limpo_00.jpg").exists():
        return True
    if F.e_historia(F.modo_do_pronto(nome)):              # 3.5: as Histórias de antes ganham a capa nova
        for arq in [F.P_ROTEIROS / f"{nome}.txt"]:
            try:
                if arq.exists() and _fundo_historia(F.ler_roteiro(arq), d / "limpo_00.jpg"):
                    meta = _ler_json(d / "meta.json", {})
                    if meta:
                        meta["desenho"] = True
                        (d / "meta.json").write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
                    return True
            except Exception:  # noqa: BLE001
                pass
        return False
    if not F.tem_elenco(F.modo_do_pronto(nome)):
        return False
    cands = [F.P_ROTEIROS / f"{nome}.txt"]
    lixo = F.P_CACHE / "lixeira"
    if lixo.exists():
        cands += sorted(lixo.glob(f"*_{nome}.txt"), reverse=True)
    for arq in cands:
        if not arq.exists():
            continue
        try:
            import fabrica_cenas as FC
            import fabrica_lab as FL
            r = F.ler_roteiro(arq)
            cenario, item = "", ""
            for c in r.cenas:
                m = (c.midia or "").strip()
                if m.lower().startswith("cena:"):
                    c2 = FC.interpretar(m.split(":", 1)[1])
                    cenario = c2.cenario
                    item = c2.itens[0].icone if c2.itens else ""
                    break
            meta_r = _meta_do_roteiro(r)
            item = icone_do_assunto(meta_r) or item          # 3.3: o desenho do assunto do título
            dupla = tuple(r.dupla or ("P", "E"))
            FL.fundo_thumb(tuple(str(q) for q in dupla[:3]), cenario, item, selo=numero_forte(meta_r),
                           fonte=F.achar_fonte(F.carregar_cfg())).save(d / "limpo_00.jpg", "JPEG", quality=93)
            meta = _ler_json(d / "meta.json", {})
            if meta:
                meta["desenho"] = True
                (d / "meta.json").write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
            return True
        except Exception:  # noqa: BLE001
            continue
    return False


def guardar_quadros_limpos(r: F.Roteiro, max_quadros: int = 8) -> int:
    """Chamado ao produzir (antes de apagar os temporários): 1 quadro sem legenda por cena com foto/vídeo.
    2.2: nos vídeos animados, o fundo desenhado (dupla + cenário) e quadros das cenas animadas."""
    d = pasta_video(r.nome)
    for velho in d.glob("limpo_*.jpg"):
        velho.unlink(missing_ok=True)
    escuro = F.fundo_escuro()
    n = 0
    if e_desenho(r):
        if not F.e_historia(r.modo):                     # 3.3: nas Histórias não tem o fundo com os apresentadores
            try:
                n += bool(_fundo_do_formato(r, d / "limpo_00.jpg") or _fundo_desenhado(r, d / "limpo_00.jpg"))
            except Exception:  # noqa: BLE001
                pass
        else:                                            # 3.5: a capa própria das Histórias
            try:
                n += bool(_fundo_historia(r, d / "limpo_00.jpg"))
            except Exception:  # noqa: BLE001
                pass
        fim_titulo = F.DUR_TITULO_DESENHO + 0.2              # o começo tem o título por cima
        cenas = [c for c in r.cenas if c.tipo_midia == "anim" and c.clips and c.inicio + c.duracao > fim_titulo]
        pico = str(getattr(r, "pico", "") or "").strip()

        def ordem(c: Any) -> int:                          # 3.3 (item 42): nas Histórias, o close e o pico 1º
            if getattr(c, "anim", "") == "historia":
                ch = getattr(c, "historia", None)
                return 0 if (ch is not None and ch.close) else (1 if str(c.num) == pico else 2)
            return {"cena": 0, "experimento": 1}.get(getattr(c, "anim", ""), 2)
        cenas.sort(key=ordem)
        for c in cenas[:max_quadros - 1]:
            dur = max(0.3, c.duracao)
            t = max(fim_titulo - c.inicio, dur * 0.55) if c.inicio < fim_titulo else dur * 0.55
            destino = d / f"limpo_{c.num:02d}.jpg"
            try:
                F.rodar([F.FFMPEG, "-y", "-ss", f"{min(t, dur - 0.1):.2f}", "-i", c.clips[0], "-frames:v", "1",
                         "-q:v", "2", destino])
                n += destino.exists()
            except Exception:  # noqa: BLE001
                continue
        return n
    cenas = [c for c in r.cenas if c.tipo_midia in ("img", "vid") and c.arquivo_midia != escuro and c.clips]
    # espalha as escolhidas pelo vídeo todo
    if len(cenas) > max_quadros:
        passo = len(cenas) / max_quadros
        cenas = [cenas[int(i * passo)] for i in range(max_quadros)]
    for c in cenas:
        clip = c.clips[0]
        try:
            dur = max(0.3, F.duracao_midia(clip))
        except Exception:  # noqa: BLE001
            dur = 1.0
        destino = d / f"limpo_{c.num:02d}.jpg"
        try:
            F.rodar([F.FFMPEG, "-y", "-ss", f"{min(dur * 0.45, dur - 0.1):.2f}", "-i", clip, "-frames:v", "1",
                     "-q:v", "2", destino])
            n += destino.exists()
        except Exception:  # noqa: BLE001
            continue
    return n


def quadros_do_video(video: Path, n: int = 10) -> list[Path]:
    """Quadros do vídeo pronto (têm a legenda por cima). Guardados para não extrair de novo."""
    st = video.stat()
    d = pasta_video(video.stem)
    marca = d / "video.json"
    chave = f"{st.st_size}|{int(st.st_mtime)}"
    atuais = sorted(d.glob("video_*.jpg"))
    if _ler_json(marca, {}).get("chave") == chave and atuais:
        return atuais
    for velho in atuais:
        velho.unlink(missing_ok=True)
    try:
        dur = F.duracao_midia(video)
    except Exception:  # noqa: BLE001
        dur = 0.0
    if dur <= 0:
        return []
    saida = []
    for i in range(n):
        t = 0.6 + (dur - 1.2) * (i + 0.5) / n
        destino = d / f"video_{i:02d}.jpg"
        try:
            F.rodar([F.FFMPEG, "-y", "-ss", f"{max(0.0, t):.2f}", "-i", video, "-frames:v", "1", "-q:v", "2", destino])
            if destino.exists():
                saida.append(destino)
        except Exception:  # noqa: BLE001
            continue
    marca.write_text(json.dumps({"chave": chave}), encoding="utf-8")
    return saida


def fundos(nome: str, video: Path | None) -> list[dict]:
    """Imagens que podem ir no fundo: enviadas por você, quadros limpos e quadros do vídeo."""
    d = pasta_video(nome)
    itens = []
    for p in sorted(d.glob("upload_*.jpg"), reverse=True):
        itens.append(("upload", p))
    for p in sorted(d.glob("limpo_*.jpg")):
        itens.append(("limpo", p))
    if video is not None and video.exists():
        for p in quadros_do_video(video):
            itens.append(("video", p))
    out = []
    for origem, p in itens:
        w, h = _tamanho(p)
        if w:
            out.append({"id": p.name, "origem": origem, "w": w, "h": h})
    return out


def _tamanho(p: Path) -> tuple[int, int]:
    try:
        from PIL import Image
        with Image.open(p) as im:
            return im.size
    except Exception:  # noqa: BLE001
        return 0, 0


def melhor_fundo(nome: str, lista: list[dict], meta: dict | None = None) -> str:
    """O fundo mais "capa". 3.3 (item 3): o que mostra o assunto do título (palavras em comum, a cena do PICO e a
    do gancho); a nitidez só desempata. Nunca um quadro escuro, de frase solta ou da cena do pedido."""
    ranque = fundos_por_relevancia(nome, lista, meta)
    return ranque[0][0] if ranque else ""


def arquivo_fundo(nome: str, fid: str) -> Path | None:
    p = pasta_video(nome) / Path(str(fid)).name
    return p if p.exists() and p.suffix.lower() == ".jpg" else None


def miniatura(nome: str, fid: str) -> Path | None:
    """Versão pequena do fundo para a lista da aba Thumbs."""
    from PIL import Image
    src = arquivo_fundo(nome, fid)
    if not src:
        return None
    mini = pasta_video(nome) / "mini" / src.name
    if mini.exists() and mini.stat().st_mtime >= src.stat().st_mtime:
        return mini
    mini.parent.mkdir(exist_ok=True)
    with Image.open(src) as im:
        im = im.convert("RGB")
        im.thumbnail((240, 240), Image.LANCZOS)
        im.save(mini, "JPEG", quality=82)
    return mini


def guardar_upload(nome: str, dados_b64: str) -> str:
    """Imagem enviada pela página (base64). Devolve o id do fundo novo."""
    from PIL import Image, ImageOps
    import io
    bruto = base64.b64decode(re.sub(r"^data:[^,]*,", "", dados_b64 or ""), validate=False)
    if len(bruto) > 40 * 1024 * 1024:
        raise F.ErroUsuario("imagem grande demais (máximo 40 MB)")
    try:
        Image.MAX_IMAGE_PIXELS = None
        im = ImageOps.exif_transpose(Image.open(io.BytesIO(bruto))).convert("RGB")
    except Exception:  # noqa: BLE001
        raise F.ErroUsuario("não consegui abrir essa imagem (use JPG, PNG ou WEBP)")
    im.thumbnail((2400, 2400), Image.LANCZOS)
    fid = f"upload_{time.strftime('%Y%m%d_%H%M%S')}.jpg"
    im.save(pasta_video(nome) / fid, "JPEG", quality=92)
    return fid


# ---------------------------------------------------------------- texto
def palavras_marcadas(texto: str) -> list[tuple[str, bool]]:
    """'O *SEGREDO* de Ford' -> [("O", False), ("SEGREDO", True), ("de", False), ("Ford", False)]"""
    out, dentro = [], False
    for tk in re.findall(r"\S+", texto or ""):
        # 3.3: a pontuação depois do * de fechar ("*Elevador*:") fica na palavra, sem o asterisco aparecer
        m = re.fullmatch(r"(\*?)(.*?)(\*?)([:;,.!?…]*)", tk)
        abre, corpo, fecha_m, pont = (bool(m.group(1)), m.group(2), m.group(3), m.group(4)) if m else \
            (tk.startswith("*"), tk.strip("*"), "*" if tk.endswith("*") else "", "")
        fecha = bool(fecha_m) and (bool(corpo) or abre) and len(tk) > 1
        w = (corpo + pont).strip("*")
        marcado = dentro or abre
        if abre and not fecha:
            dentro = True
        if fecha:
            dentro = False
        if w:
            out.append((w, marcado))
    if out and not any(m for _w, m in out):            # ninguém marcado: a palavra mais forte ganha cor
        frase = " ".join(w for w, _m in out)
        i = F._escolher_palavra_chave(frase)
        if i is not None and i < len(out):
            out[i] = (out[i][0], True)
    return out


def sugestoes_automaticas(meta: dict) -> list[str]:
    """Textos de capa feitos sem IA. 3.3: a partir do assunto e do número do roteiro (as frases genéricas, como
    "Ninguém explica isso", saíram)."""
    out = _monta_texto(meta)
    tit = re.sub(r"\s+", " ", meta.get("titulo") or "").strip()
    if tit:
        antes = re.split(r"[:?!]", tit)[0].strip()
        if 1 <= len(antes.split()) <= 4:
            out.append(antes)
    vistos, final = set(), []
    for x in out:
        k = F.sem_acento(x).lower()
        if x and k not in vistos:
            vistos.add(k)
            final.append(x)
    return final[:6]


def prompt_sugestoes(meta: dict) -> str:
    narr = " ".join(meta.get("narracao") or [])[:900]
    try:
        import fabrica_ia as IA
        guia = IA.trocas_guia_texto("CAPA")
    except Exception:  # noqa: BLE001
        guia = ""
    num = numero_forte(meta) if meta.get("cenas") else ""
    if meta.get("modo") == "historias":           # 3.5: a capa de uma história não conta o fim e não usa número
        return (
            "Você cria TEXTOS DE CAPA (thumbnail) para HISTÓRIAS animadas curtas, em português do Brasil.\n\n" + guia +
            f"Título da história: {meta.get('titulo', '')}\n"
            + (f"Protagonista: {meta.get('protagonista')}\n" if meta.get("protagonista") else "")
            + f"A história (resumo): {narr}\n\n"
            "Escreva 6 opções de texto para a capa. Regras:\n"
            "- de 2 a 4 palavras cada (no máximo umas 20 letras);\n"
            "- dá vontade de saber o fim, SEM contar o fim; fala do personagem, do problema ou do objeto da "
            "história;\n"
            "- completa o título sem repetir as palavras dele;\n"
            "- nada de números, de \"vezes\" e de \"anos\"; nada genérico que serviria para qualquer história;\n"
            "- marque UMA palavra (a mais forte) entre *asteriscos*;\n"
            "- sem emojis, sem hashtags e sem aspas.\n"
            "Exemplos do jeito: \"Ele não *desistiu*\", \"O plano do *Rex*\", \"A receita *perdida*\".\n\n"
            'Responda só com JSON: ["texto 1", "texto 2", ...]'
        )
    return (
        "Você cria TEXTOS DE CAPA (thumbnail) para vídeos curtos, em português do Brasil.\n\n" + guia +
        f"Título do vídeo: {meta.get('titulo', '')}\n"
        + (f"Série: {meta.get('serie')}\n" if meta.get("serie") else "")
        + (f"Número mais forte do vídeo: {num}\n" if num else "")
        + f"Narração (resumo): {narr}\n\n"
        "Escreva 6 opções de texto para a capa. Regras:\n"
        "- de 2 a 4 palavras cada (no máximo umas 20 letras);\n"
        "- completa o título sem repetir as palavras dele: título e capa contam uma história só;\n"
        "- cita o assunto do vídeo ou o número mais forte (com o dono certo, sem exagero);\n"
        "- só promete o que aparece mesmo no vídeo; nada genérico que serviria para qualquer vídeo;\n"
        "- marque UMA palavra (a mais forte) entre *asteriscos*;\n"
        "- sem emojis, sem hashtags e sem aspas.\n\n"
        'Responda só com JSON: ["texto 1", "texto 2", ...]'
    )


def sugestoes_ia(meta: dict, cfg: F.Cfg) -> list[str]:
    import fabrica_ia as IA
    resp = IA.chamar_ia(prompt_sugestoes(meta), cfg, json_saida=True, max_tokens=600)
    dados = IA._bloco_json(resp)
    if isinstance(dados, dict):
        dados = next((v for v in dados.values() if isinstance(v, list)), [])
    if not isinstance(dados, list):
        dados = [li.strip(" -•\"'0123456789.)") for li in resp.splitlines() if li.strip()]
    out = []
    for x in dados:
        s = re.sub(r"\s+", " ", F.remover_emojis(str(x))).strip().strip("\"'“”")
        if 1 <= len(s.split()) <= 5 and len(s) <= 34:
            out.append(s)
    return out[:6]


# ---------------------------------------------------------------- desenho
def _fonte(op: dict, cfg: F.Cfg | None = None) -> Path | None:
    cfg = cfg or F.carregar_cfg()
    pedida = str(op.get("fonte") or "auto")
    if pedida != "auto":
        cfg.cp.set("estilo", "fonte", pedida)
    return F.achar_fonte(cfg)


def _abrir_fonte(p: Path | None, tam: float):
    from PIL import ImageFont
    try:
        return ImageFont.truetype(str(p), max(8, int(tam))) if p else ImageFont.load_default(max(8, int(tam)))
    except Exception:  # noqa: BLE001
        return ImageFont.load_default()


def _melhor_quebra(palavras: list[tuple[str, bool]], fonte_p: Path | None, larg_max: float, alt_max: float,
                   max_linhas: int, entrelinha: float) -> tuple[list[list[tuple[str, bool]]], int]:
    """Testa todas as formas de quebrar as palavras em linhas e fica com a que deixa a letra MAIOR."""
    ref = _abrir_fonte(fonte_p, 100)
    esp = ref.getlength(" ")
    larg = [ref.getlength(w) for w, _m in palavras]
    n = len(palavras)
    melhor, melhor_tam, melhor_nota = [palavras], 10.0, 0.0
    if n == 0:
        return [], 10
    limite = min(n - 1, 11)
    for mascara in range(1 << limite):
        cortes = [i + 1 for i in range(limite) if mascara >> i & 1]
        if len(cortes) + 1 > max_linhas:
            continue
        linhas, a = [], 0
        for c in cortes + [n]:
            linhas.append((a, c))
            a = c
        ws = [sum(larg[i:j]) + esp * (j - i - 1) for i, j in linhas]
        w100 = max(ws)
        tam = min(larg_max / max(1.0, w100) * 100, alt_max / (len(linhas) * entrelinha))
        nota = tam * (1.0 - 0.035 * (len(linhas) - 1))       # menos linhas é melhor, se der quase o mesmo tamanho
        for (i, j), w in zip(linhas, ws):
            if j - i == 1 and len(palavras[i][0]) <= 3 and len(linhas) > 1:
                nota *= 0.80                                  # "A" ou "DE" sozinho numa linha fica feio
            elif w < 0.38 * w100:
                nota *= 0.92                                  # linha muito mais curta que as outras
        if nota > melhor_nota:
            melhor_nota, melhor_tam = nota, tam
            melhor = [palavras[i:j] for i, j in linhas]
    return melhor, int(melhor_tam)


def _recorte(im, tw: int, th: int, zoom: float, fx: float, fy: float):
    """Recorta a imagem no formato da capa (cobrindo tudo), com zoom e ponto de foco."""
    from PIL import Image
    sw, sh = im.size
    alvo = tw / th
    if sw / sh > alvo:
        ch, cw = sh, sh * alvo
    else:
        cw, ch = sw, sw / alvo
    cw, ch = cw / zoom, ch / zoom
    cx = min(max(fx * sw, cw / 2), sw - cw / 2)
    cy = min(max(fy * sh, ch / 2), sh - ch / 2)
    caixa = (int(round(cx - cw / 2)), int(round(cy - ch / 2)), int(round(cx + cw / 2)), int(round(cy + ch / 2)))
    return im.crop(caixa).resize((tw, th), Image.LANCZOS)


def _fundo_vazio(tw: int, th: int):
    from PIL import Image, ImageDraw
    im = Image.new("RGB", (tw, th))
    d = ImageDraw.Draw(im)
    for y in range(th):
        t = y / th
        d.line([(0, y), (tw, y)], fill=(int(30 + 20 * t), int(22 + 10 * t), int(34 + 14 * t)))
    return im


def desenhar(op: dict, fundo_p: Path | None, escala: float = 1.0, cfg: F.Cfg | None = None):
    """Desenha a capa. escala < 1 para a prévia (mesmo desenho, menor)."""
    from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter, ImageOps
    o = normalizar(op)
    TW, TH = FORMATOS[o["formato"]]
    tw, th = max(16, int(TW * escala)), max(16, int(TH * escala))
    s = tw / TW                                            # tudo é desenhado em unidades da capa grande
    vertical = o["formato"] == "vertical"
    cor = F.cor_rgb(o["cor"])
    acento = F.ACENTO
    # ---- fundo
    if fundo_p and fundo_p.exists():
        Image.MAX_IMAGE_PIXELS = None
        with Image.open(fundo_p) as im0:
            src = ImageOps.exif_transpose(im0).convert("RGB")
        bg = _recorte(src, tw, th, o["zoom"], o["fx"], o["fy"])
    else:
        bg = _fundo_vazio(tw, th)
    if o["realce"]:
        bg = ImageEnhance.Sharpness(ImageEnhance.Color(ImageEnhance.Contrast(bg).enhance(1.14)).enhance(1.16)).enhance(1.25)
    escurece = o["escurecer"] / 100
    estilo = o["estilo"]
    if estilo == "desenho":                                # 2.2: o letreiro do desenho animado
        return _capa_desenho(bg, o, s, tw, th, vertical, cor, _fonte(o, cfg))
    if estilo == "misterio":
        bg = ImageEnhance.Color(bg).enhance(0.75)
        escurece = min(0.9, escurece + 0.12)
    bg = ImageEnhance.Brightness(bg).enhance(1 - 0.55 * escurece)
    # vinheta
    vin = ImageOps.invert(Image.radial_gradient("L").resize((tw, th))).filter(ImageFilter.GaussianBlur(max(2, tw // 18)))
    forca = 1.25 if estilo == "misterio" else 1.6
    bg = Image.composite(bg, Image.new("RGB", (tw, th)), vin.point(lambda v: min(255, int(v * forca))))
    # ---- texto: onde e de que tamanho
    palavras = palavras_marcadas(o["texto"].upper() if o["maiusculas"] else o["texto"])
    fonte_p = _fonte(o, cfg)
    pos = o["posicao"]
    if pos == "auto":
        pos = {"impacto": "baixo", "faixa": "meio", "misterio": "topo", "contraste": "topo"}[estilo]
    if vertical:
        larg_max, alt_max, max_linhas = 920, 640, 4
        topo_area, base_area = 300, 1600                   # dentro do recorte 3:4 do perfil (1440 px no meio)
    else:
        larg_max, alt_max, max_linhas = 1120, 430, 3
        topo_area, base_area = 70, 650
        if estilo == "contraste":                          # o texto fica no painel preto da esquerda
            larg_max, alt_max, max_linhas = 600, 470, 4
    entrel = 1.0
    if o["linhas"]:
        max_linhas = min(max_linhas, o["linhas"])
    linhas, tam = _melhor_quebra(palavras, fonte_p, larg_max, alt_max, max_linhas, entrel)
    tam = int(min(tam, 260 if vertical else 200) * o["tamanho"] / 100)
    tam = max(28, tam)
    f = _abrir_fonte(fonte_p, tam * s)
    asc, desc = f.getmetrics()
    alt_linha = (asc + desc) * 0.92
    esp = f.getlength(" ")
    largs = [sum(f.getlength(w) for w, _m in ln) + esp * (len(ln) - 1) for ln in linhas]
    # se a letra aumentada passar da largura, encolhe
    while largs and max(largs) > larg_max * s * 1.02 and tam > 28:
        tam = int(tam * 0.94)
        f = _abrir_fonte(fonte_p, tam * s)
        asc, desc = f.getmetrics()
        alt_linha = (asc + desc) * 0.92
        esp = f.getlength(" ")
        largs = [sum(f.getlength(w) for w, _m in ln) + esp * (len(ln) - 1) for ln in linhas]
    bloco_h = alt_linha * len(linhas)
    selo = (o["selo"] or "").strip().upper() if o["selo_on"] else ""
    fs = _abrir_fonte(fonte_p, (40 if vertical else 30) * s)
    selo_h = (fs.getmetrics()[0] + fs.getmetrics()[1] + 26 * s) if selo else 0
    vao = 22 * s if selo else 0
    total_h = bloco_h + selo_h + vao
    if pos == "topo":
        y0 = topo_area * s
    elif pos == "meio":
        y0 = (th - total_h) / 2
    else:
        y0 = base_area * s - total_h
    if not vertical and estilo == "contraste":
        y0 = (th - total_h) / 2
    # ---- fundo que ajuda a ler (gradiente do lado do texto / painel / faixas)
    camada = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
    if estilo == "contraste":
        if vertical:
            corte = int(y0 + total_h + 60 * s) if pos != "baixo" else int(y0 - 60 * s)
            painel = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
            dp = ImageDraw.Draw(painel)
            if pos != "baixo":
                dp.rectangle([0, 0, tw, corte], fill=(8, 7, 10, 255))
                dp.rectangle([0, corte, tw, corte + max(2, int(8 * s))], fill=cor + (255,))
            else:
                dp.rectangle([0, corte, tw, th], fill=(8, 7, 10, 255))
                dp.rectangle([0, corte - max(2, int(8 * s)), tw, corte], fill=cor + (255,))
            camada.alpha_composite(painel)
        else:
            painel = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
            dp = ImageDraw.Draw(painel)
            dp.rectangle([0, 0, int(tw * 0.56), th], fill=(8, 7, 10, 255))
            dp.rectangle([int(tw * 0.56), 0, int(tw * 0.56) + max(2, int(8 * s)), th], fill=cor + (255,))
            camada.alpha_composite(painel)
    else:
        grad = Image.new("L", (1, 256))
        for i in range(256):
            grad.putpixel((0, i), int(255 * (i / 255) ** 1.6))
        grad = grad.resize((tw, th))
        if pos == "topo":
            grad = ImageOps.flip(grad)
        elif pos == "meio":
            meio = Image.new("L", (1, 256))
            for i in range(256):
                meio.putpixel((0, i), int(255 * max(0.0, 1 - abs(i / 255 - 0.5) * 2.2) ** 0.8))
            grad = meio.resize((tw, th))
        opac = 0.78 if estilo == "misterio" else 0.62
        sombra = Image.new("RGBA", (tw, th), (0, 0, 0, 255))
        sombra.putalpha(grad.point(lambda v: int(v * opac)))
        camada.alpha_composite(sombra)
    if estilo == "misterio":                                # brilho colorido atrás do texto
        brilho = Image.new("L", (tw, th), 0)
        db = ImageDraw.Draw(brilho)
        cy = y0 + total_h / 2
        db.ellipse([tw * 0.05, cy - total_h * 0.9, tw * 0.95, cy + total_h * 0.9], fill=110)
        brilho = brilho.filter(ImageFilter.GaussianBlur(int(90 * s)))
        tinta = Image.new("RGBA", (tw, th), acento + (0,))
        tinta.putalpha(brilho)
        camada.alpha_composite(tinta)
    img = bg.convert("RGBA")
    img.alpha_composite(camada)
    # ---- marcador (círculo / seta) — por baixo do texto
    if o["marcador"] != "nenhum":
        _marcador(img, o, s, cor if estilo != "faixa" else acento, (y0, y0 + total_h))
    # ---- selo da série
    y = y0
    if selo:
        lw = fs.getlength(selo)
        a_s, d_s = fs.getmetrics()
        bx0, bx1 = tw / 2 - lw / 2 - 22 * s, tw / 2 + lw / 2 + 22 * s
        if not vertical and estilo == "contraste":
            bx0, bx1 = 60 * s, 60 * s + lw + 44 * s
        d = ImageDraw.Draw(img)
        fundo_selo = (cor if estilo == "faixa" else acento) + (255,)
        tinta_selo = (12, 12, 12) if (estilo == "faixa" and F._luminancia(cor) > 140) else (255, 255, 255)
        d.rounded_rectangle([bx0, y, bx1, y + selo_h - 4 * s], radius=int(10 * s), fill=fundo_selo)
        d.text(FTX.origem_centrada(selo, fs, (bx0 + bx1) / 2, y + (selo_h - 4 * s) / 2), selo, font=fs,
               fill=tinta_selo, anchor="la")             # 3.3: no meio da faixa pela tinta
        y += selo_h + vao
    # ---- texto
    _texto(img, linhas, f, largs, alt_linha, asc, y, o, s, cor, acento, vertical)
    return img.convert("RGB")


def _capa_desenho(bg, o: dict, s: float, tw: int, th: int, vertical: bool, cor: tuple, fonte_p: Path | None):
    """2.2: capa no estilo do desenho: o fundo quase sem escurecer e o texto em letreiro 3D (contorno grosso,
    bloco colorido e brilho), como o título do começo dos vídeos animados."""
    from PIL import Image, ImageEnhance, ImageFilter, ImageOps
    import fabrica_letreiro as FLT
    esc = o["escurecer"] / 100
    if esc > 0:
        bg = ImageEnhance.Brightness(bg).enhance(1 - 0.5 * esc)
    vin = ImageOps.invert(Image.radial_gradient("L").resize((tw, th))).filter(ImageFilter.GaussianBlur(max(2, tw // 18)))
    bg = Image.composite(bg, Image.new("RGB", (tw, th)), vin.point(lambda v: min(255, int(v * 2.6))))
    img = bg.convert("RGBA")
    palavras = palavras_marcadas(o["texto"].upper() if o["maiusculas"] else o["texto"])
    if vertical:
        larg_max, alt_max, max_linhas, topo, base = 900, 560, 4, 300, 1600
    else:
        larg_max, alt_max, max_linhas, topo, base = 1100, 400, 3, 60, 660
    if o["linhas"]:
        max_linhas = min(max_linhas, o["linhas"])
    linhas, tam = _melhor_quebra(palavras, fonte_p, larg_max * 0.9, alt_max * 0.85, max_linhas, 1.0)
    if linhas and not any(m for ln in linhas for _w, m in ln) and len(linhas) > 1:
        linhas = linhas[:-1] + [[(w, True) for w, _m in linhas[-1]]]       # sem marcação: a última linha brilha
    tam = int(min(tam, 220 if vertical else 170) * o["tamanho"] / 100 * s)
    tit = FLT.letreiro(linhas, str(fonte_p or ""), max(16, tam), cor)
    k = min(1.0, larg_max * s / max(1, tit.width), alt_max * s / max(1, tit.height))
    if k < 1:
        tit = tit.resize((max(1, int(tit.width * k)), max(1, int(tit.height * k))), Image.LANCZOS)
    selo = (o["selo"] or "").strip().upper() if o["selo_on"] else ""
    pil = FLT._pilula(selo, str(fonte_p or ""), int((40 if vertical else 30) * s), F.ACENTO) if selo else None
    total = tit.height + (pil.height + 12 * s if pil is not None else 0)
    pos = o["posicao"] if o["posicao"] != "auto" else "topo"
    if pos == "topo":
        y = topo * s
    elif pos == "meio":
        y = (th - total) / 2
    else:
        y = base * s - total
    if o["marcador"] != "nenhum":
        _marcador(img, o, s, cor, (y, y + total))
    if pil is not None:
        img.alpha_composite(pil, (int(tw / 2 - pil.width / 2), int(y)))
        y += pil.height + 12 * s
    img.alpha_composite(tit, (int(tw / 2 - tit.width / 2), int(y)))
    return img.convert("RGB")


def _texto(img, linhas, f, largs, alt_linha, asc, y, o, s, cor, acento, vertical) -> None:
    from PIL import Image, ImageDraw, ImageFilter
    tw, th = img.size
    estilo = o["estilo"]
    esp = f.getlength(" ")
    tam = f.size
    borda = max(2, int(tam * 0.085))
    alinhado_esq = (not vertical and estilo == "contraste")
    xs = []
    for li, ln in enumerate(linhas):
        x = 60 * s if alinhado_esq else tw / 2 - largs[li] / 2
        xs.append(x)
    texto_l = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(texto_l)
    if estilo == "faixa":
        inc = -2.5
        for li, ln in enumerate(linhas):
            yl = y + li * alt_linha
            pad = tam * 0.16
            x = xs[li]
            for w, marcado in ln:
                lw = f.getlength(w)
                caixa = cor if marcado else (14, 12, 16)
                d.rectangle([x - pad, yl - pad * 0.35, x + lw + pad, yl + alt_linha - pad * 0.2], fill=caixa + (255,))
                x += lw + esp
            x = xs[li]
            for w, marcado in ln:
                tinta = (12, 12, 12) if (marcado and F._luminancia(cor) > 140) else (255, 255, 255)
                d.text((x, yl + alt_linha * 0.06), w, font=f, fill=tinta + (255,))
                x += f.getlength(w) + esp
        texto_l = texto_l.rotate(inc, resample=Image.BICUBIC, center=(tw / 2, y + alt_linha * len(linhas) / 2))
        sombra = texto_l.split()[3].filter(ImageFilter.GaussianBlur(int(16 * s)))
        img.alpha_composite(Image.merge("RGBA", [Image.new("L", img.size, 0)] * 3 + [sombra.point(lambda v: v * 0.7)]))
        img.alpha_composite(texto_l)
        return
    # contorno, sombra e brilho
    for li, ln in enumerate(linhas):
        yl = y + li * alt_linha
        x = xs[li]
        for w, marcado in ln:
            tinta = cor if marcado else (255, 255, 255)
            d.text((x, yl), w, font=f, fill=tinta + (255,), stroke_width=borda, stroke_fill=(0, 0, 0, 255))
            x += f.getlength(w) + esp
    alfa = texto_l.split()[3]
    if o["brilho"]:
        tom = acento if estilo == "misterio" else (0, 0, 0)
        brilho = alfa.filter(ImageFilter.GaussianBlur(int(26 * s)))
        camada = Image.new("RGBA", img.size, tom + (0,))
        camada.putalpha(brilho.point(lambda v: min(255, int(v * (1.4 if estilo == "misterio" else 1.1)))))
        img.alpha_composite(camada)
    sombra = alfa.filter(ImageFilter.GaussianBlur(int(10 * s)))
    deslocada = Image.new("L", img.size, 0)
    deslocada.paste(sombra, (int(6 * s), int(10 * s)))
    img.alpha_composite(Image.merge("RGBA", [Image.new("L", img.size, 0)] * 3 + [deslocada.point(lambda v: int(v * 0.8))]))
    img.alpha_composite(texto_l)


def _marcador(img, o, s, cor, faixa_texto) -> None:
    from PIL import Image, ImageDraw, ImageFilter
    tw, th = img.size
    cx, cy = o["mx"] * tw, o["my"] * th
    camada = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(camada)
    larg = max(4, int(16 * s))
    if o["marcador"] == "circulo":
        r = 0.13 * min(tw, th) * (1.5 if o["formato"] == "youtube" else 1.0)
        d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=cor + (255,), width=larg)
    else:
        # seta vinda do lado do texto, apontando para o ponto
        y_txt = (faixa_texto[0] + faixa_texto[1]) / 2
        ang = math.atan2(cy - y_txt, (cx - tw / 2) if abs(cx - tw / 2) > 1 else 1)
        comp = 0.22 * min(tw, th) * (1.4 if o["formato"] == "youtube" else 1.0)
        x0, y0 = cx - math.cos(ang) * comp, cy - math.sin(ang) * comp
        ponta = 0.06 * min(tw, th) * (1.3 if o["formato"] == "youtube" else 1.0)
        bx, by = cx - math.cos(ang) * ponta, cy - math.sin(ang) * ponta
        d.line([(x0, y0), (bx, by)], fill=cor + (255,), width=larg + 4)
        ex, ey = -math.sin(ang) * ponta * 0.75, math.cos(ang) * ponta * 0.75
        d.polygon([(cx, cy), (bx + ex, by + ey), (bx - ex, by - ey)], fill=cor + (255,))
    alfa = camada.split()[3]
    sombra = Image.new("RGBA", img.size, (0, 0, 0, 0))
    sombra.putalpha(alfa.filter(ImageFilter.GaussianBlur(int(12 * s))).point(lambda v: int(v * 0.9)))
    img.alpha_composite(sombra)
    brilho = Image.new("RGBA", img.size, cor + (0,))
    brilho.putalpha(alfa.filter(ImageFilter.GaussianBlur(int(18 * s))).point(lambda v: int(v * 0.6)))
    img.alpha_composite(brilho)
    img.alpha_composite(camada)


# ---------------------------------------------------------------- salvar / automática
def op_salva(nome: str, formato: str = "vertical") -> dict | None:
    return _ler_json(pasta_video(nome) / f"op_{formato}.json", None)


def salvar(nome: str, op: dict, pasta: Path | None = None) -> Path:
    """Grava a thumb em prontos/thumbs (ou na `pasta` dada)."""
    o = normalizar(op)
    fundo = arquivo_fundo(nome, o["fundo"]) if o["fundo"] else None
    im = desenhar(o, fundo)
    destino = (pasta / f"{Path(str(nome)).name}{SUFIXO[o['formato']]}") if pasta else \
        F.destino_pronto(nome, SUFIXO[o["formato"]])
    tmp = destino.with_name(destino.stem + ".tmp.jpg")
    im.save(tmp, "JPEG", quality=93, optimize=True)
    try:
        F._substituir(tmp, destino)
    except PermissionError:
        tmp.unlink(missing_ok=True)
        raise F.ErroUsuario(f"não consegui gravar {destino.name}: feche a imagem se ela estiver aberta em outro "
                            "programa e salve de novo.")
    (pasta_video(nome) / f"op_{o['formato']}.json").write_text(json.dumps(o, ensure_ascii=False), encoding="utf-8")
    if o["estilo"] != "desenho":                          # o estilo do desenho é só dos vídeos animados
        (pasta_base() / "_padrao.json").write_text(json.dumps({k: o[k] for k in CAMPOS_ESTILO}, ensure_ascii=False),
                                                   encoding="utf-8")
    return destino


def op_inicial(nome: str, video: Path | None, formato: str = "vertical") -> tuple[dict, list[dict], dict]:
    """O que a aba Thumbs mostra ao abrir um vídeo: a capa salva antes ou uma sugestão no seu estilo."""
    desenho = garantir_fundo_desenho(nome)                # 2.2: vídeo animado (mesmo os feitos antes)
    meta = meta_do_video(nome)
    if desenho:
        meta["desenho"] = True
    lista = fundos(nome, video)
    salva = op_salva(nome, formato)
    if salva and (not salva.get("fundo") or any(x["id"] == salva["fundo"] for x in lista)):
        return normalizar(salva), lista, meta
    o = _op_automatica(nome, meta, lista, formato, textos_capa(meta, usar_ia=False)[0])
    return normalizar(o), lista, meta


def _op_automatica(nome: str, meta: dict, lista: list[dict], formato: str, texto: str, fundo: str = "") -> dict:
    """3.3: a capa em série do canal: o seu estilo (fatos) ou o do desenho (animados), o texto em até 2 linhas e o
    fundo que mostra o assunto."""
    o = {**estilo_padrao(), "formato": formato, "texto": texto, "selo": meta.get("serie") or "", "linhas": 2}
    o["fundo"] = fundo or melhor_fundo(nome, lista, meta)
    if meta.get("desenho"):                               # 2.2: vídeo animado: estilo do desenho
        o.update(estilo="desenho", posicao="auto", escurecer=0, realce=False, marcador="nenhum", zoom=1.0,
                 fx=0.5, fy=0.5)
        if not fundo and any(x["id"] == "limpo_00.jpg" for x in lista):
            o["fundo"] = "limpo_00.jpg"
    if formato == "youtube":
        o["fy"] = 0.42
    return o


def automatica(r: F.Roteiro, video: Path, cfg: F.Cfg, avisos: list | None = None) -> Path:
    """Capa vertical feita sozinha no fim da produção (no estilo que você usou por último).
    3.3 (itens 3 e 36): o fundo mostra o assunto e o texto completa o título (com a IA, quando ligada). Saem 3
    capas para o "Testar e comparar" (capa, capa2 e capa3) e a do YouTube (horizontal), com as mesmas regras.
    Se o texto não cita o assunto e o fundo não mostra o assunto, tenta o próximo e anota no registro."""
    guardar_meta(r)
    lista = fundos(r.nome, None)                          # só os limpos (os do vídeo têm legenda)
    meta = meta_do_video(r.nome)
    if e_desenho(r):
        meta["desenho"] = True
    textos = textos_capa(meta, cfg, avisos=avisos)
    ranque = fundos_por_relevancia(r.nome, lista, meta)
    if meta.get("desenho") and any(x["id"] == "limpo_00.jpg" for x in lista):
        ranque = [("limpo_00.jpg", 99.0)] + [x for x in ranque if x[0] != "limpo_00.jpg"]
    fundos_ok = [f for f, n in ranque if n > -5] or [f for f, _n in ranque] or [""]
    # a capa principal: texto que cita o assunto OU fundo que mostra o assunto
    escolha = None
    for t in textos:
        for f in fundos_ok[:3]:
            mostra = f == "limpo_00.jpg" or nota_relevancia(meta, f) >= 2.0
            if cita_assunto(t, meta) or mostra:
                escolha = (t, f)
                break
        if escolha:
            break
    if escolha is None:
        escolha = (textos[0], fundos_ok[0])
        if avisos is not None:
            avisos.append("capa: nenhum texto cita o assunto e nenhum quadro mostra o assunto; usei o melhor que tinha")
    elif escolha != (textos[0], fundos_ok[0]) and avisos is not None:
        avisos.append(f"capa: o 1º texto/fundo não mostrava o assunto; usei \"{escolha[0].replace('*', '')}\"")
    variacoes: list[tuple[str, str, dict]] = [(escolha[0], escolha[1], {})]
    outros_fundos = [f for f in fundos_ok if f not in (escolha[1], "limpo_00s.jpg")]
    for t in textos:                                      # as outras 2: outro texto (e outro fundo, se tiver)
        if len(variacoes) >= 3:
            break
        if t == escolha[0]:
            continue
        f = outros_fundos[(len(variacoes) - 1) % len(outros_fundos)] if outros_fundos and not meta.get("desenho") \
            else escolha[1]
        variacoes.append((t, f, {}))
    for f in outros_fundos:                               # faltou texto: o mesmo texto em outro fundo
        if len(variacoes) >= 3:
            break
        if not any(v[1] == f for v in variacoes):
            variacoes.append((escolha[0], f, {}))
    jeitos = [{"posicao": "meio"}, {"posicao": "baixo"}] if meta.get("desenho") else \
        [{"estilo": "faixa", "posicao": "meio"}, {"estilo": "contraste", "posicao": "topo"}]
    while len(variacoes) < 3 and jeitos:                  # ainda faltou: o mesmo texto noutro jeito
        variacoes.append((escolha[0], escolha[1], jeitos.pop(0)))
    extras = cfg.b("post", "capas_extras", False)        # 3.4 (itens 4 e 8): por padrão, UMA capa vertical
    gravar = variacoes if extras else variacoes[:1]
    sem_selo = any(x["id"] == "limpo_00s.jpg" for x in lista)
    principal = None
    for i, (t, f, extra) in enumerate(gravar):
        if f == "limpo_00.jpg" and sem_selo and re.search(r"\d", t):
            f = "limpo_00s.jpg"                            # o número já está no texto: o selo sairia repetido
        o = normalizar({**_op_automatica(r.nome, meta, lista, "vertical", t, f), **extra})
        im = desenhar(o, arquivo_fundo(r.nome, o["fundo"]) if o["fundo"] else None, cfg=cfg)
        suf = SUFIXO["vertical"] if i == 0 else f"_capa{i + 1}.jpg"
        destino = F.destino_pronto(video.stem, suf)
        im.save(destino, "JPEG", quality=92, optimize=True)
        if i == 0:
            principal = destino
            (pasta_video(r.nome) / "op_vertical.json").write_text(json.dumps(o, ensure_ascii=False), encoding="utf-8")
            try:                                          # a do YouTube (horizontal), com as mesmas regras
                if not cfg.b("post", "thumb_youtube", False):  # 3.4: desligada (os Shorts não usam)
                    raise StopIteration
                oy = normalizar(_op_automatica(r.nome, meta, lista, "youtube", t, f))
                imy = desenhar(oy, arquivo_fundo(r.nome, oy["fundo"]) if oy["fundo"] else None, cfg=cfg)
                imy.save(F.destino_pronto(video.stem, SUFIXO["youtube"]), "JPEG", quality=92, optimize=True)
            except Exception:  # noqa: BLE001
                pass
    try:
        (pasta_video(r.nome) / "capas.json").write_text(json.dumps(
            [{"texto": t, "fundo": f, **extra} for t, f, extra in variacoes], ensure_ascii=False), encoding="utf-8")
    except OSError:
        pass
    return principal or F.destino_pronto(video.stem, SUFIXO["vertical"])


def limpar_orfaos(pasta_prontos: Path) -> None:
    """Apaga os quadros guardados de vídeos que não existem mais (para o _cache não crescer à toa)."""
    try:
        vivos = {F.slug(p.stem) for p in F.videos_prontos(pasta_prontos)}
        if not vivos:
            return
        for d in pasta_base().iterdir():
            if d.is_dir() and d.name not in vivos and time.time() - d.stat().st_mtime > 7 * 86400:
                shutil.rmtree(d, ignore_errors=True)
    except Exception:  # noqa: BLE001
        pass
