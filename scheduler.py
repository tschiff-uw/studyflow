"""
StudyFlow scheduling engine.

Pure, framework-free functions so they're easy to unit test. Everything
here operates on plain dicts/tuples of minutes-from-midnight ints and ISO
date strings -- no Flask, no SQLAlchemy, no datetime objects sitting in
the middle of the math.

The core idea (earliest-deadline-first with priority tiebreaking):
  1. Figure out each day's "free time" = the wake/sleep window minus any
     recurring commitments (classes, work, sleep-ins, meals) on that
     weekday.
  2. Walk forward day by day. In each free slot, repeatedly hand the next
     chunk of time to whichever eligible task is most urgent (soonest due
     date, then highest priority), in bounded focus-session chunks with
     short breaks in between, until the slot or the daily study cap runs
     out.
  3. Anything that couldn't be fit in before its due date comes back as
     "at risk" so the UI can flag it.
"""
from datetime import date, timedelta

PRIORITY_WEIGHT = {"low": 1, "medium": 2, "high": 3}
MIN_CHUNK_MINUTES = 15  # don't bother scheduling slivers smaller than this


def merge_intervals(intervals):
    """Merge overlapping/adjacent (start, end) minute tuples."""
    if not intervals:
        return []
    ints = sorted(intervals)
    merged = [list(ints[0])]
    for s, e in ints[1:]:
        if s <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], e)
        else:
            merged.append([s, e])
    return [tuple(x) for x in merged]


def compute_free_slots(day_start, day_end, busy_blocks):
    """Return free (start, end) minute windows within [day_start, day_end)."""
    if day_start >= day_end:
        return []
    busy = merge_intervals(busy_blocks)
    free = []
    cursor = day_start
    for bs, be in busy:
        bs = max(bs, day_start)
        be = min(be, day_end)
        if be <= day_start or bs >= day_end:
            continue
        if bs > cursor:
            free.append((cursor, bs))
        cursor = max(cursor, be)
    if cursor < day_end:
        free.append((cursor, day_end))
    return free


def generate_schedule(tasks, commitments, settings, today):
    """
    tasks: list of dicts {id, due_date (ISO str), est_minutes, priority, done}
    commitments: list of dicts {day_of_week (0=Mon), start_time, end_time}
    settings: dict {wake_time, sleep_time, session_length, break_length,
                     max_daily_study_minutes, horizon_days}
    today: a date object

    Returns (blocks, at_risk_ids, remaining_minutes) where blocks is a list
    of {task_id, date, start_time, end_time} dicts.
    """
    today_iso = today.isoformat()
    active = [t for t in tasks if not t.get("done") and t.get("est_minutes", 0) > 0]
    remaining = {t["id"]: t["est_minutes"] for t in active}
    # Overdue tasks are clamped to "due today" so they still get scheduled
    # ASAP instead of being silently skipped.
    effective_due = {t["id"]: max(t["due_date"], today_iso) for t in active}
    by_id = {t["id"]: t for t in active}

    horizon = settings.get("horizon_days", 14)
    wake = settings["wake_time"]
    sleep = settings["sleep_time"]
    session_len = settings.get("session_length", 50)
    break_len = settings.get("break_length", 10)
    daily_cap = settings.get("max_daily_study_minutes", 240)

    commitments_by_dow = {}
    for c in commitments:
        commitments_by_dow.setdefault(c["day_of_week"], []).append(
            (c["start_time"], c["end_time"])
        )

    blocks = []

    for i in range(horizon):
        day = today + timedelta(days=i)
        day_iso = day.isoformat()
        dow = day.weekday()
        busy = commitments_by_dow.get(dow, [])
        free_slots = compute_free_slots(wake, sleep, busy)
        daily_used = 0

        for fs, fe in free_slots:
            cursor = fs
            while cursor < fe and daily_used < daily_cap:
                eligible = [
                    t
                    for t in active
                    if remaining.get(t["id"], 0) > 0
                    and day_iso <= effective_due[t["id"]]
                ]
                if not eligible:
                    break
                eligible.sort(
                    key=lambda t: (
                        effective_due[t["id"]],
                        -PRIORITY_WEIGHT.get(t["priority"], 2),
                        t["id"],
                    )
                )
                top = eligible[0]
                chunk = min(
                    session_len,
                    remaining[top["id"]],
                    fe - cursor,
                    daily_cap - daily_used,
                )
                if chunk < MIN_CHUNK_MINUTES:
                    break
                blocks.append(
                    {
                        "task_id": top["id"],
                        "date": day_iso,
                        "start_time": cursor,
                        "end_time": cursor + chunk,
                    }
                )
                remaining[top["id"]] -= chunk
                daily_used += chunk
                cursor += chunk
                if remaining[top["id"]] > 0 and cursor < fe and daily_used < daily_cap:
                    cursor += break_len

    at_risk = sorted([tid for tid, rem in remaining.items() if rem > 0])
    return blocks, at_risk, remaining
