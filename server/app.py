"""Serves the site, accepts enquiries and hosts the owner's admin."""
import hashlib, json, logging, os, pathlib, re, smtplib
from email.message import EmailMessage
from fastapi import BackgroundTasks, FastAPI, HTTPException, Request
from fastapi.exception_handlers import http_exception_handler
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, PlainTextResponse, RedirectResponse, Response
from starlette.datastructures import MutableHeaders
import admin, posts, store
from limits import allowed

ROOT = store.ROOT
OLD = json.loads((pathlib.Path(__file__).parent / "old_urls.json").read_text())
store.setup()
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(GZipMiddleware, minimum_size=900)
log = logging.getLogger("uvicorn.error")

def notify(row_id, d):
    host, user, pw = (os.environ.get(k, "") for k in ("SMTP_HOST", "SMTP_USER", "SMTP_PASSWORD"))
    if not (host and user and pw): return
    m = EmailMessage(); m["Subject"] = f"Website enquiry: {d['need']} from {d['name']}"; m["From"] = user; m["To"] = os.environ.get("NOTIFY_TO") or store.S["email"]; m["Reply-To"] = d["email"]
    m.set_content("\n".join(f"{k.title()}: {d[k]}" for k in ("name", "email", "country", "need")) + "\n\n" + d["message"])
    try:
        with smtplib.SMTP_SSL(host, int(os.environ.get("SMTP_PORT") or "465"), timeout=20) as s: s.login(user, pw); s.send_message(m)
        with store.db() as con: con.execute("update enquiries set emailed=1 where id=?", (row_id,))
    except Exception as e: log.error("Enquiry %s is saved but its email failed: %s", row_id, type(e).__name__)

class Headers:
    def __init__(self, app): self.app = app
    async def __call__(self, scope, receive, send):
        if scope["type"] != "http": return await self.app(scope, receive, send)
        private = scope["path"].startswith("/admin")
        async def add(m):
            if m["type"] == "http.response.start":
                h = MutableHeaders(scope=m); h["X-Content-Type-Options"] = "nosniff"; h["X-Frame-Options"] = "DENY"
                h["Referrer-Policy"] = "same-origin" if private else "strict-origin-when-cross-origin"
                if private: h["Cache-Control"] = "no-store"; h["Cross-Origin-Opener-Policy"] = "same-origin"; h["X-Robots-Tag"] = "noindex"
                h.setdefault("Content-Security-Policy", admin.CSP if private else store.policy())
            await send(m)
        await self.app(scope, receive, add)
app.add_middleware(Headers)

@app.api_route("/api/health", methods=["GET", "HEAD"])
def health():
    with store.db() as con: con.execute("select 1 from enquiries limit 1")
    try: store.backup()
    except Exception as e: log.error("The daily backup failed: %s", type(e).__name__)
    return {"ok": True}

@app.post("/api/enquiry")
async def enquiry(req: Request, bg: BackgroundTasks):
    wants_json = "application/json" in req.headers.get("accept", "")
    def say(code, text): return JSONResponse({"message": text}, code) if wants_json else (RedirectResponse("/thanks/", 303) if code == 200 else PlainTextResponse(text, code))
    if int(req.headers.get("content-length") or 0) > 40000: return say(413, "That message is too long. Please shorten it.")
    f = await req.form(max_files=0, max_fields=20)
    g = lambda k, n: re.sub(r"[\x00-\x08\x0b-\x1f\x7f]", " ", str(f.get(k, "")).replace("\r\n", "\n")).strip()[:n]
    d = {k: " ".join(g(k, n).split()) for k, n in (("name", 100), ("email", 200), ("country", 80), ("need", 60))}; d["message"] = g("message", 5000)
    thanks = "Thank you. Your message has arrived and I will answer by email."
    if g("website", 50): return say(200, thanks)
    if not d["name"] or len(d["message"]) < 10 or not re.fullmatch(r"[^@\s<>,;]+@[^@\s<>,;]+\.[^@\s<>,;]{2,}", d["email"]):
        return say(422, "Please check your name, email address and message, then send again.")
    if not allowed(("form", req.client.host), 5, 3600): return say(429, "Several messages have come from your connection. Please try again in an hour, or send an email.")
    with store.db() as con: row = con.execute("insert into enquiries(name,email,country,need,message) values(?,?,?,?,?)", tuple(d.values())).lastrowid
    bg.add_task(notify, row, d); r = say(200, thanks); r.background = bg; return r

