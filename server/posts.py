"""Blog posts and case studies written in the admin, and the photos uploaded for them."""
import datetime as dt, html, io, json, re, secrets, time
from PIL import Image, ImageOps
import store

KINDS = {"blog": {"name": "Blog", "one": "blog post", "type": "BlogPosting", "art": ("website", "A web page assembling itself on a laptop and a phone")},
         "case-studies": {"name": "Case studies", "one": "case study", "type": "Article", "art": ("line", "A path with five steps: message, quote, first version, approval and handover")}}
TEXTS = ("body", "problem", "work", "result")
FIELDS = ("slug", "title", "h1", "descr", "lead", *TEXTS, "client", "sector", "link", "cover", "cover_alt")
TABLE = f"""create table if not exists posts(id integer primary key, kind text not null, {", ".join(f"{k} text not null default ''" for k in FIELDS)}, live integer not null default 0, born text, updated text, unique(kind, slug));"""
PHOTO = re.compile(r"[0-9a-f]{16}-(\d+)x(\d+)\.(webp|jpg)")
Image.MAX_IMAGE_PIXELS = 60_000_000
folder = lambda: store.DATA / "media"
e = lambda v: html.escape(v or "", quote=True)
day = lambda iso: f"{int(iso[8:])} {dt.date.fromisoformat(iso):%B %Y}"
address = lambda p: f"/{p['kind']}/{p['slug']}/"

# ---- photos
def save_photo(data):
    """Turns an uploaded photo into a web-sized one. Location and camera details are dropped. Returns its file name."""
    try:
        im = Image.open(io.BytesIO(data), formats=("JPEG", "PNG", "WEBP", "GIF")); im.draft("RGB", (1600, 1600)); im = ImageOps.exif_transpose(im)
        im.thumbnail((1600, 1600)); im = im.convert("RGBA"); flat = Image.new("RGB", im.size, "white"); flat.paste(im, mask=im.getchannel("A"))
    except Exception: raise ValueError("यह फ़ोटो नहीं खुली। JPG, PNG या WebP फ़ोटो चुनिए। iPhone की HEIC फ़ोटो का screenshot लेकर डाल सकते हैं। (This picture could not be read.)")
    folder().mkdir(exist_ok=True); name = f"{secrets.token_hex(8)}-{flat.width}x{flat.height}.webp"
    flat.save(folder() / name, "WEBP", quality=82, method=4)
    ImageOps.fit(flat, (1200, 630)).save((folder() / name).with_suffix(".jpg"), "JPEG", quality=85)  # for links shared on LinkedIn, WhatsApp and so on
    return name

def known(name): return name if PHOTO.fullmatch(name or "") and (folder() / name).is_file() else ""

def tidy():
    """Removes photos that nothing has used for a week."""
    if not folder().is_dir(): return
    with store.db() as con:
        text = " ".join(" ".join(r) for r in con.execute("select cover, body, problem, work, result from posts")) + " ".join(r[0] or "" for r in con.execute("select body from guides"))
    for f in folder().iterdir():
        if f.stem not in text and time.time() - f.stat().st_mtime > 7 * 86400: f.unlink()

def sized(out):
    """Gives pictures inside a text their size, so the page does not jump while loading."""
    def one(m):
        size = PHOTO.search(m[0])
        return m[0].replace("<img ", f'<img width="{size[1]}" height="{size[2]}" loading="lazy" ') if size else m[0]
    return re.sub(r"<img [^>]*>", one, out)

# ---- pages
def live(kind=None):
    with store.db() as con: return con.execute("select * from posts where live=1 and (? is null or kind=?) order by born desc, id desc", (kind, kind)).fetchall()

def picture(p):
    """Address, width, height and description of the picture at the top."""
    m = PHOTO.fullmatch(p["cover"])
    if m: return f"/media/{p['cover']}", m[1], m[2], p["cover_alt"] or p["h1"]
    name, alt = KINDS[p["kind"]]["art"]; return f"/static/img/art/{name}.svg", 640, 460, alt

