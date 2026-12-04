"""Модульные тесты сервисного слоя CourseTracker (без CLI и реальных файлов)."""

from datetime import date

import pytest

from course_tracker.exceptions import DuplicateError, ValidationError
from course_tracker.services import CourseService


def test_duplicate_student_registration_is_rejected():
    service = CourseService()
    service.add_student("s001", "Анна Смирнова", "P3120")

    with pytest.raises(DuplicateError):
        service.add_student("s001", "Другой Студент", "P3121")


def test_multiple_attempts_and_best_score():
    service = CourseService()
    service.add_student("s001", "Анна Смирнова", "P3120")
    service.add_lab("lab_01", "Базовые типы", 100, date(2026, 10, 15), tags={"python"})

    first = service.submit("s001", "lab_01", 72.5, "Первая попытка")
    second = service.submit("s001", "lab_01", 91.0, "Вторая попытка")
    third = service.submit("s001", "lab_01", 84.0, "Третья попытка")

    assert [first.attempt, second.attempt, third.attempt] == [1, 2, 3]
    assert service.best_score("s001", "lab_01") == pytest.approx(91.0)


def test_student_average_score_uses_best_per_lab():
    service = CourseService()
    service.add_student("s001", "Анна Смирнова", "P3120")
    service.add_lab("lab_01", "Типы", 100, date(2026, 10, 15))
    service.add_lab("lab_02", "Память", 100, date(2026, 10, 25))

    service.submit("s001", "lab_01", 70.0)
    service.submit("s001", "lab_01", 90.0)
    service.submit("s001", "lab_02", 80.0)

    assert service.student_average_score("s001") == pytest.approx(85.0)


def test_missing_labs_list():
    service = CourseService()
    service.add_student("s001", "Анна Смирнова", "P3120")
    service.add_lab("lab_01", "Типы", 100, date(2026, 10, 15))
    service.add_lab("lab_02", "Память", 100, date(2026, 10, 25))
    service.add_lab("lab_03", "Алгоритмы", 100, date(2026, 11, 5))

    service.submit("s001", "lab_01", 88.0)

    missing_ids = [lab.lab_id for lab in service.missing_labs("s001")]
    assert missing_ids == ["lab_02", "lab_03"]


def test_top_students_keeps_multiple_leaders_on_tie():
    service = CourseService()
    service.add_student("s001", "Анна Смирнова", "P3120")
    service.add_student("s002", "Борис Иванов", "P3120")
    service.add_student("s003", "Дарья Петрова", "P3121")
    service.add_lab("lab_01", "Типы", 100, date(2026, 10, 15))

    service.submit("s001", "lab_01", 95.0)
    service.submit("s002", "lab_01", 95.0)
    service.submit("s003", "lab_01", 80.0)

    top_one = service.top_students(limit=1)
    assert [(rank, student.student_id) for rank, student, _ in top_one] == [
        (1, "s001"),
        (1, "s002"),
    ]


def test_deactivated_student_cannot_submit_but_stays_in_history():
    service = CourseService()
    service.add_student("s001", "Анна Смирнова", "P3120")
    service.add_lab("lab_01", "Типы", 100, date(2026, 10, 15))
    service.submit("s001", "lab_01", 85.0)
    service.set_student_active("s001", False)

    with pytest.raises(ValidationError):
        service.submit("s001", "lab_01", 90.0)

    assert len(service.get_history("s001")) == 1


def test_snapshot_independence_undo_and_transaction_rollback():
    service = CourseService()
    service.add_student("s001", "Анна Смирнова", "P3120")
    service.create_snapshot()

    service.add_student("s002", "Борис Иванов", "P3120")
    assert len(service.course) == 2

    service.undo()
    assert len(service.course) == 1
    assert "s002" not in service.course

    with pytest.raises(RuntimeError):
        with service.transaction():
            service._add_student_raw("s003", "Временный Студент", "P3122")
            raise RuntimeError("Искусственная ошибка в транзакции")

    assert "s003" not in service.course
    assert len(service.course) == 1

    service.add_student("s004", "Дарья Петрова", "P3121")
    service.restore_snapshot()
    assert list(service.course.students) == ["s001"]
