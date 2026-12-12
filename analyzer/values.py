def value_at(signals, name, t):
    """Get the value of name in signals at time t"""
    s = signals[name]
    before = s[s["Time"] <= t]
    return before[name].iloc[-1]

def change_times(signals, name):
    """Times at which the signal reports a new value (first report counts)"""
    s = signals[name]
    changed = s[name].diff() != 0
    return list(s[changed]["Time"])

def reports_outside(signals, name, t_from, t_to, expected, rel_tol):
    """Reports of the signal between t_from and t_to that are more than rel_tol away from expected."""
    s = signals[name]
    window = s[(s["Time"] >= t_from) & (s["Time"] < t_to)]
    deviation = (window[name] - expected).abs()
    return window[deviation > rel_tol * abs(expected)]