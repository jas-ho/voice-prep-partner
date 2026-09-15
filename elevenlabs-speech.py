# /// script
# requires-python = ">=3.11"
# dependencies = ["httpx", "typer"]
# ///
"""Stream ElevenLabs Flash speech to the installed SoX player. Text comes on stdin."""

import json
import os
import re
import shutil
import signal
import subprocess
import sys

import httpx
import typer

API = "https://api.elevenlabs.io"
MODEL = "eleven_flash_v2_5"
app = typer.Typer(pretty_exceptions_show_locals=False, add_completion=False)


def api_error_message(response: httpx.Response, key: str) -> str:
    """Show the provider's reason, without headers, raw bodies or the API key."""
    summary = f"ElevenLabs HTTP {response.status_code}"
    try:
        detail = response.json().get("detail", {})
        if isinstance(detail, dict):
            reason = ": ".join(
                detail[field]
                for field in ("status", "message")
                if isinstance(detail.get(field), str)
            )
            if key:
                reason = reason.replace(key, "[redacted]")
            reason = " ".join(
                "".join(c for c in reason if c.isprintable() or c.isspace()).split()
            )
            if reason:
                return f"{summary}: {reason[:500]}"
    except (ValueError, AttributeError):
        pass
    return f"{summary}; check key permissions, voice access and quota."


def play_speech(client: httpx.Client, text: str, language: str, voice: str) -> None:
    """Open audio only after HTTP success; never retry a billable request."""
    with client.stream(
        "POST",
        f"{API}/v1/text-to-speech/{voice}/stream",
        params={"output_format": "pcm_24000"},
        json={"text": text, "model_id": MODEL, "language_code": language},
    ) as response:
        if response.is_error:
            response.read()  # Preserve structured error detail before closing the stream.
        response.raise_for_status()
        # Do not pass the credential on to the audio player.
        player_env = {k: v for k, v in os.environ.items() if k != "ELEVENLABS_API_KEY"}
        player = subprocess.Popen(
            [
                "play",
                "-q",
                "-t",
                "raw",
                "-r",
                "24000",
                "-e",
                "signed-integer",
                "-b",
                "16",
                "-c",
                "1",
                "-L",
                "-",
            ],
            stdin=subprocess.PIPE,
            env=player_env,
        )
        try:
            assert player.stdin is not None
            received = 0
            for chunk in response.iter_bytes(chunk_size=4096):
                player.stdin.write(chunk)
                player.stdin.flush()
                received += len(chunk)
            player.stdin.close()
            if player.wait(timeout=90) != 0:
                raise RuntimeError(
                    "Audio playback failed; check the sound output device."
                )
            if received == 0:
                raise RuntimeError("ElevenLabs returned no audio.")
        finally:
            if player.poll() is None:
                player.terminate()
                try:
                    player.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    player.kill()
                    player.wait()


@app.command()
def main(
    language: str = typer.Option("de", help="de or en; chooses the configured voice."),
    list_voices: bool = typer.Option(
        False, help="List available voice IDs without generating speech."
    ),
) -> None:
    if language not in ("de", "en"):
        raise typer.BadParameter("Language must be de or en.")
    key = os.environ.get("ELEVENLABS_API_KEY", "")
    if not key or key.startswith("op://"):
        raise typer.BadParameter(
            "Run through op run with the external ElevenLabs env file."
        )
    voice = os.environ.get(f"ELEVENLABS_VOICE_{language.upper()}", "")
    if not list_voices and not re.fullmatch(r"[A-Za-z0-9_-]+", voice):
        raise typer.BadParameter(
            f"Set ELEVENLABS_VOICE_{language.upper()} to an available voice ID."
        )
    if not list_voices and not shutil.which("play"):
        raise typer.BadParameter("SoX play is required for streaming playback.")
    try:
        with httpx.Client(
            headers={"xi-api-key": key},
            timeout=httpx.Timeout(30, connect=10),
            follow_redirects=False,
        ) as client:
            if list_voices:
                response = client.get(f"{API}/v2/voices", params={"page_size": 100})
                response.raise_for_status()
                data = response.json()
                print(
                    json.dumps(
                        {
                            "voices": [
                                {
                                    k: v.get(k)
                                    for k in (
                                        "voice_id",
                                        "name",
                                        "category",
                                        "labels",
                                        "preview_url",
                                    )
                                }
                                for v in data.get("voices", [])
                            ],
                            "has_more": data.get("has_more", False),
                        },
                        ensure_ascii=False,
                        indent=2,
                    )
                )
                return
            text = sys.stdin.read(1001).strip()
            if not text:
                return
            if len(text) > 1000:
                raise typer.BadParameter(
                    "Reply exceeds 1,000 characters; ask Claude for a shorter reply."
                )
            play_speech(client, text, language, voice)
    except httpx.HTTPStatusError as error:
        typer.echo(api_error_message(error.response, key), err=True)
        raise typer.Exit(1) from None
    except (httpx.HTTPError, OSError, RuntimeError, subprocess.TimeoutExpired):
        typer.echo(
            "Speech failed; check connectivity and the audio device. No retry was made.",
            err=True,
        )
        raise typer.Exit(1) from None


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        app()
    except KeyboardInterrupt:
        sys.exit(130)
