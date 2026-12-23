# Er. Rajeev, erfreelancers.com

A prebuilt website of 54 pages and one small server for the enquiry form and the owner's admin, with everything in SQLite. No MongoDB and no build step on the server.

## Host it

On the present server, both steps are scripts, run as root from a clone of this repository in `/docker/erfreelancers/app`:

```
git pull && bash deploy/deploy.sh   # install or update; goes back to the previous version if the new one fails
bash deploy/add_to_caddy.sh         # once: connects the domain to the shared Caddy proxy
```

By hand, the same work is:

1. Copy this folder to `/docker/erfreelancers/app`.
2. Create `/docker/erfreelancers/backend.env` (mode 600). Only the first line is required:

```
ADMIN_PASSWORD=            # generate on the server, 12 characters or more; without it /admin answers 404
NOTIFY_TO=                 # optional; empty means the email address set in the admin
SMTP_HOST=smtp.gmail.com   # leave the SMTP lines empty until there is an app password
SMTP_PORT=465
SMTP_USER=
SMTP_PASSWORD=
```

3. `docker compose up -d --build`
4. Health: `http://erfreelancers-app:8018/api/health` on the `edge` network. Caddy sends `erfreelancers.com` there and redirects `www`.

Comments after a value are only for this page: leave them out of the real file.

The app copies its database to `/data/backups` once a day and keeps seven copies. For a copy off the server, take the `enquiries` volume (`/data/enquiries.db`). It holds enquiries, settings and guides written in the admin. Keep it when updating the app.

Caddy must pass the original `Host` (its default) and `X-Forwarded-Proto`, because the admin checks both. Run one process only: sign-ins and limits are kept in memory.

## Admin

`https://erfreelancers.com/admin/`, sign in with `ADMIN_PASSWORD`. The first sign-in only opens a page where the owner must choose their own password. From then on the generated one stops working and a restart does not bring it back. If the new one is lost, run this on the server and sign in with `ADMIN_PASSWORD` again:

```
docker exec erfreelancers-app python -c "import sqlite3; c=sqlite3.connect('/data/enquiries.db'); c.execute('delete from settings where key=?', ('password',)); c.commit()"
docker restart erfreelancers-app
```

- **Enquiries:** read, delete, download as CSV. Without SMTP settings they are saved here and no email is sent.
- **Guides:** write, preview, publish. A published guide appears on /guides/, in sitemap.xml and in llms.txt.
- **Settings:** phone, WhatsApp, email, call booking link, LinkedIn, GitHub, starting prices, Search Console, Google Ads and conversion label, Analytics, Meta domain and Pixel, chat and other scripts. Whole snippets can be pasted. An empty field shows nothing on the site.

Ads, analytics, chat and other scripts load only after a visitor presses Accept. With none of them set, there is no cookie question. If a script makes the site misbehave, empty its box: scripts never load in the admin.

## Change it

Text is in `content/`, one file for each page. Name, email and working hours are in `site.json`.

- Photo: `static/img/rajeev-sun.webp` (home page, transparent, 720 x 896), `rajeev.jpg` (800 x 960) and `rajeev-small.jpg` (256 x 256).
- After any change: `pip install -r requirements-build.txt`, then `python build.py`. Set `updated: YYYY-MM-DD` in a page when its text really changes, so the sitemap stays truthful.
- Pictures: `tools/scenes.py` draws the moving illustrations in `static/img/art/`, and `art.json` holds their descriptions.
- Tests: `python test_site.py`

## Old addresses

`server/old_urls.json`: old pages with a real equivalent redirect (301). Other old locations, freelancer and blog addresses answer 410, everything else unknown answers 404.
