import os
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

colors: list[str] = ["#F4A6A6", "#F7C59F", "#F9E79F", "#B7E4C7", "#A9D6E5", "#AEB8FE", "#D7BDE2"]

# API routes

@app.get("/api/events")
def events_api():
    """Retrieves all activities for the current user and formats them for FullCalendar."""
    if "user_id" not in session:
        return jsonify([])

    activities = Activity.query.filter_by(user_id=session["user_id"]).all()
    events = []
    for activity in activities:
        events.append({
            "id": str(activity.id),
            "title": activity.title,
            "start": activity.startdate,
            "end": activity.enddate,
            "allDay": True,
            "extendedProps": {
                "organiser": activity.organiser
            }
        })
    return jsonify(events)

@app.get("/api/organiser")
def organiser_api():
    """Retrieves all available organiser from the database for the dropdown menu."""
    if "user_id" not in session:
        return jsonify([])
    organiser = Organiser.query.all()
    return jsonify([{"id": str(o.id), "name": o.name} for o in organiser])

@app.post("/api/events")
def create_event():
    """Creates a new activity in the database from the provided JSON data."""
    try:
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
            calendar=1,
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
                "organiser": new_activity.organiser
            }
        }), 201
    except Exception as e:
        db.session.rollback()
        return jsonify({"error": str(e)}), 500

@app.put("/api/events/<string:activity_id>")
def update_event(activity_id):
    """Updates an existing activity's details (title, organiser, or dates)."""
    try:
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
                "organiser": activity.organiser
            }
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({"error": str(e)}), 500

@app.delete("/api/events/<string:activity_id>")
def delete_event(activity_id):
    """Deletes an activity from the database after verifying user permissions."""
    try:
        if "user_id" not in session:
            return jsonify({"error": "Unauthorized"}), 401

        activity = Activity.query.get(int(activity_id))
        if not activity:
            return jsonify({"error": "Activity not found"}), 404

        if activity.user_id != session["user_id"]:
            return jsonify({"error": "Unauthorized"}), 403

        db.session.delete(activity)
        db.session.commit()
        return jsonify({"status": "ok"})
    except Exception as e:
        db.session.rollback()
        return jsonify({"error": str(e)}), 500

# Promo & dropdown API routes

@app.get("/api/types")
def types_api():
    """Retrieves all available promotypes from the database for the dropdown menu."""
    if "user_id" not in session:
        return jsonify([])
    types = Type.query.filter_by(user_id=session["user_id"]).all()
    return jsonify([{"id": str(t.id), "title": t.title, "shortcode": t.shortcode, "color": t.color} for t in types])

@app.get("/api/activities")
def activities_api():
    """Retrieves all activities from the database for the dropdown menu."""
    if "user_id" not in session:
        return jsonify([])
    activities = Activity.query.filter_by(user_id=session["user_id"]).all()
    return jsonify([{"id": str(a.id), "title": a.title, "organiser": a.organiser} for a in activities])

@app.get("/api/promos")
def promos_api():
    """Retrieves all promos for the current user and formats them for FullCalendar."""
    if "user_id" not in session:
        return jsonify([])
    promos = Promo.query.filter_by(user_id=session["user_id"]).all()
    events = []
    for promo in promos:
        activity = Activity.query.get(promo.activity)
        ptype = Type.query.get(promo.type)
        if activity and ptype:
            start_dt = datetime.strptime(promo.date, "%Y-%m-%d")
            end_dt = start_dt + timedelta(days=1)
            events.append({
                "id": f"promo_{promo.id}",
                "title": f"{ptype.shortcode}: {activity.title}",
                "start": promo.date,
                "end": end_dt.strftime("%Y-%m-%d"),
                "allDay": True,
                "backgroundColor": ptype.color,
                "extendedProps": {
                    "eventKind": "promo",
                    "activityId": activity.id,
                    "organiser": activity.organiser,
                    "typeShortcode": ptype.shortcode
                }
            })
    return jsonify(events)

