# Standard library: dates, grouping, decorators, configuration and identifiers
from collections import defaultdict  # Group activities and promos for export.
from datetime import date, datetime, timedelta  # Parse and calculate calendar dates.
from functools import wraps  # Preserve route metadata in the login decorator.
import json  # Read the Google OAuth client configuration.
import os  # Read application configuration from environment variables.
import secrets  # Generate and compare form security tokens.
import uuid  # Generate IDs for exported Google Calendar events.

# Web application, sessions, database queries and passwords
from flask import Flask, flash, jsonify, redirect, render_template, request, session, url_for  # Handle routes, requests, responses and sessions.
from flask_session import Session  # Store Flask session data server-side.
from sqlalchemy import and_  # Combine database query conditions.
from sqlalchemy.exc import IntegrityError  # Handle database integrity constraints.
from werkzeug.security import check_password_hash, generate_password_hash  # Verify and hash passwords.

# Google Calendar, OAuth, token encryption and environment configuration
from cryptography.fernet import Fernet  # Encrypt and decrypt Google refresh tokens.
from dotenv import load_dotenv  # Load environment variables from a .env file.
from google.oauth2.credentials import Credentials  # Build credentials from a refresh token.
from google_auth_oauthlib.flow import Flow  # Manage the Google OAuth authorization flow.
from googleapiclient.discovery import build  # Construct the Google Calendar API client.
from googleapiclient.errors import HttpError  # Handle Google Calendar API errors.

# Application database and models
from tables import Activity, Calendar, Organiser, Promo, Schedule, Shortcut, Type, User, db  # Access the database and application models.

#################################################################################
# Global variables
#################################################################################

load_dotenv() # Load configuration before reading the required environment variables.

GOOGLE_TOKEN_ENCRYPTION_KEY = os.environ["GOOGLE_TOKEN_ENCRYPTION_KEY"]
GOOGLE_CLIENT_SECRETS_FILE = os.environ["GOOGLE_CLIENT_SECRETS_FILE"]
GOOGLE_REDIRECT_URI = os.environ["GOOGLE_REDIRECT_URI"]

GOOGLE_SCOPES = [
    "https://www.googleapis.com/auth/calendar.calendarlist.readonly",
    "https://www.googleapis.com/auth/calendar.events",
]

SHORTCUT_ACTIONS = [
    {
        "feature": "toggle_promo_mode",
        "label": "Promo-modus aan/uit",
        "default_key": "x",
    },
    {
        "feature": "generate_promos",
        "label": "Promomomenten genereren",
        "default_key": "g",
    },
]

SHORTCUT_DEFAULTS = {
    action["feature"]: action["default_key"]
    for action in SHORTCUT_ACTIONS
}

colors: list[str] = ["#FAC2C1", "#FBD3B4", "#F9E79F", "#BEECCE", "#B5E2F2", "#C7CFFF", "#E6CDF0"]

weekdays: list[str] = ["mon","tue","wed","thu","fri","sat","sun"]

#################################################################################
# Flask Setup
#################################################################################

app = Flask(__name__)

app.config["SQLALCHEMY_DATABASE_URI"] = os.environ["DATABASE_URL"]
app.config["SESSION_PERMANENT"] = True
app.config["SESSION_TYPE"] = "filesystem"
app.config["SECRET_KEY"] = os.environ["FLASK_SECRET_KEY"]
app.config["GOOGLE_TOKEN_ENCRYPTION_KEY"] = GOOGLE_TOKEN_ENCRYPTION_KEY

#Database setup
db.init_app(app)
with app.app_context():
    db.create_all()

Session(app)

#################################################################################
# Functions
#################################################################################

def login_required(f):
    """Decorate routes to require login:
    https://flask.palletsprojects.com/en/1.1.x/patterns/viewdecorators/"""

    @wraps(f)
    def decorated_function(*args, **kwargs):
        """Redirect unauthenticated users before calling the wrapped route."""

        if session.get("user_id") is None:
            return redirect("/login")
        return f(*args, **kwargs)
    return decorated_function

def token_cipher():
    """Create a cipher for stored Google refresh tokens."""

    key = GOOGLE_TOKEN_ENCRYPTION_KEY.encode("ascii")
    return Fernet(key)

def encrypt_google_token(token):
    """Encrypt a Google refresh token for database storage."""

    return token_cipher().encrypt(token.encode("utf-8")).decode("ascii")

def decrypt_google_token(encrypted_token):
    """Decrypt a stored Google refresh token."""

    return token_cipher().decrypt(
        encrypted_token.encode("ascii")
    ).decode("utf-8")

def google_calendar_service(user):
    """Create an authenticated Google Calendar service for the user."""

    # Read the OAuth client details used to refresh the user's credentials.
    with open(GOOGLE_CLIENT_SECRETS_FILE, encoding="utf-8") as file:
        client = json.load(file)["web"]

    # Reconstruct credentials from the encrypted refresh token.
    credentials = Credentials(
        token=None,
        refresh_token=decrypt_google_token(user.google_refresh_token_enc),
        token_uri=client["token_uri"],
        client_id=client["client_id"],
        client_secret=client["client_secret"],
        scopes=GOOGLE_SCOPES,
    )

    return build(
        "calendar",
        "v3",
        credentials=credentials,
        cache_discovery=False,
    )

def writable_google_calendars(service):
    """Return all Google calendars the user can write to."""

    calendars = []
    page_token = None

    # Follow each page of the CalendarList response until no pages remain.
    while True:
        result = service.calendarList().list(
            minAccessRole="writer",
            maxResults=250,
            pageToken=page_token,
            fields="nextPageToken,items(id,summary,summaryOverride,primary,accessRole)",
        ).execute()

        calendars.extend(result.get("items", []))
        page_token = result.get("nextPageToken")
        if not page_token:
            return calendars

def calc_scheduled_promodate(activity_date: str, scheduled: Schedule, promotype: Type):
    """Calculate the scheduled promo date on an allowed weekday."""

    # calculate date with python dates (TODO: CHECK AND SKIP VACATION DAYS)
    promo_date = date.fromisoformat(activity_date) - timedelta(days=scheduled.days_ahead)

    # save allowed day booleans for checking
    allowed_weekdays = [
        promotype.mon,
        promotype.tue,
        promotype.wed,
        promotype.thu,
        promotype.fri,
        promotype.sat,
        promotype.sun]

    # guard for no allowed weekdays
    if not True in allowed_weekdays:
        return None

    # Move backwards until the promo falls on an allowed day.
    while allowed_weekdays[promo_date.weekday()] == False:
        promo_date -= timedelta(days=1)

    return promo_date.isoformat()

