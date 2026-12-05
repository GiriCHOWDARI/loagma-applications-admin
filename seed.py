"""Populate loagma_admin.db with realistic demo data so the admin isn't
empty on first run. Safe to re-run: wipes and recreates the DB each time.
"""

from datetime import datetime, timedelta, timezone
from pathlib import Path

from app.database import Base, SessionLocal, engine
from app import models

RESUME_DIR = Path(__file__).resolve().parent / "app" / "static" / "resumes"
RESUME_DIR.mkdir(parents=True, exist_ok=True)


def days_ago(n):
    return datetime.now(timezone.utc) - timedelta(days=n)


def make_resume(filename: str, body: str):
    (RESUME_DIR / filename).write_text(body)


ENGINEERING_STAGES = [
    ("Applied", 0, False),
    ("Reviewing", 1, False),
    ("Take-Home", 2, False),
    ("Technical Interview", 3, False),
    ("Offer", 4, False),
    ("Hired", 5, True),
    ("Rejected", 6, True),
]

SALES_STAGES = [
    ("Applied", 0, False),
    ("Reviewing", 1, False),
    ("Phone Screen", 2, False),
    ("Final Interview", 3, False),
    ("Offer", 4, False),
    ("Hired", 5, True),
    ("Rejected", 6, True),
]


