// Loaded only when the owner has added ads, analytics or chat in the admin. Nothing from another company loads before "Accept".
(() => {
  const cfg = JSON.parse(document.getElementById('tag-settings').textContent), KEY = 'choice';
  const read = () => { try { const c = JSON.parse(localStorage.getItem(KEY)); return c && c.v === cfg.version && Date.now() - c.at < 180 * 864e5 ? c.yes : null; } catch { return null; } };
  const save = yes => { try { localStorage.setItem(KEY, JSON.stringify({ yes, v: cfg.version, at: Date.now() })); } catch { /* asked again next time */ } };
  const attempt = f => { try { f(); } catch (e) { console.warn('A script added in the admin failed:', e); } };
  const script = src => { const s = document.createElement('script'); s.async = true; s.src = src; document.head.append(s); };
  let loaded = false;

  const google = () => {
    window.dataLayer = window.dataLayer || [];
    window.gtag = function () { window.dataLayer.push(arguments); };
    gtag('consent', 'default', { ad_storage: 'granted', ad_user_data: 'granted', ad_personalization: 'granted', analytics_storage: 'granted' });
    gtag('js', new Date());
    for (const id of [cfg.ads, cfg.ga].filter(Boolean)) gtag('config', id);
    script('https://www.googletagmanager.com/gtag/js?id=' + (cfg.ga || cfg.ads));
  };
  const meta = () => {
    const f = window.fbq = window._fbq = function () { f.callMethod ? f.callMethod.apply(f, arguments) : f.queue.push(arguments); };
    f.push = f; f.loaded = true; f.version = '2.0'; f.queue = [];
    script('https://connect.facebook.net/en_US/fbevents.js');
    fbq('init', cfg.pixel); fbq('track', 'PageView');
  };
  // Pasted code runs piece by piece, so one broken snippet cannot stop the page or the others.
  const pasted = code => {
    const t = document.createElement('template'); t.innerHTML = code;
    for (const n of [...t.content.childNodes]) attempt(() => {
      const revive = old => { const s = document.createElement('script'); for (const a of old.attributes) s.setAttribute(a.name, a.value); s.textContent = old.textContent; return s; };
      if (n.nodeName === 'SCRIPT') return document.body.append(revive(n));
      n.querySelectorAll?.('script').forEach(s => s.replaceWith(revive(s)));
      document.body.append(n);
    });
  };
  const load = () => {
    if (loaded) return; loaded = true;
    document.write = document.writeln = () => {};  // would erase a page that has finished loading
    if (cfg.ads || cfg.ga) attempt(google);
    if (cfg.pixel) attempt(meta);
    for (const c of [cfg.head, cfg.chat]) if (c) attempt(() => pasted(c));
  };
  document.addEventListener('enquiry-sent', () => {
    if (!loaded) return;
    attempt(() => { if (cfg.ads && cfg.label) gtag('event', 'conversion', { send_to: cfg.ads + '/' + cfg.label }); });
    attempt(() => { if (cfg.ga) gtag('event', 'generate_lead'); });
    attempt(() => { if (cfg.pixel) fbq('track', 'Lead'); });
  });

  const ask = () => {
    document.querySelector('.consent')?.remove();
    const box = document.createElement('section'); box.className = 'consent'; box.setAttribute('aria-label', 'Cookie choices');
    const p = document.createElement('p'); p.textContent = `May this site use ${cfg.names}? These come from other companies and may set cookies. The site works the same if you say no. `;
    const more = document.createElement('a'); more.href = '/privacy/'; more.textContent = 'Privacy'; p.append(more);
    const row = document.createElement('div');
    for (const [text, yes] of [['Reject', false], ['Accept', true]]) {
      const b = document.createElement('button'); b.type = 'button'; b.textContent = text;
      b.onclick = () => { save(yes); box.remove(); if (yes) load(); else if (loaded) location.reload(); };
      row.append(b);
    }
    box.append(p, row); document.body.append(box);
  };
  const button = document.getElementById('cookie-choices'); button.onclick = ask;
  const said = read(), start = () => (window.requestIdleCallback || setTimeout)(() => said ? load() : ask());
  if (said === false || (said === null && navigator.globalPrivacyControl)) return;
  document.readyState === 'complete' ? start() : addEventListener('load', start);
})();
