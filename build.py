"""Builds the site from content/ and templates/ into site/ (or a one-file preview with --preview DIR)."""
import datetime as dt, hashlib, html, json, math, pathlib, re, shutil, sys
from zoneinfo import ZoneInfo
import jinja2, markdown

ROOT = pathlib.Path(__file__).parent
S = json.loads((ROOT / "site.json").read_text())
STATIC = ROOT / "static"
PREVIEW = "--preview" in sys.argv

CITIES = {"New York": "America/New_York", "Chicago": "America/Chicago", "Los Angeles": "America/Los_Angeles", "London": "Europe/London",
          "Lisbon": "Europe/Lisbon", "Berlin": "Europe/Berlin", "Helsinki": "Europe/Helsinki"}
RULERS = {"home": ["New York", "London", "Berlin"], "usa": ["New York", "Chicago", "Los Angeles"], "uk": ["London"],
          "europe": ["Lisbon", "Berlin", "Helsinki"], "all": ["New York", "Los Angeles", "London", "Berlin", "Helsinki"]}
clock = lambda h: f"{int(h)}:{round(h % 1 * 60):02d}"

def shift(city, day):
    """Hours to add to Indian time to get the city's time."""
    return dt.datetime(*day, 12, tzinfo=ZoneInfo(CITIES[city])).utcoffset().total_seconds() / 3600 - 5.5

def overlap(move):
    h = S["hours"]
    work, late = (h["start"] + move, h["end"] + move), (h["end"] + move, h["calls_until"] + move)
    cut = lambda a: (max(a[0], 9), min(a[1], 17))
    return work, late, cut(work), cut(late)

def ruler(name):
    y, m, d = map(int, S["updated"].split("-")); rows = []
    for c in RULERS[name]:
        work, late, w, l = overlap(shift(c, (y, m, d))); bars = []
        for k, (a, b) in (("work", work), ("calls", late)):
            a, b = max(a, 5), min(b, 22)
            if b > a: bars.append({"k": k, "l": round((a - 5) / 17 * 100, 2), "w": round((b - a) / 17 * 100, 2)})
        t = f"We are both at work {clock(w[0])} to {clock(w[1])} your time" if w[1] > w[0] else ""
        if l[1] > l[0]: t += f", with booked calls until {clock(l[1])}." if t else f"Calls {clock(l[0])} to {clock(l[1])} your time. The build moves while you sleep."
        else: t += "." if t else f"Calls from {clock(late[0])} to {clock(late[1])} your time, before your office opens."
        rows.append({"city": c, "tz": CITIES[c], "bars": bars, "text": t})
    return rows

def world():
    """The hand-over map: cities, the paths between them and the daylight area at 14:00 UTC (the browser then draws the real one)."""
    pt = lambda lon, lat: (round((lon + 170) * 4, 1), round((74 - lat) * 4, 1)); home = pt(77, 28.5); out = []
    for name, lon, lat, dx, dy, anchor, far in (("Los Angeles", -118.2, 34, 0, 32, "middle", True), ("New York", -74, 40.7, 0, 32, "middle", False), ("London", 0, 51.5, -14, -10, "end", False), ("Berlin", 13.4, 52.5, 10, -16, "start", True), ("Gurgaon", 77, 28.5, 16, 36, "end", False)):
        x, y = pt(lon, lat); lift = abs(home[0] - x) * .3
        out.append({"name": name, "x": x, "y": y, "dx": dx, "dy": dy, "anchor": anchor, "far": far, "tz": CITIES.get(name, "Asia/Kolkata"), "arc": "" if name == "Gurgaon" else f"M{home[0]} {home[1]}Q{(home[0]+x)/2:.0f} {max(min(home[1], y) - lift, 6):.0f} {x} {y}"})
    sun = math.radians(-23.4 * math.cos(2 * math.pi * (dt.date.fromisoformat(S["updated"]).timetuple().tm_yday + 10) / 365)); d = []
    for lon in range(-170, 181, 10): d.append(pt(lon, math.degrees(math.atan(-math.cos(math.radians((14 - 12) * 15 + lon)) / math.tan(sun)))))
    edge = 496 if sun < 0 else 0
    return {"cities": out, "day": f"M0 {edge}" + "".join(f"L{x} {y}" for x, y in d) + f"L1400 {edge}z"}

