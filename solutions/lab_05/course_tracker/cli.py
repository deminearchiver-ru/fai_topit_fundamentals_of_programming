"""Интерактивный консольный интерфейс CourseTracker (только ввод, вывод и вызов сервиса)."""

from __future__ import annotations

import shlex
from pathlib import Path

from course_tracker import __version__
from course_tracker.exceptions import CourseTrackerError
from course_tracker.services import CourseService

HELP_TEXT = """Доступные команды:
  help                                              — показать справку
  exit                                              — сохранить состояние и выйти

  student add <id> "<имя>" <группа>                 — зарегистрировать студента
  student list [id|name|group]                      — список студентов
  student show <id>                                 — карточка студента
  student deactivate <id>                           — деактивировать студента
  student activate <id>                             — активировать студента
  student search <запрос>                           — поиск студентов (без учета регистра)

  lab add <id> "<название>" <макс> <ГГГГ-ММ-ДД> <теги> ["<описание>"]
                                                    — добавить лабораторную работу
  lab list                                          — список лабораторных работ
  lab show <id>                                     — карточка лабораторной работы
  lab search <запрос>                               — поиск работ по названию, описанию и тегам

  submit <student_id> <lab_id> <балл> ["<комм.>"]   — добавить попытку сдачи
  submission accept <student_id> <lab_id> <номер>   — принять попытку
  submission reject <student_id> <lab_id> <номер> ["<причина>"]
                                                    — отклонить попытку
  history <student_id>                              — история попыток студента

  report student <id>                               — отчет по студенту
  report group                                      — сводка по группе
  report lab <id>                                   — статистика по лабораторной работе
  report missing                                    — несданные работы студентов
  top [N]                                           — рейтинг студентов (по умолчанию 5)

  import students <путь.csv>                        — импорт студентов из CSV
  import submissions <путь.csv>                     — импорт попыток из CSV
  export json <путь.json>                           — экспорт отчета в JSON
  export csv <путь.csv>                             — экспорт отчета в CSV
  save                                              — сохранить состояние курса

  snapshot create                                   — создать ручной снимок состояния
  snapshot restore                                  — восстановить ручной снимок
  undo                                              — отменить последнее изменение

  memory                                            — статистика объектов и памяти
  memory profile                                    — сравнение памяти списка и генератора"""


def _parse_float(raw: str, label: str) -> float:
    try:
        return float(raw)
    except ValueError as err:
        raise CourseTrackerError(
            f"{label} должен быть числом, получено: {raw!r}."
        ) from err


def _parse_int(raw: str, label: str) -> int:
    try:
        return int(raw)
    except ValueError as err:
        raise CourseTrackerError(
            f"{label} должен быть целым числом, получено: {raw!r}."
        ) from err


def _print_students(students) -> None:
    if not students:
        print("Студенты не найдены.")
        return
    for s in students:
        status = "активен" if s.active else "неактивен"
        print(
            f"{s.student_id} | {s.full_name} | {s.group} | {status} | с {s.registered_at.isoformat()}"
        )


def _print_labs(labs) -> None:
    if not labs:
        print("Лабораторные работы не найдены.")
        return
    for lab in labs:
        tags = ", ".join(sorted(lab.tags)) if lab.tags else "нет"
        print(
            f"{lab.lab_id} | {lab.title} | макс: {lab.max_score:g} | "
            f"до {lab.deadline.isoformat()} | теги: {tags}"
        )


def _print_import_result(label: str, result) -> None:
    print(
        f"Импорт ({label}): принято={result.accepted}, отклонено={len(result.rejected)}"
    )
    for line_no, reason in result.rejected:
        print(f"  Строка {line_no}: {reason}")


def _handle_student(service: CourseService, tokens: list[str]) -> bool:
    match tokens:
        case ["student", "add", student_id, full_name, group]:
            student = service.add_student(student_id, full_name, group)
            print(f"Студент {student.student_id} добавлен.")
        case ["student", "list"]:
            _print_students(service.list_students("id"))
        case ["student", "list", sort_by]:
            _print_students(service.list_students(sort_by))
        case ["student", "show", student_id]:
            s = service.get_student(student_id)
            status = "активен" if s.active else "неактивен"
            print(
                f"ID: {s.student_id}\nИмя: {s.full_name}\nГруппа: {s.group}\n"
                f"Дата регистрации: {s.registered_at.isoformat()}\nСтатус: {status}"
            )
        case ["student", "deactivate", student_id]:
            service.set_student_active(student_id, False)
            print(f"Студент {student_id} деактивирован.")
        case ["student", "activate", student_id]:
            service.set_student_active(student_id, True)
            print(f"Студент {student_id} активирован.")
        case ["student", "search", query]:
            _print_students(service.search_students(query))
        case _:
            return False
    return True


