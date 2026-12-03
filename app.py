import os
import requests

from flask import *
from flask_session import Session
from sqlalchemy import create_engine, and_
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

@app.route("/", methods=["GET", "POST"])
@login_required
def index():
    #if user didnt submit form, i.e. just entered the page
    if request.method != "POST":
        return render_template("calendar.html")

    #if user submitted the form
    else:
        return render_template("calendar.html")

@app.get("/api/events")
def events_api():
    start = request.args.get("start")
    end = request.args.get("end")

    # Later, use start and end to find matching activities in your database.
    return jsonify([
        {"title": "Example", "start": "2026-12-10"}
    ])

@app.route("/register", methods=["GET", "POST"])
def register():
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

@app.route("/login", methods=["GET", "POST"])
def login():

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

    # Forget any user_id
    session.clear()

    # Redirect user to login form
    return redirect("/")
