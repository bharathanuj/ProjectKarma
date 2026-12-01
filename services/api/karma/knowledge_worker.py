"""Run as a single consumer of persisted Knowledge Base jobs."""

import logging
import time

from sqlalchemy import select, text
from sqlalchemy.pool import NullPool
from sqlalchemy import create_engine

from .config import settings
from .db import SessionLocal
from .knowledge import ingest_job
from .knowledge_processing import IndicTranslator
from .models import KnowledgeJob

LOG = logging.getLogger(__name__)
LOCK_ID = 1972684314


def main():
    if not settings.database_url.startswith('postgresql'):
        raise SystemExit('Use a PostgreSQL direct or session-pooler URL for the Knowledge Base worker.')
    logging.basicConfig(level=logging.INFO)
    # Keep a dedicated physical session for the advisory lock. Closing it
    # releases the lock even if the worker stops with a RUNNING job.
    lock_engine = create_engine(settings.database_url, poolclass=NullPool, isolation_level='AUTOCOMMIT')
    translator = IndicTranslator()
    with lock_engine.connect() as connection:
        if not connection.scalar(text('SELECT pg_try_advisory_lock(:id)'), {'id': LOCK_ID}):
            raise SystemExit('A Knowledge Base worker is already running.')
        LOG.info('Knowledge Base worker online')
        while True:
            connection.execute(text('SELECT 1'))
            with SessionLocal() as db:
                job_id = db.scalar(select(KnowledgeJob.id).where(
                    KnowledgeJob.status.in_(['QUEUED', 'RUNNING']),
                    KnowledgeJob.summary['local_worker'].as_boolean().is_(True),
                ).order_by(KnowledgeJob.status.desc(), KnowledgeJob.id).limit(1))
            if job_id:
                ingest_job(job_id, translator)
            else:
                time.sleep(5)


if __name__ == '__main__':
    main()
