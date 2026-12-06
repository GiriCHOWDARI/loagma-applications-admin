from pathlib import Path

from fastapi import FastAPI, Request, Depends, Form
from fastapi.responses import RedirectResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import Base, engine, get_db
from app import models

BASE_DIR = Path(__file__).resolve().parent
RESUME_DIR = BASE_DIR / "static" / "resumes"

Base.metadata.create_all(bind=engine)

app = FastAPI(title="Loagma — Applications Admin")
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")
templates = Jinja2Templates(directory=BASE_DIR / "templates")

# Hardcoded admin identity — login/signup explicitly out of scope per the brief.
CURRENT_ADMIN = "Hiring Team"


# ---------------------------------------------------------------- dashboard


def _parse_id(raw: str | None) -> int | None:
    """Coerce a query param to int, treating "" (an unselected <select>) as None.

    FastAPI/Pydantic parse ?job_id= as an *empty string*, not a missing
    param, so declaring these as `int | None` rejects that with a 422 the
    moment any filter is cleared back to "All ...". Every filter is
    submitted together from one <form>, so this hits as soon as one
    dropdown is reset while another still has a value, or while the
    search box is used on its own.
    """
    if raw is None or raw == "":
        return None
    return int(raw)


@app.get("/")
def dashboard(
    request: Request,
    db: Session = Depends(get_db),
    job_id: str | None = None,
    stage_id: str | None = None,
    tag_id: str | None = None,
    q: str | None = None,
):
    job_id = _parse_id(job_id)
    stage_id = _parse_id(stage_id)
    tag_id = _parse_id(tag_id)

    query = select(models.Application)

    if job_id:
        query = query.where(models.Application.job_id == job_id)
    if stage_id:
        query = query.where(models.Application.current_stage_id == stage_id)
    if tag_id:
        query = query.join(models.Application.tags).where(models.Tag.id == tag_id)
    if q:
        needle = f"%{q.strip()}%"
        query = query.join(models.Application.applicant).where(
            (models.Applicant.name.ilike(needle))
            | (models.Applicant.email.ilike(needle))
        )

    applications = (
        db.execute(query.order_by(models.Application.applied_at.desc()))
        .scalars()
        .unique()
        .all()
    )

    jobs = db.execute(select(models.Job)).scalars().all()
    stages = db.execute(select(models.Stage).order_by(models.Stage.order)).scalars().all()
    tags = db.execute(select(models.Tag).order_by(models.Tag.name)).scalars().all()

    return templates.TemplateResponse(
        request,
        "index.html",
        {
            "applications": applications,
            "jobs": jobs,
            "stages": stages,
            "tags": tags,
            "filters": {
                "job_id": job_id,
                "stage_id": stage_id,
                "tag_id": tag_id,
                "q": q or "",
            },
        },
    )


# ------------------------------------------------------------- application


@app.get("/applications/{application_id}")
def application_detail(application_id: int, request: Request, db: Session = Depends(get_db)):
    application = db.get(models.Application, application_id)
    track_stages = (
        db.execute(
            select(models.Stage)
            .where(models.Stage.track == application.job.track)
            .order_by(models.Stage.order)
        )
        .scalars()
        .all()
    )
    all_tags = db.execute(select(models.Tag).order_by(models.Tag.name)).scalars().all()

    return templates.TemplateResponse(
        request,
        "detail.html",
        {
            "application": application,
            "track_stages": track_stages,
            "all_tags": all_tags,
        },
    )


@app.post("/applications/{application_id}/stage")
def move_stage(application_id: int, to_stage_id: int = Form(...), db: Session = Depends(get_db)):
    application = db.get(models.Application, application_id)
    if to_stage_id != application.current_stage_id:
        db.add(
            models.StageHistory(
                application_id=application.id,
                from_stage_id=application.current_stage_id,
                to_stage_id=to_stage_id,
                changed_by=CURRENT_ADMIN,
            )
        )
        application.current_stage_id = to_stage_id
        db.commit()
    return RedirectResponse(f"/applications/{application_id}", status_code=303)


@app.post("/applications/{application_id}/notes")
def add_note(application_id: int, body: str = Form(...), db: Session = Depends(get_db)):
    if body.strip():
        db.add(
            models.Note(
                application_id=application_id, body=body.strip(), author=CURRENT_ADMIN
            )
        )
        db.commit()
    return RedirectResponse(f"/applications/{application_id}", status_code=303)


@app.post("/applications/{application_id}/tags")
def add_tag(application_id: int, tag_name: str = Form(...), db: Session = Depends(get_db)):
    tag_name = tag_name.strip()
    if tag_name:
        tag = db.execute(
            select(models.Tag).where(models.Tag.name == tag_name)
        ).scalar_one_or_none()
        if tag is None:
            tag = models.Tag(name=tag_name)
            db.add(tag)
            db.flush()
        application = db.get(models.Application, application_id)
        if tag not in application.tags:
            application.tags.append(tag)
        db.commit()
    return RedirectResponse(f"/applications/{application_id}", status_code=303)


@app.post("/applications/{application_id}/tags/{tag_id}/remove")
def remove_tag(application_id: int, tag_id: int, db: Session = Depends(get_db)):
    application = db.get(models.Application, application_id)
    tag = db.get(models.Tag, tag_id)
    if tag in application.tags:
        application.tags.remove(tag)
        db.commit()
    return RedirectResponse(f"/applications/{application_id}", status_code=303)


@app.get("/resume/{application_id}")
def download_resume(application_id: int, db: Session = Depends(get_db)):
    application = db.get(models.Application, application_id)
    path = RESUME_DIR / application.resume_filename
    return FileResponse(path, filename=application.resume_filename)
