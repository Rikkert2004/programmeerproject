from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()

class User(db.Model):
    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String, nullable=False)
    password = db.Column(db.String, nullable=False)
    keyboard_shortcuts_enabled = db.Column(db.Boolean, default=False, nullable=False)

    google_refresh_token_enc = db.Column(db.Text, nullable=True)
    google_calendar_id = db.Column(db.String(512), nullable=True)

class Shortcut(db.Model):
    __tablename__ = "keyboard_shortcuts"
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, primary_key=True)
    feature = db.Column(db.String, nullable=False, primary_key=True)
    key = db.Column(db.String, nullable=True)

    __table_args__ = (
            db.UniqueConstraint("user_id", "key",name="uq_keyboard_shortcuts_user_key",),)

class Calendar(db.Model):
    __tablename__ = "calendars"
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    name = db.Column(db.String, nullable=False)
    startdate = db.Column(db.String, nullable=False)
    enddate = db.Column(db.String, nullable=False)

class Organiser(db.Model):
    __tablename__ = "organisers"
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    name = db.Column(db.String, nullable=False)

class Activity(db.Model):
    __tablename__ = "activities"
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    title = db.Column(db.String, nullable=False)
    organiser = db.Column(db.Integer, db.ForeignKey("organisers.id"), nullable=False)
    calendar = db.Column(db.Integer, db.ForeignKey("calendars.id"), nullable=False)
    startdate = db.Column(db.String, nullable=False)
    enddate = db.Column(db.String, nullable=False)

    google_id = db.Column(db.String(1024), nullable=True)
    # locked?

class Type(db.Model):
    """types for promotion moments as defined by the user. Stores specifications
    such as file extension and dimensions. Also takes a color for organization
    and saves which days of the week the event can and cannot occur."""

    __tablename__ = "types"
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    title = db.Column(db.String, nullable=False)
    shortcode = db.Column(db.String, nullable=False)
    color = db.Column(db.String, nullable=False)
    filetype = db.Column(db.String, nullable=False)
    dimensions = db.Column(db.String, nullable=False)
    word_limit = db.Column(db.Integer, nullable=True)

    mon = db.Column(db.Boolean, default=True, nullable=False)
    tue = db.Column(db.Boolean, default=True, nullable=False)
    wed = db.Column(db.Boolean, default=True, nullable=False)
    thu = db.Column(db.Boolean, default=True, nullable=False)
    fri = db.Column(db.Boolean, default=True, nullable=False)
    sat = db.Column(db.Boolean, default=True, nullable=False)
    sun = db.Column(db.Boolean, default=True, nullable=False)

class Promo(db.Model):
    """promotion moments to be shown as events on the main calendar. Belongs to a user
    and is attached to an activity."""

    __tablename__ = "promos"
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    activity = db.Column(db.Integer, db.ForeignKey("activities.id"), nullable=False)
    type = db.Column(db.Integer, db.ForeignKey("types.id"), nullable=False)
    date = db.Column(db.String, nullable=False)

class Schedule(db.Model):
    """individual promomoments for standard promoschedule.
    1 schedule per user, multiple promomoments stored with same used_id"""

    __tablename__ = "schedules"
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    type = db.Column(db.Integer, db.ForeignKey("types.id"), nullable=False)
    days_ahead = db.Column(db.Integer, nullable=False)
