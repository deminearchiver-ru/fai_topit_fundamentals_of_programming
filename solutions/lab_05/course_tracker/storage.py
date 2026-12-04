"""Хранилище JSON (с атомарным сохранением), импорт CSV и экспорт отчетов."""

from __future__ import annotations

from collections.abc import Callable, Iterable
import csv
from dataclasses import dataclass
import io
import json
import os
from pathlib import Path
import tempfile
from typing import Any

from course_tracker.exceptions import CourseTrackerError, StorageError
from course_tracker.models import Course, LabWork, Student, Submission


@dataclass
class ImportResult:
    """Результат построчного импорта CSV с числом принятых и отклоненных записей."""

    accepted: int
    rejected: list[tuple[int, str]]


def _atomic_write_text(path: Path, content: str) -> None:
    """Атомарно записывает текст в файл через временный файл и os.replace()."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=path.parent,
            prefix=f".{path.name}.",
            suffix=".tmp",
            delete=False,
        ) as tmp_file:
            tmp_path = Path(tmp_file.name)
            tmp_file.write(content)
            tmp_file.flush()
            os.fsync(tmp_file.fileno())
        os.replace(tmp_path, path)
    except OSError as err:
        if tmp_path is not None and tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
        raise StorageError(f"Не удалось записать файл {path}: {err}") from err


def save_state(course: Course, path: Path) -> None:
    """Сериализует состояние курса в JSON и атомарно сохраняет на диск."""
    payload = {
        "students": [
            {
                "student_id": s.student_id,
                "full_name": s.full_name,
                "group": s.group,
                "registered_at": s.registered_at.isoformat(),
                "active": s.active,
            }
            for s in course.students.values()
        ],
        "labs": [
            {
                "lab_id": lab.lab_id,
                "title": lab.title,
                "max_score": lab.max_score,
                "deadline": lab.deadline.isoformat(),
                "tags": sorted(lab.tags),
                "description": lab.description,
            }
            for lab in course.labs.values()
        ],
        "submissions": [
            {
                "student_id": sub.student_id,
                "laboratory_id": sub.laboratory_id,
                "attempt": sub.attempt,
                "score": sub.score,
                "comment": sub.comment,
                "status": sub.status,
                "submitted_at": sub.submitted_at.isoformat(),
            }
            for sub in course.submissions
        ],
    }
    _atomic_write_text(path, json.dumps(payload, ensure_ascii=False, indent=2) + "\n")


def load_state(path: Path) -> Course:
    """Загружает состояние курса из JSON-файла; при отсутствии файла создает пустой курс."""
    if not path.exists():
        return Course()
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        course = Course()
        for item in raw.get("students", []):
            student = Student(
                student_id=item["student_id"],
                full_name=item["full_name"],
                group=item["group"],
                registered_at=item["registered_at"],
                active=bool(item.get("active", True)),
            )
            course.students[student.student_id] = student

        for item in raw.get("labs", []):
            lab = LabWork(
                lab_id=item["lab_id"],
                title=item["title"],
                max_score=item["max_score"],
                deadline=item["deadline"],
                tags=set(item.get("tags", [])),
                description=item.get("description", ""),
            )
            course.labs[lab.lab_id] = lab

        for item in raw.get("submissions", []):
            lab_id = item["laboratory_id"]
            max_score = (
                course.labs[lab_id].max_score if lab_id in course.labs else 100.0
            )
            submission = Submission(
                student_id=item["student_id"],
                laboratory_id=lab_id,
                attempt=item["attempt"],
                score=item["score"],
                comment=item.get("comment", ""),
                status=item.get("status", "submitted"),
                submitted_at=item["submitted_at"],
                max_score=max_score,
            )
            course.submissions.append(submission)
        return course
    except (
        OSError,
        json.JSONDecodeError,
        KeyError,
        TypeError,
        CourseTrackerError,
    ) as err:
        raise StorageError(f"Не удалось загрузить состояние из {path}: {err}") from err


def import_students_csv(
    path: Path,
    add_student_fn: Callable[[str, str, str], object],
) -> ImportResult:
    """Импортирует студентов из CSV, не прерывая обработку из-за отдельных ошибочных строк."""
    if not path.exists():
        raise StorageError(f"Файл не найден: {path}")
    accepted = 0
    rejected: list[tuple[int, str]] = []
    try:
        with path.open("r", encoding="utf-8", newline="") as csv_file:
            reader = csv.DictReader(csv_file)
            required = {"student_id", "full_name", "group"}
            if not reader.fieldnames or not required.issubset(set(reader.fieldnames)):
                raise StorageError(
                    "CSV студентов должен содержать колонки: student_id, full_name, group."
                )
            for line_no, row in enumerate(reader, start=2):
                try:
                    add_student_fn(
                        (row.get("student_id") or "").strip(),
                        (row.get("full_name") or "").strip(),
                        (row.get("group") or "").strip(),
                    )
                    accepted += 1
                except (CourseTrackerError, ValueError, TypeError) as err:
                    rejected.append((line_no, str(err)))
    except OSError as err:
        raise StorageError(f"Ошибка чтения {path}: {err}") from err
    return ImportResult(accepted=accepted, rejected=rejected)


def import_submissions_csv(
    path: Path,
    submit_fn: Callable[[str, str, float, str], object],
) -> ImportResult:
    """Импортирует попытки сдачи из CSV, пропуская некорректные строки с фиксацией причины."""
    if not path.exists():
        raise StorageError(f"Файл не найден: {path}")
    accepted = 0
    rejected: list[tuple[int, str]] = []
    try:
        with path.open("r", encoding="utf-8", newline="") as csv_file:
            reader = csv.DictReader(csv_file)
            required = {"student_id", "laboratory_id", "score"}
            if not reader.fieldnames or not required.issubset(set(reader.fieldnames)):
                raise StorageError(
                    "CSV попыток должен содержать колонки: student_id, laboratory_id, score."
                )
            for line_no, row in enumerate(reader, start=2):
                try:
                    raw_score = (row.get("score") or "").strip()
                    score = float(raw_score)
                    submit_fn(
                        (row.get("student_id") or "").strip(),
                        (row.get("laboratory_id") or "").strip(),
                        score,
                        (row.get("comment") or "").strip(),
                    )
                    accepted += 1
                except (CourseTrackerError, ValueError, TypeError) as err:
                    rejected.append((line_no, str(err)))
    except OSError as err:
        raise StorageError(f"Ошибка чтения {path}: {err}") from err
    return ImportResult(accepted=accepted, rejected=rejected)


def export_report_json(report: dict[str, Any], path: Path) -> None:
    """Атомарно экспортирует сводный отчет в JSON."""
    _atomic_write_text(path, json.dumps(report, ensure_ascii=False, indent=2) + "\n")


def export_report_csv(
    rows: Iterable[dict[str, Any]],
    fieldnames: list[str],
    path: Path,
) -> None:
    """Атомарно экспортирует табличный отчет в CSV."""
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=fieldnames, lineterminator="\n")
    writer.writeheader()
    for row in rows:
        writer.writerow(row)
    _atomic_write_text(path, buffer.getvalue())