def card(p):
    src, w, h, _ = picture(p); note = p["sector"] if p["kind"] == "case-studies" and p["sector"] else day(p["born"])
    return f'<a href="{address(p)}"><img class="cover" src="{src}" alt="" width="{w}" height="{h}" loading="lazy"><b>{e(p["h1"])}</b><span>{e(note)}. {e(p["lead"])}</span></a>'

def post_page(p):
    kind = KINDS[p["kind"]]; link = store.URL + address(p); born = p["born"] or dt.date.today().isoformat(); src, w, h, alt = picture(p)
    me = {"@type": "Person", "@id": store.URL + "/#rajeev", "name": "Rajeev", "url": store.URL + "/about/"}
    share = store.URL + (src.replace(".webp", ".jpg") if p["cover"] else "/static/img/og.png")
    schema = {"@context": "https://schema.org", "@graph": [
        {"@type": kind["type"], "headline": p["h1"], "description": p["descr"], "url": link, "mainEntityOfPage": link, "datePublished": born, "dateModified": max(p["updated"], born), "image": share, "author": me, "publisher": me, "inLanguage": "en"},
        {"@type": "BreadcrumbList", "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": n, "item": u} for i, (n, u) in enumerate((("Er. Rajeev", store.URL + "/"), (kind["name"], f"{store.URL}/{p['kind']}/"), (p["h1"], link)))]}]}
    text = lambda k: sized(store.body_html(p[k], True)); body = ""
    if p["kind"] == "case-studies":
        facts = [(n, e(v)) for n, v in (("Client", p["client"]), ("Sector", p["sector"])) if v] + ([("Live", f'<a href="{e(p["link"])}" rel="noopener">{e(re.sub("^https://(www[.])?|/$", "", p["link"]))}</a>')] if p["link"] else [])
        body = ('<dl class="facts">' + "".join(f"<div><dt>{n}</dt><dd>{v}</dd></div>" for n, v in facts) + "</dl>" if facts else "") + "".join(f"<h2>{n}</h2>{text(k)}" for k, n in (("problem", "The problem"), ("work", "What I did"), ("result", "The result")) if p[k])
    parts = {"SLUG": e(p["slug"]), "TITLE": e(p["title"]), "DESC": e(p["descr"]), "H1": e(p["h1"]), "LEAD": e(p["lead"]), "BYLINE": f"By Er. Rajeev, {day(born)}", "PIC": src, "W": str(w), "H": str(h), "ALT": e(alt), "OG": share,
             "BODY": body + (text("body") if p["body"] else ""), "SCHEMA": json.dumps(schema, ensure_ascii=False).replace("<", "\\u003c")}
    return re.sub(r"%%([A-Z0-9]+)%%", lambda m: parts.get(m[1], m[0]), (store.ROOT / f"_admin/{p['kind']}.html").read_text())

def page(path):
    """A post, or the list of posts once there is at least one."""
    m = re.fullmatch(rf"({'|'.join(KINDS)})/(?:([a-z0-9-]+)/)?index\.html", path)
    if not m: return None
    rows = live(m[1])
    if m[2]: return next((post_page(p) for p in rows if p["slug"] == m[2]), None)
    return (store.ROOT / f"_admin/{m[1]}-list.html").read_text().replace("<!--posts-->", "".join(map(card, rows))) if rows else None

def fill(text, path):
    """Links to the blog and the case studies. They appear by themselves when the first post is live."""
    rows = live(); on = [k for k in KINDS if any(p["kind"] == k for p in rows)]
    link = lambda k, mark: f'<a href="/{k}/"{" aria-current=page" if mark and path.startswith(k + "/") else ""}>{KINDS[k]["name"]}</a>'
    text = text.replace("<!--nav-posts-->", "".join(link(k, True) for k in on)).replace("<!--foot-posts-->", "".join(link(k, False) for k in on))
    band = lambda title, some, more: f'<section class="band"><h2>{title}</h2><div class="works posts">{"".join(map(card, some))}</div><p>{more}</p></section>' if some else ""
    cases = [p for p in rows if p["kind"] == "case-studies"]
    text = text.replace("<!--latest-->", band("New here", rows[:3], " ".join(f'<a class="plain" href="/{k}/">All {"posts" if k == "blog" else "case studies"}</a>' for k in on)))
    return text.replace("<!--cases-->", band("Case studies", cases[:3], '<a class="plain" href="/case-studies/">All case studies</a>'))

