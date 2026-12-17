"""Reproduce WST's three original Soft Bell interface chimes."""

import math
import wave
from argparse import ArgumentParser
from pathlib import Path

import numpy as np

RATE = 48_000
ATTACK_SECONDS = 0.011
# Partial frequency ratio, relative amplitude, and exponential decay in seconds.
PARTIALS = (
    (1, 1, .099),
    (2.01, .24, .071),
    (2.76, .13, .052),
    (3.98, .065, .046),
    (5.42, .027, .027),
)
# Filename stem, duration, notes, onset times, strike strengths, and weighted level.
CUES = (
    ("connected", .300, ("D6",), (0,), (1,), -29.0),
    ("game-created", .500, ("A5", "D6"), (0, .178), (.82, 1), -25.5),
    ("welcome", .700, ("F#5", "A5", "D6"), (0, .158, .328), (.80, .73, 1), -25.5),
)
PITCH_CLASSES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")
# BS.1770 K-weighting biquads at 48 kHz, applied without gating.
K_FILTERS = [
    ((1.53512485958697, -2.69169618940638, 1.19839281085285),
     (-1.69065929318241, .73248077421585)),
    ((1, -2, 1), (-1.99004745483398, .99007225036621)),
]


def samples(seconds):
    return round(seconds * RATE)


def midi(note):
    return (int(note[-1]) + 1) * 12 + PITCH_CLASSES.index(note[:-1])


def hz(note):
    return 440 * 2 ** ((midi(note) - 69) / 12)


def strike(note, length):
    t = np.arange(length) / RATE
    attack = np.sin(.5 * np.pi * np.minimum(t / ATTACK_SECONDS, 1)) ** 2
    # Finish each note with a raised-cosine taper, even when its decay is long.
    release = np.sin(.5 * np.pi * np.minimum((t[-1] - t) / .070, 1)) ** 2
    tone = np.zeros(length)
    for ratio, amplitude, decay in PARTIALS:
        tone += amplitude * np.exp(-t / decay) * np.sin(2 * np.pi * hz(note) * ratio * t)
    return tone * attack * release


def weighted_level(signal):
    # Express each cue's weighted energy over a common 400 ms reference.
    filtered = np.pad(signal, (0, samples(.080)))
    for (b0, b1, b2), (a1, a2) in K_FILTERS:
        result = np.empty_like(filtered)
        z1 = z2 = 0.0
        for index, value in enumerate(filtered):
            output = b0 * value + z1
            z1 = b1 * value - a1 * output + z2
            z2 = b2 * value - a2 * output
            result[index] = output
        filtered = result
    return db(np.dot(filtered, filtered) ** .5 / math.sqrt(samples(.400)))


def db(amplitude):
    return 20 * math.log10(amplitude) if amplitude else -math.inf


def render(duration, notes, onsets, accents, target):
    signal = np.zeros(samples(duration))
    for note, onset, accent in zip(notes, onsets, accents, strict=True):
        start = samples(onset)
        length = min(samples(.335), len(signal) - start - samples(.005))
        signal[start:start + length] += accent * strike(note, length)
    signal *= 10 ** ((target - weighted_level(signal)) / 20)
    if np.max(np.abs(signal)) >= 0.5:
        raise ValueError("Rendered cue exceeds headroom target.")
    return np.rint(signal * 32768).astype("<i2")


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("output_directory", type=Path, help="An empty output directory")
    output_directory = parser.parse_args().output_directory
    output_directory.mkdir(parents=True, exist_ok=True)
    if any(output_directory.iterdir()):
        parser.error("the output directory must be empty")
    for name, duration, notes, onsets, accents, target in CUES:
        pcm = render(duration, notes, onsets, accents, target)
        path = output_directory / f"{name}.wav"
        with path.open("xb") as output, wave.open(output, "wb") as wav:
            wav.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
            wav.writeframes(pcm.tobytes())


if __name__ == "__main__":
    main()
