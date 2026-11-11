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
  const GOLD = '#ffcc33', F = "font-family:'Nunito',sans-serif;";
  const esc = (s) => String(s ?? '').replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  // show "type": the narration itself as big words, each sentence on screen while it is spoken (stage.js hides the captions)
  function type(tl, host, S, W, H) {
    const tall = H > W, box = document.createElement('div');
    box.style.cssText = `position:absolute;left:${W * 0.08}px;width:${W * 0.84}px;top:0;height:${H * (tall ? 0.7 : 0.9)}px;`;
    host.appendChild(box);
    (S.caps || []).forEach((c) => {
      const words = String(c.text).split(/\s+/).filter(Boolean);
      const size = Math.round((tall ? 124 : 112) * Math.min(1, Math.sqrt(9 / Math.max(9, words.length))));   // long sentences shrink to fit
      const d = document.createElement('div');
      d.style.cssText = `position:absolute;inset:0;display:flex;flex-wrap:wrap;align-content:center;justify-content:center;gap:0 ${size * 0.28}px;opacity:0;${F}font-weight:900;font-size:${size}px;line-height:1.14;color:#fff;text-shadow:0 6px 28px rgba(0,0,0,.45)`;
      d.innerHTML = words.map((w, i) => `<span style="display:inline-block${i === words.length - 1 ? `;color:${GOLD}` : ''}">${esc(w)}</span>`).join('');
      box.appendChild(d);
      tl.set(d, { opacity: 1 }, c.t);
      tl.set(d, { opacity: 0 }, c.t + c.d);
      const step = Math.min(0.22, (c.d * 0.7) / Math.max(1, words.length));
      [...d.children].forEach((n, i) => tl.fromTo(n, { opacity: 0, y: size * 0.35 }, { opacity: 1, y: 0, duration: 0.28, ease: 'power3.out' }, c.t + i * step));
    });
  }
  // show "chart": S.data = {title, values, labels} as full-frame bars that grow one after another, the last one in gold
  function chart(tl, host, S, W, H) {
    const o = S.data || {}, vals = (o.values || []).slice(0, 8), labels = o.labels || [], tall = H > W;
    if (vals.length < 2) return;
    const x0 = W * 0.1, x1 = W * 0.9, y0 = H * (tall ? 0.24 : 0.28), y1 = H * (tall ? 0.54 : 0.68);   // clear of the captions below
    const mx = Math.max(...vals, 0) || 1, step = (x1 - x0) / vals.length, bw = step * 0.62, fs = Math.round(Math.min(step * 0.3, tall ? 54 : 46));
    const ls = Math.min(fs * 0.8, (step * 1.55) / Math.max(4, ...labels.map((s) => String(s).length)));   // the longest label fits its column
    const txt = (x, y, size, fill, s, cls) => `<text${cls ? ` class="${cls}"` : ''} x="${x}" y="${y}" text-anchor="middle" font-size="${size}" font-weight="900" fill="${fill}" style="${F}">${esc(s)}</text>`;
    const bars = vals.map((v, i) => {
      const h = Math.max(6, ((y1 - y0) * Math.max(0, v)) / mx), x = x0 + i * step + (step - bw) / 2, mid = x + bw / 2;
      return `<rect class="b" x="${x}" y="${y1 - h}" width="${bw}" height="${h}" rx="${bw * 0.1}" fill="${i === vals.length - 1 ? GOLD : '#7fb2ff'}"/>` +
        txt(mid, y1 - h - fs * 0.5, fs, '#fff', Number(v).toLocaleString('en-US'), 'v') + txt(mid, y1 + fs * 1.5, ls, '#c9d4f5', labels[i] ?? '');
    }).join('');
    host.insertAdjacentHTML('beforeend', `<svg xmlns="http://www.w3.org/2000/svg" width="${W}" height="${H}" viewBox="0 0 ${W} ${H}">` +
      txt(W / 2, y0 - fs * 2.6, tall ? 68 : 62, '#fff', o.title || '', 'h') + `<line x1="${x0}" y1="${y1}" x2="${x1}" y2="${y1}" stroke="#aab4d4" stroke-width="5"/>${bars}</svg>`);
    const svg = host.lastElementChild, gap = Math.min(0.6, Math.max(0.2, (S.dur - 2) / vals.length));
    tl.fromTo(svg.querySelector('.h'), { opacity: 0 }, { opacity: 1, duration: 0.4 }, 0.2);
    // svgOrigin (the baseline, in the drawing's own units) inside the tween: set separately, GSAP measures a bar already at scale 0
    svg.querySelectorAll('.b').forEach((n, i) => tl.fromTo(n, { scaleY: 0, svgOrigin: `0 ${y1}` }, { scaleY: 1, svgOrigin: `0 ${y1}`, duration: 0.6, ease: 'power3.out' }, 0.6 + i * gap));
    svg.querySelectorAll('.v').forEach((n, i) => tl.fromTo(n, { opacity: 0 }, { opacity: 1, duration: 0.25 }, 1.0 + i * gap));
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
    host.innerHTML = S.art || '';
    if (S.show === 'type') return type(tl, host, S, W, H);
    if (S.show === 'chart') return chart(tl, host, S, W, H);
    const svg = host.querySelector('svg');
    if (!svg) return;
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
