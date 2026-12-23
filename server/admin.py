"""The owner's admin: settings, guides and enquiries. No tags and no outside scripts ever load here."""
import csv, datetime as dt, hashlib, hmac, io, os, pathlib, re, secrets, time
from urllib.parse import urlsplit
import jinja2
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response
import store
from limits import allowed, hits

router = APIRouter()
env = jinja2.Environment(loader=jinja2.FileSystemLoader(pathlib.Path(__file__).parent), autoescape=True, trim_blocks=True, lstrip_blocks=True)
HOURS = 8
sessions = {}  # token -> (last use, CSRF code)
first_password = lambda: os.environ.get("ADMIN_PASSWORD", "")
def scramble(word, salt): return hashlib.scrypt(word.encode(), salt=bytes.fromhex(salt), n=2**14, r=8, p=1).hex()
CSP = "default-src 'none'; style-src 'self'; img-src 'self'; font-src 'self'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'"

def guard(req, need_login=True, first=False):
    if len(first_password()) < 12: raise HTTPException(404)
    # Only a real page visit may read or change anything here, never a script running on the public pages.
    h = req.headers
    if h.get("sec-fetch-dest", "document") != "document" or h.get("sec-fetch-mode", "navigate") != "navigate": raise HTTPException(403)
    if req.method == "POST" and urlsplit(h.get("origin", "")).netloc != h.get("host"): raise HTTPException(403)
    token = req.cookies.get("er_admin", ""); s = sessions.get(token)
    if s and time.time() - s[0] < HOURS * 3600: 
        sessions[token] = (time.time(), s[1])
        # The password made on the server only opens the page where the owner chooses their own.
        if not store.S["password"] and not first: raise HTTPException(303, headers={"Location": "/admin/first"})
        return s[1]
    sessions.pop(token, None)
    if need_login: raise HTTPException(303, headers={"Location": "/admin/login"})

def show(view, code=200, **kw):
    r = HTMLResponse(env.get_template("admin.html").render(view=view, s=store.S, **kw), code)
    return r

async def form(req, limit=200_000, first=False):
    csrf = guard(req, first=first)
    if int(req.headers.get("content-length") or limit + 1) > limit: raise HTTPException(413)
    f = {k: v for k, v in (await req.form(max_files=0, max_fields=40)).items() if isinstance(v, str)}
    if not hmac.compare_digest(f.get("csrf", "").encode(), csrf.encode()): raise HTTPException(403)
    return csrf, f

def right_password(req, given):
    key = ("admin", req.client.host)
    if not allowed(key, 10, 900) or not allowed(("admin", "all"), 60, 900): raise HTTPException(429)
    kept = store.S["password"]  # set once the owner has chosen their own; the generated one stops working then
    given = given.strip()
    if kept: salt, want = kept.split(":"); ok = hmac.compare_digest(scramble(given[:200], salt), want)
    else: ok = hmac.compare_digest(given.encode(), first_password().encode())
    if ok: hits.pop(key, None)
    return ok

def new_password(f):
    word = f.get("new", "").strip()
    if not 12 <= len(word) <= 200: raise ValueError(f"नया पासवर्ड कम से कम 12 अक्षर का चाहिए, अभी {len(word)} है। (At least 12 characters.)")
    if word != f.get("repeat", "").strip(): raise ValueError("दोनों बार एक जैसा पासवर्ड नहीं लिखा गया। (The two passwords are not the same.)")
    if hmac.compare_digest(word.encode(), first_password().encode()): raise ValueError("पहले वाले से अलग पासवर्ड चुनिए। (Choose a different password from the first one.)")
    salt = secrets.token_hex(16); return f"{salt}:{scramble(word, salt)}"

def sign_in(req, r):
    token = secrets.token_urlsafe(32); sessions[token] = (time.time(), secrets.token_urlsafe(24))
    r.set_cookie("er_admin", token, path="/admin", httponly=True, samesite="strict", secure=req.url.scheme == "https", max_age=HOURS * 3600)
    return r

@router.get("/admin")
def slash(): return RedirectResponse("/admin/", 301)

@router.get("/admin/login")
def login_page(req: Request):
    return RedirectResponse("/admin/", 303) if guard(req, False, True) else show("login")

@router.post("/admin/login")
async def login(req: Request):
    guard(req, False, True)
    if int(req.headers.get("content-length") or 9999) > 5000: raise HTTPException(413)
    f = await req.form(max_files=0, max_fields=5)
    if not right_password(req, str(f.get("password", ""))): return show("login", 401, error="पासवर्ड सही नहीं है, फिर से कोशिश कीजिए। (Wrong password.)")
    for k in [k for k, v in sessions.items() if time.time() - v[0] > HOURS * 3600]: del sessions[k]
    return sign_in(req, RedirectResponse("/admin/", 303))