def zones_table():
    def cell(c, day):
        _, late, w, l = overlap(shift(c, day)); a = min(w[0], l[0]) if w[1] > w[0] else l[0]; b = max(w[1], l[1])
        return f"{clock(a)} to {clock(b)}" if b > a else f"None. Calls {clock(late[0])} to {clock(late[1])}"
    y = int(S["updated"][:4]) + 1
    return "\n".join(["| Where you are | Winter | Summer |", "| --- | --- | --- |"] + [f"| {c} | {cell(c, (y, 1, 15))} | {cell(c, (y, 7, 15))} |" for c in CITIES])

ver = {}
def asset(path):
    if PREVIEW: return path
    if path not in ver: ver[path] = hashlib.sha256((STATIC / path).read_bytes()).hexdigest()[:8]
    return f"/static/{path}?v={ver[path]}"

ART = json.loads((ROOT / "art.json").read_text())  # picture name -> what it shows
def art(name):
    w, h = re.search(r'viewBox="0 0 (\d+) (\d+)"', (STATIC / f"img/art/{name}.svg").read_text()).groups()
    return {"src": asset(f"img/art/{name}.svg"), "alt": ART[name], "w": w, "h": h}

def load():
    pages = {}
    for f in sorted((ROOT / "content").rglob("*.md")):
        head, body = f.read_text().split("\n---\n", 1) if "\n---\n" in f.read_text() else (f.read_text().removesuffix("---\n"), "")
        p = dict(l.split(": ", 1) for l in head.strip().splitlines())
        slug = f.relative_to(ROOT / "content").with_suffix("").as_posix()
        p["slug"] = "" if slug == "home" else slug
        p["path"] = "/" if slug == "home" else f"/{slug}/"
        p["order"] = int(p.get("order", 99)); p["body"] = body; pages[p["slug"]] = p
    return pages

# Lists for what the owner writes in the admin. They go live with the first post.
HUBS = {"blog": {"nav": "Blog", "title": "Blog: Websites, Apps and AI Automation | Er. Rajeev", "desc": "Short, practical posts by Er. Rajeev, a freelancer in India, about websites, mobile apps, SEO and AI automation for small businesses.", "h1": "Blog", "lead": "What I learn while building websites, apps and automation for clients, written down so you can use it."},
        "case-studies": {"nav": "Case studies", "title": "Case Studies: Websites, Apps and AI | Er. Rajeev", "desc": "Projects by Er. Rajeev, a freelancer in India, told from start to finish: what the client needed, what was built and what changed afterwards.", "h1": "Case studies", "lead": "What the client needed, what I built and what changed afterwards."}}
for k, v in HUBS.items(): v.update(slug=k, path=f"/{k}/", kind="page", hub=True, html="", form="yes", related=[])

def url(slug):
    if slug in HUBS: return HUBS[slug]["path"]
    if slug not in PAGES: raise SystemExit(f"Link to a page that does not exist: {slug}")
    return ("#" + (slug.replace("/", "--") or "home")) if PREVIEW else PAGES[slug]["path"]

def render_body(p):
    text = p["body"].replace("{{zones}}", zones_table()).replace("{{tracking}}", "<!--tracking-->\nThis site has no advertising, no analytics and no tracking cookies.\n\n<!--/tracking-->")
    text = re.sub(r"\]\(@([^)]+)\)", lambda m: f"]({url(m[1])})", text)
    out = markdown.markdown(text, extensions=["tables", "sane_lists"])
    return out.replace("<table>", '<div class="scroll"><table>').replace("</table>", "</table></div>")

