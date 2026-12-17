# Promoplan

Promoplan is a Flask web app for managing activities and planning their promotional moments. It provides a user friendly calendar interface and can export activities to Google Calendar as well as export promo-schedules as text messages.

Screencast: For a demo-video, visit this link: https://app.screencastify.com/watch/aa1A4PNqTLZ0X2WirCId

## Features

- Create and manage calendars, organisers and promo-types.
- Build a promo schedule and instantly generate all specified promo-moments for all selected activities.
- View and edit activities and promos in an interactive calendar. Fully customizable after generation, you're always making the final choice.
- Connect a Google account, select a writable calendar and export activities. Update exported activities upon next export.
- Copy promo schedules as text ready to be sent to activity organisers.

## Tech stack

- Python, Flask and SQLAlchemy
- PostgreSQL
- FullCalendar and JavaScript
- Google Calendar API and OAuth 2.0

## Setup

Use Python 3.12 or newer. Create and activate a virtual environment, then install the dependencies:

```bash
python -m venv .venv
.venv\Scripts\activate #Macbooks: source .venv/bin/activate
python -m pip install requirements
```

Create a `.env` file in the project root:

```dotenv
FLASK_SECRET_KEY=replace-with-a-long-random-secret
GOOGLE_TOKEN_ENCRYPTION_KEY=replace-with-a-generated-fernet-key
GOOGLE_CLIENT_SECRETS_FILE=/path/to/google-client-secrets.json
GOOGLE_REDIRECT_URI=http://127.0.0.1:5000/google/callback
```

The database must be created with postgreSQL and configured as per tables.py, which can be carried out by running db-restart.py. In the environment variables the database URL must be set like this:
```
DATABASE_URL=postgresql+psycopg://USER:PASSWORD@HOST:PORT/DB_NAME
```

Generate a Fernet key for `GOOGLE_TOKEN_ENCRYPTION_KEY` with:

```bash
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

Keep the encryption key stable: changing it makes previously stored Google refresh tokens unreadable. Do not commit `.env` or Google client-secret files.

To enable Google Calendar features, configure an OAuth client in Google Cloud, enable the Google Calendar API, and add the exact `GOOGLE_REDIRECT_URI` as an authorized redirect URI. Point `GOOGLE_CLIENT_SECRETS_FILE` to the downloaded client JSON file.

## Run locally

```bash
python -m flask --debug run
```

## Project structure

```text
app.py                  Flask routes and Google Calendar integration
tables.py               SQLAlchemy models
db-restart.py           Create and reset database tables
static/                 JavaScript, stylesheet and favicon
templates/              Jinja html templates
requirements.txt        required packages to run program
REVIEW.md               peer-reviews for code toward the end of development 
README.md               this file
```
