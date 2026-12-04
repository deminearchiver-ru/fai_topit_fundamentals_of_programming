from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Callable, Iterable, Iterator
from datetime import datetime
from typing import TypeVar, overload

from task_4 import Course, Student, Submission

E = TypeVar("E", bound="CourseEvent")


class CourseEvent(ABC):
    """Абстрактное базовое событие учебного курса."""

    def __init__(self, timestamp: datetime | None = None) -> None:
        """Сохраняет время создания события."""
        self._timestamp = timestamp or datetime.now()

    @property
    def timestamp(self) -> datetime:
        """Возвращает время создания события."""
        return self._timestamp

    @property
    @abstractmethod
    def student_id(self) -> str:
        """Возвращает идентификатор студента, к которому относится событие."""

    @abstractmethod
    def describe(self) -> str:
        """Возвращает текстовое описание события для временной шкалы."""


class SubmissionEvent(CourseEvent):
    """Событие сдачи лабораторной работы на основе объекта Submission."""

    def __init__(
        self, submission: Submission, timestamp: datetime | None = None
    ) -> None:
        """Инициализирует событие сдачи объектом Submission."""
        super().__init__(timestamp)
        self.submission = submission

    @property
    def student_id(self) -> str:
        """Возвращает идентификатор студента из объекта сдачи."""
        return self.submission.student_id

    def describe(self) -> str:
        """Формирует описание сдачи лабораторной работы."""
        sub = self.submission
        return (
            f"[{self.timestamp:%Y-%m-%d %H:%M}] {self.student_id}: "
            f"сдача {sub.laboratory_id} (попытка {sub.attempt}, балл {sub.score:.1f})"
        )


class AttendanceEvent(CourseEvent):
    """Событие посещения учебного занятия."""

    def __init__(
        self,
        student_id: str,
        topic: str,
        present: bool = True,
        timestamp: datetime | None = None,
    ) -> None:
        """Инициализирует событие посещения занятия."""
        if not student_id.strip() or not topic.strip():
            raise ValueError(
                "Идентификатор студента и тема занятия не могут быть пустыми."
            )
        super().__init__(timestamp)
        self._student_id = student_id
        self.topic = topic.strip()
        self.present = present

    @property
    def student_id(self) -> str:
        """Возвращает идентификатор студента."""
        return self._student_id

    def describe(self) -> str:
        """Формирует описание посещения занятия."""
        status = "присутствовал" if self.present else "отсутствовал"
        return f"[{self.timestamp:%Y-%m-%d %H:%M}] {self.student_id}: занятие '{self.topic}' ({status})"


class CommentEvent(CourseEvent):
    """Событие текстовой обратной связи по работе студента."""

    def __init__(
        self,
        student_id: str,
        author: str,
        text: str,
        timestamp: datetime | None = None,
    ) -> None:
        """Инициализирует событие комментария."""
        if not student_id.strip() or not author.strip() or not text.strip():
            raise ValueError(
                "Идентификатор студента, автор и текст комментария не могут быть пустыми."
            )
        super().__init__(timestamp)
        self._student_id = student_id
        self.author = author.strip()
        self.text = text.strip()

    @property
    def student_id(self) -> str:
        """Возвращает идентификатор студента."""
        return self._student_id

    def describe(self) -> str:
        """Формирует описание комментария."""
        return f"[{self.timestamp:%Y-%m-%d %H:%M}] {self.student_id}: комментарий ({self.author}) — {self.text}"


class DeadlineEvent(CourseEvent):
    """Событие назначения или напоминания о дедлайне лабораторной работы."""

    def __init__(
        self,
        student_id: str,
        laboratory_id: str,
        due_date: datetime,
        timestamp: datetime | None = None,
    ) -> None:
        """Инициализирует событие дедлайна."""
        if not student_id.strip() or not laboratory_id.strip():
            raise ValueError(
                "Идентификатор студента и лабораторной работы не могут быть пустыми."
            )
        super().__init__(timestamp)
        self._student_id = student_id
        self.laboratory_id = laboratory_id.strip()
        self.due_date = due_date

    @property
    def student_id(self) -> str:
        """Возвращает идентификатор студента."""
        return self._student_id

    def describe(self) -> str:
        """Формирует описание дедлайна."""
        return (
            f"[{self.timestamp:%Y-%m-%d %H:%M}] {self.student_id}: "
            f"дедлайн {self.laboratory_id} до {self.due_date:%Y-%m-%d %H:%M}"
        )


