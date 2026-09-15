# Voice prep partner

Spoken interview rehearsal on macOS. Claude Code reads a folder of Markdown prep notes, asks a question, accepts a dictated answer, and replies aloud. English and German are supported.

Speech output uses either built-in macOS voices or ElevenLabs Flash v2.5. This is a turn-based practice tool: it waits for Claude to finish each reply before speaking. It does not provide interruption during playback or guarantee two-second response times.

## Requirements

- Claude Code with a Claude.ai login and `/voice` support. Tested with version 2.1.272, including `--restricted` and exec-form command-hook arguments.
- `jq` and a local interactive terminal. Embedded command runners cannot host the drill.
- For ElevenLabs: 1Password CLI (`op`) with desktop integration, `uv`, SoX (`play`), and an ElevenLabs API key stored in 1Password. uv resolves the Python dependencies declared in the speech script.

## Start a drill

```bash
./practice /path/to/prep-folder de
```

The default backend uses macOS Anna for German and Daniel for English. The selected voice must be installed. Replace `de` with `en` for English.

1. Allow microphone access and accept the workspace trust prompt if asked.
2. Tap Space to start recording; tap again to send. Wait for speech playback before recording another answer.
3. Ask for “feedback” to get one strength, one weakness and one adjustment. Ask for a “contrarian panelist” to switch roles.
4. Use `/exit` to end the drill. Restart to change language or prep folder.

If dictation is unavailable, type or use a separate dictation tool. The folder should contain a README and any relevant talking points, questions, factual references or panelist notes. The reusable instructions are in [persona.md](persona.md).

## ElevenLabs output

Copy the API key field's **secret reference** from 1Password, then run from your normal terminal:

```bash
./setup-elevenlabs 'op://VAULT/ITEM/FIELD'
```

This signs in to 1Password, creates `~/.config/voice-prep-partner/elevenlabs.env` with mode 600, and plays two short samples. It refuses to overwrite an existing configuration. The file contains a reference and public voice IDs, never the resolved API key. Keep this file outside all checkouts.

The default is premade Charlie (`IKne3meq5aSn9XLyUdCD`) for both languages. Its English and German output was successfully auditioned. Library voices returned a paid-plan restriction on the tested free account; premade Charlie worked with the available credits. API speech consumes ElevenLabs credits.

For an existing setup, `./test-premade` auditions Charlie without changing the saved voices. To change voices, edit `ELEVENLABS_VOICE_EN` and `ELEVENLABS_VOICE_DE` in the external env file, preserving mode 600. Voice availability depends on the account.

```bash
./practice /path/to/prep-folder de elevenlabs
```

To test the configured voice without starting Claude:

```bash
printf '%s\n' '{"hook_event_name":"Stop","last_assistant_message":"Hello. What is your main message?"}' | ./speak-reply elevenlabs:en
printf '%s\n' '{"hook_event_name":"Stop","last_assistant_message":"Guten Tag. Was ist Ihre wichtigste Botschaft?"}' | ./speak-reply elevenlabs:de
```

To list the first 100 available voices without generating speech:

```bash
op run --env-file="$HOME/.config/voice-prep-partner/elevenlabs.env" -- uv run elevenlabs-speech.py --list-voices
```

If `has_more` is true, the list is incomplete. Sign in before starting a drill so an authentication prompt does not consume the speech hook's timeout.

## Privacy and limits

- Code belongs outside the prep folder. No prep notes, transcripts, account references or API keys are included in this repository.
- The launcher starts a fresh, restricted Claude session with Read, Glob and Grep tools. MCP, browser integration and custom slash commands are disabled. It supplies settings for this process only and disables automatic memory. Inherited CLAUDE.md instructions may still be loaded.
- Selected prep notes go to Claude; spoken replies also go to ElevenLabs when that backend is selected. Normal provider retention applies. Claude may save transcripts in its usual session storage outside the prep folder.
- `op run` resolves the key only for the speech subprocess. The audio player does not inherit it. Response text travels through stdin and is never evaluated as shell code.
- ElevenLabs output uses `eleven_flash_v2_5` and 24 kHz PCM streamed to SoX. Replies over 1,000 characters are refused. Failed API requests are not automatically retried or silently replaced by another backend. Structured API errors are shown with the key redacted.
- The Stop hook has a 120-second timeout. Slow requests or authentication prompts can exceed it. This setup evaluates transcribed content, not actual vocal delivery, accent or speaking pace.
- No Obsidian plugin, global command installation or remote service is required.

## Validation

```bash
bash -n practice speak-reply setup-elevenlabs test-premade
shellcheck practice speak-reply setup-elevenlabs test-premade
uv run --with httpx --with typer python -m unittest discover -s tests -v
```

Offline tests cover PCM forwarding, request language/model, credential exclusion from the player, error redaction, failure without retry, and player cleanup after stream interruption. Local macOS synthesis, an actual Claude Stop-hook integration, both ElevenLabs voice samples and a German interactive drill were exercised. Exact first-audio latency and a full English interactive drill were not separately measured.

API references: [stream speech](https://elevenlabs.io/docs/api-reference/text-to-speech/stream), [list voices](https://elevenlabs.io/docs/api-reference/voices/search).
