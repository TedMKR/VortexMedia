"""Collect only the latest request on the GUI thread."""
from concurrent.futures import ThreadPoolExecutor
from PySide6.QtCore import QTimer, Signal

_pool = ThreadPoolExecutor(max_workers=2)


class Job(QTimer):
    ready = Signal(object)
    failed = Signal(str)

    def __init__(self, parent):
        super().__init__(parent)
        self.future = None
        self.timeout.connect(self.collect)

    def submit(self, function, *args):
        self.cancel()
        self.future = _pool.submit(function, *args)
        self.start(20)

    def cancel(self):
        self.stop()
        if self.future:
            self.future.cancel()
            self.future = None

    def collect(self):
        if self.future and self.future.done():
            self.stop()
            future, self.future = self.future, None
            try:
                result = future.result()
            except Exception as exc:
                self.failed.emit(str(exc))
            else:
                self.ready.emit(result)
