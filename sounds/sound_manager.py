"""
sounds/sound_manager.py
Handles sound effects (via pygame.mixer) and Jarvis-style voice lines
(via pyttsx3). Drop matching .wav files into the sounds/ folder — see
the filenames in SFX below — and they'll be used automatically. If a
file is missing, that sound is silently skipped instead of crashing,
so the project still runs with zero audio assets.
"""

import os
import threading

try:
    import pygame
    _PYGAME_OK = True
except ImportError:
    _PYGAME_OK = False

try:
    import pyttsx3
    _TTS_OK = True
except ImportError:
    _TTS_OK = False

SOUND_DIR = os.path.dirname(os.path.abspath(__file__))

SFX = {
    "startup": "startup.wav",
    "repulsor_charge": "repulsor_charge.wav",
    "repulsor_fire": "repulsor_fire.wav",
    "laser": "laser.wav",
    "shield": "shield.wav",
    "missile": "missile.wav",
    "explosion": "explosion.wav",
    "hover": "hover.wav",
    "click": "click.wav",
}


class SoundManager:
    def __init__(self, enable_voice=True):
        self.enabled = _PYGAME_OK
        self.sounds = {}
        if self.enabled:
            try:
                pygame.mixer.init()
                for key, fname in SFX.items():
                    path = os.path.join(SOUND_DIR, fname)
                    if os.path.exists(path):
                        self.sounds[key] = pygame.mixer.Sound(path)
            except Exception:
                self.enabled = False

        self.voice_enabled = enable_voice and _TTS_OK
        self._tts_engine = None
        if self.voice_enabled:
            try:
                self._tts_engine = pyttsx3.init()
                self._tts_engine.setProperty("rate", 175)
            except Exception:
                self.voice_enabled = False

    def play(self, name, loop=False):
        if not self.enabled or name not in self.sounds:
            return
        self.sounds[name].play(loops=-1 if loop else 0)

    def stop(self, name):
        if self.enabled and name in self.sounds:
            self.sounds[name].stop()

    def speak(self, line):
        """Non-blocking TTS so it never stalls the render loop."""
        if not self.voice_enabled:
            return

        def _run():
            try:
                self._tts_engine.say(line)
                self._tts_engine.runAndWait()
            except Exception:
                pass

        threading.Thread(target=_run, daemon=True).start()
