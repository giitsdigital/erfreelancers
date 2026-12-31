"""Checks every built page and the server. Run: python test_site.py (needs httpx as well as requirements.txt)"""
import json, os, pathlib, re, sys, tempfile
from html.parser import HTMLParser
from itertools import combinations
os.environ.update(DATA_DIR=tempfile.mkdtemp(), ADMIN_PASSWORD="only-for-the-test")
sys.path.insert(0, str(pathlib.Path(__file__).parent / "server"))
from fastapi.testclient import TestClient
import app as server
c = TestClient(server.app, follow_redirects=False)

class P(HTMLParser):
    def __init__(s): super().__init__(); s.links = []; s.h1 = 0; s.ids = []; s.imgs = []; s.text = []; s.skip = 0; s.main = 0
    def handle_starttag(s, t, a):
        a = dict(a); s.h1 += t == "h1"; s.main += t == "main"; s.skip += t in ("script", "style")
        if a.get("id"): s.ids.append(a["id"])
        if t == "a": s.links.append(a.get("href"))
        if t == "img": s.imgs.append(a)
    def handle_endtag(s, t): s.main -= t == "main"; s.skip -= t in ("script", "style")
    def handle_data(s, d):
        if s.main and not s.skip: s.text.append(d)

urls = [u.removeprefix("https://erfreelancers.com") for u in re.findall(r"<loc>(.*?)</loc>", c.get("/sitemap.xml").text)]
titles, descs, words, linked = {}, {}, {}, set()
for u in urls:
    r = c.get(u); assert r.status_code == 200, u
    h = r.text; p = P(); p.feed(h)
    t, d = re.search("<title>(.*?)</title>", h)[1], re.search('name="description" content="(.*?)"', h)[1]
    assert t not in titles and d not in descs, f"repeated title or description: {u}"
    titles[t] = descs[d] = u
    if len(t) > 65 or not 60 <= len(d) <= 185: print("  length:", u, len(t), len(d))
    assert p.h1 == 1 and len(p.ids) == len(set(p.ids)), u
    assert f'<link rel="canonical" href="https://erfreelancers.com{u}">' in h and 'name="robots"' not in h, u
    assert all("alt" in i and i.get("width") for i in p.imgs), u
    assert set(re.findall(r"tel:(\S+?)\"|wa\.me/(\d+)", h)) == {("+919711623561", ""), ("", "919711623561")}, f"phone number: {u}"
    assert h.count("linkedin.com") == 1 and 'LinkedIn</a></p><footer' in h and "/img/rajeev" not in h and 'href="/blog/' in h and 'href="/case-studies/' in h, f"LinkedIn or photo: {u}"
    json.loads(re.search(r'ld\+json">(.*?)</script>', h, re.S)[1])
    for l in [x for x in p.links if x.startswith("/")] + [i["src"] for i in p.imgs]:
        assert c.get(l).status_code == 200, (u, l)
        linked.add(l)
    w = re.findall(r"[a-z']+", " ".join(p.text).lower()); words[u] = {tuple(w[i:i + 5]) for i in range(len(w) - 4)}
    if len(w) < 250: print("  short:", u, len(w))
assert set(urls) <= linked, set(urls) - linked
sim = sorted(((len(words[a] & words[b]) / min(len(words[a]), len(words[b])), a, b) for a, b in combinations(urls, 2)), reverse=True)[:3]
print("  most alike:", [(round(s, 2), a, b) for s, a, b in sim]); 

for u, code in {"/nope/": 404, "/india/pune/": 410, "/locations/japan/tokyo/": 410, "/india/pune/freelance-smo-expert/": 410, "/freelance-google-ads-specialist/": 410, "/freelancers/": 410, "/services/nope/": 404, "/nope/freelance-web-developer/": 404, "/blog/x/": 410, "/blog/": 200, "/case-studies/": 200, "/case-studies/x/": 404, "/static/img/rajeev.jpg": 404, "/media/x.webp": 404, "/_admin/blog.html": 404, "/404.html": 404, "/../server/app.py": 404, "/%2e%2e/server/app.py": 404, "/thanks/": 200, "/llms.txt": 200, "/robots.txt": 200, "/favicon.ico": 200}.items():
    assert c.get(u).status_code == code, (u, c.get(u).status_code)
