// Redraws the time-zone ruler with today's clocks, so daylight saving is always right.
window.drawRulers = () => {
  const offset = tz => {
    const now = new Date(), f = new Intl.DateTimeFormat('en-US', { timeZone: tz, hourCycle: 'h23', year: 'numeric', month: 'numeric', day: 'numeric', hour: 'numeric', minute: 'numeric' });
    const p = Object.fromEntries(f.formatToParts(now).map(x => [x.type, +x.value]));
    return Math.round((Date.UTC(p.year, p.month - 1, p.day, p.hour, p.minute) - now) / 9e5) / 4;
  };
  const clock = h => `${Math.floor(h)}:${String(Math.round(h % 1 * 60)).padStart(2, '0')}`;
  for (const r of document.querySelectorAll('.ruler')) for (const row of r.querySelectorAll('.row')) try {
    const move = offset(row.dataset.tz) - 5.5, { start, end, calls } = r.dataset;
    const work = [+start + move, +end + move], late = [+end + move, +calls + move];
    row.querySelectorAll('.work,.calls').forEach(x => x.remove());
    for (const [k, [a, b]] of [['work', work], ['calls', late]]) {
      const l = Math.max(a, 5), e = Math.min(b, 22);
      if (e <= l) continue;
      const u = document.createElement('u'); u.className = k;
      u.style.left = (l - 5) / 17 * 100 + '%'; u.style.width = (e - l) / 17 * 100 + '%';
      row.querySelector('.track').append(u);
    }
    const w = [Math.max(work[0], 9), Math.min(work[1], 17)], c = [Math.max(late[0], 9), Math.min(late[1], 17)];
    let t = w[1] > w[0] ? `We are both at work ${clock(w[0])} to ${clock(w[1])} your time` : '';
    if (c[1] > c[0]) t += t ? `, with booked calls until ${clock(c[1])}.` : `Calls ${clock(c[0])} to ${clock(c[1])} your time. The build moves while you sleep.`;
    else t += t ? '.' : `Calls from ${clock(late[0])} to ${clock(late[1])} your time, before your office opens.`;
    row.querySelector('p').textContent = t;
  } catch { /* the server-drawn row stays */ }
};
window.drawRulers();
// The world map: real daylight for this minute, and the local time in each city.
window.drawWorld = () => {
  const area = document.querySelector('#daylight path');
  if (!area) return;
  const now = new Date(), rad = Math.PI / 180, day = (now - Date.UTC(now.getUTCFullYear(), 0, 1)) / 864e5 + 1;
  let sun = -23.44 * Math.cos(2 * Math.PI * (day + 10) / 365); if (Math.abs(sun) < .5) sun = sun < 0 ? -.5 : .5;
  const hour = now.getUTCHours() + now.getUTCMinutes() / 60, edge = sun < 0 ? 496 : 0; let d = `M0 ${edge}`;
  for (let lon = -170; lon <= 180; lon += 5) d += `L${(lon + 170) * 4} ${((74 - Math.atan(-Math.cos(((hour - 12) * 15 + lon) * rad) / Math.tan(sun * rad)) / rad) * 4).toFixed(1)}`;
  area.setAttribute('d', d + `L1400 ${edge}z`);
  document.querySelectorAll('.world [data-tz]').forEach(t => { t.textContent = ' ' + now.toLocaleTimeString('en-GB', { timeZone: t.dataset.tz, hour: '2-digit', minute: '2-digit' }); });
};
window.drawWorld(); setInterval(window.drawWorld, 20000);
// Lets anyone stop the moving pictures. Each drawing has a still version at its #still address.
const motion = document.getElementById('motion'), still = on => {
  document.documentElement.classList.toggle('still', on);
  document.querySelectorAll('img.art').forEach(i => { i.src = i.getAttribute('src').split('#')[0] + (on ? '#still' : ''); });
  motion.textContent = on ? 'Play moving pictures' : 'Pause moving pictures';
};
if (!matchMedia('(prefers-reduced-motion: reduce)').matches) {
  let off = false; try { off = localStorage.getItem('still') === '1'; } catch { /* storage is blocked */ }
  motion.hidden = false; if (off) still(true);
  motion.addEventListener('click', () => { off = !off; still(off); try { off ? localStorage.setItem('still', '1') : localStorage.removeItem('still'); } catch { /* storage is blocked */ } });
}
document.addEventListener('submit', async e => {
  const f = e.target;
  if (!f.matches('.enquiry')) return;
  e.preventDefault();
  const out = f.querySelector('.status'), b = f.querySelector('button');
  if (document.documentElement.dataset.preview) { out.textContent = 'This is a preview, so nothing was sent. The form works once the site is live.'; return; }
  b.disabled = true; out.textContent = 'Sending…';
  try {
    const r = await fetch(f.action, { method: 'POST', body: new FormData(f), headers: { Accept: 'application/json' } });
    const d = await r.json();
    out.textContent = d.message;
    if (r.ok) { f.reset(); document.dispatchEvent(new Event('enquiry-sent')); }
  } catch { out.textContent = 'That did not go through. Please try again, or write to the email address beside the button.'; }
  b.disabled = false;
});
