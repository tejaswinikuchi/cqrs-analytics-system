import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base

READ_DATABASE_URL = os.getenv("READ_DATABASE_URL")

engine = create_engine(READ_DATABASE_URL)
SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)

Base = declarative_base()