/* Fábrica Dark — prévia animada da edição (aba Ajustes).
 *
 * O servidor monta a cena de exemplo com o mesmo código do vídeo (fabrica_previa.py) e manda:
 *   - as expressões do zoompan de cada tomada (este arquivo avalia igual ao FFmpeg),
 *   - o .ass das legendas (desenhado aqui por um mini-libass que entende as marcações que a Fábrica usa),
 *   - o áudio (voz + música + efeitos) e as fotos preparadas.
 * Assim a prévia mostra o movimento, os cortes e as legendas do vídeo final sem renderizar nada. */
"use strict";

// =====================================================================================  expressões do FFmpeg
const FFExpr = (() => {
  const FUN = {
    if: (a, b, c = 0) => (a ? b : c), ifnot: (a, b, c = 0) => (a ? c : b),
    lt: (a, b) => +(a < b), lte: (a, b) => +(a <= b), gt: (a, b) => +(a > b), gte: (a, b) => +(a >= b),
    eq: (a, b) => +(a === b), between: (x, a, b) => +(x >= a && x <= b), max: Math.max, min: Math.min,
    sin: Math.sin, cos: Math.cos, tan: Math.tan, abs: Math.abs, sqrt: Math.sqrt, exp: Math.exp, log: Math.log,
    pow: Math.pow, floor: Math.floor, ceil: Math.ceil, trunc: Math.trunc, round: Math.round,
    clip: (x, a, b) => Math.min(Math.max(x, a), b), mod: (a, b) => a - Math.floor(a / b) * b, not: a => +!a,
    st: () => 0, ld: () => 0, random: () => 0.5
  };
  const CONST = {PI: Math.PI, E: Math.E, PHI: 1.618033988749895};
  function tokens(s) {
    const out = [];
    const re = /\s*(?:(\d+\.?\d*(?:[eE][-+]?\d+)?|\.\d+)|([A-Za-z_][A-Za-z_0-9]*)|(.))/gy;
    let m;
    while ((m = re.exec(s)) && m[0] !== "") {
      if (m[1] !== undefined) out.push({t: "n", v: parseFloat(m[1])});
      else if (m[2] !== undefined) out.push({t: "id", v: m[2]});
      else if (m[3] !== undefined && m[3].trim()) out.push({t: "op", v: m[3]});
    }
    return out;
  }
  function compilar(src) {
    const tk = tokens(String(src));
    let i = 0;
    const ver = () => tk[i], prox = () => tk[i++];
    const espera = v => { const t = prox(); if (!t || t.v !== v) throw new Error("expr: esperava " + v); };
    function prim() {
      const t = prox();
      if (!t) throw new Error("expr: fim inesperado");
      if (t.t === "n") return () => t.v;
      if (t.t === "op" && t.v === "(") { const e = soma(); espera(")"); return e; }
      if (t.t === "op" && (t.v === "-" || t.v === "+")) { const e = unario(); return t.v === "-" ? v => -e(v) : e; }
      if (t.t === "id") {
        if (ver() && ver().v === "(") {
          prox();
          const args = [];
          if (ver() && ver().v !== ")") { args.push(soma()); while (ver() && ver().v === ",") { prox(); args.push(soma()); } }
          espera(")");
          const f = FUN[t.v];
          if (!f) throw new Error("expr: função " + t.v);
          if (t.v === "if" || t.v === "ifnot") {           // avalia só o ramo escolhido
            const [a, b, c] = args;
            return t.v === "if" ? v => (a(v) ? b(v) : (c ? c(v) : 0)) : v => (a(v) ? (c ? c(v) : 0) : b(v));
          }
          return v => f(...args.map(a => a(v)));
        }
        if (t.v in CONST) return () => CONST[t.v];
        const nome = t.v;
        return v => (nome in v ? v[nome] : 0);
      }
      throw new Error("expr: símbolo " + t.v);
    }
    function unario() { return prim(); }
    function potencia() { const a = unario(); if (ver() && ver().v === "^") { prox(); const b = potencia(); return v => Math.pow(a(v), b(v)); } return a; }
    function produto() {
      let a = potencia();
      while (ver() && (ver().v === "*" || ver().v === "/")) {
        const op = prox().v, b = potencia(), x = a;
        a = op === "*" ? v => x(v) * b(v) : v => x(v) / b(v);
      }
      return a;
    }
    function soma() {
      let a = produto();
      while (ver() && (ver().v === "+" || ver().v === "-")) {
        const op = prox().v, b = produto(), x = a;
        a = op === "+" ? v => x(v) + b(v) : v => x(v) - b(v);
      }
      return a;
    }
    const f = soma();
    if (i < tk.length) throw new Error("expr: sobrou " + tk[i].v);
    return f;
  }
  const memo = new Map();
  return {compilar: s => { if (!memo.has(s)) memo.set(s, compilar(s)); return memo.get(s); }};
})();

