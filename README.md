# Loagma — Applications Admin

A back-office admin for Loagma's hiring team to work with applications coming
in from the public [careers form](https://loagma.com/careers/founding-engineer/index.php).

Built for the Founding Engineer take-home. See `ASSUMPTIONS.md` for every
assumption made along the way — that file is as much a deliverable as the code.

## What it does

Three things, built deliberately rather than ten things half-done:

1. **A filterable, searchable application list** — by job, by pipeline stage,
   by tag, or free-text search on name/email.
2. **Per-job stage pipelines with a full audit trail.** Engineering and sales
   roles move through different stages (e.g. "Take-Home" only exists on the
   engineering track, "Phone Screen" only on sales). Every move is logged —
   who moved it, from where, to where, when — nothing is overwritten.
3. **Tags and internal notes** on each application, so the team can flag
   applicants ("strong-fit", "needs-follow-up") and leave context for each
   other without it being visible to the applicant.

## Data model

```
Applicant 1──* Application *──1 Job
                   │
                   ├──* StageHistory  (audit trail of every stage move)
                   ├──* Note          (internal, not applicant-visible)
                   └──* Tag           (many-to-many)

Stage (scoped by Job.track, ordered)
```

`Applicant` (the person) and `Application` (one submission, tied to one job)
are separate tables on purpose — see "Applicant vs. Application" in
`ASSUMPTIONS.md`. Every admin-side table (notes, tags, stage history) hangs
off `Application`, since that's the unit the hiring team actually works
with day to day.

## Running it locally

Requires Python 3.11+. No external services, no internet access needed at
runtime — SQLite file database, created automatically.

```bash
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt

python seed.py                     # creates loagma_admin.db with demo data
uvicorn app.main:app --reload
```

Then open **http://127.0.0.1:8000**. There's a hardcoded admin identity
("Hiring Team") shown in the top bar — per the brief, login/signup is
explicitly out of scope.

Re-run `python seed.py` any time to reset to a clean demo state (it drops
and recreates all tables).

## Project layout

```
app/
  main.py          FastAPI routes
  models.py        SQLAlchemy models (see docstring for design rationale)
  database.py      Engine/session setup (SQLite)
  templates/       Server-rendered Jinja2 pages (no frontend build step)
  static/          CSS + seeded resume files
seed.py            Demo data generator
requirements.txt
ASSUMPTIONS.md
```

## Stack choice

FastAPI + SQLAlchemy + server-rendered templates, no SPA/build step. Chosen
over a React frontend so the effort went into the data model and the three
features above, rather than API/frontend plumbing for an admin tool whose
whole job is showing and editing rows of data.
