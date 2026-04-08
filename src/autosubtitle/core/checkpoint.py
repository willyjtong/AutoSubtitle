"""
SQLite-backed checkpoint system.
Tracks per-job state so long jobs can resume after a crash.
"""
import json
from datetime import datetime
from pathlib import Path
from sqlalchemy import create_engine, Column, String, Integer, Text, DateTime
from sqlalchemy.orm import DeclarativeBase, Session

from autosubtitle.config import DB_PATH


class Base(DeclarativeBase):
    pass


class Job(Base):
    __tablename__ = "jobs"

    id = Column(String, primary_key=True)          # UUID
    video_path = Column(String, nullable=False)
    status = Column(String, default="pending")      # pending|extracting|transcribing|translating|encoding|done|failed
    whisper_model = Column(String)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    transcription_json = Column(Text)               # JSON list of segments
    translation_json = Column(Text)                 # JSON list of translated segments
    last_chunk = Column(Integer, default=0)         # last successfully processed chunk index
    error_message = Column(Text)


_engine = create_engine(f"sqlite:///{DB_PATH}", echo=False)
Base.metadata.create_all(_engine)


def get_session() -> Session:
    return Session(_engine)


def create_job(job_id: str, video_path: str, whisper_model: str) -> Job:
    with get_session() as session:
        job = Job(id=job_id, video_path=video_path, whisper_model=whisper_model)
        session.add(job)
        session.commit()
    return job


def get_job(job_id: str) -> Job | None:
    with get_session() as session:
        return session.get(Job, job_id)


def update_job(job_id: str, **kwargs) -> None:
    with get_session() as session:
        job = session.get(Job, job_id)
        if job:
            for k, v in kwargs.items():
                setattr(job, k, v)
            job.updated_at = datetime.utcnow()
            session.commit()


def save_transcription(job_id: str, segments: list[dict]) -> None:
    update_job(job_id, transcription_json=json.dumps(segments, ensure_ascii=False))


def load_transcription(job_id: str) -> list[dict] | None:
    job = get_job(job_id)
    if job and job.transcription_json:
        return json.loads(job.transcription_json)
    return None


def save_translation(job_id: str, segments: list[dict]) -> None:
    update_job(job_id, translation_json=json.dumps(segments, ensure_ascii=False))


def load_translation(job_id: str) -> list[dict] | None:
    job = get_job(job_id)
    if job and job.translation_json:
        return json.loads(job.translation_json)
    return None


def list_incomplete_jobs() -> list[Job]:
    with get_session() as session:
        return session.query(Job).filter(
            Job.status.notin_(["done", "failed"])
        ).all()
