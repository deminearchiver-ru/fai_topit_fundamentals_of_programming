# Лабораторная работа № 5. Итоговое консольное приложение «CourseTracker»

## Цель работы

Объединить основные механизмы Python в законченном программном продукте: от типов данных, ссылочной модели и алгоритмов до итераторов, объектной модели, исключений, файлов, тестирования и организации проекта.

## Архитектура приложения

### Диаграмма классов

```mermaid
classDiagram
    class CourseTrackerError
    class ValidationError
    class DuplicateError
    class NotFoundError
    class StorageError
    CourseTrackerError <|-- ValidationError
    CourseTrackerError <|-- DuplicateError
    CourseTrackerError <|-- NotFoundError
    CourseTrackerError <|-- StorageError

    class Student {
        +str student_id
        +str full_name
        +str group
        +date registered_at
        +bool active
    }
    class LabWork {
        +str lab_id
        +str title
        +float max_score
        +date deadline
        +set~str~ tags
        +str description
    }
    class Submission {
        +str student_id
        +str laboratory_id
        +int attempt
        +float score
        +str comment
        +str status
        +datetime submitted_at
    }
    class SubmissionHistory {
        -tuple~Submission~ _submissions
        +__iter__() Iterator~Submission~
        +__len__() int
    }
    class Course {
        +dict~str, Student~ students
        +dict~str, LabWork~ labs
        +list~Submission~ submissions
        +__len__() int
        +__contains__(student_id) bool
        +__iter__() Iterator~Student~
        +iter_submissions() Iterator~Submission~
        +clone() Course
    }
    class CourseService {
        +Course course
        +Path state_path
        -list~Course~ _undo_stack
        -Course _manual_snapshot
        +transaction() ContextManager
        +add_student() Student
        +add_lab() LabWork
        +submit() Submission
        +report_student() dict
        +report_group() dict
        +top_students() list
        +undo() None
        +memory_stats() dict
        +memory_profile() dict
    }

    Course "1" *-- "0..*" Student : students
    Course "1" *-- "0..*" LabWork : labs
    Course "1" *-- "0..*" Submission : submissions
    CourseService "1" *-- "1" Course : управляет
    SubmissionHistory ..> Submission : лениво обходит
```

### Диаграмма зависимостей модулей

```mermaid
flowchart TD
    MAIN["__main__.py"] --> CLI["cli.py"]
    MAIN --> SRV["services.py"]
    CLI --> SRV
    CLI --> EXC["exceptions.py"]
    SRV --> MOD["models.py"]
    SRV --> STR["storage.py"]
    SRV --> EXC
    STR --> MOD
    STR --> EXC
    MOD --> EXC
```

Приложение разделено на слои без циклических зависимостей: `models.py` описывает сущности и их инварианты, `storage.py` отвечает за сериализацию JSON/CSV и атомарную запись, `services.py` реализует бизнес-логику, отчёты, транзакции, логирование и профилирование памяти, а `cli.py` отвечает только за разбор команд и вывод.

### Обоснование выбора коллекций

| Данные | Коллекция | Обоснование |
| ------ | --------- | ----------- |
| Студенты (`Course.students`) | `dict[str, Student]` | Поиск, проверка уникальности (`in`) и доступ по `student_id` за $O(1)$ в среднем |
| Лабораторные (`Course.labs`) | `dict[str, LabWork]` | Поиск и проверка уникальности по `lab_id` за $O(1)$ |
| Попытки сдачи (`Course.submissions`) | `list[Submission]` | Сохраняет хронологический порядок добавления, допускает несколько попыток по одной паре `(student_id, lab_id)`, добавление в конец за $O(1)$ |
| Теги работы (`LabWork.tags`) | `set[str]` | Гарантирует отсутствие дубликатов и проверку принадлежности тега за $O(1)$ |
| Допустимые статусы (`VALID_STATUSES`) | `frozenset[str]` | Неизменяемый набор констант с проверкой за $O(1)$ |
| Стек отмены (`_undo_stack`) | `list[Course]` | Стек LIFO: `append()` и `pop()` с конца за $O(1)$ |
| Снимок истории (`SubmissionHistory._submissions`) | `tuple[Submission, ...]` | Защищает историю от внешней мутации и допускает многократный независимый обход |

### Иерархия исключений

Все прикладные ошибки наследуются от `CourseTrackerError(Exception)`, что позволяет CLI перехватывать их единым обработчиком и выводить понятное сообщение без аварийного завершения:

- `ValidationError` — нарушение инвариантов моделей (пустые поля, пробелы в идентификаторе, балл вне диапазона, некорректная дата, пустой тег, неактивный студент при сдаче);
- `DuplicateError` — повторная регистрация существующего `student_id` или `lab_id`;
- `NotFoundError` — обращение к несуществующему студенту, лабораторной работе или попытке;
- `StorageError` — ошибки чтения/записи файлов JSON и CSV, повреждённый формат состояния.

## Алгоритмы и оценка сложности

### Алгоритм 1. Построение рейтинга студентов (`top_students`)

