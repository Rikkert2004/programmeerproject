import os
from shlex import join
from sqlite3 import IntegrityError
import requests
from datetime import datetime, timedelta

from flask import *
from flask_session import Session
from sqlalchemy import create_engine, and_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import scoped_session, sessionmaker
from werkzeug.security import check_password_hash, generate_password_hash
from functools import wraps
from tables import *
from datetime import date, timedelta
from collections import defaultdict




app = Flask(__name__)

# Check for environment variable
if not os.getenv("DATABASE_URL"):
    raise RuntimeError("DATABASE_URL is not set")

app.config["SQLALCHEMY_DATABASE_URI"] = os.getenv("DATABASE_URL")
db.init_app(app)

# Configure session to use filesystem
app.config["SESSION_PERMANENT"] = False
app.config["SESSION_TYPE"] = "filesystem"

Session(app)

def login_required(f):
    """
    Decorate routes to require login.

    https://flask.palletsprojects.com/en/1.1.x/patterns/viewdecorators/
    """
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if session.get("user_id") is None:
            return redirect("/login")
        return f(*args, **kwargs)
    return decorated_function

# Global variables

colors: list[str] = ["#FAC2C1", "#FBD3B4", "#F9E79F", "#BEECCE", "#B5E2F2", "#C7CFFF", "#E6CDF0"]

weekdays: list[str] = ["mon","tue","wed","thu","fri","sat","sun"]

# Functions

def calc_scheduled_promodate(activity_date: str, scheduled: Schedule, promotype: Type):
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

    while allowed_weekdays[promo_date.weekday()] == False:
        promo_date -= timedelta(days=1)

    return promo_date.isoformat()

# API routes

@app.get("/api/events")
def events_api():
    """Retrieves all activities for the current user and formats them for FullCalendar."""

    user_id = session.get("user_id")
    active_calendar_id = session.get("active_calendar_id")

    if user_id is None or active_calendar_id is None:
        return jsonify([])

    activities = Activity.query.filter_by(user_id=user_id,calendar=active_calendar_id).all()
    events = []
    for activity in activities:
        events.append({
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
    return jsonify(events)

@app.post("/api/events")
def create_activity():
    """Creates a new activity in the database from the provided JSON data."""

    if "active_calendar_id" not in session:
        return jsonify({"error": "Geen kalender geselecteerd"}), 401

    if "user_id" not in session:
        return jsonify({"error": "Unauthorized"}), 401

    user = User.query.get(session["user_id"])
    if not user:
        return jsonify({"error": "User not found"}), 404

    data = request.json
    if not data:
        return jsonify({"error": "Invalid JSON data"}), 400

    startdate_str = data.get("startdate")
    enddate_str = data.get("enddate")

    # If no enddate is provided, default to startdate + 1 day
    if not enddate_str:
        start_dt = datetime.strptime(startdate_str, "%Y-%m-%d")
        enddate_str = (start_dt + timedelta(days=1)).strftime("%Y-%m-%d")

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

@app.put("/api/events/<string:activity_id>")
def update_activity(activity_id):
    """Updates an existing activity's details (title, organiser, or dates)."""

    if "active_calendar_id" not in session:
        return jsonify({"error": "Geen kalender geselecteerd"}), 401

    if "user_id" not in session:
        return jsonify({"error": "Unauthorized"}), 401

    activity = Activity.query.get(int(activity_id))
    if not activity:
        return jsonify({"error": "Activity not found"}), 404

    if activity.user_id != session["user_id"]:
        return jsonify({"error": "Unauthorized"}), 403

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

@app.delete("/api/events/<string:activity_id>")
def delete_activity(activity_id):
    """Deletes an activity from the database after verifying user permissions."""

    if "active_calendar_id" not in session:
        return jsonify({"error": "Geen kalender geselecteerd"}), 401

    if "user_id" not in session:
        return jsonify({"error": "Unauthorized"}), 401

    activity = Activity.query.filter_by(id=activity_id,user_id=session["user_id"],calendar=session["active_calendar_id"]).first()

    if not activity:
        return jsonify({"error": "Activity not found"}), 404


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
    user_id = session.get("user_id")
    active_calendar_id = session.get("active_calendar_id")

    if user_id is None:
        return jsonify({"error": "Unauthorized"}), 401

    if active_calendar_id is None:
        return jsonify({"error": "Geen kalender geselecteerd"}), 401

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

    del_promotype = Type.query.filter_by(id=promotype_id).first()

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
    user_id = session.get("user_id")
    active_calendar_id = session.get("active_calendar_id")

    if user_id is None:
        return jsonify({"error": "Unauthorized"}), 401

    if active_calendar_id is None:
        return jsonify({"error": "Geen kalender geselecteerd"}), 401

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

    new_promo = Promo(
        user_id=user_id,
        activity=activity.id,
        type=promo_type.id,
        date=promo_date.isoformat()
    )

    try:
        db.session.add(new_promo)
        db.session.commit()
    except Exception:
        db.session.rollback()
        app.logger.exception("Could not save promo")
        return jsonify({"error": "Could not save promo"}), 500

    return jsonify({
        "id": new_promo.id,
        "activity": new_promo.activity,
        "type": new_promo.type,
        "date": new_promo.date
    }), 201

@app.put("/api/promos/<int:promo_id>")
def update_promo(promo_id):
    """Updates a promo's date, activity, or promo type."""
    user_id = session.get("user_id")
    active_calendar_id = session.get("active_calendar_id")

    if user_id is None:
        return jsonify({"error": "Unauthorized"}), 401

    if active_calendar_id is None:
        return jsonify({"error": "Geen kalender geselecteerd"}), 401

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "Invalid JSON data"}), 400

    promo = Promo.query.filter_by(id=promo_id, user_id=user_id).first()
    if not promo:
        return jsonify({"error": "Promo not found"}), 404

    try:
        promo_date = datetime.strptime(data.get("date"), "%Y-%m-%d").date()
        activity_id = int(data.get("activity"))
        type_id = int(data.get("type"))
    except (TypeError, ValueError):
        return jsonify({"error": "Invalid date, activity or promo type"}), 400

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
    user_id = session.get("user_id")
    if user_id is None:
        return jsonify({"error": "Unauthorized"}), 401

    promo = Promo.query.filter_by(id=promo_id, user_id=user_id).first()
    if not promo:
        return jsonify({"error": "Promo not found"}), 404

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
    event_ids = request.form.getlist("event_ids")
    user_id = session.get("user_id")
    active_calendar_id = session.get("active_calendar_id")

    if user_id is None:
        return jsonify({"error": "Unauthorized"}), 401

    if active_calendar_id is None:
        return jsonify({"error": "Geen kalender geselecteerd"}), 401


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

    db.session.commit()
    return redirect(url_for("index"))