def toast(message: str) -> None:
    """Queue a non-blocking message for the next rendered page."""
    messages = session.get("_toast_messages", [])
    messages.append(str(message))

    # Reassign so Flask-Session detects that the session changed.
    session["_toast_messages"] = messages

@app.context_processor
def inject_toast_messages():
    """Pass queued messages to the template once, then clear them."""
    return {"toast_messages": session.pop("_toast_messages", [])}

#################################################################################
# API routes
#################################################################################

@app.get("/api/events")
def events_api():
    """Return activities from the active calendar for FullCalendar."""

    # An missing active calendar or missing user has no events to display.
    user_id = session.get("user_id")
    active_calendar_id = session.get("active_calendar_id")

    if user_id is None or active_calendar_id is None:
        return jsonify([])

    # Load only activities belonging to this user and active calendar.
    activities = Activity.query.filter_by(
        user_id=user_id,
        calendar=active_calendar_id,
    ).all()

    # Fetch organiser names once, rather than querying once per activity.
    organiser_names = dict(
        db.session.query(Organiser.id, Organiser.name)
        .filter(Organiser.user_id == user_id)
        .all()
    )

    # Convert activities into FullCalendar events while retaining their raw titles in extendedProps.
    events = []
    for activity in activities:
        events.append({
            "id": str(activity.id),
            "title": f"{activity.title} // {organiser_names.get(activity.organiser)}",
            "start": activity.startdate,
            "end": activity.enddate,
            "allDay": True,
            "extendedProps": {
                "eventType": "activity",
                "organiser": activity.organiser,
                "activityTitle": activity.title,
            },
        })

    return jsonify(events)

@app.post("/api/events")
def create_activity():
    """Creates a new activity in the database from the provided JSON data."""

    # Check that a calendar and user are present in the session.
    if "active_calendar_id" not in session:
        return jsonify({"error": "Geen kalender geselecteerd"}), 401

    if "user_id" not in session:
        return jsonify({"error": "Ongeautoriseerde gebruiken"}), 401

    # Load the user and submitted JSON before constructing the activity.
    user = User.query.get(session["user_id"])
    if not user:
        return jsonify({"error": "Gebruiker niet gevonden"}), 404

    data = request.json
    if not data:
        return jsonify({"error": "Invalid JSON data"}), 400

    startdate_str = data.get("startdate")
    enddate_str = data.get("enddate")

    # If no enddate is provided, default to startdate + 1 day
    if not enddate_str:
        start_dt = datetime.strptime(startdate_str, "%Y-%m-%d")
        enddate_str = (start_dt + timedelta(days=1)).strftime("%Y-%m-%d")

    # Save the new activity in the active calendar.
    new_activity = Activity(
        user_id=user.id,
        title=data.get("title"),
        organiser=data.get("organiser"),
        calendar=session["active_calendar_id"],
        startdate=startdate_str,
        enddate=enddate_str
    )
    db.session.add(new_activity)
    db.session.commit()

    # Return the created activity in FullCalendar's event format.
    return jsonify({
        "id": str(new_activity.id),
        "title": new_activity.title,
        "start": new_activity.startdate,
        "end": new_activity.enddate,
        "allDay": True,
        "extendedProps": {
            "eventType": "activity",
            "organiser": new_activity.organiser
        }
    }), 201

@app.put("/api/events/<int:activity_id>")
def update_activity(activity_id):
    """Updates an existing activity's details (title, organiser, or dates)."""

    # Require an active calendar and a logged-in user.
    if "active_calendar_id" not in session:
        return jsonify({"error": "Geen kalender geselecteerd"}), 401

    if "user_id" not in session:
        return jsonify({"error": "Ongeautoriseerde gebruiker"}), 401

    # Find the activity and verify its owner before changing it.
    activity = Activity.query.get(int(activity_id))
    if not activity:
        return jsonify({"error": "Activiteit niet gevonden"}), 404

    if activity.user_id != session["user_id"]:
        return jsonify({"error": "Ongeautoriseerde gebruiker"}), 403

    # Apply only fields present in the submitted JSON.
    data = request.json
    if "title" in data:
        activity.title = data["title"]
    if "organiser" in data:
        activity.organiser = data["organiser"]
    if "startdate" in data:
        activity.startdate = data["startdate"]
    if "enddate" in data:
        if data["enddate"]:
            activity.enddate = data["enddate"]
        else:
            # Fallback to startdate + 1 day if enddate is somehow null/empty
            start_dt = datetime.strptime(activity.startdate, "%Y-%m-%d")
            activity.enddate = (start_dt + timedelta(days=1)).strftime("%Y-%m-%d")

    # Save and return the updated event.
    db.session.commit()
    return jsonify({
        "id": str(activity.id),
        "title": activity.title,
        "start": activity.startdate,
        "end": activity.enddate,
        "allDay": True,
        "extendedProps": {
            "eventType": "activity",
            "organiser": activity.organiser
        }
    })

@app.delete("/api/events/<int:activity_id>")
def delete_activity(activity_id):
    """Deletes an activity from the database after verifying user permissions."""

    # Require an active calendar and a logged-in user.
    if "active_calendar_id" not in session:
        return jsonify({"error": "Geen kalender geselecteerd"}), 401

    if "user_id" not in session:
        return jsonify({"error": "Ongeautoriseerde gebruiker"}), 401

    # Find the activity in the user's active calendar.
    activity = Activity.query.filter_by(id=activity_id,user_id=session["user_id"],calendar=session["active_calendar_id"]).first()

    if not activity:
        return jsonify({"error": "Activiteit niet gevonden"}), 404

    # Prevent deletion while the activity has linked promos.
    if Promo.query.filter_by(activity=activity.id).first():
        return jsonify({
            "error": "Activiteit heeft promomomenten en kan dus niet verwijderd worden."
        }), 409

    db.session.delete(activity)
    db.session.commit()
    return jsonify({"status": "ok"})

@app.get("/api/promo-options")
def promo_options_api():
    """Returns activities and promo types for the promo popup."""

    # Require both a user and an active calendar for the popup options.
    user_id = session.get("user_id")
    active_calendar_id = session.get("active_calendar_id")

    if user_id is None:
        return jsonify({"error": "Unauthorized"}), 401

    if active_calendar_id is None:
        return jsonify({"error": "Geen kalender geselecteerd"}), 401

    # Retrieve the user's activities and promo types in display order.
    activities = (
        Activity.query.filter_by(user_id=user_id,calendar=active_calendar_id)
        .order_by(Activity.startdate, Activity.id)
        .all()
    )

    promo_types = (
        Type.query.filter_by(user_id=user_id)
        .order_by(Type.title, Type.id)
        .all()
    )

    # Return only the fields needed by the popup.
    return jsonify({
        "activities": [
            {
                "id": activity.id,
                "title": activity.title,
                "startdate": activity.startdate
            }
            for activity in activities
        ],
        "types": [
            {
                "id": promo_type.id,
                "title": promo_type.title,
                "shortcode": promo_type.shortcode,
                "color": promo_type.color
            }
            for promo_type in promo_types
        ]
    })

