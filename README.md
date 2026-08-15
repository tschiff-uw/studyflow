# StudyFlow

A homework scheduler that builds your study plan *around* the life you already have — classes, work shifts, wake-up and bedtime — instead of pretending your calendar is empty.

![StudyFlow screenshot](screenshot.png)

## Why

Most to-do apps make you plan for a version of your week that doesn't exist. StudyFlow starts from your actual weekly rhythm — when you're in class, when you work, when you sleep — and only schedules homework into the time that's genuinely free, earliest deadlines first.

## Features

- **Smart auto-scheduler.** An earliest-deadline-first algorithm with priority tiebreaking chunks each assignment into focus sessions (with breaks in between) and slots them into your actual free time, respecting a daily study cap so it won't burn you out.
- **Weekly commitments.** Add recurring classes, work shifts, meals, or anything else that repeats every week; the scheduler treats them as unavailable time.
- **Wake / sleep aware.** Set your wake-up time and bedtime and the scheduler never plans homework outside your waking hours.
- **At-risk detection.** If an assignment can't be fully fit in before its due date given everything else on your plate, StudyFlow flags it instead of silently dropping the work.
- **Weekly calendar view.** Color-coded blocks by category (class / work / meal / study), with priority-tinted study sessions, a live "now" indicator, and one-click editing.
- **Dark mode**, a stats dashboard (hours scheduled, assignments due this week, at-risk count), and a fully responsive layout.

## Tech stack

- **Backend:** Flask + Flask-SQLAlchemy (SQLite)
- **Scheduling engine:** pure-Python, dependency-free (`scheduler.py`), covered by a `pytest` suite
- **Frontend:** vanilla JS + Tailwind CSS, precompiled to a static bundle (no CDN dependency at runtime, no npm install required to just run the app)

## Getting started

```bash
git clone https://github.com/<your-username>/studyflow.git
cd studyflow
pip install -r requirements.txt

# optional: populate a realistic sample schedule (classes, a job, assignments)
python seed.py

python app.py
```

Then open **http://127.0.0.1:5000**, hit **"Build my schedule"**, and watch your homework fill in around your classes.

The Tailwind CSS is already compiled into `static/css/tailwind.css`, so the app runs with just the Python dependencies above. If you change the HTML/JS and want the styles to pick up new classes, install Node once and rebuild:

```bash
npm install
npm run build:css       # one-off build
npm run watch:css       # rebuild on every change while you edit
```

## Running the tests

```bash
pytest tests/ -v
```

The test suite exercises the scheduling engine directly (free-slot math, deadline/priority ordering, daily caps, overdue handling, overload detection) with no Flask app or database involved.

## How the scheduler works

1. For each day in the planning horizon, compute **free time** = your wake-to-sleep window minus any recurring commitments on that weekday.
2. Walk through each free slot and repeatedly hand the next focus-session chunk to whichever *eligible* assignment is most urgent — soonest due date first, then highest priority — inserting a short break between sessions.
3. Stop for the day once the daily study cap is hit or there's no more free time.
4. Anything that still has unscheduled time left when its due date arrives is marked **at risk**, so you know before it's too late rather than after.

The whole algorithm lives in [`scheduler.py`](scheduler.py) as plain functions over minutes-from-midnight integers — no datetime gymnastics, easy to read, easy to test.

## Project structure

```
studyflow/
├── app.py              # Flask app + REST API routes
├── models.py            # SQLAlchemy models (Task, Commitment, ScheduledBlock, Settings)
├── scheduler.py          # The scheduling algorithm (framework-free, unit tested)
├── seed.py               # Populates sample data for a demo-ready first run
├── templates/index.html  # Single-page app shell
├── static/js/app.js      # Frontend logic (calendar rendering, CRUD, dark mode)
├── static/css/style.css  # Calendar grid + polish
└── tests/test_scheduler.py
```

## Possible next steps

- Multi-user auth (currently single-user/local by design)
- Drag-to-reschedule study blocks directly on the calendar
- ICS export / Google Calendar sync
- Support bedtimes that cross midnight (currently assumes wake time < sleep time on the same day)

## License

MIT — see [LICENSE](LICENSE).