def schema(p):
    if p.get("noindex"): return ""
    base = S["url"]; me = {"@id": base + "/#rajeev"}; graph = []
    if p["slug"] in ("", "about"):
        graph.append({"@type": "Person", **me, "name": "Rajeev", "alternateName": "Er. Rajeev", "honorificPrefix": "Er.", "jobTitle": "Freelance engineer", "url": base + "/", "email": S["email"],
            "description": PAGES[""]["desc"], "address": {"@type": "PostalAddress", "addressLocality": "Gurugram", "addressRegion": "Haryana", "addressCountry": "IN"},
            "worksFor": {"@type": "Organization", "name": "PyTech Digital", "url": "https://pytechdigital.com"}, "knowsLanguage": ["en", "hi"],
            "knowsAbout": ["Website development", "Mobile app development", "AI automation", "Ecommerce", "WordPress", "SEO"]})
    if p["slug"] == "": graph.append({"@type": "WebSite", "@id": base + "/#site", "url": base + "/", "name": "Er. Rajeev", "alternateName": "ER Freelancers", "publisher": me, "inLanguage": "en"})
    here = base + p["path"]
    if p["kind"] in ("service", "market", "place"):
        area = {"hire-indian-freelancer-usa": ["United States"], "hire-indian-freelancer-uk": ["United Kingdom"], "hire-indian-freelancer-europe": ["Europe"], "website-freelancer-gurgaon": ["Gurugram"], "freelancer-delhi": ["Delhi"]}.get(p["slug"], ["United States", "United Kingdom", "Europe", "India"])
        graph.append({"@type": "Service", "name": p["h1"], "description": p["desc"], "url": here, "areaServed": area, "provider": {"@type": "Person", **me, "name": "Rajeev", "url": base + "/"}})
    if p["kind"] == "guide":
        graph.append({"@type": "Article", "headline": p["h1"], "description": p["desc"], "url": here, "mainEntityOfPage": here, "datePublished": p.get("date", S["updated"]), "dateModified": p.get("updated", p.get("date", S["updated"])), "image": base + p["picture"]["src"].split("?")[0] if p["picture"] else base + "/static/img/og.png", "author": {"@type": "Person", **me, "name": "Rajeev", "url": base + "/about/"}, "inLanguage": "en"})
    if p["slug"]:
        trail = [PAGES[""]] + ([p["parent"]] if p.get("parent") else []) + [p]
        graph.append({"@type": "BreadcrumbList", "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": "Er. Rajeev" if not q["slug"] else q["nav"], "item": base + q["path"]} for i, q in enumerate(trail)]})
    return json.dumps({"@context": "https://schema.org", "@graph": graph}, ensure_ascii=False).replace("</", "<\\/")

PAGES = load()
for p in PAGES.values():
    if p["kind"] == "work": p.setdefault("nav", p["name"])
by = lambda kind: sorted((p for p in PAGES.values() if p["kind"] == kind), key=lambda p: p["order"])
works = by("work")
for p in PAGES.values():
    p["parent"] = PAGES[{"service": "services", "guide": "guides", "work": "work"}[p["kind"]]] if p["kind"] in ("service", "guide", "work") else None
    p["related"] = [PAGES[x] for x in p["related"].split(", ")] if p.get("related") else []
    if p["kind"] == "work": p["work"] = p
    elif p.get("work"): p["work"] = PAGES[p["work"]]
    if p.get("flow"):
        steps = p["flow"].split(" | "); names = ["Arrive", "Read", "Decide", "Reply", "Log"]; p["flow"] = list(zip(names, steps))
for p in PAGES.values(): p["html"] = render_body(p); p["picture"] = art(p["art"]) if p.get("art") else None

env = jinja2.Environment(loader=jinja2.FileSystemLoader(ROOT / "templates"), autoescape=lambda n: True, trim_blocks=True, undefined=jinja2.StrictUndefined if False else jinja2.Undefined)
w, h = map(float, re.search(r'viewBox="0 0 (\S+) (\S+)"', (STATIC / "img/logo.svg").read_text()).groups())
env.globals.update(world=world(), s=S, url=url, asset=asset, ruler=ruler, art_of=art, logo_w=int(w), services=by("service"), groups={g: [p for p in by("service") if p["group"] == g] for g in ("main", "special", "trade")}, markets=by("market"), places=by("place"), guides=by("guide"), works=works,
                   nav=[(x, PAGES[x]["nav"]) for x in ("services", "work", "how-i-work", "guides", "about")])

