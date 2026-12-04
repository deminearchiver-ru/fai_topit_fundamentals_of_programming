from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass


@dataclass(frozen=True)
class Submission:
    """Запись об одной попытке сдачи лабораторной работы."""

    student_id: str
    laboratory_id: str
    attempt: int
    score: float
    comment: str = ""

    def __post_init__(self) -> None:
        """Проверяет инварианты попытки сдачи после создания объекта."""
        if not self.student_id.strip():
            raise ValueError("Идентификатор студента не может быть пустым.")
        if not self.laboratory_id.strip():
            raise ValueError("Идентификатор лабораторной работы не может быть пустым.")
        if self.attempt <= 0:
            raise ValueError("Номер попытки должен быть положительным.")
        if not 0.0 <= self.score <= 100.0:
            raise ValueError("Результат должен находиться в диапазоне от 0 до 100.")


class Student:
    """Студент курса и история его сдач лабораторных работ."""

    def __init__(self, student_id: str, name: str) -> None:
        """Создает студента с проверкой идентификатора и имени."""
        if not self.is_valid_id(student_id):
            raise ValueError(f"Некорректный идентификатор студента: {student_id!r}.")
        cleaned_name = name.strip()
        if not cleaned_name:
            raise ValueError("Имя студента не может быть пустым.")
        self.student_id = student_id
        self.name = cleaned_name
        self._submissions: list[Submission] = []

    @classmethod
    def from_full_name(cls, student_id: str, full_name: str) -> Student:
        """Создает студента, нормализуя лишние пробелы в полном имени."""
        normalized = " ".join(full_name.split())
        return cls(student_id, normalized)

    @staticmethod
    def is_valid_id(student_id: str) -> bool:
        """Проверяет, что идентификатор не пуст и состоит из букв, цифр, '_' или '-'."""
        return bool(student_id) and all(ch.isalnum() or ch in "_-" for ch in student_id)

    def add_submission(self, submission: Submission) -> None:
        """Добавляет попытку сдачи, проверяя принадлежность студенту."""
        if submission.student_id != self.student_id:
            raise ValueError(
                f"Попытка относится к студенту {submission.student_id!r}, а не к {self.student_id!r}."
            )
        self._submissions.append(submission)

    @property
    def submissions(self) -> tuple[Submission, ...]:
        """Возвращает неизменяемый снимок списка сдач студента."""
        return tuple(self._submissions)

    @property
    def average_score(self) -> float:
        """Вычисляет средний балл по всем попыткам студента."""
        if not self._submissions:
            return 0.0
        return sum(item.score for item in self._submissions) / len(self._submissions)

    def best_score(self, laboratory_id: str) -> float | None:
        """Возвращает лучший балл по указанной лабораторной работе или None."""
        scores = [
            item.score
            for item in self._submissions
            if item.laboratory_id == laboratory_id
        ]
        return max(scores) if scores else None

    def sorted_submissions(self) -> list[Submission]:
        """Возвращает новый список сдач, отсортированный по (attempt, score)."""
        return sorted(self._submissions, key=lambda item: (item.attempt, item.score))

    def __len__(self) -> int:
        """Возвращает количество попыток сдачи студента."""
        return len(self._submissions)

    def __iter__(self) -> Iterator[Submission]:
        """Позволяет обходить попытки сдачи студента в порядке добавления."""
        return iter(self._submissions)

    def __str__(self) -> str:
        """Возвращает человекочитаемое описание студента."""
        return f"{self.name} ({self.student_id}): попыток={len(self)}, средний балл={self.average_score:.1f}"

    def __repr__(self) -> str:
        """Возвращает отладочное представление студента."""
        return (
            f"Student(student_id={self.student_id!r}, name={self.name!r}, "
            f"submissions={len(self)})"
        )


