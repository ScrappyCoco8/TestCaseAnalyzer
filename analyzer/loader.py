"""Loader for testcase data. Loads a .csv and creates a signal dataframe.
Also adds a cache file for fast loading"""

import pandas as pd
import os


TIME_COLUMN = "Time"
IGNORED_COLUMNS = ["Index"]
CACHE_DIR = "cache"
CACHE_VERSION = 2          # increase when the content of the cache changes: old cache files are not used

def get_signal(df, name):
    """Return the reports of one signal: drop all NANs"""
    return df[[TIME_COLUMN, name]].dropna()


def read_csv(path):
    """Read the recording of the given path and return the signals """
    df = pd.read_csv(path, encoding="utf-8-sig")
    if TIME_COLUMN not in df.columns:
        raise ValueError(f"Time column {TIME_COLUMN} not found in {path}")
    signals = {TIME_COLUMN: df[[TIME_COLUMN]]}     # the time of every line, for the data quality
    for name in df.columns:
        if name == TIME_COLUMN or name in IGNORED_COLUMNS:
            continue
        signals[name] = get_signal(df, name)
    return signals


def cache_path_for(path):
    """cache/testcase1_v2.pkl for test_case_data/testcase1.csv"""
    name = os.path.splitext(os.path.basename(path))[0]
    return os.path.join(CACHE_DIR, f"{name}_v{CACHE_VERSION}.pkl")


def load_recording(path):
    """Load a recording, from the cache if it is up to date, otherwise from the CSV."""
    cache_path = cache_path_for(path)
    if os.path.exists(cache_path) and os.path.getmtime(cache_path) > os.path.getmtime(path):
        return pd.read_pickle(cache_path)

    signals = read_csv(path)
    os.makedirs(CACHE_DIR, exist_ok=True)
    pd.to_pickle(signals, cache_path)
    return signals