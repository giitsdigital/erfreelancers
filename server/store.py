"""Settings, guides and enquiries in SQLite, and the pages built from them."""
import hashlib, html, json, os, pathlib, re, sqlite3
import markdown
import posts

ROOT = pathlib.Path(os.environ.get("SITE_DIR", pathlib.Path(__file__).parent.parent / "site")).resolve()
DATA = pathlib.Path(os.environ.get("DATA_DIR", "/data"))
URL, EMAIL = "https://erfreelancers.com", "rajeev@pytechdigital.com"  # what the built pages contain
KEYS = ("phone", "whatsapp", "email", "gsc", "gsc_file", "meta_domain", "ads", "label", "ga", "pixel", "head", "chat", "password", "booking", "linkedin", "github", "price_web", "price_app", "price_ai", "price_shop")
START = {"phone": "+91 97116 23561", "whatsapp": "+91 97116 23561", "linkedin": "https://www.linkedin.com/in/rajeev90/"}  # used until the owner saves something else, or empties it, in the admin
SHELL = (ROOT / "_admin/guide.html").read_text()
S = {}
WA_ICON = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M17.472 14.382c-.297-.149-1.758-.867-2.03-.967-.273-.099-.471-.148-.67.15-.197.297-.767.966-.94 1.164-.173.199-.347.223-.644.075-.297-.15-1.255-.463-2.39-1.475-.883-.788-1.48-1.761-1.653-2.059-.173-.297-.018-.458.13-.606.134-.133.298-.347.446-.52.149-.174.198-.298.298-.497.099-.198.05-.371-.025-.52-.075-.149-.669-1.612-.916-2.207-.242-.579-.487-.5-.669-.51-.173-.008-.371-.01-.57-.01-.198 0-.52.074-.792.372-.272.297-1.04 1.016-1.04 2.479 0 1.462 1.065 2.875 1.213 3.074.149.198 2.096 3.2 5.077 4.487.709.306 1.262.489 1.694.625.712.227 1.36.195 1.871.118.571-.085 1.758-.719 2.006-1.413.248-.694.248-1.289.173-1.413-.074-.124-.272-.198-.57-.347m-5.421 7.403h-.004a9.87 9.87 0 01-5.031-1.378l-.361-.214-3.741.982.998-3.648-.235-.374a9.86 9.86 0 01-1.51-5.26c.001-5.45 4.436-9.884 9.888-9.884 2.64 0 5.122 1.03 6.988 2.898a9.825 9.825 0 012.893 6.994c-.003 5.45-4.437 9.884-9.885 9.884m8.413-18.297A11.815 11.815 0 0012.05 0C5.495 0 .16 5.335.157 11.892c0 2.096.547 4.142 1.588 5.945L.057 24l6.305-1.654a11.882 11.882 0 005.683 1.448h.005c6.554 0 11.89-5.335 11.893-11.893a11.821 11.821 0 00-3.48-8.413Z"/></svg>'
MAIL_ICON = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3 5h18v14H3zM3.5 6l8.500 7 8.500-7" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"/></svg>'

def db():
    con = sqlite3.connect(DATA / "enquiries.db", timeout=10); con.row_factory = sqlite3.Row
    return con

def setup():
    with db() as con: con.executescript("""create table if not exists enquiries(id integer primary key, at text default (datetime('now')), name text, email text, country text, need text, message text, emailed integer default 0);
        create table if not exists settings(key text primary key, value text not null);
        create table if not exists guides(id integer primary key, slug text unique not null, title text, h1 text, descr text, lead text, body text, art text, live integer default 0, born text, updated text);""" + posts.TABLE)
    posts.seed(); load()

def load():
    with db() as con: found = {r["key"]: r["value"] for r in con.execute("select * from settings")}
    S.clear(); S.update({k: found.get(k, START.get(k, "")) for k in KEYS}); S["email"] = S["email"] or EMAIL; pages.clear()

def save(values):
    with db() as con: con.executemany("insert into settings values(?,?) on conflict(key) do update set value=excluded.value", [(k, v) for k, v in values.items() if k in KEYS])
    load()

