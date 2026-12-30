"""Measures how long the pure scheduling algorithm takes (no database).

Run from the project root:  python tools/benchmark_scheduler.py
Every scenario is repeated and the median time is printed. The data is
generated with a fixed seed, so runs are comparable.
"""
import platform
import random
import statistics
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scheduler.core import ActivityRequest, schedule  # noqa: E402

START = datetime(2027, 1, 4, tzinfo=timezone.utc)
HORIZON = (START, START + timedelta(days=90))


def make_case(users: int, activities: int, per_day: int, seed: int = 1):
    rng = random.Random(seed)
    availability = {}
    for u in range(users):
        slots = []
        for day in range(90):
            for _ in range(per_day):
                begin = START + timedelta(days=day, minutes=30 * rng.randrange(0, 40))
                slots.append((begin, begin + timedelta(minutes=30 * rng.randrange(2, 8))))
        availability[u] = slots
    requests = []
    for a in range(activities):
        members = frozenset(rng.sample(range(users), max(2, users // 2)))
        organizer = min(members)
        requests.append(ActivityRequest(
            id=a, duration=timedelta(minutes=30 * rng.randrange(2, 5)),
            participants=members, min_participants=2, required=frozenset({organizer})))
    return requests, availability


def measure(users, activities, per_day, repeats=5):
    requests, availability = make_case(users, activities, per_day)
    times = []
    for _ in range(repeats):
        t0 = time.perf_counter()
        result = schedule(requests, availability, HORIZON)
        times.append(time.perf_counter() - t0)
    return statistics.median(times), len(result)


if __name__ == "__main__":
    print(f"Python {platform.python_version()} on {platform.system()} {platform.machine()}")
    print(f"{'users':>6} {'activities':>10} {'intervals/day':>13} {'scheduled':>9} {'median, s':>10}")
    for users, activities, per_day in [(5, 5, 2), (10, 10, 2), (20, 20, 2), (20, 20, 4), (50, 30, 2)]:
        seconds, scheduled = measure(users, activities, per_day)
        print(f"{users:>6} {activities:>10} {per_day:>13} {scheduled:>9} {seconds:>10.3f}")