def render(p):
    p["schema"] = jinja2.utils.markupsafe.Markup(schema(p))
    return env.get_template("home.html" if p["slug"] == "" else "page.html").render(p=p)

def build():
    out = ROOT / "site"
    if out.exists(): shutil.rmtree(out)
    out.mkdir(); shutil.copytree(STATIC, out / "static")
    extra = [{"slug": "thanks", "path": "/thanks/", "kind": "page", "nav": "Thanks", "noindex": True, "title": "Thank you | Er. Rajeev", "desc": "Your message was sent.", "h1": "Thank you, your message has arrived", "lead": "I will answer by email. If you forgot something, just write again.", "html": "", "related": []},
             {"slug": "404", "path": "/404/", "kind": "page", "nav": "Not found", "noindex": True, "title": "Page not found | Er. Rajeev", "desc": "This page does not exist.", "h1": "This page isn't here", "lead": "The site was rebuilt in December 2026 and most old addresses are gone. These pages cover what people usually look for.", "html": "<ul>" + "".join(f'<li><a href="{url(x)}">{html.escape(PAGES[x]["nav"])}</a></li>' for x in ("services", "work", "guides", "contact")) + "</ul>", "related": []}]
    for p in list(PAGES.values()) + extra:
        f = out / ("404.html" if p["slug"] == "404" else (p["slug"] + "/index.html").lstrip("/")); f.parent.mkdir(parents=True, exist_ok=True); f.write_text(render(p))
    # A blank guide and the picture list, which the admin uses for guides added on the server.
    (out / "_admin").mkdir()
    blank = {"slug": "guides/%%SLUG%%", "path": "/guides/%%SLUG%%/", "kind": "guide", "parent": PAGES["guides"], "nav": "", "title": "%%TITLE%%", "desc": "%%DESC%%", "h1": "%%H1%%", "lead": "%%LEAD%%", "html": "%%BODY%%", "form": "yes",
             "related": [PAGES[x] for x in ("services", "work", "how-i-work", "guides")], "picture": {"src": "/static/img/art/%%ART%%.svg", "alt": "%%ALT%%", "w": 480, "h": 320}}
    (out / "_admin/guide.html").write_text(render(blank).replace(schema(blank), "%%SCHEMA%%"))
    for k, hub in HUBS.items():
        post = {"slug": k + "/%%SLUG%%", "path": f"/{k}/%%SLUG%%/", "kind": "post", "parent": hub, "nav": "", "title": "%%TITLE%%", "desc": "%%DESC%%", "h1": "%%H1%%", "lead": "%%LEAD%%", "html": "%%BODY%%", "form": "yes", "byline": "%%BYLINE%%", "og": "%%OG%%",
                "related": [PAGES[x] for x in ("services", "work", "how-i-work", "guides")], "picture": {"src": "%%PIC%%", "alt": "%%ALT%%", "w": "%%W%%", "h": "%%H%%"}}
        (out / f"_admin/{k}.html").write_text(render(post).replace(schema(post), "%%SCHEMA%%")); (out / f"_admin/{k}-list.html").write_text(render(hub))
    (out / "_admin/art.json").write_text(json.dumps({k: v for k, v in ART.items() if k.startswith("g-")}))
    order = [PAGES[""], *by("service"), *by("market"), *by("place"), *[p for p in by("page") if p["slug"]], *works, *by("guide")]
    assert len(order) == len(PAGES)
    (out / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "".join(f'<url><loc>{S["url"]}{p["path"]}</loc><lastmod>{p.get("updated", S["updated"])}</lastmod></url>\n' for p in order) + "</urlset>\n")
    (out / "robots.txt").write_text(f"User-agent: *\nDisallow: /admin\nDisallow: /api/\n\nSitemap: {S['url']}/sitemap.xml\n")
    row = lambda p: f"- [{p['h1']}]({S['url']}{p['path']}): {p['desc']}"
    (out / "llms.txt").write_text(f"# Er. Rajeev\n\n> {PAGES['']['desc']} Based in {S['city']}. Contact: {S['email']}\n\n## Services\n" + "\n".join(map(row, by("service"))) + "\n\n## For clients abroad\n" + "\n".join(map(row, by("market") + by("place"))) + "\n\n## Projects\n" + "\n".join(map(row, works)) + "\n\n## Guides\n" + "\n".join(map(row, by("guide"))) + "\n")
    print(len(order), "pages built")

