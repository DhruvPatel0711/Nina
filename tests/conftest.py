"""Tests do not wait for the disk after every small write. It matters only in a power cut, and the app still waits."""
from engine.core.store import Store

use_wal = Store._use_wal


def without_waiting(self):
    use_wal(self)
    self.db.execute("PRAGMA synchronous=OFF")


Store._use_wal = without_waiting