def _handle_lab(service: CourseService, tokens: list[str]) -> bool:
    match tokens:
        case ["lab", "add", lab_id, title, raw_max, deadline, raw_tags, *rest] if (
            len(rest) <= 1
        ):
            max_score = _parse_float(raw_max, "Максимальный результат")
            tags = [part for part in raw_tags.split(",")] if raw_tags else []
            description = rest[0] if rest else ""
            lab = service.add_lab(lab_id, title, max_score, deadline, tags, description)
            print(f"Лабораторная работа {lab.lab_id} добавлена.")
        case ["lab", "list"]:
            _print_labs(service.list_labs())
        case ["lab", "show", lab_id]:
            lab = service.get_lab(lab_id)
            tags = ", ".join(sorted(lab.tags)) if lab.tags else "нет"
            desc = lab.description or "—"
            print(
                f"ID: {lab.lab_id}\nНазвание: {lab.title}\nОписание: {desc}\n"
                f"Макс. балл: {lab.max_score:g}\nДедлайн: {lab.deadline.isoformat()}\nТеги: {tags}"
            )
        case ["lab", "search", query]:
            _print_labs(service.search_labs(query))
        case _:
            return False
    return True


def _handle_submission(service: CourseService, tokens: list[str]) -> bool:
    match tokens:
        case ["submit", student_id, lab_id, raw_score, *rest] if len(rest) <= 1:
            score = _parse_float(raw_score, "Результат")
            comment = rest[0] if rest else ""
            sub = service.submit(student_id, lab_id, score, comment)
            print(f"Сохранена попытка № {sub.attempt}.")
        case ["submission", "accept", student_id, lab_id, raw_attempt]:
            attempt = _parse_int(raw_attempt, "Номер попытки")
            service.update_submission_status(student_id, lab_id, attempt, "accepted")
            print("Попытка принята.")
        case ["submission", "reject", student_id, lab_id, raw_attempt, *rest] if (
            len(rest) <= 1
        ):
            attempt = _parse_int(raw_attempt, "Номер попытки")
            reason = rest[0] if rest else None
            service.update_submission_status(
                student_id, lab_id, attempt, "rejected", reason
            )
            print("Попытка отклонена.")
        case ["history", student_id]:
            history = service.get_history(student_id)
            if len(history) == 0:
                print(f"У студента {student_id} пока нет попыток сдачи.")
            else:
                for item in history:
                    comment = f" | {item.comment}" if item.comment else ""
                    print(
                        f"[{item.submitted_at:%Y-%m-%d %H:%M}] {item.laboratory_id} "
                        f"попытка #{item.attempt}: {item.score:.2f} ({item.status}){comment}"
                    )
        case _:
            return False
    return True


def _handle_report(service: CourseService, tokens: list[str]) -> bool:
    match tokens:
        case ["report", "student", student_id]:
            rep = service.report_student(student_id)
            student = rep["student"]
            missing = ", ".join(lab.lab_id for lab in rep["missing_labs"]) or "нет"
            print(student.full_name)
            print(f"Выполнено работ: {rep['completed_labs']}/{rep['total_labs']}")
            print(f"Попыток: {rep['attempts_count']}")
            print(f"Лучший результат: {rep['best_score']:.2f}/{rep['best_lab_max']:g}")
            print(f"Средний результат: {rep['average_score']:.2f}")
            print(f"Несданные работы: {missing}")
        case ["report", "group"]:
            rep = service.report_group()
            leaders = (
                ", ".join(
                    f"{row['full_name']} ({row['student_id']}, {row['average_score']:.2f})"
                    for row in rep["leaders"]
                )
                or "нет данных"
            )
            print(
                f"Студентов: {rep['total_students']} (активных: {rep['active_students']})\n"
                f"Лабораторных работ: {rep['total_labs']}, попыток: {rep['total_attempts']}\n"
                f"Средний балл группы: {rep['group_average']:.2f}\n"
                f"Лидер(ы): {leaders}"
            )
            print("Распределение средних баллов:")
            for bucket, count in rep["distribution"].items():
                print(f"  {bucket}: {count}")
        case ["report", "lab", lab_id]:
            rep = service.report_lab(lab_id)
            lab = rep["lab"]
            print(
                f"{lab.lab_id}: {lab.title}\n"
                f"Попыток: {rep['attempts_count']}, сдали студентов: "
                f"{rep['students_attempted']}/{rep['total_students']}\n"
                f"Лучший результат: {rep['best_score']:.2f}/{lab.max_score:g}\n"
                f"Средний результат: {rep['average_score']:.2f}"
            )
            print("Распределение результатов (%):")
            for bucket, count in rep["distribution"].items():
                print(f"  {bucket}: {count}")
        case ["report", "missing"]:
            missing_map = service.report_missing()
            if not missing_map:
                print("Студенты не зарегистрированы.")
            else:
                for student_id, labs in missing_map.items():
                    names = ", ".join(lab.lab_id for lab in labs) or "все сданы"
                    print(f"{student_id}: {names}")
        case ["top"]:
            _print_top(service, 5)
        case ["top", raw_limit]:
            _print_top(service, _parse_int(raw_limit, "Лимит рейтинга"))
        case _:
            return False
    return True