def preview(out):
    """Every page inside one HTML file, for looking at the design before launch."""
    import base64
    out = pathlib.Path(out); shutil.rmtree(out, ignore_errors=True); (out / "img").mkdir(parents=True)
    [shutil.copytree(STATIC / "img" / d, out / "img" / d) for d in ("work", "art")]
    for f in ("logo.svg", "icon.svg", "logo-light.svg", "hero.svg", "map-night.svg", "map-day.svg"):
        if (STATIC / "img" / f).exists(): shutil.copy(STATIC / "img" / f, out / "img" / f)
    font = "data:font/woff2;base64," + base64.b64encode((STATIC / "fonts/anek-latin.woff2").read_bytes()).decode()
    css = (STATIC / "site.css").read_text().replace("fonts/anek-latin.woff2", font).replace("fonts/gabarito.woff2", "data:font/woff2;base64," + base64.b64encode((STATIC / "fonts/gabarito.woff2").read_bytes()).decode())
    js = (STATIC / "site.js").read_text(); tpl = []; shell = ""
    for p in PAGES.values():
        doc = render(p); main = re.search(r'<main id="main">(.*?)</main>', doc, re.S)[1]
        tpl.append(f'<template id="p-{p["slug"].replace("/", "--") or "home"}" data-title="{html.escape(p["title"])}">{main}</template>')
        if not p["slug"]: shell = doc
    head, rest = shell.split('<main id="main">')[0], shell.split("</main>")[1]
    top = head[head.index('<a class="skip"'):]; foot = rest[:rest.index("<script")]
    router = """const show=()=>{const h=location.hash.slice(1);if(h==='enquiry'||h==='main')return;const t=document.getElementById('p-'+h)||document.getElementById('p-home');const m=document.getElementById('main');m.replaceChildren(t.content.cloneNode(true));document.querySelectorAll('.menu').forEach(d=>d.open=false);document.querySelectorAll('nav a').forEach(a=>{const s=a.getAttribute('href').slice(1);h===s||h.startsWith(s+'--')?a.setAttribute('aria-current','page'):a.removeAttribute('aria-current')});scrollTo({top:0,behavior:'instant'});window.drawRulers();window.drawWorld()};document.addEventListener('click',e=>{const a=e.target.closest('a[href="#enquiry"]');if(a){e.preventDefault();document.getElementById('enquiry').scrollIntoView()}});addEventListener('hashchange',show);show();"""
    (out / "index.html").write_text(f"""<!DOCTYPE html>
<html lang="en" data-preview="1"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Er. Rajeev site preview</title>
<meta name="claude:search" content="A clickable preview of a personal freelancer website before launch, with every page, a live day and night world map and an enquiry form that does not send. Indigo and orange colours. Also: website mockup, site draft.">
<meta name="robots" content="noindex"><style>{css}
.draft{{background:#12142e;color:#fff;text-align:center;font-size:15px;padding:8px 16px 5px}}</style></head><body>
<div class="draft">Preview before launch. The form does not send yet.</div>{top}<main id="main"></main>{foot}{"".join(tpl)}
<script>{js}</script><script>{router}</script></body></html>""")
    print("preview", round((out / "index.html").stat().st_size / 1024), "KB")

if __name__ == "__main__":
    preview(sys.argv[sys.argv.index("--preview") + 1]) if PREVIEW else build()
