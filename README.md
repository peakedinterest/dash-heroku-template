# Security Incident Recorder

A web app for recording **physical/site security incidents** (theft, trespassing,
vandalism, access violations, etc.) across a multi-site organization. Built with
**Dash + Flask**, deployable on Heroku.

## Features

- **User accounts + roles** — `reporter` and `admin`, with session login (Flask-Login).
- **Multi-site** — Sites with sub-Areas. Reporters are scoped to their assigned site(s);
  admins see everything. All scoping is enforced server-side.
- **Incident records** — title, description, date/time, site/area + location detail,
  category, severity, status, people involved, witnesses, and photo/PDF attachments.
- **Status workflow** — Open → Investigating → Closed.
- **Search & filter** — by site, status, severity, category, and free text.
- **Dashboard** — Plotly charts (over time, by severity/category/status/site) + KPI cards,
  filterable by site.
- **CSV export** — exports the currently filtered incident list.

## Tech stack

Dash 2.x · Flask 3 · Flask-Login · Flask-WTF (CSRF) · Flask-SQLAlchemy · Flask-Migrate ·
Plotly · pandas · gunicorn · Python 3.11.

## Architecture

A hybrid Flask + Dash app. Login/register/logout are plain Flask routes with CSRF-protected
forms; everything under `/app/` is a Dash multi-page app protected by a `before_request` auth
gate. Roles are enforced inside callbacks (`auth.require_role`) and in the service layer
(`services/incidents.py`), never trusted from the browser.

```
app.py            entry point (exposes `server` for gunicorn)
config.py         env-driven config + DATABASE_URL handling
db.py             SQLAlchemy instance
models.py         User, Site, Area, Incident, Attachment
auth.py           Flask-Login, auth routes, gate, require_role, CLI commands
routes.py         CSV export + attachment download (plain Flask)
forms.py          login/register forms
pages/            Dash pages: incident_list, incident_new, incident_detail, dashboard, sites
components/        shared navbar
services/          incidents (scoped queries), storage (swap-ready), export (CSV)
templates/         Jinja for the auth pages
migrations/        Alembic migrations
tests/            pytest suite
```

## Run locally

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt

cp .env.example .env          # set SECRET_KEY; leave DATABASE_URL unset for SQLite
export FLASK_APP=app

flask db upgrade              # create tables from migrations
flask seed-admin --username admin --email admin@example.com --password "ChangeMe123!"

python app.py                # http://127.0.0.1:8050  (redirects to /login)
```

Then: log in as admin → **Sites** (create sites + areas) → **Add user** (register reporters and
assign sites) → **New incident** → review on **Incidents** and **Dashboard** → export CSV.

## Tests

```bash
pytest
```

Covers models, auth/role gating, site-scoping (the security-critical core), CSV export, and
upload validation.

## Deploy to Heroku (with persistent Postgres)

SQLite is fine for local/demo use, but **Heroku's filesystem is ephemeral** — both the SQLite
database and locally-stored attachments are wiped on every restart/deploy. For a real deployment:

```bash
heroku create
heroku addons:create heroku-postgresql:essential-0        # sets DATABASE_URL (postgres://...)
heroku config:set SECRET_KEY=$(python -c "import secrets; print(secrets.token_hex(32))")
heroku config:set APP_ENV=production
git push heroku HEAD:main                                  # release phase runs `flask db upgrade`
heroku run flask seed-admin --username admin --email you@example.com --password "..."
```

No code change is needed to switch databases: `config.database_uri()` rewrites Heroku's
`postgres://` to the `postgresql://` scheme SQLAlchemy requires, and `psycopg2-binary` is
already installed.

### Attachments in production

Local disk storage is **demo-only**. Before real use, implement an `S3Storage` backend in
`services/storage.py` (the `StorageBackend` ABC and `get_storage()` factory are built for this)
and set `STORAGE_BACKEND=s3`. The DB schema does not change — `Attachment.storage_key` already
holds an opaque key that works for both local paths and object-store keys.
