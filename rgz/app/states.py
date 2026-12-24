from datetime import datetime

from app.errors import ConflictError, ForbiddenError, ValidationError


class ActionSpec:
    def __init__(self, roles, to_status, condition=None, handler=None):
        self.roles = roles
        self.to_status = to_status
        self.condition = condition
        self.handler = handler


class State:
    code = ""
    actions = {}

    def perform(self, entity, action, role):
        spec = self.actions.get(action)
        if spec is None:
            raise ConflictError(f"Действие '{action}' недопустимо в состоянии '{self.code}'")
        if role not in spec.roles:
            raise ForbiddenError(f"Роль '{role}' не имеет права на действие '{action}'")
        if spec.condition is not None and not spec.condition(entity):
            raise ValidationError(f"Не выполнено условие перехода для действия '{action}'")
        if spec.handler is not None:
            spec.handler(entity)
        return spec.to_status


class NewState(State):
    code = "new"
    actions = {
        "request_revision": ActionSpec(
            roles={"secretary"}, to_status="on_revision",
            condition=lambda e: e.documents_complete is False,
            handler=lambda e: setattr(e, "sent_at", datetime.utcnow()),
        ),
        "register": ActionSpec(
            roles={"secretary"}, to_status="registered",
            condition=lambda e: e.documents_complete is True,
        ),
        "cancel": ActionSpec(roles={"applicant"}, to_status="cancelled"),
    }


class OnRevisionState(State):
    code = "on_revision"
    actions = {
        "resubmit": ActionSpec(roles={"applicant"}, to_status="new"),
        "cancel_by_timeout": ActionSpec(roles={"system"}, to_status="cancelled"),
        "cancel": ActionSpec(roles={"applicant"}, to_status="cancelled"),
    }


class RegisteredState(State):
    code = "registered"
    actions = {
        "start_review": ActionSpec(roles={"system"}, to_status="under_review"),
        "expire": ActionSpec(roles={"system"}, to_status="expired"),
        "cancel": ActionSpec(roles={"applicant"}, to_status="cancelled"),
    }


class UnderReviewState(State):
    code = "under_review"
    actions = {
        "check_grade": ActionSpec(
            roles={"commission"}, to_status="under_review",
            condition=lambda e: e.grade_checked is False,
            handler=lambda e: setattr(e, "grade_checked", True),
        ),
        "check_achievements": ActionSpec(
            roles={"commission"}, to_status="under_review",
            condition=lambda e: e.achievements_checked is False,
            handler=lambda e: setattr(e, "achievements_checked", True),
        ),
        "finalize_review": ActionSpec(
            roles={"system"}, to_status="approved",
            condition=lambda e: e.grade_checked is True
            and e.achievements_checked is True
            and e.total_score is not None
            and e.total_score >= e.threshold,
        ),
    }


class ApprovedState(State):
    code = "approved"
    actions = {}


class RejectedState(State):
    code = "rejected"
    actions = {}


class CancelledState(State):
    code = "cancelled"
    actions = {}


class ExpiredState(State):
    code = "expired"
    actions = {}


STATES = {
    cls.code: cls()
    for cls in [
        NewState, OnRevisionState, RegisteredState, UnderReviewState,
        ApprovedState, RejectedState, CancelledState, ExpiredState,
    ]
}


def get_state(status):
    state = STATES.get(status)
    if state is None:
        raise ValidationError(f"Неизвестное состояние '{status}'")
    return state

    