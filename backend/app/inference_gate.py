"""PostgreSQL single-slot gate shared by API workers."""
import logging
from contextlib import contextmanager
from fastapi import HTTPException
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.pool import NullPool
from backend.app.config import settings
logger = logging.getLogger(__name__)
LOCK_KEY = 1378164067
lock_engine = create_engine(settings.database_url, poolclass=NullPool, connect_args={'connect_timeout': 3})

@contextmanager
def shared_inference_slot():
    connection = None
    try:
        connection = lock_engine.connect()
        acquired = connection.execute(text('SELECT pg_try_advisory_lock(:key)'), {'key': LOCK_KEY}).scalar_one()
        connection.commit()
    except SQLAlchemyError:
        connection and connection.close()
        logger.exception('Inference coordination unavailable')
        raise HTTPException(status_code=503, detail='Inference coordination unavailable.')
    if not acquired:
        connection.close()
        raise HTTPException(status_code=429, detail='Another inference request is already running.')
    try:
        yield connection
    finally:
        connection.close()
