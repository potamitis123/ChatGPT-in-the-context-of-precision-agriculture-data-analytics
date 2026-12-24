"""Waveform, power spectrum and spectrogram of a TreeVibes or wingbeat recording."""

import numpy as np
import soundfile
from matplotlib.figure import Figure
from scipy.signal import spectrogram, welch

from .plotting import BLUES, subplots


def read_audio(path) -> tuple[np.ndarray, int]:
    """First channel of an mp3 or wav file as 16-bit samples, with its sampling rate."""
    samples, rate = soundfile.read(path, dtype="int16", always_2d=True)
    return samples[:, 0], rate


def plot_recording(samples: np.ndarray, rate: int) -> dict[str, Figure]:
    waveform, ax = subplots(figsize=(10, 4))
    ax.plot(np.arange(len(samples)) / rate, samples, linewidth=0.5)
    ax.set(title="Waveform", xlabel="Time (s)", ylabel="Amplitude")

    psd, ax = subplots(figsize=(10, 4))
    ax.semilogy(*welch(samples, fs=rate, nperseg=1024))
    ax.set(title="Power spectral density", xlabel="Frequency (Hz)", ylabel="Power (amplitude²/Hz)")

    frequencies, times, power = spectrogram(samples, fs=rate, nperseg=1024)
    levels = 10 * np.log10(np.where(power > 0, power, np.nan))
    spectro, ax = subplots(figsize=(10, 4))
    mesh = ax.pcolormesh(times, frequencies, levels, shading="gouraud", cmap=BLUES)
    ax.grid(False)
    ax.set(title="Spectrogram", xlabel="Time (s)", ylabel="Frequency (Hz)")
    spectro.colorbar(mesh, ax=ax, label="Intensity (dB)")

    return {"Waveform": waveform, "Power spectral density": psd, "Spectrogram": spectro}
