# -*- coding: utf-8 -*-
"""
Prévia animada da edição (aba Ajustes da Fábrica Dark).

Monta uma cena de exemplo com o MESMO código do vídeo final: a narração (com o tempo de cada palavra), as
legendas (.ass), o movimento das fotos (as expressões do zoompan), as transições e o áudio com música e
efeitos. A interface só desenha num <canvas> o que o FFmpeg desenharia — por isso a prévia responde na hora
a cada ajuste, sem renderizar vídeo nenhum. As fotos preparadas e a voz ficam guardadas em _cache.
"""
from __future__ import annotations

import os
import json
import re
import shutil
import threading
import time
from pathlib import Path

import fabrica as F

TITULO = "O dia em que o Mappin acabou"
SERIE = "Arquivo Perdido"
FRASES = ["Em 1999, a loja mais famosa de São Paulo *fechou* as portas.",
          "Mais de 3 mil funcionários perderam o emprego de uma vez.",
          "E até hoje ninguém explica o *motivo*."]
_TRAVA = threading.Lock()
EXT_FOTO = (".jpg", ".jpeg", ".png", ".webp")


def pasta() -> Path:
    p = F.P_CACHE / "previa"
    p.mkdir(parents=True, exist_ok=True)
    return p


# ---------------------------------------------------------------- fotos de exemplo
def _tamanho(p: Path) -> tuple[int, int]:
    try:
        from PIL import Image
        with Image.open(p) as im:
            return im.size
    except Exception:  # noqa: BLE001
        return 0, 0


def amostras_embutidas() -> list[Path]:
    """Fotos de exemplo que vêm com a Fábrica (usadas quando o cache de mídias ainda está vazio)."""
    base = Path(os.environ.get("FABRICA_RAIZ") or Path(__file__).resolve().parent) / "interface"   # 3.4
    return [p for p in (base / f"amostra_{i}.jpg" for i in (1, 2, 3)) if p.exists()]


def _escolher(cands: list[Path]) -> list[Path]:
    em_pe, deitadas = [], []
    for p in cands[:80]:
        w, h = _tamanho(p)
        if w < 500 or h < 500:
            continue
        (deitadas if w / h > 1.05 else em_pe).append(p)
    # 1ª em pé (tela cheia), 2ª deitada (mostra o modo "flutuando"), 3ª o que sobrar
    escolha: list[Path] = []
    for grupo in (em_pe[:1], deitadas[:1], em_pe[1:2] + deitadas[1:2], em_pe[2:] + deitadas[2:]):
        for p in grupo:
            if p not in escolha and len(escolha) < 3:
                escolha.append(p)
    return escolha


def _do_cache() -> list[Path]:
    cands = []
    midias = F.P_CACHE / "midias"
    if midias.exists():
        for p in midias.iterdir():
            try:
                if p.suffix.lower() in EXT_FOTO and p.stat().st_size > 40_000:
                    cands.append(p)
            except OSError:
                continue
    return cands


def fotos() -> list[Path]:
    """3 fotos para a prévia. A escolha fica guardada (a prévia não troca de foto a cada ajuste)."""
    memo = pasta() / "fotos.json"
    try:
        salvas = [Path(x) for x in json.loads(memo.read_text(encoding="utf-8"))]
        if len(salvas) == 3 and all(p.exists() for p in salvas):
            return salvas
    except Exception:  # noqa: BLE001
        pass
    # começa com as fotos de exemplo da Fábrica (sempre as mesmas); o botão "trocar" usa as do seu cache
    escolha = amostras_embutidas()[:3]
    if len(escolha) < 3:
        cands = _do_cache()
        cands.sort(key=lambda p: -p.stat().st_mtime)
        for p in _escolher(cands):
            if len(escolha) < 3 and p not in escolha:
                escolha.append(p)
    while escolha and len(escolha) < 3:
        escolha.append(escolha[len(escolha) % len(escolha)])
    if escolha:
        memo.write_text(json.dumps([str(p) for p in escolha]), encoding="utf-8")
    return escolha


def trocar_fotos() -> bool:
    """Sorteia 3 fotos das que a Fábrica já baixou para os seus vídeos. False se ainda não há fotos suficientes."""
    import random
    cands = _do_cache()
    random.shuffle(cands)
    escolha = _escolher(cands)
    if len(escolha) < 3:
        return False
    (pasta() / "fotos.json").write_text(json.dumps([str(p) for p in escolha]), encoding="utf-8")
    return True


def _reduzir(src: Path, dst: Path, largura: int) -> None:
    from PIL import Image
    with Image.open(src) as im:
        alt = round(im.height * largura / im.width)
        im2 = im.resize((largura, alt), Image.LANCZOS)
        if dst.suffix.lower() == ".png":
            im2.save(dst, "PNG", optimize=False, compress_level=6)
        else:
            im2.convert("RGB").save(dst, "JPEG", quality=86)


def _url(p: Path) -> str:
    return f"/api/previa/arquivo?f={p.name}"


