/* v7 - Compliance, chapter 03's two small charts (owner, 29.11): one bar per agent, drawn for a thousand agents, stops reading;
   twelve score ranges read the same for any team. Both are drawings of the idea, not data: no axis carries a number. */
(() => {
  const ag = document.querySelector('.es-spread .ag'), rg = document.querySelector('.es-spread .rg');
  if (!ag || !rg) return;
  // a fixed pseudo-random sequence, so the drawing is the same on every visit
  let seed = 7; const rnd = () => (seed = (seed * 9301 + 49297) % 233280) / 233280;
  let a = ''; for (let i = 0; i < 120; i++) { const h = 14 + rnd() * 50; a += `<rect x="${(i * 200 / 120).toFixed(2)}" y="${(72 - h).toFixed(1)}" width="1" height="${h.toFixed(1)}"/>`; }
  ag.innerHTML = a;
  const H = [4, 6, 9, 13, 18, 24, 30, 34, 40, 46, 30, 14], w = 200 / 12;
  let r = ''; H.forEach((h, i) => { r += `<rect class="${(i + 1) * 100 / 12 <= 70 ? 'lo' : ''}" x="${(i * w + 1).toFixed(1)}" y="${72 - h * 1.3}" width="${(w - 2).toFixed(1)}" height="${h * 1.3}" rx="1.5"/>`; });
  r += `<line x1="${200 * .7}" x2="${200 * .7}" y1="4" y2="76"/>`;
  rg.innerHTML = r;
})();