@app.route("/api/remove_promotype", methods=["POST"])
def remove_promotype():
    """Removes given promotype from database."""

    #check and store data submission
    if not (promotype_id := request.form.get("promotype_id")):
        flash("Error: Geen promotype ontvangen")

    del_promotype = Type.query.filter_by(id=int(promotype_id)).first()

    # Roll back if a database constraint prevents deleting the promo type.
    try:
        db.session.delete(del_promotype)
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        flash("Promotype heeft promomomenten of staat in je schema dus kan niet verwijderd worden.")

    return redirect(url_for("promotypes"))

@app.get("/api/promos")
def promos_api():
    """Returns the user's promos as FullCalendar events."""

    # Require a user and active calendar before loading promo events.
    user_id = session.get("user_id")
    active_calendar_id = session.get("active_calendar_id")

    if user_id is None:
        return jsonify({"error": "Unauthorized"}), 401

    if active_calendar_id is None:
        return jsonify({"error": "Geen kalender geselecteerd"}), 401

    # Join each promo to the activity, type and organiser used in its display.
    rows = (
        db.session.query(Promo, Activity, Type, Organiser)
        .join(Activity, Promo.activity == Activity.id)
        .join(Type, Promo.type == Type.id)
        .join(Organiser, Activity.organiser == Organiser.id)
        .filter(
            Promo.user_id == user_id,
            Activity.user_id == user_id,
            Activity.calendar == active_calendar_id,
            Type.user_id == user_id
        )
        .all()
    )

    # Build one single-day FullCalendar event for each promo.
    events = []
    for promo, activity, promo_type, organiser in rows:
        # FullCalendar's end date is exclusive.
        start = datetime.strptime(promo.date, "%Y-%m-%d")
        end = start + timedelta(days=1)

        events.append({
            "id": f"promo-{promo.id}",
            "title": f"{promo_type.shortcode} - {activity.title} // {organiser.name}",
            "start": promo.date,
            "end": end.strftime("%Y-%m-%d"),
            "allDay": True,
            "color": promo_type.color,
            "contrastColor": "rgba(0, 0, 0, 0.7)",

            "startEditable": True,      # Allow dragging to another date.
            "durationEditable": False,  # Keep promos exactly one day long.

            "extendedProps": {
                "eventType": "promo",
                "promoId": promo.id,
                "activityId": activity.id,
                "typeId": promo_type.id
            }
        })

    return jsonify(events)

@app.post("/api/promos")
def create_promo():
    """Creates a promo linked to one of the user's activities and promo types."""

    # Check the session and ensure the request contains a JSON object.
    user_id = session.get("user_id")
    active_calendar_id = session.get("active_calendar_id")

    if user_id is None:
        return jsonify({"error": "Unauthorized"}), 401

    if active_calendar_id is None:
        return jsonify({"error": "Geen kalender geselecteerd"}), 401

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "Invalid JSON data"}), 400

    # Check and convert the submitted values.
    try:
        activity_id = int(data.get("activity"))
        type_id = int(data.get("type"))
        promo_date = datetime.strptime(data.get("date"), "%Y-%m-%d").date()
    except (TypeError, ValueError):
        return jsonify({"error": "Invalid activity, type or date"}), 400

    # Make sure both referenced records belong to the current user.
    activity = Activity.query.filter_by(id=activity_id, user_id=user_id, calendar=active_calendar_id).first()
    promo_type = Type.query.filter_by(id=type_id, user_id=user_id).first()

    if not activity or not promo_type:
        return jsonify({"error": "Activity or promo type not found"}), 404

    # Construct the promo using the validated records and date.
    new_promo = Promo(
        user_id=user_id,
        activity=activity.id,
        type=promo_type.id,
        date=promo_date.isoformat()
    )

    # Roll back and report an error if saving fails.
    try:
        db.session.add(new_promo)
        db.session.commit()
    except Exception:
        db.session.rollback()
        app.logger.exception("Could not save promo")
        return jsonify({"error": "Could not save promo"}), 500

    # Return the saved record to the client.
    return jsonify({
        "id": new_promo.id,
        "activity": new_promo.activity,
        "type": new_promo.type,
        "date": new_promo.date
    }), 201

@app.put("/api/promos/<int:promo_id>")
def update_promo(promo_id):
    """Updates a promo's date, activity, or promo type."""

    # Require a user, active calendar and JSON object.
    user_id = session.get("user_id")
    active_calendar_id = session.get("active_calendar_id")

    if user_id is None:
        return jsonify({"error": "Unauthorized"}), 401

    if active_calendar_id is None:
        return jsonify({"error": "Geen kalender geselecteerd"}), 401

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "Invalid JSON data"}), 400

    # Load the promo belonging to the user.
    promo = Promo.query.filter_by(id=promo_id, user_id=user_id).first()
    if not promo:
        return jsonify({"error": "Promo not found"}), 404

    # Validate and convert the submitted date and record IDs.
    try:
        promo_date = datetime.strptime(data.get("date"), "%Y-%m-%d").date()
        activity_id = int(data.get("activity"))
        type_id = int(data.get("type"))
    except (TypeError, ValueError):
        return jsonify({"error": "Invalid date, activity or promo type"}), 400

    # Verify that the selected activity and type belong to the user.
    activity = Activity.query.filter_by(
        id=activity_id, user_id=user_id, calendar=active_calendar_id
    ).first()
    promo_type = Type.query.filter_by(
        id=type_id, user_id=user_id
    ).first()

    if not activity or not promo_type:
        return jsonify({"error": "Activity or promo type not found"}), 404

    promo.date = promo_date.isoformat()
    promo.activity = activity.id
    promo.type = promo_type.id

    # Save the changes or roll them back if the commit fails.
    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        app.logger.exception("Could not update promo")
        return jsonify({"error": "Could not update promo"}), 500

    return jsonify({"status": "ok"})