def backup():
    """One copy a day beside the database, kept for a week."""
    import datetime as dt
    folder = DATA / "backups"; new = folder / f"{dt.date.today()}.db"
    if new.exists(): return
    folder.mkdir(exist_ok=True)
    with sqlite3.connect(DATA / "enquiries.db", timeout=10) as con: con.execute("vacuum into ?", (str(new),))
    for f in sorted(folder.glob("*.db"))[:-7]: f.unlink()
    posts.tidy()

# ---- reading what the owner pasted: a bare code or the whole snippet both work
def read_phone(t):
    t = " ".join(t.split())
    if t and not (re.fullmatch(r"\+?[\d ()\-.]{7,24}", t) and 7 <= len(re.sub(r"\D", "", t)) <= 15): raise ValueError("The phone number should contain only digits, spaces and a + at the start, for example +91 98765 43210.")
    if t and not t.startswith("+"): raise ValueError("Start the number with + and the country code (+91 for India), so clients abroad can call it.")
    return t
def read_email(t):
    t = t.strip()
    if t and not re.fullmatch(r"[\w.+-]+@[\w-]+(\.[\w-]+)+", t): raise ValueError("That email address does not look right.")
    return t
def pick(t, name, *patterns):
    t = t.strip()
    if not t: return ""
    for p in patterns:
        m = re.search(p, t)
        if m: return m[1]
    raise ValueError(f"I could not find the {name} in what you pasted. Copy it again and paste the whole thing.")
def read_link(*hosts):
    def read(t):
        t = t.strip()
        if t and not t.startswith("http"): t = "https://" + t
        m = re.fullmatch(r"https://([a-z0-9.-]+\.[a-z]{2,})(/[^\s\"'<>]*)?", t)
        if t and not (m and (not hosts or any(m[1] == h or m[1].endswith("." + h) for h in hosts))): raise ValueError("This link does not look right" + (f". It should be on {hosts[0]}." if hosts else ". Copy it from the browser's address bar."))
        return t
    return read
def read_price(t):
    t = " ".join(t.split())[:80]
    if t and not re.search(r"\d", t): raise ValueError("Write the price with a number, for example $900 / £700 / €800.")
    return t
PRICES = (("price_web", "Business website"), ("price_app", "Mobile app, first version"), ("price_ai", "One AI automation"), ("price_shop", "Online store"))
def read_gsc(t):
    t = t.strip(); f = re.search(r"\bgoogle[0-9a-f]{8,}\.html\b", t)
    if f: return {"gsc": "", "gsc_file": f[0]}
    return {"gsc": pick(t, "Search Console code", r"""google-site-verification["']?\s+content=["']([\w-]{20,})""", r"google-site-verification[=:]\s*([\w-]{20,})", r"^([\w-]{20,})$"), "gsc_file": ""}
def read_meta(t): return pick(t, "Meta domain code", r"""facebook-domain-verification["']?\s+content=["'](\w{16,})""", r"facebook-domain-verification=(\w{16,})", r"^(\w{16,})$")
def read_pixel(t): return pick(t, "Meta Pixel ID", r"""init["']\s*,\s*["'](\d{8,20})""", r"^(\d{8,20})$")
def read_ads(t): return pick(t, "Google Ads ID (it starts with AW-)", r"\b(AW-\d{6,14})\b")
def read_label(t): return pick(t, "conversion label", r"AW-\d+/([\w-]{8,40})", r"^([\w-]{8,40})$")
def read_ga(t): return pick(t, "Analytics ID (it starts with G-)", r"\b(G-[A-Z0-9]{6,14})\b")

digits = lambda t: re.sub(r"\D", "", t)

def used():
    return [n for k, n in ((S["ads"], "Google Ads"), (S["ga"], "Google Analytics"), (S["pixel"], "Meta advertising"), (S["chat"], "live chat"), (S["head"], "another added service")) if k]
def together(names): return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]

