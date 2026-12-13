from analyzer.loader import TIME_COLUMN


def value_at(signals, name, t):
    """Get the value of name in signals at time t"""
    s = signals[name]
    before = s[s[TIME_COLUMN] <= t]
    return before[name].iloc[-1]

def change_times(signals, name):
    """Times at which the signal reports a new value (first report counts)"""
    s = signals[name]
    changed = s[name].diff() != 0
    return list(s[changed]["Time"])

def band(expected, rel_tol=0.0, abs_tol=0.0):
    """Allowed deviation from expected: the larger of rel_tol x |expected| and abs_tol."""
    return max(rel_tol * abs(expected), abs_tol)


def reports_outside(signals, name, t_from, t_to, expected, rel_tol=0.0, abs_tol=0.0):
    """Reports of the signal between t_from and t_to that are outside expected +/- band(...)."""
    s = signals[name]
    window = s[(s[TIME_COLUMN] >= t_from) & (s[TIME_COLUMN] < t_to)]
    deviation = (window[name] - expected).abs()
    return window[deviation > band(expected, rel_tol, abs_tol)]

def phases_while(signals, name, value):
    """Time ranges [(start, end), ...] in which the signal holds `value`.
    A phase starts with the report that sets the value and ends with the first report of another
    value; end = inf if the signal still holds the value at the end of the recording."""
    s = signals[name]
    phases, start = [], None
    for t, v in zip(s[TIME_COLUMN], s[name]):
        if v == value and start is None:
            start = t
        elif v != value and start is not None:
            phases.append((start, t))
            start = None
    if start is not None:
        phases.append((start, float("inf")))
    return phases
