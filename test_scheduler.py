import os
import sys
from datetime import date, timedelta

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from scheduler import compute_free_slots, generate_schedule, merge_intervals


def test_merge_intervals_overlapping():
    assert merge_intervals([(60, 120), (100, 180), (200, 220)]) == [(60, 180), (200, 220)]


def test_merge_intervals_empty():
    assert merge_intervals([]) == []


def test_compute_free_slots_no_busy():
    assert compute_free_slots(420, 1380, []) == [(420, 1380)]


def test_compute_free_slots_subtracts_busy_blocks():
    # wake 7:00 (420), sleep 23:00 (1380), class 9:30-10:20, lunch 12:00-12:45
    free = compute_free_slots(420, 1380, [(570, 620), (720, 765)])
    assert free == [(420, 570), (620, 720), (765, 1380)]


def test_compute_free_slots_busy_outside_window_is_clamped():
    # a "sleep" commitment spanning midnight-ish shouldn't break the math
    free = compute_free_slots(420, 1380, [(0, 450), (1350, 1440)])
    assert free == [(450, 1350)]


def _settings(**overrides):
    base = dict(
        wake_time=420,        # 7:00
        sleep_time=1380,      # 23:00
        session_length=50,
        break_length=10,
        max_daily_study_minutes=240,
        horizon_days=7,
    )
    base.update(overrides)
    return base


def test_generate_schedule_allocates_time_before_due_date():
    today = date(2026, 8, 17)  # a Monday
    tasks = [
        {"id": 1, "due_date": (today + timedelta(days=3)).isoformat(),
         "est_minutes": 120, "priority": "high", "done": False},
    ]
    blocks, at_risk, remaining = generate_schedule(tasks, [], _settings(), today)
    assert at_risk == []
    assert remaining[1] == 0
    total_scheduled = sum(b["end_time"] - b["start_time"] for b in blocks)
    assert total_scheduled == 120
    # nothing should be scheduled on/after the due date... actually due date
    # itself is a valid day, but nothing after it
    due_iso = (today + timedelta(days=3)).isoformat()
    assert all(b["date"] <= due_iso for b in blocks)


def test_generate_schedule_respects_commitments():
    today = date(2026, 8, 17)  # Monday -> day_of_week 0
    commitments = [{"day_of_week": 0, "start_time": 420, "end_time": 1380}]  # busy all day
    tasks = [
        {"id": 1, "due_date": (today + timedelta(days=1)).isoformat(),
         "est_minutes": 60, "priority": "high", "done": False},
    ]
    blocks, at_risk, remaining = generate_schedule(tasks, commitments, _settings(horizon_days=2), today)
    # Monday fully booked, so everything should land on day 2 (Tuesday)
    assert all(b["date"] != today.isoformat() for b in blocks)


def test_generate_schedule_flags_overloaded_tasks_as_at_risk():
    today = date(2026, 8, 17)
    tasks = [
        {"id": 1, "due_date": today.isoformat(), "est_minutes": 10_000,
         "priority": "high", "done": False},
    ]
    blocks, at_risk, remaining = generate_schedule(tasks, [], _settings(horizon_days=1), today)
    assert at_risk == [1]
    assert remaining[1] > 0


def test_generate_schedule_prioritizes_sooner_deadline_over_priority():
    today = date(2026, 8, 17)
    tasks = [
        {"id": 1, "due_date": (today + timedelta(days=5)).isoformat(),
         "est_minutes": 50, "priority": "high", "done": False},
        {"id": 2, "due_date": today.isoformat(),
         "est_minutes": 50, "priority": "low", "done": False},
    ]
    blocks, at_risk, remaining = generate_schedule(tasks, [], _settings(horizon_days=1), today)
    # only one 50-min session fits before daily flow moves on; the task
    # due *today* should win even though its priority is lower
    assert blocks[0]["task_id"] == 2


def test_generate_schedule_skips_done_tasks():
    today = date(2026, 8, 17)
    tasks = [
        {"id": 1, "due_date": today.isoformat(), "est_minutes": 60,
         "priority": "high", "done": True},
    ]
    blocks, at_risk, remaining = generate_schedule(tasks, [], _settings(), today)
    assert blocks == []
    assert at_risk == []


def test_generate_schedule_overdue_task_is_clamped_to_today():
    today = date(2026, 8, 17)
    tasks = [
        {"id": 1, "due_date": (today - timedelta(days=2)).isoformat(),
         "est_minutes": 30, "priority": "high", "done": False},
    ]
    blocks, at_risk, remaining = generate_schedule(tasks, [], _settings(horizon_days=3), today)
    assert remaining[1] == 0
    assert blocks[0]["date"] == today.isoformat()


def test_daily_cap_is_respected():
    today = date(2026, 8, 17)
    tasks = [
        {"id": 1, "due_date": (today + timedelta(days=1)).isoformat(),
         "est_minutes": 500, "priority": "high", "done": False},
    ]
    blocks, at_risk, remaining = generate_schedule(
        tasks, [], _settings(horizon_days=1, max_daily_study_minutes=100), today
    )
    total_today = sum(
        b["end_time"] - b["start_time"] for b in blocks if b["date"] == today.isoformat()
    )
    assert total_today <= 100
