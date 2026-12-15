# StreamTTS

A lightweight, portable Twitch chat text-to-speech tool for streamers. It listens
to a channel's chat and speaks subs, resubs, gift subs, Prime subs, raids, cheers,
chat commands, and channel point redemptions out loud through your audio device
using [Piper](https://github.com/OHF-Voice/piper1-gpl) — fully local, no cloud, no
API keys for the core features. Templates can fire sound effects too.

Set your channel, add a voice, run it. Works on Windows, macOS, and Linux.

---

## Contents

- [Install](#install)
- [Getting Voices](#getting-voices)
- [Configuration](#configuration)
- [What Gets Spoken](#what-gets-spoken)
- [Commands](#commands)
- [Channel Point Redeems](#channel-point-redeems)
- [Sound Effects](#sound-effects)
- [Busy Streams (Subathons & Hype Trains)](#busy-streams-subathons--hype-trains)
- [Testing Your Setup](#testing-your-setup)
- [Troubleshooting](#troubleshooting)
- [Limitations](#limitations)

---

## Install

### Windows — the easy way (recommended)

Download the **Release `.zip`**, not the source code. The release already contains
the bundled `python\` folder, so there's nothing to install.

1. **Unzip** anywhere (Desktop is fine).
2. **Add a voice** — see [Getting Voices](#getting-voices).
3. **Set your channel** — open `config.toml`, change `channel = "your_channel_name"`.
4. **Double-click `run.bat`.**

### Windows — from source

If you cloned or downloaded the **source repo** instead of a release, the `python\`
folder won't be there — it's too large to host in the repo and is excluded from it.
You need to build it once:

1. **Run `build.bat`.** It downloads a portable Python, installs the dependencies,
   and creates the `python\` folder. This takes a few minutes and only needs to be
   done once (re-run it if you change `requirements.txt`).
2. Then follow the easy-way steps above (`run.bat` from there on).

> **In short:** using a release? Just `run.bat`. Using the source repo? `build.bat`
> once, then `run.bat`.

### macOS & Linux

There's no bundled Python on these platforms (Python doesn't ship a portable
embeddable build for them), so the launcher uses your system Python and sets itself
up on first run. You need **Python 3.11 or newer** installed.

1. Make the launcher executable once: `chmod +x run.sh`
2. **Add a voice** and **set your channel** (as above).
3. Run it: `./run.sh`

On first run it creates a `.venv` and installs dependencies automatically.

**If Python 3.11+ isn't installed:**

| OS | Install |
|----|---------|
| macOS | `brew install python@3.12` |
| Debian / Ubuntu | `sudo apt install python3 python3-venv libportaudio2` |
| Fedora | `sudo dnf install python3 portaudio` |
| Arch | `sudo pacman -S python portaudio` |

> **Linux users:** the `libportaudio2` / `portaudio` package is required — audio
> playback won't import without it. This is the Linux equivalent of the Windows
> VC++ step below.

### One dependency note (Windows)

Piper's audio backend (onnxruntime) needs the Microsoft Visual C++ Redistributable.
Most PCs already have it. If the tool fails on startup with an onnxruntime import
error, install it from <https://aka.ms/vs/17/release/vc_redist.x64.exe> and retry.

---

## Getting Voices

Voices aren't included (they're large and everyone wants a different one). Download
them free from the official Piper voice library:

**<https://huggingface.co/rhasspy/piper-voices/tree/main>**

Preview every voice first here:
**<https://rhasspy.github.io/piper-samples/>**

### The one rule that matters

**Every voice is two files, and you need both.** Piper refuses to load a voice if
the `.onnx.json` is missing — this is the most common setup mistake.

- `something.onnx`      ← the model
- `something.onnx.json` ← the config (must sit right next to the `.onnx`)

Put **both** directly inside `voices/`, unrenamed, together.

### Library layout & quality tiers

Files are nested by language → locale → voice → quality, e.g.
`en/en_US/lessac/medium/en_US-lessac-medium.onnx`.

| Quality  | Size    | Notes                              |
|----------|---------|------------------------------------|
| `x_low`  | ~10 MB  | Tiny, robotic. Weak hardware only. |
| `low`    | ~20 MB  | Fast, rough.                       |
| `medium` | ~40–60 MB | **Recommended.** Good balance.   |
| `high`   | ~100+ MB | Best quality, heaviest CPU.       |

### Downloading a single voice

Click into the folder on Hugging Face and use the download button, or grab it
directly by URL. Example for `en_US-lessac-medium`:

```
https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/lessac/medium/en_US-lessac-medium.onnx
https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/lessac/medium/en_US-lessac-medium.onnx.json
```

> Don't `git clone` the whole repo — it's ~11.6 GB. Grab only the voices you want.

### Good English starter voices

All single-speaker `medium` quality:

| Voice file                 | Style                    |
|----------------------------|--------------------------|
| `en_US-lessac-medium`      | Clear, neutral (classic) |
| `en_US-amy-medium`         | Warm female              |
| `en_US-ryan-medium`        | Male                     |
| `en_US-hfc_female-medium`  | Natural female           |
| `en_US-hfc_male-medium`    | Natural male             |
| `en_GB-alba-medium`        | British female           |

> Drop as many voice pairs into `voices/` as you like and pick how the tool chooses
> between them via `[voices] mode` (see below). Multi-speaker voices (e.g. `libritts`)
> use speaker 0 only.

---

## Configuration

Everything lives in `config.toml`, editable in any text editor.

### Channel & audio

```toml
[twitch]
channel = "your_channel_name"   # your Twitch name, no leading '#'

[audio]
# -1 = system default. List devices with: run.bat --list-devices  (or ./run.sh --list-devices)
output_device = -1
volume = 1.0         # speech volume. 1.0 = normal, 0.5 = half, 1.5+ = louder (risks clipping)
sfx_volume = 1.0     # sound effect volume, independent of speech volume
```

`volume` and `sfx_volume` are separate on purpose — sound effects and speech
naturally want different levels. Values above ~1.3–1.5 start to sound squashed
rather than louder; see [Troubleshooting](#troubleshooting) if that happens.
Changing either requires a restart to take effect.

### Voices

```toml
[voices]
folder = "voices"
default = ""            # a filename in voices/; "" = first found
mode = "default"        # "default" | "random" | "per_user"
length_scale = 0.95     # >1.0 slower, <1.0 faster
pitch_semitones = 0.0   # naive shift — also changes speed. Leave at 0 normally.
preload = true          # load all voices at startup (no first-use hitch). See note below.
```

- **`default`** — always the default voice.
- **`random`** — a random voice per message.
- **`per_user`** — each chatter is consistently mapped to the same voice.

> **`preload`** loads every voice when the program starts, so the first sub in a
> given voice doesn't pause mid-stream while it loads. Each loaded voice holds its
> own model in RAM (~50–150 MB for a medium voice), so for a handful of voices leave
> it `true`. If you run a large library in `random` mode (dozens of voices), set it
> `false` — voices then load on first use, and the default voice is still warmed at
> startup so your most common path never hitches.

### Filters

```toml
[filters]
max_chars = 300
ignore_users = ["nightbot", "streamelements", "moobot", "streamlabs"]
ignore_words = ["badword", "slur*", "some phrase"]
```

**`ignore_users`**: Twitch login names whose `!commands`, cheer messages, resub
messages and channel point redeems are never spoken. Use it for bots, or to
mute a specific viewer.

**`ignore_words`**: a safety net so viewers can't make the TTS say things that
break Twitch's rules on your stream. If a message contains any listed word, the
**whole message is dropped** and nothing is spoken. The console shows a
`[Filter] blocked ...` line when this happens. It covers `!commands`, cheer
messages, resub messages, channel point redeems, and usernames.

- Case doesn't matter, and only whole words match, so `ass` won't block `class`.
- Common tricks are caught as well: l33tspeak (`a$$`, `sh1t`), stretched letters
  (`fuuuck`), spaced or dotted letters (`f u c k`, `f.u.c.k`) and accents.
- End a word with `*` to match any ending: `slur*` also blocks `slurs`, `slurring`.
- Multi-word phrases work too.

**Mod actions:** StreamTTS follows your mods. Deleting a chat message removes
it from the TTS queue. Timing out or banning a viewer removes all of their
queued messages, including redeems. `/clear` removes every queued chat message
(sub, gift and raid alerts stay). Anything already being spoken finishes. AutoMod-held
messages are never spoken unless a mod approves them.

Sound effects and the busy-stream backlog cap have their own config blocks —
see [Sound Effects](#sound-effects) and
[Busy Streams](#busy-streams-subathons--hype-trains).

### Instant Stop

```toml
[controls]
skip_command = 'ttsskip'            # !ttsskip  - stop the message being spoken now
clear_command = 'ttsclear'          # !ttsclear - stop it AND empty the whole queue
skip_hotkey = 'ctrl+shift+end'
clear_hotkey = 'ctrl+shift+delete'
```

- **Chat commands** work for the broadcaster and mods only, from any device.
  They ignore cooldowns.
- **Hotkeys** work anywhere on your PC, even while a game has focus, so they
  can be bound to a Stream Deck button. Use any modifiers plus a key, such as
  `alt+f9`. Set any of the four to `''` to turn it off.
- If a game runs as administrator, Windows may block hotkeys while it has focus.
  Run StreamTTS as administrator too, or use the chat commands.

---

## What Gets Spoken

Each event has an on/off switch and an editable template. `{placeholders}` fill in
automatically.

| Event            | Trigger                       | Placeholders                        |
|------------------|-------------------------------|-------------------------------------|
| `sub`            | New subscription              | `{user}` `{tier}` `{message}`       |
| `resub`          | Resubscription                | `{user}` `{tier}` `{months}` `{message}` |
| `prime`          | Sub/resub via Prime (override)| `{user}`                            |
| `subgift`        | Gifting a sub to one person   | `{user}` `{tier}` `{recipient}`     |
| `submysterygift` | Gifting subs to the community | `{user}` `{tier}` `{count}`         |
| `cheer`          | Bits / cheers                 | `{user}` `{bits}` `{message}`       |
| `raid`           | Incoming raid                 | `{user}` `{count}`                  |

```toml
[events.resub]
enabled = true
template = "{user} resubscribed for {months} months at {tier}. {message}"
```

Set `enabled = false` on any event to silence just that type. Templates can also
fire sound effects — see [Sound Effects](#sound-effects).

---

## Commands

Viewers can trigger TTS with a chat command. Commands are **off by default** — the
map ships as commented suggestions. Uncomment one to enable it.

```toml
[commands]
prefix = "!"
cooldown = 30          # seconds, per command. 0 = no cooldown.

# Suggested commands — uncomment and edit to enable. {user} and {message} available.
[commands.map]
# tts = "{user} says: {message}"
# say = "{message}"
```

With `tts` enabled, a viewer typing `!tts hello everyone` gets it spoken. The
`cooldown` throttles each command so nobody can flood the audio queue — by default a
command fires at most once every 30 seconds. Set `cooldown = 0` to disable.

---

## Channel Point Redeems

Channel point redemptions can trigger TTS too. Unlike chat events (which are read
anonymously), channel points are tied to your Twitch account — so this feature needs
a **one-time login**. It's the only part of the tool that isn't zero-auth; everything
else works without it.

### Setup

**1.** In `config.toml`, enable redeems and list the reward(s) you want spoken,
matched by title:

```toml
[redeems]
enabled = true

[[redeems.reward]]
title = "Ask Sophia a Question"   # matched case-insensitively
template = "{user} asks: {message}"
```

**2.** On the Twitch reward itself, turn **"Require Viewer to Enter Text" ON.** The
spoken message is the text the viewer types — a button-only reward has nothing to
read.

**3.** Run the tool. The first time, it prints a code:

```
Connect your Twitch account (channel point redeems)
  1. Go to:      https://www.twitch.tv/activate
  2. Enter code: WXYZ-1234
```

Open the link, enter the code, and authorize. The login is saved to `token.json` and
refreshes itself automatically — you won't be asked again.

### Picking a voice per redeem

A viewer can choose a voice by starting their message with `[voicename]`:

- `[amy] what's your favorite game?` → speaks in the `amy` voice
- `what's your favorite game?` → speaks in a **random** voice

The name matches against your voice filenames (e.g. `amy` matches `en_US-amy-medium`).

### Switching or removing the account

- **Re-login / switch account:** `run.bat --login` (or `./run.sh --login`)
- **Log out:** delete `token.json`

> **Adding or renaming rewards** only means editing `config.toml` — no re-auth
> needed. The tool receives every reward's redemptions and the title list decides
> which ones speak.

### Distributing your own build

The release build uses a Twitch app registered by the author, so end users never
touch the dev console. If you fork and ship your **own** build, register your own app
at <https://dev.twitch.tv/console/apps> with **Client Type: Public**, and set
`CLIENT_ID` in `src/auth.py`.

---

## Sound Effects

Any template can play a sound with a `{sfx "file"}` tag. Drop sound files in the
`sfx/` folder and reference them by name:

```toml
[events.sub]
enabled = true
template = '{sfx "airhorn.wav"} {user} just subscribed at {tier}!'
```

That plays `airhorn.wav`, then speaks the line. Place tags anywhere, and use as many
as you like:

```toml
template = '{sfx "drumroll.wav"} {user} raided with {count} viewers! {sfx "cheer.wav"}'
```

Set the folder (optional — defaults to `sfx`):

```toml
[sfx]
folder = "sfx"
```

Things to know:

- Use **single quotes** around the template in TOML so the inner double quotes work.
- Sounds and speech play **in order, one at a time** — an sfx never plays over the TTS.
- **WAV, FLAC, and OGG** always work. MP3 usually works, but WAV/OGG is the safe
  choice for something you distribute.
- Put files directly in `sfx/`; the tag names a file in that folder only.
- **Only your templates can trigger sounds.** If a viewer types `{sfx "..."}` in a
  sub message, `!tts`, or a redeem, it's stripped before anything plays — chat can't
  touch your soundboard.

---

## Busy Streams (Subathons & Hype Trains)

Messages are queued and played one at a time, so a burst of subs, gifts, and cheers
lines up in order instead of overlapping — no setup needed. Two things keep a flood
manageable:

- **Community gifts announce once.** A "gift 50 subs" drop is spoken as a single
  "gifting 50 subs to the community" line, not 50 separate "gifted a sub to X"
  messages. This is automatic.
- **Optional backlog cap.** On a long hype train the queue can outrun the moment.
  Cap it so the oldest messages drop and TTS stays current:

```toml
[queue]
max = 0        # max queued messages; 0 = unlimited. Try 20–30 for a busy subathon.
```

---

## Testing Your Setup

A self-test checks each part in isolation so a failure tells you exactly what broke:

```
# Windows
python\python.exe src\selftest.py

# macOS / Linux
./.venv/bin/python src/selftest.py
```

Test one layer at a time:

```
selftest.py deps          dependencies load (catches the VC++ / PortAudio issue)
selftest.py audio         play a test tone through your device
selftest.py tts           synthesize + play a real Piper line
selftest.py twitch xqc    connect to a live channel and read chat
```

Run `deps` first on any new machine — it's the fastest way to catch a missing
runtime before anything else.

---

## Troubleshooting

**"Missing python bundle" on Windows.**
You're using the source repo, not a release. Run `build.bat` once, then `run.bat`.

**onnxruntime / DLL load error (Windows).**
Install the VC++ Redistributable: <https://aka.ms/vs/17/release/vc_redist.x64.exe>

**Import error mentioning PortAudio (Linux).**
Install it: `sudo apt install libportaudio2` (or your distro's `portaudio` package).

**No sound.**
List devices (`run.bat --list-devices` / `./run.sh --list-devices`), set the right
index under `[audio] output_device`, and check the OS volume/mixer for the app.

**Speech or sound effects sound distorted/crackly.**
`volume` or `sfx_volume` is set too high and clipping. Lower it back toward `1.0` in
`config.toml` and restart — values above ~1.3–1.5 squash the audio instead of making
it louder.

**"No .onnx voices found" or a voice won't load.**
Both the `.onnx` and its `.onnx.json` must be in `voices/`, together, unrenamed. A
missing `.onnx.json` is the usual cause.

**Connects but never speaks.**
If the channel is offline or quiet, there's nothing to read. Confirm the channel
name and try while live. Remember: ordinary chat isn't spoken — only commands and
sub/cheer/raid events.

**A redeem doesn't speak.**
Check three things: the reward's title matches a `[[redeems.reward]]` entry, the
reward has **"Require Viewer to Enter Text"** enabled, and you completed the login.
Redeems with no text input have nothing to read.

**A sound effect doesn't play.**
Confirm the file is directly inside the `sfx/` folder and the name in the tag matches
exactly. Try a WAV if an MP3 won't load. Sounds only fire from your own templates —
never from viewer text.

**macOS won't open it ("unidentified developer").**
The files aren't signed. Allow it via System Settings → Privacy & Security → **Open
Anyway**, or run `xattr -d com.apple.quarantine run.sh` once.

**Windows SmartScreen warns on first run.**
Unsigned files trigger this. Click **More info → Run anyway** (only for a copy you
trust).

### Routing TTS into OBS

To send TTS to OBS instead of your speakers, install a virtual audio device and set
its index as `output_device`:

| OS | Virtual device |
|----|----------------|
| Windows | VB-Cable |
| macOS | BlackHole |
| Linux | PulseAudio / PipeWire null sink |

---

## Limitations

- **Cash donations** (Streamlabs / StreamElements / Ko-fi) aren't supported. They
  don't come through Twitch chat and need a separate connection with your own token.
- **All-chat mode** (reading every message) is off by design — only commands and
  events are spoken.
- **Multi-speaker voices** use speaker 0 only.
- **Sound effects play sequentially**, not layered under the speech.

---

## Project Layout

```
StreamTTS/
├─ run.bat            Windows launcher
├─ run.sh             macOS / Linux launcher
├─ build.bat          Windows: builds the python\ bundle (source installs only)
├─ requirements.txt
├─ config.toml
├─ python\            Windows bundle — in the RELEASE zip, not in the source repo
├─ voices\            your .onnx + .onnx.json pairs
├─ sfx\               your sound effect files (.wav / .ogg / .flac)
└─ src\
   ├─ main.py
   ├─ twitch.py       anonymous IRC reader (subs, cheers, raids, commands)
   ├─ eventsub.py     EventSub WebSocket client (channel point redeems)
   ├─ auth.py         Twitch device-code login + token storage
   ├─ events.py
   ├─ voices.py
   ├─ tts.py
   ├─ cooldown.py
   ├─ normalize.py
   ├─ wordfilter.py
   ├─ hotkeys.py
   └─ selftest.py
```

Generated locally and **not** committed to the source repo: `python\` (Windows
bundle), `.venv/` (macOS/Linux), and `token.json` (your saved Twitch login — keep
it private). That's why source installs run `build.bat` / `run.sh` first.

---

## Credits & License

- **[Piper](https://github.com/OHF-Voice/piper1-gpl)** — local TTS engine.
- **[Piper Voices](https://huggingface.co/rhasspy/piper-voices)** by Rhasspy /
  Michael Hansen — MIT-licensed voice models.
- Connects to Twitch chat anonymously over IRC (read-only) for core events; channel
  point redeems use Twitch EventSub with a one-time device-code login.

Built by Umedyn.
