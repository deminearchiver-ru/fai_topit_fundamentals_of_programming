"""Сервисный слой CourseTracker: бизнес-логика, отчеты, транзакции, логирование и память."""

from __future__ import annotations

import functools
import logging
import math
import sys
import time
import tracemalloc
from collections.abc import Callable, Generator, Iterable, Iterator
from contextlib import contextmanager
from datetime import date
from pathlib import Path
from typing import Any, ParamSpec, TypedDict, TypeVar

from course_tracker.exceptions import (
    CourseTrackerError,
    DuplicateError,
    NotFoundError,
    ValidationError,
)
from course_tracker.models import (
    Course,
    LabWork,
    Student,
    Submission,
    SubmissionHistory,
)
from course_tracker.storage import (
    ImportResult,
    export_report_csv,
    export_report_json,
    import_students_csv,
    import_submissions_csv,
    load_state,
    save_state,
)

logger = logging.getLogger("course_tracker")

P = ParamSpec("P")
R = TypeVar("R")


class _ProfileRow(TypedDict):
    student_id: str
    average_score: float
    completed_labs: int


def log_operation(func: Callable[P, R]) -> Callable[P, R]:
    """Декоратор логирования вызовов, времени выполнения и ошибок сервисных операций."""
    op_name = getattr(func, "__name__", repr(func))

    @functools.wraps(func)
    def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
        started = time.perf_counter()
        try:
            result = func(*args, **kwargs)
        except Exception as err:
            elapsed_ms = (time.perf_counter() - started) * 1000
            logger.warning("Ошибка в %s (%.2f мс): %s", op_name, elapsed_ms, err)
            raise
        elapsed_ms = (time.perf_counter() - started) * 1000
        logger.info("Выполнено %s (%.2f мс)", op_name, elapsed_ms)
        return result

    return wrapper


def _score_bucket(score: float) -> str:
    """Относит результат (в шкале 0..100) к одному из четырех диапазонов."""
    if score < 60.0:
        return "0-59"
    if score < 75.0:
        return "60-74"
    if score < 90.0:
        return "75-89"
    return "90-100"


def _build_distribution(scores: Iterable[float]) -> dict[str, int]:
    """Строит распределение результатов по диапазонам баллов."""
    distribution = {"0-59": 0, "60-74": 0, "75-89": 0, "90-100": 0}
    for score in scores:
        distribution[_score_bucket(score)] += 1
    return distribution


