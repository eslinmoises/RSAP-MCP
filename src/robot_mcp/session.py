"""Un solo hilo STA para todas las llamadas a Robot."""

from __future__ import annotations

import queue
import threading
from collections.abc import Callable
from typing import TypeVar

import pythoncom

T = TypeVar("T")


class RobotThread:
    def __init__(self) -> None:
        self._queue: queue.Queue[tuple[Callable[[], object], threading.Event, dict]] = queue.Queue()
        self._thread = threading.Thread(target=self._loop, name="robot-com", daemon=True)
        self._ready = threading.Event()
        self._thread.start()
        if not self._ready.wait(timeout=10):
            raise RuntimeError("El hilo COM de Robot no arrancó.")

    def _loop(self) -> None:
        pythoncom.CoInitialize()
        self._ready.set()
        while True:
            function, done, slot = self._queue.get()
            try:
                slot["value"] = function()
            except Exception as exc:  # noqa: BLE001 - se devuelve al llamador
                slot["error"] = exc
            finally:
                done.set()

    def call(self, function: Callable[[], T]) -> T:
        done = threading.Event()
        slot: dict = {}
        self._queue.put((function, done, slot))
        done.wait()
        if "error" in slot:
            raise slot["error"]
        return slot["value"]  # type: ignore[no-any-return]


_thread: RobotThread | None = None
_lock = threading.Lock()


def run_on_robot_thread(function: Callable[[], T]) -> T:
    global _thread
    with _lock:
        if _thread is None:
            _thread = RobotThread()
    return _thread.call(function)