def preparada(arq: Path, camadas: bool, modo_prep: str) -> dict:
    """A foto preparada como no vídeo (tela cheia, flutuando ou em 2 camadas), numa versão leve para a tela."""
    st = arq.stat()
    chave = F.sha(f"{arq}|{st.st_size}|{int(st.st_mtime)}|{'camadas' if camadas else modo_prep}|v1")
    d = pasta() / "img"
    d.mkdir(parents=True, exist_ok=True)
    if camadas:
        web_f, web_t = d / f"{chave}_fundo.jpg", d / f"{chave}_frente.png"
        if not (web_f.exists() and web_t.exists()):
            cheio_f, cheio_t = d / f"{chave}_tmp_fundo.jpg", d / f"{chave}_tmp_frente.png"
            F.preparar_camadas(arq, cheio_f, cheio_t)
            _reduzir(cheio_f, web_f, 540)
            _reduzir(cheio_t, web_t, 720)
            cheio_f.unlink(missing_ok=True)
            cheio_t.unlink(missing_ok=True)
        return {"camadas": True, "fundo": {"url": _url(web_f), "w": F.W, "h": F.H},
                "img": {"url": _url(web_t), "w": F.W * F.SUPER, "h": F.H * F.SUPER}}
    web = d / f"{chave}.jpg"
    if not web.exists():
        cheio = d / f"{chave}_tmp.jpg"
        F.preparar_imagem(arq, cheio, modo_prep)
        _reduzir(cheio, web, 720)
        cheio.unlink(missing_ok=True)
    return {"camadas": False, "img": {"url": _url(web), "w": F.W * F.SUPER, "h": F.H * F.SUPER}}


def _exprs(s: str) -> dict:
    """"z='...':x='...':y='...'" -> {"z": "...", "x": "...", "y": "..."} (a interface avalia igual ao FFmpeg)."""
    return {k: v for k, v in re.findall(r"(\w+)='([^']*)'", s or "")}


# ---------------------------------------------------------------- fontes
def metricas_fonte(p: Path | None) -> dict:
    """Como o libass dimensiona a fonte: o "tamanho" vira a soma usWinAscent+usWinDescent."""
    n = F.ler_nomes_fonte(p) if p else {}
    upm, asc, desc = n.get("upm") or 0, n.get("asc") or 0, n.get("desc") or 0
    if upm and asc + desc > 0:
        return {"em": upm / (asc + desc), "sobe": asc / (asc + desc)}
    return {"em": 0.82, "sobe": 0.8}


def arquivo_fonte(qual: str, cfg: F.Cfg | None = None) -> Path | None:
    cfg = cfg or F.carregar_cfg()
    return F.achar_fonte_mono() if qual == "mono" else F.achar_fonte(cfg)


# ---------------------------------------------------------------- montagem
def _cfg(over: dict) -> F.Cfg:
    cfg = F.carregar_cfg()
    for k, v in (over or {}).items():
        if "." not in str(k):
            continue
        s, c = str(k).split(".", 1)
        if not cfg.cp.has_section(s):
            cfg.cp.add_section(s)
        cfg.cp.set(s, c, "sim" if v is True else "nao" if v is False else str(v))
    return cfg


def _tempos_estimados(r: F.Roteiro, cfg: F.Cfg, trab: Path) -> float:
    """Sem voz (sem internet ou voz mal configurada): as palavras seguem um ritmo de fala estimado."""
    fps = cfg.i("video", "fps", 30)
    pausa = max(0.0, cfg.f("narracao", "pausa_entre_cenas", 0.2))
    cauda = max(0.0, cfg.f("narracao", "cauda_final", 1.0))
    F_ = 0
    partes = []
    for k, c in enumerate(r.cenas):
        toks = F.tokens(c.texto)
        fala = sum(F.peso_fala(t) for t in toks) * 0.062 + 0.25
        rel = F.distribuir(0.05, fala, toks)
        ultima = k == len(r.cenas) - 1
        n = max(1, round((fala + 0.05 + (cauda if ultima else pausa)) * fps))
        c.inicio, c.quadros, c.duracao = F_ / fps, n, n / fps
        c.palavras = [(c.inicio + a, c.inicio + b, t) for (a, b), t in zip(rel, toks)]
        partes.append((None, round((F_ + n) * F.TAXA / fps) - round(F_ * F.TAXA / fps)))
        F_ += n
    F.escrever_narracao(partes, trab / "narracao.wav")
    return F_ / fps


def montar(over: dict | None = None) -> dict:
    """Tudo que a interface precisa para tocar a prévia (ver o começo deste arquivo)."""
    with _TRAVA, F.Quieto():
        return _montar(over or {})


