"""Модели предметной области и итерационные представления CourseTracker."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

from course_tracker.exceptions import ValidationError


def _validate_identifier(value: str, label: str) -> str:
    """Проверяет, что идентификатор не пуст и не содержит пробельных символов."""
    if not isinstance(value, str) or not value or any(ch.isspace() for ch in value):
        raise ValidationError(f"{label} не может быть пустым или содержать пробелы.")
    return value


@dataclass
class Student:
    """Студент учебного курса."""

    student_id: str
    full_name: str
    group: str
    registered_at: date = field(default_factory=date.today)
    active: bool = True

    def __post_init__(self) -> None:
        """Проверяет и нормализует поля студента."""
        self.student_id = _validate_identifier(
            self.student_id, "Идентификатор студента"
        )
        self.full_name = (
            self.full_name.strip() if isinstance(self.full_name, str) else ""
        )
        if not self.full_name:
            raise ValidationError("Полное имя студента не может быть пустым.")
        self.group = self.group.strip() if isinstance(self.group, str) else ""
        if not self.group:
            raise ValidationError("Учебная группа не может быть пустой.")
        if isinstance(self.registered_at, str):
            try:
                self.registered_at = date.fromisoformat(self.registered_at)
            except ValueError as err:
                raise ValidationError(
                    f"Некорректная дата регистрации: {self.registered_at!r}."
                ) from err
