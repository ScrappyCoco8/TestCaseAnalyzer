"""
Data quality of a recording, for the report:

  - time stamps: the typical step between CSV lines and how much it varies (jitter)
  - per signal: number of reports, first/last report, how regularly it reports and gaps
"""
import numpy as np

from analyzer.loader import TIME_COLUMN

GAP_FACTOR = 3.0        # a gap is a pause longer than GAP_FACTOR x the signal's period


def fmt_ms(seconds):
    """0.0002 -> '0.2 ms'"""
    return "{:.3g} ms".format(round(1000.0 * seconds, 6))


def period(times):
    """Typical time between two reports [s] if the signal reports regularly, else None."""
    if len(times) < 3:
        return None
    d = np.diff(times)
    d = d[d > 0]
    if len(d) < 2:
        return None
    p10, p50, p90 = np.percentile(d, [10, 50, 90])
    return float(p50) if p90 <= 1.5 * p10 else None


def recording_info(signals):
    """[(label, text), ...] about the time stamps of the recording."""
    if TIME_COLUMN not in signals:
        return []
    t = signals[TIME_COLUMN][TIME_COLUMN].dropna().to_numpy(dtype=float)
    if len(t) < 3:
        return []
    dt = np.diff(t)
    dt = dt[dt > 0]
    if len(dt) < 2:
        return []
    p10, p50, p90 = np.percentile(dt, [10, 50, 90])
    if p90 <= 1.5 * p10:
        spread = float(np.percentile(np.abs(dt - p50), 99))
        return [("Row step", "{} +/- {} (99 % of the steps)".format(fmt_ms(p50), fmt_ms(spread)))]
    return [("Row step", "irregular (median {}): the lines are not on a fixed time grid".format(fmt_ms(p50)))]


def signal_table(signals, names):
    """(headers, rows) with one row per signal."""
    headers = ["Signal", "Reports", "First", "Last", "Reports every", "Largest gap",
               "Gaps > {:g} x period".format(GAP_FACTOR)]
    rows = []
    for name in names:
        times = signals[name][TIME_COLUMN].to_numpy(dtype=float)
        n = len(times)
        if n == 0:
            rows.append([name, 0, "-", "-", "-", "-", "-"])
            continue
        p = period(times)
        gap, gaps = "-", "-"
        if n > 1:
            diffs = np.diff(times)
            i = int(np.argmax(diffs))
            gap = "{:.3f} s at {:.3f} s".format(diffs[i], times[i])
            if p:
                gaps = int((diffs > GAP_FACTOR * p).sum())
        rows.append([name, n, "{:.3f} s".format(times[0]), "{:.3f} s".format(times[-1]),
                     "{:.3f} s".format(p) if p else ("once" if n == 1 else "irregular"), gap, gaps])
    return headers, rows


def used_signals(check):
    """The signals the requirements used (each once, in order of appearance)."""
    seen = []
    for r in check.results:
        for name in r.signals:
            if name in check.signals and name not in seen:
                seen.append(name)
    return seen