def policy():
    """Content-Security-Policy for public pages: strict, and wider only for what has been switched on."""
    script, other = ["'self'"], ["'self'"]
    if S["ads"] or S["ga"]:
        script += ["https://*.googletagmanager.com", "https://*.googleadservices.com", "https://*.google.com", "https://*.doubleclick.net"]; other += ["https://*.googletagmanager.com", "https://*.google-analytics.com", "https://*.analytics.google.com", "https://*.google.com", "https://*.google.co.in", "https://*.googleadservices.com", "https://*.googlesyndication.com", "https://*.doubleclick.net"]
    if S["pixel"]: script.append("https://connect.facebook.net"); other += ["https://*.facebook.com", "https://*.facebook.net"]
    if S["head"] or S["chat"]: script, other = ["'self'", "'unsafe-inline'", "'unsafe-eval'", "https:", "blob:"], ["'self'", "https:", "wss:", "blob:", "data:"]
    s, o = " ".join(script), " ".join(other)
    custom = " https: data:" if S["head"] or S["chat"] else ""
    return f"default-src 'self'; script-src {s}; connect-src {o}; frame-src {o}; img-src {o}{'' if custom else ' data:'}; style-src 'self' 'unsafe-inline'{custom}; font-src 'self'{custom}; media-src 'self'{custom}; worker-src 'self' blob:; form-action 'self'{' https:' if custom or S['pixel'] else ''}; base-uri 'none'; frame-ancestors 'none'; object-src 'none'"

def dress(t):
    """Puts the owner's settings into a built page."""
    e = lambda v: html.escape(v, quote=True)
    contact = {}
    if S["phone"]: contact["phone"] = f'<a href="tel:+{digits(S["phone"])}">{e(S["phone"])}</a>'
    if S["whatsapp"]: contact["wa"] = f'<a href="https://wa.me/{digits(S["whatsapp"])}" rel="noopener">WhatsApp</a>'
    said = ([f"call {contact['phone']}"] if "phone" in contact else []) + ([f"message me on {contact['wa']}"] if "wa" in contact else [])
    t = t.replace("<!--phone-->", ", or " + ", or ".join(said) if said else "").replace("<!--phone-lines-->", "".join("<br>" + v for v in contact.values()))
    t = t.replace("<!--booking-->", f'<a class="more" href="{e(S["booking"])}" rel="noopener">Book a call instead</a>' if S["booking"] else "")
    t = t.replace("<!--profiles-->", f'<br><a href="{e(S["github"])}" rel="me noopener">GitHub</a>' if S["github"] else "")
    # The two round buttons. They move to the left when a chat is switched on, because chats open at the right.
    buttons = (f'<a class="wa" href="https://wa.me/{digits(S["whatsapp"])}" rel="noopener" aria-label="Message Rajeev on WhatsApp">{WA_ICON}<span>WhatsApp</span></a>' if S["whatsapp"] else "") + (f'<a class="mail" href="mailto:{e(S["email"])}" aria-label="Send Rajeev an email">{MAIL_ICON}<span>Email</span></a>' if S["email"] else "")
    t = t.replace("<!--float-->", f'<div class="float{" left" if S["chat"] else ""}" role="group" aria-label="Quick contact">{buttons}</div>' if buttons else "")
    # LinkedIn stands in one place only, just above the footer. The owner asked for that.
    t = t.replace("<!--linkedin-->", f'<p class="linkedin"><a href="{e(S["linkedin"])}" rel="me noopener">Connect with me on LinkedIn</a></p>' if S["linkedin"] else "")
    prices = "".join(f"<tr><td>{n}</td><td>{e(S[k])}</td></tr>" for k, n in PRICES if S[k])
    t = t.replace("<!--prices-->", f'<section class="band rule"><div class="split"><div><h2>Where my prices start</h2><p>You get a fixed quote for your own project before you pay anything.</p></div><div class="scroll"><table><thead><tr><th>Work</th><th>From</th></tr></thead><tbody>{prices}</tbody></table></div></div></section>' if prices else "")
    if S["phone"]: t = t.replace(f'"email": "{EMAIL}"', f'"email": "{EMAIL}", "telephone": {json.dumps(S["phone"])}')
    if S["email"] != EMAIL: t = t.replace(EMAIL, e(S["email"]))
    head = "".join(f'<meta name="{n}" content="{e(S[k])}">\n' for k, n in (("gsc", "google-site-verification"), ("meta_domain", "facebook-domain-verification")) if S[k])
    t = t.replace("<!--head-->", head)
    names = used()
    if names:
        conf = {k: S[k] for k in ("ads", "label", "ga", "pixel", "head", "chat")}; conf["names"] = together(names)
        conf["version"] = hashlib.sha256(json.dumps(sorted(names)).encode()).hexdigest()[:8]
        safe = json.dumps(conf).replace("<", "\\u003c")
        v = hashlib.sha256((ROOT / "static/consent.js").read_bytes()).hexdigest()[:8]
        t = t.replace("<!--choices-->", ' <button type="button" class="link" id="cookie-choices">Cookie choices</button>').replace("<!--tags-->", f'<script type="application/json" id="tag-settings">{safe}</script><script src="/static/consent.js?v={v}" defer></script>\n')
        t = re.sub(r"<!--tracking-->.*?<!--/tracking-->", lambda m: f"<p>If you press Accept, this site loads {e(together(names))}. These services come from other companies, may set cookies and may learn that you visited, which page you saw and that a form was sent. What you wrote in the form isn't passed to them by this site, except that a chat company receives what you type into its chat.</p><p>Nothing from them loads before you accept, and nothing loads if you reject. You can change your mind at any time with \"Cookie choices\" at the foot of every page. Your answer is remembered in your browser for six months. A browser that sends the Global Privacy Control signal is treated as a no.</p>", t, flags=re.S)
    return t

