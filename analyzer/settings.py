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


def find_settings(signals, names, window, phases=None):
    """All settings as a list of (start, end, values); each one ends where the next one starts.
    The values are read at start + window, when all signals of a setting have changed.

    phases (optional): [(start, end), ...] - only settings inside these time ranges.  The values
    at the start of a phase count as its first setting (also if nothing changes at that moment),
    and the last setting of a phase ends with the phase."""
    starts = find_setting_starts(signals, names, window)
    if phases is None:
        return _settings_between(signals, names, window, starts, float("inf"))
    settings = []
    for phase_start, phase_end in phases:
        inside = [t for t in starts if phase_start + window < t < phase_end]
        settings += _settings_between(signals, names, window, [phase_start] + inside, phase_end)
    return settings


def _settings_between(signals, names, window, starts, last_end):
    ends = starts[1:] + [last_end]
    settings = []
    for start, end in zip(starts, ends):
        settings.append((start, end, setting_values(signals, names, start + window)))
    return settings
