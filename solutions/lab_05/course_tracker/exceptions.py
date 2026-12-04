"""Иерархия исключений предметной области CourseTracker."""


class CourseTrackerError(Exception):
    """Базовое исключение приложения CourseTracker."""


class ValidationError(CourseTrackerError):
    """Нарушение инвариантов или некорректные входные данные."""


class DuplicateError(CourseTrackerError):
    """Попытка повторно зарегистрировать существующий идентификатор."""


class NotFoundError(CourseTrackerError):
    """Запрошенная сущность (студент, работа или попытка) не найдена."""


class StorageError(CourseTrackerError):
    """Ошибка чтения, записи или сериализации файлов данных."""
