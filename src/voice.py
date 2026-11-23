"""Opt-in offline phrase detection. Vosk model and sounddevice are optional."""
import json
import os
import threading
import time
from pathlib import Path


class WakePhrase:
    def __init__(self, phrase="hey chat", timeout_seconds=8):
        self.phrase = phrase
        self.timeout = timeout_seconds
        self.until = 0.0

    def feed(self, text, *, now=None):
        now = time.monotonic() if now is None else now
        utterance = " ".join(text.lower().strip().split())
        position = utterance.find(self.phrase)
        if position >= 0:
            rest = utterance[position+len(self.phrase):].strip(" ,.!?:")
            self.until = 0.0 if rest else now + self.timeout
            return rest or None
        if self.until and now <= self.until and utterance:
            self.until = 0.0
            return utterance
        if self.until and now > self.until:
            self.until = 0.0
        return None


class VoiceListener:
    def __init__(self, on_question, on_status, model_dir=None):
        self.on_question = on_question
        self.on_status = on_status
        self.model_dir = model_dir or os.getenv("SCREEN_CONTEXT_VOSK_MODEL", "")
        self.stop_event = threading.Event()
        self.thread = None

    @property
    def running(self):
        return bool(self.thread and self.thread.is_alive() and not self.stop_event.is_set())

    def start(self):
        if not self.model_dir or not Path(self.model_dir).is_dir():
            raise RuntimeError("Set SCREEN_CONTEXT_VOSK_MODEL to your downloaded offline Vosk model folder.")
        if self.running:
            return
        self.stop_event.clear()
        self.thread = threading.Thread(target=self._listen,daemon=True)
        self.thread.start()

    def stop(self):
        self.stop_event.set()

    def _listen(self):
        try:
            import sounddevice as sd
            from vosk import Model, KaldiRecognizer
            recognizer = KaldiRecognizer(Model(self.model_dir),16000)
            detector = WakePhrase()
            self.on_status('Microphone active; say "Hey Chat" and your question.')
            with sd.RawInputStream(samplerate=16000,channels=1,dtype="int16",blocksize=4000) as stream:
                while not self.stop_event.is_set():
                    audio, overflow = stream.read(4000)
                    if not overflow and recognizer.AcceptWaveform(bytes(audio)):
                        phrase = json.loads(recognizer.Result()).get("text","")
                        question = detector.feed(phrase)
                        if question:
                            self.on_question(question)
        except Exception as exc:
            self.on_status(f"Voice listener stopped: {type(exc).__name__}: {exc}")
        finally:
            self.stop_event.set()
