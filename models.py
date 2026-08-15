"""
StudyFlow data models.

Times are stored as integer minutes-from-midnight (0-1439) so scheduling
math never has to touch datetime objects. Dates are stored as ISO strings
(YYYY-MM-DD).
"""
from datetime import datetime
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()

DAY_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]

CATEGORY_COLORS = {
    "class": "#6366f1",     # indigo
    "work": "#f59e0b",      # amber
    "sleep": "#334155",     # slate
    "meal": "#10b981",      # emerald
    "other": "#64748b",     # slate-ish gray
}

PRIORITY_WEIGHTS = {"low": 1, "medium": 2, "high": 3}


def hhmm_to_minutes(hhmm: str) -> int:
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


def minutes_to_hhmm(minutes: int) -> str:
    minutes = int(minutes) % (24 * 60)
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


class Settings(db.Model):
    """Singleton row holding the student's daily rhythm + scheduling prefs."""
    id = db.Column(db.Integer, primary_key=True)
    wake_time = db.Column(db.Integer, default=hhmm_to_minutes("07:00"))
    sleep_time = db.Column(db.Integer, default=hhmm_to_minutes("23:30"))
    session_length = db.Column(db.Integer, default=50)   # minutes per focus block
    break_length = db.Column(db.Integer, default=10)      # minutes between blocks
    max_daily_study_minutes = db.Column(db.Integer, default=240)
    horizon_days = db.Column(db.Integer, default=14)      # how far ahead to schedule
    dark_mode = db.Column(db.Boolean, default=True)

    def to_dict(self):
        return {
            "wake_time": minutes_to_hhmm(self.wake_time),
            "sleep_time": minutes_to_hhmm(self.sleep_time),
            "session_length": self.session_length,
            "break_length": self.break_length,
            "max_daily_study_minutes": self.max_daily_study_minutes,
            "horizon_days": self.horizon_days,
            "dark_mode": self.dark_mode,
        }


class Commitment(db.Model):
    """A recurring weekly block: class, job shift, sleep, meals, etc."""
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(120), nullable=False)
    category = db.Column(db.String(20), default="class")
    day_of_week = db.Column(db.Integer, nullable=False)  # 0=Monday .. 6=Sunday
    start_time = db.Column(db.Integer, nullable=False)
    end_time = db.Column(db.Integer, nullable=False)
    location = db.Column(db.String(120), default="")

    def to_dict(self):
        return {
            "id": self.id,
            "title": self.title,
            "category": self.category,
            "color": CATEGORY_COLORS.get(self.category, CATEGORY_COLORS["other"]),
            "day_of_week": self.day_of_week,
            "day_name": DAY_NAMES[self.day_of_week],
            "start_time": minutes_to_hhmm(self.start_time),
            "end_time": minutes_to_hhmm(self.end_time),
            "location": self.location,
        }


class Task(db.Model):
    """A homework assignment / project to be scheduled."""
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(160), nullable=False)
    course = db.Column(db.String(80), default="")
    due_date = db.Column(db.String(10), nullable=False)  # ISO date
    est_minutes = db.Column(db.Integer, nullable=False)
    priority = db.Column(db.String(10), default="medium")  # low/medium/high
    notes = db.Column(db.Text, default="")
    done = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    blocks = db.relationship(
        "ScheduledBlock", backref="task", cascade="all, delete-orphan", lazy=True
    )

    def to_dict(self):
        scheduled = sum(b.end_time - b.start_time for b in self.blocks)
        return {
            "id": self.id,
            "title": self.title,
            "course": self.course,
            "due_date": self.due_date,
            "est_minutes": self.est_minutes,
            "scheduled_minutes": scheduled,
            "priority": self.priority,
            "notes": self.notes,
            "done": self.done,
            "at_risk": scheduled < self.est_minutes,
        }


class ScheduledBlock(db.Model):
    """An auto-generated study session, regenerated whenever the schedule runs."""
    id = db.Column(db.Integer, primary_key=True)
    task_id = db.Column(db.Integer, db.ForeignKey("task.id"), nullable=False)
    date = db.Column(db.String(10), nullable=False)  # ISO date
    start_time = db.Column(db.Integer, nullable=False)
    end_time = db.Column(db.Integer, nullable=False)

    def to_dict(self):
        return {
            "id": self.id,
            "task_id": self.task_id,
            "task_title": self.task.title if self.task else "",
            "course": self.task.course if self.task else "",
            "priority": self.task.priority if self.task else "medium",
            "date": self.date,
            "start_time": minutes_to_hhmm(self.start_time),
            "end_time": minutes_to_hhmm(self.end_time),
        }
