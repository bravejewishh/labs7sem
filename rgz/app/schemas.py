from datetime import datetime
from decimal import Decimal
from typing import List, Optional
from pydantic import BaseModel
from uuid import UUID

class ApplicationCreate(BaseModel):
    applicant_name: str

class ApplicationResponse(BaseModel):
    id: UUID
    number: str
    status: str
    created_at: datetime
    updated_at: datetime
    applicant_name: str
    documents_complete: bool
    sent_at: Optional[datetime]
    grade_checked: bool
    achievements_checked: bool
    total_score: Optional[Decimal]
    threshold: Decimal

    class Config:
        from_attributes = True

class ActionResponse(BaseModel):
    action: str
    roles: List[str]

class ActionRequest(BaseModel):
    comment: Optional[str] = None
    documents_complete: Optional[bool] = None
    total_score: Optional[Decimal] = None

class HistoryResponse(BaseModel):
    id: UUID
    action: str
    from_status: Optional[str]
    to_status: str
    actor_role: str
    actor: str
    comment: Optional[str]
    occurred_at: datetime

    class Config:
        from_attributes = True

class ApplicationsListResponse(BaseModel):
    items: List[ApplicationResponse]
    total: int