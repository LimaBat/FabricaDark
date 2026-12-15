#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
==================================================================
  FÁBRICA DARK — imagens melhores (v1.8)
  - "> jogo: Nome do jogo | o que mostrar": prints oficiais do jogo (loja Steam, sem chave). O nome
    tem que bater certinho (GTA VI não vira GTA V).
  - A IA olha as fotos achadas e dá uma nota de 0 a 10 para "isso mostra o que a frase fala?"
    (Gemini, com a chave grátis do AI Studio). As que não mostram são descartadas.
  - Ilustrações por IA: Cloudflare Workers AI (FLUX, grátis ~170 por dia com conta),
    Pollinations (grátis e lento) ou Gemini (pago, ~US$ 0,03 por imagem).
==================================================================
"""
from __future__ import annotations

import base64
import io
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

import fabrica as F

# ============================================================================= JOGOS (Steam)
_ROMANOS = {"i": "1", "ii": "2", "iii": "3", "iv": "4", "v": "5", "vi": "6", "vii": "7", "viii": "8", "ix": "9",
            "x": "10", "xi": "11", "xii": "12"}
_SIGLAS = {"gta": "grand theft auto", "rdr": "red dead redemption", "cod": "call of duty", "cs": "counter strike",
           "csgo": "counter strike global offensive", "cs2": "counter strike 2", "nfs": "need for speed",
           "re": "resident evil", "gow": "god of war", "tlou": "the last of us", "botw": "breath of the wild",
           "pes": "pro evolution soccer", "fifa": "fifa", "ac": "assassins creed", "mk": "mortal kombat"}
_SOBRAS_NOME = {"the", "edition", "remastered", "definitive", "legacy", "enhanced", "complete", "goty", "deluxe",
                "game", "of", "year", "standard", "ultimate", "premium", "gold", "collection", "remake", "hd",
                "directors", "cut", "version", "pc", "online", "anniversary", "classic", "o", "a", "de", "do", "da"}


def _toks_jogo(nome: str) -> list[str]:
    s = F.sem_acento(nome or "").lower().replace("&", " and ")
    s = re.sub(r"['’]", "", s)
    s = re.sub(r"[^a-z0-9]+", " ", s)
    toks: list[str] = []
    for w in s.split():
        if w in _SIGLAS:
            toks += _SIGLAS[w].split()
        elif w in _ROMANOS:
            toks.append(_ROMANOS[w])
        else:
            m = re.match(r"^([a-z]+)(\d+)$", w)          # "gta5" -> grand theft auto 5
            if m and m.group(1) in _SIGLAS:
                toks += _SIGLAS[m.group(1)].split() + [m.group(2)]
            else:
                toks.append(w)
    return toks


def mesmo_jogo(pedido: str, candidato: str) -> float:
    """0 = não é o jogo pedido. Quanto maior, mais parecido (todas as palavras do pedido precisam estar no
    nome da loja, inclusive os números: 'GTA VI' nunca vira 'Grand Theft Auto V')."""
    a = [t for t in _toks_jogo(pedido) if t not in _SOBRAS_NOME]
    b = _toks_jogo(candidato)
    if not a:
        return 0.0
    sb = set(b)
    if not all(t in sb for t in a):
        return 0.0
    nums_a = {t for t in a if t.isdigit()}
    nums_b = {t for t in b if t.isdigit()}
    if nums_b - nums_a and not nums_a:           # pediu "Grand Theft Auto" e a loja tem "... V": aceita, com nota menor
        return 0.4
    if nums_a != nums_b and nums_b - nums_a:
        return 0.0
    extras = [t for t in b if t not in set(a) and t not in _SOBRAS_NOME]
    return 1.0 / (1 + len(extras))


def _steam_json(url: str) -> Any:
    return F.http_json(url, {"Accept-Language": "en"}, timeout=25)


def achar_jogo_steam(nome: str) -> dict | None:
    """{id, nome} do jogo na Steam ou None (não existe lá ou o nome não bate)."""
    nome = re.sub(r"\s+", " ", nome or "").strip()
    if not nome:
        return None

    def busca() -> list[dict]:
        url = "https://store.steampowered.com/api/storesearch/?" + urllib.parse.urlencode(
            {"term": nome, "l": "english", "cc": "US"})
        d = _steam_json(url) or {}
        return [{"id": it.get("id"), "nome": it.get("name", "")} for it in d.get("items", [])
                if it.get("id") and (it.get("type") in (None, "app"))]
    try:
        itens = F._cache_busca("steam_busca", nome, busca, 24 * 14)
    except Exception:  # noqa: BLE001
        return None
    nota_max, melhor = 0.0, None
    for it in itens:
        nota = mesmo_jogo(nome, it["nome"])
        if nota > nota_max:
            nota_max, melhor = nota, it
    palavras = len([t for t in _toks_jogo(nome) if t not in _SOBRAS_NOME])
    if nota_max >= 0.99 or (nota_max >= 0.5 and palavras >= 3):   # "Minecraft" não vira "Minecraft Dungeons"
        return melhor
    return None


def buscar_steam(termos: str) -> list[dict]:
    """Prints (e o trailer, se houver mp4) de um jogo: itens no formato das outras fontes da Fábrica."""
    nome = termos.split("|")[0].strip()
    jogo = achar_jogo_steam(nome)
    if not jogo:
        return []

    def detalhes() -> dict:
        url = "https://store.steampowered.com/api/appdetails?" + urllib.parse.urlencode(
            {"appids": jogo["id"], "l": "english"})
        d = _steam_json(url) or {}
        info = (d.get(str(jogo["id"])) or {})
        return info.get("data") or {} if info.get("success") else {}
    try:
        dados = F._cache_busca("steam_app", str(jogo["id"]), detalhes, 24 * 14)
    except Exception:  # noqa: BLE001
        return []
    if not dados:
        return []
    dono = ", ".join((dados.get("developers") or [])[:1] + [p for p in (dados.get("publishers") or [])[:1]
                                                             if p not in (dados.get("developers") or [])])
    nome_loja = dados.get("name") or jogo["nome"]
    credito = f"Imagem do jogo {nome_loja} (© {dono or 'dona do jogo'}) — loja Steam, uso como referência"
    itens = []
    for sc in dados.get("screenshots") or []:
        url = sc.get("path_full")
        if url:
            itens.append({"id": f"steam-{jogo['id']}-{sc.get('id')}", "url": url.split("?")[0], "tipo": "img",
                          "previa": (sc.get("path_thumbnail") or url).split("?")[0], "credito": credito})
    for mv in dados.get("movies") or []:
        mp4 = (mv.get("mp4") or {}).get("max") or (mv.get("mp4") or {}).get("480")
        if mp4:
            itens.append({"id": f"steam-{jogo['id']}-mv{mv.get('id')}", "url": mp4.split("?")[0], "tipo": "vid",
                          "previa": (mv.get("thumbnail") or "").split("?")[0], "credito": credito.replace("Imagem", "Trailer")})
    if not itens and dados.get("header_image"):
        itens.append({"id": f"steam-{jogo['id']}-capa", "url": dados["header_image"].split("?")[0], "tipo": "img",
                      "previa": dados["header_image"].split("?")[0], "credito": credito})
    return itens


# ============================================================================= A IA CONFERE AS IMAGENS
_ULTIMA_VISAO = [0.0]
_VISAO_FORA = [0.0]          # depois de um "limite atingido", pausa a conferência por um tempo


def conferencia_ativa(cfg: F.Cfg) -> bool:
    return (cfg.b("imagens", "conferir_com_ia", True) and bool(cfg.s("ia", "gemini_chave"))
            and _VISAO_FORA[0] < time.time())


def _miniatura_jpeg(p: Path, lado: int = 384) -> bytes | None:
    try:
        from PIL import Image, ImageOps
        if p.suffix.lower() in F.EXT_VID:
            quadro = p.with_name(p.stem + "_quadro.jpg")
            if not quadro.exists():
                F.rodar([F.FFMPEG, "-y", "-ss", "1", "-i", p, "-frames:v", "1", "-q:v", "4", quadro])
            p = quadro
        with Image.open(p) as im0:
            im = ImageOps.exif_transpose(im0).convert("RGB")
            im.thumbnail((lado, lado))
            buf = io.BytesIO()
            im.save(buf, "JPEG", quality=80)
            return buf.getvalue()
    except Exception:  # noqa: BLE001
        return None


def notas_relevancia(arquivos: list[Path], frase: str, termos: str, cfg: F.Cfg) -> list[int] | None:
    """Nota de 0 a 10 para cada imagem: ela mostra o que a frase fala? None se não deu para conferir."""
    import fabrica_ia as IA
    imgs = [(i, b) for i, b in enumerate(_miniatura_jpeg(a) for a in arquivos) if b]
    if not imgs:
        return None
    espera = 4.2 - (time.time() - _ULTIMA_VISAO[0])          # respeita o limite por minuto do plano grátis
    if espera > 0:
        time.sleep(espera)
    pedido = (
        "Você escolhe imagens para um vídeo curto de curiosidades. Para cada imagem, dê uma nota de 0 a 10 para "
        "o quanto ela MOSTRA o que a frase narrada fala (10 = mostra exatamente; 5 = tem a ver com o assunto; "
        "0 = nada a ver, genérica ou enganosa). Imagem com texto grande, logotipo, marca d'água ou colagem ganha "
        "nota baixa.\n"
        f"FRASE NARRADA: {frase.strip()[:300]}\n"
        f"O QUE A CENA PEDIA: {termos.strip()[:120]}\n"
        f"São {len(imgs)} imagens, na ordem. Responda SOMENTE com JSON: "
        '{"notas": [n1, n2, ...]}')
    try:
        resp = IA.visao_gemini(pedido, [b for _i, b in imgs], cfg)
    except IA.ErroIATemporario:
        _VISAO_FORA[0] = time.time() + 600
        return None
    except Exception:  # noqa: BLE001
        return None
    finally:
        _ULTIMA_VISAO[0] = time.time()
    d = IA._bloco_json(resp)
    notas = d.get("notas") if isinstance(d, dict) else d if isinstance(d, list) else None
    if not isinstance(notas, list) or len(notas) < len(imgs):
        return None
    saida = [0] * len(arquivos)
    for (i, _b), n in zip(imgs, notas):
        try:
            saida[i] = max(0, min(10, int(round(float(n)))))
        except (TypeError, ValueError):
            saida[i] = 5
    return saida


# ============================================================================= ILUSTRAÇÕES POR IA
SERVICOS = ("auto", "cloudflare", "pollinations", "gemini")
_ULTIMA_POLL = [0.0]


def servico_ilustracao(cfg: F.Cfg) -> str:
    v = (cfg.s("ilustracao", "servico", "auto") or "auto").strip().lower()
    if v not in SERVICOS:
        v = "auto"
    if v == "auto":
        if cfg.s("ilustracao", "cloudflare_conta") and cfg.s("ilustracao", "cloudflare_chave"):
            return "cloudflare"
        return "pollinations"
    return v


def _post_json(url: str, corpo: dict, cab: dict, timeout: int = 120) -> Any:
    req = urllib.request.Request(url, data=json.dumps(corpo).encode("utf-8"), method="POST",
                                 headers={"User-Agent": F.UA, "Content-Type": "application/json", **cab})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def _gravar_imagem(dados: bytes, destino: Path) -> bool:
    destino.parent.mkdir(parents=True, exist_ok=True)
    tmp = destino.with_name(destino.name + ".part")
    tmp.write_bytes(dados)
    if not F.midia_valida(tmp, "img"):
        tmp.unlink(missing_ok=True)
        return False
    tmp.replace(destino)
    return True


def gerar_cloudflare(prompt: str, semente: int, destino: Path, cfg: F.Cfg) -> bool:
    conta, chave = cfg.s("ilustracao", "cloudflare_conta"), cfg.s("ilustracao", "cloudflare_chave")
    if not (conta and chave):
        return False
    url = (f"https://api.cloudflare.com/client/v4/accounts/{urllib.parse.quote(conta)}/ai/run/"
           "@cf/black-forest-labs/flux-1-schnell")
    d = _post_json(url, {"prompt": prompt[:2000], "steps": 6, "seed": semente % 2_000_000},
                   {"Authorization": f"Bearer {chave}"})
    img = ((d or {}).get("result") or {}).get("image")
    if not img:
        raise RuntimeError("o Cloudflare não mandou a imagem (" + json.dumps((d or {}).get("errors") or [])[:160] + ")")
    return _gravar_imagem(base64.b64decode(img), destino)


def gerar_gemini(prompt: str, destino: Path, cfg: F.Cfg) -> bool:
    import fabrica_ia as IA
    chave = cfg.s("ia", "gemini_chave")
    if not chave:
        return False
    modelo = (cfg.s("ilustracao", "gemini_modelo_imagem", "") or "gemini-3.1-flash-lite-image").strip()
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{modelo}:generateContent"
    corpo = {"contents": [{"role": "user", "parts": [{"text": prompt}]}],
             "generationConfig": {"responseModalities": ["IMAGE"], "imageConfig": {"aspectRatio": "9:16"}}}
    d = IA._http(url, corpo, {"x-goog-api-key": chave}, timeout=180)
    for parte in (((d or {}).get("candidates") or [{}])[0].get("content") or {}).get("parts") or []:
        dado = (parte.get("inlineData") or parte.get("inline_data") or {}).get("data")
        if dado:
            return _gravar_imagem(base64.b64decode(dado), destino)
    raise RuntimeError("o Gemini não mandou a imagem")


def gerar_pollinations(prompt: str, semente: int, destino: Path, cfg: F.Cfg) -> bool:
    chave = cfg.s("ilustracao", "pollinations_chave", "")
    if chave:
        params = urllib.parse.urlencode({"width": F.W, "height": F.H, "model": "flux", "seed": semente,
                                         "nologo": "true", "enhance": "false"})
        url = "https://gen.pollinations.ai/image/" + urllib.parse.quote(prompt, safe="") + "?" + params
        F.baixar(url, destino, {"Authorization": f"Bearer {chave}"}, tentativas=2)
        return F.midia_valida(destino, "img")
    # sem chave: no máximo 768 px e 1 imagem a cada ~45 s (regra do Pollinations desde julho/2026)
    espera = 46 - (time.time() - _ULTIMA_POLL[0])
    if espera > 0:
        F.msg(f"   🎨 aguardando {espera:.0f}s (limite do Pollinations sem chave)...", "fraco")
        fim = time.time() + espera
        while time.time() < fim:
            F.checar_cancelamento()
            time.sleep(0.4)
    params = urllib.parse.urlencode({"width": 432, "height": 768, "model": "flux", "seed": semente, "nologo": "true"})
    url = "https://image.pollinations.ai/prompt/" + urllib.parse.quote(prompt, safe="") + "?" + params
    try:
        F.baixar(url, destino, tentativas=2)
    finally:
        _ULTIMA_POLL[0] = time.time()
    return F.midia_valida(destino, "img")


def gerar(prompt: str, semente: int, destino: Path, cfg: F.Cfg) -> str:
    """Gera a ilustração com o serviço escolhido (com plano B). Devolve o nome do serviço que desenhou."""
    servico = servico_ilustracao(cfg)
    ordem = [servico] + [s for s in ("cloudflare", "pollinations") if s != servico]
    erros = []
    for s in ordem:
        F.checar_cancelamento()
        try:
            ok = (gerar_cloudflare(prompt, semente, destino, cfg) if s == "cloudflare" else
                  gerar_gemini(prompt, destino, cfg) if s == "gemini" else
                  gerar_pollinations(prompt, semente, destino, cfg))
        except F.Cancelado:
            raise
        except Exception as e:  # noqa: BLE001
            erros.append(f"{s}: {e}")
            destino.unlink(missing_ok=True)
            continue
        if ok:
            return s
    raise RuntimeError("; ".join(erros) or "nenhum serviço de ilustração configurado")


NOMES_SERVICO = {"cloudflare": "Cloudflare Workers AI / FLUX", "pollinations": "Pollinations / Flux",
                 "gemini": "Google Gemini (Nano Banana)"}