def _montar(over: dict) -> dict:
    t0 = time.time()
    cfg = _cfg(over)
    fps = cfg.i("video", "fps", 30)
    base = pasta()
    trab = base / "trab"
    shutil.rmtree(trab, ignore_errors=True)
    trab.mkdir(parents=True, exist_ok=True)
    r = F.Roteiro(arquivo=base / "previa.txt", nome="previa_da_fabrica", titulo=TITULO, serie=SERIE)
    for i, frase in enumerate(FRASES, 1):
        r.cenas.append(F.Cena(num=i, midia="foto: previa", texto=frase))
    avisos: list[str] = []
    aviso = ""
    voz = True
    try:
        total = F.preparar_narracao(r, cfg, trab, avisos)
    except Exception as e:  # noqa: BLE001 — sem voz a prévia continua, com um ritmo estimado
        voz = False
        motor = (cfg.s("narracao", "motor", "edge") or "edge").lower()
        quem = "do ElevenLabs" if motor == "elevenlabs" else "da Microsoft"
        aviso = f"A voz {quem} não respondeu ({str(e).splitlines()[0][:120]}). A prévia usa um ritmo estimado."
        total = _tempos_estimados(r, cfg, trab)
    lista = fotos()
    for k, c in enumerate(r.cenas, 1):
        if lista:
            c.arquivo_midia, c.tipo_midia = lista[(k - 1) % len(lista)], "img"
        else:
            c.arquivo_midia, c.tipo_midia = F.fundo_escuro(), "img"
        c.antigo = k == 1 and cfg.b("imagens", "visual_arquivo", True)
    for k, c in enumerate(r.cenas, 1):
        c.transicao = F.escolher_transicao(k, cfg, c)
    cenas = []
    for k, c in enumerate(r.cenas, 1):
        prox = r.cenas[k].transicao if k < len(r.cenas) else ""
        tomadas = []
        for t in F.plano_cena(c, k, len(r.cenas), cfg, prox):
            img = preparada(Path(t["arq"]), bool(t["camadas"]), t.get("modo_prep", "cobrir"))
            tom = {"q0": t["q0"], "n": t["n"], "chicote": list(t["chicote"]), "transicao": t["transicao"],
                   "fade_saida": bool(t["fade_saida"]), "antigo": bool(t["antigo"]), **img,
                   "mov": _exprs(t["mov"])}
            if t["camadas"]:
                tom["mov_fundo"] = _exprs(t["mov_fundo"])
            tomadas.append(tom)
        cenas.append({"q0": round(c.inicio * fps), "n": c.quadros, "tomadas": tomadas,
                      "palavras": [[a, b, w] for a, b, w in c.palavras]})
    # legendas: o mesmo .ass do vídeo
    fonte_p = F.achar_fonte(cfg)
    fam, negrito = F.info_fonte(fonte_p)
    mono_p = F.achar_fonte_mono()
    mono = F.info_fonte(mono_p) if mono_p else ("Courier New", True)
    ass_p = trab / "previa.ass"
    F.gerar_ass(r, cfg, fam, negrito, total, ass_p, fonte_p, mono, 1.0, False)
    # áudio: voz + música + efeitos, com a mesma mistura do vídeo
    audio_url = ""
    try:
        wav, _musica = F.mixar_audio(r, cfg, trab, total, avisos)
        nome = f"audio_{int(time.time() * 1000)}.wav"
        for velho in sorted(base.glob("audio_*.wav"))[:-2]:
            try:
                velho.unlink(missing_ok=True)
            except OSError:              # a página ainda está lendo esse arquivo: fica para a próxima
                pass
        shutil.copy2(wav, base / nome)
        audio_url = f"/api/previa/arquivo?f={nome}"
    except Exception as e:  # noqa: BLE001
        aviso = aviso or f"Não consegui montar o som da prévia ({e})."
    return {
        "dur": total, "fps": fps, "W": F.W, "H": F.H, "voz": voz, "aviso": aviso,
        "ass": ass_p.read_text(encoding="utf-8"), "audio": audio_url, "cenas": cenas,
        "fonte": {"url": "/api/previa/fonte?q=principal&v=" + F.sha(str(fonte_p)), "nome": fam,
                  "negrito": negrito, **metricas_fonte(fonte_p)},
        "mono": {"url": ("/api/previa/fonte?q=mono&v=" + F.sha(str(mono_p))) if mono_p else "", "nome": mono[0],
                 **metricas_fonte(mono_p)},
        "visual": {"escuro": cfg.b("estilo", "filtro_escuro", True), "vinheta": cfg.b("estilo", "vinheta", True),
                   "grao": max(0, min(30, cfg.i("estilo", "grao", 7)))},
        "layout": {"tipo": F.layout_video(cfg), "fundo": F.sem_acento(cfg.s("estilo", "fundo_layout", "preto")).lower(),
                   **F.CARTAO},
        "fotos": [p.name for p in lista], "ms": int((time.time() - t0) * 1000),
    }


def arquivo(nome: str) -> Path | None:
    """Arquivo da prévia pedido pela interface (só dentro da pasta da prévia)."""
    nome = Path(str(nome)).name
    for p in (pasta() / nome, pasta() / "img" / nome):
        if p.exists() and p.is_file():
            return p
    return None