@app.delete("/api/promos/<int:promo_id>")
def delete_promo(promo_id):
    """Deletes a promo owned by the current user."""

    # Find the requested promo for the logged-in user.
    user_id = session.get("user_id")
    if user_id is None:
        return jsonify({"error": "Unauthorized"}), 401

    promo = Promo.query.filter_by(id=promo_id, user_id=user_id).first()
    if not promo:
        return jsonify({"error": "Promo not found"}), 404

    # Delete the promo or roll back a failed transaction.
    try:
        db.session.delete(promo)
        db.session.commit()
    except Exception:
        db.session.rollback()
        app.logger.exception("Could not delete promo")
        return jsonify({"error": "Could not delete promo"}), 500

    return jsonify({"status": "ok"})

@app.post("/api/generate_promos")
def generate_promos():
    """Generate scheduled promos for the selected activities."""

    # Read the current context and selected activity IDs.
    user_id = session.get("user_id")
    active_calendar_id = session.get("active_calendar_id")

    out_of_bounds: bool = False

    raw_event_ids = request.form.getlist("event_ids")

    # Form values are strings, so convert IDs before querying integer columns.
    try:
        event_ids = [int(event_id) for event_id in raw_event_ids]
    except ValueError:
        flash("Ongeldige activiteit geselecteerd.")
        return redirect(url_for("index"))

    # Require a logged-in user and active calendar.
    if user_id is None:
        return jsonify({"error": "Unauthorized"}), 401

    if active_calendar_id is None:
        return jsonify({"error": "Geen kalender geselecteerd"}), 401

    # query active calendar to save startdate
    calendar_startdate = Calendar.query.filter_by(id=active_calendar_id).first().startdate

    # query selected activities from database
    activities = Activity.query.filter(and_(
        Activity.id.in_(event_ids),
        Activity.calendar == active_calendar_id
    )).all()

    # Validate that event IDs belong to this user
    for activity in activities:
        if activity.user_id != user_id:
            flash("Verificatie misgegaan: activiteit heeft onjuiste user id")
            return redirect(url_for("index"))

    # query schedule promos from user
    schedule = (db.session.query(Schedule, Type)
    .join(Type, Schedule.type == Type.id)
    .filter_by(user_id=user_id)
    .all())

    # if no promo in schedule, flash and return
    if not schedule:
        flash("Er staat geen promo in je schema.")
        return redirect(url_for("index"))

    # iterate over all activities for which to generate promo
    for activity in activities:

        # iterate over each promo to generate for current activity
        for scheduled, promotype in schedule:

            promo_date = calc_scheduled_promodate(activity.startdate, scheduled, promotype)

            #check if promo is before start of calender
            if promo_date < calendar_startdate:
                out_of_bounds = True

            else:
                #if no weekday is allowed, don't commit database entries, return.
                if promo_date is None:
                    flash("Error: No weekdays allowed, promo can not be planned.")
                    return redirect(url_for("index"))

                # add to database
                new_promo = Promo(
                    user_id=user_id,
                    activity=activity.id,
                    type=promotype.id,
                    date=promo_date)

                db.session.add(new_promo)

    # if one or more promos were calculated out of calendar bounds, notify user.
    if out_of_bounds:
        toast("Sommige promo viel voor het begin van de kalender en is niet opgeslagen.")
    else:
        toast("Succesvol gegenereerd.")

    if session["promo_mode"] == False:
        toast("Let op: Promo-modus staat uit!")

    # Commit to databse after full process, no changes in case of error halfway.
    db.session.commit()
    return redirect(url_for("index"))

@app.post("/api/preferences/promo-mode")
def save_promo_mode():
    """ synchronizes toggle state of promomode to python from javascript """

    if session.get("user_id") is None:
        return jsonify({"error": "Unauthorized"}), 401

    data = request.get_json(silent=True) or {}
    enabled = data.get("enabled")

    if not isinstance(enabled, bool):
        return jsonify({"error": "Invalid value"}), 400

    session["promo_mode"] = enabled
    return jsonify({"ok": True})

@app.get("/api/organiser")
def organiser_api():
    """Retrieves all available organiser from the database for the dropdown menu."""

    # Return only the current user's organisers for the dropdown.
    if "user_id" not in session:
        return jsonify([])

    organiser = Organiser.query.filter_by(user_id=session["user_id"]).all()
    return jsonify([{"id": str(o.id), "name": o.name} for o in organiser])

@app.route("/api/remove_organiser", methods=["POST"])
def remove_organiser():
    """Removes given organiser from database."""

    #check and store data submission
    if not (organiser_id := request.form.get("organiser_id")):
        flash("Error: Geen organisator ontvangen")

    del_organiser = Organiser.query.filter_by(id=int(organiser_id)).first()

    # Roll back when linked activities prevent deleting the organiser.
    try:
        db.session.delete(del_organiser)
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        flash("Organisator heeft activiteiten dus kan niet verwijderd worden.")

    return redirect(url_for("organisers"))

@app.route("/api/remove_scheduled", methods=["POST"])
def remove_scheduled():
    """Removes given schedule-promoment from database."""

    #check and store data submission
    if not (scheduled_id := request.form.get("scheduled_id")):
        flash("Error: Geen gepland promomoment ontvangen")

    # Find and delete the requested scheduled promo.
    del_scheduled = Schedule.query.filter_by(id=int(scheduled_id)).first()

    db.session.delete(del_scheduled)
    db.session.commit()

    return redirect(url_for("schedule"))

@app.route("/api/remove_calendar", methods=["POST"])
def remove_calendar():
    """Removes given calendar from database."""

    #check and store data submission
    if not (calendar_id := request.form.get("calendar_id")):
        flash("Error: Geen gepland promomoment ontvangen")

    del_calendar = Calendar.query.filter_by(id=int(calendar_id)).first()

    # Report an integrity error if activities still reference the calendar.
    try:
        db.session.delete(del_calendar)
        db.session.commit()
    except IntegrityError:
        flash("Kalendar bevat activiteiten en kan dus niet verwijderd worden.")
        return redirect(url_for("calendars"))

    # Clear the active selection if it was the calendar just removed.
    if del_calendar.id == session.get("active_calendar_id"):
        session.pop("active_calendar_id", None)

    return redirect(url_for("calendars"))

@app.post("/api/kalenders/<int:calendar_id>/active")
@login_required
def set_active_calendar(calendar_id):
    """Set a calendar owned by the user as the active calendar."""

    # check that calendar is owned by user
    calendar = Calendar.query.filter_by(
        id=int(calendar_id),
        user_id=session["user_id"]
    ).first_or_404()

    session["active_calendar_id"] = calendar.id
    return redirect(url_for("calendars"))

