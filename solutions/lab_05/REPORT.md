# Лабораторная работа № 5. Итоговое консольное приложение «CourseTracker»

## Цель работы

Объединить основные механизмы Python в законченном программном продукте: от типов данных, ссылочной модели и алгоритмов до итераторов, объектной модели, исключений, файлов, тестирования и организации проекта.

## Архитектура приложения

### Иерархия исключений

Все прикладные ошибки наследуются от `CourseTrackerError(Exception)`, что позволяет CLI перехватывать их единым обработчиком и выводить понятное сообщение без аварийного завершения:

- `ValidationError` — нарушение инвариантов моделей (пустые поля, пробелы в идентификаторе, балл вне диапазона, некорректная дата, пустой тег, неактивный студент при сдаче);
- `DuplicateError` — повторная регистрация существующего `student_id` или `lab_id`;
- `NotFoundError` — обращение к несуществующему студенту, лабораторной работе или попытке;
- `StorageError` — ошибки чтения/записи файлов JSON и CSV, повреждённый формат состояния.

## Тестирование

### Таблица тестовых сценариев

| № | Тест | Проверяемый сценарий | Результат |
| --: | ---- | -------------------- | --------- |
| 1 | `test_student_is_created` | Создание корректного объекта `Student` | PASSED |
| 2 | `test_student_rejects_empty_id_spaces_and_empty_name` | Отклонение пустого ID, пробелов в ID, пустого имени и группы (`ValidationError`) | PASSED |
| 3 | `test_lab_work_is_created_with_normalized_tags` | Создание `LabWork` и нормализация/дедупликация тегов | PASSED |
| 4 | `test_lab_work_rejects_non_positive_max_score_and_empty_tag` | Отклонение `max_score <= 0` и пустого тега (`ValidationError`) | PASSED |
| 5 | `test_submission_rejects_out_of_range_score` | Отклонение балла `101` и `-1` (`ValidationError`) | PASSED |
| 6 | `test_course_special_methods_and_independent_iteration` | Проверка `len()`, `in`, многократного и независимого обхода `Course` | PASSED |
| 7 | `test_submission_history_supports_repeated_independent_traversal` | Повторный и независимый обход `SubmissionHistory` | PASSED |
| 8 | `test_duplicate_student_registration_is_rejected` | Отклонение повторной регистрации `student_id` (`DuplicateError`) | PASSED |
| 9 | `test_multiple_attempts_and_best_score` | Автонумерация нескольких попыток и выбор лучшего балла | PASSED |
| 10 | `test_student_average_score_uses_best_per_lab` | Средний балл по лучшим результатам сданных работ (`pytest.approx`) | PASSED |
| 11 | `test_missing_labs_list` | Получение списка несданных лабораторных работ | PASSED |
| 12 | `test_top_students_keeps_multiple_leaders_on_tie` | Сохранение всех лидеров при равном среднем балле | PASSED |
| 13 | `test_deactivated_student_cannot_submit_but_stays_in_history` | Запрет новых сдач для деактивированного студента при сохранении истории | PASSED |
| 14 | `test_snapshot_independence_undo_and_transaction_rollback` | Независимость снимка, работа `undo()` и откат `transaction()` при искусственной ошибке | PASSED |

### Результат запуска `pytest`

```bash
$ pytest -v
============================= test session starts ==============================
platform linux -- Python 3.14.10, pytest-9.2.0, pluggy-1.7.0 -- .../python
rootdir: .../solutions/lab_05
configfile: pyproject.toml
collected 14 items

tests/test_models.py::test_student_is_created PASSED                     [  7%]
tests/test_models.py::test_student_rejects_empty_id_spaces_and_empty_name PASSED [ 14%]
tests/test_models.py::test_lab_work_is_created_with_normalized_tags PASSED [ 21%]
tests/test_models.py::test_lab_work_rejects_non_positive_max_score_and_empty_tag PASSED [ 28%]
tests/test_models.py::test_submission_rejects_out_of_range_score PASSED  [ 35%]
tests/test_models.py::test_course_special_methods_and_independent_iteration PASSED [ 42%]
tests/test_models.py::test_submission_history_supports_repeated_independent_traversal PASSED [ 50%]
tests/test_services.py::test_duplicate_student_registration_is_rejected PASSED [ 57%]
tests/test_services.py::test_multiple_attempts_and_best_score PASSED     [ 64%]
tests/test_services.py::test_student_average_score_uses_best_per_lab PASSED [ 71%]
tests/test_services.py::test_missing_labs_list PASSED                    [ 78%]
tests/test_services.py::test_top_students_keeps_multiple_leaders_on_tie PASSED [ 85%]
tests/test_services.py::test_deactivated_student_cannot_submit_but_stays_in_history PASSED [ 92%]
tests/test_services.py::test_snapshot_independence_undo_and_transaction_rollback PASSED [100%]

============================== 14 passed in 0.03s ==============================
```

## Демонстрация работы консольного приложения

