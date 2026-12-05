"""
Data model.

Design note (see ASSUMPTIONS.md for the full reasoning): the public form
captures one *submission* (name, email, phone, resume, cover letter, job
applied to), but a real applicant can submit more than once over time —
reapply for a different role, or the same role in a later hiring round.
So "applicant" (the person) and "application" (one submission, tied to one
job) are modeled as two separate tables, joined by email at intake. Every
admin-side table (notes, tags, stage history) hangs off Application, not
Applicant, because the admin's unit of work is "this submission for this
job" — a person with two applications can be in different stages on each.

Stage pipelines are scoped per job "track" (engineering vs sales) rather
than being global, since the brief explicitly calls out that different
jobs need different stages.
"""

from datetime import datetime, timezone

from sqlalchemy import (
    ForeignKey,
    String,
    Text,
    DateTime,
    UniqueConstraint,
    Table,
    Column,
    Integer,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


# Many-to-many: an application can carry several tags, a tag can be used
# on many applications.
application_tags = Table(
    "application_tags",
    Base.metadata,
    Column("application_id", ForeignKey("applications.id"), primary_key=True),
    Column("tag_id", ForeignKey("tags.id"), primary_key=True),
)


class Applicant(Base):
    """A person. Identity is deduplicated by email at intake time."""

    __tablename__ = "applicants"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    email: Mapped[str] = mapped_column(String(200), unique=True, index=True)
    phone: Mapped[str] = mapped_column(String(50))

    applications: Mapped[list["Application"]] = relationship(
        back_populates="applicant", order_by="Application.applied_at.desc()"
    )


class Job(Base):
    """A role the public form lets people apply to."""

    __tablename__ = "jobs"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    # Which stage pipeline this job uses. Free-text on purpose rather than
    # an enum, so Loagma can add a new track later without a migration —
    # see ASSUMPTIONS.md.
    track: Mapped[str] = mapped_column(String(50))

    applications: Mapped[list["Application"]] = relationship(back_populates="job")
    stages: Mapped[list["Stage"]] = relationship(
        "Stage",
        primaryjoin="foreign(Stage.track) == Job.track",
        viewonly=True,
        order_by="Stage.order",
    )


class Stage(Base):
    """One step in a track's pipeline, e.g. engineering: Applied -> ... ->
    Hired. Scoped by `track`, not by job, so every job on the same track
    shares one pipeline definition."""

    __tablename__ = "stages"
    __table_args__ = (UniqueConstraint("track", "name", name="uq_stage_track_name"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    track: Mapped[str] = mapped_column(String(50), index=True)
    name: Mapped[str] = mapped_column(String(100))
    order: Mapped[int] = mapped_column(Integer)
    is_terminal: Mapped[bool] = mapped_column(default=False)  # Hired / Rejected


class Application(Base):
    """One submission through the public form: one applicant, one job."""

    __tablename__ = "applications"

    id: Mapped[int] = mapped_column(primary_key=True)
    applicant_id: Mapped[int] = mapped_column(ForeignKey("applicants.id"), index=True)
    job_id: Mapped[int] = mapped_column(ForeignKey("jobs.id"), index=True)

    resume_filename: Mapped[str] = mapped_column(String(300))
    cover_letter: Mapped[str | None] = mapped_column(Text, nullable=True)
    applied_at: Mapped[datetime] = mapped_column(DateTime, default=now_utc)

    current_stage_id: Mapped[int] = mapped_column(ForeignKey("stages.id"))

    applicant: Mapped["Applicant"] = relationship(back_populates="applications")
    job: Mapped["Job"] = relationship(back_populates="applications")
    current_stage: Mapped["Stage"] = relationship(foreign_keys=[current_stage_id])

    history: Mapped[list["StageHistory"]] = relationship(
        back_populates="application",
        order_by="StageHistory.changed_at",
        cascade="all, delete-orphan",
    )
    notes: Mapped[list["Note"]] = relationship(
        back_populates="application",
        order_by="Note.created_at.desc()",
        cascade="all, delete-orphan",
    )
    tags: Mapped[list["Tag"]] = relationship(
        secondary=application_tags, back_populates="applications"
    )


class StageHistory(Base):
    """Audit trail: every stage move an application has ever made."""

    __tablename__ = "stage_history"

    id: Mapped[int] = mapped_column(primary_key=True)
    application_id: Mapped[int] = mapped_column(
        ForeignKey("applications.id"), index=True
    )
    from_stage_id: Mapped[int | None] = mapped_column(
        ForeignKey("stages.id"), nullable=True
    )
    to_stage_id: Mapped[int] = mapped_column(ForeignKey("stages.id"))
    changed_at: Mapped[datetime] = mapped_column(DateTime, default=now_utc)
    changed_by: Mapped[str] = mapped_column(String(100), default="Hiring Team")

    application: Mapped["Application"] = relationship(back_populates="history")
    from_stage: Mapped["Stage | None"] = relationship(foreign_keys=[from_stage_id])
    to_stage: Mapped["Stage"] = relationship(foreign_keys=[to_stage_id])


class Note(Base):
    """Internal note on an application. Not visible to the applicant."""

    __tablename__ = "notes"

    id: Mapped[int] = mapped_column(primary_key=True)
    application_id: Mapped[int] = mapped_column(
        ForeignKey("applications.id"), index=True
    )
    body: Mapped[str] = mapped_column(Text)
    author: Mapped[str] = mapped_column(String(100), default="Hiring Team")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now_utc)

    application: Mapped["Application"] = relationship(back_populates="notes")


class Tag(Base):
    __tablename__ = "tags"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(50), unique=True)
    color: Mapped[str] = mapped_column(String(20), default="#6b7280")

    applications: Mapped[list["Application"]] = relationship(
        secondary=application_tags, back_populates="tags"
    )
