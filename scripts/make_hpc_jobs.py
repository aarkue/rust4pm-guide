"""Generate data/hpc-jobs.csv, a synthetic event table of batch jobs on an HPC cluster.

One row per event of a job, with its user, project, partition, nodes and requested wall time.
The data is made up, with a few patterns to find: GPU jobs wait longest, one project often hits
its wall time and resubmits, and running jobs fail during an outage on 2026-11-18.
"""
import csv
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

random.seed(2026)
OUT = Path(__file__).resolve().parent.parent / "data" / "hpc-jobs.csv"
START = datetime(2026, 11, 2, tzinfo=timezone.utc)
DAYS = 28
OUTAGE = (datetime(2026, 11, 18, 10, tzinfo=timezone.utc), datetime(2026, 11, 18, 14, tzinfo=timezone.utc))

PROJECTS = {
    "climate": {"partitions": {"cpu": 0.9, "highmem": 0.1}, "timeout": 0.3, "users": 4},
    "cfd": {"partitions": {"cpu": 0.95, "gpu": 0.05}, "timeout": 0.06, "users": 5},
    "genomics": {"partitions": {"highmem": 0.7, "cpu": 0.3}, "timeout": 0.05, "users": 4},
    "ml-vision": {"partitions": {"gpu": 0.9, "cpu": 0.1}, "timeout": 0.06, "users": 5},
    "materials": {"partitions": {"cpu": 0.8, "gpu": 0.2}, "timeout": 0.05, "users": 3},
    "astro": {"partitions": {"cpu": 0.85, "highmem": 0.15}, "timeout": 0.07, "users": 3},
}
WAIT_MEDIAN_MIN = {"cpu": 15, "highmem": 90, "gpu": 360}

users = []
for project, spec in PROJECTS.items():
    for _ in range(spec["users"]):
        users.append((f"user-{len(users) + 1:02d}", project))

rows = []
job_count = 0


def pick(weights):
    r, acc = random.random(), 0.0
    for key, w in weights.items():
        acc += w
        if r < acc:
            return key
    return next(reversed(weights))


def submission_time():
    while True:
        t = START + timedelta(days=random.random() * DAYS, hours=0)
        t = t.replace(hour=0, minute=0, second=0) + timedelta(minutes=random.gauss(13 * 60, 150))
        weekend = t.weekday() >= 5
        if not weekend or random.random() < 0.25:
            return t


def run_job(user, project, submitted, partition, nodes, walltime, resubmit_of=None):
    global job_count
    job_count += 1
    job = f"job-{job_count:05d}"
    base = {"job_id": job, "user": user, "project": project, "partition": partition, "nodes": nodes, "walltime_h": walltime}
    rows.append({**base, "activity": "resubmit job" if resubmit_of else "submit job", "timestamp": submitted})

    wait = timedelta(minutes=random.lognormvariate(0, 0.9) * WAIT_MEDIAN_MIN[partition] * (1 + nodes / 16))
    if submitted.weekday() == 0 and submitted.hour < 12:
        wait *= 2
    if wait > timedelta(hours=4) and random.random() < 0.25:
        rows.append({**base, "activity": "cancel job", "timestamp": submitted + timedelta(hours=4) * random.uniform(0.6, 1.4)})
        return
    started = submitted + wait
    rows.append({**base, "activity": "start job", "timestamp": started})

    runtime = timedelta(hours=walltime * random.uniform(0.2, 0.95))
    ended = started + runtime
    if started < OUTAGE[1] and ended > OUTAGE[0]:
        outcome, ended = "fail job", max(started, OUTAGE[0]) + timedelta(minutes=random.uniform(0, 30))
    else:
        r = random.random()
        timeout = PROJECTS[project]["timeout"]
        if r < timeout:
            outcome, ended = "timeout job", started + timedelta(hours=walltime)
        elif r < timeout + 0.08:
            outcome, ended = "fail job", started + runtime * random.uniform(0.01, 0.3)
        elif r < timeout + 0.11:
            outcome = "cancel job"
        else:
            outcome = "complete job"
    rows.append({**base, "activity": outcome, "timestamp": ended})

    if outcome in ("fail job", "timeout job") and random.random() < 0.65:
        again = ended + timedelta(minutes=random.uniform(5, 90))
        if outcome == "timeout job" and project != "climate":
            walltime = min(walltime * 2, 48)
        run_job(user, project, again, partition, nodes, walltime, resubmit_of=job)


for _ in range(1600):
    user, project = random.choice(users)
    partition = pick(PROJECTS[project]["partitions"])
    nodes = random.choice([1, 1, 1, 2, 2, 4, 8]) if partition != "gpu" else random.choice([1, 1, 2, 4])
    walltime = random.choice([1, 2, 4, 8, 12, 24])
    run_job(user, project, submission_time(), partition, nodes, walltime)

rows.sort(key=lambda r: (r["timestamp"], r["job_id"]))
with OUT.open("w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=["job_id", "activity", "timestamp", "user", "project", "partition", "nodes", "walltime_h"])
    w.writeheader()
    for r in rows:
        w.writerow({**r, "timestamp": r["timestamp"].strftime("%Y-%m-%dT%H:%M:%SZ")})
print(f"{OUT.name}: {len(rows)} events, {job_count} jobs, {len(users)} users")
