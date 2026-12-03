import io
import json
import os
import secrets
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest.mock import patch

import httpx

import ollama_web_search as cli


QUESTION = "What does Python's pathlib module do?"
QUERY = "Python pathlib standard library"
SOURCE_URL = "https://docs.python.org/3/library/pathlib.html"
TOOL_CALL = {
    "message": {
        "role": "assistant",
        "tool_calls": [{"function": {
            "name": cli.TOOL_NAME,
            "arguments": {"query": QUERY},
        }}],
    },
}


class ExampleTests(unittest.TestCase):
    def setUp(self):
        self.key = "canary-" + secrets.token_hex(24)
        self.requests = []

    def run_cli(self, handler, *, key=None, question=QUESTION):
        def record_request(request):
            self.requests.append(request)
            if request.url.host == "127.0.0.1":
                self.assertNotIn(self.key, str(request.headers))
                self.assertNotIn(self.key.encode(), request.content)
                self.assertNotIn("Authorization", request.headers)
            return handler(request)

        client = httpx.Client(transport=httpx.MockTransport(record_request))
        environment = {} if key is None else {"DESEARCH_API_KEY": key}
        stdout, stderr = io.StringIO(), io.StringIO()
        with (
            patch.dict(os.environ, environment, clear=True),
            patch.object(cli.httpx, "Client", return_value=client),
            redirect_stderr(stderr),
            redirect_stdout(stdout),
        ):
            code = cli.main([question])
        out, err = stdout.getvalue(), stderr.getvalue()
        self.assertNotIn(self.key, out + err)
        return code, out, err

    def test_search_round_trip_uses_result_urls_and_never_shares_key_with_ollama(self):
        def respond(request):
            if request.method == "GET":
                self.assertEqual(str(request.url.copy_with(query=None)), cli.SEARCH_URL)
                self.assertEqual(dict(request.url.params), {"query": QUERY, "start": "0"})
                self.assertEqual(request.headers["Authorization"], self.key)
                row = {"link": SOURCE_URL, "title": "pathlib", "snippet": f"Path objects. {self.key}"}
                return httpx.Response(200, json={"data": [
                    row, row, {"link": "javascript:invalid"}, {"link": f"https://example.org/{self.key}"},
                ]})
            self.assertEqual(str(request.url), cli.CHAT_URL)
            payload = json.loads(request.content)
            self.assertEqual(payload["model"], cli.DEFAULT_MODEL)
            self.assertEqual(payload["messages"][1], {"role": "user", "content": QUESTION})
            self.assertNotIn("think", payload)
            if "tools" in payload:
                self.assertEqual(payload["tools"], [cli.WEB_SEARCH_TOOL])
                return httpx.Response(200, json=TOOL_CALL)

            self.assertEqual([msg["role"] for msg in payload["messages"]],
                             ["system", "user", "assistant", "tool"])
            self.assertEqual(payload["messages"][2]["tool_calls"], TOOL_CALL["message"]["tool_calls"])
            result = payload["messages"][3]
            self.assertEqual(result["tool_name"], cli.TOOL_NAME)
            self.assertEqual(json.loads(result["content"]), [{
                "title": "pathlib", "url": SOURCE_URL, "snippet": "Path objects. [redacted]",
            }])
            return httpx.Response(200, json={"message": {
                "thinking": "Model deliberation",
                "content": "It provides filesystem paths.",
            }})

        code, out, err = self.run_cli(respond, key=self.key)
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(out, f"It provides filesystem paths.\n\nSources\n1. {SOURCE_URL}\n")
        self.assertEqual([request.method for request in self.requests], ["POST", "GET", "POST"])

    def test_missing_key_stops_before_network(self):
        code, out, err = self.run_cli(lambda _: self.fail("network request with missing key"))
        self.assertEqual((code, out), (1, ""))
        self.assertIn("Set DESEARCH_API_KEY", err)
        self.assertEqual(self.requests, [])

    def test_key_in_question_stops_before_network(self):
        code, out, err = self.run_cli(
            lambda _: self.fail("network request with key in input"),
            key=self.key,
            question=self.key,
        )
        self.assertEqual((code, out), (1, ""))
        self.assertIn("Keep the Desearch API key", err)
        self.assertEqual(self.requests, [])

    def test_invalid_key_does_not_display_error_body_or_continue(self):
        def respond(request):
            if request.method == "POST":
                return httpx.Response(200, json=TOOL_CALL)
            return httpx.Response(401, json={"detail": f"Unauthorized: {request.headers['Authorization']}"})

        code, out, err = self.run_cli(respond, key=self.key)
        self.assertEqual((code, out), (1, ""))
        self.assertIn("Desearch rejected DESEARCH_API_KEY", err)
        self.assertEqual([request.method for request in self.requests], ["POST", "GET"])

    def test_timeout_does_not_display_exception_or_retry(self):
        def respond(request):
            if request.method == "POST":
                return httpx.Response(200, json=TOOL_CALL)
            raise httpx.ReadTimeout(f"Timed out with {self.key}", request=request)

        code, out, err = self.run_cli(respond, key=self.key)
        self.assertEqual((code, out, err), (1, "", "Desearch timed out.\n"))
        self.assertEqual(len(self.requests), 2)

    def test_empty_search_returns_status_without_asking_model_to_guess(self):
        def respond(request):
            data = TOOL_CALL if request.method == "POST" else {"data": []}
            return httpx.Response(200, json=data)

        code, out, err = self.run_cli(respond, key=self.key)
        self.assertEqual((code, out, err), (0, "Desearch returned no usable web results.\n", ""))
        self.assertEqual(len(self.requests), 2)

    def test_absent_tool_call_does_not_search_or_print_ungrounded_text(self):
        code, out, err = self.run_cli(
            lambda _: httpx.Response(200, json={"message": {"content": "A guess"}}),
            key=self.key,
        )
        self.assertEqual((code, out), (1, ""))
        self.assertIn("Expected one Desearch tool call", err)
        self.assertEqual(len(self.requests), 1)


if __name__ == "__main__":
    unittest.main()