# ---- guides written in the admin
def body_html(text, breaks=False):
    text = re.sub(r"<(?!https?://)", "&lt;", text.replace("\r\n", "\n"))
    out = markdown.markdown(text, extensions=["tables", "sane_lists"] + ["nl2br"] * breaks)
    out = re.sub(r"""(href|src)="(?!https?://|/|#|mailto:)[^"]*\"""", r'\1="#"', out)
    out = re.sub(r"<(/?)h1>", r"<\1h2>", out)
    return out.replace("<table>", '<div class="scroll"><table>').replace("</table>", "</table></div>")

def guide_page(g):
    link = f"{URL}/guides/{g['slug']}/"; me = {"@type": "Person", "@id": URL + "/#rajeev", "name": "Rajeev", "url": URL + "/about/"}
    schema = {"@context": "https://schema.org", "@graph": [
        {"@type": "Article", "headline": g["h1"], "description": g["descr"], "url": link, "mainEntityOfPage": link, "datePublished": g["born"], "dateModified": g["updated"], "image": f"{URL}/static/img/og.png", "author": me, "inLanguage": "en"},
        {"@type": "BreadcrumbList", "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": n, "item": u} for i, (n, u) in enumerate((("Er. Rajeev", URL + "/"), ("Guides", URL + "/guides/"), (g["h1"], link)))]}]}
    e = lambda v: html.escape(v or "", quote=True)
    parts = {"SLUG": e(g["slug"]), "TITLE": e(g["title"]), "DESC": e(g["descr"]), "H1": e(g["h1"]), "LEAD": e(g["lead"]), "BODY": body_html(g["body"] or ""), "SCHEMA": json.dumps(schema, ensure_ascii=False).replace("<", "\\u003c")}
    return re.sub(r"%%([A-Z0-9]+)%%", lambda m: parts.get(m[1], m[0]), SHELL)

def live_guides():
    with db() as con: return con.execute("select * from guides where live=1 order by born desc, id desc").fetchall()

pages = {}  # finished pages, emptied whenever something is saved in the admin
def page(path):
    """The finished text of an HTML page, sitemap.xml or llms.txt, or None."""
    if path in pages: return pages[path]
    f = ROOT / path; text = None; own = re.fullmatch(r"guides/([a-z0-9-]+)/index\.html", path)
    if f.is_file(): text = f.read_text()
    elif own: text = next((guide_page(g) for g in live_guides() if g["slug"] == own[1]), None)
    else: text = posts.page(path)
    if text is None: return None
    e = html.escape
    if path == "guides/index.html": text = text.replace("<!--guides-->", "".join(f'<li><a href="/guides/{g["slug"]}/"><b>{e(g["h1"])}</b><span>{e(g["lead"])}</span></a></li>' for g in live_guides()))
    elif path == "sitemap.xml": text = text.replace("</urlset>", "".join(f"<url><loc>{URL}/guides/{g['slug']}/</loc><lastmod>{g['updated']}</lastmod></url>\n" for g in live_guides()) + posts.sitemap() + "</urlset>")
    elif path == "llms.txt": text = text.replace(EMAIL, S["email"]) + "".join(f"- [{g['h1']}]({URL}/guides/{g['slug']}/): {g['descr']}\n" for g in live_guides()) + posts.llms()
    if path.endswith(".html"): text = dress(posts.fill(text, path))
    pages[path] = text
    return text
