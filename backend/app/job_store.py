"""A single temporary job registration under the database's inference gate."""
from contextlib import contextmanager
from fastapi import HTTPException
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from backend.app.inference_gate import lock_engine


CREATE = """CREATE TABLE IF NOT EXISTS inference_control (
    slot smallint PRIMARY KEY CHECK (slot = 1),
    job_id uuid NOT NULL,
    owner_pid integer NOT NULL,
    cancelled boolean NOT NULL DEFAULT false
)"""


class Registration:
    def __init__(self, connection, job_id):
        self.connection = connection
        self.params = {"id": job_id}

    def publish(self, stage, count, total):
        with self.connection.begin():
            self.connection.execute(text("""
                UPDATE inference_control SET progress=jsonb_build_object(
                    'stage', CAST(:stage AS text), 'passed', CAST(:n AS integer), 'total', CAST(:total AS integer))
                WHERE slot=1 AND job_id=:id
            """), dict(self.params, stage=stage, n=count, total=total))

    def check(self, seal=False):
        # DELETE and UPDATE compete for the same row lock. Only cancellation
        # acknowledged before this delete can prevent the final commit.
        statement = ("DELETE FROM inference_control WHERE slot=1 AND job_id=:id RETURNING cancelled"
                     if seal else "SELECT cancelled FROM inference_control WHERE slot=1 AND job_id=:id")
        try:
            with self.connection.begin():
                return self.connection.execute(text(statement), self.params).scalar_one()
        except SQLAlchemyError as exc:
            raise HTTPException(503, "Lost inference coordination.") from exc


@contextmanager
def register(connection, job):
    if connection is None or job is None or job.job_id is None:
        yield
        return
    registration = Registration(connection, job.job_id)
    try:
        with connection.begin():
            if not connection.execute(text("SELECT to_regclass('inference_control')")).scalar():
                connection.execute(text(CREATE))
            if not connection.execute(text("""SELECT 1 FROM pg_attribute
                    WHERE attrelid='inference_control'::regclass AND attname='progress' AND NOT attisdropped""")).scalar():
                connection.execute(text("ALTER TABLE inference_control ADD COLUMN IF NOT EXISTS progress jsonb"))
            # The advisory lock excludes live owners. Replace a crashed worker's row.
            connection.execute(text("""
                INSERT INTO inference_control (slot,job_id,owner_pid)
                VALUES (1,:id,pg_backend_pid())
                ON CONFLICT(slot) DO UPDATE SET job_id=excluded.job_id,
                    owner_pid=excluded.owner_pid,cancelled=false,progress=NULL
            """), registration.params)
    except SQLAlchemyError as exc:
        raise HTTPException(503, "Could not register inference.") from exc
    job.registration = registration
    try:
        yield
    finally:
        job.registration = None
        if not job.sealed:
            with connection.begin():
                connection.execute(text("DELETE FROM inference_control WHERE slot=1 AND job_id=:id"),
                                   registration.params)


def request_stop(job_id):
    try:
        with lock_engine.begin() as connection:
            if not connection.execute(text("SELECT to_regclass('inference_control')")).scalar():
                return False
            return connection.execute(text("""
                UPDATE inference_control SET cancelled=true
                WHERE slot=1 AND job_id=:id AND owner_pid IN (SELECT pid FROM pg_stat_activity)
                RETURNING true
            """), {"id": job_id}).scalar() is True
    except SQLAlchemyError as exc:
        raise HTTPException(503, "Cancellation service unavailable.") from exc
