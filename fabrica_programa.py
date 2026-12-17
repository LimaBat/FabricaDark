#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
==================================================================
  FÁBRICA DARK — a abertura do programa (2.3)

  Nos vídeos com o elenco (parte E se...?), todo vídeo começa assim:
    1. o título: quem abre o vídeo diz o tema ("E se a Lua sumisse?") — a IA escreve no roteiro (3.4.2: direto,
       sem frase antes dos dois pontos);
    2. a apresentação, que a Fábrica coloca sozinha na hora de produzir ([programa] no config.ini):
         quem disse o gancho:  "Eu sou o Neytron, o nêutron!"
         o outro:              "E eu sou o Pedron, o próton, e você está no Minuto Periódico!"
  Enquanto isso, a lousa do laboratório mostra a logo do programa (bonecos/logo_programa.png), o título do vídeo
  e os apresentadores. Isso tudo faz parte do cenário dessas cenas: sai junto com o resto do quadro, na
  transição para a cena seguinte. Nessas cenas a legenda desce para a frente da bancada.
==================================================================

  3.0: antes da narração, o roteiro dos vídeos animados é arrumado (sem memes, sem narrador: as explicações
  vão para a lousa de perto, fabrica_lousa) e, no fim, entra a tela final pedindo para seguir o programa.
