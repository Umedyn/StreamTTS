"""Global hotkeys (work while a game or OBS has focus) for skipping / clearing TTS."""


def _to_pynput(combo: str) -> str:
    """'ctrl+shift+end' -> '<ctrl>+<shift>+<end>'  (single characters stay bare: 'ctrl+k')."""
    keys = [k.strip().lower() for k in combo.split("+") if k.strip()]
    return "+".join(k if len(k) == 1 else f"<{k}>" for k in keys)


def start_hotkeys(bindings):
    """bindings: {'ctrl+shift+end': callback, ...}. Empty combos are skipped.
    Returns the running listener (call .stop() on exit) or None."""
    bindings = {c: fn for c, fn in bindings.items() if c and c.strip()}
    if not bindings:
        return None
    try:
        from pynput import keyboard
    except Exception as e:
        print(f"[Hotkeys] disabled: pynput not available ({e}). "
              "Install it with: pip install pynput")
        return None

    mapping = {}
    for combo, fn in bindings.items():
        try:
            keyboard.HotKey.parse(_to_pynput(combo))      # validate early, with a clear error
            mapping[_to_pynput(combo)] = fn
        except Exception as e:
            print(f"[Hotkeys] invalid hotkey '{combo}': {e}")
    if not mapping:
        return None
    try:
        listener = keyboard.GlobalHotKeys(mapping)
        listener.daemon = True
        listener.start()
    except Exception as e:
        print(f"[Hotkeys] could not start: {e}")
        return None
    print(f"[Hotkeys] listening: {', '.join(bindings)}")
    return listener
