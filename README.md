# Voice prep partner

Practise an interview out loud on your Mac. Claude Code reads your prep notes, plays a sceptical interviewer, listens to your spoken answer and asks the next question aloud. English and German.

A drill on the [invented example notes](examples/night-trains/README.md) in this repo:

> **Interviewer:** You want to bring back the night train to the coast, but it was closed in 2016 because it lost money, so what's different now?
>
> **You:** Well, it saves people a flight and a hotel night, and our survey shows that sixty-one percent of people want it.
>
> **Interviewer:** Sixty-one percent of which people? Didn't they sign themselves up for your survey?
>
> **You:** Give me feedback, please.
>
> **Interviewer:** Your strength is a concrete benefit in plain words: no flight, no hotel night. The weakness is that you never said what has changed since 2016, and you overstated the survey. […]

*Wording from a real run, with the answers typed instead of spoken; the last reply is shortened.*

You take turns: Claude finishes its reply, then you answer. You cannot interrupt it while it speaks. It works on what you say, not on how you sound: it cannot judge your voice, accent or pace.

## Setup

The easiest way is to let Claude Code do it. Paste this:

```text
Read https://github.com/jas-ho/voice-prep-partner and walk me through the setup. Check what I already have, ask which language I want to practise in and whether the built-in macOS voices are enough or I want ElevenLabs, and set that up. Tell me what leaves my computer and what costs money before I choose. Never ask me to paste an API key into this chat. The drill and ./setup-elevenlabs only work in a normal terminal window, so give me those commands to run myself, and finish with the one that starts the drill with examples/night-trains.
```

Or do it by hand. You need:

- a Mac with the voice Daniel (English) or Anna (German) installed; add missing voices in System Settings under Accessibility
- [Claude Code](https://code.claude.com/), signed in with a claude.ai subscription, because `/voice` does not work with an API key (unset `ANTHROPIC_API_KEY` if you use one); tested with version 2.1.272
- `jq` (`brew install jq`)
- only for ElevenLabs voices: the 1Password command line tool (`op`) with desktop integration, [uv](https://docs.astral.sh/uv/), SoX (`play`), and an ElevenLabs API key stored in 1Password (`brew install uv sox` and `brew install --cask 1password-cli`)

Drills count towards your Claude plan's usage. The macOS voices are free; ElevenLabs uses its own credits.

```bash
git clone https://github.com/jas-ho/voice-prep-partner
cd voice-prep-partner
./practice examples/night-trains en
```

## Start a drill

```bash
./practice /path/to/prep-folder en   # or de; without a language it uses German
```

1. Allow microphone access and accept the workspace trust prompt if asked.
2. Tap Space to start recording; tap again to send. If you said fewer than three words, press Enter as well. Wait for speech playback before recording another answer.
3. Say “Give me feedback, please” to get one strength, one weakness and one adjustment. Say “Switch to a contrarian panelist” to change the role.
4. Use `/exit` to end the drill. Restart to change language or prep folder.

If dictation is unavailable, type or use a separate dictation tool. The folder needs a `README.md`; talking points, likely hard questions, facts with sources and notes on other guests all help. How the interviewer behaves is in [persona.md](persona.md).

## ElevenLabs output

Copy the API key field's **secret reference** from 1Password, then run from your normal terminal:

```bash
./setup-elevenlabs 'op://VAULT/ITEM/FIELD'
```

This signs in to 1Password, creates `~/.config/voice-prep-partner/elevenlabs.env` with mode 600, and plays two short samples. It refuses to overwrite an existing configuration. The file contains a reference and public voice IDs, never the resolved API key. Keep this file outside all checkouts.

The default is premade Charlie (`IKne3meq5aSn9XLyUdCD`) for both languages. On a free ElevenLabs account the library voices were refused, but Charlie worked. API speech consumes ElevenLabs credits.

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

- Keep your prep notes outside this repository.
- The launcher starts a fresh, restricted Claude session with Read, Glob and Grep tools. MCP, browser integration and custom slash commands are disabled. It supplies settings for this process only and disables automatic memory. Inherited CLAUDE.md instructions may still be loaded.
- Your recorded answers go to Anthropic, which turns them into text ([voice dictation](https://code.claude.com/docs/en/voice-dictation)). The prep notes Claude reads go there too. With ElevenLabs voices, the text of each reply also goes to ElevenLabs. Normal provider retention applies. Claude may save transcripts in its usual session storage outside the prep folder.
- `op run` resolves the key only for the speech subprocess. The audio player does not inherit it. Response text travels through stdin and is never evaluated as shell code.
- ElevenLabs output uses `eleven_flash_v2_5` and 24 kHz PCM streamed to SoX. Replies over 1,000 characters are refused. Failed API requests are not automatically retried or silently replaced by another backend. Structured API errors are shown with the key redacted.
- The Stop hook has a 120-second timeout. Slow requests or authentication prompts can exceed it. This setup evaluates transcribed content, not actual vocal delivery, accent or speaking pace.

## Validation

```bash
bash -n practice speak-reply setup-elevenlabs test-premade
shellcheck practice speak-reply setup-elevenlabs test-premade
uv run --with httpx --with typer python -m unittest discover -s tests -v
```

Offline tests cover PCM forwarding, request language/model, credential exclusion from the player, error redaction, failure without retry, and player cleanup after stream interruption. Tried by hand: macOS and ElevenLabs speech in both languages and a full spoken drill in German. A full spoken drill in English has not been tried yet.

API references: [stream speech](https://elevenlabs.io/docs/api-reference/text-to-speech/stream), [list voices](https://elevenlabs.io/docs/api-reference/voices/search).

## Licence

[MIT](LICENSE)