"""
from __future__ import annotations

import math
import random
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

import fabrica_elenco as FE
import fabrica_texto as FTX  # noqa: F401  (3.3: texto seguro e centralizado no Pillow)

LOGO = FE.PASTA / "logo_programa.png"
PROGRAMA_PADRAO = "Minuto Periódico"
FALA_1 = "Eu sou o *{nome}*, o {particula}!"
FALA_2 = "E eu sou o {nome}, o {particula}, e você está no *{programa}*!"
FALA_SEGUIR = "Curtiu? Então segue o *{programa}* pra não perder o próximo!"
FALAS_ANTIGAS = {"fala_1": "Eu sou *{nome}*!", "fala_2": "E eu sou {nome}, e você está no *{programa}*!"}
EXPR_APRESENTA = {"P": "feliz", "E": "desanimado", "N": "neutro"}    # cada um se apresenta do seu jeito
GIZ = (244, 243, 232)
FIM_ENTRADA = 1.4                      # segundos: depois disso a lousa fica parada até a cena da abertura acabar


# ---------------------------------------------------------------- opções
def nome_programa(cfg: Any) -> str:
    return (cfg.s("programa", "nome", PROGRAMA_PADRAO) or "").strip() or PROGRAMA_PADRAO


def apresentacao_ligada(cfg: Any) -> bool:
    return cfg.b("programa", "apresentacao", True)


def lousa_ligada(cfg: Any) -> bool:
    return cfg.b("programa", "lousa_na_abertura", True)


FALA_MEIO = "Eu sou o {nome}, o {particula}!"          # 3.3 (item 41): no trio, a fala de quem fica no meio


def proximo_do_elenco(dupla: tuple, ultimo: str) -> str:
    """3.3: quem fala depois de `ultimo` (na dupla, o outro; no trio, o seguinte da roda)."""
    if ultimo in dupla:
        return dupla[(dupla.index(ultimo) + 1) % len(dupla)]
    return dupla[0]


def falas(cfg: Any, a: str, b: str, meio: str = "") -> list[tuple[str, str]]:
    """As falas da apresentação: [(quem, texto)]. {nome} = quem fala; {particula} = o próton, o elétron ou o
    nêutron; {programa} = o nome do programa. 3.3: meio = o 3º do trio (fala entre os dois)."""
    modelos: tuple = ((a, cfg.s("programa", "fala_1", FALA_1)), (b, cfg.s("programa", "fala_2", FALA_2)))
    if meio:
        modelos = (modelos[0], (meio, FALA_MEIO), modelos[1])
    out = []
    for q, mod in modelos:
        t = (mod or "").strip()
        if t:
            out.append((q, preencher(t, q, cfg)))
    return out


def preencher(modelo: str, q: str, cfg: Any) -> str:
    return (modelo.replace("{nome}", FE.NOME.get(q, q)).replace("{particula}", FE.PARTICULA.get(q, ""))
            .replace("{programa}", nome_programa(cfg)))


def _simples(t: str) -> str:
    import fabrica as F
    return re.sub(r"[^a-z0-9 ]+", " ", F.sem_acento(t or "").lower())


def ja_tem_apresentacao(r: Any, prog: str) -> bool:
    """O roteiro já traz a apresentação (escrita à mão ou pela IA)? Então a Fábrica não põe de novo."""
    p = _simples(prog).strip()
    for c in r.cenas[:4]:
        t = " ".join(_simples(c.texto).split())
        if "voce esta no" in t or (p and p in t):
            return True
        if any(re.search(rf"\beu sou (o |a )?{_simples(FE.NOME[q]).strip()}\b", t) for q in FE.LETRAS):
            return True
    return False


def usa_elenco(r: Any) -> bool:
    import fabrica as F
    return F.tem_elenco(r.modo) or any(
        F.RE_MIDIA_ELENCO.match(c.midia or "") or c.falante in FE.LETRAS for c in r.cenas)


def _e_laboratorio(midia: str) -> bool:
    import fabrica as F
    spec = (midia or "").strip()
    if spec in ("", "@titulo"):
        return False
    tipo, termos, _ = F.interpretar_midia(spec)
    if tipo not in ("boneco", "lab"):
        return False
    # "boneco: B | cena: ..." (roteiro antigo) é cena animada, não o laboratório
    return not re.search(r"\|\s*(cena|anima|quadro|experiment|experi)", termos or "", re.I)


def _tipo(midia: str) -> tuple[str, str]:
    import fabrica as F
    spec = (midia or "").strip()
    if spec in ("", "@titulo"):
        return "", ""
    tipo, termos, _ = F.interpretar_midia(spec)
    return tipo, termos or ""


def sem_memes(r: Any) -> int:
    """3.0: os memes saíram dos vídeos animados: a cena vira o laboratório, com a reação do meme no rosto."""
    import fabrica_bonecos as FB
    dupla = tuple(r.dupla)
    n = 0
    tirar = []
    for c in r.cenas:
        tipo, termos = _tipo(c.midia)
        if tipo != "meme":
            continue
        n += 1
        if not re.sub(r"[\W_]+", "", c.texto or ""):          # meme sem fala: sem o desenho do meme, não sobra nada
            tirar.append(c)
            continue
        q = c.falante if c.falante in dupla else dupla[0]
        c.falante, c.narrador = q, False
        c.midia = f"lab: {q} {FB._expr_do_texto(termos.split('|')[0])}"
    if tirar and len(tirar) < len(r.cenas):
        r.cenas[:] = [c for c in r.cenas if c not in tirar]
        for i, c in enumerate(r.cenas, 1):
            c.num = i
    return n


def _lousa_de(tipo: str, termos: str) -> str:
    """O que vai na lousa quando a cena do narrador vira a explicação de um dos dois (título | desenho | destaque)."""
    import fabrica_cenas as FC
    if tipo == "numero":
        partes = [x.strip() for x in termos.split("|")]
        valor, legenda = partes[0], (partes[1] if len(partes) > 1 else "")
        return f"{legenda} | | {valor}"
    if tipo in ("cena", "boneco"):
        ics = []
        for _pos, ic in FC._achar(termos, FC._T_ICONES):
            if ic not in ics and ic not in ("interrogacao", "exclamacao", "check", "xis"):
                ics.append(ic)
        return f"| {' + '.join(ics[:3])} |" if ics else ""
    return ""


def sem_narrador(r: Any) -> int:
    """3.0: nos vídeos animados só os dois apresentadores falam. A fala do narrador vai para quem não falou por
    último; se era uma cena de explicação (cena animada, número), ela vira a lousa, com quem explica apontando."""
    import fabrica_bonecos as FB
    dupla = tuple(r.dupla)
    ultimo, n = "", 0
    for k, c in enumerate(r.cenas):
        if c.falante not in dupla and not c.narrador:
            q = FB.falante_padrao(c, r)                   # laboratório/experimento: quem a cena cita
            if q in dupla:
                c.falante = q
        if c.falante in dupla:
            ultimo = c.falante
            continue
        q = proximo_do_elenco(dupla, ultimo)              # 3.3: no trio, a roda dos três
        c.falante, c.narrador = q, False
        tipo, termos = _tipo(c.midia)
        explica = tipo in ("cena", "numero", "") or (tipo == "boneco" and re.search(r"\|\s*cena", termos, re.I))
        if k == 0:                                        # o gancho é uma pergunta de um dos dois, no laboratório
            if explica:
                c.midia = f"lab: {q}"
        elif explica:
            c.midia = "lousa: " + _lousa_de(tipo, termos)
        ultimo = q
        n += 1
    return n


# 3.3: palavras fracas que nunca abrem o vídeo (as duas primeiras palavras faladas levam o assunto e o impacto)
PALAVRAS_FRACAS_INICIO = {"voce", "voces", "sabia", "sabiam", "olha", "olhe", "hoje", "gente", "entao", "bom", "bem",
                          "oi", "ola", "pessoal", "galera", "sabe", "vamos", "vem", "neste", "nesse", "esse", "este",
                          "isso", "aqui", "agora", "ja", "e", "o", "a", "os", "as", "um", "uma", "de", "do", "da",
                          "que", "se", "eu", "nos", "tipo", "imagina", "imagine", "existe", "ha", "tem", "era", "foi",
                          "pois", "mas", "so", "nao", "sim", "ate", "para", "pra", "com", "por", "no", "na", "em"}


def duas_fortes(texto: str) -> bool:
    """As duas primeiras palavras faladas são fortes? ("Terra parada: e se..." sim; "Você sabia que..." não)."""
    pals = _simples(re.sub(r"[*_]", "", texto or "")).split()[:2]
    return len(pals) == 2 and not any(p in PALAVRAS_FRACAS_INICIO or len(p) <= 2 for p in pals)


def garantir_gancho(r: Any, cfg: Any = None) -> bool:
    """3.0: o gancho é o tema do vídeo. Se a 1ª fala não diz o tema do título ("E se...?"), ele entra na frente.
    3.3: quando a 1ª fala já abre com duas palavras fortes ("Terra parada: e se ela parasse?"), nada entra na frente.
    3.4.2: com o começo direto (sem gancho), a 1ª fala é o próprio título: as duas palavras fortes não bastam."""
    tit = re.sub(r"\s+", " ", (r.titulo or "")).strip()
    if not r.cenas or not tit.endswith("?"):
        return False
    import fabrica_direto as FD
    if duas_fortes(r.cenas[0].texto) and not FD.ligado(cfg):
        return False
    pal_t = {w for w in _simples(tit).split() if len(w) > 3}
    if not pal_t:
        return False
    pal_g = set(_simples(r.cenas[0].texto).split())
    if len(pal_t & pal_g) / len(pal_t) >= 0.5:
        return False
    r.cenas[0].texto = f"{tit} {r.cenas[0].texto}".strip()
    return True


def pedido_ligado(cfg: Any) -> bool:
    return cfg.b("programa", "pedido_seguir", True)


# 3.3: também reconhece "comenta" e "deixa o like" (o roteiro que já pede no fim não ganha outro pedido)
_PEDE_SEGUIR = re.compile(r"(segue (a gente|o perfil|o canal|o programa|a p[aá]gina|o minuto|o umbra|o \*)|me segue|"
                          r"segue a[ií]|siga (o|a|nosso|nossa)\b|se inscrev|inscreva-se|ativ[ae] (o|seu) sininho|"
                          r"deix[ae] (o|seu|um|aquele) like|d[aá] (o|um|aquele) like|curte (o|esse|este) v[ií]deo|"
                          r"compartilh[ae] (com|esse|este)|coment[ae] (a[ií]|aqui|embaixo|l[aá] embaixo|nos coment|"
                          r"a palavra|\*|\"|“)|escreve (a[ií] )?nos coment[aá]rios|deix[ae] (a[ií] )?nos coment[aá]rios)",
                          re.I)


def preparar_roteiro(r: Any, cfg: Any) -> list[str]:
    """3.0: arruma o roteiro dos vídeos com o elenco antes da narração: tira os memes, passa as falas sem dono
    (o antigo narrador) para os apresentadores — as explicações vão para a lousa de perto — e faz o gancho dizer o
    tema do vídeo. Devolve o que mudou (para o registro da produção)."""
    import fabrica as F
    if not r.cenas or not getattr(r, "dupla", None) or not usa_elenco(r) or F.achar_narracao_propria(r):
        return []
    avisos = []
    if not cfg.b("elenco", "memes", False):
        n = sem_memes(r)
        if n:
            avisos.append(f"{n} meme(s) saíram do vídeo (os que tinham fala viraram reação no laboratório)")
    import fabrica_direto as FD
    explicando = FD.explicando(cfg, r.modo)         # 3.6: sem gancho (a recapitulação é feita em produzir)
    if not F.tem_elenco(r.modo):     # Curiosidades com uma cena do elenco: o narrador continua
        return avisos
    if cfg.b("elenco", "so_apresentadores", True):
        n = sem_narrador(r)
        if n:
            avisos.append(f"{n} fala(s) sem dono foram para os apresentadores (as explicações, para a lousa)")
    if not explicando and garantir_gancho(r, cfg):
        avisos.append("a 1ª fala agora começa pelo título do vídeo")
    return avisos


def cena_da_recapitulacao(r: Any) -> Any:
    """3.6: a última cena com explicação (sem contar a apresentação e o pedido de seguir)."""
    for c in reversed(r.cenas or []):
        if getattr(c, "apresentacao", False) or getattr(c, "pedido", False) or not (c.texto or "").strip():
            continue
        return c
    return None


def garantir_recapitulacao(r: Any, cfg: Any = None) -> bool:
    """3.6: no começo sem gancho, a última fala diz o tema do vídeo (a pergunta do título) com a resposta. Se a IA
    não fez isso, a pergunta do título entra na frente da última fala ("Então, por que...? <a última fala>").
    A cena da recapitulação fica marcada: o título aparece desenhado nela."""
    import fabrica_direto as FD
    c = cena_da_recapitulacao(r)
    if c is None:
        return False
    c.recapitulacao = True
    tit = re.sub(r"\s+", " ", re.sub(r"[*_]", "", r.titulo or "")).strip()
    if not tit or FD.tem_recapitulacao(c.texto or "", tit) or not tit.endswith("?") or len(r.cenas) < 3:
        return False
    import fabrica as F
    if F.achar_narracao_propria(r):                 # narração gravada: a fala é a do áudio
        return False
    pergunta = tit[0].lower() + tit[1:] if tit[:1].isupper() and not tit.split()[0].isupper() else tit
    resto = re.sub(r"^(?i:\s*(ent[aã]o|resumindo|resumo)\s*[:,!]?\s*)", "", c.texto.strip())
    c.texto = f"Então, {pergunta} {resto[:1].upper() + resto[1:]}".strip()
    return True


def adicionar_pedido_seguir(r: Any, cfg: Any) -> bool:
    """3.0: a tela final pedindo para seguir. 3.3: virou o pedido no fim de todos os modos (fabrica_pedido)."""
    import fabrica_pedido as FPED
    return FPED.adicionar(r, cfg).cena is not None


def preparar_abertura(r: Any, cfg: Any) -> int:
    """Marca as cenas da abertura (o gancho + a apresentação) e coloca as falas da apresentação depois do
    gancho. Chamado em produzir(), depois de escolher a dupla e antes da narração. Devolve quantas falas entraram."""
    import fabrica as F
    if not r.cenas or not getattr(r, "dupla", None) or not usa_elenco(r):
        return 0
    if F.achar_narracao_propria(r):                # narração gravada: não dá para pôr falas novas no meio dela
        return 0
    dupla = tuple(str(q) for q in tuple(r.dupla)[:3])     # 3.3: a dupla ou o trio (item 41)
    gancho = r.cenas[0]
    a = gancho.falante if gancho.falante in dupla else dupla[0]
    b = proximo_do_elenco(dupla, a)
    meio = ""
    if len(dupla) >= 3:                                  # o trio: os três se apresentam (o último diz o programa)
        meio, b = b, proximo_do_elenco(dupla, b)
    novas = []
    if apresentacao_ligada(cfg) and not ja_tem_apresentacao(r, nome_programa(cfg)):
        for q, texto in falas(cfg, a, b, meio):
            novas.append(F.Cena(num=0, midia=f"lab: {q} {EXPR_APRESENTA.get(q, 'feliz')}", texto=texto, falante=q,
                                apresentacao=True))
    lousa = lousa_ligada(cfg)
    import fabrica_direto as FD
    explicando = FD.explicando(cfg, r.modo)          # 3.6: a 1ª fala já explica: ela fica com o desenho dela
    if lousa:
        if not explicando:
            if not _e_laboratorio(gancho.midia):    # a abertura acontece no laboratório, com a lousa à vista
                gancho.midia = f"lab: {a}" if gancho.falante in dupla else "lab:"
            gancho.lousa_abertura = True
        elif _e_laboratorio(gancho.midia):
            gancho.lousa_abertura = True
        for c in novas:
            c.lousa_abertura = True
    if novas:
        r.cenas[1:1] = novas
        for i, c in enumerate(r.cenas, 1):
            c.num = i
        m = re.search(r"\d+", r.pico or "")
        if m and int(m.group(0)) >= 2:             # o PICO: do roteiro conta as cenas sem a apresentação
            r.pico = r.pico[:m.start()] + str(int(m.group(0)) + len(novas)) + r.pico[m.end():]
    return len(novas)


def palavras_extras(texto: str, cfg: Any) -> tuple[int, int]:
    """(palavras, cenas) que a Fábrica acrescenta ao roteiro — a apresentação (com o elenco) e (3.3) o pedido no
    fim, em todos os modos — para a estimativa do editor."""
    import fabrica_pedido as FPED
    elenco = bool(re.search(r"^\s*(MODO\s*:\s*hipot|BONECOS\s*:)", texto or "", re.I | re.M))
    fs = []
    if elenco and apresentacao_ligada(cfg) and "voce esta no" not in _simples(texto):   # sem a apresentação escrita
        fs += [t for _q, t in falas(cfg, "N", "P")]
    from types import SimpleNamespace
    falso = SimpleNamespace(modo="hipoteticos" if elenco else "fatos", nome="", palavra="", titulo="", cenas=[])
    tipo = FPED.tipo_escolhido(falso, cfg)
    if tipo != "nao" and not FPED.tem_pedido(texto):
        fs.append(FPED.montar_fala("seguir" if tipo == "seguir" else "palavra", "jabuticaba", falso, cfg, "N"))
    return sum(len(re.findall(r"[\wÀ-ú]+", t)) for t in fs), len(fs)


# ---------------------------------------------------------------- a lousa da abertura
@lru_cache(maxsize=16)
def _fonte(caminho: str, tam: int) -> Any:
    try:
        return ImageFont.truetype(caminho, tam) if caminho else ImageFont.load_default(size=tam)
    except Exception:  # noqa: BLE001
        return ImageFont.load_default(size=tam)


def _mix(a: tuple, b: tuple, k: float) -> tuple:
    return tuple(int(a[i] + (b[i] - a[i]) * k) for i in range(3))


def _giz(partes: list[tuple[str, tuple]], fonte: str, tam: int, semente: int = 3) -> Image.Image:
    """Uma linha escrita a giz (RGBA, já recortada): cada parte com a sua cor; textura de giz e um pouco de pó."""
    f = _fonte(fonte, tam)
    larg = sum(f.getlength(t) for t, _c in partes)
    pad = max(8, tam // 4)
    w, h = int(larg + pad * 2), int(tam * 1.5 + pad * 2)
    masc = Image.new("L", (w, h), 0)
    cores = Image.new("RGB", (w, h), GIZ)
    dm, dc = ImageDraw.Draw(masc), ImageDraw.Draw(cores)
    x = pad
    for t, cor in partes:
        dm.text((x, pad), t, font=f, fill=255)
        dc.text((x, pad), t, font=f, fill=cor, stroke_width=2, stroke_fill=cor)
        x += f.getlength(t)
    rnd = random.Random(semente)
    grao = Image.effect_noise((w, h), 70).point(lambda v: max(0, min(255, 120 + v)))   # falhas do giz
    riscos = Image.new("L", (w, h), 255)                    # alguns riscos mais fracos, na direção da escrita
    dr = ImageDraw.Draw(riscos)
    for _ in range(max(6, w // 18)):
        y = rnd.uniform(0, h)
        x0 = rnd.uniform(-20, w)
        dr.line([(x0, y), (x0 + rnd.uniform(20, 70), y + rnd.uniform(-4, 4))], fill=rnd.randint(150, 205), width=2)
    alfa = ImageChops.multiply(ImageChops.multiply(masc, grao), riscos)
    po = masc.filter(ImageFilter.GaussianBlur(max(2, tam // 16))).point(lambda v: v * 70 // 255)
    alfa = ImageChops.lighter(alfa, po)
    out = cores.convert("RGBA")
    out.putalpha(alfa)
    return out.crop(out.getbbox() or (0, 0, w, h))


def _quebrar(texto: str, fonte: str, tam: int, larg_max: float) -> list[str]:
    f = _fonte(fonte, tam)
    linhas, atual = [], ""
    for p in texto.split():
        teste = (atual + " " + p).strip()
        if not atual or f.getlength(teste) <= larg_max:
            atual = teste
        else:
            linhas.append(atual)
            atual = p
    if atual:
        linhas.append(atual)
    return linhas


def _logo(alt: int, fonte: str, nome: str = PROGRAMA_PADRAO) -> Image.Image:
    """A logo do programa na altura pedida (a imagem da pasta bonecos; sem ela, o nome no estilo do desenho)."""
    im = None
    try:
        if LOGO.exists():
            with Image.open(LOGO) as f:
                im = f.convert("RGBA")
            im = im.crop(im.getbbox() or (0, 0, im.width, im.height))
    except Exception:  # noqa: BLE001
        im = None
    if im is None:
        import fabrica_letreiro as FLT
        im = FLT.letreiro([[(w.upper(), False)] for w in (nome or PROGRAMA_PADRAO).split()], fonte, 120, inclina=0)
    k = alt / im.height
    return im.resize((max(1, int(im.width * k)), alt), Image.LANCZOS)


def _com_sombra(im: Image.Image, dx: int = 5, dy: int = 7, raio: int = 7, forca: int = 110) -> Image.Image:
    m = max(dx, dy) + raio * 2
    out = Image.new("RGBA", (im.width + m * 2, im.height + m * 2), (0, 0, 0, 0))
    sombra = Image.new("L", out.size, 0)
    sombra.paste(im.getchannel("A"), (m + dx, m + dy))
    sombra = sombra.filter(ImageFilter.GaussianBlur(raio)).point(lambda v: v * forca // 255)
    out.paste(Image.new("RGBA", out.size, (8, 18, 12, 255)), (0, 0), sombra)
    out.alpha_composite(im, (m, m))
    return out


def _lousa_apagada(fundo: Image.Image, caixa: tuple[int, int, int, int], semente: int = 11) -> tuple[Image.Image, Image.Image]:
    """A lousa "apagada" (sem os rabiscos de giz do cenário, com o pó do apagador) e a máscara de borda macia."""
    x0, y0, x1, y1 = caixa
    w, h = x1 - x0, y1 - y0
    reg = fundo.crop(caixa).convert("RGB")
    peq = reg.resize((max(1, w // 6), max(1, h // 6)), Image.BOX).filter(ImageFilter.GaussianBlur(1.6))
    cores = sorted(peq.getdata(), key=lambda c: c[0] + c[1] + c[2])
    mediana = cores[len(cores) // 2]
    lim = Image.blend(peq.resize((w, h), Image.BICUBIC), Image.new("RGB", (w, h), mediana), 0.45)
    d = ImageDraw.Draw(lim, "RGBA")
    rnd = random.Random(semente)
    clara = _mix(lim.getpixel((w // 2, h // 2)), (255, 255, 255), 0.16)
    for _ in range(5):                                  # as passadas do apagador
        cx, cy = rnd.uniform(w * 0.1, w * 0.9), rnd.uniform(h * 0.15, h * 0.85)
        comp, ang = rnd.uniform(w * 0.25, w * 0.5), rnd.uniform(-0.25, 0.25)
        dx, dy = math.cos(ang) * comp / 2, math.sin(ang) * comp / 2
        d.line([(cx - dx, cy - dy), (cx + dx, cy + dy)], fill=clara + (16,), width=int(rnd.uniform(46, 80)))
    lim = lim.filter(ImageFilter.GaussianBlur(6))
    masc = Image.new("L", (w, h), 0)
    ImageDraw.Draw(masc).rounded_rectangle([6, 6, w - 7, h - 7], radius=14, fill=255)
    masc = masc.filter(ImageFilter.GaussianBlur(4))
    return lim, masc


@dataclass
class Lousa:
    """Tudo que a lousa da abertura desenha, já pronto (o fundo do laboratório + as peças e onde cada uma fica)."""
    fundo: Image.Image                 # o laboratório com a lousa apagada
    caixa: tuple[int, int, int, int]
    logo: Image.Image
    pos_logo: tuple[int, int]
    linhas: list                       # [(imagem a giz, (x, y))] do título
    apr: Image.Image
    pos_apr: tuple[int, int]
    final: Image.Image | None = None   # o quadro parado depois da entrada (guardado na primeira vez)


def montar(titulo: str, dupla: tuple[str, str], fonte: str, nome: str = PROGRAMA_PADRAO,
           caixa: tuple[int, int, int, int] | None = None, fundo: Image.Image | None = None) -> Lousa:
    """Monta as peças da lousa: a logo em cima, o título a giz no meio e "com FULANO e BELTRANO" embaixo."""
    import fabrica_lab as FL
    caixa = tuple(int(v) for v in (caixa or FL.info()["lousa"]))  # type: ignore[assignment]
    fundo = (fundo or FL.fundo()).convert("RGB")
    x0, y0, x1, y1 = caixa
    lw, lh = x1 - x0, y1 - y0
    limpa, masc = _lousa_apagada(fundo, caixa)
    base = fundo.copy()
    base.paste(limpa, (x0, y0), masc)
    texto = re.sub(r"[*_]", "", titulo or "").strip().upper()
    partes = [("com ", GIZ)]
    for i, q in enumerate(dupla):
        if i:
            partes.append((" e " if i == len(dupla) - 1 else ", ", GIZ))     # 3.3: "com P, E e N" no trio
        partes.append((FE.NOME.get(q, q).upper(), _mix(FE.DESTAQUE.get(q, (220, 220, 220)), (255, 255, 255), 0.25)))
    pad, vao = 14, 8
    larg_max = lw - 70
    for tam_t in range(62, 31, -2):
        linhas = _quebrar(texto, fonte, tam_t, larg_max)[:3] if texto else []
        if len(linhas) > 2 and tam_t > 32:
            continue
        imgs = [_giz([(li, GIZ)], fonte, tam_t, 5 + i) for i, li in enumerate(linhas)]
        alt_t = sum(im.height for im in imgs) + 4 * max(0, len(imgs) - 1)
        tam_a = max(26, min(36, int(tam_t * 0.62)))
        apr = _giz(partes, fonte, tam_a, 9)
        alt_logo = min(int(lh * 0.5), lh - pad * 2 - alt_t - apr.height - vao * 2)
        if alt_logo >= 92 or tam_t <= 32:
            break
    alt_logo = max(60, alt_logo)
    logo = _com_sombra(_logo(alt_logo, fonte, nome))
    if logo.width > lw - 30:
        k = (lw - 30) / logo.width
        logo = logo.resize((int(logo.width * k), int(logo.height * k)), Image.LANCZOS)
    m = (logo.height - alt_logo) // 2                      # a sombra deixa a imagem maior que a logo
    total = alt_logo + vao + alt_t + vao + apr.height
    y = y0 + max(pad, (lh - total) // 2)
    pos_logo = (x0 + (lw - logo.width) // 2, y - m)
    y += alt_logo + vao
    pos_linhas = []
    for im in imgs:
        pos_linhas.append((im, (x0 + (lw - im.width) // 2, y)))
        y += im.height + 4
    y += vao - 4
    pos_apr = (x0 + (lw - apr.width) // 2, min(y1 - pad - apr.height, y))
    return Lousa(base, caixa, logo, pos_logo, pos_linhas, apr, pos_apr)  # type: ignore[arg-type]


def _ease(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return 1 - (1 - x) ** 3


def _ease_back(x: float, s: float = 1.7) -> float:
    x = max(0.0, min(1.0, x)) - 1
    return x * x * ((s + 1) * x + s) + 1


def _alfa(im: Image.Image, k: float) -> Image.Image:
    if k >= 0.999:
        return im
    out = im.copy()
    out.putalpha(im.getchannel("A").point(lambda v: int(v * k)))
    return out


def quadro(T: float, ls: Lousa) -> Image.Image:
    """O fundo do laboratório com a lousa da abertura no segundo T do vídeo (a entrada acontece só no começo:
    a logo pula na lousa, o título é escrito a giz e os nomes aparecem embaixo)."""
    if T >= FIM_ENTRADA:
        if ls.final is None:
            ls.final = quadro_em(FIM_ENTRADA + 1, ls)
        return ls.final
    return quadro_em(T, ls)


def quadro_em(T: float, ls: Lousa) -> Image.Image:
    fr = ls.fundo.copy().convert("RGBA")
    # a logo: pula na lousa
    e = _ease_back((T - 0.05) / 0.42)
    if e > 0.02:
        s = 0.35 + 0.65 * e
        im = ls.logo
        if s < 0.999 or s > 1.001:
            im = im.resize((max(1, int(im.width * s)), max(1, int(im.height * s))), Image.BILINEAR)
        im = _alfa(im, min(1.0, (T - 0.05) / 0.14))
        cx = ls.pos_logo[0] + ls.logo.width / 2
        cy = ls.pos_logo[1] + ls.logo.height / 2
        fr.alpha_composite(im, (int(cx - im.width / 2), int(cy - im.height / 2)))
    # o título: escrito a giz, da esquerda para a direita (uma linha depois da outra)
    n = max(1, len(ls.linhas))
    for i, (im, (x, y)) in enumerate(ls.linhas):
        ini = 0.32 + i * 0.5 / n
        k = _ease((T - ini) / (0.55 / n + 0.2))
        if k <= 0.01:
            continue
        if k < 0.999:
            im = im.crop((0, 0, max(1, int(im.width * k)), im.height))
        fr.alpha_composite(im, (x, y))
    # os apresentadores
    k = _ease((T - 0.95) / 0.35)
    if k > 0.01:
        fr.alpha_composite(_alfa(ls.apr, k), (ls.pos_apr[0], int(ls.pos_apr[1] + 10 * (1 - k))))
    return fr.convert("RGB")


def previa(destino: Path, titulo: str, dupla: tuple[str, str], fonte: str, nome: str = PROGRAMA_PADRAO) -> Path:
    """Um quadro da abertura (com os dois personagens), para a página de Ajustes."""
    import fabrica_lab as FL
    ls = montar(titulo, dupla, fonte, nome)
    fr = quadro(FIM_ENTRADA + 1, ls).copy()
    exprs = {q: EXPR_APRESENTA.get(q, "feliz") for q in dupla}
    pos, esc = FL.posicoes_de(tuple(dupla))               # 3.3: ou o trio
    for lado, q in enumerate(dupla):
        FL.colar(fr, q, pos[lado], 0.8, exprs[q], 0, False, "d" if lado == 0 else "e", esc=esc)
    FL.colar_bancada(fr, sem_placa=True)                 # como no vídeo: na abertura a legenda fica ali
    fr.resize((540, 960), Image.LANCZOS).save(destino)
    return destino
