"""Display elapsed time on one console line during long operations."""
import os
import threading
import time


class Progress:
    def __init__(self, stage):
        self.stage = stage
        self.started = time.monotonic()
        self.done = threading.Event()
        self.lock = threading.Lock()
        self.worker = threading.Thread(target=self._heartbeat, daemon=True)
        self.width = 0

    def _display(self):
        elapsed = int(time.monotonic() - self.started)
        minutes, seconds = divmod(elapsed, 60)
        line = f"{self.stage} | elapsed {minutes:02d}:{seconds:02d}"
        print("\r" + line.ljust(self.width), end="", flush=True)
        self.width = len(line)

    def _heartbeat(self):
        while not self.done.wait(10):
            with self.lock:
                self._display()

    def update(self, stage):
        with self.lock:
            self.stage = stage
            self._display()

    def __enter__(self):
        self.update(self.stage)
        self.worker.start()
        return self

    def __exit__(self, exc_type, exc, traceback):
        self.done.set()
        self.worker.join()
        print(flush=True)


def sync_with_status(message):
    print(message, flush=True)
    os.sync()