@app.get("/api/organiser")
def organiser_api():
    """Retrieves all available organiser from the database for the dropdown menu."""
    if "user_id" not in session:
        return jsonify([])

    organiser = Organiser.query.all()
    return jsonify([{"id": str(o.id), "name": o.name} for o in organiser])

@app.route("/api/remove_organiser", methods=["POST"])
def remove_organiser():
    """Removes given organiser from database."""

    #check and store data submission
    if not (organiser_id := request.form.get("organiser_id")):
        flash("Error: Geen organisator ontvangen")

    del_organiser = Organiser.query.filter_by(id=organiser_id).first()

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

    del_scheduled = Schedule.query.filter_by(id=scheduled_id).first()

    db.session.delete(del_scheduled)
    db.session.commit()

    return redirect(url_for("schedule"))

@app.route("/api/remove_calendar", methods=["POST"])
def remove_calendar():
    """Removes given calendar from database."""

    #check and store data submission
    if not (calendar_id := request.form.get("calendar_id")):
        flash("Error: Geen gepland promomoment ontvangen")

    del_calendar = Calendar.query.filter_by(id=calendar_id).first()

    try:
        db.session.delete(del_calendar)
        db.session.commit()
    except IntegrityError:
        flash("Kalendar bevat activiteiten en kan dus niet verwijderd worden.")
        return redirect(url_for("calendars"))

    if del_calendar.id == session.get("active_calendar_id"):
        session.pop("active_calendar_id", None)

    return redirect(url_for("calendars"))

@app.post("/api/kalenders/<int:calendar_id>/active")
@login_required
def set_active_calendar(calendar_id):
    # check that calendar is owned by user
    calendar = Calendar.query.filter_by(
        id=calendar_id,
        user_id=session["user_id"]
    ).first_or_404()

    session["active_calendar_id"] = calendar.id
    return redirect(url_for("calendars"))

# Page routes

@app.route("/", methods=["GET", "POST"])
@login_required
def index():
    """Renders the main calendar page."""

    active_calendar_id = session.get("active_calendar_id")

    # render without calender is none is active, displays message instead
    if not active_calendar_id:
        return render_template("calendar.html")

    else:
        active_calendar = Calendar.query.filter_by(id=active_calendar_id,user_id=session["user_id"]).first()

        if not active_calendar:
            flash("Geen kalender met ID gevonden van gebruiker.")
            return render_template("calendar.html")

        start = date.fromisoformat(active_calendar.startdate)
        end = date.fromisoformat(active_calendar.enddate)

        end_exclusive = end + timedelta(days=1)

        first_week = start - timedelta(days=start.weekday())
        last_week = end - timedelta(days=end.weekday())
        week_count = (last_week - first_week).days // 7 + 1

        print(f"cal_id: {active_calendar_id}, start: {start}, end: {end_exclusive}, weeks: {week_count}")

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
            return render_template("apology.html", top=403, bottom=("must provide username"))

        # Ensure password was submitted
        elif not request.form.get("password"):
            return render_template("apology.html", top=403, bottom=("must provide password"))

        # Query database for username
        user = User.query.filter_by(username=request.form.get("username")).all()

        # Ensure username exists and password is correct
        if len(user) != 1 or not check_password_hash(user[0].password, request.form.get("password")):
            return render_template("apology.html", top=403, bottom=("invalid username and/or password"))

        # Remember which user has logged in
        session["user_id"] = user[0].id

        # Redirect user to home page
        return redirect("/")

