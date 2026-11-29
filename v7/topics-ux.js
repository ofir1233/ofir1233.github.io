/* v7 - Topics, step 03's plot (owner, 29.11): the thirteen topics by calls and score, the Topics screen's own demo data (as in
   v7/topics-hf.js). The rest of the page's structure is v7/case-flow.js. */
(() => {
  const page = document.querySelector('.in-page.tq-hf');
  if (!page) return;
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

  plot();
  let rt; addEventListener('resize', () => { clearTimeout(rt); rt = setTimeout(plot, 120); });
})();
