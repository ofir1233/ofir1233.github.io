/* v7 - Topics, the UX layer (owner, 29.11: "show UX knowledge"; reference: a case study with a quiet first screen, a fact strip,
   named chapters, a chapter list that follows the reader, and diagrams in place of paragraphs).
   1. On a wide screen the opening holds the first screen alone: its fact strip ends level with the foot of the painted stage, so
      step 01 starts below the fold.
   2. Step 03's plot: the thirteen topics by calls and score, the Topics screen's own demo data (as in v7/topics-hf.js).
   3. The chapter rail in the left margin: it comes in once the opening has gone, marks the chapter being read and fills a hairline
      with how far the reader is through the case. Shown only where the margin has room for it. */
(() => {
  const page = document.querySelector('.in-page.tq-hf');
  if (!page) return;
  const hero = page.querySelector('.in-hero'), stage = page.querySelector('.in-stage');
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;

  /* 1. the opening fills the first screen down to the stage's foot */
  const wide = () => innerWidth >= 1100;
  const sizeHero = () => {
    if (!wide() || !stage) { hero.style.minHeight = ''; return; }
    // the stage's foot on the first screen: its sticky top plus its height (the same at any scroll)
    const top = hero.getBoundingClientRect().top + scrollY, foot = (parseFloat(getComputedStyle(stage).top) || 0) + stage.offsetHeight;
    hero.style.minHeight = Math.max(0, Math.round(foot - top)) + 'px';
  };

  /* 2. calls against score */
  const T = [['Online Booking', 4412, 43], ['Trip Status', 3968, 63], ['E-ticket Delivery', 2451, 72], ['Itinerary Questions', 2377, 43],
    ['Changes & Cancellations', 2206, 34], ['Refunds & Credits', 1583, 36], ['Schedule Changes', 1329, 63], ['Seating & Extras', 1061, 49],
    ['Accessibility Requests', 873, 44], ['Complaints & Follow-up', 702, 72], ['Baggage', 640, 52], ['Loyalty Points', 388, 41], ['Payment Issues', 160, 34]];
  const svg = page.querySelector('.ux-pl');
  const plot = () => {
    if (!svg) return;
    const W = Math.max(280, Math.round(svg.parentElement.clientWidth)), H = Math.round(W * .54);
    const L = 34, R = 12, Tp = 22, B = 30, x = c => L + c / 4500 * (W - L - R);
    // lower scores sit lower, so "many calls, low score" is the bottom right
    const yy = s => H - B - (s - 30) / 50 * (H - Tp - B);
    let g = `<rect class="zone" x="${x(3000)}" y="${yy(50)}" width="${x(4500) - x(3000)}" height="${yy(30) - yy(50)}" rx="6"/>`;
    [30, 50, 70].forEach(s => { g += `<line class="gr" x1="${L}" x2="${W - R}" y1="${yy(s)}" y2="${yy(s)}"/><text class="ax" x="${L - 8}" y="${yy(s) + 4}" text-anchor="end">${s}</text>`; });
    [0, 2000, 4000].forEach(c => { g += `<text class="ax" x="${x(c)}" y="${H - 8}" text-anchor="${c ? 'middle' : 'start'}">${c ? (c / 1000) + 'k' : '0'}</text>`; });
    g += `<text class="ax" x="${W - R}" y="${H - 8}" text-anchor="end">calls</text>`;
    g += `<text class="ax" x="${L - 8}" y="${Tp - 2}" text-anchor="end">score</text>`;
    T.forEach(([n, c, s], i) => { const k = i === 0 ? 'gain' : i === 4 ? 'low' : '';
      g += `<circle class="pt ${k}" cx="${x(c)}" cy="${yy(s)}" r="${k ? 5.5 : 3.5}"><title>${n.replace('&', '&amp;')}: ${c.toLocaleString('en-US')} calls, score ${s}</title></circle>`; });
    g += `<text class="lb gain" x="${x(4500)}" y="${yy(50) - 8}" text-anchor="end">Online Booking · most to gain</text>`;
    g += `<text class="lb low" x="${x(2206) + 10}" y="${yy(34) + 4}">Lowest</text>`;
    svg.setAttribute('viewBox', `0 0 ${W} ${H}`); svg.setAttribute('width', W); svg.setAttribute('height', H); svg.innerHTML = g;
  };

  /* 3. the chapter rail */
  const rail = page.querySelector('.ux-rail');
  const links = rail ? [...rail.querySelectorAll('a')] : [];
  const secs = links.map(a => document.getElementById(a.getAttribute('href').slice(1)));
  const fill = rail && rail.querySelector('.ux-rail-p span');
  const room = () => { const r = page.querySelector('.in-steps').getBoundingClientRect(); return wide() && r.left >= 180; };
  /* where the margin is too narrow for the rail, the chapter reads on from the case's name in the top bar, as a running head:
     "Topics · 03 The decision". The old line lifts and fades (160ms), the new one rises (220ms, after 60ms), as on the other cases */
  const runCh = document.querySelector('.tb-run .tb-ch');
  const names = secs.map(s => { const n = s && s.querySelector('.in-n'); return n ? n.textContent.replace('·', '').replace(/\s+/g, ' ').trim() : ''; });
  const setRun = txt => {
    if (!runCh) return;
    const old = runCh.querySelector('.tb-l:not(.out)');
    if ((old ? old.textContent : '') === txt) return;
    runCh.querySelectorAll('.tb-l.out').forEach(n => n.remove());
    if (old) { if (reduce) old.remove(); else { old.classList.add('out'); setTimeout(() => old.remove(), 220); } }
    if (!txt) return;
    const nu = document.createElement('span'); nu.className = 'tb-l' + (reduce ? '' : ' pre'); nu.textContent = txt; runCh.append(nu);
    if (!reduce) requestAnimationFrame(() => requestAnimationFrame(() => nu.classList.remove('pre')));
  };
  let raf = 0, cur = -2;
  const spy = () => {
    raf = 0; if (!rail) return;
    const show = room(); rail.classList.toggle('fit', show);
    const line = innerHeight * .52, first = secs[0].getBoundingClientRect().top, end = secs[secs.length - 1].getBoundingClientRect().bottom;
    const inside = first < innerHeight * .8 && end > innerHeight * .3;
    let i = 0; secs.forEach((s, k) => { if (s.getBoundingClientRect().top < line) i = k; });
    if (i !== cur) { cur = i; links.forEach((a, k) => { if (k === i) a.setAttribute('aria-current', 'step'); else a.removeAttribute('aria-current'); }); }
    setRun(!show && inside ? names[i] : '');
    if (!show) return;
    rail.classList.toggle('in', inside);
    const p = Math.min(1, Math.max(0, (line - first) / (end - first)));
    if (fill) fill.style.transform = `scaleY(${p.toFixed(3)})`;
  };
  links.forEach((a, k) => a.addEventListener('click', e => {
    e.preventDefault();
    const r = secs[k].getBoundingClientRect();
    scrollTo({ top: scrollY + r.top - innerHeight * .52 + 40, behavior: reduce ? 'auto' : 'smooth' });
  }));

  const all = () => { sizeHero(); plot(); spy(); };
  addEventListener('scroll', () => { if (!raf) raf = requestAnimationFrame(spy); }, { passive: true });
  let rt; addEventListener('resize', () => { clearTimeout(rt); rt = setTimeout(all, 120); });
  all();
  addEventListener('load', all);
})();
