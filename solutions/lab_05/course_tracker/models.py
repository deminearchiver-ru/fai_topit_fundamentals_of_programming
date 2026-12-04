"""Модели предметной области и итерационные представления CourseTracker."""

from __future__ import annotations

from collections.abc import Iterable, Iterator
import copy
from dataclasses import InitVar, dataclass, field
from datetime import date, datetime

from course_tracker.exceptions import ValidationError

VALID_STATUSES: frozenset[str] = frozenset({"submitted", "accepted", "rejected"})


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


@dataclass
class LabWork:
    """Лабораторная работа учебного курса."""

    lab_id: str
    title: str
    max_score: float
    deadline: date
    tags: set[str] = field(default_factory=set)
    description: str = ""

    def __post_init__(self) -> None:
        """Проверяет инварианты лабораторной работы и нормализует теги."""
        self.lab_id = _validate_identifier(
            self.lab_id, "Идентификатор лабораторной работы"
        )
        self.title = self.title.strip() if isinstance(self.title, str) else ""
        if not self.title:
            raise ValidationError("Название лабораторной работы не может быть пустым.")
        if isinstance(self.max_score, bool) or self.max_score <= 0:
            raise ValidationError(
                "Максимальный результат должен быть положительным числом."
            )
        self.max_score = float(self.max_score)

        if isinstance(self.deadline, str):
            try:
                self.deadline = date.fromisoformat(self.deadline)
            except ValueError as err:
                raise ValidationError(
                    f"Некорректная дата дедлайна: {self.deadline!r}."
                ) from err
        elif isinstance(self.deadline, datetime):
            self.deadline = self.deadline.date()
        elif not isinstance(self.deadline, date):
            raise ValidationError(
                "Дата окончания приема должна быть объектом date или строкой YYYY-MM-DD."
            )

        normalized_tags: set[str] = set()
        for raw_tag in self.tags:
            cleaned = raw_tag.strip().lower() if isinstance(raw_tag, str) else ""
            if not cleaned:
                raise ValidationError("Теги не могут содержать пустые значения.")
            normalized_tags.add(cleaned)
        self.tags = normalized_tags
        self.description = (
            self.description.strip() if isinstance(self.description, str) else ""
        )


@dataclass
class Submission:
    """Попытка сдачи лабораторной работы."""

    student_id: str
    laboratory_id: str
    attempt: int
    score: float
    comment: str = ""
    status: str = "submitted"
    submitted_at: datetime = field(default_factory=datetime.now)
    max_score: InitVar[float] = 100.0

    def __post_init__(self, max_score: float) -> None:
        """Проверяет инварианты попытки сдачи."""
        self.student_id = _validate_identifier(
            self.student_id, "Идентификатор студента"
        )
        self.laboratory_id = _validate_identifier(
            self.laboratory_id, "Идентификатор лабораторной работы"
        )
        if (
            isinstance(self.attempt, bool)
            or not isinstance(self.attempt, int)
            or self.attempt <= 0
        ):
            raise ValidationError(
                "Номер попытки должен быть положительным целым числом."
            )
        if isinstance(max_score, bool) or max_score <= 0:
            raise ValidationError("Максимальный результат должен быть положительным.")
        if isinstance(self.score, bool) or not 0.0 <= self.score <= max_score:
            raise ValidationError(
                f"Результат должен находиться в диапазоне от 0 до {max_score:g}."
            )
        self.score = float(self.score)
        if self.status not in VALID_STATUSES:
            raise ValidationError(f"Недопустимый статус попытки: {self.status!r}.")
        if isinstance(self.submitted_at, str):
            try:
                self.submitted_at = datetime.fromisoformat(self.submitted_at)
            except ValueError as err:
                raise ValidationError(
                    f"Некорректные дата и время сдачи: {self.submitted_at!r}."
                ) from err
        self.comment = self.comment.strip() if isinstance(self.comment, str) else ""


class SubmissionHistory:
    """Многократно обходимое ленивое представление истории попыток сдачи."""

    def __init__(
        self,
        submissions: Iterable[Submission],
        student_id: str | None = None,
        lab_id: str | None = None,
    ) -> None:
        """Сохраняет неизменяемую ссылку на записи и параметры фильтрации."""
        self._submissions = tuple(submissions)
        self._student_id = student_id
        self._lab_id = lab_id

    def __iter__(self) -> Iterator[Submission]:
        """Создает независимый генератор отфильтрованных попыток сдачи."""
        for item in self._submissions:
            if self._student_id is not None and item.student_id != self._student_id:
                continue
            if self._lab_id is not None and item.laboratory_id != self._lab_id:
                continue
            yield item

    def __len__(self) -> int:
        """Возвращает число попыток в отфильтрованной истории."""
        return sum(1 for _ in self)


class Course:
    """Контейнер состояния учебного курса: студенты, лабораторные работы и попытки."""

    def __init__(self) -> None:
        """Инициализирует пустое состояние курса."""
        self.students: dict[str, Student] = {}
        self.labs: dict[str, LabWork] = {}
        self.submissions: list[Submission] = []

    def __len__(self) -> int:
        """Возвращает количество зарегистрированных студентов."""
        return len(self.students)

    def __contains__(self, student_id: object) -> bool:
        """Проверяет, зарегистрирован ли студент с данным идентификатором."""
        return student_id in self.students

    def __iter__(self) -> Iterator[Student]:
        """Позволяет многократно и независимо обходить студентов курса."""
        return iter(self.students.values())

    def iter_submissions(
        self,
        student_id: str | None = None,
        lab_id: str | None = None,
    ) -> Iterator[Submission]:
        """Лениво перебирает попытки сдачи с опциональной фильтрацией."""
        for item in self.submissions:
            if student_id is not None and item.student_id != student_id:
                continue
            if lab_id is not None and item.laboratory_id != lab_id:
                continue
            yield item

    def clone(self) -> Course:
        """Создает глубокую независимую копию состояния курса."""
        return copy.deepcopy(self)
