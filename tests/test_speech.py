"""Offline checks: request shape, failed calls and interrupted audio cleanup."""

import importlib.util
import io
import json
import os
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx

spec = importlib.util.spec_from_file_location(
    "speech", Path(__file__).parents[1] / "elevenlabs-speech.py"
)
assert spec is not None and spec.loader is not None
speech = importlib.util.module_from_spec(spec)
spec.loader.exec_module(speech)


class Sink(io.BytesIO):
    def close(self):
        self.saved = self.getvalue()
        super().close()


class Player:
    def __init__(self):
        self.stdin = Sink()
        self.returncode = None
        self.terminated = False

    def wait(self, timeout=None):
        self.returncode = 0
        return 0

    def poll(self):
        return self.returncode

    def terminate(self):
        self.terminated = True


class SpeechTests(unittest.TestCase):
    def test_payment_error_preserves_reason_and_redacts_key(self):
        transport = httpx.MockTransport(
            lambda _: httpx.Response(
                402,
                json={
                    "detail": {
                        "status": "paid_plan_required",
                        "message": "Upgrade plan. test-secret",
                    },
                    "unrelated": "must not be printed",
                },
            )
        )
        with (
            httpx.Client(transport=transport) as client,
            patch.object(speech.subprocess, "Popen") as popen,
        ):
            with self.assertRaises(httpx.HTTPStatusError) as caught:
                speech.play_speech(client, "Hello", "en", "voice123")
            popen.assert_not_called()
        message = speech.api_error_message(caught.exception.response, "test-secret")
        self.assertIn("paid_plan_required: Upgrade plan.", message)
        self.assertNotIn("test-secret", message)
        self.assertNotIn("must not be printed", message)

    def test_streams_pcm_and_keeps_key_out_of_player(self):
        requests = []
        audio = b"\x00\x01" * 5000

        def serve(request):
            requests.append(request)
            return httpx.Response(200, content=audio)

        player = Player()
        with (
            httpx.Client(transport=httpx.MockTransport(serve)) as client,
            patch.dict(os.environ, {"ELEVENLABS_API_KEY": "test-credential"}),
            patch.object(speech.subprocess, "Popen", return_value=player) as popen,
        ):
            speech.play_speech(client, "Deutsch: $(echo no); üöä", "de", "voice123")
        self.assertEqual(player.stdin.saved, audio)
        self.assertEqual(len(requests), 1)
        body = json.loads(requests[0].content)
        self.assertEqual(body["language_code"], "de")
        self.assertEqual(body["text"], "Deutsch: $(echo no); üöä")
        self.assertEqual(body["model_id"], "eleven_flash_v2_5")
        self.assertEqual(requests[0].url.params["output_format"], "pcm_24000")
        self.assertNotIn("ELEVENLABS_API_KEY", popen.call_args.kwargs["env"])
        self.assertNotIn("shell", popen.call_args.kwargs)

    def test_http_failure_never_starts_player_or_retries(self):
        calls = []

        def serve(request):
            calls.append(request)
            return httpx.Response(401, json={"detail": "not authorized"})

        with (
            httpx.Client(transport=httpx.MockTransport(serve)) as client,
            patch.object(speech.subprocess, "Popen") as popen,
        ):
            with self.assertRaises(httpx.HTTPStatusError):
                speech.play_speech(client, "Hello", "en", "voice123")
            popen.assert_not_called()
        self.assertEqual(len(calls), 1)

    def test_disconnect_stops_player(self):
        class BrokenStream(httpx.SyncByteStream):
            def __iter__(self):
                yield b"\x00" * 4096
                raise httpx.ReadError("Disconnected")

        player = Player()
        transport = httpx.MockTransport(
            lambda _: httpx.Response(200, stream=BrokenStream())
        )
        with (
            httpx.Client(transport=transport) as client,
            patch.object(speech.subprocess, "Popen", return_value=player),
            self.assertRaises(httpx.ReadError),
        ):
            speech.play_speech(client, "Hello", "en", "voice123")
        self.assertTrue(player.terminated)


if __name__ == "__main__":
    unittest.main()
