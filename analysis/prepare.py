import numpy as np
from scipy.signal import butter, sosfiltfilt

from clean import RATE_HZ

LOWPASS_HZ = 4  # pupil responses are slower than this; faster wiggles are noise
HIGHPASS_HZ = 0.05  # drift slower than this (periods > 20 s) is removed
OUT_HZ = 25  # downsampled rate (50 Hz / 2)


def _zero_phase(pupil, sos):
    """Filter forwards and backwards (no time shift). Missing samples are bridged for the filter, then restored."""
    missing = np.isnan(pupil)
    idx = np.arange(len(pupil))
    filtered = sosfiltfilt(sos, np.interp(idx, idx[~missing], pupil[~missing]))
    filtered[missing] = np.nan
    return filtered


def lowpass(pupil):
    return _zero_phase(pupil, butter(2, LOWPASS_HZ, "lowpass", fs=RATE_HZ, output="sos"))


def highpass(pupil):
    return _zero_phase(pupil, butter(2, HIGHPASS_HZ, "highpass", fs=RATE_HZ, output="sos"))


def prepare(t, pupil):
    """Low-pass, high-pass, then downsample to OUT_HZ: returns (t, pupil) in mm, drift removed."""
    step = RATE_HZ // OUT_HZ
    return t[::step], highpass(lowpass(pupil))[::step]