@app.get("/google/koppel")
@login_required
def google_connect():
    """Start Google authorization for the logged-in user."""

    # Configure the OAuth flow and callback URI.
    flow = Flow.from_client_secrets_file(
        GOOGLE_CLIENT_SECRETS_FILE,
        scopes=GOOGLE_SCOPES,
    )
    flow.redirect_uri = GOOGLE_REDIRECT_URI

    # Request offline access and generate the authorization URL.
    authorization_url, state = flow.authorization_url(
        access_type="offline",
        include_granted_scopes="true",
        prompt="consent",
        autogenerate_code_verifier=True
    )

    # Remember the verifier, state and initiating user for the callback.
    session["google_oauth_code_verifier"] = flow.code_verifier

    session["google_oauth_state"] = state
    session["google_oauth_user_id"] = session["user_id"]
    return redirect(authorization_url)

@app.get("/google/callback")
@login_required
def google_callback():
    """Complete Google authorization and save the refresh token."""

    # Retrieve and remove the saved authorization transaction.
    expected_state = session.pop("google_oauth_state", None)
    initiating_user_id = session.pop("google_oauth_user_id", None)
    code_verifier = session.pop("google_oauth_code_verifier", None)

    # Validate the OAuth transaction and the user who started it.
    if (
        not expected_state
        or not code_verifier
        or request.args.get("state") != expected_state
        or initiating_user_id != session.get("user_id")
    ):
        return "Invalid OAuth transaction. Please try connecting again.", 400

    # Validate the OAuth transaction and the user who started it.
    if request.args.get("error"):
        flash("Google account koppeling geannuleerd.")
        return redirect(url_for("calendars"))

    code = request.args.get("code")
    if not code:
        return "Google did not return an authorization code.", 400

    # Recreate the flow using the verifier from the original request.
    flow = Flow.from_client_secrets_file(
        GOOGLE_CLIENT_SECRETS_FILE,
        scopes=GOOGLE_SCOPES,
        state=expected_state,
        code_verifier=code_verifier,
        autogenerate_code_verifier=False,
    )
    flow.redirect_uri = GOOGLE_REDIRECT_URI

    # Exchange the authorization code for Google credentials.
    try:
        flow.fetch_token(code=code)
    except Exception:
        app.logger.exception("Google OAuth token uitwisseling gefaald")
        flash("Kon niet verbinden met Google. Probeer nogmaals.")
        return redirect(url_for("calendars"))

    # Load the initiating user before saving their credentials.
    user = db.session.get(User, initiating_user_id)
    if user is None:
        return "User not found.", 404

    credentials = flow.credentials

    # Keep an existing token if Google doesn't return a new one.
    if credentials.refresh_token:
        user.google_refresh_token_enc = encrypt_google_token(
            credentials.refresh_token
        )
    elif not user.google_refresh_token_enc:
        flash("Google gaf geen token. Probeer nogmaals.")
        return redirect(url_for("calendars"))

    # Save the token, rolling back if the database commit fails.
    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        app.logger.exception("Kon Google token niet opslaan.")
        flash("Kon google koppeling niet opslaan.")
        return redirect(url_for("calendars"))

    toast("Google account succesvol gekoppeld.")
    return redirect(url_for("google_calendar_selection"))

@app.post("/google/export")
@login_required
def google_calendar_export():
    """Create or update active-calendar activities in Google Calendar."""

    # Validate the form token.
    submitted_token = request.form.get("csrf_token", "")
    expected_token = session.get("google_export_csrf", "")

    if not expected_token or not secrets.compare_digest(
        submitted_token.encode("utf-8"),
        expected_token.encode("utf-8"),
    ):
        flash("Ongeldig formulier. Vernieuw de pagina en probeer opnieuw.")
        return redirect(url_for("index"))

    # Require an active calendar before attempting an export.
    user_id = session["user_id"]
    active_calendar_id = session.get("active_calendar_id")

    if not active_calendar_id:
        flash("Er is geen actieve kalender geselecteerd.")
        return redirect(url_for("index"))

    # Verify that the active calendar belongs to this user.
    active_calendar = Calendar.query.filter_by(
        id=active_calendar_id,
        user_id=user_id,
    ).first()

    if not active_calendar:
        flash("De actieve kalender is niet gevonden.")
        return redirect(url_for("index"))

    # Check that the user has connected Google and selected a destination.
    user = db.session.get(User, user_id)
    if user is None:
        return "Gebruiker niet gevonden.", 404

    if not user.google_refresh_token_enc:
        flash("Koppel eerst je Google-account.")
        return redirect(url_for("index"))

    if not user.google_calendar_id:
        flash("Selecteer eerst een Google-kalender voor de export.")
        return redirect(url_for("index"))

    # Load the active calendar's activities in date order.
    activities = (
        Activity.query
        .filter_by(user_id=user_id, calendar=active_calendar_id)
        .order_by(Activity.startdate, Activity.id)
        .all()
    )

    if not activities:
        flash("De actieve kalender bevat geen activiteiten om te exporteren.")
        return redirect(url_for("index"))

    # Track events created and updated in Google Calendar
    created = 0
    updated = 0

    # Stop the export and report partial progress if any operation fails.
    try:
        service = google_calendar_service(user)

        # Check that the selected destination is still writable.
        writable_ids = {
            calendar["id"]
            for calendar in writable_google_calendars(service)
            if calendar.get("id")
        }
        if user.google_calendar_id not in writable_ids:
            flash("De geselecteerde Google-kalender is niet beschikbaar om naar te schrijven.")
            return redirect(url_for("index"))

        events = service.events()

        # Fetch organiser names once for the event summaries.
        organiser_names = dict(
            db.session.query(Organiser.id, Organiser.name)
            .filter(Organiser.user_id == user_id)
            .all()
        )

        # Prepare and export each activity as an all-day event.
        for activity in activities:
            start = date.fromisoformat(activity.startdate)
            end = (
                date.fromisoformat(activity.enddate)
                if activity.enddate
                else start + timedelta(days=1)
            )

            if end <= start:
                raise ValueError(f"Ongeldige datums voor activiteit {activity.id}")

            event_data = {
                "summary": f"{activity.title} // {organiser_names.get(activity.organiser)}",
                "start": {"date": start.isoformat()},
                "end": {"date": end.isoformat()},
            }

            # Reserve an ID before making the Google request.
            if not activity.google_id:
                activity.google_id = uuid.uuid4().hex
                db.session.commit()

            event_id = activity.google_id

            # Try updating first so previously exported events retain their IDs.
            try:
                # Update an event previously exported by this app.
                events.patch(
                    calendarId=user.google_calendar_id,
                    eventId=event_id,
                    body=event_data,
                ).execute()
                updated += 1

            except HttpError as error:
                if error.resp.status != 404:
                    raise

                # No event found with this ID: create it using the reserved ID.
                try:
                    events.insert(
                        calendarId=user.google_calendar_id,
                        body={"id": event_id, **event_data},
                    ).execute()
                    created += 1

                except HttpError as insert_error:
                    if insert_error.resp.status != 409:
                        raise

                    # Another request may have created it meanwhile.
                    events.patch(
                        calendarId=user.google_calendar_id,
                        eventId=event_id,
                        body=event_data,
                    ).execute()
                    updated += 1

    except Exception:
        db.session.rollback()
        app.logger.exception("Google Calendar export gefaald")
        flash(
            f"Export gestopt. {created} aangemaakt en {updated} bijgewerkt. "
            "Controleer de serverlog voor de fout."
        )
        return redirect(url_for("index"))

    toast(f"Export successvol: {created} aangemaakt, {updated} bijgewerkt.")
    return redirect(url_for("index"))

