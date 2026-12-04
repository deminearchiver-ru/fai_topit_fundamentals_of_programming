from task_2 import StepRange


def consume(iterable) -> list:
    """Собирает элементы iterable, вручную используя iter() и next()."""
    iterator = iter(iterable)
    result = []
    while True:
        try:
            result.append(next(iterator))
        except StopIteration:
            break
    return result


def my_enumerate(iterable, start=0):
    """Упрощенный аналог встроенной функции enumerate()."""
    index = start
    for item in iterable:
        yield index, item
        index += 1


def my_zip(first, second):
    """Упрощенный аналог встроенной функции zip() для двух источников."""
    it1 = iter(first)
    it2 = iter(second)
    while True:
        try:
            a = next(it1)
            b = next(it2)
        except StopIteration:
            break
        yield a, b


if __name__ == "__main__":
    print("=== Протокол итерации ===")
    values = [10, 20, 30]
    iterator = iter(values)

    print(iterator is values)
    print(iter(iterator) is iterator)
    print(next(iterator))
    print(next(iterator))
    print(next(iterator))
    # print(next(iterator))  # StopIteration

    print("\n=== Проверка consume() ===")
    print("Список:", consume([1, 2, 3]))
    print("Кортеж:", consume((4, 5, 6)))
    print("Строка:", consume("abc"))
    print("range:", consume(range(3)))

    partial = iter([10, 20, 30, 40])
    first_item = next(partial)
    print(f"Частично использованный итератор (после {first_item}):", consume(partial))

    print("\n=== Повторный обход списка и итератора ===")
    nums = [1, 2, 3]
    print("Список, 1-й проход:", consume(nums))
    print("Список, 2-й проход:", consume(nums))

    nums_iter = iter(nums)
    print("Итератор, 1-й проход:", consume(nums_iter))
    print("Итератор, 2-й проход:", consume(nums_iter))

    print("\n=== Проверка my_enumerate() и my_zip() ===")
    print("my_enumerate(list):", list(my_enumerate(["a", "b", "c"], start=1)))
    print("my_enumerate(str):", list(my_enumerate("py")))
    print("my_enumerate(gen):", list(my_enumerate(x * 10 for x in range(1, 4))))
    print("my_enumerate(StepRange):", list(my_enumerate(StepRange(2, 11, 3))))

    print("my_zip(list, str):", list(my_zip([1, 2, 3, 4], "ab")))
    print(
        "my_zip(gen, StepRange):",
        list(my_zip((x * 10 for x in range(5)), StepRange(2, 11, 3))),
    )