app.include_router(admin.router)

@app.exception_handler(HTTPException)
async def problem(req, e):
    if req.url.path.startswith("/admin") and e.status_code in (403, 413, 429):
        title, words = {429: ("थोड़ी देर रुकिए", "बहुत बार गलत पासवर्ड डाला गया। 15 मिनट बाद फिर से कोशिश कीजिए। (Too many attempts. Wait 15 minutes.)")}.get(e.status_code, ("यह page पुराना हो गया था", "Admin फिर से खोलकर दोबारा कोशिश कीजिए। (Please open the admin again and retry.)"))
        return admin.show("error", e.status_code, title=title, text=words)
    return await http_exception_handler(req, e)

def text(path, req, kind="text/html", code=200):
    t = store.page(path)
    if t is None: return missing()
    tag = '"' + hashlib.sha256(t.encode()).hexdigest()[:20] + '"'
    if code == 200 and tag in req.headers.get("if-none-match", ""): return Response(status_code=304, headers={"ETag": tag, "Cache-Control": "no-cache"})
    return Response(t, code, {"Cache-Control": "no-cache", "ETag": tag}, kind + "; charset=utf-8")

def old_page(clean):
    """The new page that does the job of an old service or area page, if there is one. The old site had both /india/pune/freelance-x/ and /freelance-x/india/pune/."""
    parts = clean.strip("/").split("/")
    if parts[0] in ("services", "locations"): parts = parts[1:]
    service = [x for x in parts if x.startswith("freelance-")]; area = [x for x in parts if x not in service]
    if len(service) > 1 or area and area[0] not in OLD["gone"]: return None
    if service: return OLD["services"].get(service[0])
    return next((OLD["areas"][a] for a in ("/".join(area[:2]), *area[:1]) if a in OLD["areas"]), None)

def missing(code=404): return HTMLResponse(store.page("404.html"), code, {"Cache-Control": "no-cache"})

@app.api_route("/{path:path}", methods=["GET", "HEAD"])
def page(path: str, req: Request):
    clean = "/" + path.strip("/") + "/" if path.strip("/") else "/"
    old = OLD["redirect"].get(clean) or old_page(clean)
    if old: return RedirectResponse(old, 301)
    if path == "favicon.ico": path = "static/favicon.ico"
    if store.S["gsc_file"] and path == store.S["gsc_file"]: return PlainTextResponse(f"google-site-verification: {path}", media_type="text/html")
    if path.startswith("media/"):
        name = path.removeprefix("media/")
        return FileResponse(posts.folder() / name, headers={"Cache-Control": "public, max-age=31536000, immutable"}) if posts.known(name) else missing()
    f = (ROOT / path).resolve()
    if not f.is_relative_to(ROOT) or path.startswith("_admin"): return missing()
    if path in ("sitemap.xml", "llms.txt"): return text(path, req, "application/xml" if path == "sitemap.xml" else "text/plain")
    if (f / "index.html").is_file() or re.fullmatch(r"/guides/[a-z0-9-]+/|/(blog|case-studies)/([a-z0-9-]+/)?", clean):
        name = clean.strip("/") + "/index.html" if path else "index.html"
        if store.page(name) is None: return missing(410 if name.startswith("blog/") and name != "blog/index.html" else 404)  # the old site had blog posts
        if path and not path.endswith("/"): return RedirectResponse(clean + (f"?{req.url.query}" if req.url.query else ""), 301)
        return text(name, req)
    if f.is_file() and f.suffix != ".html":
        kind = {".txt": "text/plain; charset=utf-8", ".woff2": "font/woff2"}.get(f.suffix)
        return FileResponse(f, media_type=kind, headers={"Cache-Control": "public, max-age=31536000, immutable" if req.url.query.startswith("v=") else "public, max-age=86400"})
    first = clean.strip("/").split("/")[0]
    return missing(410 if first in OLD["gone"] or re.match(r"freelance-|sitemaps?$", first) else 404)