@app.get("/api/keyboard-shortcuts")
def get_keyboard_shortcuts():
    user_id = session.get("user_id")
    if user_id is None:
        return jsonify({"error": "Unauthorized"}), 401

    user = db.session.get(User, user_id)
    if user is None:
        return jsonify({"error": "User not found"}), 404

    overrides = {
        row.feature: row.key
        for row in Shortcut.query.filter_by(user_id=user_id).all()
    }

    return jsonify({
        "enabled": user.keyboard_shortcuts_enabled,
        "actions": SHORTCUT_ACTIONS,
        "overrides": overrides,
    })

@app.put("/api/keyboard-shortcuts")
def save_keyboard_shortcuts():
    user_id = session.get("user_id")
    if user_id is None:
        return jsonify({"error": "Unauthorized"}), 401

    user = db.session.get(User, user_id)
    if user is None:
        return jsonify({"error": "User not found"}), 404

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "Expected JSON data"}), 400

    enabled = data.get("enabled")
    submitted_overrides = data.get("overrides")
    if not isinstance(enabled, bool) or not isinstance(submitted_overrides, dict):
        return jsonify({"error": "Invalid settings"}), 400

    unknown_features = set(submitted_overrides) - set(SHORTCUT_DEFAULTS)
    if unknown_features:
        return jsonify({"error": "Unknown shortcut action"}), 400

    # Normalize keys; a null value explicitly disables that action.
    normalized = {}
    for feature, value in submitted_overrides.items():
        if value is None:
            normalized[feature] = None
            continue

        if not isinstance(value, str):
            return jsonify({"error": "Shortcut must be one letter or digit"}), 400

        key = value.strip().lower()
        if len(key) != 1 or not key.isalnum():
            return jsonify({"error": "Shortcut must be one letter or digit"}), 400

        # Store only actual overrides. Matching the default removes the row.
        if key != SHORTCUT_DEFAULTS[feature]:
            normalized[feature] = key

    # Validate the effective bindings, including unchanged defaults.
    used_keys = {}
    for feature, default_key in SHORTCUT_DEFAULTS.items():
        key = normalized[feature] if feature in normalized else default_key
        if key is None:
            continue
        if key in used_keys:
            return jsonify({"error": "Each key can be assigned to only one action"}), 409
        used_keys[key] = feature

    try:
        user.keyboard_shortcuts_enabled = enabled
        Shortcut.query.filter_by(user_id=user_id).delete(synchronize_session=False)
        db.session.add_all([
            Shortcut(user_id=user_id, feature=feature, key=key)
            for feature, key in normalized.items()
        ])
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify({"error": "Shortcut conflicts with another binding"}), 409

    return jsonify({
        "ok": True,
        "enabled": user.keyboard_shortcuts_enabled,
        "overrides": normalized,
    })

#################################################################################
# Page routes
#################################################################################

@app.route("/", methods=["GET", "POST"])
@login_required
def index():
    """Renders the main calendar page."""

    # Create an export form token for this session if one does not exist.
    if "google_export_csrf" not in session:
        session["google_export_csrf"] = secrets.token_urlsafe(32)

    active_calendar_id = session.get("active_calendar_id")

    # render without calender is none is active, displays message instead
    if not active_calendar_id:
        return render_template("calendar.html")

    else:
        # Load the user's active calendar before calculating its display range.
        active_calendar = Calendar.query.filter_by(id=active_calendar_id,user_id=session["user_id"]).first()

        if not active_calendar:
            flash("Geen kalender met ID gevonden van gebruiker.")
            return render_template("calendar.html")

        # Convert the inclusive calendar end to FullCalendar's exclusive end.
        start = date.fromisoformat(active_calendar.startdate)
        end = date.fromisoformat(active_calendar.enddate)

        end_exclusive = end + timedelta(days=1)

        # Count the calendar weeks touched by the selected date range.
        first_week = start - timedelta(days=start.weekday())
        last_week = end - timedelta(days=end.weekday())
        week_count = (last_week - first_week).days // 7 + 1

        return render_template("calendar.html",
            active_calendar_id=active_calendar_id,
            start=start,
            end=end_exclusive,
            week_count=week_count)

@app.route("/login", methods=["GET", "POST"])
def login():
    """Handles user login by verifying credentials and storing the user ID in the session."""

    # Forget any user_id
    session.clear()

    #if user didnt submit form, i.e. just entered the page
    if request.method != "POST":
        return render_template("login.html")

    #if user submitted the form
    else:

        # Ensure username was submitted
        if not request.form.get("username"):
            flash("Error: Geen data ontvangen voor invulveld 'Gebruikersnaam'.")
            return render_template("login.html")

        # Ensure password was submitted
        elif not request.form.get("password"):
            flash("Error: Geen data ontvangen voor invulveld 'Wachtwoord'.")
            return render_template("login.html")

        # Query database for username
        user = User.query.filter_by(username=request.form.get("username")).all()

        # Ensure username exists and password is correct
        if len(user) != 1 or not check_password_hash(user[0].password, request.form.get("password")):
            flash("Gebruikersnaam en/of wachtwoord incorrect.")
            return render_template("login.html")

        # Remember which user has logged in
        session["user_id"] = user[0].id

        # Redirect user to home page
        return redirect("/")

@app.route("/uitloggen")
def logout():
    """Clears the user session and redirects to the login page."""

    # Forget any user_id
    session.clear()

    # Redirect user to login form
    return redirect("/")

