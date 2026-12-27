"""Background tasks. asyncio only keeps weak references, so hold them here."""

import asyncio
from collections.abc import Coroutine

_running: set[asyncio.Task] = set()


def start(work: Coroutine) -> None:
    task = asyncio.create_task(work)
    _running.add(task)
    task.add_done_callback(_running.discard)