@router.get("/admin/first")
def first_page(req: Request):
    csrf = guard(req, first=True)
    return RedirectResponse("/admin/", 303) if store.S["password"] else show("first", csrf=csrf)

@router.post("/admin/first")
async def first_save(req: Request):
    csrf, f = await form(req, 5000, True)
    if store.S["password"]: return RedirectResponse("/admin/", 303)
    try: store.save({"password": new_password(f)})
    except ValueError as e: return show("first", 422, csrf=csrf, error=str(e))
    sessions.clear(); return sign_in(req, RedirectResponse("/admin/", 303))

@router.post("/admin/logout")
async def logout(req: Request):
    await form(req, first=True); sessions.pop(req.cookies.get("er_admin", ""), None)
    r = RedirectResponse("/admin/login", 303); r.delete_cookie("er_admin", path="/admin"); return r

# ---- enquiries
@router.get("/admin/")
def enquiries(req: Request):
    csrf = guard(req)
    with store.db() as con:
        rows = con.execute("select * from enquiries order by id desc limit 500").fetchall()
        old = con.execute("select count(*) from enquiries where at < datetime('now','-12 months')").fetchone()[0]
    return show("enquiries", csrf=csrf, rows=rows, old=old, mail=all(os.environ.get(k) for k in ("SMTP_HOST", "SMTP_USER", "SMTP_PASSWORD")))

@router.post("/admin/enquiries/delete")
async def delete_enquiry(req: Request):
    _, f = await form(req)
    with store.db() as con: con.execute("delete from enquiries where id=?", (f.get("id"),))
    return RedirectResponse("/admin/", 303)

COLS = ("id", "at", "name", "email", "country", "need", "message", "emailed")
@router.get("/admin/enquiries.csv")
def export(req: Request):
    guard(req); out = io.StringIO(); w = csv.writer(out); w.writerow(COLS)
    safe = lambda v: "'" + v if isinstance(v, str) and v[:1] in tuple("=+-@\t") else v
    with store.db() as con: w.writerows([[safe(v) for v in r] for r in con.execute(f"select {','.join(COLS)} from enquiries order by id")])
    return Response("\ufeff" + out.getvalue(), media_type="text/csv; charset=utf-8", headers={"Content-Disposition": "attachment; filename=enquiries.csv"})

# ---- settings
FIELDS = {"contact": {"phone": store.read_phone, "whatsapp": store.read_phone, "email": store.read_email, "booking": store.read_link(), "linkedin": store.read_link("linkedin.com"), "github": store.read_link("github.com")},
          "prices": {k: store.read_price for k, _ in store.PRICES},
          "google": {"gsc": store.read_gsc, "ads": store.read_ads, "label": store.read_label, "ga": store.read_ga},
          "meta": {"meta_domain": store.read_meta, "pixel": store.read_pixel}}

@router.get("/admin/settings")
def settings(req: Request):
    return show("settings", csrf=guard(req), v={**store.S, "gsc": store.S["gsc"] or store.S["gsc_file"]}, saved=req.query_params.get("saved"))

@router.post("/admin/settings/{part}")
async def save_settings(part: str, req: Request):
    csrf, f = await form(req); new = {}; again = False
    typed = {**store.S, "gsc": store.S["gsc"] or store.S["gsc_file"], **{k: f[k] for k in f if k in store.KEYS}}
    try:
        if part == "scripts":
            if not right_password(req, f.get("password", "")): raise ValueError("Type your admin password again to save scripts. That was not the right one.")
            for k in ("head", "chat"):
                new[k] = f.get(k, "").strip()
                if len(new[k]) > 20000: raise ValueError("That script is too long (20,000 characters at most).")
                if new[k] and not re.search(r"<script[\s>]", new[k], re.I): raise ValueError("Paste the whole code, including the <script> and </script> parts.")
        elif part == "password":
            if not right_password(req, f.get("password", "")): raise ValueError("अभी वाला पासवर्ड सही नहीं है। (The present password was not right.)")
            new["password"] = new_password(f); again = True
        elif part in FIELDS:
            for k, read in FIELDS[part].items():
                got = read(f.get(k, "")); new.update(got if isinstance(got, dict) else {k: got})
            if new.get("label") and not new.get("ads"): raise ValueError("A conversion label also needs the Google Ads ID (AW-...).")
        else: raise HTTPException(404)
    except ValueError as e: return show("settings", 422, csrf=csrf, v=typed, error=str(e), part=part)
    store.save(new)
    if again: sessions.clear(); return RedirectResponse("/admin/login", 303)
    return RedirectResponse(f"/admin/settings?saved={part}#{part}", 303)

