import os
from datetime import datetime, timezone
from typing import List, Optional
from uuid import UUID

from fastapi import FastAPI, Header, HTTPException, Query, Depends
from fastapi.responses import JSONResponse
from sqlalchemy import create_engine, select, func, desc
from sqlalchemy.orm import sessionmaker, Session

from app.models import Application, History
from app.schemas import (
    ApplicationCreate, ApplicationResponse, ActionResponse, 
    ActionRequest, HistoryResponse, ApplicationsListResponse
)
from app.actions import execute_action
from app.states import get_state
from app.errors import AppError

db_user = os.getenv('POSTGRES_USER', 'postgres')
db_password = os.getenv('POSTGRES_PASSWORD', '')
db_host = os.getenv('POSTGRES_HOST', 'db')
db_name = os.getenv('POSTGRES_DB', 'postgres')

database_url = f"postgresql://{db_user}:{db_password}@{db_host}:5432/{db_name}"
engine = create_engine(database_url)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

app = FastAPI()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

@app.exception_handler(AppError)
async def app_error_handler(request, exc: AppError):
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": exc.code, "detail": exc.detail}
    )

@app.get("/health")
def health_check(db: Session = Depends(get_db)):
    try:
        db.execute(select(1))
        return {"status": "ok", "db": "ok"}
    except Exception:
        return JSONResponse(status_code=503, content={"status": "error", "db": "error"})

@app.post("/api/v1/applications", status_code=201, response_model=ApplicationResponse)
def create_application(data: ApplicationCreate, db: Session = Depends(get_db)):
    count = db.query(func.count(Application.id)).scalar()
    number = f"APP-{count + 1:05d}"
    
    entity = Application(
        number=number,
        status="new",
        applicant_name=data.applicant_name,
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc)
    )
    db.add(entity)
    db.flush()
    
    history = History(
        entity_id=entity.id,
        action="create",
        from_status=None,
        to_status="new",
        actor_role="system",
        actor="system",
        occurred_at=datetime.now(timezone.utc)
    )
    db.add(history)
    db.commit()
    db.refresh(entity)
    return entity

@app.get("/api/v1/applications/{entity_id}", response_model=ApplicationResponse)
def get_application(entity_id: UUID, db: Session = Depends(get_db)):
    entity = db.get(Application, entity_id)
    if not entity:
        raise HTTPException(status_code=404, detail="Сущность не найдена")
    return entity

@app.get("/api/v1/applications", response_model=ApplicationsListResponse)
def list_applications(
    status: Optional[List[str]] = Query(None),
    created_from: Optional[datetime] = None,
    created_to: Optional[datetime] = None,
    applicant_name: Optional[str] = None,
    limit: int = Query(100, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db)
):
    query = select(Application)
    count_query = select(func.count(Application.id))
    
    if status:
        query = query.where(Application.status.in_(status))
        count_query = count_query.where(Application.status.in_(status))
    if created_from:
        query = query.where(Application.created_at >= created_from)
        count_query = count_query.where(Application.created_at >= created_from)
    if created_to:
        query = query.where(Application.created_at <= created_to)
        count_query = count_query.where(Application.created_at <= created_to)
    if applicant_name:
        query = query.where(Application.applicant_name == applicant_name)
        count_query = count_query.where(Application.applicant_name == applicant_name)
        
    total = db.execute(count_query).scalar()
    query = query.order_by(desc(Application.created_at)).limit(limit).offset(offset)
    items = db.execute(query).scalars().all()
    
    return {"items": items, "total": total}

@app.get("/api/v1/applications/{entity_id}/actions", response_model=List[ActionResponse])
def get_actions(entity_id: UUID, x_role: str = Header(...), db: Session = Depends(get_db)):
    entity = db.get(Application, entity_id)
    if not entity:
        raise HTTPException(status_code=404, detail="Сущность не найдена")
    
    state = get_state(entity.status)
    actions = []
    for action_code, spec in state.actions.items():
        if x_role in spec.roles:
            actions.append({"action": action_code, "roles": list(spec.roles)})
    return actions

@app.post("/api/v1/applications/{entity_id}/actions/{action}", response_model=ApplicationResponse)
def perform_action(
    entity_id: UUID, 
    action: str, 
    data: ActionRequest, 
    x_role: str = Header(...), 
    x_actor: str = Header(...),
    db: Session = Depends(get_db)
):
    entity = db.get(Application, entity_id)
    if not entity:
        raise HTTPException(status_code=404, detail="Сущность не найдена")
        
    if data.documents_complete is not None:
        entity.documents_complete = data.documents_complete
    if data.total_score is not None:
        entity.total_score = data.total_score
        
    return execute_action(db, entity, action, x_role, x_actor, data.comment)

@app.get("/api/v1/applications/{entity_id}/history", response_model=List[HistoryResponse])
def get_history(entity_id: UUID, db: Session = Depends(get_db)):
    entity = db.get(Application, entity_id)
    if not entity:
        raise HTTPException(status_code=404, detail="Сущность не найдена")
        
    history = db.query(History).filter(History.entity_id == entity_id).order_by(History.occurred_at).all()
    return history