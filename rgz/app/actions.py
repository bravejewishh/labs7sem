from datetime import datetime

from app.errors import ValidationError
from app.models import History
from app.states import get_state


def execute_action(db, entity, action, role, actor, comment):
    state = get_state(entity.status)
    from_status = entity.status

    if action == "finalize_review" and state.code == "under_review":
        if not (entity.grade_checked and entity.achievements_checked):
            raise ValidationError("Не все параллельные ветви завершены")
        if entity.total_score is None:
            raise ValidationError("Итоговый балл не заполнен")
        to_status = "approved" if entity.total_score >= entity.threshold else "rejected"
    else:
        to_status = state.perform(entity, action, role)

    entity.status = to_status
    entity.updated_at = datetime.utcnow()

    record = History(
        entity_id=entity.id,
        action=action,
        from_status=from_status,
        to_status=to_status,
        actor_role=role,
        actor=actor,
        comment=comment,
        occurred_at=datetime.utcnow(),
    )
    db.add(record)
    db.commit()
    db.refresh(entity)
    return entity