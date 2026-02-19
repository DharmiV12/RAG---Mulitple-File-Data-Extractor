
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
import enum
from sqlalchemy import Column, DateTime, String, Enum, ForeignKey, Integer
from sqlalchemy.sql import func
from databse import engine

class Base(DeclarativeBase):
    pass

class TimeStemp(Base):
    __abstract__ = True

    created_at = Column(DateTime(timezone=True), server_default=func.now())

    updated_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

class Status(enum.Enum):
    IN_PROGRESS = 'In-Progress'
    COMPLETED = 'Completed'
    FAILED = 'Failed'

class DocType(enum.Enum):
    PDF = 'pdf'
    IMAGE = 'image'

class Instance(TimeStemp, Base):
    __tablename__ = "Instance"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)
    status = Column(Enum(Status))
    no_of_docs: Mapped[int] = mapped_column(Integer, nullable=False)

class Documents(TimeStemp, Base):
    __tablename__ = "Documents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    instance_id: Mapped[int] = mapped_column(Integer, ForeignKey("Instance.id"))
    doc_type = Column(Enum(DocType))
    status = Column(Enum(Status))

Base.metadata.create_all(bind=engine)