class CourseJournal:
    """Журнал событий учебного курса с поддержкой индексации, срезов и ленивых выборок."""

    def __init__(self, events: Iterable[CourseEvent] = ()) -> None:
        """Создает журнал и добавляет начальные события в порядке поступления."""
        self._events: list[CourseEvent] = []
        for event in events:
            self.add(event)

    def add(self, event: CourseEvent) -> None:
        """Добавляет событие в конец журнала."""
        if not isinstance(event, CourseEvent):
            raise TypeError("В журнал можно добавлять только объекты CourseEvent.")
        self._events.append(event)

    def __len__(self) -> int:
        """Возвращает общее число событий в журнале."""
        return len(self._events)

    def __iter__(self) -> Iterator[CourseEvent]:
        """Позволяет обходить события в порядке добавления."""
        return iter(self._events)

    @overload
    def __getitem__(self, index: int) -> CourseEvent: ...

    @overload
    def __getitem__(self, index: slice) -> CourseJournal: ...

    def __getitem__(self, index: int | slice) -> CourseEvent | CourseJournal:
        """Возвращает событие по индексу или новый CourseJournal для среза."""
        if isinstance(index, slice):
            return CourseJournal(self._events[index])
        return self._events[index]

    def __str__(self) -> str:
        """Возвращает человекочитаемое описание журнала."""
        return f"Журнал курса: событий={len(self)}"

    def __repr__(self) -> str:
        """Возвращает отладочное представление журнала."""
        students = len({event.student_id for event in self._events})
        return f"CourseJournal(events={len(self)}, students={students})"

    def events_for_student(self, student_id: str) -> Iterator[CourseEvent]:
        """Лениво выдает события указанного студента."""
        for event in self._events:
            if event.student_id == student_id:
                yield event

    def events_by_type(self, event_type: type[E]) -> Iterator[E]:
        """Лениво выдает события указанного типа."""
        for event in self._events:
            if isinstance(event, event_type):
                yield event

    def summary(self) -> dict[str, object]:
        """Возвращает агрегированную сводку без раскрытия внутреннего списка событий."""
        by_type: dict[str, int] = {}
        students: set[str] = set()
        for event in self._events:
            type_name = type(event).__name__
            by_type[type_name] = by_type.get(type_name, 0) + 1
            students.add(event.student_id)
        return {
            "total_events": len(self._events),
            "unique_students": len(students),
            "by_type": by_type,
        }


def render_timeline(events: Iterable[CourseEvent]) -> str:
    """Формирует временную шкалу, вызывая describe() у каждого события."""
    return "\n".join(event.describe() for event in events)


class ScoreView:
    """Ленивое многократно обходимое представление оценок из событий сдачи."""

    def __init__(self, events: Iterable[CourseEvent]) -> None:
        """Сохраняет ссылку на источник событий."""
        self._events = events

    def __iter__(self) -> Iterator[float]:
        """Лениво выдает баллы только для событий типа SubmissionEvent."""
        for event in self._events:
            if isinstance(event, SubmissionEvent):
                yield event.submission.score


class FilteredJournalView:
    """Ленивое многократно обходимое представление событий, отобранных по предикату."""

    def __init__(
        self,
        events: Iterable[CourseEvent],
        predicate: Callable[[CourseEvent], bool],
    ) -> None:
        """Сохраняет источник событий и функцию-предикат фильтрации."""
        self._events = events
        self._predicate = predicate

    def __iter__(self) -> Iterator[CourseEvent]:
        """Лениво выдает события, для которых предикат возвращает True."""
        for event in self._events:
            if self._predicate(event):
                yield event


def is_high_score_submission(event: CourseEvent) -> bool:
    """Именованный предикат: события сдачи с баллом не ниже 90."""
    return isinstance(event, SubmissionEvent) and event.submission.score >= 90.0