@app.route("/registreer", methods=["GET", "POST"])
def registreer():
    """Handles user registration by verifying inputs and saving a new user to the database."""

    # Forget any user_id
    session.clear()

    #if user didnt submit form, i.e. just entered the page
    if request.method != "POST":
        return render_template("register.html")

    #if user submitted the form
    else:

        # Ensure username was submitted
        if not request.form.get("username"):
            flash("Error: Geen data ontvangen voor invulveld 'Gebruikersnaam'.")
            return render_template("register.html")

        # Ensure password was submitted
        elif not request.form.get("password"):
            flash("Error: Geen data ontvangen voor invulveld 'Wachtwoord'.")
            return render_template("register.html")


        # Ensure password confirmation was submitted
        elif not request.form.get("confirmation"):
            flash("Error: Geen data ontvangen voor invulveld 'Herhaal wachtwoord'.")
            return render_template("register.html")

        # Ensure password and confirmation match
        elif request.form.get("password") != request.form.get("confirmation"):
            flash("Wachtwoord herhaling kwam niet overeen met wachtwoord.")
            return render_template("register.html")

        # Query database for username
        if User.query.filter_by(username=request.form.get("username")).first() is not None:
            flash("Gebruikersnaam is al bezet.")
            return render_template("register.html")

        else:
            # save password hash and username into database
            new_user = User(username=request.form.get("username"), password=generate_password_hash(request.form.get("password")))
            db.session.add(new_user)
            db.session.commit()

        # Redirect user to home page
        return redirect("/")

@app.route("/organisatoren", methods=["GET", "POST"])
@login_required
def organisers():
    """Menu page for creating and managing custom organisers of activities and promotion."""

    #if user submitted the form
    if request.method == "POST":

        #check and store data submission
        if not (organiser := request.form.get("organiser")):
            flash("Error: Geen data ontvangen voor invulveld 'Organisator'.")
            return redirect(url_for("organisers"))

        # Save the organiser for the current user.
        new_organiser = Organiser(user_id=session["user_id"], name=organiser)
        db.session.add(new_organiser)
        db.session.commit()

        return redirect(url_for("organisers"))

    #render existing orgs in a list under creation form
    users_orgs = Organiser.query.filter_by(user_id=session["user_id"]).order_by(Organiser.name).all()
    return render_template("organisers.html", org_list=users_orgs)

@app.route("/promotypes", methods=["GET", "POST"])
@login_required
def promotypes():
    """Menu page for creating and managing custom types for promotion moments."""

    #if user submitted the form
    if request.method == "POST":

        #check and store data submission
        if not (title := request.form.get("title")):
            flash("Error: Geen data ontvangen voor invulveld 'Naam'.")
            return redirect(url_for("promotypes"))

        if not (shortcode := request.form.get("shortcode")):
            flash("Error: Geen data ontvangen voor invulveld 'Afkorting'.")
            return redirect(url_for("promotypes"))

        if not (color := request.form.get("color")):
            flash("Error: Geen data ontvangen voor keuze 'Kleur'.")
            return redirect(url_for("promotypes"))

        if not (filetype := request.form.get("filetype")):
            flash("Error: Geen data ontvangen voor invulveld 'Bestandstype'.")
            return redirect(url_for("promotypes"))

        if not (dimensions := request.form.get("dimensions")):
            flash("Error: Geen data ontvangen voor invulveld 'Afmetingen'.")
            return redirect(url_for("promotypes"))

        if not (allowed_days := request.form.getlist("allowed-days")):
            flash("Error: Geen data ontvangen voor checkboxes 'Dagen van de week'.")
            return redirect(url_for("promotypes"))

        # Store an empty optional word limit as NULL.
        word_limit = request.form.get("word_limit")
        if word_limit == '':
            word_limit = None;

        # Create the promo type and its allowed-weekday flags.
        new_promotype = Type(
            user_id=session["user_id"],
            title=title,
            shortcode=shortcode,
            color=color,
            filetype=filetype,
            dimensions=dimensions,
            word_limit=word_limit,

            mon="mon" in allowed_days,
            tue="tue" in allowed_days,
            wed="wed" in allowed_days,
            thu="thu" in allowed_days,
            fri="fri" in allowed_days,
            sat="sat" in allowed_days,
            sun="sun" in allowed_days,
        )
        db.session.add(new_promotype)
        db.session.commit()

        return redirect(url_for("promotypes"))

    #render existing promotypes in a list under creation form
    users_promotypes = Type.query.filter_by(user_id=session["user_id"]).order_by(Type.title).all()

    return render_template("promotypes.html", colors=colors, type_list=users_promotypes)

@app.route("/kalenders", methods=["GET", "POST"])
@login_required
def calendars():
    """Menu page for creating and managing custom kalendars for activities and promotion."""

    #if user submitted the form
    if request.method == "POST":

        #check and store data submission
        if not (name := request.form.get("name")):
            flash("Error: Geen data ontvangen voor invulveld 'Naam'.")
            return redirect(url_for("calendars"))

        #check and store data submission
        if not (startdate := request.form.get("startdate")):
            flash("Error: Geen data ontvangen voor invulveld 'Startdatum'.")
            return redirect(url_for("calendars"))

        #check and store data submission
        if not (enddate := request.form.get("enddate")):
            flash("Error: Geen data ontvangen voor invulveld 'Einddatum'.")
            return redirect(url_for("calendars"))

        if startdate >= enddate:
            flash("Einddatum moet later zijn dan startdatum")
            return redirect(url_for("calendars"))

        # Create and save the calendar using the submitted date range.
        new_calendar = Calendar(
            user_id=session["user_id"],
            name=name,
            startdate=startdate,
            enddate=enddate
        )
        db.session.add(new_calendar)
        db.session.commit()

        return redirect(url_for("calendars"))

    #render existing calendars in a list under creation form
    users_calendars = Calendar.query.filter_by(user_id=session["user_id"]).order_by(Calendar.enddate.desc()).all()

    return render_template("calendar_menu.html", calendar_list=users_calendars, active_calendar_id=session.get("active_calendar_id"))

