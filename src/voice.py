"""Opt-in offline Vosk listening and local text-to-speech.

Voice is half-duplex: pause recognition during model processing and speech
playback so Iris does not transcribe itself. Imports have no microphone effects.
"""
from __future__ import annotations

import json
import os
import re
import threading
import time
from pathlib import Path
from typing import Callable

# A distinct event, not a phrase to forward to the vision model.
END_CONVERSATION = object()


def is_signoff(utterance: str) -> bool:
    """Only close on a brief, standalone farewell, not a passing mention."""
    normalized = " ".join(re.findall(r"[a-z0-9]+", utterance.lower().replace("’", "").replace("\x27", "")))
    return normalized in {
        "thank you", "thanks", "thank you iris", "thanks iris",
        "thank you thats all", "thanks thats all", "thank you that is all",
        "thats all", "that is all", "thats it", "all done",
        "no more questions", "nothing else", "goodbye", "bye iris",
        "goodbye iris", "end conversation", "end the conversation",
        "stop listening", "you can stop listening now",
    }


class WakePhrase:
    """Recognize a whole-word wake name; allow contextual follow-ups briefly."""

    def __init__(self, phrase: str = "iris", timeout_seconds: float = 35.0):
        self.phrase = " ".join(phrase.lower().split())
        self.timeout = timeout_seconds
        self.until = 0.0

    def arm(self, *, now: float | None = None) -> None:
        current = time.monotonic() if now is None else now
        self.until = current + self.timeout

    def reset(self) -> None:
        self.until = 0.0

    def feed(self, text: str, *, now: float | None = None) -> str | None:
        current = time.monotonic() if now is None else now
        words = " ".join(re.findall(r"[a-z0-9']+", text.lower())).strip()
        if not words:
            return None
        wake = re.search(r"(?<![a-z])" + re.escape(self.phrase) + r"(?![a-z])", words)
        if wake:
            question = words[wake.end():].strip()
            if is_signoff(question):
                self.reset()
                return END_CONVERSATION
            self.arm(now=current)
            return question or None
        # Only treat farewells as session-ending while a follow-up is active.
        if current <= self.until and self.until > 0:
            if is_signoff(words):
                self.reset()
                return END_CONVERSATION
            self.arm(now=current)
            return words
        self.reset()
        return None


class VoiceListener:
    """A single local microphone worker, with pause/resume for conversational turns."""

    def __init__(self, on_question: Callable[[str], None],
                 on_status: Callable[[str], None], model_dir: str | None = None,
                 wake_phrase: str | None = None,
                 on_end: Callable[[], None] | None = None):
        self.on_question = on_question
        self.on_status = on_status
        self.on_end = on_end or (lambda: None)
        self.model_dir = model_dir or os.getenv("SCREEN_CONTEXT_VOSK_MODEL", "")
        self.wake_phrase = wake_phrase or os.getenv("SCREEN_CONTEXT_WAKE_WORD", "iris")
        self.utterance_started = 0.0
        self.detector = WakePhrase(self.wake_phrase)
        self.stop_event = threading.Event()
        self.paused = threading.Event()
        self.thread: threading.Thread | None = None

    @property
    def running(self) -> bool:
        return bool(self.thread and self.thread.is_alive() and not self.stop_event.is_set())

    def start(self) -> None:
        if not self.model_dir or not Path(self.model_dir).is_dir():
            raise RuntimeError("Set SCREEN_CONTEXT_VOSK_MODEL to the extracted Vosk model folder.")
        if self.thread and self.thread.is_alive():
            if self.running:
                return
            raise RuntimeError('Previous microphone session is still closing.')
        self.stop_event.clear()
        self.paused.clear()
        self.detector.reset()
        self.thread = threading.Thread(target=self._listen, daemon=True)
        self.thread.start()

    def suspend(self) -> None:
        """Stop recognizing while thinking or speaking."""
        self.paused.set()

    def resume(self, *, follow_up: bool = True) -> None:
        """After speech, open a short follow-up window without saying Iris again."""
        if follow_up:
            self.detector.arm()
        else:
            self.detector.reset()
        self.paused.clear()

    def stop(self) -> None:
        self.stop_event.set()
        self.paused.set()
        self.detector.reset()

    def _listen(self) -> None:
        try:
            import sounddevice as sd
            from vosk import Model, KaldiRecognizer
            model = Model(self.model_dir)
            recognizer = KaldiRecognizer(model, 16000)
            self.on_status(f'Listening for "{self.wake_phrase.title()}" (local microphone).')
            was_paused = False
            with sd.RawInputStream(samplerate=16000, channels=1, dtype="int16",
                                   blocksize=4000) as stream:
                while not self.stop_event.is_set():
                    block_started = time.monotonic()
                    audio, overflow = stream.read(4000)
                    if self.stop_event.is_set():
                        break
                    if self.paused.is_set():
                        was_paused = True
                        continue
                    if was_paused:
                        # Discard partial speech from before the pause.
                        recognizer = KaldiRecognizer(model, 16000)
                        was_paused = False
                        self.utterance_started = 0.0
                        continue
                    if overflow:
                        continue
                    if not self.utterance_started:
                        self.utterance_started = block_started
                    if recognizer.AcceptWaveform(bytes(audio)):
                        utterance = json.loads(recognizer.Result()).get("text", "")
                        question = self.detector.feed(utterance)
                        if question is END_CONVERSATION:
                            # Leave the mic enabled but require "Iris" to start another chat.
                            self.on_end()
                        elif question:
                            # Suspend before queueing: avoids a second request while working.
                            self.suspend()
                            self.on_question(question)
                        self.utterance_started = 0.0
        except Exception as exc:
            self.stop_event.set()
            self.on_status(f"Voice listener stopped: {type(exc).__name__}. Check microphone and Vosk model configuration.")
        finally:
            self.stop_event.set()


class SpeechOutput:
    """Windows/offline speech on a worker thread, never blocking the Tk event loop."""

    def __init__(self, on_status: Callable[[str], None] | None = None):
        self.on_status = on_status or (lambda _: None)
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    @property
    def speaking(self) -> bool:
        return bool(self._thread and self._thread.is_alive())

    def stop(self) -> None:
        self._stop.set()

    def speak(self, message: str, on_done: Callable[[], None]) -> None:
        if self.speaking:
            return
        self._stop.clear()
        speech = " ".join(message.split())[:550]
        if not speech:
            on_done()
            return

        def worker() -> None:
            engine = None
            try:
                import pyttsx3
                engine = pyttsx3.init()
                engine.setProperty("rate", 178)
                engine.say(speech)
                # Iterate so the Stop speaking button has opportunities to interrupt.
                engine.startLoop(False)
                while engine.isBusy() and not self._stop.is_set():
                    engine.iterate()
                    if self._stop.wait(0.04):
                        break
                if self._stop.is_set():
                    engine.stop()
                engine.endLoop()
            except Exception as exc:
                self.on_status(f"Speech unavailable: {type(exc).__name__}. Check local speech synthesis.")
            finally:
                on_done()

        self._thread = threading.Thread(target=worker, daemon=True)
        self._thread.start()