// =====================================================================================  mini-libass
const ASSMini = (() => {
  const NOMES = ["fscx", "fscy", "alpha", "move", "clip", "bord", "shad", "blur", "pos", "fad", "frz", "an",
                 "1c", "2c", "3c", "4c", "1a", "2a", "3a", "4a", "fr", "fs", "c", "t", "p", "b", "i"];
  function cor(s) {
    let v = String(s || "").trim().replace(/^&?H/i, "").replace(/&$/, "");
    if (v.length <= 6) v = v.padStart(6, "0").padStart(8, "0");
    v = v.padStart(8, "0");
    return {a: parseInt(v.slice(0, 2), 16) || 0, b: parseInt(v.slice(2, 4), 16) || 0,
            g: parseInt(v.slice(4, 6), 16) || 0, r: parseInt(v.slice(6, 8), 16) || 0};
  }
  const alfa = s => parseInt(String(s).replace(/[&H]/gi, ""), 16) || 0;
  const tempo = s => { const p = s.trim().split(":"); return (+p[0]) * 3600 + (+p[1]) * 60 + parseFloat(p[2]); };
  // lê "\nome(args)" ou "\nome valor" de dentro de { }
  function lerTags(bloco) {
    const ops = [];
    let i = 0;
    while (i < bloco.length) {
      if (bloco[i] !== "\\") { i++; continue; }
      i++;
      const nome = NOMES.find(n => bloco.startsWith(n, i));
      if (!nome) { while (i < bloco.length && bloco[i] !== "\\") i++; continue; }
      i += nome.length;
      let arg = "";
      if (bloco[i] === "(") {
        let prof = 0, j = i;
        for (; j < bloco.length; j++) { if (bloco[j] === "(") prof++; else if (bloco[j] === ")") { prof--; if (!prof) break; } }
        arg = bloco.slice(i + 1, j);
        i = j + 1;
      } else {
        const j0 = i;
        while (i < bloco.length && bloco[i] !== "\\") i++;
        arg = bloco.slice(j0, i).trim();
      }
      if (nome === "t") {
        // \t(t1,t2[,acel],\tags)  ou  \t(\tags)
        const k = arg.indexOf("\\");
        const nums = (k >= 0 ? arg.slice(0, k) : "").split(",").map(x => x.trim()).filter(Boolean).map(Number);
        const dentro = k >= 0 ? lerTags(arg.slice(k)) : [];
        let t1 = 0, t2 = null, acel = 1;
        if (nums.length >= 2) { t1 = nums[0]; t2 = nums[1]; if (nums.length >= 3) acel = nums[2]; }
        else if (nums.length === 1) acel = nums[0];
        ops.push({n: "t", t1, t2, acel, ops: dentro});
      } else ops.push({n: nome, v: arg});
    }
    return ops;
  }
  function interpretar(texto) {
    const est = {}, evs = [];
    let sec = "", fmtS = null, fmtE = null, rx = 1080, ry = 1920;
    for (const bruta of texto.split(/\r?\n/)) {
      const l = bruta.trim();
      if (!l) continue;
      if (/^\[.*\]$/.test(l)) { sec = l.toLowerCase(); continue; }
      if (l.startsWith("PlayResX:")) rx = +l.slice(9);
      if (l.startsWith("PlayResY:")) ry = +l.slice(9);
      if (sec === "[v4+ styles]") {
        if (l.startsWith("Format:")) fmtS = l.slice(7).split(",").map(s => s.trim());
        else if (l.startsWith("Style:") && fmtS) {
          const v = l.slice(6).split(","), o = {};
          fmtS.forEach((k, i) => o[k] = (v[i] ?? "").trim());
          est[o.Name] = o;
        }
      } else if (sec === "[events]") {
        if (l.startsWith("Format:")) fmtE = l.slice(7).split(",").map(s => s.trim());
        else if (l.startsWith("Dialogue:") && fmtE) {
          const corpo = l.slice(9).replace(/^\s+/, "");
          const partes = [];
          let resto = corpo;
          for (let k = 0; k < fmtE.length - 1; k++) { const j = resto.indexOf(","); partes.push(resto.slice(0, j)); resto = resto.slice(j + 1); }
          partes.push(resto);
          const o = {};
          fmtE.forEach((k, i) => o[k] = partes[i]);
          const segs = [];
          let txt = o.Text || "", tags = [];
          const re = /\{([^}]*)\}|([^{]+)/g;
          let m, desenho = false;
          while ((m = re.exec(txt))) {
            if (m[1] !== undefined) {
              const ops = lerTags(m[1]);
              for (const op of ops) if (op.n === "p") desenho = +op.v > 0;
              tags = tags.concat(ops);
            } else {
              segs.push({ops: tags, texto: m[2], desenho});
              tags = [];
            }
          }
          if (tags.length && segs.length) segs[segs.length - 1].ops = segs[segs.length - 1].ops.concat(tags);
          evs.push({camada: +o.Layer || 0, ini: tempo(o.Start), fim: tempo(o.End), estilo: est[o.Style] || null,
                    nomeEstilo: o.Style, segs, ordem: evs.length});
        }
      }
    }
    evs.sort((a, b) => a.camada - b.camada || a.ordem - b.ordem);
    return {estilos: est, eventos: evs, rx, ry};
  }
  // ------------------------------------------------------------------ estado das marcações num instante
  function base(st) {
    return {an: +(st?.Alignment || 2), fscx: +(st?.ScaleX || 100), fscy: +(st?.ScaleY || 100), frz: +(st?.Angle || 0),
            bord: +(st?.Outline || 0), shad: +(st?.Shadow || 0), c1: cor(st?.PrimaryColour || "&H00FFFFFF"),
            c3: cor(st?.OutlineColour || "&H00000000"), c4: cor(st?.BackColour || "&H80000000"),
            fs: +(st?.Fontsize || 40), pos: null, move: null, fad: null, clip: null};
  }
  const nums = v => String(v).split(",").map(x => parseFloat(x));
  function aplicar(s, op, te, dur) {
    switch (op.n) {
      case "an": s.an = +op.v || s.an; break;
      case "pos": s.pos = nums(op.v); break;
      case "move": { const a = nums(op.v); s.move = a; break; }
      case "fad": s.fad = nums(op.v); break;
      case "fscx": s.fscx = +op.v; break;
      case "fscy": s.fscy = +op.v; break;
      case "frz": case "fr": s.frz = +op.v; break;
      case "bord": s.bord = +op.v; break;
      case "shad": s.shad = +op.v; break;
      case "fs": s.fs = +op.v; break;
      case "c": case "1c": s.c1 = {...cor(op.v), a: s.c1.a}; break;
      case "3c": s.c3 = {...cor(op.v), a: s.c3.a}; break;
      case "4c": s.c4 = {...cor(op.v), a: s.c4.a}; break;
      case "alpha": { const a = alfa(op.v); s.c1 = {...s.c1, a}; s.c3 = {...s.c3, a}; s.c4 = {...s.c4, a}; break; }
      case "1a": s.c1 = {...s.c1, a: alfa(op.v)}; break;
      case "3a": s.c3 = {...s.c3, a: alfa(op.v)}; break;
      case "4a": s.c4 = {...s.c4, a: alfa(op.v)}; break;
      case "clip": { const a = nums(op.v); if (a.length === 4) s.clip = a; break; }
      case "t": {
        const t2 = op.t2 == null ? dur * 1000 : op.t2;
        let p = t2 <= op.t1 ? (te >= op.t1 ? 1 : 0) : (te - op.t1) / (t2 - op.t1);
        p = Math.max(0, Math.min(1, p));
        if (op.acel !== 1) p = Math.pow(p, op.acel);
        if (p <= 0) break;
        const alvo = {...s, c1: {...s.c1}, c3: {...s.c3}, c4: {...s.c4}, clip: s.clip ? [...s.clip] : null};
        for (const o of op.ops) aplicar(alvo, o, te, dur);
        const mist = (a, b) => a + (b - a) * p;
        for (const k of ["fscx", "fscy", "frz", "bord", "shad", "fs"]) s[k] = mist(s[k], alvo[k]);
        for (const k of ["c1", "c3", "c4"]) s[k] = {r: mist(s[k].r, alvo[k].r), g: mist(s[k].g, alvo[k].g), b: mist(s[k].b, alvo[k].b), a: mist(s[k].a, alvo[k].a)};
        if (alvo.clip) s.clip = s.clip ? s.clip.map((v, i) => mist(v, alvo.clip[i])) : alvo.clip;
        break;
      }
      default: break;
    }
  }
  const rgba = (c, mult = 1) => `rgba(${c.r | 0},${c.g | 0},${c.b | 0},${Math.max(0, Math.min(1, (1 - c.a / 255) * mult)).toFixed(3)})`;
  function caminho(cmds) {
    const p = new Path2D(), t = cmds.trim().split(/\s+/);
    let i = 0, modo = "", x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9;
    const pt = (x, y) => { x0 = Math.min(x0, x); y0 = Math.min(y0, y); x1 = Math.max(x1, x); y1 = Math.max(y1, y); };
    while (i < t.length) {
      if (/^[mnlbsc]$/i.test(t[i])) { modo = t[i].toLowerCase(); i++; if (modo === "c") p.closePath(); continue; }
      if (modo === "m" || modo === "n") { const x = +t[i], y = +t[i + 1]; p.moveTo(x, y); pt(x, y); i += 2; modo = "l"; continue; }
      if (modo === "l") { const x = +t[i], y = +t[i + 1]; p.lineTo(x, y); pt(x, y); i += 2; continue; }
      if (modo === "b") { const a = t.slice(i, i + 6).map(Number); p.bezierCurveTo(...a); pt(a[0], a[1]); pt(a[2], a[3]); pt(a[4], a[5]); i += 6; continue; }
      i++;
    }
    p.closePath();
    return {p, x0: Math.min(0, x0), y0: Math.min(0, y0), x1, y1};
  }
  // ------------------------------------------------------------------ desenho de um evento
  function desenharEvento(ctx, ev, t, k, fontes, cw) {
    const te = (t - ev.ini) * 1000, dur = ev.fim - ev.ini;
    const st = ev.estilo;
    let s = base(st);
    const estados = [];
    for (const seg of ev.segs) {
      for (const op of seg.ops) aplicar(s, op, te, dur);
      estados.push({...s, c1: {...s.c1}, c3: {...s.c3}, c4: {...s.c4}});
    }
    if (!estados.length) return;
    const L = estados[0];
    // posição (\pos, \move) e transparência de entrada/saída (\fad)
    let x, y;
    if (L.move) {
      let [x1, y1, x2, y2, t1, t2] = L.move;
      if (!(t1 || t2)) { t1 = 0; t2 = dur * 1000; }
      const p = t2 <= t1 ? (te >= t1 ? 1 : 0) : Math.max(0, Math.min(1, (te - t1) / (t2 - t1)));
      x = x1 + (x2 - x1) * p; y = y1 + (y2 - y1) * p;
    } else if (L.pos) [x, y] = L.pos;
    else { x = 540; y = 960; }
    let fade = 1;
    if (L.fad) {
      const [fi, fo] = L.fad;
      if (fi > 0 && te < fi) fade = Math.min(fade, te / fi);
      if (fo > 0 && te > dur * 1000 - fo) fade = Math.min(fade, (dur * 1000 - te) / fo);
      fade = Math.max(0, fade);
    }
    if (fade <= 0) return;
    const fonte = st && fontes.mono && st.Fontname === fontes.mono.nome ? fontes.mono : fontes.principal;
    const caixa = +(st?.BorderStyle || 1) === 3;
    const espac = +(st?.Spacing || 0);
    ctx.save();
    ctx.scale(k, k);                                         // daqui em diante: unidades do .ass (1080x1920)
    if (L.clip) { ctx.beginPath(); ctx.rect(L.clip[0], L.clip[1], L.clip[2] - L.clip[0], L.clip[3] - L.clip[1]); ctx.clip(); }
    const hf = [0, 0, 0.5, 1, 0, 0.5, 1, 0, 0.5, 1][L.an] ?? 0.5;
    const vf = L.an >= 7 ? 0 : L.an >= 4 ? 0.5 : 1;
    ctx.translate(x, y);
    if (L.frz) ctx.rotate(-L.frz * Math.PI / 180);
    ctx.scale(L.fscx / 100, L.fscy / 100);
    // desenho (\p1)
    if (ev.segs.some(sg => sg.desenho)) {
      ev.segs.forEach((sg, i) => {
        if (!sg.desenho) return;
        const e = estados[i], d = caminho(sg.texto);
        const w = d.x1 - d.x0, h = d.y1 - d.y0;
        ctx.save();
        ctx.translate(-w * hf - d.x0, -h * vf - d.y0);
        ctx.fillStyle = rgba(e.c1, fade);
        ctx.fill(d.p);
        ctx.restore();
      });
      ctx.restore();
      return;
    }
    // texto: segmentos em linhas (\N) e quebra automática (WrapStyle 0) quando passa da largura
    const tam = L.fs;
    const px = tam * fonte.em;
    ctx.font = `${px}px "${fonte.familia}"`;
    try { ctx.letterSpacing = `${espac}px`; } catch (e) { /* navegador antigo */ }
    let linhas = [[]];
    ev.segs.forEach((sg, i) => {
      const partes = sg.texto.split(/\\N/);
      partes.forEach((pt, j) => { if (j) linhas.push([]); if (pt) linhas[linhas.length - 1].push({texto: pt, e: estados[i]}); });
    });
    const larguraMax = 1080 - (+(st?.MarginL || 0)) - (+(st?.MarginR || 0));
    const medir = txt => ctx.measureText(txt).width;
    const quebradas = [];
    for (const ln of linhas) {
      const w = ln.reduce((a, sg) => a + medir(sg.texto), 0);
      if (w <= larguraMax || ln.length !== 1 || !ln[0].texto.includes(" ")) { quebradas.push(ln); continue; }
      const pal = ln[0].texto.split(" "), n = Math.ceil(w / larguraMax);
      const alvo = w / n;
      let atual = "";
      for (const p of pal) {
        const teste = atual ? atual + " " + p : p;
        if (atual && medir(teste) > alvo * 1.08 && quebradas.length < 20) { quebradas.push([{texto: atual, e: ln[0].e}]); atual = p; }
        else atual = teste;
      }
      if (atual) quebradas.push([{texto: atual, e: ln[0].e}]);
    }
    linhas = quebradas;
    const alt = tam, largs = linhas.map(ln => ln.reduce((a, sg) => a + medir(sg.texto), 0));
    const larg = Math.max(0, ...largs), altTot = alt * linhas.length;
    const topo = -altTot * vf;
    const sobe = fonte.sobe * tam;
    linhas.forEach((ln, li) => {
      let lx = -larg * hf + (larg - largs[li]) * hf;
      const ly = topo + li * alt;
      const base = ly + sobe;
      // caixa (BorderStyle 3): uma por pedaço, para o letreiro "digitado" crescer junto com as letras
      const pedacos = [];
      for (const sg of ln) { const w = medir(sg.texto); pedacos.push([lx, w, sg]); lx += w; }
      if (caixa) {
        pedacos.forEach(([x0, w, sg], j) => {
          const b = sg.e.bord, e0 = j === 0 ? b : 0, e1 = j === pedacos.length - 1 ? b : 0;
          if (sg.e.shad > 0) { ctx.fillStyle = rgba(sg.e.c4, fade); ctx.fillRect(x0 - e0 + sg.e.shad, ly - b + sg.e.shad, w + e0 + e1, alt + 2 * b); }
          ctx.fillStyle = rgba(sg.e.c3, fade);
          ctx.fillRect(x0 - e0, ly - b, w + e0 + e1, alt + 2 * b);
        });
      }
      for (const [x0, _w, sg] of pedacos) {
        const e = sg.e;
        ctx.lineJoin = "round";
        ctx.miterLimit = 2;
        if (!caixa && e.shad > 0 && e.c4.a < 255) {
          ctx.fillStyle = rgba(e.c4, fade);
          ctx.strokeStyle = rgba(e.c4, fade);
          if (e.bord > 0) { ctx.lineWidth = e.bord * 2; ctx.strokeText(sg.texto, x0 + e.shad, base + e.shad); }
          ctx.fillText(sg.texto, x0 + e.shad, base + e.shad);
        }
        if (!caixa && e.bord > 0 && e.c3.a < 255) {
          ctx.lineWidth = e.bord * 2;
          ctx.strokeStyle = rgba(e.c3, fade);
          ctx.strokeText(sg.texto, x0, base);
        }
        if (e.c1.a < 255) { ctx.fillStyle = rgba(e.c1, fade); ctx.fillText(sg.texto, x0, base); }
      }
    });
    ctx.restore();
  }
  function desenhar(ctx, script, t, k, fontes) {
    for (const ev of script.eventos) if (t >= ev.ini && t < ev.fim) desenharEvento(ctx, ev, t, k, fontes);
  }
  return {interpretar, desenhar};
})();