@app.route("/logout")
def logout():
    """Clears the user session and redirects to the login page."""
    # Forget any user_id
    session.clear()

    # Redirect user to login form
    return redirect("/")

@app.route("/register", methods=["GET", "POST"])
def register():
    """Handles user registration by verifying inputs and saving a new user to the database."""
    # Forget any user_id
    session.clear()

    #if user didnt submit form, i.e. just entered the page
    if request.method != "POST":
        return render_template("register.html")

    #if user submitted the form
    else:

        #ensure username was submitted
        if not request.form.get("username"):
            return render_template("apology.html", top=403, bottom="must provide username")

        # Ensure password was submitted
        elif not request.form.get("password"):
            return render_template("apology.html", top=403, bottom="must provide password")

        # Ensure password confirmation was submitted
        elif not request.form.get("confirmation"):
            return render_template("apology.html", top=403, bottom="must confirm password")

        # Ensure password and confirmation match
        elif request.form.get("password") != request.form.get("confirmation"):
            return render_template("apology.html", top=403, bottom="password must match confirmation")

        # Query database for username
        if User.query.filter_by(username=request.form.get("username")).first() is not None:
            return render_template("apology.html", top=403, bottom="username must be unique")

        else:
            # save password hash and username into database
            new_user = User(username=request.form.get("username"), password=generate_password_hash(request.form.get("password")))
            db.session.add(new_user)
            db.session.commit()

        # Redirect user to home page
        return redirect("/")

@app.route("/organisatoren", methods=["GET", "POST"])
def organisers():
    """Menu page for creating and managing custom organisers of activities and promotion."""
    #if user submitted the form
    if request.method == "POST":

        #check and store data submission
        if not (organiser := request.form.get("organiser")):
            flash("Error: Geen data ontvangen voor invulveld 'Organisator'.")
            return redirect(url_for("organisers"))

        new_organiser = Organiser(user_id=session["user_id"], name=organiser)
        db.session.add(new_organiser)
        db.session.commit()

        return redirect(url_for("organisers"))

    #render existing orgs in a list under creation form
    users_orgs = Organiser.query.filter_by(user_id=session["user_id"]).order_by(Organiser.name).all()
    return render_template("organisers.html", org_list=users_orgs)

@app.route("/promotypes", methods=["GET", "POST"])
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

        word_limit = request.form.get("word_limit")
        if word_limit == '':
            word_limit = None;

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
def calendars():
    """Menu page for creating and managing custom kalendars for activities and promotion."""

    #if user submitted the form
    if request.method == "POST":

        #check and store data submission
        if not (name := request.form.get("name")):
            flash("Error: Geen data ontvangen voor invulveld 'Naam'.")
            return redirect(url_for("promotypes"))

        #check and store data submission
        if not (startdate := request.form.get("startdate")):
            flash("Error: Geen data ontvangen voor invulveld 'Naam'.")
            return redirect(url_for("promotypes"))

        #check and store data submission
        if not (enddate := request.form.get("enddate")):
            flash("Error: Geen data ontvangen voor invulveld 'Naam'.")
            return redirect(url_for("promotypes"))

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

        new_scheduled_promo = Schedule(user_id=session["user_id"], type=scheduled_type_id, days_ahead=days_ahead)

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

@app.get("/export")
def export():
    """Display this user's activities and promos grouped by organiser."""
    user_id = session.get("user_id")
    if user_id is None:
        return jsonify({"error": "Unauthorized"}), 401

    active_calendar_id = session.get("active_calendar_id")

    if not active_calendar_id:
        return render_template("export.html")

    else:
        organisers = (
            Organiser.query
            .filter_by(user_id=user_id)
            .order_by(Organiser.name)
            .all()
        )

        activities = (
            Activity.query
            .filter_by(user_id=user_id)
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

            for promo, promo_type in promo_rows:
                promos_by_activity[promo.activity].append({
                    "date": promo.date,
                    "title": promo_type.title,
                    "filetype": promo_type.filetype,
                    "dimensions": promo_type.dimensions,
                    "word_limit": promo_type.word_limit
                })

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

        return render_template("export.html", organiser_groups=organiser_groups, active_calendar_id=active_calendar_id)