```text
$ python -m course_tracker
CourseTracker 1.0
Введите help для просмотра команд.

course-tracker> student add s001 "Анна Смирнова" P3120
Студент s001 добавлен.
course-tracker> lab add lab_01 "Базовые типы" 100 2026-10-15 python,types "Основы типов Python"
Лабораторная работа lab_01 добавлена.
course-tracker> lab add lab_02 "Объекты и память" 100 2026-10-25 python,memory "Ссылки и копирование"
Лабораторная работа lab_02 добавлена.
course-tracker> submit s001 lab_01 87.5 "Первая попытка"
Сохранена попытка № 1.
course-tracker> submission accept s001 lab_01 1
Попытка принята.
course-tracker> import students data/students.csv
Импорт (студенты): принято=3, отклонено=1
  Строка 4: Идентификатор студента не может быть пустым или содержать пробелы.
course-tracker> import submissions data/submissions.csv
Импорт (попытки): принято=3, отклонено=1
  Строка 4: Результат должен находиться в диапазоне от 0 до 100.
course-tracker> student list name
s001 | Анна Смирнова | P3120 | активен | с 2026-12-04
s002 | Борис Иванов | P3120 | активен | с 2026-12-04
s003 | Дарья Петрова | P3121 | активен | с 2026-12-04
s005 | Иван Сидоров | P3120 | активен | с 2026-12-04
course-tracker> student search смир
s001 | Анна Смирнова | P3120 | активен | с 2026-12-04
course-tracker> lab search python
lab_01 | Базовые типы | макс: 100 | до 2026-10-15 | теги: python, types
lab_02 | Объекты и память | макс: 100 | до 2026-10-25 | теги: memory, python
course-tracker> history s001
[2026-12-04 22:28] lab_01 попытка #1: 87.50 (accepted) | Первая попытка
course-tracker> report student s001
Анна Смирнова
Выполнено работ: 1/2
Попыток: 1
Лучший результат: 87.50/100
Средний результат: 87.50
Несданные работы: lab_02
course-tracker> report group
Студентов: 4 (активных: 4)
Лабораторных работ: 2, попыток: 4
Средний балл группы: 89.88
Лидер(ы): Борис Иванов (s002, 95.00), Иван Сидоров (s005, 95.00)
Распределение средних баллов:
  0-59: 0
  60-74: 0
  75-89: 2
  90-100: 2
course-tracker> report lab lab_01
lab_01: Базовые типы
Попыток: 4, сдали студентов: 4/4
Лучший результат: 95.00/100
Средний результат: 89.88
Распределение результатов (%):
  0-59: 0
  60-74: 0
  75-89: 2
  90-100: 2
course-tracker> report missing
s001: lab_02
s002: lab_02
s003: lab_02
s005: lab_02
course-tracker> top 5
1. Борис Иванов (s002, P3120) — 95.00
1. Иван Сидоров (s005, P3120) — 95.00
3. Анна Смирнова (s001, P3120) — 87.50
4. Дарья Петрова (s003, P3121) — 82.00
course-tracker> snapshot create
Снимок состояния создан.
course-tracker> student add s099 "Временный Студент" P3129
Студент s099 добавлен.
course-tracker> undo
Последнее изменение отменено.
course-tracker> student deactivate s003
Студент s003 деактивирован.
course-tracker> snapshot restore
Состояние восстановлено из снимка.
course-tracker> export json exports/report.json
Отчет экспортирован в JSON: exports/report.json
course-tracker> export csv exports/report.csv
Отчет экспортирован в CSV: exports/report.csv
course-tracker> memory
Студенты: 4 (dict: 184 байт)
Работы: 2 (dict: 184 байт)
Попытки: 4 (list: 88 байт)
Текущая память: 176,085 байт
Пиковая память: 444,807 байт
course-tracker> memory profile
Профилирование отчета (20,000 записей):
  Список:    пик 5,269,848 байт (сумма=1599868.0)
  Генератор: пик 780 байт (сумма=1599868.0)
  Отношение пиковой памяти (список / генератор): 6756.2x
course-tracker> unknown cmd
Неизвестная команда или неверное число аргументов. Введите help.
course-tracker> save
Данные сохранены.
course-tracker> exit
Работа завершена.
```

После повторного запуска `python -m course_tracker` состояние автоматически восстанавливается из `data/state.json`: временный студент `s099` отсутствует (отменён командой `undo`), а `s003` остаётся активным (восстановлен через `snapshot restore`).

## Найденные и исправленные дефекты

1. **Неверный максимум шкалы в отчёте студента (`services.py:report_student`).**
   В первоначальном варианте знаменатель `best_lab_max` вычислялся как максимум `max_score` среди всех сданных студентом работ, а не `max_score` той работы, по которой достигнут лучший балл `overall_best`. При разных шкалах лабораторных (например, 50 и 100 баллов) отчёт выводил неверный знаменатель. Исправлено: сначала находится `best_lab_id = max(best_by_lab, key=lambda lab_id: best_by_lab[lab_id])`, после чего берётся `self.course.labs[best_lab_id].max_score`.

2. **Точное сравнение вещественных средних баллов при определении лидеров (`services.py:top_students`, `report_group`).**
   Сравнение средних баллов через `avg < prev_score` и `==` чувствительно к двоичной погрешности чисел `float` стандарта IEEE 754 (например, `(70.1 + 70.2) / 2` даёт `70.14999999999999` вместо `70.15`), что могло разделить математически равных лидеров на разные места рейтинга. Исправлено на сравнение через `math.isclose(..., abs_tol=1e-9)`.

## Вывод

В приложении `CourseTracker` на практике объединены все ключевые разделы курса Python: строгие модели данных с инвариантами (`dataclass`, `InitVar`), выбор структур данных под требования сложности (`dict`, `set`, `list`, `tuple`), ссылочная модель и глубокое копирование (`copy.deepcopy`) для независимых снимков и отката транзакций, протоколы итерации и ленивые генераторы (обеспечившие снижение пиковой памяти отчёта в `6756x` по `tracemalloc`), собственная иерархия исключений, атомарное файловое хранилище JSON и отказоустойчивый обмен через CSV, логирование через декоратор, модульное тестирование в `pytest` и слоистая архитектура, отделяющая CLI от бизнес-логики.