// =====================================================================================  o tocador
class PreviaTocador {
  constructor(canvas, aoMudar) {
    this.cv = canvas;
    this.ctx = canvas.getContext("2d");
    this.aoMudar = aoMudar || (() => {});
    this.dados = null;
    this.imgs = new Map();
    this.audio = new Audio();
    this.audio.loop = true;
    this.audio.muted = true;
    this.audio.preload = "auto";
    this.tocando = true;
    this.t0 = performance.now();
    this.tPausa = 0;
    this.cena = document.createElement("canvas");
    this.tmp = document.createElement("canvas");
    this.ruidos = [];
    this.fontes = {principal: {familia: "Arial", em: 0.82, sobe: 0.8}, mono: null};
    this._fontesCarregadas = {};
    this.laco = this.laco.bind(this);
    requestAnimationFrame(this.laco);
  }
  // ---------------------------------------------------------------- dados
  async carregar(d, token) {
    const comT = u => u + (u.includes("?") ? "&" : "?") + "t=" + token;
    const prontas = [];
    const pegar = url => {
      if (!url) return null;
      if (this.imgs.has(url)) return this.imgs.get(url);
      const im = new Image();
      im.decoding = "async";
      const p = new Promise(ok => { im.onload = () => ok(); im.onerror = () => ok(); });
      im.src = comT(url);
      this.imgs.set(url, im);
      prontas.push(p);
      return im;
    };
    for (const c of d.cenas) for (const t of c.tomadas) {
      t._img = pegar(t.img && t.img.url);
      t._fundo = pegar(t.fundo && t.fundo.url);
      for (const ch of ["z", "x", "y"]) {
        t["_" + ch] = FFExpr.compilar(t.mov[ch] || (ch === "z" ? "1" : "0"));
        if (t.mov_fundo) t["_f" + ch] = FFExpr.compilar(t.mov_fundo[ch] || (ch === "z" ? "1" : "0"));
      }
    }
    const carregarFonte = async (info, familia) => {
      if (!info || !info.url) return null;
      const chave = info.url;
      if (!this._fontesCarregadas[chave]) {
        const ff = new FontFace(familia + "_" + Object.keys(this._fontesCarregadas).length, `url(${comT(info.url)})`);
        this._fontesCarregadas[chave] = ff.load().then(f => { document.fonts.add(f); return f.family; }).catch(() => "Arial Black");
      }
      return {familia: await this._fontesCarregadas[chave], em: info.em, sobe: info.sobe, nome: info.nome};
    };
    const [fp, fm] = await Promise.all([carregarFonte(d.fonte, "PreviaFonte"), carregarFonte(d.mono, "PreviaMono"), ...prontas]);
    this.fontes = {principal: fp || {familia: "Arial Black", em: 0.82, sobe: 0.8, nome: ""}, mono: fm};
    this.ass = ASSMini.interpretar(d.ass || "");
    this.dados = d;
    const tempoAntes = this.agora();
    if (d.audio) {
      const novo = comT(d.audio);
      if (this.audio.src !== new URL(novo, location.href).href) {
        const alvo = Math.min(tempoAntes, Math.max(0, d.dur - 0.1));      // continua do mesmo ponto
        this.audio.addEventListener("loadedmetadata", () => { try { this.audio.currentTime = alvo; } catch (e) { /* */ } }, {once: true});
        this.audio.src = novo;
        this.t0 = performance.now() - alvo * 1000;
      }
      if (this.tocando) this.audio.play().catch(() => {});
    } else {
      this.audio.removeAttribute("src");
      this.audio.load();
    }
    this.aoMudar();
  }
  // ---------------------------------------------------------------- relógio
  usaAudio() { return !!(this.dados && this.dados.audio && this.audio.src && this.audio.readyState >= 1); }
  agora() {
    if (!this.dados) return 0;
    const dur = this.dados.dur || 1;
    // o relógio é o próprio áudio (voz e legenda andam juntas); se o áudio não tocar, um cronômetro
    if (this.usaAudio() && (!this.audio.paused || !this.tocando)) return Math.min(this.audio.currentTime, dur - 1e-3);
    if (!this.tocando) return this.tPausa;
    return ((performance.now() - this.t0) / 1000) % dur;
  }
  tocarPausar() {
    if (this.tocando) {
      this.tPausa = this.agora();
      this.tocando = false;
      this.audio.pause();
    } else {
      this.tocando = true;
      this.t0 = performance.now() - this.tPausa * 1000;
      if (this.usaAudio()) this.audio.play().catch(() => {});
    }
    this.aoMudar();
  }
  irPara(seg) {
    seg = Math.max(0, Math.min(seg, (this.dados?.dur || 1) - 0.01));
    this.tPausa = seg;
    this.t0 = performance.now() - seg * 1000;
    if (this.usaAudio()) { try { this.audio.currentTime = seg; } catch (e) { /* */ } }
  }
  som(ligar) {
    this.audio.muted = !ligar;
    if (ligar && this.tocando) this.audio.play().catch(() => {});
    this.aoMudar();
  }
  // ---------------------------------------------------------------- desenho
  ajustarTamanho() {
    const r = this.cv.getBoundingClientRect(), dpr = Math.min(2, window.devicePixelRatio || 1);
    const w = Math.max(90, Math.round(r.width * dpr)), h = Math.round(w * 16 / 9);
    for (const c of [this.cv, this.cena, this.tmp]) if (c.width !== w || c.height !== h) { c.width = w; c.height = h; }
  }
  ruido(w, h) {
    if (!this.ruidos.length) {
      for (let i = 0; i < 4; i++) {
        const c = document.createElement("canvas");
        c.width = c.height = 192;
        const g = c.getContext("2d"), im = g.createImageData(192, 192);
        for (let p = 0; p < im.data.length; p += 4) { const v = Math.random() * 255; im.data[p] = im.data[p + 1] = im.data[p + 2] = v; im.data[p + 3] = 255; }
        g.putImageData(im, 0, 0);
        this.ruidos.push(c);
      }
    }
    return this.ruidos[(Math.random() * 4) | 0];
  }
  grade(c, w, h, k) {
    const gr = c.createRadialGradient(w / 2, h * 1.05, 10, w / 2, h * 1.05, w * 0.95);
    gr.addColorStop(0, "rgba(70,12,18,.55)"); gr.addColorStop(1, "rgba(70,12,18,0)");
    c.fillStyle = gr; c.fillRect(0, 0, w, h);
    c.strokeStyle = "rgb(34,30,38)"; c.lineWidth = Math.max(1, 2 * k);
    c.beginPath();
    for (let x = 0; x <= w + 1; x += 72 * k) { c.moveTo(x, 0); c.lineTo(x, h); }
    for (let y = 0; y <= h + 1; y += 72 * k) { c.moveTo(0, y); c.lineTo(w, y); }
    c.stroke();
  }
  desenharTomada(g, t, on, w, h, fps) {
    const desenha = (img, iw, ih, fz, fx, fy) => {
      if (!img || !img.naturalWidth) return;
      const v = {on, in: 0, iw, ih, ow: 1080, oh: 1920, zoom: 1, pzoom: 1, n: on, t: on / fps, time: on / fps};
      let z = fz(v);
      z = Math.max(1, Math.min(10, isFinite(z) ? z : 1));
      v.zoom = z;
      let x = fx(v), y = fy(v);
      x = Math.max(0, Math.min(iw - iw / z, isFinite(x) ? x : 0));
      y = Math.max(0, Math.min(ih - ih / z, isFinite(y) ? y : 0));
      const rx = img.naturalWidth / iw, ry = img.naturalHeight / ih;
      g.drawImage(img, x * rx, y * ry, (iw / z) * rx, (ih / z) * ry, 0, 0, w, h);
    };
    if (t.camadas) desenha(t._fundo, t.fundo.w, t.fundo.h, t._fz, t._fx, t._fy);
    desenha(t._img, t.img.w, t.img.h, t._z, t._x, t._y);
  }
  laco() {
    requestAnimationFrame(this.laco);
    const d = this.dados;
    const visivel = this.cv.isConnected && this.cv.offsetParent !== null && !document.hidden;
    if (!visivel) {                                   // saiu da aba Ajustes: o som da prévia para junto
      if (!this.audio.paused) { this.audio.pause(); this._sumiu = true; }
      return;
    }
    if (this._sumiu) { this._sumiu = false; if (this.tocando && this.usaAudio()) this.audio.play().catch(() => {}); }
    if (!d) return;
    this.ajustarTamanho();
    const w = this.cv.width, h = this.cv.height, k = w / 1080, fps = d.fps || 30;
    const t = this.agora();
    const q = Math.floor(t * fps + 1e-6);
    const g = this.cena.getContext("2d");
    g.save();
    g.fillStyle = "#000";
    g.fillRect(0, 0, w, h);
    // cena e tomada do quadro atual
    let cena = d.cenas[d.cenas.length - 1];
    for (const c of d.cenas) if (q >= c.q0 && q < c.q0 + c.n) { cena = c; break; }
    const qs = q - cena.q0;
    let tom = cena.tomadas[cena.tomadas.length - 1];
    for (const tt of cena.tomadas) if (qs >= tt.q0 && qs < tt.q0 + tt.n) { tom = tt; break; }
    const on = Math.max(0, Math.min(tom.n - 1, qs - tom.q0)), tl = on / fps;
    // visual de arquivo (fotos antigas): pouca cor, tom quente e um leve tremido de luz
    if (tom.antigo) g.filter = `saturate(.3) sepia(.28) brightness(${(1 + 0.028 * Math.sin(tl * 41) * Math.sin(tl * 13)).toFixed(3)})`;
    // chicote: borrão de movimento lateral nos 4 primeiros/últimos quadros
    const borrao = (tom.chicote[0] && on < 4) || (tom.chicote[1] && on >= tom.n - 4);
    if (borrao) {
      const tg = this.tmp.getContext("2d");
      tg.clearRect(0, 0, w, h);
      this.desenharTomada(tg, tom, on, w, h, fps);
      const passos = 9, larg = 42 * k;
      for (let i = 0; i < passos; i++) { g.globalAlpha = 1 / (i + 1); g.drawImage(this.tmp, (i / (passos - 1) - 0.5) * larg, 0); }
      g.globalAlpha = 1;
    } else this.desenharTomada(g, tom, on, w, h, fps);
    g.filter = "none";
    // transições na entrada da cena
    const tr = tom.transicao;
    if (tr === "escurecer" || tr === "flash") {
      const a = Math.max(0, 1 - tl / 0.18);
      if (a > 0) { g.fillStyle = tr === "flash" ? `rgba(255,255,255,${a})` : `rgba(0,0,0,${a})`; g.fillRect(0, 0, w, h); }
    } else if (tr === "luz") {
      const f = Math.max(0, 1 - tl / 0.4);
      if (f > 0) {
        g.globalCompositeOperation = "screen";
        g.fillStyle = `rgba(255,150,60,${(0.42 * f).toFixed(3)})`;
        g.fillRect(0, 0, w, h);
        g.globalCompositeOperation = "source-over";
      }
    } else if (tr === "glitch" && tl < 0.24) {
      const tg = this.tmp.getContext("2d");
      tg.clearRect(0, 0, w, h);
      tg.drawImage(this.cena, 0, 0);
      g.globalCompositeOperation = "multiply";
      g.fillStyle = "rgb(0,255,255)";
      g.fillRect(0, 0, w, h);
      g.globalCompositeOperation = "lighter";
      const r = this.tmp.getContext("2d");
      r.globalCompositeOperation = "multiply";
      r.fillStyle = "rgb(255,0,0)";
      r.fillRect(0, 0, w, h);
      r.globalCompositeOperation = "source-over";
      g.drawImage(this.tmp, -24 * k, 6 * k);
      g.globalCompositeOperation = "source-over";
      g.globalAlpha = 0.35;
      const rd = this.ruido();
      g.fillStyle = g.createPattern(rd, "repeat");
      g.fillRect(0, 0, w, h);
      g.globalAlpha = 1;
      if (tl >= 0.07 && tl <= 0.13) { g.fillStyle = "rgba(255,255,255,.14)"; g.fillRect(0, 0, w, h); }
    }
    if (tom.fade_saida) {
      const ini = tom.n / fps - 0.7, a = Math.max(0, Math.min(1, (tl - ini) / 0.7));
      if (a > 0) { g.fillStyle = `rgba(0,0,0,${a})`; g.fillRect(0, 0, w, h); }
    }
    g.restore();
    // filtro do vídeo inteiro (escuro, vinheta, granulado) e, por cima, as legendas
    const c = this.ctx;
    c.save();
    const filtro = d.visual.escuro ? "brightness(.93) contrast(1.12) saturate(.72)" : "none";
    const L = d.layout || {tipo: "tela_cheia"};
    if (L.tipo === "cartao") {                        // 1.8: imagem num cartão de cantos redondos
      if (L.fundo === "desfocado") { c.filter = "blur(" + (12 * k).toFixed(1) + "px) brightness(.68)"; c.drawImage(this.cena, 0, 0); }
      else { c.fillStyle = "#050507"; c.fillRect(0, 0, w, h); if (L.fundo === "grade") this.grade(c, w, h, k); }
      const cx = L.x * k, cy = L.y * k, cw = L.w * k, ch = L.h * k, alt = w * L.h / L.w;
      c.save(); c.beginPath();
      if (c.roundRect) c.roundRect(cx, cy, cw, ch, L.raio * k); else c.rect(cx, cy, cw, ch);
      c.clip(); c.filter = filtro;
      c.drawImage(this.cena, 0, (h - alt) / 2, w, alt, cx, cy, cw, ch);
      c.restore();
    } else if (L.tipo === "dividida") {               // imagem em cima; embaixo, o vídeo da pasta tela_dividida
      c.filter = filtro;
      c.drawImage(this.cena, 0, h / 4, w, h / 2, 0, 0, w, h / 2);
      c.filter = "none";
      const gr = c.createLinearGradient(0, h / 2, 0, h);
      gr.addColorStop(0, "#1b1b24"); gr.addColorStop(1, "#0c0c11");
      c.fillStyle = gr; c.fillRect(0, h / 2, w, h / 2);
      c.fillStyle = "rgba(255,255,255,.38)"; c.font = `600 ${Math.round(30 * k)}px system-ui,sans-serif`; c.textAlign = "center";
      c.fillText("seu vídeo de fundo aqui", w / 2, h * 0.78); c.fillText("(pasta midias\\tela_dividida)", w / 2, h * 0.78 + 40 * k);
      c.textAlign = "start";
    } else {
      c.filter = filtro;
      c.drawImage(this.cena, 0, 0);
    }
    c.filter = "none";
    if (d.visual.vinheta) {
      const gr = c.createRadialGradient(w / 2, h / 2, Math.min(w, h) * 0.35, w / 2, h / 2, Math.hypot(w, h) / 2);
      gr.addColorStop(0, "rgba(0,0,0,0)");
      gr.addColorStop(1, "rgba(0,0,0,.62)");
      c.fillStyle = gr;
      c.fillRect(0, 0, w, h);
    }
    if (d.visual.grao > 0) {
      c.globalAlpha = Math.min(0.4, d.visual.grao * 0.014);
      c.globalCompositeOperation = "overlay";
      c.fillStyle = c.createPattern(this.ruido(), "repeat");
      c.translate(-Math.random() * 190, -Math.random() * 190);
      c.fillRect(0, 0, w + 200, h + 200);
      c.setTransform(1, 0, 0, 1, 0, 0);
      c.globalAlpha = 1;
      c.globalCompositeOperation = "source-over";
    }
    try { ASSMini.desenhar(c, this.ass, t, k, this.fontes); } catch (e) { /* uma marcação estranha não derruba a prévia */ }
    c.restore();
    if (this._ultimoAviso !== Math.floor(t * 4)) { this._ultimoAviso = Math.floor(t * 4); this.aoMudar(); }
  }
}
window.FFExpr = FFExpr;
window.ASSMini = ASSMini;
window.PreviaTocador = PreviaTocador;
