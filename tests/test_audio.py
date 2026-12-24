from pathlib import Path

import numpy as np
import soundfile

from trap_analytics.audio import plot_recording, read_audio

SAMPLE = Path(__file__).parents[1] / "samples" / "treevibe.mp3"


def test_reads_the_first_channel(tmp_path):
    left, right = np.arange(100, dtype="int16"), np.zeros(100, dtype="int16")
    soundfile.write(tmp_path / "stereo.wav", np.column_stack([left, right]), 8000)
    samples, rate = read_audio(tmp_path / "stereo.wav")
    assert rate == 8000
    assert (samples == left).all()


def test_spectrum_peaks_at_the_tone():
    tone = (1000 * np.sin(2 * np.pi * 500 * np.arange(16000) / 8000)).astype("int16")
    line = plot_recording(tone, 8000)["Power spectral density"].axes[0].get_lines()[0]
    assert abs(line.get_xdata()[line.get_ydata().argmax()] - 500) < 8


def test_plots_the_sample_recording():
    samples, rate = read_audio(SAMPLE)
    assert rate == 8000
    assert list(plot_recording(samples, rate)) == [
        "Waveform",
        "Power spectral density",
        "Spectrogram",
    ]
