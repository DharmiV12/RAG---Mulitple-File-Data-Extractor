from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

DATABASE = "postgresql://postgres:0202@localhost:5432/doc_storage"

engine = create_engine(DATABASE, echo=False)

SessionLocal = sessionmaker(bind=engine, expire_on_commit=False, autoflush=False)

base = declarative_base()