@app.post("/api/promos")
def create_promo():
    """Creates a new promo in the database from the provided JSON data."""
    try:
        if "user_id" not in session:
            return jsonify({"error": "Unauthorized"}), 401
        data = request.json
        if not data:
            return jsonify({"error": "Invalid JSON data"}), 400
        new_promo = Promo(
            user_id=session["user_id"],
            activity=data["activity"],
            type=data["type"],
            date=data["date"]
        )
        db.session.add(new_promo)
        db.session.commit()
        return jsonify({"id": str(new_promo.id), "date": new_promo.date}), 201
    except Exception as e:
        db.session.rollback()
        return jsonify({"error": str(e)}), 500

@app.put("/api/promos/<string:promo_id>")
def update_promo(promo_id):
    """Updates an existing promo's details (activity, type, or date)."""
    try:
        if "user_id" not in session:
            return jsonify({"error": "Unauthorized"}), 401
        promo = Promo.query.get(int(promo_id))
        if not promo:
            return jsonify({"error": "Promo not found"}), 404
        if promo.user_id != session["user_id"]:
            return jsonify({"error": "Unauthorized"}), 403
        data = request.json
        if "activity" in data: promo.activity = data["activity"]
        if "type" in data: promo.type = data["type"]
        if "date" in data: promo.date = data["date"]
        db.session.commit()
        return jsonify({"id": str(promo.id), "date": promo.date})
    except Exception as e:
        db.session.rollback()
        return jsonify({"error": str(e)}), 500

@app.delete("/api/promos/<string:promo_id>")
def delete_promo_api(promo_id):
    """Deletes a promo from the database after verifying user permissions."""
    try:
        if "user_id" not in session:
            return jsonify({"error": "Unauthorized"}), 401
        promo = Promo.query.get(int(promo_id))
        if not promo:
            return jsonify({"error": "Promo not found"}), 404
        if promo.user_id != session["user_id"]:
            return jsonify({"error": "Unauthorized"}), 403
        db.session.delete(promo)
        db.session.commit()
        return jsonify({"status": "ok"})
    except Exception as e:
        db.session.rollback()
        return jsonify({"error": str(e)}), 500

# Page routes

@app.route("/", methods=["GET", "POST"])
@login_required
def index():
    """Renders the main calendar page."""
    return render_template("calendar.html")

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
    users_orgs = Organiser.query.filter_by(user_id=session["user_id"]).all()
    return render_template("organisers.html", org_list=users_orgs)

@app.route("/remove_organiser", methods=["POST"])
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
    users_promotypes = Type.query.filter_by(user_id=session["user_id"]).all()


    return render_template("promotypes.html", colors=colors, type_list=users_promotypes)

@app.route("/remove_promotype", methods=["POST"])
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

@app.route("/kalenders", methods=["GET", "POST"])
def calendars():
    """Menu page for creating and managing custom kalendars for activities and promotion."""

    return render_template("calendar_menu.html")

@app.route("/promoschema", methods=["GET", "POST"])
def schedule():
    """Menu page for creating and editing a standard promo-schedule activities."""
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
    )).all()

    #query existing promotypes for the dropdown menu in the form
    users_promotypes = Type.query.filter_by(user_id=session["user_id"]).all()

    return render_template("schedule.html", schedule=users_schedule, promotypes=users_promotypes)

@app.route("/remove_scheduled", methods=["POST"])
def remove_scheduled():
    """Removes given organiser from database."""

    #check and store data submission
    if not (scheduled_id := request.form.get("scheduled_id")):
        flash("Error: Geen gepland promomoment ontvangen")

    del_scheduled = Schedule.query.filter_by(id=scheduled_id).first()

    db.session.delete(del_scheduled)
    db.session.commit()

    return redirect(url_for("schedule"))