# ---- guides
@router.get("/admin/guides")
def guides(req: Request):
    csrf = guard(req)
    with store.db() as con: rows = con.execute("select * from guides order by id desc").fetchall()
    return show("guides", csrf=csrf, rows=rows)

def one(gid):
    with store.db() as con: g = con.execute("select * from guides where id=?", (gid,)).fetchone()
    if not g: raise HTTPException(404)
    return g

@router.get("/admin/guides/new")
def new_guide(req: Request): return show("guide", csrf=guard(req), g={"id": 0, "art": "g-brief"}, art=store.ART)

@router.get("/admin/guides/{gid}")
def edit_guide(gid: int, req: Request): return show("guide", csrf=guard(req), g=one(gid), art=store.ART, saved=req.query_params.get("saved"))

@router.get("/admin/guides/{gid}/preview")
def preview(gid: int, req: Request):
    guard(req); t = store.guide_page(one(gid)).replace("</head>", '<meta name="robots" content="noindex"></head>')
    r = HTMLResponse(re.sub(r"<!--(phone|phone-lines|booking|profiles|prices|head|choices|tags)-->", "", t))
    r.headers["Content-Security-Policy"] = "default-src 'none'; style-src 'self' 'unsafe-inline'; img-src 'self'; font-src 'self'; frame-ancestors 'none'; form-action 'none'; base-uri 'none'"
    return r

@router.post("/admin/guides/{gid}")
async def save_guide(gid: int, req: Request):
    csrf, f = await form(req); g = {k: f.get(k, "").strip() for k in ("h1", "title", "descr", "lead", "body", "slug", "art")}
    old = one(gid) if gid else None
    if f.get("do") == "delete" and gid:
        if f.get("sure") != "yes": return show("guide", 422, csrf=csrf, g=old, art=store.ART, error="Tick the small box beside Delete first.")
        with store.db() as con: con.execute("delete from guides where id=?", (gid,))
        store.pages.clear(); return RedirectResponse("/admin/guides", 303)
    live = 1 if f.get("do") == "publish" else 0
    for k in ("h1", "title", "descr", "lead"): g[k] = " ".join(g[k].split())
    g["slug"] = old["slug"] if old and old["born"] else re.sub(r"[^a-z0-9]+", "-", (g["slug"] or g["h1"]).lower()).strip("-")[:80]
    g["art"] = g["art"] if g["art"] in store.ART else "g-brief"
    words = len(re.findall(r"\w+", g["body"])); wrong = []
    if not g["h1"] or not g["slug"]: wrong.append("Write the heading first.")
    if (store.ROOT / "guides" / g["slug"]).exists() and g["slug"]: wrong.append("The site already has a guide at this address. Change the heading or the address.")
    with store.db() as con:
        if con.execute("select 1 from guides where slug=? and id<>?", (g["slug"], gid)).fetchone(): wrong.append("Another guide already uses this address.")
        if live:
            if words < 200: wrong.append(f"This guide has {words} words. Google may treat very short pages as thin, so write at least 200 useful words before publishing. You can save it as a draft now.")
            if not 15 <= len(g["title"]) <= 70: wrong.append("The Google title should be 15 to 70 characters.")
            if not 60 <= len(g["descr"]) <= 180: wrong.append("The Google description should be 60 to 180 characters.")
            if not g["lead"]: wrong.append("Write the short answer that stands under the heading.")
            if con.execute("select 1 from guides where (title=? or descr=?) and id<>?", (g["title"], g["descr"], gid)).fetchone(): wrong.append("Another guide has the same title or description. Each page needs its own.")
        if wrong: return show("guide", 422, csrf=csrf, g={**g, "id": gid, "live": old["live"] if old else 0, "born": old["born"] if old else ""}, art=store.ART, error=" ".join(wrong))
        today = dt.date.today().isoformat(); vals = [*(g[k] for k in ("slug", "title", "h1", "descr", "lead", "body", "art")), live, (old["born"] if old else None) or (today if live else None), today]
        if gid: con.execute("update guides set slug=?,title=?,h1=?,descr=?,lead=?,body=?,art=?,live=?,born=?,updated=? where id=?", (*vals, gid))
        else: gid = con.execute("insert into guides(slug,title,h1,descr,lead,body,art,live,born,updated) values(?,?,?,?,?,?,?,?,?,?)", vals).lastrowid
    store.pages.clear()
    return RedirectResponse(f"/admin/guides/{gid}?saved={'live' if live else 'draft'}", 303)
