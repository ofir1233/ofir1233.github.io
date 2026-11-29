/* v7 - the case page as one centred column (v7/case-flow.css; owner, 29.11). Two jobs:
   1. Scenes. The stories drawn as .aw-sc scenes (Compliance, and the cases on v7/wf-story.js) keep their stage in <template id="case-stage">.
      Each .ux-vis[data-step=n] gets its own copy holding only scene n, fitted to it as wf-story.js fits the sticky stage. The scene is
      still until it comes into view; then it settles (420ms) and plays its one motion (.go), and counts what it counts, once.
      (Topics draws its own scenes: v7/topics-hf.js.)
   2. The chapter rail in the left margin: it comes in once the first chapter does, marks the chapter being read and fills a hairline
      with how far the reader is through the case. Where the margin is too narrow, the chapter reads on from the case's name in the
      top bar instead: "Compliance · 03 The decision". */
(() => {
  const page = document.querySelector('.in-page.ux-c');
  if (!page) return;
  const calm = () => matchMedia('(prefers-reduced-motion: reduce)').matches;
  const phone = () => innerWidth <= 860;

  /* 1. one scene per chapter */
  const tpl = document.getElementById('case-stage'), holders = [...page.querySelectorAll('.ux-vis[data-step]')];
  if (tpl && holders.length) {
    const count = s => s.querySelectorAll('[data-to]').forEach(el => { const a = +el.dataset.from, b = +el.dataset.to, d = +el.dataset.dur || 1200, f = v => Math.round(v).toLocaleString('en-US');
      clearInterval(el._t); el.textContent = f(calm() ? b : a); if (calm()) return;
      const t0 = performance.now() + (+el.dataset.at || 0);
      el._t = setInterval(() => { const p = Math.min(1, Math.max(0, (performance.now() - t0) / d)); el.textContent = f(a + (b - a) * (1 - Math.pow(1 - p, 3))); if (p >= 1) clearInterval(el._t); }, 40); });
    const scenes = holders.map(h => {
      h.append(tpl.content.cloneNode(true));
      const stage = h.querySelector('.in-stage'), sv = stage.querySelector('.in-sv'), n = +h.dataset.step, all = [...sv.querySelectorAll('.aw-sc')];
      all.forEach((s, i) => { if (i !== n) s.remove(); });
      const sc = all[n]; sv.dataset.s = n; stage.style.setProperty('--s', n);
      stage.style.setProperty('--sky', (all.length > 1 ? n / (all.length - 1) * 100 : 0).toFixed(1) + '%');
      /* the room and the fit, as wf-story.js does it for a high-fidelity story */
      const inset = () => { const W = stage.clientWidth, H = stage.clientHeight; return phone() ? { x: 14, t: 20, b: 40 } : { x: Math.round(W * .06), t: Math.round(H * .075), b: Math.round(H * .085) + 24 }; };
      const room = () => { const m = inset(), w = stage.clientWidth - 2 * m.x, h = stage.clientHeight - m.t - m.b, base = phone() ? 400 : 540; return [base, Math.round(base * h / w)]; };
      const frame = () => { const [RW, RH] = room(); let x1 = 1e9, y1 = 1e9, x2 = -1e9, y2 = -1e9;
        [...sc.children].forEach(c => { if (!c.offsetParent && getComputedStyle(c).display === 'none') return; x1 = Math.min(x1, c.offsetLeft); y1 = Math.min(y1, c.offsetTop); x2 = Math.max(x2, c.offsetLeft + c.offsetWidth); y2 = Math.max(y2, c.offsetTop + c.offsetHeight); });
        if (x2 < x1) return;
        const w = x2 - x1, hh = y2 - y1, k = Math.min(RW / w, RH / hh, 1.45);
        sc.style.setProperty('--k', k.toFixed(4)); sc.style.setProperty('--tx', ((RW - w * k) / 2 - x1 * k).toFixed(1) + 'px'); sc.style.setProperty('--ty', ((RH - hh * k) / 2 - y1 * k).toFixed(1) + 'px'); };
      const fit = () => { const [RW, RH] = room(), m = inset(), w = stage.clientWidth - 2 * m.x, h = stage.clientHeight - m.t - m.b, s = Math.min(w / RW, h / RH, 1.3);
        sv.style.transform = `translate(${m.x + (w - RW * s) / 2 - 30 * s}px, ${m.t + (h - RH * s) / 2 - 40 * s}px) scale(${s})`; };
      const size = () => { frame(); fit(); };
      size(); sc.classList.add('on');
      return { h, size, play() { const go = () => { sc.classList.add('go'); count(sc); }; if (calm()) go(); else setTimeout(go, 200); } };
    });
    addEventListener('resize', () => scenes.forEach(s => s.size()));
    if (document.fonts) document.fonts.ready.then(() => scenes.forEach(s => s.size()));
    if ('IntersectionObserver' in window) {
      /* a scene starts as soon as its top is a fifth of the screen into view, so the reader never meets an empty painting */
      const io = new IntersectionObserver(es => es.forEach(e => { if (e.isIntersecting) { io.unobserve(e.target); scenes.find(s => s.h === e.target).play(); } }), { rootMargin: '0px 0px -20% 0px', threshold: 0 });
      /* the cover is the first thing seen: it plays as the page opens */
      scenes.forEach(s => { if (s.h.classList.contains('ux-cover')) s.play(); else io.observe(s.h); });
    } else scenes.forEach(s => s.play());
  }

  /* 2. the chapter rail, or the running head */
  const rail = page.querySelector('.ux-rail');
  if (!rail) return;
  const links = [...rail.querySelectorAll('a')];
  const secs = links.map(a => document.getElementById(a.getAttribute('href').slice(1)));
  if (!secs.every(Boolean)) return;
  const fill = rail.querySelector('.ux-rail-p span'), lead = page.querySelector('.ux-hero');
  const room = () => innerWidth >= 1100 && lead.getBoundingClientRect().left >= 190;
  const runCh = document.querySelector('.tb-run .tb-ch');
  const names = secs.map(s => { const n = s.querySelector('.in-n'); return n ? n.textContent.replace('·', '').replace(/\s+/g, ' ').trim() : ''; });
  const setRun = txt => {
    if (!runCh) return;
    const old = runCh.querySelector('.tb-l:not(.out)');
    if ((old ? old.textContent : '') === txt) return;
    runCh.querySelectorAll('.tb-l.out').forEach(n => n.remove());
    if (old) { if (calm()) old.remove(); else { old.classList.add('out'); setTimeout(() => old.remove(), 220); } }
    if (!txt) return;
    const nu = document.createElement('span'); nu.className = 'tb-l' + (calm() ? '' : ' pre'); nu.textContent = txt; runCh.append(nu);
    if (!calm()) requestAnimationFrame(() => requestAnimationFrame(() => nu.classList.remove('pre')));
  };
  let raf = 0, cur = -2;
  const spy = () => {
    raf = 0;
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
    scrollTo({ top: scrollY + secs[k].getBoundingClientRect().top - innerHeight * .52 + 40, behavior: calm() ? 'auto' : 'smooth' });
  }));
  addEventListener('scroll', () => { if (!raf) raf = requestAnimationFrame(spy); }, { passive: true });
  addEventListener('resize', () => { if (!raf) raf = requestAnimationFrame(spy); });
  spy(); addEventListener('load', spy);
})();
