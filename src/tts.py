from __future__ import annotations
import os
import queue
import threading
import time
from pathlib import Path
from typing import Optional

import numpy as np
import sounddevice as sd

from piper.voice import PiperVoice
from piper import SynthesisConfig


def _ensure_espeak_data_path():
    if os.environ.get("ESPEAK_DATA_PATH"):
        return
    try:
        import piper
        espeak_dir = Path(piper.__file__).resolve().parent / "espeak-ng-data"
        if espeak_dir.exists():
            os.environ["ESPEAK_DATA_PATH"] = str(espeak_dir)
    except Exception as e:
        print(f"[TTS] Could not set ESPEAK_DATA_PATH: {e}")

def _apply_gain(samples, gain: float):
    """Scale playback volume. Clips rather than wraps/distorts past full scale."""
    if gain == 1.0:
        return samples
    if np.issubdtype(samples.dtype, np.integer):
        info = np.iinfo(samples.dtype)
        out = np.clip(samples.astype(np.float32) * gain, info.min, info.max)
        return out.astype(samples.dtype)
    return np.clip(samples.astype(np.float32) * gain, -1.0, 1.0).astype(samples.dtype)


class PiperEngine:
    def __init__(self, length_scale: float = 0.95, pitch_semitones: float = 0.0):
        _ensure_espeak_data_path()
        self.length_scale = float(length_scale)
        self.pitch_semitones = float(pitch_semitones)
        self._cache: dict[str, PiperVoice] = {}
        self._lock = threading.Lock()

    def preload(self, paths):
        """Load every voice now so there's no first-use hitch mid-stream."""
        ok = 0
        for p in paths:
            if self._get_voice(p) is not None:
                ok += 1
        print(f"[TTS] Preloaded {ok}/{len(paths)} voice(s).")
        return ok

    def _get_voice(self, onnx_path: str) -> Optional[PiperVoice]:
        key = str(onnx_path)
        with self._lock:
            v = self._cache.get(key)
            if v is None:
                if not Path(key).exists():
                    print(f"[TTS] Voice not found: {key}")
                    return None
                try:
                    v = PiperVoice.load(key)
                    self._cache[key] = v
                    print(f"[TTS] Loaded voice: {Path(key).name}")
                except Exception as e:
                    print(f"[TTS] Failed to load {key}: {e}")
                    return None
            return v

    def render(self, text: str, onnx_path: str):
        """Return (int16 mono samples, sample_rate) or (None, 0)."""
        text = (text or "").strip()
        if not text:
            return None, 0
        voice = self._get_voice(onnx_path)
        if voice is None:
            return None, 0

        cfg = SynthesisConfig(length_scale=self.length_scale, volume=1.0, normalize_audio=True)
        chunks, sr = [], 22050
        try:
            for ch in voice.synthesize(text, syn_config=cfg):
                b = getattr(ch, "audio_int16_bytes", None)
                if b:
                    chunks.append(np.frombuffer(b, dtype=np.int16))
                    sr = getattr(ch, "sample_rate", sr)
        except Exception as e:
            print(f"[TTS] synth error: {e}")
            return None, 0

        if not chunks:
            return None, 0
        samples = np.concatenate(chunks) if len(chunks) > 1 else chunks[0]
        if abs(self.pitch_semitones) > 1e-3:
            sr = int(sr * (2.0 ** (self.pitch_semitones / 12.0)))  # NB: shifts speed too
        return samples, sr


class Speaker:
    def __init__(self, engine, output_device=-1, gap_ms=120, sfx_dir="sfx",
                 max_queue=0, volume=1.0, sfx_volume=1.0):
        self.engine = engine
        self.device = None if output_device is None or output_device < 0 else int(output_device)
        self.gap_ms = int(gap_ms)
        self.sfx_dir = Path(sfx_dir)
        self.max_queue = int(max_queue)
        self.volume = max(0.0, float(volume))
        self.sfx_volume = max(0.0, float(sfx_volume))
        self._q = queue.Queue(maxsize=self.max_queue) if self.max_queue > 0 else queue.Queue()
        self._alive = threading.Event(); self._alive.set()
        self._skip = threading.Event()     # set by skip(): abandon the item being spoken
        self._t =threading.Thread(target=self._loop, name="tts_speaker", daemon=True)
        self._t.start()

    def enqueue(self, text, onnx_path, login="", msg_id=""):
        self.enqueue_sequence([("text", text)], onnx_path, login, msg_id)

    def enqueue_sequence(self, parts, onnx_path, login="", msg_id=""):
        """login / msg_id identify the viewer content so mods can purge it later."""
        item = (parts, onnx_path, (login or "").lower(), msg_id or "")
        if self.max_queue > 0:
            try:
                self._q.put_nowait(item)
            except queue.Full:
                try: self._q.get_nowait()          # drop oldest to stay current
                except queue.Empty: pass
                try: self._q.put_nowait(item)
                except queue.Full: pass
        else:
            self._q.put(item)

    def _loop(self):
        while self._alive.is_set():
            try:
                parts, onnx, _, _ = self._q.get(timeout=0.5)
            except queue.Empty:
                continue
            self._skip.clear()
            for kind, val in parts:
                if not self._alive.is_set() or self._skip.is_set():
                    break
                if kind == "text":
                    self._play_tts(val, onnx)
                elif kind == "sfx":
                    self._play_sfx(val)
            time.sleep(self.gap_ms / 1000.0)

    def _play_tts(self, text, onnx):
        samples, sr = self.engine.render(text, onnx)
        if samples is None or self._skip.is_set():   # skipped while rendering
            return
        samples = _apply_gain(samples, self.volume)
        try:
            sd.play(samples, samplerate=sr, device=self.device); sd.wait()
        except Exception as e:
            print(f"[TTS] playback error: {e}")

    def _play_sfx(self, filename):
        path = self.sfx_dir / Path(filename).name
        if not path.exists():
            print(f"[SFX] not found: {path}")
            return
        try:
            import soundfile as sf
            data, sr = sf.read(str(path), dtype="float32")
            data = _apply_gain(data, self.sfx_volume)
            sd.play(data, samplerate=sr, device=self.device); sd.wait()
        except Exception as e:
            print(f"[SFX] play error ({filename}): {e}")

    def purge(self, login=None, msg_id=None, chat_only=False) -> int:
        """Drop queued (not yet playing) items. Matches a viewer login, a single chat
        message id, or with chat_only every item that came from a chat message.
        Returns how many were removed."""
        login = (login or "").lower()

        def drop(item):
            _, _, ilogin, imsg = item
            if msg_id and imsg == msg_id:
                return True
            if login and ilogin == login:
                return True
            return chat_only and bool(imsg)

        with self._q.mutex:
            before = len(self._q.queue)
            kept = [it for it in self._q.queue if not drop(it)]
            self._q.queue.clear()
            self._q.queue.extend(kept)
            self._q.not_full.notify_all()
            return before - len(kept)

    def skip(self):
        """Stop whatever is being spoken right now (text and any remaining sfx in it)."""
        self._skip.set()
        try:
            sd.stop()          # makes the blocking sd.wait() in the speaker thread return
        except Exception as e:
            print(f"[TTS] stop error: {e}")

    def clear(self) -> int:
        """Skip the current item and empty the whole queue. Returns items removed."""
        with self._q.mutex:
            n = len(self._q.queue)
            self._q.queue.clear()
            self._q.not_full.notify_all()
        self.skip()
        return n

    def stop(self):
        self._alive.clear()