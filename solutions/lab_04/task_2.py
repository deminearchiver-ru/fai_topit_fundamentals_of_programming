from __future__ import annotations


class StepRangeIterator:
    """Итератор, хранящий текущее состояние обхода диапазона StepRange."""

    def __init__(self, start: int, stop: int, step: int) -> None:
        """Инициализирует итератор начальной позицией, границей и шагом."""
        self._current = start
        self._stop = stop
        self._step = step

    @property
    def current(self) -> int:
        """Возвращает следующее значение, которое будет выдано итератором."""
        return self._current

    def __iter__(self) -> StepRangeIterator:
        """Возвращает сам объект итератора согласно протоколу итерации."""
        return self

    def __next__(self) -> int:
        """Возвращает очередной элемент диапазона или возбуждает StopIteration."""
        if (self._step > 0 and self._current >= self._stop) or (
            self._step < 0 and self._current <= self._stop
        ):
            raise StopIteration
        value = self._current
        self._current += self._step
        return value


class StepRange:
    """Ленивая последовательность целых чисел с произвольным ненулевым шагом."""

    def __init__(self, start: int, stop: int, step: int = 1) -> None:
        """Создает диапазон от start до stop (не включая) с шагом step."""
        if step == 0:
            raise ValueError("Шаг не может быть равен нулю.")
        self.start = start
        self.stop = stop
        self.step = step

    def __iter__(self) -> StepRangeIterator:
        """Создает новый независимый итератор для обхода диапазона."""
        return StepRangeIterator(self.start, self.stop, self.step)

    def __len__(self) -> int:
        """Вычисляет количество элементов диапазона за O(1)."""
        if self.step > 0:
            if self.start >= self.stop:
                return 0
            return (self.stop - self.start - 1) // self.step + 1
        if self.start <= self.stop:
            return 0
        return (self.start - self.stop - 1) // (-self.step) + 1

    def __contains__(self, value: object) -> bool:
        """Проверяет принадлежность целого числа диапазону вычислением за O(1)."""
        if not isinstance(value, int) or isinstance(value, bool):
            return False
        if self.step > 0:
            return (
                self.start <= value < self.stop
                and (value - self.start) % self.step == 0
            )
        return (
            self.stop < value <= self.start and (self.start - value) % (-self.step) == 0
        )

    def __repr__(self) -> str:
        """Возвращает однозначное строковое представление диапазона."""
        return f"StepRange({self.start}, {self.stop}, {self.step})"


def linear_contains_with_steps(sequence: StepRange, target: int) -> tuple[bool, int]:
    """Проверяет принадлежность последовательным обходом и возвращает число шагов."""
    steps = 0
    for item in sequence:
        steps += 1
        if item == target:
            return True, steps
    return False, steps


if __name__ == "__main__":
    print("=== Базовые случаи StepRange ===")
    cases = [
        StepRange(2, 11, 3),
        StepRange(0, 5, 1),
        StepRange(5, 0, -1),
        StepRange(0, 0, 1),
        StepRange(0, 5, -1),
    ]
    for sr in cases:
        print(f"{sr!r} -> {list(sr)} (len={len(sr)})")

    try:
        StepRange(0, 5, 0)
    except ValueError as err:
        print(f"StepRange(0, 5, 0) -> ValueError: {err}")

    print("\n=== Повторный обход ===")
    numbers = StepRange(2, 11, 3)
    print("1-й обход:", list(numbers))
    print("2-й обход:", list(numbers))

    print("\n=== Два независимых итератора ===")
    it1 = iter(numbers)
    it2 = iter(numbers)
    print(f"Старт:      it1.current={it1.current}, it2.current={it2.current}")
    print(
        f"next(it1) -> {next(it1)} | it1.current={it1.current}, it2.current={it2.current}"
    )
    print(
        f"next(it1) -> {next(it1)} | it1.current={it1.current}, it2.current={it2.current}"
    )
    print(
        f"next(it2) -> {next(it2)} | it1.current={it1.current}, it2.current={it2.current}"
    )
    print(
        f"next(it1) -> {next(it1)} | it1.current={it1.current}, it2.current={it2.current}"
    )
    print(
        f"next(it2) -> {next(it2)} | it1.current={it1.current}, it2.current={it2.current}"
    )
    print(
        f"next(it2) -> {next(it2)} | it1.current={it1.current}, it2.current={it2.current}"
    )

    print("\n=== Проверка __contains__ и сравнение числа операций ===")
    large = StepRange(0, 1_000_000, 3)
    print(f"Диапазон: {large!r}, длина: {len(large)}")
    for target in (999_999, 999_998):
        fast_result = target in large
        slow_result, slow_steps = linear_contains_with_steps(large, target)
        print(
            f"target={target}: __contains__ -> {fast_result} (1 проверка), "
            f"обход -> {slow_result} ({slow_steps} шагов)"
        )
