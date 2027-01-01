import re
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlencode

from testbench.models import Practice
from testbench.web import make_server


class Web(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup)
        self.folder, self.keys = Path(d.name), []
        self.s = make_server(0, self.folder, lambda key: self.keys.append(key) or Practice({"1+1?": "2"}))
        threading.Thread(target=self.s.serve_forever, daemon=True).start()
        self.addCleanup(self.s.server_close); self.addCleanup(self.s.shutdown)
        self.url = f"http://127.0.0.1:{self.s.server_port}"

    def get(self, path="/", data=None, **headers):
        try:
            with urllib.request.urlopen(urllib.request.Request(self.url + path, urlencode(data).encode() if data else None, headers)) as r:
                return r.status, r.read().decode(), r.url
        except urllib.error.HTTPError as err:
            with err: return err.code, err.read().decode(), ""

    def send(self, **change):
        token = re.search(r"name=token value='([^']+)'", self.get()[1])[1]
        return self.get("/run", {"token": token, "questions": "question,answer\n1+1?,2", "models": "a\nb", "budget": "1", "key": "sk-secret-123456", **change})

    def test_full_test_in_the_browser(self):
        _, html, url = self.send()
        for _ in range(50):
            if "Scores" in html: break
            time.sleep(0.05); html = self.get(url.removeprefix(self.url))[1]
        self.assertIn("Scores", html)
        self.assertEqual(self.keys, ["sk-secret-123456"])
        self.assertNotIn("sk-secret", html + "".join(p.read_text() for p in self.folder.rglob("*.jsonl")))

    def test_mistakes_are_explained_and_input_is_kept(self):
        for change, hint in (({"questions": "question,answer\nx,"}, "answer is missing"), ({"budget": "lots"}, "must be a number"),
                             ({"budget": "nan"}, "above 0"), ({"models": " "}, "at least one model")):
            code, html, _ = self.send(**change)
            self.assertEqual(code, 400); self.assertIn(hint, html); self.assertNotIn("sk-secret", html)

    def test_other_websites_cannot_use_it(self):
        self.assertEqual(self.send(token="wrong")[0], 403)
        self.assertEqual(self.get(Host="evil.example")[0], 403)
        self.assertEqual(self.get("/job/../../etc/passwd")[0], 404)
