import os
import requests

from flask import *
from flask_session import Session
from sqlalchemy import create_engine, and_
from sqlalchemy.orm import scoped_session, sessionmaker
from werkzeug.security import check_password_hash, generate_password_hash

from models import *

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


@app.route("/", methods=["GET", "POST"])
def index():
    #if user didnt submit form, i.e. just entered the page
    if request.method != "POST":
        return render_template("search.html")

    #if user submitted the form
    else:
        result: set[Book] = set()
        results: set[Book] = set()
        result_final: list[Book] = []

        # store input and ensure correctness
        search_title = request.form.get("title", "")
        search_author = request.form.get("author", "")
        search_isbn = request.form.get("isbn", "")

        if not (search_title or search_author or search_isbn):
            return render_template("apology.html", top=403, bottom=("at least one field must be filled"))

        first_query: bool = True

        if search_title:
            result = set(Book.query.filter(
                Book.title.ilike(f"%{search_title}%")
            ).all())

            #create initial search result set (not run if no search_title)
            results = result
            first_query = False

        if search_author:
            result = set(Book.query.filter(
                Book.author.ilike(f"%{search_author}%")
            ).all())

            if first_query:
                #create initial search result set
                results = result
                first_query = False
            else:
                #whittle the results down per parameter search
                results.intersection_update(result)

        if search_isbn:
            result = set(Book.query.filter(
                Book.isbn.ilike(f"%{search_isbn}%")
            ).all())

            if first_query:
                #create initial search result set
                results = result
                first_query = False
            else:
                #whittle the results down per parameter search
                results.intersection_update(result)

        result_final = sorted(results, key=lambda book: book.title.lower())

        return render_template("search.html", results=result_final)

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

@app.route("/book/<isbn>", methods=["GET", "POST"])
def book(isbn):
    book = Book.query.filter_by(isbn=isbn).first()

    if book is None:
        return render_template("apology.html", top=400, bottom="isbn not in database")

    try:
        cover = f"https://covers.openlibrary.org/b/isbn/{isbn}-M.jpg"
    except Exception:
        cover = None

    try:
        response = requests.get(f"https://openlibrary.org/api/books?bibkeys=ISBN:{isbn}&jscmd=details&format=json").json()
        description = response[f"ISBN:{isbn}"]["details"]["description"]["value"]
    except KeyError:
        description = "No description found."
    except Exception:
        description = "Library call timed out."

    #if user submitted review form
    if request.method == "POST":
        if session.get("user_id") is None:
            return render_template("apology.html", top=403, bottom="must be logged in")

        if Review.query.filter(and_(
            Review.user_id==session["user_id"],
            Review.book_isbn==isbn
        )).first():
            return render_template("apology.html", top=403, bottom="only 1 review per book.")

        text = request.form.get("review")
        rating = request.form.get("rating")

        review1 = Review(text=text, rating=rating, user_id=session["user_id"], book_isbn=isbn)
        db.session.add(review1)
        db.session.commit()

    # add review data
    current_book_reviews = Review.query.filter_by(book_isbn=isbn)

    return render_template("bookpage.html",
        isbn=isbn, title=book.title,
        author=book.author,
        year=book.year,
        cover=cover,
        description=description,
        reviews=current_book_reviews
    )
