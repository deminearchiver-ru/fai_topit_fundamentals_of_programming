"""Точка входа для запуска пакета командой python -m course_tracker."""

from __future__ import annotations

import logging
from pathlib import Path
import tracemalloc

from course_tracker.cli import run_cli
from course_tracker.exceptions import StorageError
from course_tracker.services import CourseService


def _configure_logging(log_path: Path) -> None:
    """Настраивает запись журнала операций в файл."""
    log_path.parent.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        filename=log_path,
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        encoding="utf-8",
    )


def main() -> None:
    """Инициализирует окружение, загружает состояние и запускает CLI."""
    tracemalloc.start()
    _configure_logging(Path("logs/course_tracker.log"))
    service = CourseService(state_path=Path("data/state.json"))
    try:
        service.load()
    except StorageError as err:
        print(f"Предупреждение: {err}. Запуск с пустым состоянием.")
    run_cli(service)


if __name__ == "__main__":
    main()
