import sys
import time
import tomllib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from voices import VoicePool
from tts import PiperEngine, Speaker
from twitch import TwitchChat
from events import to_line, parse_voice_prefix, split_sfx, strip_sfx, _fmt
from normalize import clean_text
from cooldown import Cooldown
from wordfilter import WordFilter
from hotkeys import start_hotkeys
from auth import TwitchAuth


def main():
    if "--list-devices" in sys.argv:
        import sounddevice as sd
        print(sd.query_devices())
        return

    root = Path(__file__).resolve().parent.parent
    with open(root / "config.toml", "rb") as f:
        cfg = tomllib.load(f)

    if "--login" in sys.argv:                       # force re-auth / switch account
        TwitchAuth(str(root / "token.json")).ensure(force_login=True)
        return

    channel = (cfg.get("twitch", {}).get("channel") or "").strip().lstrip("#")
    if not channel or channel.lower() == "your_channel_name":
        print("[Main] No Twitch channel set. Open config.toml and set channel under [twitch]")
        print("       to your channel name, e.g.  channel = 'mychannel'")
        sys.exit(1)

    vcfg = cfg.get("voices", {})
    pool = VoicePool(
        folder=str((root / vcfg.get("folder", "voices")).resolve()),
        default=vcfg.get("default", ""),
        mode=vcfg.get("mode", "default"),
    )
    engine = PiperEngine(
        length_scale=float(vcfg.get("length_scale", 0.95)),
        pitch_semitones=float(vcfg.get("pitch_semitones", 0.0)),
    )
    if vcfg.get("preload", True):
        engine.preload(pool.voices)
    else:
        engine.preload([pool.default])   # warm at least the default so the first line isn't delayed
    speaker = Speaker(
        engine,
        output_device=int(cfg.get("audio", {}).get("output_device", -1)),
        sfx_dir=str((root / cfg.get("sfx", {}).get("folder", "sfx")).resolve()),
        max_queue=int(cfg.get("queue", {}).get("max", 0)),
        volume=float(cfg.get("audio", {}).get("volume", 1.0)),
        sfx_volume=float(cfg.get("audio", {}).get("sfx_volume", 1.0)),
    )

    cmd_cooldown = Cooldown(float(cfg.get("commands", {}).get("cooldown", 0)))
    filters = cfg.get("filters", {})
    word_filter = WordFilter(filters.get("ignore_words", []))
    ignore_users = {u.lower() for u in filters.get("ignore_users", [])}

    def _blocked(text, ev):
        if word_filter.blocked(text):
            print(f"[Filter] blocked {ev.kind} from {ev.user or 'unknown'} (ignore_words match)")
            return True
        return False

    def _speak_line(line, voice, ev):
        seq = []
        for kind, val in split_sfx(line):
            if kind == "text":
                c = clean_text(val)
                if c:
                    seq.append(("text", c))
            else:
                seq.append(("sfx", val))
        if seq:
            speaker.enqueue_sequence(seq, voice, ev.login, ev.msg_id)

    controls = cfg.get("controls", {})
    skip_cmd = (controls.get("skip_command", "ttsskip") or "").lower().lstrip("!")
    clear_cmd = (controls.get("clear_command", "ttsclear") or "").lower().lstrip("!")

    def do_skip(source):
        speaker.skip()
        print(f"[Control] skipped current message ({source})")

    def do_clear(source):
        n = speaker.clear()
        print(f"[Control] stopped and cleared {n} queued message(s) ({source})")

    def on_event(ev):
        if ev.kind == "command" and ev.command in (skip_cmd, clear_cmd) and ev.command:
            if ev.is_mod:            # broadcaster & mods only; bypasses cooldown and filters
                (do_skip if ev.command == skip_cmd else do_clear)(f"!{ev.command} by {ev.user}")
            return
        if ev.login and ev.login in ignore_users:
            print(f"[Filter] ignored {ev.kind} from {ev.user} (ignore_users)")
            return
        if ev.kind == "redeem":
            rewards = {r["title"].lower(): r for r in cfg.get("redeems", {}).get("reward", [])}
            rd = rewards.get(ev.reward_title.lower())
            if not rd:
                print(f"[Redeem] '{ev.reward_title}' not configured for TTS — skipping")
                return
            vname, clean = parse_voice_prefix(ev.message)
            clean = strip_sfx(clean)                          # viewers can't inject sfx
            if _blocked(f"{ev.user} {clean}", ev):
                return
            tmpl = rd.get("template", "{message}")
            seq = []
            for kind, val in split_sfx(tmpl):
                if kind == "sfx":
                    seq.append(("sfx", val))
                else:
                    text = clean_text(_fmt(val, {"user": ev.user, "message": clean}) or "")
                    if text:
                        seq.append(("text", text))
            if seq:
                speaker.enqueue_sequence(seq, pool.find(vname) or pool.random_voice(), ev.login)
            print(f"[Redeem] ({ev.reward_title}) voice={vname or 'random'}")
            return

        vname = None
        if ev.kind == "command":
            vname, ev.message = parse_voice_prefix(ev.message)

        line = to_line(ev, cfg)
        if not line:
            return
        if _blocked(strip_sfx(line), ev):     # checked before cooldown, so a blocked message doesn't use it up
            return
        if ev.kind == "command" and not cmd_cooldown.ready(ev.command):
            print(f"[Command] '{ev.command}' on cooldown ({cmd_cooldown.remaining(ev.command):.0f}s)")
            return
        voice = (pool.find(vname) if vname else None) or pool.pick(user=ev.user)
        _speak_line(line, voice, ev)
        print(f"[Speak] ({ev.kind})")

    def on_clear(login="", msg_id="", everything=False):
        """A mod deleted a message, timed out/banned a viewer, or cleared chat:
        drop their not-yet-spoken TTS from the queue."""
        n = speaker.purge(login=login, msg_id=msg_id, chat_only=everything)
        if n:
            what = "chat clear" if everything else (f"timeout/ban of {login}" if login else "deleted message")
            print(f"[Mod] removed {n} queued message(s) after {what}")

    # --- Twitch chat (anonymous IRC) ---
    tw = TwitchChat(
        channel=channel,
        on_event=on_event,
        ignore_users=filters.get("ignore_users", []),
        on_clear=on_clear,
        max_chars=int(filters.get("max_chars", 300)),
        command_prefix=cfg.get("commands", {}).get("prefix", "!"),
    )
    tw.start()

    # --- Channel point redeems (EventSub, needs one-time login) ---
    es = None
    redeems_cfg = cfg.get("redeems", {})
    if redeems_cfg.get("enabled") and redeems_cfg.get("reward"):
        auth = TwitchAuth(str(root / "token.json"))
        if auth.ensure():
            from eventsub import EventSubClient
            es = EventSubClient(auth, on_event)
            es.start()
            print(f"[Redeems] listening for #{auth.login} (id {auth.user_id})")
        else:
            print("[Redeems] disabled — authorization not completed.")

    # --- Global hotkeys (instant stop) ---
    hk = start_hotkeys({
        controls.get("skip_hotkey", "ctrl+shift+end"): lambda: do_skip("hotkey"),
        controls.get("clear_hotkey", "ctrl+shift+delete"): lambda: do_clear("hotkey"),
    })

    print("[Main] Running. Ctrl+C to quit.")
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\n[Main] Shutting down.")
        tw.stop()
        if hk:
            hk.stop()
        if es:
            es.stop()
        speaker.stop()


if __name__ == "__main__":
    main()