from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()

class User(db.Model):
    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String, nullable=False)
    password = db.Column(db.String, nullable=False)

class Calendar(db.Model):
    __tablename__ = "calendars"
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    startdate = db.Column(db.String, nullable=False)
    enddate = db.Column(db.String, nullable=False)
    # title = db.Column(db.String, nullable=False) voorals we meerdere per user opslaan

class Organiser(db.Model):
    __tablename__ = "organisers"
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    name = db.Column(db.String, nullable=False)
    slug = db.Column(db.String, nullable=True)

class Activity(db.Model):
    __tablename__ = "activities"
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    title = db.Column(db.String, nullable=False)
    organiser = db.Column(db.Integer, db.ForeignKey("organisers.id"), nullable=False)
    calendar = db.Column(db.Integer, db.ForeignKey("calendars.id"), nullable=False)
    startdate = db.Column(db.String, nullable=False)
    enddate = db.Column(db.String, nullable=False)
    # locked?

class Channel(db.Model):
    __tablename__ = "channels"
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    title = db.Column(db.String, nullable=False)

class Type(db.Model):
    """docstring test"""
    __tablename__ = "types"
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    title = db.Column(db.String, nullable=False)
    channel = db.Column(db.Integer, db.ForeignKey("channels.id"), nullable=False)

    mon = db.Column(db.Boolean, default=True, nullable=False)
    tue = db.Column(db.Boolean, default=True, nullable=False)
    wed = db.Column(db.Boolean, default=True, nullable=False)
    thu = db.Column(db.Boolean, default=True, nullable=False)
    fri = db.Column(db.Boolean, default=True, nullable=False)
    sat = db.Column(db.Boolean, default=True, nullable=False)
    sun = db.Column(db.Boolean, default=True, nullable=False)

class Promo(db.Model):
    """docstring test"""
    __tablename__ = "promos"
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    activity = db.Column(db.Integer, db.ForeignKey("activities.id"), nullable=False)
    channel = db.Column(db.Integer, db.ForeignKey("channels.id"), nullable=False)
    type = db.Column(db.Integer, db.ForeignKey("types.id"), nullable=False)
    date = db.Column(db.String, nullable=False)

class Schedule(db.Model):
    """ individual promos for ideal general
    promoschedule of each user """

    __tablename__ = "schedules"
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    channel = db.Column(db.Integer, db.ForeignKey("channels.id"), nullable=False)
    type = db.Column(db.Integer, db.ForeignKey("types.id"), nullable=False)
    days_ahead = db.Column(db.Integer, nullable=False)