def sitemap():
    rows = live(); out = ""
    for k in KINDS:
        mine = [p for p in rows if p["kind"] == k]
        if mine: out += "".join(f"<url><loc>{store.URL}{u}</loc><lastmod>{d}</lastmod></url>\n" for u, d in [(f"/{k}/", max(p["updated"] for p in mine)), *((address(p), p["updated"]) for p in mine)])
    return out

def llms():
    rows = live(); out = ""
    for k, v in KINDS.items():
        mine = [p for p in rows if p["kind"] == k]
        if mine: out += f"\n## {v['name']}\n" + "".join(f"- [{p['h1']}]({store.URL}{address(p)}): {p['descr']}\n" for p in mine)
    return out

# ---- saving
def cut(t, n):
    t = " ".join(re.sub(r"!\[.*?\]\(.*?\)|[#*_>`]", "", t).split())
    return t if len(t) <= n else t[:n - 1].rsplit(" ", 1)[0].rstrip(",.;:") + "…"

def complete(p):
    """Fills what the owner left empty: the address and what Google shows."""
    for k in FIELDS:
        if k not in TEXTS: p[k] = " ".join(p[k].split())
    p["slug"] = re.sub(r"[^a-z0-9]+", "-", (p["slug"] or p["h1"]).lower()).strip("-")[:80].strip("-")
    if p["h1"] and not p["title"]: p["title"] = p["h1"] + " | Er. Rajeev" if len(p["h1"]) <= 50 else cut(p["h1"], 65)
    if not p["descr"]: p["descr"] = cut(" ".join((p["lead"], p["problem"], p["body"])), 160)
    if p["link"]: p["link"] = store.read_link()(p["link"])
    return p

def problems(p, pid, going_live):
    wrong = []; words = len(re.findall(r"\w+", " ".join(p[k] for k in TEXTS))); need = 150 if p["kind"] == "blog" else 100
    if not p["h1"]: wrong.append("पहले हेडिंग लिखिए। (Write the heading.)")
    elif not p["slug"]: wrong.append("हेडिंग अंग्रेज़ी में नहीं है, इसलिए Address में अंग्रेज़ी शब्द लिखिए, जैसे my-first-post।")
    with store.db() as con:
        if p["slug"] and con.execute("select 1 from posts where kind=? and slug=? and id<>?", (p["kind"], p["slug"], pid)).fetchone(): wrong.append("इस Address पर पहले से एक पोस्ट है। हेडिंग या Address बदलिए।")
        if going_live:
            if words < need: wrong.append(f"अभी {words} शब्द हैं, Publish के लिए कम से कम {need} चाहिए, क्योंकि Google बहुत छोटे पेज को कमज़ोर मानता है। अभी Save draft कर सकते हैं।")
            if not p["lead"]: wrong.append("Short summary में एक-दो वाक्य लिखिए।")
            if p["kind"] == "case-studies" and not (p["problem"].strip() and p["work"].strip() and p["result"].strip()): wrong.append("Problem, What I did और Result तीनों भरिए।")
            if len(p["title"]) > 70: wrong.append(f"Google title 70 अक्षर से छोटा रखिए, अभी {len(p['title'])} है।")
            if len(p["descr"]) > 180: wrong.append(f"Google description 180 अक्षर से छोटा रखिए, अभी {len(p['descr'])} है।")
            if con.execute("select 1 from posts where (title=? or descr=?) and id<>?", (p["title"], p["descr"], pid)).fetchone(): wrong.append("किसी और पोस्ट का title या description बिल्कुल यही है। इसे अलग लिखिए।")
    return wrong