for a, b in server.OLD["redirect"].items():
    r = c.get(a); assert r.status_code == 301 and c.get(r.headers["location"]).status_code == 200, a
for a, b in {"/netherlands/freelance-wordpress-developer/": "wordpress-freelancer-india", "/freelance-crm-developer/india/delhi/": "web-app-freelancer-india", "/services/freelance-erp-developer/": "web-app-freelancer-india", "/freelance-seo-expert/": "seo-freelancer-india",
             "/india/delhi/pitampura/freelance-web-developer/": "website-freelancer-india", "/india/delhi/nehru-place/": "freelancer-delhi", "/india/gurugram/": "website-freelancer-gurgaon", "/locations/france/paris/": "hire-indian-freelancer-europe", "/united-kingdom/birmingham/": "hire-indian-freelancer-uk", "/locations/united-states/": "hire-indian-freelancer-usa"}.items():
    assert c.get(a).status_code == 301 and c.get(a).headers["location"] == f"/{b}/", a
assert all(c.get(b).status_code == 200 for b in (*server.OLD["services"].values(), *server.OLD["areas"].values()))
assert c.get("/about").headers["location"] == "/about/"

ok = {"name": "Ann <b>", "email": "ann@example.com", "country": "UK", "need": "Website", "message": "=We need a new\nsite <script>x</script>"}
J = {"Accept": "application/json"}
assert c.post("/api/enquiry", data=ok, headers=J).status_code == 200
assert c.post("/api/enquiry", data=ok).headers["location"] == "/thanks/"
assert c.post("/api/enquiry", data={**ok, "email": "bad"}, headers=J).status_code == 422
assert c.post("/api/enquiry", data={**ok, "website": "spam"}, headers=J).status_code == 200
assert [c.post("/api/enquiry", data=ok, headers=J).status_code for _ in range(4)][-1] == 429