@app.route("/promoschema", methods=["GET", "POST"])
@login_required
def schedule():
    """Menu page for creating and editing a standard promo-schedule for activities."""

    #if user submitted the form
    if request.method == "POST":

        #check and store data submission
        if not (scheduled_type_id := request.form.get("promotype")):
            flash("Error: Geen data ontvangen voor invulveld 'Promotype'.")
            return redirect(url_for("schedule"))

        if not (days_ahead := request.form.get("days_ahead")):
            flash("Error: Geen data ontvangen voor invulveld 'Minimum dagen vooraf'.")
            return redirect(url_for("schedule"))

        # Save the new schedule entry for the current user.
        new_scheduled_promo = Schedule(
            user_id=session["user_id"],
            type=scheduled_type_id,
            days_ahead=days_ahead
        )
        db.session.add(new_scheduled_promo)
        db.session.commit()

        return redirect(url_for("schedule"))

    #query existing schedule to render in a list under creation form
    users_schedule = db.session.query(Schedule, Type).filter(and_(
        Schedule.type == Type.id,
        Schedule.user_id == session["user_id"]
    )).order_by(Schedule.days_ahead.desc()).all()

    #query existing promotypes for the dropdown menu in the form
    users_promotypes = Type.query.filter_by(user_id=session["user_id"]).all()

    return render_template("schedule.html", schedule=users_schedule, promotypes=users_promotypes)

@app.get("/promo_export")
@login_required
def promo_export():
    """Display this user's activities and promos grouped by organiser."""

    # Require a user and show an empty page when no calendar is active.
    user_id = session.get("user_id")
    if user_id is None:
        return jsonify({"error": "Ongeautoriseerde gebruiker"}), 401

    active_calendar_id = session.get("active_calendar_id")

    if not active_calendar_id:
        return render_template("promo_export.html")

    # Load the user's organisers and activities in display order.
    organisers = (
        Organiser.query
        .filter_by(user_id=user_id)
        .order_by(Organiser.name)
        .all()
    )

    # Only load activities from the active calendar.
    activities = (
        Activity.query
        .filter_by(user_id=user_id, calendar=active_calendar_id)
        .order_by(Activity.startdate, Activity.title)
        .all()
    )

    activity_ids = [activity.id for activity in activities]
    promos_by_activity = defaultdict(list)

    # Load promos separately so activities without promos are still included.
    if activity_ids:
        promo_rows = (
            db.session.query(Promo, Type)
            .join(Type, Type.id == Promo.type)
            .filter(
                Promo.user_id == user_id,
                Promo.activity.in_(activity_ids),
                Type.user_id == user_id,
            )
            .order_by(Promo.date, Promo.id)
            .all()
        )

        # Group each promo's display fields under its activity ID.
        for promo, promo_type in promo_rows:
            #TODO: calculate and display a deadline date instead of displaying post-date
            #deadline = promo.date.fromisoformat() - timedelta(days=2)

            promos_by_activity[promo.activity].append({
                "date": promo.date,
                "title": promo_type.title,
                "filetype": promo_type.filetype,
                "dimensions": promo_type.dimensions,
                "word_limit": promo_type.word_limit
            })

    # Group activities and their promos by organiser for the template.
    activities_by_organiser = defaultdict(list)
    for activity in activities:
        activities_by_organiser[activity.organiser].append({
            "activity": activity,
            "promos": promos_by_activity[activity.id],
        })

    organiser_groups = [
        {
            "organiser": organiser,
            "activities": activities_by_organiser[organiser.id],
        }
        for organiser in organisers
    ]

    return render_template("promo_export.html", organiser_groups=organiser_groups, active_calendar_id=active_calendar_id)

@app.route("/google/kalender_selecteren", methods=["GET", "POST"])
@login_required
def google_calendar_selection():
    """Display and save the user's writable Google Calendar selection."""

    # Require a user with a connected Google account.
    user = db.session.get(User, session["user_id"])
    if user is None:
        return "Gebruiker niet gevonden.", 404

    if not user.google_refresh_token_enc:
        flash("Verbind eerst je Google account.")
        return redirect(url_for("index"))

    # Check the form's CSRF token before processing a POST.
    if request.method == "POST":
        submitted_token = request.form.get("csrf_token", "")
        expected_token = session.get("google_calendar_csrf", "")

        if not expected_token or not secrets.compare_digest(
            submitted_token.encode("utf-8"),
            expected_token.encode("utf-8"),
        ):
            return "Invalid form token. Please try again.", 400

    # Load writable calendars from Google or report the failure.
    try:
        service = google_calendar_service(user)
        google_calendars = writable_google_calendars(service)
    except Exception:
        app.logger.exception("Kon Google Calendars niet laden.")
        flash("Kon Google Calendars niet laden. Check de server log.")
        return redirect(url_for("calendars"))

    # Build the set of IDs that may be selected.
    available_ids = {
        calendar["id"]
        for calendar in google_calendars
        if calendar.get("id")
    }

    if request.method == "POST":
        selected_id = request.form.get("calendar_id", "")

        # Don't trust the submitted ID: check it against Google's list.
        if selected_id not in available_ids:
            flash("Selecteer een Google Calendar waartoe je bewerkingsrechten hebt.")
            return redirect(url_for("google_calendar_selection"))

        # Keep the existing destination if any activity already has an export ID.
        if selected_id != user.google_calendar_id:
            exported_activity = (
                Activity.query
                .filter_by(user_id=user.id)
                .filter(Activity.google_id.isnot(None))
                .first()
            )

            if exported_activity:
                flash("!!! Changing the archive calendar after exporting is not supported yet.")
                return redirect(url_for("google_calendar_selection"))

        user.google_calendar_id = selected_id

        # Save the selection or roll back a failed commit.
        try:
            db.session.commit()
        except Exception:
            db.session.rollback()
            app.logger.exception("Kon de geselecteerde Google Calendar niet opslaan.")
            flash("Kon de geselecteerde Google Calendar niet opslaan.")
            return redirect(url_for("google_calendar_selection"))

        toast("Google Calendar succesvol geselecteerd.")
        return redirect(url_for("google_calendar_selection"))

    # Create a token for the form if the session does not already have one.
    if not session.get("google_calendar_csrf"):
        session["google_calendar_csrf"] = secrets.token_urlsafe(32)

    # Show the saved selection only if it is still available.
    selected_id = (
        user.google_calendar_id
        if user.google_calendar_id in available_ids
        else None
    )

    return render_template(
        "google_calendar_selection.html",
        google_calendars=google_calendars,
        selected_id=selected_id,
        saved_calendar_unavailable=bool(user.google_calendar_id and not selected_id),
        csrf_token=session["google_calendar_csrf"],
    )

@app.get("/sneltoetsen")
@login_required
def keyboard_shortcut_settings():
    user_id = session["user_id"]
    user = db.session.get(User, user_id)
    if user is None:
        session.clear()
        return redirect(url_for("login"))

    overrides = {
        row.feature: row.key
        for row in Shortcut.query.filter_by(user_id=user_id).all()
    }

    return render_template(
        "keyboard_shortcuts.html",
        actions=SHORTCUT_ACTIONS,
        enabled=user.keyboard_shortcuts_enabled,
        overrides=overrides,
    )
