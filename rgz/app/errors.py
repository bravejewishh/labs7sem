class AppError(Exception):
    def __init__(self, code, detail, status_code):
        self.code = code
        self.detail = detail
        self.status_code = status_code


class NotFoundError(AppError):
    def __init__(self, detail="Сущность не найдена"):
        super().__init__("not_found", detail, 404)


class ForbiddenError(AppError):
    def __init__(self, detail="Роль не имеет права на действие"):
        super().__init__("forbidden", detail, 403)


class ConflictError(AppError):
    def __init__(self, detail="Действие недопустимо в текущем состоянии"):
        super().__init__("conflict", detail, 409)


class ValidationError(AppError):
    def __init__(self, detail="Не выполнено условие перехода или неверные данные"):
        super().__init__("unprocessable", detail, 422)