import pandas as pd

TIME_COLUMN = "Time"
IGNORED_COLUMNS = ["Index"]


def get_signal(df, name):
    """Return the reports of one signal: drop all NANs"""
    return df[[TIME_COLUMN, name]].dropna()


def load_recording(path):
    """Load the recording of the given path and return the signals """

    df = pd.read_csv(path, encoding="utf-8-sig")

    if TIME_COLUMN not in df.columns:
        raise ValueError(f"Time column {TIME_COLUMN} not found in {path}")

    signals = {}
    for name in df.columns:
        if name == TIME_COLUMN or name in IGNORED_COLUMNS:
            continue
        signals[name] = get_signal(df, name)
    return signals
