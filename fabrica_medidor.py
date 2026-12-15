#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
3.3 — o medidor (item 31): depois do render, a Fábrica mede o próprio vídeo e avisa o que não bate com a meta.

Mede: mudanças na tela a cada 10 segundos (diferença entre quadros), tempo com rosto grande (nos animados a
Fábrica sabe onde estão os bonecos), tamanho do rosto no primeiro quadro, queda de volume entre as falas, duração
e se o fim emenda no começo. Guarda os números (e a linha do tempo das cenas) para a revisão de 48 horas.
"""
from __future__ import annotations

import json
import math
import subprocess
import time
from pathlib import Path
from typing import Any

import fabrica as F

PASTA = "medidor"            # em _cache: um .json por vídeo
L_W, L_H = 72, 128          # os quadros são medidos pequenos (rápido e sem olhar a letra da legenda)


def pasta() -> Path:
    p = F.P_CACHE / PASTA
    p.mkdir(parents=True, exist_ok=True)
    return p


def arquivo(nome: str) -> Path:
    return pasta() / f"{F.slug(nome) or 'video'}.json"


def metas(cfg: F.Cfg, modo: str) -> dict[str, float]:
    """As metas do canal (Ajustes > Retenção)."""
    anim = F.e_animado(modo) if hasattr(F, "e_animado") else F.modo_valido(modo) != "fatos"   # 3.3: desenho
    return {"mudancas": cfg.f("retencao", "meta_mudancas_animados" if anim else "meta_mudancas_fatos", 10),
            "rosto": cfg.f("retencao", "meta_rosto", 0.33) if anim else 0.0,
            "rosto_inicio": 0.40 if anim else 0.0,
            "queda_db": cfg.f("retencao", "queda_max_db", 6.0)}


# ---------------------------------------------------------------- leitura do vídeo
def _quadros_cinza(video: Path) -> tuple[list[bytes], float]:
    """Todos os quadros, pequenos e em tons de cinza (72x128), e o fps."""
    fps = 30.0
    try:
        r = subprocess.run([F.FFPROBE, "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=r_frame_rate",
                            "-of", "default=nw=1:nk=1", str(video)], capture_output=True, text=True, timeout=60)
        a, _, b = r.stdout.strip().partition("/")
        fps = float(a) / float(b or 1) if a else 30.0
    except Exception:  # noqa: BLE001
        pass
    fps = min(fps, 15.0)                                 # 15 quadros por segundo bastam para achar as mudanças
    p = subprocess.run([F.FFMPEG, "-v", "error", "-i", str(video), "-vf",
                        f"fps={fps:g},scale={L_W}:{L_H}:flags=area,format=gray", "-f", "rawvideo", "-"],
                       capture_output=True, timeout=600)
    dados = p.stdout
    n = len(dados) // (L_W * L_H)
    return [dados[i * L_W * L_H:(i + 1) * L_W * L_H] for i in range(n)], fps


def _audio_mono(video: Path, taxa: int = 8000) -> list[float]:
    p = subprocess.run([F.FFMPEG, "-v", "error", "-i", str(video), "-vn", "-ac", "1", "-ar", str(taxa), "-f", "s16le",
                        "-"], capture_output=True, timeout=600)
    import array
    a = array.array("h")
    a.frombytes(p.stdout[: len(p.stdout) // 2 * 2])
    return [v / 32768.0 for v in a]


try:
    import numpy as _np
except Exception:  # noqa: BLE001
    _np = None


def _dif(a: bytes, b: bytes) -> float:
    if _np is not None:
        return float(_np.abs(_np.frombuffer(a, _np.uint8).astype(_np.int16)
                             - _np.frombuffer(b, _np.uint8).astype(_np.int16)).mean())
    return sum(abs(x - y) for x, y in zip(a, b)) / max(1, len(a))


# ---------------------------------------------------------------- as medidas
def faixa_legenda(ass: Path | None) -> tuple[float, float] | None:
    """Onde a legenda aparece (fração da altura), lida do arquivo .ass: a medida das mudanças ignora essa faixa
    (a palavra da legenda trocando não conta como mudança na tela)."""
    if not ass or not Path(ass).exists():
        return None
    import re
    ys = []
    try:
        for li in Path(ass).read_text(encoding="utf-8", errors="replace").split("\n"):
            if li.startswith("Dialogue:"):
                m = re.search(r"\\pos\(\s*[\d.]+\s*,\s*([\d.]+)\s*\)", li)
                if m:
                    ys.append(float(m.group(1)))
    except OSError:
        return None
    if not ys:
        return None
    ys.sort()
    lo, hi = ys[len(ys) // 20], ys[-(len(ys) // 20) - 1]
    return max(0.0, (lo - 170) / 1920), min(1.0, (hi + 90) / 1920)


def faixas_legenda(ass: Path | None) -> list[tuple[float, float, float, float]]:
    """3.3: (início, fim, y0, y1) de cada fala com posição na tela. A medida ignora só a faixa da legenda que está na
    tela naquele momento — com uma faixa só para o vídeo todo, nos fatos (em que a legenda muda de altura conforme a
    cena) quase metade da tela ficava de fora, e as mudanças do desenho não contavam."""
    if not ass or not Path(ass).exists():
        return []
    import re

    def seg(s: str) -> float:
        h, m, x = s.strip().split(":")
        return int(h) * 3600 + int(m) * 60 + float(x)
    out = []
    try:
        for li in Path(ass).read_text(encoding="utf-8", errors="replace").split("\n"):
            if not li.startswith("Dialogue:"):
                continue
            partes = li.split(",", 9)
            m = re.search(r"\\pos\(\s*[\d.]+\s*,\s*([\d.]+)\s*\)", li)
            if len(partes) < 10 or not m:
                continue
            y = float(m.group(1))
            out.append((seg(partes[1]), seg(partes[2]), max(0.0, (y - 170) / 1920), min(1.0, (y + 90) / 1920)))
    except (OSError, ValueError):
        return []
    return out


def mudancas(quadros: list[bytes], fps: float, faixa: tuple[float, float] | None = None,
             faixas: list[tuple[float, float, float, float]] | None = None) -> tuple[list[int], float, list[float]]:
    """Quantas mudanças (corte, zoom novo, desenho entrando, troca de expressão, close) em cada janela de 10 s.
    Uma mudança = um quadro em que um pedaço da tela (fora da legenda) muda de uma vez. 3.3: com `faixas` (de
    faixas_legenda), só a faixa da legenda daquele momento fica de fora."""
    if len(quadros) < 3:
        return [], 0.0, []
    linhas = list(range(L_H))
    if faixa:
        y0, y1 = int(faixa[0] * L_H), int(math.ceil(faixa[1] * L_H))
        linhas = [y for y in linhas if not (y0 <= y < y1)]
    sel = None
    if _np is not None:
        sel = _np.zeros((L_H, L_W), bool)
        sel[linhas, :] = True
    fora: list = []                                   # 3.3: as linhas da legenda de cada quadro
    if faixas and _np is not None:
        for i in range(len(quadros)):
            t = i / fps
            ex = _np.zeros(L_H, bool)
            for a, b, f0, f1 in faixas:
                if a - 0.05 <= t <= b + 0.05:
                    ex[int(f0 * L_H):int(math.ceil(f1 * L_H))] = True
            fora.append(ex)

    def frac(a: bytes, b: bytes, i: int = 0) -> float:
        if _np is not None:
            x = _np.frombuffer(a, _np.uint8).reshape(L_H, L_W).astype(_np.int16)
            y = _np.frombuffer(b, _np.uint8).reshape(L_H, L_W).astype(_np.int16)
            if fora:
                ok = ~(fora[i - 1] | fora[i])
                if not ok.any():
                    return 0.0
                return float((_np.abs(x - y)[ok, :] > 18).mean())
            return float((_np.abs(x - y)[sel] > 18).mean())
        n = tot = 0
        for yy in linhas:
            for xx in range(L_W):
                i = yy * L_W + xx
                tot += 1
                n += abs(a[i] - b[i]) > 18
        return n / max(1, tot)
    d = [0.0] + [frac(quadros[i - 1], quadros[i], i) for i in range(1, len(quadros))]
    picos, ult = [], -999
    gap = max(2, int(fps * 0.25))
    for i in range(1, len(d) - 1):
        if d[i] >= 0.025 and d[i] >= d[i - 1] and d[i] >= d[i + 1] and i - ult >= gap:
            picos.append(i / fps)
            ult = i
    dur = len(quadros) / fps
    janelas = max(1, int(math.ceil(dur / 10.0)))
    contagem = [0] * janelas
    for t in picos:
        contagem[min(janelas - 1, int(t // 10))] += 1
    resto = dur - (janelas - 1) * 10
    if janelas > 1 and resto < 10:
        contagem[-1] = int(round(contagem[-1] * 10 / max(1.0, resto)))
    media = len(picos) * 10 / max(1.0, dur)
    return contagem, media, picos


def rosto_grande(r: Any, dur: float, limite: float = 0.18) -> float:
    """Fração do tempo com um rosto grande na tela (só nos animados: a Fábrica sabe onde estão os bonecos)."""
    try:
        import fabrica_lab as FL
        import fabrica_bonecos as FB
    except Exception:  # noqa: BLE001
        return 0.0
    H = 1920.0
    total = 0.0
    for c in getattr(r, "cenas", []):
        ini, fim = float(getattr(c, "inicio", 0.0)), float(getattr(c, "inicio", 0.0)) + float(getattr(c, "duracao", 0.0))
        if getattr(c, "rosto_inicio", 0.0) and ini < 0.05:
            total += min(fim, FB.T_CLOSE + FB.T_ABRE * 0.5) - ini
            ini = min(fim, FB.T_CLOSE + FB.T_ABRE * 0.5)
        if getattr(c, "rosto_cena", 0.0) >= limite:          # o rosto no canto das cenas em tela cheia
            total += max(0.0, fim - ini)
            continue
        if getattr(c, "anim", "") in ("boneco", "experimento"):
            q = getattr(c, "falante", "")
            frac = 2 * FL.R_PX.get(q, 0) / H if q else 0.0
            if frac >= limite:
                total += max(0.0, fim - ini)
                continue
            rea = getattr(c, "reacao", None)
            if rea and frac * rea[2] >= limite:
                total += max(0.0, min(fim, c.inicio + rea[1]) - max(ini, c.inicio + rea[0]))
    return min(1.0, total / max(0.1, dur))


def queda_volume(amostras: list[float], taxa: int, r: Any, dur: float) -> tuple[float, float]:
    """(mediana, pior) de quantos dB o som cai nos intervalos entre as falas, comparado com as falas."""
    if not amostras:
        return 0.0, 0.0

    def rms(a: float, b: float) -> float:
        i0, i1 = max(0, int(a * taxa)), min(len(amostras), int(b * taxa))
        if i1 - i0 < 8:
            return 0.0
        if _np is not None:
            x = _np.asarray(amostras[i0:i1], dtype=_np.float64)
            return float(_np.sqrt((x * x).mean()))
        s = sum(v * v for v in amostras[i0:i1])
        return math.sqrt(s / (i1 - i0))
    falas = sorted((float(p[0]), float(p[1])) for c in getattr(r, "cenas", []) for p in (getattr(c, "palavras", []) or []))
    if not falas:
        return 0.0, 0.0
    soma, n = 0.0, 0
    for a, b in falas:
        v = rms(a, b)
        if v > 0:
            soma += v * v * (b - a)
            n += b - a
    ref = math.sqrt(soma / n) if n else 0.0
    if ref <= 0:
        return 0.0, 0.0
    quedas = []
    for a, b in F.intervalos_sem_fala(r, dur, 0.15):
        if a < 0.05 or b > dur - 0.05:                 # o comecinho e o finalzinho não contam
            continue
        v = rms(a + 0.03, b - 0.03)
        quedas.append(40.0 if v <= 1e-6 else max(0.0, 20 * math.log10(ref / v)))
    if not quedas:
        return 0.0, 0.0
    quedas.sort()
    return quedas[len(quedas) // 2], quedas[-1]


def emenda(quadros: list[bytes]) -> float:
    """Diferença (0-255) entre o último e o primeiro quadro: perto de zero = o fim emenda no começo."""
    if len(quadros) < 2:
        return 255.0
    return _dif(quadros[0], quadros[-1])


# ---------------------------------------------------------------- tudo junto
def medir(video: Path, r: Any, cfg: F.Cfg, ass: Path | None = None) -> dict[str, Any]:
    t0 = time.time()
    modo = F.modo_valido(getattr(r, "modo", "fatos"))
    mt = metas(cfg, modo)
    quadros, fps = _quadros_cinza(video)
    dur = len(quadros) / fps if quadros else F.duracao_midia(video)
    fx = faixas_legenda(ass) if _np is not None else []   # 3.3: a faixa da legenda de cada momento (com numpy)
    cont, media, picos = mudancas(quadros, fps, None if fx else faixa_legenda(ass), fx or None)
    taxa = 8000
    amostras = _audio_mono(video, taxa)
    q_med, q_pior = queda_volume(amostras, taxa, r, dur)
    anim = mt["rosto"] > 0
    rosto = rosto_grande(r, dur) if anim else None
    rosto_ini = float(getattr(r.cenas[0], "rosto_inicio", 0.0)) if (anim and getattr(r, "cenas", None)) else None
    dif_emenda = emenda(quadros)
    res: dict[str, Any] = {
        "video": video.name, "nome": getattr(r, "nome", video.stem), "modo": modo, "quando": time.strftime("%Y-%m-%d %H:%M"),
        "duracao": round(dur, 2), "mudancas_10s": [int(x) for x in cont], "mudancas_media": round(media, 1),
        "rosto_grande": None if rosto is None else round(rosto, 2),
        "rosto_primeiro_quadro": None if rosto_ini is None else round(rosto_ini, 2),
        "queda_db_mediana": round(q_med, 1), "queda_db_pior": round(q_pior, 1),
        "emenda_dif": round(dif_emenda, 1), "emenda_ok": dif_emenda <= 14.0,
        "metas": mt, "segundos_para_medir": round(time.time() - t0, 1),
        "cenas": [{"num": c.num, "inicio": round(float(c.inicio), 2), "fim": round(float(c.inicio + c.duracao), 2),
                   "fala": (c.texto or "").replace("*", "")[:160], "tela": (c.midia or "")[:80],
                   "tipo": getattr(c, "anim", "") or getattr(c, "tipo_midia", "")}
                  for c in getattr(r, "cenas", [])],
    }
    avisos = []
    if media < mt["mudancas"]:
        avisos.append(f"ritmo: {media:.0f} de {mt['mudancas']:.0f} mudanças a cada 10 s")
    if anim and rosto is not None and rosto < mt["rosto"]:
        avisos.append(f"rosto grande em {rosto:.0%} do tempo (meta {mt['rosto']:.0%})")
    if anim and rosto_ini is not None and rosto_ini < mt["rosto_inicio"]:
        avisos.append(f"rosto no 1º quadro: {rosto_ini:.0%} da altura (meta {mt['rosto_inicio']:.0%})")
    if q_med > mt["queda_db"]:
        avisos.append(f"som: cai {q_med:.0f} dB entre as falas (meta: até {mt['queda_db']:.0f} dB)")
    if cfg.b("retencao", "final_em_loop", True) and not res["emenda_ok"]:
        avisos.append("o fim não emenda no começo")
    res["avisos"] = avisos
    try:
        arquivo(res["nome"]).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    except OSError:
        pass
    return res


def resumo(res: dict[str, Any]) -> str:
    """Uma linha para o registro da produção."""
    partes = [f"ritmo {res['mudancas_media']:.0f}/10 s", f"som -{res['queda_db_mediana']:.0f} dB nas pausas",
              "fim emenda" if res.get("emenda_ok") else "fim não emenda"]
    if res.get("rosto_grande") is not None:
        partes.insert(1, f"rosto grande {res['rosto_grande']:.0%}")
    return "📏 medidor: " + ", ".join(partes) + ("" if not res.get("avisos") else " — ⚠ " + "; ".join(res["avisos"]))


def ler(nome: str) -> dict[str, Any] | None:
    try:
        return json.loads(arquivo(nome).read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return None


def cena_no_segundo(med: dict[str, Any], segundo: float) -> dict[str, Any] | None:
    """A cena (e a fala) que estava na tela naquele segundo do vídeo (para a revisão de 48 horas)."""
    for c in med.get("cenas", []):
        if c["inicio"] <= segundo < c["fim"]:
            return c
    cenas = med.get("cenas", [])
    return cenas[-1] if cenas and segundo >= cenas[-1]["fim"] else None
