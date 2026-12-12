from analyzer.values import value_at, change_times

def find_setting_starts(signals, names, window):
    """Start times of the settings: changes less than `window` seconds apart count as one."""

    times = []
    for name in names:
        times.extend(change_times(signals, name))
    times.sort()

    starts = []
    for t in times:
        if not starts or t - starts[-1] > window:
            starts.append(t)
    return starts

def setting_values(signals, names, t):
    """The values of all setting signals at time t, e.g. {"ABC": 20.0, "DEF": 50.0, ...}."""
    values = {}
    for name in names:
        values[name] = value_at(signals, name, t)
    return values
