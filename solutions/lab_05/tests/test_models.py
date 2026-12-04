"""Модульные тесты моделей и итерационных протоколов CourseTracker."""

from datetime import date

import pytest

from course_tracker.exceptions import ValidationError
from course_tracker.models import (
    Course,
    LabWork,
    Student,
    Submission,
    SubmissionHistory,
)


def test_student_is_created():
    student = Student("s001", "Анна Смирнова", "P3120")

    assert student.student_id == "s001"
    assert student.full_name == "Анна Смирнова"
    assert student.group == "P3120"
    assert student.active is True


def test_student_rejects_empty_id_spaces_and_empty_name():
    with pytest.raises(ValidationError):
        Student("", "Анна Смирнова", "P3120")

    with pytest.raises(ValidationError):
        Student("s 001", "Анна Смирнова", "P3120")

    with pytest.raises(ValidationError):
        Student("s001", "   ", "P3120")

    with pytest.raises(ValidationError):
        Student("s001", "Анна Смирнова", "")


def test_lab_work_is_created_with_normalized_tags():
    lab = LabWork(
        lab_id="lab_01",
        title="Базовые типы",
        max_score=100,
        deadline=date(2026, 10, 15),
        tags={" Python ", "types", "PYTHON"},
        description="Введение в типы данных",
    )

    assert lab.lab_id == "lab_01"
    assert lab.max_score == 100.0
    assert lab.tags == {"python", "types"}


def test_lab_work_rejects_non_positive_max_score_and_empty_tag():
    with pytest.raises(ValidationError):
        LabWork("lab_01", "Типы", 0, date(2026, 10, 15))

    with pytest.raises(ValidationError):
        LabWork("lab_01", "Типы", 100, date(2026, 10, 15), tags={"python", ""})


def test_submission_rejects_out_of_range_score():
    with pytest.raises(ValidationError):
        Submission(student_id="s001", laboratory_id="lab_01", attempt=1, score=101)

    with pytest.raises(ValidationError):
        Submission(student_id="s001", laboratory_id="lab_01", attempt=1, score=-1)


def test_course_special_methods_and_independent_iteration():
    course = Course()
    s1 = Student("s001", "Анна Смирнова", "P3120")
    s2 = Student("s002", "Борис Иванов", "P3120")
    course.students[s1.student_id] = s1
    course.students[s2.student_id] = s2

    assert len(course) == 2
    assert "s001" in course
    assert "s999" not in course

    it1 = iter(course)
    it2 = iter(course)
    assert next(it1).student_id == "s001"
    assert next(it2).student_id == "s001"
    assert next(it1).student_id == "s002"
    assert [student.student_id for student in course] == ["s001", "s002"]


def test_submission_history_supports_repeated_independent_traversal():
    subs = [
        Submission("s001", "lab_01", 1, 75.0),
        Submission("s002", "lab_01", 1, 90.0),
        Submission("s001", "lab_01", 2, 88.0),
    ]
    history = SubmissionHistory(subs, student_id="s001")

    assert len(history) == 2
    first_pass = [item.score for item in history]
    second_pass = [item.score for item in history]
    assert first_pass == [75.0, 88.0]
    assert second_pass == [75.0, 88.0]

    it1 = iter(history)
    it2 = iter(history)
    assert next(it1).attempt == 1
    assert next(it2).attempt == 1
    assert next(it1).attempt == 2