def _handle_storage_and_state(service: CourseService, tokens: list[str]) -> bool:
    match tokens:
        case ["import", "students", raw_path]:
            _print_import_result("студенты", service.import_students(Path(raw_path)))
        case ["import", "submissions", raw_path]:
            _print_import_result("попытки", service.import_submissions(Path(raw_path)))
        case ["export", "json", raw_path]:
            service.export_json(Path(raw_path))
            print(f"Отчет экспортирован в JSON: {raw_path}")
        case ["export", "csv", raw_path]:
            service.export_csv(Path(raw_path))
            print(f"Отчет экспортирован в CSV: {raw_path}")
        case ["save"]:
            service.save()
            print("Данные сохранены.")
        case ["snapshot", "create"]:
            service.create_snapshot()
            print("Снимок состояния создан.")
        case ["snapshot", "restore"]:
            service.restore_snapshot()
            print("Состояние восстановлено из снимка.")
        case ["undo"]:
            service.undo()
            print("Последнее изменение отменено.")
        case _:
            return False
    return True


def _handle_memory(service: CourseService, tokens: list[str]) -> bool:
    match tokens:
        case ["memory"]:
            stats = service.memory_stats()
            print(
                f"Студенты: {stats['students_count']} (dict: {stats['students_dict_bytes']} байт)"
            )
            print(
                f"Работы: {stats['labs_count']} (dict: {stats['labs_dict_bytes']} байт)"
            )
            print(
                f"Попытки: {stats['submissions_count']} (list: {stats['submissions_list_bytes']} байт)"
            )
            print(f"Текущая память: {stats['current_bytes']:,} байт")
            print(f"Пиковая память: {stats['peak_bytes']:,} байт")
        case ["memory", "profile"]:
            prof = service.memory_profile()
            print(f"Профилирование отчета ({prof['sample_size']:,} записей):")
            print(
                f"  Список:    пик {prof['list_peak_bytes']:,} байт (сумма={prof['list_total']:.1f})"
            )
            print(
                f"  Генератор: пик {prof['gen_peak_bytes']:,} байт (сумма={prof['gen_total']:.1f})"
            )
            print(
                f"  Отношение пиковой памяти (список / генератор): {prof['ratio']:.1f}x"
            )
        case _:
            return False
    return True


def _handle_command(service: CourseService, tokens: list[str]) -> bool:
    """Выполняет разобранную команду. Возвращает False для завершения цикла."""
    match tokens:
        case ["help"]:
            print(HELP_TEXT)
            return True
        case ["exit"]:
            service.save()
            print("Работа завершена.")
            return False

    handlers = (
        _handle_student,
        _handle_lab,
        _handle_submission,
        _handle_report,
        _handle_storage_and_state,
        _handle_memory,
    )
    if not any(handler(service, tokens) for handler in handlers):
        print("Неизвестная команда или неверное число аргументов. Введите help.")
    return True


def _print_top(service: CourseService, limit: int) -> None:
    ranked = service.top_students(limit)
    if not ranked:
        print("Нет студентов с результатами для построения рейтинга.")
        return
    for rank, student, avg in ranked:
        print(
            f"{rank}. {student.full_name} ({student.student_id}, {student.group}) — {avg:.2f}"
        )


def run_cli(service: CourseService) -> None:
    """Запускает основной интерактивный цикл чтения и выполнения команд."""
    print(f"CourseTracker {__version__}")
    print("Введите help для просмотра команд.\n")

    while True:
        try:
            raw_line = input("course-tracker> ")
        except EOFError:
            print()
            service.save()
            print("Работа завершена.")
            break
        except KeyboardInterrupt:
            print("\nПрервано пользователем. Используйте exit для сохранения и выхода.")
            continue

        stripped = raw_line.strip()
        if not stripped:
            continue

        try:
            tokens = shlex.split(stripped)
        except ValueError as err:
            print(f"Ошибка разбора команды: {err}")
            continue

        try:
            should_continue = _handle_command(service, tokens)
        except CourseTrackerError as err:
            print(f"Ошибка: {err}")
            continue

        if not should_continue:
            break
