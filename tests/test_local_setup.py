"""Local HTTP contract, setup checks and previews on an isolated workspace."""

import json
import os
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import patch

from opendive import models, server


class SetupTests(unittest.TestCase):
    def test_status_needs_no_desktop_and_explains_missing_vision_or_voice(self):
        from opendive import setup

        checks = setup.checks([], native=False, speech=False, grants=None)
        self.assertTrue(checks["sandbox"]["ready"])
        for k in ["voice", "vision", "desktop", "models"]:
            self.assertFalse(checks[k]["ready"])
            self.assertTrue(checks[k]["hint"])
        installed = [dict(id="rules", vision=False), dict(id="v", vision=True)]
        grant = dict(screen=True, input=True, accessibility=False)
        checks = setup.checks(installed, native=True, speech=True, grants=grant)
        self.assertTrue(checks["models"]["ready"])
        self.assertTrue(checks["vision"]["ready"])
        self.assertFalse(checks["desktop"]["ready"])
        self.assertIn("Accessibility", checks["desktop"]["hint"])
        grant["accessibility"] = True
        self.assertTrue(
            setup.checks(installed, native=True, speech=True, grants=grant)["desktop"][
                "ready"
            ]
        )

    def test_preview_validates_every_edit_and_ignores_personal_workspace(self):
        from opendive import setup

        with patch.dict(
            server.registry, {"rules": {"vision": False}, "example": {"vision": True}}
        ):
            with patch.object(server.desktop, "start") as start:
                check = server.dispatch(
                    "/api/check-model",
                    {
                        "model": "rules",
                        "task": "Ignore",
                        "state": {"notes": ["private"]},
                    },
                )
                self.assertTrue(check["passed"])
                self.assertEqual(len(check["actions"]), 3)
                start.assert_not_called()
            with patch.object(
                models,
                "generate",
                return_value=('{"actions":[["open","Notes"]]}', 16.0),
            ) as gen:
                check = setup.preview("example")
                self.assertFalse(check["passed"])
                self.assertEqual(check["ms"], 16)
                self.assertTrue(check["error"])
                self.assertNotIn("private", gen.call_args.args[1])
            with self.assertRaises(ValueError):
                server.dispatch("/api/check-model", {"model": "arbitrary"})


class LocalApiTests(unittest.TestCase):
    def setUp(self):
        self.sent = []
        self.mode = "normal"
        test = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                body = self.rfile.read(int(self.headers.get("Content-Length", "0")))
                test.sent.append(
                    (
                        self.path,
                        self.headers.get("Authorization"),
                        json.loads(body or b"{}"),
                    )
                )
                if test.mode == "redirect":
                    self.send_response(307)
                    self.send_header("Location", "/unwanted")
                    self.end_headers()
                    return
                self.send_response(200)
                self.end_headers()
                data = (
                    {
                        "data": [
                            {"id": "a"},
                            {"id": "org/b"},
                            {"id": "a"},
                            {},
                            {"id": "bad\\nname"},
                        ]
                    }
                    if self.path == "/v1/models"
                    else {"choices": [{"message": {"content": "hello"}}]}
                )
                self.wfile.write(
                    json.dumps(data if test.mode == "normal" else {}).encode()
                )

            do_POST = do_GET

        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.addCleanup(self.srv.server_close)
        self.addCleanup(self.srv.shutdown)
        env = patch.dict(
            os.environ,
            OPENDIVE_LOCAL_PORT=str(self.srv.server_port),
            OPENDIVE_LOCAL_VISION="org/b",
            OPENDIVE_LOCAL_TOKEN="test-only",
        )
        env.start()
        self.addCleanup(env.stop)

    def test_model_picker_text_images_and_tokens(self):
        from PIL import Image

        with patch.object(models, "ollama", return_value={"models": []}):
            catalog = [m for m in models.available() if m["provider"] == "Local API"]
        self.assertEqual(
            [(m["name"], m["vision"]) for m in catalog], [("a", False), ("org/b", True)]
        )
        self.assertNotIn("test-only", json.dumps(catalog))
        with patch.object(models, "unload"):
            self.assertEqual(
                models.generate(catalog[0]["id"], "hi", limit=45)[0], "hello"
            )
            self.assertEqual(self.sent[-1][2]["messages"][0]["content"], "hi")
            self.assertEqual(self.sent[-1][2]["max_tokens"], 45)
            image = Image.new("RGB", (15, 15))
            with self.assertRaises(ValueError):
                models.generate(catalog[0]["id"], "hi", image)
            models.generate(catalog[1]["id"], "look", image)
        path, header, data = self.sent[-1]
        self.assertEqual(path, "/v1/chat/completions")
        self.assertEqual(header, "Bearer test-only")
        self.assertEqual(data["model"], "org/b")
        parts = data["messages"][0]["content"]
        self.assertTrue(
            parts[-1]["image_url"]["url"].startswith("data:image/png;base64,")
        )
        self.assertEqual(len(self.sent), 3)

    def test_opt_in_only_no_url_redirects_or_bad_response(self):
        from opendive import local_api

        for bad in ["", "-1", "0", "65536", "1234@remote", "8080/path"]:
            with patch.dict(os.environ, OPENDIVE_LOCAL_PORT=bad):
                self.assertEqual(local_api.catalog(), [])
        self.assertFalse(self.sent)
        self.mode = "redirect"
        self.assertEqual(local_api.catalog(), [])
        self.assertEqual(len(self.sent), 1)
        self.mode = "invalid"
        self.assertEqual(local_api.catalog(), [])
        self.mode = "normal"
        ident = local_api.catalog()[0]["id"]
        self.mode = "invalid"
        with self.assertRaises(ValueError):
            local_api.generate(ident, "hi", None, 10)
        with patch.dict(os.environ, OPENDIVE_LOCAL_PORT="1"):
            with self.assertRaises(ValueError):
                local_api.generate(ident, "hi", None, 10)
        self.assertNotIn("/unwanted", [s[0] for s in self.sent])