# ---- admin
PW = "only-for-the-test"; H = {"Origin": "http://testserver"}
get = lambda u, **k: c.get(u, **k); csrf = lambda: re.search(r'name="csrf" value="(.*?)"', c.get("/admin/settings").text)[1]
post = lambda u, d, **k: c.post(u, data={"csrf": csrf(), **d}, headers=H, **k)
assert get("/admin/").headers["location"] == "/admin/login" and get("/admin/settings").status_code == 303 and get("/admin/enquiries.csv").status_code == 303
assert c.post("/admin/login", data={"password": "wrong"}, headers=H).status_code == 401
assert c.post("/admin/login", data={"password": PW}, headers={"Origin": "https://evil.example"}).status_code == 403
r = c.post("/admin/login", data={"password": PW}, headers=H); ck = r.headers["set-cookie"].lower(); assert r.status_code == 303 and "httponly" in ck and "samesite=strict" in ck
for p in ("/admin/", "/admin/settings", "/admin/guides", "/admin/enquiries.csv"): assert get(p).headers["location"] == "/admin/first", p
one = lambda new, again=None: c.post("/admin/first", data={"csrf": re.search(r'name="csrf" value="(.*?)"', get("/admin/first").text)[1], "new": new, "repeat": new if again is None else again}, headers=H)
FIRST, PW = PW, "chosen by the owner 1"
assert one("short").status_code == 422 and one(PW, "different one here").status_code == 422 and one(FIRST).status_code == 422 and c.post("/admin/settings/contact", data={"csrf": "x"}, headers=H).headers["location"] == "/admin/first"
assert one(PW).headers["location"] == "/admin/" and get("/admin/first").headers["location"] == "/admin/"
a = get("/admin/"); assert "&lt;script&gt;x" in a.text and "<script" not in a.text and a.headers["cache-control"] == "no-store" and "script-src" not in a.headers["content-security-policy"]
assert get("/admin/", headers={"Sec-Fetch-Dest": "empty", "Sec-Fetch-Mode": "cors"}).status_code == 403 and get("/admin/", headers={"Sec-Fetch-Dest": "iframe"}).status_code == 403
assert "'=We need" in get("/admin/enquiries.csv").text
assert c.post("/admin/settings/contact", data={"phone": "+91 1"}, headers=H).status_code == 403  # no CSRF code
home = lambda: c.get("/").text
assert "https://www.linkedin.com/in/rajeev90/" in home() and "tag-settings" not in home() and "cookie-choices" not in home() and "no advertising" in c.get("/privacy/").text
assert post("/admin/settings/contact", {"phone": "98765 43210", "email": ""}).status_code == 422
assert post("/admin/settings/contact", {"phone": "+91 98765 43210", "whatsapp": "+91 98765 43211", "email": "new@example.com"}).status_code == 303
h = home(); assert h.count("tel:+919876543210") == 2 and "wa.me/919876543211" in h and "rajeev@pytechdigital.com" not in h + c.get("/contact/").text + c.get("/llms.txt").text and '"telephone": "+91 98765 43210"' in h
assert post("/admin/settings/google", {"gsc": '<meta name="google-site-verification" content="abcDEF_123-abcDEF_123-xyz" />', "ads": "<script>gtag('config', 'AW-123456789');</script>", "label": "gtag('event','conversion',{'send_to':'AW-123456789/AbC-D_efG-h12'});", "ga": "G-ABC1234567"}).status_code == 303
h = home(); assert 'content="abcDEF_123-abcDEF_123-xyz"' in h; conf = json.loads(re.search(r'id="tag-settings">(.*?)</script>', h)[1]); assert (conf["ads"], conf["label"], conf["ga"]) == ("AW-123456789", "AbC-D_efG-h12", "G-ABC1234567")
csp = c.get("/").headers["content-security-policy"]; assert "googletagmanager" in csp and "unsafe-inline'; connect" not in csp and "googletagmanager" not in c.get("/admin/").headers["content-security-policy"]
assert post("/admin/settings/google", {"gsc": "google1234567890abcdef.html"}).status_code == 303 and c.get("/google1234567890abcdef.html").text == "google-site-verification: google1234567890abcdef.html" and "tag-settings" not in home()
assert post("/admin/settings/meta", {"pixel": "fbq('init', '1234567890123');", "meta_domain": "abcdefghij1234567890"}).status_code == 303 and "Meta advertising" in c.get("/privacy/").text and "no advertising" not in c.get("/privacy/").text
bad = "<script>if(</script></script><b>x"
assert post("/admin/settings/scripts", {"chat": bad, "password": "no"}).status_code == 422 and post("/admin/settings/scripts", {"chat": bad, "password": PW}).status_code == 303
h = home(); assert bad not in h and json.loads(re.search(r'id="tag-settings">(.*?)</script>', h)[1])["chat"] == bad and "Settings" in get("/admin/settings").text
assert post("/admin/settings/contact", {"linkedin": "https://evil.example/x"}).status_code == 422 and post("/admin/settings/prices", {"price_web": "cheap"}).status_code == 422
assert post("/admin/settings/contact", {"booking": "https://calendly.com/x/30min", "linkedin": "linkedin.com/in/x"}).status_code == 303 and post("/admin/settings/prices", {"price_web": "$900 / £700 / €800"}).status_code == 303
h = home(); assert "calendly.com/x/30min" in h and h.count("linkedin.com/in/x") == 1 and "sameAs" not in h and "$900 / £700 / €800" in h and "One AI automation" not in h and "$900" in c.get("/services/").text
fl = lambda: re.search(r'<div class="float.*?</div>', home(), re.S)[0]
assert 'class="float left"' in fl() and "wa.me" not in fl() and "mailto:rajeev@pytechdigital.com" in fl()  # a chat is on, and this owner emptied WhatsApp
assert post("/admin/settings/contact", {"whatsapp": "+91 98765 43211", "email": "new@example.com"}).status_code == 303 and "wa.me/919876543211" in fl() and "mailto:new@example.com" in fl()
for part in ("contact", "google", "meta", "prices"): assert post(f"/admin/settings/{part}", {}).status_code == 303
assert post("/admin/settings/scripts", {"password": PW}).status_code == 303 and "float left" not in fl() and "tel:" not in home() and "rajeev@pytechdigital.com" in home() and "tag-settings" not in home() and "Where my prices start" not in home() and "calendly" not in home() and "linkedin.com" not in home()
g = {"h1": "How do I test <this> guide?", "title": "A test guide title for the site", "descr": "A description that is long enough to pass the length check in the admin, more or less.", "lead": "Short answer.", "slug": "", "body": "## Part\n\n<script>x</script> [bad](javascript:alert(1)) **bold** " + "useful words " * 120}
assert post("/admin/guides/0", {**g, "body": "short", "do": "publish"}).status_code == 422 and post("/admin/guides/0", {**g, "slug": "app-or-website", "do": "draft"}).status_code == 422
u = "/guides/how-do-i-test-this-guide/"
r = post("/admin/guides/0", {**g, "do": "draft"}); gid = r.headers["location"].split("?")[0]; assert c.get(u).status_code == 404 and u not in c.get("/sitemap.xml").text and "How do I test" in get(gid + "/preview").text
assert post(gid, {**g, "do": "publish"}).status_code == 303
h = c.get(u).text; assert "<script>x" not in h and "javascript:" not in h and "%%" not in h and "<strong>bold" in h and h.count("<h1") == 1 and f'canonical" href="https://erfreelancers.com{u}"' in h; json.loads(re.search(r'ld\+json">(.*?)</script>', h, re.S)[1])
assert u in c.get("/sitemap.xml").text and u in c.get("/guides/").text and u in c.get("/llms.txt").text and c.get(u[:-1]).status_code == 301
assert post(gid, {"do": "delete"}).status_code == 422 and post(gid, {"do": "delete", "sure": "yes"}).status_code == 303 and c.get(u).status_code == 404
assert c.get("/_admin/guide.html").status_code == 404 and c.get("/", headers={"If-None-Match": c.get("/").headers["etag"]}).status_code == 304
# blog and case studies
import io; from PIL import Image
def shot(fmt="JPEG", size=(3000, 2000)):
    b = io.BytesIO(); im = Image.new("RGB", size, "#3340c9"); ex = im.getexif(); ex[0x0112] = 6; ex[0x010E] = "private place"; im.save(b, fmt, **({"exif": ex} if fmt == "JPEG" else {})); return b.getvalue()
