"""Single event-loop lifecycle for the threaded local HTTP server."""
from __future__ import annotations

import asyncio
import gc
import logging
import threading
from typing import Any


class AsyncLoopRuntime:
    """Keep async clients on one event loop for the lifetime of the sync HTTP server."""

    def __init__(self) -> None:
        self._loop = asyncio.new_event_loop()
        self._ready = threading.Event()
        self._closed = False
        self._thread = threading.Thread(
            target=self._run_loop,
            name="procurement-async-runtime",
            daemon=True,
        )
        self._thread.start()
        if not self._ready.wait(timeout=5):
            raise RuntimeError("The procurement async runtime did not start")

    def _run_loop(self) -> None:
        asyncio.set_event_loop(self._loop)
        self._ready.set()
        self._loop.run_forever()
        pending = asyncio.all_tasks(self._loop)
        for task in pending:
            task.cancel()
        if pending:
            self._loop.run_until_complete(asyncio.gather(*pending, return_exceptions=True))
        self._loop.run_until_complete(self._loop.shutdown_asyncgens())
        self._loop.run_until_complete(self._loop.shutdown_default_executor())
        self._loop.close()

    def run(self, awaitable: Any) -> Any:
        if self._closed:
            raise RuntimeError("The procurement async runtime is closed")
        if threading.current_thread() is self._thread:
            raise RuntimeError("Cannot synchronously wait on the procurement async runtime from its event-loop thread")
        return asyncio.run_coroutine_threadsafe(awaitable, self._loop).result()

    def close(self) -> None:
        if self._closed:
            return

        async def drain_async_clients() -> None:
            # Async HTTP clients schedule their close coroutine when collected.
            # Collect while the loop is alive, then let those closes finish.
            gc.collect()
            await asyncio.sleep(0)
            pending = {
                task for task in asyncio.all_tasks()
                if task is not asyncio.current_task() and not task.done()
            }
            if pending:
                _, pending = await asyncio.wait(pending, timeout=5)
            for task in pending:
                task.cancel()
            if pending:
                await asyncio.gather(*pending, return_exceptions=True)

        try:
            self.run(drain_async_clients())
        except Exception:
            logging.exception("Could not drain async client cleanup before shutdown")
        finally:
            self._closed = True
            self._loop.call_soon_threadsafe(self._loop.stop)
            self._thread.join(timeout=10)