```text
АЛГОРИТМ top_students(course, limit)
    scored <- пустой список
    ДЛЯ КАЖДОГО student ИЗ course.students.values() ВЫПОЛНЯТЬ
        best_by_lab <- словарь лучших баллов студента по каждой работе
        ЕСЛИ best_by_lab НЕ ПУСТ ТО
            avg <- сумма(best_by_lab) / длина(best_by_lab)
            добавить (student, avg) в scored
    ОТСОРТИРОВАТЬ scored по ключу (-avg, student.student_id)
    ranked <- пустой список
    prev_score <- None
    current_rank <- 0
    ДЛЯ position, (student, avg) ИЗ нумерации(scored, с 1) ВЫПОЛНЯТЬ
        ЕСЛИ prev_score == None ИЛИ НЕ isclose(avg, prev_score) ТО
            current_rank <- position
            prev_score <- avg
        ЕСЛИ current_rank > limit ТО
            ПРЕРВАТЬ
        добавить (current_rank, student, avg) в ranked
    ВЕРНУТЬ ranked
```

- **Временная сложность:** $O(S \cdot M + S \log S)$, где $S$ — число студентов, $M$ — число попыток сдачи (на каждом студенте обход `iter_submissions`, затем Timsort по $S$ элементам).
- **Дополнительная память:** $O(S + L)$, где $L$ — число лабораторных работ (список пар `scored` и временный словарь `best_by_lab`).

### Алгоритм 2. Регистронезависимый поиск лабораторных работ (`search_labs`)

```text
АЛГОРИТМ search_labs(course, query)
    needle <- нижний_регистр(убрать_пробелы(query))
    matched <- пустой список
    ДЛЯ КАЖДОГО lab ИЗ отсортированных(course.labs.values()) ВЫПОЛНЯТЬ
        ЕСЛИ needle В нижний_регистр(lab.lab_id)
           ИЛИ needle В нижний_регистр(lab.title)
           ИЛИ needle В нижний_регистр(lab.description)
           ИЛИ СУЩЕСТВУЕТ tag В lab.tags ТАКОЙ ЧТО needle В tag ТО
            добавить lab в matched
    ВЕРНУТЬ matched
```

- **Временная сложность:** $O(L \log L + L \cdot (K + T))$, где $L$ — число лабораторных работ, $K$ — средняя длина текстовых полей, $T$ — среднее число тегов у работы.
- **Дополнительная память:** $O(L)$ на отсортированный список и результат.

## Ссылочная модель, снимки и транзакции

### Схема ссылок текущего состояния и независимого снимка

Для команд `snapshot create`, `undo` и отката `transaction()` используется `Course.clone()`, вызывающий `copy.deepcopy(self)`. В результате создаются полностью независимые копии внешнего контейнера `Course`, словарей `students` и `labs`, списка `submissions` и всех вложенных объектов (`Student`, `LabWork`, `Submission`), поэтому изменение текущего состояния не затрагивает снимок:

```mermaid
flowchart LR
    SRV["CourseService"]
    CUR["self.course (Course #1)"]
    SNAP["_manual_snapshot (Course #2)"]

    ST1["students dict #1"]
    SUB1["submissions list #1"]
    S1A["Student('s001', active=False)"]
    S2A["Student('s002', active=True)"]

    ST2["students dict #2"]
    SUB2["submissions list #2"]
    S1B["Student('s001', active=True)"]

    SRV -->|"course"| CUR
    SRV -->|"_manual_snapshot"| SNAP
    CUR --> ST1
    CUR --> SUB1
    ST1 --> S1A
    ST1 --> S2A
    SNAP --> ST2
    SNAP --> SUB2
    ST2 --> S1B
```

### Атомарное сохранение и транзакция с откатом

1. **Атомарное сохранение (`storage._atomic_write_text`):** данные сначала полностью записываются во временный файл `.state.json.<random>.tmp` в той же директории, сбрасываются на диск (`flush()` и `os.fsync()`), после чего выполняется атомарная подмена целевого файла через `os.replace()`. Если запись прервётся ошибкой, временный файл удаляется, а исходный `data/state.json` остаётся неповреждённым.
2. **Транзакция (`CourseService.transaction`):** контекстный менеджер перед блоком изменений сохраняет независимый снимок `backup = self.course.clone()`. При любом исключении внутри блока `self.course` восстанавливается из `backup` (изменения откатываются), а при успешном завершении `backup` помещается в стек `_undo_stack` для поддержки команды `undo`.

## Анализ памяти (список против генератора)

Команда `memory` выводит число основных объектов (`students`, `labs`, `submissions`), размер внешних контейнеров через `sys.getsizeof()`, а также текущую и пиковую память процесса через `tracemalloc`.

Команда `memory profile` сравнивает пиковое потребление памяти при агрегации отчёта из `20 000` записей через материализацию полного списка и через ленивый генератор:

| Способ получения отчёта (`20 000` записей) | Итоговая сумма | Пиковая память (`tracemalloc`) | Отношение |
| ------------------------------------------ | -------------: | -----------------------------: | --------: |
| Список (`list(...)`) | `1599868.0` | `5 269 848` байт (`5 146.3 КБ`) | `6756.2x` |
| Генератор (ленивый обход) | `1599868.0` | `780` байт (`0.8 КБ`) | `1x` |

Оба варианта дают идентичную сумму, но генератор не создаёт в памяти список из `20 000` словарей, снижая пиковое потребление памяти более чем в 6700 раз.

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
