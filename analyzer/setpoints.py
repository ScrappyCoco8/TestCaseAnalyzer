import pandas as pd

def load_setpoints(path):
    """Read the setpoint table: one row per combination, e.g. AB, EF, I, B, Setpoint."""
    return pd.read_csv(path, encoding="utf-8-sig")


def lookup_setpoint(table, values, value_column="Setpoint"):
    """The setpoint for these values ({"AB": 20.0, ...}), or None if the table has no such row."""
    match = table
    for name, value in values.items():
        match = match[match[name] == value]
    if len(match) == 0:
        return None
    return match[value_column].iloc[0]