def run():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()

    stage_lookup = {}
    for track, stage_list in [("engineering", ENGINEERING_STAGES), ("sales", SALES_STAGES)]:
        for name, order, terminal in stage_list:
            s = models.Stage(track=track, name=name, order=order, is_terminal=terminal)
            db.add(s)
            db.flush()
            stage_lookup[(track, name)] = s

    founding_eng = models.Job(title="Founding Engineer", track="engineering")
    account_exec = models.Job(title="Account Executive", track="sales")
    db.add_all([founding_eng, account_exec])
    db.flush()

    tags = {name: models.Tag(name=name, color=color) for name, color in [
        ("strong-fit", "#16a34a"),
        ("needs-follow-up", "#d97706"),
        ("referral", "#2563eb"),
        ("overqualified", "#7c3aed"),
    ]}
    db.add_all(tags.values())
    db.flush()

    def add_application(name, email, phone, job, stage_name, applied_days_ago,
                         cover_letter=None, resume_body="Resume content placeholder.",
                         tag_names=(), note=None, history_moves=()):
        applicant = models.Applicant(name=name, email=email, phone=phone)
        db.add(applicant)
        db.flush()

        resume_filename = f"{name.lower().replace(' ', '_')}_resume.txt"
        make_resume(resume_filename, resume_body)

        stage = stage_lookup[(job.track, "Applied")]
        application = models.Application(
            applicant_id=applicant.id,
            job_id=job.id,
            resume_filename=resume_filename,
            cover_letter=cover_letter,
            applied_at=days_ago(applied_days_ago),
            current_stage_id=stage.id,
        )
        db.add(application)
        db.flush()

        # Replay stage moves to build a real history trail.
        current = stage
        for move_name, days_before_now in history_moves:
            new_stage = stage_lookup[(job.track, move_name)]
            db.add(models.StageHistory(
                application_id=application.id,
                from_stage_id=current.id,
                to_stage_id=new_stage.id,
                changed_at=days_ago(days_before_now),
                changed_by="Hiring Team",
            ))
            current = new_stage
        application.current_stage_id = stage_lookup[(job.track, stage_name)].id
        # Keep applied_at's implied "Applied" entry out of history; it's
        # shown separately in the UI from applied_at itself.

        for tn in tag_names:
            application.tags.append(tags[tn])

        if note:
            db.add(models.Note(application_id=application.id, body=note, author="Hiring Team"))

        db.flush()
        return application

    add_application(
        "Ananya Rao", "ananya.rao@example.com", "+91-00000-00001", founding_eng,
        "Technical Interview", 9,
        cover_letter="I've shipped two production FastAPI services solo and would love to bring that to Loagma's early team.",
        resume_body="Ananya Rao — Backend engineer, 3y experience, FastAPI/Postgres/Docker.",
        tag_names=("strong-fit", "referral"),
        note="Great take-home — clean data model, good notes in ASSUMPTIONS.md. Scheduling tech interview.",
        history_moves=[("Reviewing", 8), ("Take-Home", 6), ("Technical Interview", 2)],
    )
    add_application(
        "Devika Shenoy", "devika.shenoy@example.com", "+91-00000-00002", founding_eng,
        "Take-Home", 5,
        cover_letter="Full-stack dev, ex-startup, comfortable owning ambiguous problems end to end.",
        resume_body="Devika Shenoy — Full-stack, React + Django, 2y.",
        tag_names=("needs-follow-up",),
        history_moves=[("Reviewing", 4), ("Take-Home", 2)],
    )
    add_application(
        "Rohit Malhotra", "rohit.malhotra@example.com", "+91-00000-00003", founding_eng,
        "Rejected", 12,
        resume_body="Rohit Malhotra — Mobile dev, Flutter, 1y.",
        history_moves=[("Reviewing", 10), ("Rejected", 9)],
        note="Good mobile background but role needs backend-heavy ownership right now.",
    )
    add_application(
        "Priya Nambiar", "priya.nambiar@example.com", "+91-00000-00004", founding_eng,
        "Applied", 1,
        cover_letter="Recent grad, built a small SaaS side project in Go, excited about founding-team roles.",
        resume_body="Priya Nambiar — CS grad 2026, Go + Python.",
    )
    add_application(
        "Karan Verma", "karan.verma@example.com", "+91-00000-00005", founding_eng,
        "Hired", 30,
        resume_body="Karan Verma — Senior backend engineer, 6y, ex-fintech.",
        tag_names=("strong-fit",),
        history_moves=[("Reviewing", 28), ("Take-Home", 24), ("Technical Interview", 18), ("Offer", 10), ("Hired", 3)],
        note="Accepted offer, starts next month.",
    )

    add_application(
        "Meera Iyer", "meera.iyer@example.com", "+91-00000-00006", account_exec,
        "Final Interview", 7,
        cover_letter="4 years closing SMB SaaS deals, consistently 120%+ of quota.",
        resume_body="Meera Iyer — AE, SMB SaaS, 4y, 120% quota avg.",
        tag_names=("strong-fit",),
        history_moves=[("Reviewing", 6), ("Phone Screen", 4), ("Final Interview", 1)],
    )
    add_application(
        "Arjun Khanna", "arjun.khanna@example.com", "+91-00000-00007", account_exec,
        "Phone Screen", 3,
        resume_body="Arjun Khanna — BDR to AE transition, 2y.",
        history_moves=[("Reviewing", 2), ("Phone Screen", 1)],
    )
    add_application(
        "Sana Qureshi", "sana.qureshi@example.com", "+91-00000-00008", account_exec,
        "Reviewing", 2,
        cover_letter="Looking to move from agency sales into B2B SaaS.",
        resume_body="Sana Qureshi — Agency sales, 3y, moving to SaaS.",
        tag_names=("overqualified",),
        history_moves=[("Reviewing", 1)],
    )
    add_application(
        "Nikhil Das", "nikhil.das@example.com", "+91-00000-00009", account_exec,
        "Rejected", 15,
        resume_body="Nikhil Das — Entry-level sales, 6mo.",
        history_moves=[("Reviewing", 13), ("Rejected", 12)],
        note="Too early-career for this role; worth keeping on file for an SDR opening if one comes up.",
    )

    # Same person, two applications — demonstrates the applicant/application split.
    devika = db.execute(
        __import__("sqlalchemy").select(models.Applicant).where(models.Applicant.email == "devika.shenoy@example.com")
    ).scalar_one()
    second_resume = "devika_shenoy_ae_resume.txt"
    make_resume(second_resume, "Devika Shenoy — same person, also exploring sales roles.")
    db.add(models.Application(
        applicant_id=devika.id,
        job_id=account_exec.id,
        resume_filename=second_resume,
        cover_letter="Also interested in the AE role in case the engineering fit isn't right.",
        applied_at=days_ago(1),
        current_stage_id=stage_lookup[("sales", "Applied")].id,
    ))

    db.commit()
    db.close()
    print("Seeded: 2 jobs, 7 pipeline stages per track, 9 applications across 8 applicants.")


if __name__ == "__main__":
    run()
