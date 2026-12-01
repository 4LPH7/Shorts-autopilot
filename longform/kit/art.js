/* Explainer scenes: the drawing the LLM made for the scene (S.art, cleaned by explainer.py) in the room layer, brought to
   life on the paused timeline. Moving parts carry a class (bob, drift, swim, sway, spin, pulse, blink); a part with
   data-beat="N" appears when the scene's Nth line starts. Only tweens on tl: nothing runs on its own clock, so every
   frame the renderer seeks to is exact. */
(function (g) {
  const MOVES = {
    bob: (i) => [{ y: 0 }, { y: -16, duration: 1.8 + (i % 3) * 0.35 }],
    drift: (i) => [{ x: -14 }, { x: 14, duration: 3.2 + (i % 3) * 0.6 }],
    swim: (i) => [{ x: -30, rotation: -2 }, { x: 30, rotation: 2, duration: 2.6 + (i % 3) * 0.5 }],
    sway: (i) => [{ rotation: -4 }, { rotation: 4, duration: 1.6 + (i % 3) * 0.3 }],
    pulse: (i) => [{ scale: 1 }, { scale: 1.06, duration: 1.3 + (i % 3) * 0.2 }],
  };
  const { GOLD, F, esc, SERIF, TYPER } = g.Tokens;
  // The two looks: "flat" (white type on the drawing's own colours) and "collage" (S.look: ink on aged paper, one red, a
  // serif for words and a typewriter for labels, like a paper-cut documentary).
  const RED = g.Tokens.SIGNAL_RED, INK = g.Tokens.COLLAGE_INK;
  const CG = g.Tokens.COSMIC_GOLD;
  const pal = (S) => S.look === 'collage'
    ? { f: SERIF, ink: INK, sub: '#5b5140', bar: '#2a2824', hot: RED, axis: '#5b5140', shadow: '', mark: `background:linear-gradient(${g.Tokens.HILITE},${g.Tokens.HILITE}) no-repeat 0 68%/100% 56%;padding:0 .14em;` }
    : S.look === 'cosmic'
      ? { f: F, ink: '#f7f3e8', sub: '#bdb6a2', bar: '#8a8270', hot: CG, axis: '#6f6a5c', shadow: `text-shadow:0 0 22px rgba(242,193,78,.25),0 4px 18px rgba(0,0,0,.6);`, mark: `color:${CG};font-style:italic;` }
      : { f: F, ink: '#fff', sub: '#c9d4f5', bar: '#7fb2ff', hot: GOLD, axis: '#aab4d4', shadow: 'text-shadow:0 6px 28px rgba(0,0,0,.45);', mark: `color:${GOLD};` };
  // cosmic: a deep-space backdrop under every scene. Stars come from a seeded generator (the same every render) and only
  // move on tl tweens, so every seeked frame is exact.
  const rng = (seed) => () => { seed |= 0; seed = (seed + 0x6d2b79f5) | 0; let t = Math.imul(seed ^ (seed >>> 15), 1 | seed); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
  function space(tl, host, S, W, H) {
    const r = rng(7919 * ((S.n || 0) + 1)), far = [], near = [];
    for (let i = 0; i < 150; i++) far.push(`<circle cx="${(r() * W).toFixed(1)}" cy="${(r() * H * 1.1).toFixed(1)}" r="${(0.6 + r() * 1.5).toFixed(2)}" fill="#fff" opacity="${(0.25 + r() * 0.6).toFixed(2)}"/>`);
    for (let i = 0; i < 26; i++) near.push(`<circle class="tw" cx="${(r() * W).toFixed(1)}" cy="${(r() * H * 1.1).toFixed(1)}" r="${(2 + r() * 4).toFixed(1)}" fill="${i % 3 ? '#fff' : CG}" opacity="${(0.12 + r() * 0.25).toFixed(2)}" filter="url(#sp${S.n || 0}b)"/>`);
    host.insertAdjacentHTML('afterbegin', `<div style="position:absolute;inset:0;background:radial-gradient(ellipse at 50% 38%,#1a1812 0%,#07070a 62%,#030304 100%)"></div>` +
      `<svg class="sky" xmlns="http://www.w3.org/2000/svg" width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" style="position:absolute;left:0;top:0">` +
      `<defs><filter id="sp${S.n || 0}b" x="-2" y="-2" width="5" height="5"><feGaussianBlur stdDeviation="3"/></filter></defs>` +
      `<g class="far">${far.join('')}</g><g class="near">${near.join('')}</g></svg>`);
    const sky = host.querySelector('.sky');
    tl.fromTo(sky.querySelector('.far'), { y: 0 }, { y: -H * 0.035, duration: S.dur, ease: 'none' }, 0);       // slow parallax drift
    tl.fromTo(sky.querySelector('.near'), { y: 0 }, { y: -H * 0.09, duration: S.dur, ease: 'none' }, 0);
    sky.querySelectorAll('.tw').forEach((n, i) => tl.fromTo(n, { opacity: 0.08 }, { opacity: 0.45, duration: 1.1 + (i % 5) * 0.35, ease: 'sine.inOut', yoyo: true, repeat: Math.ceil(S.dur / 1.1) }, (i % 7) * 0.2));
  }
  // cosmic: the line-art icon glows and floats; the scene's title sits under it in bold, its last word in gold italic
  function glow(tl, host, svg, S, W, H) {
    const tall = H > W;
    // the illustrator does not always obey: a backdrop it drew (a filled rect over most of the frame) would hide space, so it
    // goes; and every colour is pulled to one warm gold tone, so stray reds and blues still read as glowing line art
    svg.querySelectorAll('rect').forEach((n) => {
      const w = parseFloat(n.getAttribute('width')) || 0, h = parseFloat(n.getAttribute('height')) || 0, f = (n.getAttribute('fill') || '').toLowerCase();
      const pct = (a) => String(n.getAttribute(a) || '').endsWith('%');
      if (f !== 'none' && ((pct('width') && w >= 50) || w >= W * 0.5) && ((pct('height') && h >= 30) || h >= H * 0.3)) n.remove();
    });
    // filled blocks (shelves, a solid person) become glowing outlines: line art, like the rest; small dots stay solid
    svg.querySelectorAll('rect,ellipse,circle,polygon,path').forEach((n) => {
      const f = (n.getAttribute('fill') || getComputedStyle(n).fill || '').toLowerCase();
      if (!f || f === 'none' || f.startsWith('url(') || f === 'transparent') return;
      let b;
      try { b = n.getBBox(); } catch (e) { return; }
      if (b.width * b.height < 600) return;
      if (!n.getAttribute('stroke') || n.getAttribute('stroke') === 'none') { n.setAttribute('stroke', f); n.setAttribute('stroke-width', '5'); }
      n.setAttribute('fill', 'none');                       // none, not a low opacity: the draw-on reveal fades fills back in
      n.style.fill = 'none';
    });
    svg.querySelectorAll('[stroke-width]').forEach((n) => {   // a thick stroke reads as a solid bar: line art stays a hairline
      if ((parseFloat(n.getAttribute('stroke-width')) || 0) > 9) n.setAttribute('stroke-width', '6');
    });
    svg.style.cssText += `;position:absolute;left:0;top:${tall ? -H * 0.06 : 0}px;filter:grayscale(1) sepia(.85) saturate(2.2) brightness(1.12) drop-shadow(0 0 6px rgba(255,236,190,.55)) drop-shadow(0 0 22px rgba(242,193,78,.35))`;
    // the illustrator often draws a small icon in a big canvas: fit the drawing's own bounds to the top half of the frame
    try {
      // the subject's bounds: thin lines spanning the frame (a ground line, a shelf) would make the "fit" no zoom at all
      let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
      svg.querySelectorAll('path,rect,circle,ellipse,polygon,polyline,line').forEach((n) => {
        let r;
        try { r = n.getBBox(); } catch (e) { return; }
        if (r.width * r.height < 4 && r.width < W * 0.5) return;                 // stray dots
        if (r.width > W * 0.8 && r.height < H * 0.03) return;                    // a frame-wide thin line
        x0 = Math.min(x0, r.x); y0 = Math.min(y0, r.y); x1 = Math.max(x1, r.x + r.width); y1 = Math.max(y1, r.y + r.height);
      });
      const b = x1 > x0 ? { x: x0, y: y0, width: x1 - x0, height: y1 - y0 } : svg.getBBox();
      if (b.width > 20 && b.height > 20) {
        const pad = Math.max(b.width, b.height) * 0.1, box = H * (tall ? 0.46 : 0.68);
        svg.setAttribute('viewBox', `${b.x - pad} ${b.y - pad} ${b.width + 2 * pad} ${b.height + 2 * pad}`);
        svg.setAttribute('preserveAspectRatio', 'xMidYMid meet');
        svg.setAttribute('width', W); svg.setAttribute('height', box);
        svg.style.top = `${H * (tall ? 0.1 : 0.05)}px`;
      }
    } catch (e) { /* not laid out: keep the drawing as drawn */ }
    tl.fromTo(svg, { scale: 0.94, opacity: 0, transformOrigin: '50% 45%' }, { scale: 1, opacity: 1, duration: 0.7, ease: 'expo.out' }, 0);
    tl.to(svg, { y: -H * 0.012, duration: Math.max(1, S.dur), ease: 'sine.inOut' }, 0.7);
    if (!S.label) return;
    const P = pal(S), words = S.label.split(/\s+/), fs = Math.round(W * (tall ? 0.072 : 0.04));
    const d = document.createElement('div');
    d.style.cssText = `position:absolute;left:${W * 0.08}px;width:${W * 0.84}px;top:${H * (tall ? 0.6 : 0.78)}px;text-align:center;${P.f}font-weight:900;font-size:${fs}px;line-height:1.08;letter-spacing:.01em;color:${P.ink};${P.shadow}`;
    d.innerHTML = words.map((w, i) => `<span style="display:inline-block;margin:0 .14em;${i === words.length - 1 && words.length > 1 ? P.mark : ''}">${esc(w)}</span>`).join('');
    host.appendChild(d);
    [...d.children].forEach((n, i) => tl.fromTo(n, { opacity: 0, y: fs * 0.4 }, { opacity: 1, y: 0, duration: 0.35, ease: 'power3.out' }, 0.35 + i * 0.09));
  }
  // cosmic finale: a gold particle galaxy that turns and swells under the last lines (S.finale)
  function swirl(tl, host, S, W, H) {
    const r = rng(104729), cx = W / 2, cy = H * 0.46, R = Math.min(W, H) * 0.62, dots = [];
    for (let i = 0; i < 520; i++) {
      const arm = i % 4, k = r(), a = arm * Math.PI / 2 + k * 5.2 + (r() - 0.5) * 0.5, rad = R * (0.04 + k * k * 0.96) * (0.85 + r() * 0.3);
      dots.push(`<circle cx="${(cx + Math.cos(a) * rad).toFixed(1)}" cy="${(cy + Math.sin(a) * rad * 0.92).toFixed(1)}" r="${(0.8 + r() * 2.6 * (1 - k * 0.6)).toFixed(2)}" fill="${r() < 0.75 ? CG : '#fff4d6'}" opacity="${(0.35 + r() * 0.6).toFixed(2)}"/>`);
    }
    host.insertAdjacentHTML('beforeend', `<svg class="gal" xmlns="http://www.w3.org/2000/svg" width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" style="position:absolute;left:0;top:0;filter:drop-shadow(0 0 8px rgba(242,193,78,.6))">` +
      `<radialGradient id="core${S.n || 0}"><stop offset="0" stop-color="#fff6dc" stop-opacity="1"/><stop offset=".25" stop-color="${CG}" stop-opacity=".55"/><stop offset="1" stop-color="${CG}" stop-opacity="0"/></radialGradient>` +
      `<circle class="core" cx="${cx}" cy="${cy}" r="${R * 0.32}" fill="url(#core${S.n || 0})"/><g class="arms">${dots.join('')}</g></svg>`);
    const gal = host.lastElementChild;
    tl.fromTo(gal.querySelector('.arms'), { rotation: 0, scale: 0.55, opacity: 0, svgOrigin: `${cx} ${cy}` }, { rotation: 95, scale: 1.12, opacity: 1, svgOrigin: `${cx} ${cy}`, duration: S.dur, ease: 'power1.out' }, 0);
    tl.fromTo(gal.querySelector('.core'), { scale: 0.4, opacity: 0.2, svgOrigin: `${cx} ${cy}` }, { scale: 1.25, opacity: 1, svgOrigin: `${cx} ${cy}`, duration: S.dur, ease: 'sine.inOut' }, 0);
  }
  const PAPER = '<div style="position:absolute;inset:0;background:#e2d6b8 url(assets/paper.jpg) center/cover"></div>';
  const torn = (n, edge) => {                              // a clip-path with one torn edge ('r' right, 'b' bottom), the same every render
    const pts = [];
    for (let i = 0; i <= n; i++) { const k = (i / n) * 100, j = 96 + ((i * 37) % 5); pts.push(edge === 'r' ? `${j}% ${k}%` : `${100 - k}% ${j}%`); }
    return edge === 'r' ? `polygon(0 0,${pts.join(',')},0 100%)` : `polygon(0 0,100% 0,${pts.join(',')})`;
  };
  // collage: the drawing becomes a photograph pasted on the paper: a white border, a shadow, a little tilt, a red torn strip
  // behind it and a typewritten label (S.label). It drops in, then keeps turning very slowly.
  function frame(tl, host, svg, S, W, H) {
    const tall = H > W, n = S.n || 0, side = n % 2 ? 1 : -1, rot = side * (1.2 + (n % 3) * 0.5);
    const cw = W * (tall ? 0.84 : 0.6), ch = H * (tall ? 0.5 : 0.62), left = (W - cw) / 2 + (tall ? 0 : side * W * 0.06), top = H * (tall ? 0.12 : 0.07);   // clear of the captions
    const mk = (css, html) => { const d = document.createElement('div'); d.style.cssText = 'position:absolute;' + css; d.innerHTML = html || ''; host.appendChild(d); return d; };
    const strip = mk(`left:${left - W * 0.1}px;top:${top + ch * (0.2 + (n % 3) * 0.2)}px;width:${cw + W * 0.2}px;height:${H * (tall ? 0.05 : 0.09)}px;background:${RED};clip-path:${torn(24, 'b')};transform:rotate(${-rot * 1.5}deg)`);
    const card = mk(`left:${left}px;top:${top}px;width:${cw}px;height:${ch}px;box-sizing:border-box;padding:${Math.round(W * 0.011)}px;background:#fbf8ef;box-shadow:0 22px 44px rgba(40,25,5,.45),0 2px 5px rgba(40,25,5,.4)`,
      '<div style="position:relative;width:100%;height:100%;overflow:hidden;background:#d8d2c2"></div>');
    svg.setAttribute('width', '100%');
    svg.setAttribute('height', '100%');
    svg.setAttribute('preserveAspectRatio', 'xMidYMid slice');   // the photograph is cropped to its card, never letterboxed
    card.firstChild.appendChild(svg);
    const tape = `position:absolute;width:${cw * 0.16}px;height:${ch * 0.06}px;background:rgba(222,205,150,.82);box-shadow:0 1px 2px rgba(0,0,0,.2);top:${-ch * 0.03}px;`;
    card.insertAdjacentHTML('beforeend', `<div style="${tape}left:8%;transform:rotate(-7deg)"></div><div style="${tape}right:8%;transform:rotate(5deg)"></div>`);
    const fs = Math.round(W * (tall ? 0.044 : 0.026));
    const label = S.label ? mk(`left:${left - W * 0.02}px;top:${top + ch - fs * 0.6}px;padding:${fs * 0.45}px ${fs * 1.3}px ${fs * 0.4}px ${fs * 0.7}px;background:#efe4c8;color:${INK};${TYPER}font-size:${fs}px;letter-spacing:.06em;white-space:nowrap;clip-path:${torn(9, 'r')};box-shadow:0 6px 14px rgba(40,25,5,.35);transform:rotate(${rot * -1.4}deg)`, esc(S.label)) : null;
    const first = n === 0;                                   // the opening frame is complete: nothing arrives late
    tl.set(card, { rotation: rot, transformOrigin: '50% 50%' }, 0);
    if (!first) tl.fromTo(card, { y: H * 0.07, rotation: rot - side * 6, opacity: 0 }, { y: 0, rotation: rot, opacity: 1, duration: 0.5, ease: 'back.out(1.4)' }, 0.05);
    tl.to(card, { rotation: rot - side * 0.9, duration: Math.max(1, S.dur - 0.7), ease: 'sine.inOut' }, 0.6);
    if (!first) tl.fromTo(strip, { scaleX: 0, transformOrigin: '0 50%' }, { scaleX: 1, duration: 0.45, ease: 'power3.out' }, 0.12);
    if (label && !first) tl.fromTo(label, { scale: 1.5, opacity: 0, transformOrigin: '0 50%' }, { scale: 1, opacity: 1, duration: 0.16, ease: 'power4.in' }, 0.5);
  }
  // show "type": the narration itself as big words, each sentence on screen while it is spoken (stage.js hides the captions)
  function type(tl, host, S, W, H) {
    const tall = H > W, box = document.createElement('div'), P = pal(S);
    box.style.cssText = `position:absolute;left:${W * 0.08}px;width:${W * 0.84}px;top:0;height:${H * (tall ? 0.7 : 0.9)}px;`;
    host.appendChild(box);
    // whole sentences, not caption chunks: word-timed captions come in 3-word pieces, which made a type scene flash 1 to 3
    // words on an empty frame. Each word still lands when it is spoken (its own time), or on a quick stagger when untimed.
    const sents = [];
    let cur = null;
    (S.caps || []).forEach((c) => {
      cur ||= { t: c.t, words: [] };
      const ws = c.words || String(c.text).split(/\s+/).filter(Boolean).map((w, i, a) => ({ w, t: c.t + (i * c.d * 0.7) / a.length }));
      cur.words.push(...ws);
      cur.end = c.t + c.d;
      if (/[.!?]["')]?$/.test(String(c.text).trim())) { sents.push(cur); cur = null; }
    });
    if (cur) sents.push(cur);
    sents.forEach((s, k) => {
      const words = s.words.map((w) => w.w), until = sents[k + 1] ? sents[k + 1].t : Math.max(s.end, S.dur - 0.05);
      const size = Math.round((tall ? 124 : 112) * Math.min(1, Math.sqrt(9 / Math.max(9, words.length))));   // long sentences shrink to fit
      const d = document.createElement('div');
      d.style.cssText = `position:absolute;inset:0;display:flex;flex-wrap:wrap;align-content:center;justify-content:center;gap:0 ${size * 0.28}px;opacity:0;${P.f}font-weight:900;font-size:${size}px;line-height:1.14;color:${P.ink};${P.shadow}`;
      d.innerHTML = words.map((w, i) => `<span style="display:inline-block;${i === words.length - 1 ? P.mark : ''}">${esc(w)}</span>`).join('');
      box.appendChild(d);
      tl.set(d, { opacity: 1 }, s.t);
      tl.set(d, { opacity: 0 }, until);
      [...d.children].forEach((n, i) => tl.fromTo(n, { opacity: 0, y: size * 0.35 }, { opacity: 1, y: 0, duration: 0.24, ease: 'power3.out' }, Math.max(s.t, s.words[i].t - 0.04)));
      if (S.look === 'collage') tl.fromTo(d.lastChild, { backgroundSize: '0% 56%' }, { backgroundSize: '100% 56%', duration: 0.32, ease: 'power3.out' }, s.words[words.length - 1].t + 0.18);   // the pen sweeps the key word
    });
  }
  // show "chart": S.data = {title, values, labels} as full-frame bars that grow one after another, the last one in gold
  function chart(tl, host, S, W, H) {
    const o = S.data || {}, vals = (o.values || []).slice(0, 8), labels = o.labels || [], tall = H > W, P = pal(S);
    if (vals.length < 2) return;
    const x0 = W * 0.1, x1 = W * 0.9, y0 = H * (tall ? 0.24 : 0.28), y1 = H * (tall ? 0.54 : 0.68);   // clear of the captions below
    const mx = Math.max(...vals, 0) || 1, step = (x1 - x0) / vals.length, bw = step * 0.62, fs = Math.round(Math.min(step * 0.3, tall ? 54 : 46));
    const ls = Math.min(fs * 0.8, (step * 1.55) / Math.max(4, ...labels.map((s) => String(s).length)));   // the longest label fits its column
    const txt = (x, y, size, fill, s, cls) => `<text${cls ? ` class="${cls}"` : ''} x="${x}" y="${y}" text-anchor="middle" font-size="${size}" font-weight="900" fill="${fill}" style="${P.f}">${esc(s)}</text>`;
    const bars = vals.map((v, i) => {
      const h = Math.max(6, ((y1 - y0) * Math.max(0, v)) / mx), x = x0 + i * step + (step - bw) / 2, mid = x + bw / 2;
      return `<rect class="b" x="${x}" y="${y1 - h}" width="${bw}" height="${h}" rx="${bw * 0.1}" fill="${i === vals.length - 1 ? P.hot : P.bar}"/>` +
        txt(mid, y1 - h - fs * 0.5, fs, P.ink, Number(v).toLocaleString('en-US'), 'v') + txt(mid, y1 + fs * 1.5, ls, P.sub, labels[i] ?? '');
    }).join('');
    host.insertAdjacentHTML('beforeend', `<svg xmlns="http://www.w3.org/2000/svg" width="${W}" height="${H}" viewBox="0 0 ${W} ${H}">` +
      txt(W / 2, y0 - fs * 2.6, tall ? 68 : 62, P.ink, o.title || '', 'h') + `<line x1="${x0}" y1="${y1}" x2="${x1}" y2="${y1}" stroke="${P.axis}" stroke-width="5"/>${bars}</svg>`);
    const svg = host.lastElementChild, gap = Math.min(0.6, Math.max(0.2, (S.dur - 2) / vals.length));
    tl.fromTo(svg.querySelector('.h'), { opacity: 0 }, { opacity: 1, duration: 0.4 }, 0.2);
    // svgOrigin (the baseline, in the drawing's own units) inside the tween: set separately, GSAP measures a bar already at scale 0
    svg.querySelectorAll('.b').forEach((n, i) => tl.fromTo(n, { scaleY: 0, svgOrigin: `0 ${y1}` }, { scaleY: 1, svgOrigin: `0 ${y1}`, duration: 0.6, ease: 'power3.out' }, 0.6 + i * gap));
    svg.querySelectorAll('.v').forEach((n, i) => tl.fromTo(n, { opacity: 0 }, { opacity: 1, duration: 0.25 }, 1.0 + i * gap));
  }
  // show "line": S.data = {title, values, final, prefix, suffix, decimals} as a line that draws itself from 0.3 to 3.0 s while
  // a big number counts up under its tip, landing on "final" (claude-animation-skills graph). The count is clear of the captions.
  function line(tl, host, S, W, H) {
    const o = S.data || {}, V = (o.values || []).map(Number), tall = H > W, P = pal(S);
    if (V.length < 2) return;
    const X0 = W * 0.11, X1 = W * 0.88, Y1 = H * (tall ? 0.31 : 0.36), Y0 = H * (tall ? 0.56 : 0.68);   // 0 at Y0, the highest value at Y1
    const vmax = Math.max(...V) || 1, last = V[V.length - 1] || 1, FINAL = o.final != null ? Number(o.final) : last, scale = FINAL / last, dec = o.decimals || 0;
    const fmt = (x) => (o.prefix || '') + x.toLocaleString('en-US', { minimumFractionDigits: dec, maximumFractionDigits: dec }) + (o.suffix || '');
    let em = 0;                                              // the widest state's width from fixed per-character widths: nothing is measured
    for (const ch of fmt(FINAL)) em += /[0-9]/.test(ch) ? 0.56 : /[,.]/.test(ch) ? 0.24 : ch === ' ' ? 0.25 : /[A-Z$€£%+]/.test(ch) ? 0.62 : 0.54;
    const size = Math.round(Math.min(tall ? 180 : 150, (W * 0.78) / Math.max(1, em))), ls = tall ? 40 : 34;
    const px = (i) => X0 + (i * (X1 - X0)) / (V.length - 1), py = (v) => Y0 - (v / vmax) * (Y0 - Y1), pts = V.map((v, i) => [px(i), py(v)]);
    let d = `M${pts[0][0]},${pts[0][1]}`;                    // Catmull-Rom -> cubic beziers: one smooth line through every point
    for (let i = 0; i < pts.length - 1; i++) {
      const p0 = pts[Math.max(0, i - 1)], p1 = pts[i], p2 = pts[i + 1], p3 = pts[Math.min(pts.length - 1, i + 2)], k = 0.5 / 3;
      d += ` C${(p1[0] + (p2[0] - p0[0]) * k).toFixed(1)},${(p1[1] + (p2[1] - p0[1]) * k).toFixed(1)} ${(p2[0] - (p3[0] - p1[0]) * k).toFixed(1)},${(p2[1] - (p3[1] - p1[1]) * k).toFixed(1)} ${p2[0]},${p2[1]}`;
    }
    const grid = [Y0, (Y0 + Y1) / 2, Y1].map((y, i) => `<line class="g" x1="${X0}" y1="${y}" x2="${X0}" y2="${y}" stroke="${P.axis}" stroke-width="${i ? 2 : 4}" opacity="${i ? 0.35 : 1}"/>`).join('');
    host.insertAdjacentHTML('beforeend', `<svg xmlns="http://www.w3.org/2000/svg" width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" style="position:absolute;left:0;top:0">${grid}` +
      `<line class="drop" stroke="${P.axis}" stroke-width="3" stroke-dasharray="3 9" opacity="0"/>` +
      `<path class="ln" d="${d}" fill="none" stroke="${P.hot}" stroke-width="${tall ? 9 : 7}" stroke-linecap="round" stroke-linejoin="round"/>` +
      `<circle class="halo" r="13" fill="${P.hot}" opacity="0"/><circle class="tip" r="14" fill="${P.hot}" stroke="${P.ink}" stroke-width="5" opacity="0"/></svg>` +
      `<div style="position:absolute;left:${X0}px;top:${H * (tall ? 0.115 : 0.075)}px;${P.f}font-size:${ls}px;font-weight:700;color:${P.sub};white-space:nowrap">${esc(o.title || '')}</div>` +
      `<div class="num" style="position:absolute;left:${X0 - size * 0.03}px;top:${H * (tall ? 0.145 : 0.12)}px;${P.f}font-size:${size}px;font-weight:900;line-height:1;letter-spacing:-.04em;font-variant-numeric:tabular-nums;white-space:nowrap;color:${P.ink};${P.shadow}"></div>`);
    const num = host.lastElementChild, svg = num.previousElementSibling.previousElementSibling;   // just added: svg, title, number
    const ln = svg.querySelector('.ln'), tip = svg.querySelector('.tip'), halo = svg.querySelector('.halo'), L = ln.getTotalLength(), st = { p: 0 };
    ln.setAttribute('stroke-dasharray', L);
    const show = () => {                                     // a pure function of st.p: every seek lands on the same frame
      const q = st.p * L, pt = ln.getPointAtLength(Math.max(0.01, q));
      ln.setAttribute('stroke-dashoffset', L - q);
      for (const c of [tip, halo]) { c.setAttribute('cx', pt.x); c.setAttribute('cy', pt.y); }
      const v = Math.max(0, ((Y0 - pt.y) / (Y0 - Y1)) * vmax);
      num.textContent = fmt(st.p <= 0 ? 0 : st.p >= 1 ? FINAL : Math.round(v * scale * 10 ** dec) / 10 ** dec);
    };
    show();
    svg.querySelectorAll('.g').forEach((n, i) => tl.to(n, { attr: { x2: X1 }, duration: 0.45, ease: 'power3.out' }, i * 0.06));
    const T0 = 0.3, TD = 2.7, TE = T0 + TD, end = pts[pts.length - 1];
    tl.to(tip, { opacity: 1, duration: 0.15 }, T0);
    tl.fromTo(st, { p: 0 }, { p: 1, duration: TD, ease: 'power1.inOut', onUpdate: show }, T0);
    tl.fromTo(halo, { opacity: 0.22, attr: { r: 13 } }, { opacity: 0, attr: { r: 60 }, duration: 0.7, ease: 'power2.out' }, TE);   // landing: a soft ring
    tl.set(svg.querySelector('.drop'), { attr: { x1: end[0], x2: end[0], y1: end[1] + 22, y2: end[1] + 22 }, opacity: 1 }, TE);  // and a dotted drop
    tl.to(svg.querySelector('.drop'), { attr: { y2: Y0 }, duration: 0.45, ease: 'power2.inOut' }, TE + 0.05);
  }
  // show "draw": the drawing arrives as a whiteboard reveal, each shape outlined in its own colour and then filled in
  function draw(tl, svg, S, W) {
    const nodes = [...svg.querySelectorAll('path,line,polyline,polygon,circle,ellipse,rect')].filter((n) => {
      const w = n.getAttribute('width') || '';
      return !n.closest('defs,clipPath,mask,pattern') && !(n.tagName === 'rect' && (w.endsWith('%') || parseFloat(w) >= W * 0.9));   // not the backdrop
    });
    const step = Math.min(S.dur * 0.55, 7) / Math.max(1, nodes.length);
    nodes.forEach((n, i) => {
      const g = n.closest('[data-beat]'), line = g && (S.lines || [])[(parseInt(g.getAttribute('data-beat'), 10) || 1) - 1];
      const t = line && line.t >= 0.3 ? line.t : 0.25 + i * step, fill = n.getAttribute('fill') || '';
      if ((n.getAttribute('stroke') || 'none') === 'none') {
        n.setAttribute('stroke', fill && fill !== 'none' && !fill.startsWith('url') ? fill : '#fff');
        n.setAttribute('stroke-width', 4);
      }
      n.setAttribute('pathLength', 1);
      n.style.strokeDasharray = 1;
      tl.set(n, { fillOpacity: 0 }, 0);
      tl.fromTo(n, { strokeDashoffset: 1 }, { strokeDashoffset: 0, duration: 0.7, ease: 'power2.inOut' }, t);
      tl.to(n, { fillOpacity: 1, duration: 0.45, ease: 'power1.out' }, t + 0.55);
    });
  }
  function mount(tl, host, S) {
    const [W, H] = S.world || [1920, 1080];
    const C = S.look === 'collage', words = S.show === 'type' || S.show === 'chart' || S.show === 'line';
    const K = S.look === 'cosmic';
    host.innerHTML = (C ? PAPER : '') + ((C || K) && words ? '' : S.art || '');     // on paper or in space, words and bars need no backdrop of their own
    if (K) space(tl, host, S, W, H);
    if (K && S.finale) swirl(tl, host, S, W, H);
    if (S.show === 'type') return type(tl, host, S, W, H);
    if (S.show === 'chart') return chart(tl, host, S, W, H);
    if (S.show === 'line') return line(tl, host, S, W, H);
    const svg = [...host.querySelectorAll(':scope > svg')].find((n) => !n.classList.contains('sky') && !n.classList.contains('gal'));
    if (!svg) return;
    if (C) frame(tl, host, svg, S, W, H);
    if (K) glow(tl, host, svg, S, W, H);
    if (S.show === 'draw') draw(tl, svg, S, W);
    let i = 0;
    for (const [cls, mv] of Object.entries(MOVES)) {
      svg.querySelectorAll('.' + cls).forEach((n) => {
        const [from, to] = mv(i++);
        tl.set(n, { transformOrigin: cls === 'sway' ? '50% 100%' : '50% 50%' }, 0);
        tl.fromTo(n, from, { ...to, ease: 'sine.inOut', yoyo: true, repeat: Math.ceil(S.dur / to.duration) + 1 }, 0);
      });
    }
    svg.querySelectorAll('.spin').forEach((n) => {
      tl.set(n, { transformOrigin: '50% 50%' }, 0);
      tl.fromTo(n, { rotation: 0 }, { rotation: 15 * S.dur, duration: S.dur, ease: 'none' }, 0);
    });
    svg.querySelectorAll('.blink').forEach((n, k) => {
      tl.set(n, { transformOrigin: '50% 50%' }, 0);
      for (let t = 1.2 + k * 0.4; t < S.dur - 0.3; t += 3.4) {
        tl.to(n, { scaleY: 0.1, duration: 0.08 }, t);
        tl.to(n, { scaleY: 1, duration: 0.1 }, t + 0.1);
      }
    });
    svg.querySelectorAll('[data-beat]').forEach((n) => {
      const line = (S.lines || [])[(parseInt(n.getAttribute('data-beat'), 10) || 1) - 1];
      if (!line || line.t < 0.3) return;
      tl.set(n, { opacity: 0 }, 0);
      tl.to(n, { opacity: 1, duration: 0.5, ease: 'power2.out' }, line.t);
    });
  }
  g.Art = { mount };
})(typeof window !== 'undefined' ? window : globalThis);
