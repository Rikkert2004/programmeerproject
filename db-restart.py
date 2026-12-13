import os

from flask import Flask, render_template, request
from tables import *

# Check for environment variable
if not os.getenv("DATABASE_URL"):
    raise RuntimeError("DATABASE_URL is not set")

app = Flask(__name__)
app.config["SQLALCHEMY_DATABASE_URI"] = os.getenv("DATABASE_URL")
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
db.init_app(app)

def main():
    # Drop tables in reverse dependency order to avoid foreign key blocking
    # Keeps Users, Calendars, and Organisers
    for table in [Promo, Schedule, Activity, Type, Organiser, Calendar]:
        table.__table__.drop(db.engine, checkfirst=True)
    db.create_all()

if __name__ == "__main__":
    with app.app_context():
        main()