up = lambda u, d, files=None: c.post(u, data={"csrf": csrf(), **d}, files=files or {"photo": ("", b"")}, headers=H)
ED = get("/admin/blog/new"); assert "script-src 'self'" in ED.headers["content-security-policy"] and "script-src" not in get("/admin/blog").headers["content-security-policy"] and get("/admin/nothing").status_code == 404
long = "Useful sentence about real work. " * 40
b = {"h1": "How long does a small website take?", "lead": "Usually a few weeks.", "body": "First line\nsecond line <script>x</script>\n\nLast part. " + long}
assert up("/admin/blog/0", {**b, "body": "short", "do": "publish"}).status_code == 422 and up("/admin/blog/0", {**b, "h1": "वेबसाइट", "do": "draft"}).status_code == 422 and up("/admin/blog/0", {**b, "date": "2999-01-01", "do": "draft"}).status_code == 422
assert up("/admin/blog/0", {**b, "do": "photo"}, {"photo": ("a.jpg", b"not a picture", "image/jpeg")}).status_code == 422
r = up("/admin/blog/0", {**b, "do": "photo", "at": "15", "photo_alt": "A [desk]"}, {"photo": ("a.jpg", shot(), "image/jpeg"), "coverfile": ("c.png", shot("PNG"), "image/png")}); assert r.status_code == 200 and "data-unsaved" in r.text
import html as H_; body = H_.unescape(re.search(r'name="body"[^>]*>\n(.*?)</textarea>', r.text, re.S)[1]); cover = re.search(r'name="cover" value="(.*?)"', r.text)[1]; pic = re.search(r"/media/(\S+?)\)", body)[1]
assert "x</script>\n\n![A  desk](/media/" in body and "-1067x1600.webp" in pic, (body[:90], pic)
im = c.get(f"/media/{pic}"); assert im.headers["content-type"] == "image/webp" and b"private place" not in im.content and "immutable" in im.headers["cache-control"]
r = up("/admin/blog/0", {**b, "body": body, "cover": cover, "do": "draft"}); pid = r.headers["location"].split("?")[0]; u = "/blog/how-long-does-a-small-website-take/"
assert c.get(u).status_code == 410 and u not in c.get("/blog/").text + home() + c.get("/sitemap.xml").text and "How long" in get(pid + "/preview").text
assert up(pid, {**b, "body": body, "cover": cover, "do": "publish", "date": "2026-12-01"}).headers["location"].endswith("live")
h = c.get(u).text; p = P(); p.feed(h); assert "<script>x" not in h and "%%" not in h and "<br" in h and p.h1 == 1 and "1 December 2026" in h and all(i.get("width") and "alt" in i for i in p.imgs) and f"{cover[:-5]}.jpg" in h and h.count('aria-current="page"') + h.count("aria-current=page") == 2
j = json.loads(re.search(r'ld\+json">(.*?)</script>', h, re.S)[1])["@graph"][0]; assert j["@type"] == "BlogPosting" and j["datePublished"] == "2026-12-01" and c.get(j["image"].removeprefix("https://erfreelancers.com")).headers["content-type"] == "image/jpeg"
for x in ("/blog/", "/sitemap.xml", "/llms.txt"): assert u in c.get(x).text, x
s = {"h1": "Online booking for a clinic", "lead": "Patients now book by themselves.", "sector": "Clinic, UK", "client": "A & B <clinic>", "link": "example.com/x", "problem": long, "work": "- one\n- two", "result": ""}
assert up("/admin/case-studies/0", {**s, "do": "publish"}).status_code == 422 and up("/admin/case-studies/0", {**s, "link": "javascript:alert(1)", "do": "draft"}).status_code == 422
r = up("/admin/case-studies/0", {**s, "result": "Fewer calls.", "do": "publish"}); sid = r.headers["location"].split("?")[0]; v = "/case-studies/online-booking-for-a-clinic/"
h = c.get(v).text; assert "A &amp; B &lt;clinic&gt;" in h and "<h2>The result</h2>" in h and "https://example.com/x" in h and "<li>one" in h and v in c.get("/work/").text and v in c.get("/case-studies/").text and v in home() and c.get(v[:-1]).status_code == 301
assert get(sid.replace("case-studies", "blog")).status_code == 404 and up(sid, {**s, "slug": "other", "result": "Fewer calls.", "do": "draft"}).status_code == 303 and c.get(v).status_code == 404 and v not in home()
old = server.posts.folder() / pic; os.utime(old, (1, 1)); server.posts.tidy(); assert old.exists()
assert up(pid, {"do": "delete"}).status_code == 422 and up(pid, {"do": "delete", "sure": "yes"}).status_code == 303 and c.get(u).status_code == 410
server.posts.tidy(); assert not old.exists() and server.posts.known(cover)
# the first posts: three of each, added once, and gone for good when the owner deletes them
with server.store.db() as con: first = con.execute("select id, kind from posts where live=1 order by id").fetchall()
assert sorted(r["kind"] for r in first) == ["blog"] * 3 + ["case-studies"] * 3
for r in first: assert up(f"/admin/{r['kind']}/{r['id']}", {"do": "delete", "sure": "yes"}).status_code == 303
server.posts.seed(); server.store.pages.clear(); h = c.get("/blog/"); assert h.status_code == 200 and 'content="noindex"' in h.text and "/blog/</loc>" not in c.get("/sitemap.xml").text and "From the blog" not in home()
NEW = "my-own-long-password"
assert post("/admin/settings/password", {"password": PW, "new": "short", "repeat": "short"}).status_code == 422 and post("/admin/settings/password", {"password": PW, "new": NEW, "repeat": NEW}).headers["location"] == "/admin/login"
server.store.load(); assert NEW not in str(server.store.S) and c.post("/admin/login", data={"password": PW}, headers=H).status_code == 401 and c.post("/admin/login", data={"password": FIRST}, headers=H).status_code == 401 and c.post("/admin/login", data={"password": NEW + " "}, headers=H).status_code == 303
assert c.get("/api/health").status_code == 200 and len(list(pathlib.Path(os.environ["DATA_DIR"], "backups").glob("*.db"))) == 1
assert post("/admin/logout", {}).status_code == 303 and get("/admin/").status_code == 303
assert [c.post("/admin/login", data={"password": "x"}, headers=H).status_code for _ in range(11)][-1] == 429
print(len(urls), "addresses and the server passed")
