import io
import os
import tempfile
import unittest
from unittest.mock import patch
from wsgiref.util import setup_testing_defaults

from app import SAMPLE, app


class ImportFlow(unittest.TestCase):
    def request(self, path, data=None, cookie=""):
        env = {}
        setup_testing_defaults(env)
        env.update(PATH_INFO=path, REQUEST_METHOD="GET" if data is None else "POST",
                   CONTENT_LENGTH=str(len(data or b"")), HTTP_COOKIE=cookie)
        env["wsgi.input"] = io.BytesIO(data or b"")
        response = []
        body = b"".join(app(env, lambda s, h: response.extend([s, dict(h)]))).decode()
        return response[0], response[1]["Set-Cookie"].split(";")[0], body

    def test_flow(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, LEDGER_DB=tmp+"/test.db"):
            _, cookie, _ = self.request("/")
            status, _, body = self.request("/import", SAMPLE, cookie)
            self.assertEqual(status, "200 OK")
            for value in ("10,649.50", "400.00", "4 loaded", "1 duplicates", "1 rejected", "CSV line 7"):
                self.assertIn(value, body)
            self.assertIn("Already imported", self.request("/demo", b"", cookie)[2])
            self.assertIn("No successful", self.request("/")[2])
            self.assertIn("400", self.request("/import", b"wrong header", cookie)[0])
            changed = SAMPLE.replace(b"12500.00", b"12501.00")
            self.assertIn("Existing reference has different values", self.request("/import", changed, cookie)[2])
            self.assertIn("10,649.50", self.request("/", cookie=cookie)[2])
