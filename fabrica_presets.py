#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Presets de edição (aba Ajustes).

Guarda o visual e o som de um vídeo (legendas, movimento, transições, filtros e trilha) com um
nome, para voltar a ele num clique. A voz pode ir junto (opcional). Ficam em presets.json, na
pasta da Fábrica. O "Padrão da Fábrica" é fixo: são os valores de fábrica do config.ini.
"""
from __future__ import annotations

import configparser
import json
import re
import threading
import time
from pathlib import Path

import fabrica as F

ARQ = F.BASE / "presets.json"
PADRAO_NOME = "Padrão da Fábrica"
REFERENCIA_NOME = "Referência (cartão)"        # 1.8: o estilo dos vídeos de referência (cartão + legenda prévia)
REFERENCIA = {
    "estilo.layout": "cartao", "estilo.fundo_layout": "grade", "estilo.estilo_legenda": "previa",
    "estilo.fonte": "poppins", "estilo.maiusculas": "nao", "estilo.palavras_por_legenda": "2",
    "estilo.tamanho_legenda": "76", "estilo.palavra_chave_sozinha": "nao", "estilo.titulo_na_tela": "0",
    "estilo.transicao": "corte", "estilo.filtro_escuro": "nao", "estilo.vinheta": "nao", "estilo.grao": "0",
    "imagens.trocar_imagem_a_cada": "2", "imagens.camera_na_mao": "nao", "imagens.intensidade_zoom": "0.08",
    "imagens.modo_imagem": "cobrir",
}
BONECOS_NOME = "Bonecos (E se...?)"            # 2.0: o visual da parte E se...? (cores vivas, sem filtro escuro)
BONECOS = {
    "estilo.layout": "tela_cheia", "estilo.estilo_legenda": "caixa", "estilo.fonte": "poppins",
    "estilo.maiusculas": "sim", "estilo.palavras_por_legenda": "2", "estilo.tamanho_legenda": "78",
    "estilo.palavra_chave_sozinha": "sim", "estilo.titulo_na_tela": "0", "estilo.transicao": "corte",
    "estilo.filtro_escuro": "nao", "estilo.vinheta": "nao", "estilo.grao": "0", "estilo.cor_destaque": "amarelo",
    "imagens.camera_na_mao": "nao", "imagens.intensidade_zoom": "0.08", "imagens.trocar_imagem_a_cada": "3",
    "imagens.visual_arquivo": "nao", "narracao.pausa_entre_cenas": "0.08",
}
LIMITE = 40

CAMPOS_EDICAO = [
    ("estilo", "estilo_legenda"), ("estilo", "fonte"), ("estilo", "cor_destaque"), ("estilo", "cor_enfase"),
    ("estilo", "palavras_por_legenda"), ("estilo", "tamanho_legenda"), ("estilo", "posicao_legenda"),
    ("estilo", "palavra_chave_sozinha"), ("estilo", "legenda_animada"), ("estilo", "legenda_fixa"),
    ("estilo", "altura_legenda_fixa"), ("estilo", "palavra_falada_destaque"), ("estilo", "palavras_chave_destaque"),
    ("estilo", "cor_legenda"), ("estilo", "contorno_legenda"), ("estilo", "sombra_legenda"), ("estilo", "fundo_legenda"),
    ("estilo", "texto_nome"), ("estilo", "tamanho_nome"), ("estilo", "cor_nome"), ("estilo", "bolinha_nome"),
    ("estilo", "tamanho_bolinha"),
    ("estilo", "contorno_nome"), ("estilo", "sombra_nome"), ("estilo", "fundo_nome"), ("estilo", "distancia_nome"),
    ("estilo", "maiusculas"),
    ("estilo", "enfase_numeros"), ("estilo", "titulo_na_tela"), ("estilo", "tamanho_titulo"),
    ("estilo", "barra_progresso"), ("estilo", "transicao"), ("estilo", "filtro_escuro"), ("estilo", "vinheta"),
    ("estilo", "grao"), ("estilo", "layout"), ("estilo", "fundo_layout"),
    ("imagens", "trocar_imagem_a_cada"), ("imagens", "soco_na_palavra_chave"), ("imagens", "movimento"),
    ("imagens", "intensidade_zoom"), ("imagens", "camera_na_mao"), ("imagens", "modo_imagem"),
    ("imagens", "modo_video"), ("imagens", "visual_arquivo"),
    ("ilustracao", "ativar"), ("ilustracao", "quando_faltar_foto"),
    ("audio", "volume_musica"), ("audio", "abaixar_musica"), ("audio", "volume_efeito"),
    ("audio", "volume_efeitos_extras"), ("audio", "impacto_inicio"), ("audio", "normalizar"),
    ("narracao", "cortar_silencios"), ("narracao", "pausa_entre_cenas"), ("narracao", "cauda_final"),
]
CAMPOS_VOZ = [
    ("narracao", "motor"), ("narracao", "voz"), ("narracao", "velocidade"), ("narracao", "tom"),
    ("narracao", "elevenlabs_voz_id"), ("narracao", "elevenlabs_modelo"), ("narracao", "voz_aleatoria"),
]
_TRAVA = threading.RLock()


def _k(sec: str, ch: str) -> str:
    return f"{sec}.{ch}"


CHAVES_EDICAO = [_k(s, c) for s, c in CAMPOS_EDICAO]
CHAVES_VOZ = [_k(s, c) for s, c in CAMPOS_VOZ]


def limpar_nome(nome: str) -> str:
    nome = re.sub(r"\s+", " ", str(nome or "")).strip()
    nome = re.sub(r"[\x00-\x1f<>]", "", nome)
    return nome[:LIMITE].strip()


def _ler() -> dict:
    try:
        d = json.loads(ARQ.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {"presets": []}
    except Exception:  # noqa: BLE001 — arquivo estragado: guarda uma cópia e começa de novo
        try:
            ARQ.replace(ARQ.with_name(f"presets_estragado_{time.strftime('%Y%m%d_%H%M%S')}.json"))
        except OSError:
            pass
        return {"presets": []}
    lista = []
    for p in (d.get("presets") if isinstance(d, dict) else None) or []:
        if not isinstance(p, dict):
            continue
        nome = limpar_nome(p.get("nome", ""))
        vals = p.get("valores") if isinstance(p.get("valores"), dict) else {}
        vals = {k: str(v) for k, v in vals.items() if k in CHAVES_EDICAO or k in CHAVES_VOZ}
        if nome and vals and not _fixo(nome):
            lista.append({"nome": nome, "criado": str(p.get("criado") or ""), "valores": vals})
    return {"presets": lista}


def _gravar(d: dict) -> None:
    tmp = ARQ.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(ARQ)


def valores_atuais(cfg: F.Cfg, chaves: list[str]) -> dict[str, str]:
    return {k: cfg.s(*k.split(".", 1)) for k in chaves}


def valores_padrao() -> dict[str, str]:
    cp = configparser.ConfigParser(interpolation=None, strict=False)
    cp.read_string(F.CONFIG_PADRAO)
    return {k: cp.get(*k.split(".", 1), fallback="").strip() for k in CHAVES_EDICAO}


def valores_referencia() -> dict[str, str]:
    return {**valores_padrao(), **REFERENCIA}


def valores_bonecos() -> dict[str, str]:
    return {**valores_padrao(), **BONECOS}


FIXOS = {PADRAO_NOME: valores_padrao, REFERENCIA_NOME: valores_referencia, BONECOS_NOME: valores_bonecos}


def _fixo(nome: str) -> str | None:
    alvo = limpar_nome(nome).lower()
    return next((f for f in FIXOS if f.lower() == alvo), None)


def _norm(v: str) -> str:
    v = str(v or "").strip().lower()
    if v in ("sim", "s", "yes", "y", "true", "1", "on", "verdadeiro"):
        return "sim"
    if v in ("nao", "não", "n", "no", "false", "0", "off", "falso"):
        return "nao"
    try:
        return repr(round(float(v.replace(",", ".").replace("%", "").replace("hz", "")), 4)) + \
            ("%" if v.endswith("%") else "hz" if v.endswith("hz") else "")
    except ValueError:
        return v


def _iguais(vals: dict[str, str], atuais: dict[str, str]) -> bool:
    return all(_norm(v) == _norm(atuais.get(k, "")) for k, v in vals.items())


def _achar(lista: list[dict], nome: str) -> dict | None:
    alvo = limpar_nome(nome).lower()
    return next((p for p in lista if p["nome"].lower() == alvo), None)


def listar(cfg: F.Cfg | None = None) -> list[dict]:
    cfg = cfg or F.carregar_cfg()
    atuais = valores_atuais(cfg, CHAVES_EDICAO + CHAVES_VOZ)
    out = [{"nome": nome, "fixo": True, "voz": False, "criado": "", "ativo": _iguais(func(), atuais)}
           for nome, func in FIXOS.items()]
    with _TRAVA:
        for p in _ler()["presets"]:
            out.append({"nome": p["nome"], "fixo": False, "criado": p["criado"],
                        "voz": any(k in CHAVES_VOZ for k in p["valores"]), "ativo": _iguais(p["valores"], atuais)})
    return out


def salvar(nome: str, com_voz: bool = False, cfg: F.Cfg | None = None, substituir: bool = False) -> dict:
    """Guarda os ajustes atuais com um nome. Devolve o preset."""
    nome = limpar_nome(nome)
    if not nome:
        raise F.ErroUsuario("dê um nome ao preset")
    if _fixo(nome):
        raise F.ErroUsuario(f"\"{_fixo(nome)}\" é um preset fixo; escolha outro nome")
    cfg = cfg or F.carregar_cfg()
    vals = valores_atuais(cfg, CHAVES_EDICAO + (CHAVES_VOZ if com_voz else []))
    with _TRAVA:
        d = _ler()
        existente = _achar(d["presets"], nome)
        if existente and not substituir:
            raise F.ErroUsuario(f"já existe um preset chamado \"{existente['nome']}\"")
        if existente:
            existente["valores"] = vals
            existente["criado"] = time.strftime("%Y-%m-%d %H:%M")
            novo = existente
        else:
            if len(d["presets"]) >= 60:
                raise F.ErroUsuario("são presets demais (60). Apague alguns antes de criar outro.")
            novo = {"nome": nome, "criado": time.strftime("%Y-%m-%d %H:%M"), "valores": vals}
            d["presets"].append(novo)
        _gravar(d)
    return dict(novo)


def atualizar(nome: str, cfg: F.Cfg | None = None) -> dict:
    """Troca os valores de um preset pelos ajustes atuais (a voz vai junto se ele já guardava a voz)."""
    with _TRAVA:
        d = _ler()
        p = _achar(d["presets"], nome)
        if not p:
            raise F.ErroUsuario("esse preset não existe mais")
        com_voz = any(k in CHAVES_VOZ for k in p["valores"])
    return salvar(p["nome"], com_voz, cfg, substituir=True)


def valores_de(nome: str) -> dict[str, str] | None:
    """Os valores de um preset (sem gravar nada). None = não existe."""
    if not str(nome or "").strip():
        return None
    if _fixo(nome):
        return FIXOS[_fixo(nome) or PADRAO_NOME]()
    with _TRAVA:
        p = _achar(_ler()["presets"], nome)
    return dict(p["valores"]) if p else None


def aplicar(nome: str) -> dict:
    """Grava os valores do preset no config.ini. Devolve {"nome", "antes": {...}, "valores": {...}}
    ("antes" permite desfazer)."""
    cfg = F.carregar_cfg()
    if _fixo(nome):
        nome_ok = _fixo(nome) or PADRAO_NOME
        vals = FIXOS[nome_ok]()
    else:
        with _TRAVA:
            p = _achar(_ler()["presets"], nome)
        if not p:
            raise F.ErroUsuario("esse preset não existe mais")
        vals, nome_ok = dict(p["valores"]), p["nome"]
    antes = valores_atuais(cfg, list(vals))
    F.salvar_config({tuple(k.split(".", 1)): v for k, v in vals.items()})  # type: ignore[misc]
    return {"nome": nome_ok, "antes": antes, "valores": vals}


def apagar(nome: str) -> None:
    with _TRAVA:
        d = _ler()
        p = _achar(d["presets"], nome)
        if not p:
            raise F.ErroUsuario("esse preset não existe mais")
        d["presets"].remove(p)
        _gravar(d)


def renomear(antigo: str, novo: str) -> str:
    novo = limpar_nome(novo)
    if not novo:
        raise F.ErroUsuario("dê um nome ao preset")
    if _fixo(novo):
        raise F.ErroUsuario(f"\"{_fixo(novo)}\" é um preset fixo; escolha outro nome")
    with _TRAVA:
        d = _ler()
        p = _achar(d["presets"], antigo)
        if not p:
            raise F.ErroUsuario("esse preset não existe mais")
        outro = _achar(d["presets"], novo)
        if outro and outro is not p:
            raise F.ErroUsuario(f"já existe um preset chamado \"{outro['nome']}\"")
        p["nome"] = novo
        _gravar(d)
    return novo


def caminho() -> Path:
    return ARQ
