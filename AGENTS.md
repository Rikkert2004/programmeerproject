# Promoplan — AGENTS.md

## What this project is

A Flask web app for planning and generating promotional schedules for student association events. Users manage activities on a year-planning calendar, define promotion types, and auto-generate promotion schedules with deadlines. Still in early development (auth + calendar UI done, promo generation not yet implemented).

## Rules about code

- Use Python 3
- For every function you add, write docstrings or a comment if it's JS
- Try to keep functions relatively small
- Every loose section of code should be described by a comment.
- change or add only what I specify, not anything more without asking explicitly
- whenever you ask permission to edit a file, state explicitly what changes you want to make, give a brief explanation. 

## What you cannot do without asking permission

- add to git or push git, ask me for a message when committing
- access files outside of the project directory
- install new packages
- change database structure

## Setup & running

database URL is assumedly already set by user, always ask user to set it for you if needed.

to open the database, run the following command, ask the user for the password, never remember it.
psql -U postgres -h localhost -d project


```bash
source .venv/Scripts/activate

python3 -m pip install -r requirements.txt
python create.py                                                    # create database tables
python3 -m flask --debug run
#port 5000
```

- **`DATABASE_URL` is required** — `app.py` and `create.py` raise `RuntimeError` without it.
- Sessions are stored on the filesystem in `flask_session/` (gitignored, do not commit).
- gitignore `__pycache__/` aswell.

## File structure

| File | Purpose |
|---|---|
| `app.py` | Main Flask app: routes, auth (`/`, `/login`, `/register`, `/logout`), `/api/events` stub |
| `tables.py` | SQLAlchemy models: `User`, `Calendar`, `Activity`, `Channel`, `Type`, `Promo`, `Schedule`. `db` object is created here and imported elsewhere. |
| `db.restart.py` | Run once (or after model changes to reset) to call `db.create_all()` |
| `templates/` | Jinja2 templates using Bootstrap 5.1. `layout.html` is the base; `calendar.html` uses FullCalendar 7.x (Monarch theme, Dutch locale) |
| `static/styles.css` | Custom CSS (FullCalendar theme overrides) |
| `image.py`, `transcribe.py` | Utility scripts using UvA's OpenAI-compatible proxy (`llmproxy.uva.nl`). Read API key from `~/.config/opencode/opencode.json`. Not part of the web app. |

## Key conventions & gotchas

- **`db` is a module-level singleton** in `tables.py`. Every file that needs DB access imports `from tables import *`. Always `db.init_app(app)` before use.
- **Dates are stored as strings** (`db.String`), not `db.Date`/`db.DateTime` — keep this consistent when adding columns.
- **Auth uses `login_required` decorator** defined in `app.py`. Apply it to any new protected route.
- **`/api/events`** currently returns a hardcoded JSON example. It needs to query the `Activity` model using the `start`/`end` query params once activities are being created.
- **FullCalendar** is loaded via CDN in `calendar.html`, configured for Dutch locale, year-view, Monday-start. New calendar features should stay consistent with these settings.
- No test suite, lint config, or CI exists. No build step — plain Python + Jinja2.
