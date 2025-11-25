#!/usr/bin/env python3
"""Lojban TTS via Piper using espeak-ng's jbo phonemizer.

Uses espeak-ng's Lojban voice for phonemization, then Piper for synthesis.
"""

import sys
import io
import wave
import asyncio
import struct

# Use the voice_facilitator venv
VENV_PATH = "/home/john/Development/meta_agentics/voice_facilitator/venv/lib/python3.11/site-packages"
sys.path.insert(0, VENV_PATH)
sys.path.insert(0, "/home/john/Development/meta_agentics/voice_facilitator/piper_files")

import piper_phonemize
from piper import PiperVoice
import background_audio as audio

# Audio device - use pulse (15) or default (20)
AUDIO_DEVICE = 15  # pulse


def load_voice():
    """Load Piper voice."""
    voice = PiperVoice.load(
        "/home/john/Development/meta_agentics/voice_facilitator/piper_files/en_US-libritts_r-medium.onnx",
        config_path="/home/john/Development/meta_agentics/voice_facilitator/piper_files/en_US-libritts_r-medium.onnx.json",
        use_cuda=False
    )
    return voice


SYNTH_ARGS = {
    "speaker_id": 127,
    "length_scale": 1.1,  # Slightly slower for clarity
    "noise_scale": 0.333,
    "noise_w": 0.333,
}


def lojban_to_phonemes(text: str, pad_short: bool = True) -> list[str]:
    """Convert Lojban text to IPA phonemes using espeak-ng's jbo voice.

    Args:
        text: Lojban text to convert
        pad_short: Add silence padding for short utterances (helps with playback)
    """
    result = piper_phonemize.phonemize_espeak(text, 'jbo')
    # Flatten the list of lists
    phonemes = []
    for sentence in result:
        phonemes.extend(sentence)

    # Pad short utterances with silence (space = silence in phoneme sequence)
    if pad_short and len(phonemes) < 10:
        phonemes = [' '] + phonemes + [' ', ' ']

    return phonemes


def synthesize_phonemes(voice, phonemes: list[str], **kwargs) -> bytes:
    """Synthesize audio from phonemes."""
    phoneme_ids = voice.phonemes_to_ids(phonemes)
    raw_audio = voice.synthesize_ids_to_raw(phoneme_ids, **kwargs)
    return raw_audio


def raw_to_wav(raw_audio: bytes, sample_rate: int = 22050) -> io.BytesIO:
    """Convert raw audio bytes to WAV format."""
    wav_io = io.BytesIO()
    with wave.open(wav_io, "wb") as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)  # 16-bit
        wav_file.setframerate(sample_rate)
        wav_file.writeframes(raw_audio)
    wav_io.seek(0)
    return wav_io


def speak_lojban(voice, text: str):
    """Speak Lojban text using jbo phonemization."""
    print(f"Text: {text}")

    # Get Lojban phonemes
    phonemes = lojban_to_phonemes(text)
    print(f"Phonemes: {phonemes}")

    # Synthesize
    raw_audio = synthesize_phonemes(voice, phonemes, **SYNTH_ARGS)

    # Convert to WAV and play
    wav_io = raw_to_wav(raw_audio)
    asyncio.run(audio.play_buffer(wav_io, device_index=AUDIO_DEVICE))


def speak_english(voice, text: str):
    """Speak English text (for comparison)."""
    print(f"English: {text}")
    with io.BytesIO() as wav_io:
        with wave.open(wav_io, "wb") as wav_file:
            voice.synthesize(text, wav_file, **SYNTH_ARGS, sentence_silence=0.3)
        asyncio.run(audio.play_buffer(wav_io))


def save_lojban_wav(voice, text: str, filename: str):
    """Save Lojban speech to WAV file."""
    print(f"Text: {text}")
    phonemes = lojban_to_phonemes(text)
    print(f"Phonemes: {phonemes}")

    raw_audio = synthesize_phonemes(voice, phonemes, **SYNTH_ARGS)

    with wave.open(filename, "wb") as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(22050)
        wav_file.writeframes(raw_audio)

    print(f"Saved to: {filename}")


def main():
    print("Loading Piper voice...")
    voice = load_voice()
    print("Voice loaded!\n")

    # Test phrases with English translations
    phrases = [
        ("coi", "Hello"),
        ("mi klama", "I go"),
        ("mi klama lo zarci", "I go to the store"),
        ("do klama ma", "Where are you going?"),
        ("la djan klama lo zdani", "John goes home"),
        ("xu do djica lo ckafi", "Do you want coffee?"),
        ("mi pu klama lo zarci", "I went to the store"),
        ("coi ro do", "Hello everyone"),
        ("mi prami do", "I love you"),
    ]

    # Save first few to files for testing
    import os
    os.makedirs("/tmp/lojban_tts", exist_ok=True)

    for i, (lojban, english) in enumerate(phrases[:3]):
        print(f"\n{'='*50}")
        print(f"Lojban: {lojban}")
        print(f"English: {english}")
        print("-" * 30)

        filename = f"/tmp/lojban_tts/phrase_{i}.wav"
        save_lojban_wav(voice, lojban, filename)

    print(f"\n✓ Files saved to /tmp/lojban_tts/")
    print("Play with: aplay /tmp/lojban_tts/phrase_0.wav")

    # Try live playback
    print("\nAttempting live playback...")
    for lojban, english in phrases:
        print(f"\n{'='*50}")
        print(f"Lojban: {lojban}")
        print(f"English: {english}")
        print("-" * 30)

        speak_lojban(voice, lojban)

        input("\nPress Enter for next phrase (or Ctrl+C to exit)...")

    print("\n✓ Demo complete!")


if __name__ == "__main__":
    if len(sys.argv) > 1:
        # Quick mode: speak the argument directly
        text = " ".join(sys.argv[1:])
        print(f"Loading voice...")
        voice = load_voice()
        speak_lojban(voice, text)
    else:
        main()
