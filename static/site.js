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

// Motion. Everything below is extra: without it, or when the visitor's system asks for less movement, the page simply stands still.
const calm = matchMedia('(prefers-reduced-motion: reduce)').matches;
if (!calm) document.documentElement.classList.add('motion');

function tick() {
  for (const box of document.querySelectorAll('.clocks [data-tz]')) try {
    const [h, m] = new Intl.DateTimeFormat('en-GB', { timeZone: box.dataset.tz, hourCycle: 'h23', hour: '2-digit', minute: '2-digit' }).format().split(':');
    const day = new Intl.DateTimeFormat('en-GB', { timeZone: box.dataset.tz, weekday: 'short' }).format(), away = /Sat|Sun/.test(day);
    const t = box.querySelector('time'); if (t.textContent !== `${h}:${m}`) t.textContent = t.dateTime = `${h}:${m}`;
    const sky = box.querySelector('.sky'); sky.classList.add('on'); sky.firstElementChild.style.left = (+h + m / 60) / 24 * 100 + '%';
    if (box.dataset.tz === 'Asia/Kolkata') box.querySelector('small').textContent = away ? 'Weekend here. I answer on Monday' : h >= 10 && h < 19 ? 'Inside my working day' : h >= 19 && h < 22 ? 'Evening, kept for booked calls' : 'Outside my hours. I answer from 10:00';
  } catch { /* the plain text stays */ }
}

let stop;
function start() {
  stop?.abort(); stop = new AbortController();
  window.drawRulers(); tick();
  document.querySelectorAll('.stack .project').forEach((x, i) => x.style.setProperty('--n', i));
  stage(document.querySelector('.stage'), stop.signal);
  if (!('IntersectionObserver' in window)) return;
  // The round contact buttons step aside where the form or the footer already offers the same.
  const near = new Set(), float = document.querySelector('.float'), guard = new IntersectionObserver(all => {
    all.forEach(x => near[x.isIntersecting ? 'add' : 'delete'](x.target)); float.classList.toggle('away', near.size > 0);
  }, { rootMargin: '0px 0px -90px 0px' });
  if (float) document.querySelectorAll('.enquiry, .foot').forEach(x => guard.observe(x));
  stop.signal.addEventListener('abort', () => guard.disconnect());
  if (calm) return;
  const late = [...document.querySelectorAll('main :is(.band h2, .head p, .stick p, .post, .project, .index li, .terms > *, .row, .flow li, .shots figure, blockquote)')].filter(x => !x.closest('.stack .project') || x.matches('.project')).filter(x => !x.parentElement.closest('.post, .project')).filter(x => x.getBoundingClientRect().top > innerHeight * .92);
  const eye = new IntersectionObserver(all => all.filter(x => x.isIntersecting).forEach((x, i) => {
    x.target.style.setProperty('--i', Math.min(i, 5)); x.target.classList.add('seen'); x.target.classList.remove('wait'); eye.unobserve(x.target);
    setTimeout(() => x.target.classList.remove('seen'), 1800);
  }), { rootMargin: '0px 0px -7% 0px' });
  late.forEach(x => { x.classList.add('wait'); eye.observe(x); });
  stop.signal.addEventListener('abort', () => eye.disconnect());
}

// The scenes beside the heading: websites, apps, AI automation. Each stays for eight seconds.
function stage(box, signal) {
  if (!box) return;
  const tabs = [...box.querySelectorAll('[data-show]')], hold = box.querySelector('.hold');
  const show = k => {
    box.dataset.scene = k;
    tabs.forEach(t => t.setAttribute('aria-pressed', t.dataset.show === k));
    document.querySelectorAll('.hero em').forEach(w => w.classList.toggle('on', w.dataset.word === k));
  };
  tabs.forEach((t, i) => {
    t.addEventListener('click', () => show(t.dataset.show), { signal });
    // The line under a tab is the timer, so pausing it pauses everything.
    t.addEventListener('animationend', e => { if (e.animationName === 'fill') show(tabs[(i + 1) % tabs.length].dataset.show); }, { signal });
  });
  hold.addEventListener('click', () => hold.setAttribute('aria-label', box.classList.toggle('held') ? 'Play the animation' : 'Pause the animation'), { signal });
  const eye = 'IntersectionObserver' in window && new IntersectionObserver(([x]) => box.classList.toggle('rest', !x.isIntersecting));
  if (eye) { eye.observe(box); signal.addEventListener('abort', () => eye.disconnect()); }
  show('web');
}

// The header steps aside while reading down and returns on the way up.
let before = 0;
addEventListener('scroll', () => {
  const y = scrollY, top = document.querySelector('.top');
  if (Math.abs(y - before) < 6) return;
  top.classList.toggle('up', y > before && y > 300 && !top.querySelector('.menu[open]')); before = y;
}, { passive: true });
addEventListener('beforeprint', () => document.querySelectorAll('.wait').forEach(x => x.classList.remove('wait')));
setInterval(tick, 10000);
start(); window.startPage = start;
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