class CourseService:
    """Прикладной сервис управления учебным курсом."""

    def __init__(
        self, course: Course | None = None, state_path: Path | None = None
    ) -> None:
        """Инициализирует сервис состоянием курса и путем к файлу хранения."""
        self.course = course if course is not None else Course()
        self.state_path = (
            state_path if state_path is not None else Path("data/state.json")
        )
        self._undo_stack: list[Course] = []
        self._manual_snapshot: Course | None = None

    @contextmanager
    def transaction(self) -> Generator[None]:
        """Выполняет блок изменений транзакционно: при ошибке откатывает состояние."""
        backup = self.course.clone()
        try:
            yield
        except Exception:
            self.course = backup
            logger.warning(
                "Транзакция отменена: состояние курса восстановлено из снимка."
            )
            raise
        else:
            self._undo_stack.append(backup)

    # --- Внутренние неатомарные операции (для использования внутри транзакций) ---

    def _add_student_raw(self, student_id: str, full_name: str, group: str) -> Student:
        student = Student(student_id=student_id, full_name=full_name, group=group)
        if student.student_id in self.course.students:
            raise DuplicateError(
                f"Студент с идентификатором {student.student_id!r} уже зарегистрирован."
            )
        self.course.students[student.student_id] = student
        return student

    def _submit_raw(
        self, student_id: str, lab_id: str, score: float, comment: str = ""
    ) -> Submission:
        student = self.get_student(student_id)
        if not student.active:
            raise ValidationError(
                f"Студент {student_id!r} деактивирован и не может сдавать новые работы."
            )
        lab = self.get_lab(lab_id)
        attempts = [
            item.attempt
            for item in self.course.iter_submissions(
                student_id=student_id, lab_id=lab_id
            )
        ]
        next_attempt = max(attempts, default=0) + 1
        submission = Submission(
            student_id=student_id,
            laboratory_id=lab_id,
            attempt=next_attempt,
            score=score,
            comment=comment,
            max_score=lab.max_score,
        )
        self.course.submissions.append(submission)
        return submission

    # --- Управление студентами ---

    @log_operation
    def add_student(self, student_id: str, full_name: str, group: str) -> Student:
        """Регистрирует нового студента в курсе."""
        with self.transaction():
            return self._add_student_raw(student_id, full_name, group)

    def get_student(self, student_id: str) -> Student:
        """Возвращает студента по идентификатору или возбуждает NotFoundError."""
        if student_id not in self.course.students:
            raise NotFoundError(f"Студент {student_id!r} не найден.")
        return self.course.students[student_id]

    def list_students(self, sort_by: str = "id") -> list[Student]:
        """Возвращает список студентов, отсортированный по id, name или group."""
        students = self.course.students.values()
        if sort_by == "id":
            return sorted(students, key=lambda s: s.student_id)
        if sort_by == "name":
            return sorted(students, key=lambda s: (s.full_name.lower(), s.student_id))
        if sort_by == "group":
            return sorted(
                students,
                key=lambda s: (s.group.lower(), s.full_name.lower(), s.student_id),
            )
        raise ValidationError("Сортировка допустима только по: id, name или group.")

    @log_operation
    def set_student_active(self, student_id: str, active: bool) -> Student:
        """Активирует или деактивирует студента без удаления из истории."""
        with self.transaction():
            student = self.get_student(student_id)
            student.active = active
            return student

    def search_students(self, query: str) -> list[Student]:
        """Выполняет регистронезависимый поиск студентов по id, имени и группе."""
        needle = query.strip().lower()
        if not needle:
            raise ValidationError("Поисковый запрос не может быть пустым.")
        return [
            student
            for student in self.list_students("id")
            if needle in student.student_id.lower()
            or needle in student.full_name.lower()
            or needle in student.group.lower()
        ]

    # --- Управление лабораторными работами ---

    @log_operation
    def add_lab(
        self,
        lab_id: str,
        title: str,
        max_score: float,
        deadline: date | str,
        tags: Iterable[str] = (),
        description: str = "",
    ) -> LabWork:
        """Создает и регистрирует новую лабораторную работу."""
        if isinstance(deadline, str):
            try:
                parsed_deadline = date.fromisoformat(deadline)
            except ValueError as err:
                raise ValidationError(
                    f"Некорректная дата дедлайна: {deadline!r}."
                ) from err
        else:
            parsed_deadline = deadline
        with self.transaction():
            lab = LabWork(
                lab_id=lab_id,
                title=title,
                max_score=max_score,
                deadline=parsed_deadline,
                tags=set(tags),
                description=description,
            )
            if lab.lab_id in self.course.labs:
                raise DuplicateError(
                    f"Лабораторная работа {lab.lab_id!r} уже существует."
                )
            self.course.labs[lab.lab_id] = lab
            return lab

    def get_lab(self, lab_id: str) -> LabWork:
        """Возвращает лабораторную работу по идентификатору или возбуждает NotFoundError."""
        if lab_id not in self.course.labs:
            raise NotFoundError(f"Лабораторная работа {lab_id!r} не найдена.")
        return self.course.labs[lab_id]

    def list_labs(self) -> list[LabWork]:
        """Возвращает список всех лабораторных работ, отсортированный по lab_id."""
        return sorted(self.course.labs.values(), key=lambda lab: lab.lab_id)

    def search_labs(self, query: str) -> list[LabWork]:
        """Выполняет регистронезависимый поиск работ по названию, описанию и тегам."""
        needle = query.strip().lower()
        if not needle:
            raise ValidationError("Поисковый запрос не может быть пустым.")
        matched: list[LabWork] = []
        for lab in self.list_labs():
            if (
                needle in lab.lab_id.lower()
                or needle in lab.title.lower()
                or needle in lab.description.lower()
                or any(needle in tag for tag in lab.tags)
            ):
                matched.append(lab)
        return matched

    # --- Попытки сдачи ---

    @log_operation
    def submit(
        self, student_id: str, lab_id: str, score: float, comment: str = ""
    ) -> Submission:
        """Регистрирует новую попытку сдачи с автоматическим номером и временем."""
        with self.transaction():
            return self._submit_raw(student_id, lab_id, score, comment)

    @log_operation
    def update_submission_status(
        self,
        student_id: str,
        lab_id: str,
        attempt: int,
        status: str,
        comment: str | None = None,
    ) -> Submission:
        """Изменяет статус указанной попытки (accepted или rejected)."""
        if status not in {"accepted", "rejected"}:
            raise ValidationError(f"Недопустимый статус решения: {status!r}.")
        with self.transaction():
            self.get_student(student_id)
            self.get_lab(lab_id)
            for item in self.course.submissions:
                if (
                    item.student_id == student_id
                    and item.laboratory_id == lab_id
                    and item.attempt == attempt
                ):
                    item.status = status
                    if comment is not None and comment.strip():
                        item.comment = comment.strip()
                    return item
            raise NotFoundError(
                f"Попытка № {attempt} для студента {student_id!r} по работе {lab_id!r} не найдена."
            )

    def get_history(self, student_id: str) -> SubmissionHistory:
        """Возвращает многократно обходимую историю попыток указанного студента."""
        self.get_student(student_id)
        return SubmissionHistory(self.course.submissions, student_id=student_id)

    # --- Статистика и отчеты ---

    def best_score(self, student_id: str, lab_id: str) -> float | None:
        """Возвращает лучший балл студента по лабораторной работе или None."""
        self.get_student(student_id)
        self.get_lab(lab_id)
        scores = [
            item.score
            for item in self.course.iter_submissions(
                student_id=student_id, lab_id=lab_id
            )
        ]
        return max(scores) if scores else None

    def _best_scores_by_lab(self, student_id: str) -> dict[str, float]:
        """Собирает словарь {lab_id: лучший_балл} по всем сданным работам студента."""
        best_by_lab: dict[str, float] = {}
        for item in self.course.iter_submissions(student_id=student_id):
            prev = best_by_lab.get(item.laboratory_id)
            if prev is None or item.score > prev:
                best_by_lab[item.laboratory_id] = item.score
        return best_by_lab

    def student_average_score(self, student_id: str) -> float:
        """Вычисляет средний балл студента по лучшим результатам сданных работ."""
        self.get_student(student_id)
        best_by_lab = self._best_scores_by_lab(student_id)
        if not best_by_lab:
            return 0.0
        return sum(best_by_lab.values()) / len(best_by_lab)

    def missing_labs(self, student_id: str) -> list[LabWork]:
        """Возвращает список лабораторных работ, по которым у студента еще нет попыток."""
        self.get_student(student_id)
        attempted = {
            item.laboratory_id
            for item in self.course.iter_submissions(student_id=student_id)
        }
        return [lab for lab in self.list_labs() if lab.lab_id not in attempted]

    def iter_student_reports(self) -> Iterator[dict[str, Any]]:
        """Лениво генерирует сводные строки отчета по каждому студенту."""
        total_labs = len(self.course.labs)
        for student in self.list_students("id"):
            attempts = sum(
                1 for _ in self.course.iter_submissions(student_id=student.student_id)
            )
            best_by_lab = self._best_scores_by_lab(student.student_id)
            avg_score = (
                sum(best_by_lab.values()) / len(best_by_lab) if best_by_lab else 0.0
            )
            yield {
                "student_id": student.student_id,
                "full_name": student.full_name,
                "group": student.group,
                "active": student.active,
                "completed_labs": len(best_by_lab),
                "total_labs": total_labs,
                "attempts": attempts,
                "average_score": round(avg_score, 2),
            }

    def report_student(self, student_id: str) -> dict[str, Any]:
        """Формирует подробный отчет по одному студенту."""
        student = self.get_student(student_id)
        attempts = list(self.course.iter_submissions(student_id=student_id))
        best_by_lab = self._best_scores_by_lab(student_id)
        missing = self.missing_labs(student_id)
        avg_score = sum(best_by_lab.values()) / len(best_by_lab) if best_by_lab else 0.0
        if best_by_lab:
            best_lab_id = max(best_by_lab, key=lambda lab_id: best_by_lab[lab_id])
            overall_best = best_by_lab[best_lab_id]
            best_lab_max = (
                self.course.labs[best_lab_id].max_score
                if best_lab_id in self.course.labs
                else 100.0
            )
        else:
            overall_best = 0.0
            best_lab_max = 100.0
        return {
            "student": student,
            "attempts_count": len(attempts),
            "completed_labs": len(best_by_lab),
            "total_labs": len(self.course.labs),
            "best_score": overall_best,
            "best_lab_max": best_lab_max,
            "average_score": avg_score,
            "best_by_lab": best_by_lab,
            "missing_labs": missing,
        }

    def top_students(self, limit: int = 5) -> list[tuple[int, Student, float]]:
        """Формирует рейтинг студентов с сохранением всех лидеров при равном среднем балле."""
        if limit <= 0:
            raise ValidationError(
                "Лимит рейтинга должен быть положительным целым числом."
            )
        scored: list[tuple[Student, float]] = []
        for student in self.course.students.values():
            best_by_lab = self._best_scores_by_lab(student.student_id)
            if best_by_lab:
                avg = sum(best_by_lab.values()) / len(best_by_lab)
                scored.append((student, avg))
        scored.sort(key=lambda pair: (-pair[1], pair[0].student_id))

        ranked: list[tuple[int, Student, float]] = []
        prev_score: float | None = None
        current_rank = 0
        for position, (student, avg) in enumerate(scored, start=1):
            if prev_score is None or not math.isclose(avg, prev_score, abs_tol=1e-9):
                current_rank = position
                prev_score = avg
            if current_rank > limit:
                break
            ranked.append((current_rank, student, avg))
        return ranked

    def report_group(self) -> dict[str, Any]:
        """Формирует сводную статистику по всей группе/курсу."""
        rows = list(self.iter_student_reports())
        scored_rows = [row for row in rows if row["completed_labs"] > 0]
        averages = [row["average_score"] for row in scored_rows]
        group_avg = sum(averages) / len(averages) if averages else 0.0
        max_avg = max(averages) if averages else None
        leaders = [
            row
            for row in scored_rows
            if max_avg is not None
            and math.isclose(row["average_score"], max_avg, abs_tol=1e-9)
        ]
        return {
            "total_students": len(rows),
            "active_students": sum(1 for row in rows if row["active"]),
            "total_labs": len(self.course.labs),
            "total_attempts": len(self.course.submissions),
            "group_average": group_avg,
            "leaders": leaders,
            "distribution": _build_distribution(averages),
            "students": rows,
        }

    def report_lab(self, lab_id: str) -> dict[str, Any]:
        """Формирует статистику по одной лабораторной работе."""
        lab = self.get_lab(lab_id)
        attempts = list(self.course.iter_submissions(lab_id=lab_id))
        best_per_student: dict[str, float] = {}
        for item in attempts:
            prev = best_per_student.get(item.student_id)
            if prev is None or item.score > prev:
                best_per_student[item.student_id] = item.score
        scores = list(best_per_student.values())
        normalized_scores = [(score / lab.max_score) * 100.0 for score in scores]
        return {
            "lab": lab,
            "attempts_count": len(attempts),
            "students_attempted": len(best_per_student),
            "total_students": len(self.course.students),
            "best_score": max(scores) if scores else 0.0,
            "average_score": sum(scores) / len(scores) if scores else 0.0,
            "distribution": _build_distribution(normalized_scores),
        }

    def report_missing(self) -> dict[str, list[LabWork]]:
        """Возвращает карту несданных лабораторных работ по каждому студенту."""
        return {
            student.student_id: self.missing_labs(student.student_id)
            for student in self.list_students("id")
        }

    # --- Снимки и отмена ---

    @log_operation
    def create_snapshot(self) -> None:
        """Сохраняет независимый ручной снимок текущего состояния курса."""
        self._manual_snapshot = self.course.clone()

    @log_operation
    def restore_snapshot(self) -> None:
        """Восстанавливает состояние курса из последнего ручного снимка."""
        if self._manual_snapshot is None:
            raise CourseTrackerError("Ручной снимок состояния еще не создан.")
        self._undo_stack.append(self.course.clone())
        self.course = self._manual_snapshot.clone()

    @log_operation
    def undo(self) -> None:
        """Отменяет последнее успешное изменение состояния курса."""
        if not self._undo_stack:
            raise CourseTrackerError("Нет изменений для отмены.")
        self.course = self._undo_stack.pop()

    # --- Хранилище, импорт и экспорт ---

    @log_operation
    def load(self) -> None:
        """Загружает состояние курса из файла state_path."""
        self.course = load_state(self.state_path)
        self._undo_stack.clear()

    @log_operation
    def save(self) -> None:
        """Атомарно сохраняет состояние курса в файл state_path."""
        save_state(self.course, self.state_path)

    @log_operation
    def import_students(self, path: Path) -> ImportResult:
        """Импортирует студентов из CSV в рамках одной транзакции."""
        with self.transaction():
            return import_students_csv(path, self._add_student_raw)

    @log_operation
    def import_submissions(self, path: Path) -> ImportResult:
        """Импортирует попытки сдачи из CSV в рамках одной транзакции."""
        with self.transaction():
            return import_submissions_csv(path, self._submit_raw)

    @log_operation
    def export_json(self, path: Path) -> None:
        """Экспортирует сводный отчет по курсу в JSON."""
        group = self.report_group()
        payload = {
            "total_students": group["total_students"],
            "active_students": group["active_students"],
            "total_labs": group["total_labs"],
            "total_attempts": group["total_attempts"],
            "group_average": round(group["group_average"], 2),
            "distribution": group["distribution"],
            "leaders": [row["student_id"] for row in group["leaders"]],
            "students": group["students"],
        }
        export_report_json(payload, path)

    @log_operation
    def export_csv(self, path: Path) -> None:
        """Экспортирует таблицу отчетов по студентам в CSV через ленивый генератор."""
        fieldnames = [
            "student_id",
            "full_name",
            "group",
            "active",
            "completed_labs",
            "total_labs",
            "attempts",
            "average_score",
        ]
        export_report_csv(self.iter_student_reports(), fieldnames, path)

    # --- Анализ памяти ---

    def memory_stats(self) -> dict[str, Any]:
        """Возвращает число объектов, размеры внешних коллекций и статистику tracemalloc."""
        if not tracemalloc.is_tracing():
            tracemalloc.start()
        current_bytes, peak_bytes = tracemalloc.get_traced_memory()
        return {
            "students_count": len(self.course.students),
            "labs_count": len(self.course.labs),
            "submissions_count": len(self.course.submissions),
            "students_dict_bytes": sys.getsizeof(self.course.students),
            "labs_dict_bytes": sys.getsizeof(self.course.labs),
            "submissions_list_bytes": sys.getsizeof(self.course.submissions),
            "current_bytes": current_bytes,
            "peak_bytes": peak_bytes,
        }

    def memory_profile(self, sample_size: int = 20_000) -> dict[str, Any]:
        """Сравнивает пиковую память построения отчета списком и генератором через tracemalloc."""
        was_tracing = tracemalloc.is_tracing()

        def generate_rows(count: int) -> Iterator[_ProfileRow]:
            for idx in range(count):
                yield {
                    "student_id": f"s{idx:05d}",
                    "average_score": float((idx % 41) + 60),
                    "completed_labs": (idx % 5) + 1,
                }

        def measure(fn: Callable[[], float]) -> tuple[float, int]:
            if tracemalloc.is_tracing():
                tracemalloc.stop()
            tracemalloc.start()
            try:
                total = fn()
                _, peak = tracemalloc.get_traced_memory()
                return total, peak
            finally:
                tracemalloc.stop()

        list_total, list_peak = measure(
            lambda: sum(
                row["average_score"] for row in list(generate_rows(sample_size))
            )
        )
        gen_total, gen_peak = measure(
            lambda: sum(row["average_score"] for row in generate_rows(sample_size))
        )

        if was_tracing:
            tracemalloc.start()

        return {
            "sample_size": sample_size,
            "list_total": list_total,
            "gen_total": gen_total,
            "list_peak_bytes": list_peak,
            "gen_peak_bytes": gen_peak,
            "ratio": list_peak / gen_peak if gen_peak else 0.0,
        }
