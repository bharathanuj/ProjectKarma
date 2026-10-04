from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from .config import settings
engine=create_engine(settings.database_url, pool_pre_ping=True, **({'connect_args':{'check_same_thread':False}} if settings.database_url.startswith('sqlite') else {}))
SessionLocal=sessionmaker(engine,expire_on_commit=False)
def db_session():
    with SessionLocal() as db: yield db
