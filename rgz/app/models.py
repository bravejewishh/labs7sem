import uuid
from datetime import datetime
from sqlalchemy import Column, String, Boolean, DateTime, Numeric, Text, CheckConstraint, Index, ForeignKey
from sqlalchemy import Uuid
from sqlalchemy.orm import declarative_base

Base = declarative_base()

class Application(Base):
    __tablename__ = 'applications'

    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    number = Column(String(50), unique=True, nullable=False)
    status = Column(String(50), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    applicant_name = Column(String(255), nullable=False)
    documents_complete = Column(Boolean, default=False, nullable=False)
    sent_at = Column(DateTime, nullable=True)
    grade_checked = Column(Boolean, default=False, nullable=False)
    achievements_checked = Column(Boolean, default=False, nullable=False)
    total_score = Column(Numeric(5, 2), nullable=True)
    threshold = Column(Numeric(5, 2), default=4.5, nullable=False)

    __table_args__ = (
        CheckConstraint(
            "status IN ('new', 'on_revision', 'registered', 'under_review', 'approved', 'rejected', 'cancelled', 'expired')", 
            name='check_status'
        ),
        Index('ix_applications_status', 'status'),
    )

class History(Base):
    __tablename__ = 'history'

    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    entity_id = Column(Uuid(as_uuid=True), ForeignKey('applications.id'), nullable=False)
    action = Column(String(100), nullable=False)
    from_status = Column(String(50), nullable=True)
    to_status = Column(String(50), nullable=False)
    actor_role = Column(String(100), nullable=False)
    actor = Column(String(255), nullable=False)
    comment = Column(Text, nullable=True)
    occurred_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    __table_args__ = (
        Index('ix_history_entity_id', 'entity_id'),
    )