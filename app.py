"""
StudyFlow - a homework scheduler that builds a study plan around the
classes, work shifts, and sleep schedule you already have.

Run with:
    python app.py
then open http://127.0.0.1:5000
"""
import os
from datetime import date

from flask import Flask, jsonify, request, render_template, abort

from models import (
    db,
    Settings,
    Commitment,
    Task,
    ScheduledBlock,
    hhmm_to_minutes,
)
from scheduler import generate_schedule

BASE_DIR = os.path.abspath(os.path.dirname(__file__))


def create_app():
    app = Flask(__name__)
    app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///" + os.path.join(
        BASE_DIR, "studyflow.db"
    )
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
    db.init_app(app)

    with app.app_context():
        db.create_all()
        _ensure_settings()

    register_routes(app)
    return app


def _ensure_settings():
    if Settings.query.first() is None:
        db.session.add(Settings())
        db.session.commit()


def get_settings():
    s = Settings.query.first()
    if s is None:
        s = Settings()
        db.session.add(s)
        db.session.commit()
    return s


def register_routes(app):
    @app.route("/")
    def index():
        return render_template("index.html")

    # ---------------------------------------------------------------- state
    @app.route("/api/state")
    def api_state():
        settings = get_settings()
        commitments = Commitment.query.order_by(
            Commitment.day_of_week, Commitment.start_time
        ).all()
        tasks = Task.query.order_by(Task.due_date).all()
        blocks = ScheduledBlock.query.order_by(
            ScheduledBlock.date, ScheduledBlock.start_time
        ).all()
        return jsonify(
            {
                "settings": settings.to_dict(),
                "commitments": [c.to_dict() for c in commitments],
                "tasks": [t.to_dict() for t in tasks],
                "blocks": [b.to_dict() for b in blocks],
                "today": date.today().isoformat(),
            }
        )

    # ------------------------------------------------------------- settings
    @app.route("/api/settings", methods=["PUT"])
    def api_update_settings():
        data = request.get_json(force=True) or {}
        s = get_settings()
        if "wake_time" in data:
            s.wake_time = hhmm_to_minutes(data["wake_time"])
        if "sleep_time" in data:
            s.sleep_time = hhmm_to_minutes(data["sleep_time"])
        if "session_length" in data:
            s.session_length = max(10, int(data["session_length"]))
        if "break_length" in data:
            s.break_length = max(0, int(data["break_length"]))
        if "max_daily_study_minutes" in data:
            s.max_daily_study_minutes = max(0, int(data["max_daily_study_minutes"]))
        if "horizon_days" in data:
            s.horizon_days = max(1, min(60, int(data["horizon_days"])))
        if "dark_mode" in data:
            s.dark_mode = bool(data["dark_mode"])
        db.session.commit()
        return jsonify(s.to_dict())

    # ---------------------------------------------------------- commitments
    @app.route("/api/commitments", methods=["POST"])
    def api_create_commitment():
        data = request.get_json(force=True) or {}
        try:
            c = Commitment(
                title=data["title"],
                category=data.get("category", "class"),
                day_of_week=int(data["day_of_week"]),
                start_time=hhmm_to_minutes(data["start_time"]),
                end_time=hhmm_to_minutes(data["end_time"]),
                location=data.get("location", ""),
            )
        except (KeyError, ValueError):
            abort(400, "Missing or invalid commitment fields")
        if c.end_time <= c.start_time:
            abort(400, "End time must be after start time")
        db.session.add(c)
        db.session.commit()
        return jsonify(c.to_dict()), 201

    @app.route("/api/commitments/<int:cid>", methods=["PUT"])
    def api_update_commitment(cid):
        c = Commitment.query.get_or_404(cid)
        data = request.get_json(force=True) or {}
        if "title" in data:
            c.title = data["title"]
        if "category" in data:
            c.category = data["category"]
        if "day_of_week" in data:
            c.day_of_week = int(data["day_of_week"])
        if "start_time" in data:
            c.start_time = hhmm_to_minutes(data["start_time"])
        if "end_time" in data:
            c.end_time = hhmm_to_minutes(data["end_time"])
        if "location" in data:
            c.location = data["location"]
        db.session.commit()
        return jsonify(c.to_dict())

    @app.route("/api/commitments/<int:cid>", methods=["DELETE"])
    def api_delete_commitment(cid):
        c = Commitment.query.get_or_404(cid)
        db.session.delete(c)
        db.session.commit()
        return "", 204

    # ----------------------------------------------------------------- tasks
    @app.route("/api/tasks", methods=["POST"])
    def api_create_task():
        data = request.get_json(force=True) or {}
        try:
            est_minutes = round(float(data.get("est_hours", 0)) * 60) or int(
                data.get("est_minutes", 0)
            )
            t = Task(
                title=data["title"],
                course=data.get("course", ""),
                due_date=data["due_date"],
                est_minutes=max(15, est_minutes),
                priority=data.get("priority", "medium"),
                notes=data.get("notes", ""),
            )
        except (KeyError, ValueError):
            abort(400, "Missing or invalid task fields")
        db.session.add(t)
        db.session.commit()
        return jsonify(t.to_dict()), 201

    @app.route("/api/tasks/<int:tid>", methods=["PUT"])
    def api_update_task(tid):
        t = Task.query.get_or_404(tid)
        data = request.get_json(force=True) or {}
        if "title" in data:
            t.title = data["title"]
        if "course" in data:
            t.course = data["course"]
        if "due_date" in data:
            t.due_date = data["due_date"]
        if "est_hours" in data:
            t.est_minutes = max(15, round(float(data["est_hours"]) * 60))
        elif "est_minutes" in data:
            t.est_minutes = max(15, int(data["est_minutes"]))
        if "priority" in data:
            t.priority = data["priority"]
        if "notes" in data:
            t.notes = data["notes"]
        if "done" in data:
            t.done = bool(data["done"])
        db.session.commit()
        return jsonify(t.to_dict())

    @app.route("/api/tasks/<int:tid>", methods=["DELETE"])
    def api_delete_task(tid):
        t = Task.query.get_or_404(tid)
        db.session.delete(t)
        db.session.commit()
        return "", 204

    # ------------------------------------------------------------- schedule
    @app.route("/api/schedule/regenerate", methods=["POST"])
    def api_regenerate_schedule():
        settings = get_settings()
        task_dicts = [
            {
                "id": t.id,
                "due_date": t.due_date,
                "est_minutes": t.est_minutes,
                "priority": t.priority,
                "done": t.done,
            }
            for t in Task.query.filter_by(done=False).all()
        ]
        commitment_dicts = [
            {
                "day_of_week": c.day_of_week,
                "start_time": c.start_time,
                "end_time": c.end_time,
            }
            for c in Commitment.query.all()
        ]
        settings_dict = {
            "wake_time": settings.wake_time,
            "sleep_time": settings.sleep_time,
            "session_length": settings.session_length,
            "break_length": settings.break_length,
            "max_daily_study_minutes": settings.max_daily_study_minutes,
            "horizon_days": settings.horizon_days,
        }

        blocks, at_risk, remaining = generate_schedule(
            task_dicts, commitment_dicts, settings_dict, date.today()
        )

        ScheduledBlock.query.delete()
        for b in blocks:
            db.session.add(
                ScheduledBlock(
                    task_id=b["task_id"],
                    date=b["date"],
                    start_time=b["start_time"],
                    end_time=b["end_time"],
                )
            )
        db.session.commit()

        fresh_blocks = ScheduledBlock.query.order_by(
            ScheduledBlock.date, ScheduledBlock.start_time
        ).all()
        return jsonify(
            {
                "blocks": [b.to_dict() for b in fresh_blocks],
                "at_risk_task_ids": at_risk,
            }
        )


app = create_app()

if __name__ == "__main__":
    app.run(debug=True)