if __name__ == "__main__":
    course = Course("Основы программирования")
    for student in (
        Student("st_01", "Анна Смирнова"),
        Student("st_02", "Борис Иванов"),
        Student("st_03", "Дарья Петрова"),
    ):
        course.add_student(student)

    submissions = [
        Submission("st_01", "lab_04", attempt=1, score=78.0),
        Submission("st_01", "lab_04", attempt=2, score=94.0),
        Submission("st_02", "lab_04", attempt=1, score=91.0),
        Submission("st_03", "lab_04", attempt=1, score=84.0),
    ]
    for sub in submissions:
        course.submit(sub)

    journal = CourseJournal(
        [
            AttendanceEvent(
                "st_01", "Итераторы и генераторы", True, datetime(2026, 11, 10, 10, 0)
            ),
            AttendanceEvent(
                "st_02", "Итераторы и генераторы", True, datetime(2026, 11, 10, 10, 0)
            ),
            AttendanceEvent(
                "st_03", "Итераторы и генераторы", False, datetime(2026, 11, 10, 10, 0)
            ),
            DeadlineEvent(
                "st_01",
                "lab_04",
                datetime(2026, 11, 15, 23, 59),
                datetime(2026, 11, 10, 12, 0),
            ),
            SubmissionEvent(submissions[0], datetime(2026, 11, 12, 14, 15)),
            CommentEvent(
                "st_01",
                "Преподаватель",
                "Добавить проверку нулевого шага",
                datetime(2026, 11, 12, 18, 0),
            ),
            SubmissionEvent(submissions[2], datetime(2026, 11, 13, 11, 30)),
            SubmissionEvent(submissions[1], datetime(2026, 11, 13, 19, 45)),
            CommentEvent(
                "st_01",
                "Преподаватель",
                "Замечания устранены",
                datetime(2026, 11, 14, 9, 20),
            ),
            DeadlineEvent(
                "st_03",
                "lab_04",
                datetime(2026, 11, 15, 23, 59),
                datetime(2026, 11, 14, 12, 0),
            ),
            SubmissionEvent(submissions[3], datetime(2026, 11, 15, 16, 10)),
        ]
    )

    print("=== Общая информация о журнале ===")
    print(f"Курс: {course.title} (студентов: {len(course)})")
    print("str:", str(journal))
    print("repr:", repr(journal))
    print("len(journal):", len(journal))
    print("journal[0]:", journal[0].describe())
    print("summary():", journal.summary())

    print("\n=== Полная временная шкала (включая DeadlineEvent) ===")
    print(render_timeline(journal))

    print("\n=== События студента st_01 ===")
    print(render_timeline(journal.events_for_student("st_01")))

    print("\n=== События типа CommentEvent ===")
    print(render_timeline(journal.events_by_type(CommentEvent)))

    print("\n=== Срез журнала journal[3:6] ===")
    journal_slice = journal[3:6]
    print(f"Тип среза: {type(journal_slice).__name__}, длина: {len(journal_slice)}")
    print(render_timeline(journal_slice))

    print("\n=== Статистика и повторный обход ScoreView ===")
    score_view = ScoreView(journal)
    scores_first = list(score_view)
    scores_second = list(score_view)
    print("1-й обход ScoreView:", scores_first)
    print("2-й обход ScoreView:", scores_second)
    print(
        f"Мин: {min(score_view):.1f}, Макс: {max(score_view):.1f}, "
        f"Среднее: {sum(score_view) / len(scores_first):.2f}"
    )

    print(
        "\n=== FilteredJournalView (именованная функция, lambda, повторный обход) ==="
    )
    high_scores = FilteredJournalView(journal, is_high_score_submission)
    print("1-й обход (именованная функция, балл >= 90):")
    print(render_timeline(high_scores))
    print("2-й обход (повторно, количество):", sum(1 for _ in high_scores))

    only_st02 = FilteredJournalView(journal, lambda event: event.student_id == "st_02")
    print("Фильтрация через lambda (student_id == 'st_02'):")
    print(render_timeline(only_st02))
