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

The app copies its database to `/data/backups` once a day and keeps seven copies. For a copy off the server, take the `enquiries` volume (`/data/enquiries.db`). It holds enquiries, settings and everything written in the admin. The photos are in `/data/media` in the same volume and are not part of the daily copies, so copy that folder too. Keep it when updating the app.

Caddy must pass the original `Host` (its default) and `X-Forwarded-Proto`, because the admin checks both. Run one process only: sign-ins and limits are kept in memory.

## Admin

`https://erfreelancers.com/admin/`, sign in with `ADMIN_PASSWORD`. The first sign-in only opens a page where the owner must choose their own password. From then on the generated one stops working and a restart does not bring it back. If the new one is lost, run this on the server and sign in with `ADMIN_PASSWORD` again:

```
docker exec erfreelancers-app python -c "import sqlite3; c=sqlite3.connect('/data/enquiries.db'); c.execute('delete from settings where key=?', ('password',)); c.commit()"
docker restart erfreelancers-app
```

- **Enquiries:** read, delete, download as CSV. Without SMTP settings they are saved here and no email is sent.
- **Blog** and **Case studies:** write, add photos, preview, publish. Lists, the home page, sitemap.xml and llms.txt fill themselves. The first three of each come from `server/seeds/` and are added to the database once, at the first start. After that they belong to the owner: edits and deletions stay. A list without live posts says so and is not offered to search engines. Photos are resized, stripped of location data and kept in `/data/media`; a photo that nothing uses is removed after a week.
- **Guides:** write, preview, publish. A published guide appears on /guides/, in sitemap.xml and in llms.txt.
- **Settings:** phone, WhatsApp, email, call booking link, LinkedIn, GitHub, starting prices, Search Console, Google Ads and conversion label, Analytics, Meta domain and Pixel, chat and other scripts. Whole snippets can be pasted. An empty field shows nothing on the site, except email, which falls back to the address in `site.json`. The round WhatsApp and email buttons use the same two fields and move to the left when a chat is on.

Ads, analytics, chat and other scripts load only after a visitor presses Accept. With none of them set, there is no cookie question. If a script makes the site misbehave, empty its box: scripts never load in the admin.

## Change it

Text is in `content/`, one file for each page. Name, email and working hours are in `site.json`.

- Design: white, one dark teal, one typeface (Mona Sans, self-hosted), no decorative pictures. The only images are real screens of the projects in `static/img/work/` and the covers of blog posts and case studies. Motion (the scenes beside the home heading, live clocks, cards that stack, things that rise into view) is in `static/site.js` and the end of `static/site.css`. It is off for visitors who ask for reduced motion, and nothing depends on it. The owner does not want a photo of themselves on the site. LinkedIn is linked in one place only, just above the footer.
- Logo: `tools/brand.py` draws the small Er mark and the name. `static/img/og.png` is the picture for shared links.
- After any change: `pip install -r requirements-build.txt`, then `python build.py`. Set `updated: YYYY-MM-DD` in a page when its text really changes, so the sitemap stays truthful.
- Tests: `python test_site.py`

## Old addresses

`server/old_urls.json`: old pages with a real equivalent redirect (301). `services` and `areas` do this for every old address with that service or place in it. Other old locations, freelancer and blog addresses answer 410, everything else unknown answers 404.