class Course:
    """Учебный курс, хранящий зарегистрированных студентов по идентификатору."""

    def __init__(self, title: str) -> None:
        """Создает курс с непустым названием."""
        cleaned_title = title.strip()
        if not cleaned_title:
            raise ValueError("Название курса не может быть пустым.")
        self.title = cleaned_title
        self._students: dict[str, Student] = {}

    def add_student(self, student: Student) -> None:
        """Регистрирует студента в курсе, запрещая дублирование идентификатора."""
        if student.student_id in self._students:
            raise ValueError(
                f"Студент {student.student_id!r} уже зарегистрирован в курсе."
            )
        self._students[student.student_id] = student

    def get_student(self, student_id: str) -> Student:
        """Возвращает студента по идентификатору или возбуждает KeyError."""
        if student_id not in self._students:
            raise KeyError(f"Студент {student_id!r} не найден в курсе.")
        return self._students[student_id]

    def submit(self, submission: Submission) -> None:
        """Регистрирует сдачу лабораторной работы для соответствующего студента."""
        student = self.get_student(submission.student_id)
        student.add_submission(submission)

    def top_students(self, limit: int = 3) -> list[Student]:
        """Возвращает до limit студентов с наибольшим средним баллом."""
        if limit < 0:
            raise ValueError("Параметр limit не может быть отрицательным.")
        ranked = sorted(
            self._students.values(),
            key=lambda student: (-student.average_score, student.student_id),
        )
        return ranked[:limit]

    def __contains__(self, student_id: object) -> bool:
        """Проверяет, зарегистрирован ли студент с указанным идентификатором."""
        return student_id in self._students

    def __len__(self) -> int:
        """Возвращает количество студентов в курсе."""
        return len(self._students)

    def __iter__(self) -> Iterator[Student]:
        """Позволяет обходить всех зарегистрированных студентов курса."""
        return iter(self._students.values())


if __name__ == "__main__":
    print("=== Проверка статического метода и альтернативного конструктора ===")
    print("is_valid_id('st_01'):", Student.is_valid_id("st_01"))
    print("is_valid_id('bad id'):", Student.is_valid_id("bad id"))

    anna = Student.from_full_name("st_01", "  Анна   Смирнова  ")
    boris = Student("st_02", "Борис Иванов")
    daria = Student("st_03", "Дарья Петрова")

    course = Course("Основы программирования")
    for student in (anna, boris, daria):
        course.add_student(student)

    print("\n=== Регистрация сдач и работа протоколов Python ===")
    s1 = Submission(
        "st_01", "lab_04", attempt=2, score=92.0, comment="Исправлены замечания"
    )
    s2 = Submission("st_01", "lab_04", attempt=1, score=78.0, comment="Первая версия")
    s3 = Submission("st_01", "lab_03", attempt=1, score=88.0)
    course.submit(s1)
    course.submit(s2)
    course.submit(s3)
    course.submit(Submission("st_02", "lab_04", attempt=1, score=95.0))
    course.submit(Submission("st_03", "lab_04", attempt=1, score=81.0))

    print(f"Курс '{course.title}': len(course)={len(course)}")
    print("'st_01' in course:", "st_01" in course)
    print("'st_99' in course:", "st_99" in course)
    print("Обход студентов (iter/for):", [student.student_id for student in course])
    print("str(anna):", str(anna))
    print("repr(anna):", repr(anna))
    print("len(anna):", len(anna))
    print("best_score('lab_04') у Анны:", anna.best_score("lab_04"))
    print("Тип anna.submissions:", type(anna.submissions).__name__)

    print("\n=== Сравнение и сортировка без мутации внутреннего списка ===")
    s2_copy = Submission(
        "st_01", "lab_04", attempt=1, score=78.0, comment="Первая версия"
    )
    print("s2 == s2_copy:", s2 == s2_copy)
    print("s1 == s2:", s1 == s2)
    print("Порядок добавления:", [(item.attempt, item.score) for item in anna])
    print(
        "Отсортированный вид:",
        [(item.attempt, item.score) for item in anna.sorted_submissions()],
    )
    print(
        "Внутренний порядок после сортировки:",
        [(item.attempt, item.score) for item in anna],
    )

    print("\n=== Рейтинг студентов ===")
    for rank, student in enumerate(course.top_students(limit=3), start=1):
        print(f"{rank}. {student}")

    print("\n=== Проверка защиты инвариантов ===")
    try:
        Submission("st_01", "lab_04", attempt=1, score=120.0)
    except ValueError as err:
        print("Некорректный балл -> ValueError:", err)

    try:
        anna.add_submission(Submission("st_02", "lab_04", attempt=1, score=80.0))
    except ValueError as err:
        print("Чужая сдача -> ValueError:", err)
