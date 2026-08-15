"""
Populate StudyFlow with a realistic sample schedule so the app looks alive
the moment you clone it. Safe to re-run -- it wipes existing data first.

    python seed.py
"""
from datetime import date, timedelta

from app import create_app
from models import db, Settings, Commitment, Task, ScheduledBlock

app = create_app()

with app.app_context():
    ScheduledBlock.query.delete()
    Task.query.delete()
    Commitment.query.delete()
    Settings.query.delete()
    db.session.commit()

    db.session.add(
        Settings(
            wake_time=7 * 60 + 30,
            sleep_time=23 * 60 + 30,
            session_length=50,
            break_length=10,
            max_daily_study_minutes=240,
            horizon_days=14,
            dark_mode=True,
        )
    )

    # Mon/Wed/Fri and Tue/Thu class pattern typical of a college schedule,
    # plus a Friday-evening part time job and daily meals.
    commitments = [
        # (title, category, day_of_week[0=Mon], start, end, location)
        ("CSE 143 - Intro to Data Structures", "class", 0, "09:30", "10:20", "CSE2 G20"),
        ("CSE 143 - Intro to Data Structures", "class", 2, "09:30", "10:20", "CSE2 G20"),
        ("CSE 143 - Intro to Data Structures", "class", 4, "09:30", "10:20", "CSE2 G20"),
        ("MATH 208 - Matrix Algebra", "class", 1, "10:30", "11:50", "SMI 205"),
        ("MATH 208 - Matrix Algebra", "class", 3, "10:30", "11:50", "SMI 205"),
        ("ENGL 131 - Composition", "class", 0, "13:00", "14:20", "MGH 241"),
        ("ENGL 131 - Composition", "class", 2, "13:00", "14:20", "MGH 241"),
        ("PHYS 121 Lab", "class", 3, "14:00", "16:50", "PAA A102"),
        ("Part-time job - campus library", "work", 4, "15:00", "19:00", "Odegaard"),
        ("Breakfast", "meal", 0, "08:00", "08:30", ""),
        ("Breakfast", "meal", 1, "08:00", "08:30", ""),
        ("Breakfast", "meal", 2, "08:00", "08:30", ""),
        ("Breakfast", "meal", 3, "08:00", "08:30", ""),
        ("Breakfast", "meal", 4, "08:00", "08:30", ""),
        ("Lunch", "meal", 0, "12:00", "12:45", ""),
        ("Lunch", "meal", 1, "12:00", "12:45", ""),
        ("Lunch", "meal", 2, "12:00", "12:45", ""),
        ("Lunch", "meal", 3, "12:00", "12:45", ""),
        ("Lunch", "meal", 4, "12:00", "12:45", ""),
        ("Dinner", "meal", 0, "18:00", "18:45", ""),
        ("Dinner", "meal", 1, "18:00", "18:45", ""),
        ("Dinner", "meal", 2, "18:00", "18:45", ""),
        ("Dinner", "meal", 3, "18:00", "18:45", ""),
        ("Dinner", "meal", 4, "18:00", "18:45", ""),
        ("Dinner", "meal", 5, "18:00", "18:45", ""),
        ("Dinner", "meal", 6, "18:00", "18:45", ""),
        ("Intramural soccer", "other", 5, "11:00", "12:30", "IMA Fields"),
    ]
    for title, category, dow, start, end, loc in commitments:
        db.session.add(
            Commitment(
                title=title,
                category=category,
                day_of_week=dow,
                start_time=int(start[:2]) * 60 + int(start[3:]),
                end_time=int(end[:2]) * 60 + int(end[3:]),
                location=loc,
            )
        )

    today = date.today()
    tasks = [
        ("PS4: Linked Lists", "CSE 143", 3, 3.0, "high", "Implement DoublyLinkedList + unit tests"),
        ("Matrix Algebra Homework 6", "MATH 208", 2, 1.5, "medium", "Sections 4.1-4.3"),
        ("Essay 2 draft", "ENGL 131", 6, 4.0, "medium", "Argumentative essay, 1500 words"),
        ("Lab report: pendulum motion", "PHYS 121", 5, 2.5, "high", "Include error analysis"),
        ("Reading response #5", "ENGL 131", 1, 0.75, "low", ""),
        ("PS5: Recursion", "CSE 143", 9, 4.0, "medium", "Due next Wednesday"),
        ("Midterm review problems", "MATH 208", 8, 2.0, "low", "Optional practice set"),
    ]
    for title, course, days_out, hours, priority, notes in tasks:
        due = today + timedelta(days=days_out)
        db.session.add(
            Task(
                title=title,
                course=course,
                due_date=due.isoformat(),
                est_minutes=int(hours * 60),
                priority=priority,
                notes=notes,
            )
        )

    db.session.commit()
    print("Seeded StudyFlow with a sample class schedule and 7 assignments.")
    print("Run `python app.py` and open http://127.0.0.1:5000, then click")
    print("'Build my schedule' to see the auto-scheduler in action.")
