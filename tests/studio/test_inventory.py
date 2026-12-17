from pathlib import Path as _Path
import sys as _sys
for _d in ('studio', 'engine'):
    _p = str(_Path(__file__).resolve().parents[2] / 'whatamicraft' / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
import io
from pathlib import Path
import tempfile
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

import inventory


class InventoryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.data = Path(tmp.name)
        self.cards = {str(i): {} for i in range(10)}
        self.queue = inventory.Inventory(self.data, self.cards)

    def ready(self, key):
        folder = self.data / "ready" / key
        folder.mkdir()
        for path in inventory.paths(folder, key):
            path.write_bytes(b"x")
        return folder

    def test_switch_and_limit(self):
        first = self.queue.claim("noblex")
        self.queue.fail(first["token"])
        self.ready("0")
        self.assertIsNone(self.queue.claim("noblex"))
        job = self.queue.claim("desktop")
        self.assertEqual(job["key"], "1")
        self.queue.fail(job["token"])
        for i in range(1, inventory.TARGET):
            self.ready(str(i))
        self.assertIsNone(self.queue.claim("desktop"))
        self.assertIsNone(self.queue.claim("noblex"))

    def test_desktop_priority_and_fallback(self):
        with self.queue.locked() as state:
            self.assertEqual(self.queue.status(state)["worker"], "noblex")
        job = self.queue.claim("desktop")
        self.assertEqual(job["worker"], "desktop")
        self.assertIsNone(self.queue.claim("noblex"))
        self.queue.fail(job["token"])
        self.assertIsNone(self.queue.claim("desktop"))
        fallback = self.queue.claim("noblex")
        self.assertEqual(fallback["key"], job["key"])
        self.queue.fail(fallback["token"])
        with self.queue.locked() as state:
            self.assertEqual(self.queue.status(state)["worker"], "desktop")
            state["desktop_seen"] = int(time.time()) - inventory.DESKTOP_TTL - 3
        self.assertEqual(self.queue.claim("noblex")["key"], job["key"])

    def test_desktop_checks_in_while_full_without_starting_a_render(self):
        for i in range(inventory.TARGET):
            self.ready(str(i))
        self.assertIsNone(self.queue.claim("desktop"))
        for i in range(inventory.TARGET):
            self.queue.mark(str(i),"published")
        self.assertIsNone(self.queue.claim("noblex"))
        self.assertEqual(self.queue.claim("desktop")["key"], str(inventory.TARGET))

    def test_history_and_restart(self):
        self.ready("0")
        self.ready("1")
        self.queue.mark("0", "published")
        self.queue.mark("1", "rejected")
        restarted = inventory.Inventory(self.data, self.cards)
        self.assertEqual(restarted.claim("noblex")["key"], "2")

    def test_concurrent_claims(self):
        with ThreadPoolExecutor(max_workers=6) as pool:
            self.assertEqual(sum(bool(j) for j in pool.map(self.queue.claim, ["noblex"]*6)), 1)

    def test_desktop_disconnect(self):
        self.ready("0")
        job = self.queue.claim("desktop")
        self.queue.mark("0", "published")
        self.assertIsNone(self.queue.claim("noblex"))
        with self.queue.locked() as state:
            state["job"]["expires"] = time.time() - 1
        retry = self.queue.claim("noblex")
        self.assertEqual(retry["key"], job["key"])
        with self.assertRaises(ValueError):
            self.queue.receive(io.BytesIO(b'["1",[1,1,1]]\nabc'), job["token"])
        self.queue.fail(job["token"])
        self.assertIsNone(self.queue.claim("noblex"))

    def test_incomplete_and_paused(self):
        folder = self.ready("0")
        inventory.paths(folder, "0")[0].unlink()
        with self.queue.locked() as state:
            self.assertEqual(self.queue.status(state)["incomplete"], ["0"])
            state["paused"] = True
        self.assertIsNone(self.queue.claim("noblex"))
        with self.queue.locked() as state:
            state["paused"] = False
        self.assertEqual(self.queue.claim("noblex")["key"], "1")

    def test_no_partial_upload(self):
        for line in (b'["../a",[1,1,1]]\nabc', b'["0",[1,1,999999999]]\nabc',
                     b'["0",[1,1,3]]\nabc', b'["0",[1,1,1]]\nabc'):
            with self.assertRaises((EOFError, ValueError)):
                self.queue.receive(io.BytesIO(line), None)
            self.assertFalse(self.queue.used("0"))
            self.assertFalse(list((self.data / "incoming").iterdir()))

    @patch("inventory.validate")
    def test_delivery_once(self, validate):
        self.ready("0")
        job = self.queue.claim("desktop")
        data = b'["1",[1,1,1]]\nabc'
        self.assertEqual(self.queue.receive(io.BytesIO(data), job["token"]), "ready")
        self.assertEqual(self.queue.receive(io.BytesIO(data), None), "skipped")
        self.assertRaises(ValueError, self.queue.receive, io.BytesIO(data), job["token"])
        validate.assert_called_once()
        self.assertEqual(self.queue.claim("desktop")["key"], "2")

    @patch("inventory.render", side_effect=OSError("ffmpeg"))
    def test_failure_releases_job(self, render):
        with self.assertRaises(OSError):
            inventory.local(self.queue)
        self.assertEqual(self.queue.claim("noblex")["key"], "0")

    def test_exhaustion(self):
        for key in self.cards:
            self.ready(key)
            self.queue.mark(key, "rejected")
        self.assertIsNone(self.queue.claim("noblex"))


if __name__ == "__main__":
    unittest.main()
