/* Shared by every kit file, loaded first: one definition of each escape, colour and font. Values are the ones the
   kit already used, so the rendered frames do not change. Each file reads them as g.Tokens. */
(function (g) {
  const esc = (s) => String(s ?? '').replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
  g.Tokens = {
    esc,
    clamp,
    F: "font-family:'Nunito',sans-serif;",           // the flat look's type
    GOLD: '#ffcc33',                                  // the flat look's highlight
    CARD_INK: '#14183a', CARD_PAPER: '#fffdf5', CARD_RED: '#e0475b', CARD_GREEN: '#3fa66a', CARD_BLUE: '#4a7bd6',   // cards.js
    SIGNAL_RED: '#c8102e', COLLAGE_INK: '#1b1a17', HILITE: '#ffe14d', COSMIC_GOLD: '#f2c14e',   // HILITE: the highlighter pen over a sentence's key word
   // the collage look (art.js): red is for one thing, ink is the type
    SERIF: "font-family:'Playfair Display',Georgia,serif;",
    TYPER: "font-family:'IBM Plex Mono',monospace;font-weight:600;",
  };
})(typeof window !== 'undefined' ? window : globalThis);
