from collections import deque
from collections.abc import Callable, Iterable, Iterator
import tracemalloc
from typing import TypeVar

T = TypeVar("T")


def read_measurements(lines: Iterable[str]) -> Iterator[float]:
    """Преобразует непустые строки в вещественные числа."""
    for line in lines:
        stripped = line.strip()
        if stripped:
            yield float(stripped)


def filter_range(
    values: Iterable[float], minimum: float, maximum: float
) -> Iterator[float]:
    """Пропускает только значения из закрытого диапазона."""
    if minimum > maximum:
        raise ValueError("Нижняя граница диапазона не может превышать верхнюю.")
    for value in values:
        if minimum <= value <= maximum:
            yield value


def moving_average(values: Iterable[float], window_size: int) -> Iterator[float]:
    """Выдает скользящее среднее для заданного размера окна."""
    if window_size <= 0:
        raise ValueError("Размер окна должен быть положительным целым числом.")
    window: deque[float] = deque(maxlen=window_size)
    for value in values:
        window.append(value)
        if len(window) == window_size:
            yield sum(window) / window_size


def take(n: int, iterable: Iterable[T]) -> Iterator[T]:
    """Лениво выдает первые n элементов итерируемого объекта."""
    if n < 0:
        raise ValueError("Количество элементов не может быть отрицательным.")
    if n == 0:
        return
    for index, item in enumerate(iterable, start=1):
        yield item
        if index >= n:
            break


def drop(n: int, iterable: Iterable[T]) -> Iterator[T]:
    """Лениво пропускает первые n элементов и выдает остальные."""
    if n < 0:
        raise ValueError(
            "Количество пропускаемых элементов не может быть отрицательным."
        )
    iterator = iter(iterable)
    for _ in range(n):
        try:
            next(iterator)
        except StopIteration:
            return
    yield from iterator


def batch(iterable: Iterable[T], size: int) -> Iterator[list[T]]:
    """Разбивает итерируемый объект на пакеты длиной не более size."""
    if size <= 0:
        raise ValueError("Размер пакета должен быть положительным целым числом.")
    chunk: list[T] = []
    for item in iterable:
        chunk.append(item)
        if len(chunk) == size:
            yield chunk
            chunk = []
    if chunk:
        yield chunk


def build_pipeline(
    lines: Iterable[str],
    minimum: float = 0.0,
    maximum: float = 50.0,
    window_size: int = 2,
) -> Iterator[float]:
    """Собирает ленивый конвейер обработки измерений."""
    numbers = read_measurements(lines)
    filtered = filter_range(numbers, minimum, maximum)
    return moving_average(filtered, window_size)


def measure_peak_memory(func: Callable[[], float]) -> tuple[float, int]:
    """Запускает функцию и возвращает (результат, пиковая память в байтах)."""
    tracemalloc.start()
    try:
        result = func()
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    return result, peak


if __name__ == "__main__":
    print("=== Ленивый конвейер ===")
    raw_lines = ["10.0", "", "12.5", "100.0", "11.5", "13.0", "9.5"]
    pipeline = build_pipeline(raw_lines, minimum=0.0, maximum=50.0, window_size=2)

    print("1-е значение next():", next(pipeline))
    print("2-е значение next():", next(pipeline))
    print("Оставшиеся значения:", list(pipeline))
    print("Повторный обход исчерпанного генератора:", list(pipeline))

    fresh_pipeline = build_pipeline(raw_lines, minimum=0.0, maximum=50.0, window_size=2)
    print("Новый конвейер:", list(fresh_pipeline))
    print("Исходные строки без изменений:", raw_lines)

    try:
        next(moving_average([1.0, 2.0], window_size=0))
    except ValueError as err:
        print(f"window_size=0 -> ValueError: {err}")

    print("\n=== Включения и генераторное выражение ===")
    even_squares = [x**2 for x in range(1, 21) if x % 2 == 0]
    non_empty_lengths = {len(s) for s in raw_lines if s}
    squares_dict = {x: x**2 for x in range(1, 11)}
    big_sum = sum(x**2 for x in range(1, 1_000_001))

    print("Квадраты четных (1..20):", even_squares)
    print("Множество длин непустых строк:", non_empty_lengths)
    print("Словарь число: квадрат (1..10):", squares_dict)
    print("Сумма квадратов 1..1_000_000:", big_sum)

    print("\n=== Универсальные генераторы take, drop, batch ===")
    stream_lines = [str(10.0 + i) for i in range(12)]
    stream_pipeline = build_pipeline(
        stream_lines, minimum=0.0, maximum=50.0, window_size=3
    )
    batched = list(batch(take(6, drop(1, stream_pipeline)), size=2))
    print("Пакеты после drop(1) -> take(6) -> batch(2):", batched)

    print("\n=== Сравнение пиковой памяти (100 000 чисел) ===")
    count = 100_000

    def run_lazy() -> float:
        source = (str((i % 20) + 1.0) for i in range(count))
        return sum(build_pipeline(source, minimum=0.0, maximum=50.0, window_size=5))

    def run_eager() -> float:
        source = (str((i % 20) + 1.0) for i in range(count))
        nums = [float(line) for line in source if line.strip()]
        filtered = [val for val in nums if 0.0 <= val <= 50.0]
        averages = [sum(filtered[i : i + 5]) / 5 for i in range(len(filtered) - 4)]
        return sum(averages)

    lazy_sum, lazy_peak = measure_peak_memory(run_lazy)
    eager_sum, eager_peak = measure_peak_memory(run_eager)

    print(
        f"Ленивый конвейер: сумма={lazy_sum:.1f}, пик памяти={lazy_peak:,} байт ({lazy_peak / 1024:.1f} КБ)"
    )
    print(
        f"Списки на каждом этапе: сумма={eager_sum:.1f}, пик памяти={eager_peak:,} байт ({eager_peak / 1024:.1f} КБ)"
    )
    print(
        f"Отношение пиковой памяти (списки / генераторы): {eager_peak / lazy_peak:.1f}x"
    )
