# Лабораторная работа № 5. Итоговое консольное приложение «CourseTracker»

## Цель работы

Объединить основные механизмы Python в законченном программном продукте: от типов данных, ссылочной модели и алгоритмов до итераторов, объектной модели, исключений, файлов, тестирования и организации проекта.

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

## Вывод

В приложении `CourseTracker` на практике объединены все ключевые разделы курса Python: строгие модели данных с инвариантами (`dataclass`, `InitVar`), выбор структур данных под требования сложности (`dict`, `set`, `list`, `tuple`), ссылочная модель и глубокое копирование (`copy.deepcopy`) для независимых снимков и отката транзакций, протоколы итерации и ленивые генераторы (обеспечившие снижение пиковой памяти отчёта в `6756x` по `tracemalloc`), собственная иерархия исключений, атомарное файловое хранилище JSON и отказоустойчивый обмен через CSV, логирование через декоратор, модульное тестирование в `pytest` и слоистая архитектура, отделяющая CLI от бизнес-логики.
