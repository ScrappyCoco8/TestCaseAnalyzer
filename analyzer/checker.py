"""The Checker: one method per kind of requirement.  A testcase calls them as check.settles(...).

Every call creates one Result and adds it to check.results.
"""
import os
import sys

from analyzer.loader import TIME_COLUMN
from analyzer.result import Result
from analyzer.setpoints import lookup_setpoint
from analyzer.settings import find_settings
from analyzer.values import band, change_times, phases_while, reports_outside, value_at


def _caller():
    """'setpoint_test.py, line 12': the line of the testcase that called the check."""
    frame = sys._getframe(2)
    return f"{os.path.basename(frame.f_code.co_filename)}, line {frame.f_lineno}"


class Checker:
    """Collects the results of a testcase."""

    def __init__(self, signals, title="", testcase="", csv_path=""):
        self.signals = signals
        self.title = title
        self.testcase = testcase
        self.csv_path = csv_path
        self.results = []
        self.plots = []            # (title, signal names, t_start, t_end) from check.plot()
        self.timing = {}           # run times for the report, e.g. {"loading": 0.4, "checks": 0.1}

    def plot(self, title, names, t_start=None, t_end=None):
        """Add a plot of these signals to the report, e.g. a phase of the test."""
        self.plots.append((title, [n for n in names if n in self.signals], t_start, t_end))

    def counts(self):
        counts = {"PASS": 0, "FAIL": 0, "NOT TESTABLE": 0}
        for r in self.results:
            counts[r.status()] += 1
        return counts

    def overall(self):
        """FAIL if anything failed, INCOMPLETE if something was not testable, otherwise PASS."""
        c = self.counts()
        if c["FAIL"]:
            return "FAIL"
        return "INCOMPLETE" if c["NOT TESTABLE"] else "PASS"

    # ---- checks ------------------------------------------------------------------------

    def settles(self, name, signal, expected, max_delay, rel_tol=0.0, abs_tol=0.0,
                settings=None, merge_window=1.0, end_margin=0.0, during=None):
        """`signal` reaches the expected value within max_delay and stays there until the next change.

        expected     where the expected value comes from:
                     - the name of another signal, e.g. "PosDMD": every new value of it is checked
                     - a setpoint table (load_setpoints): needs settings=
        max_delay    seconds from the change until the signal must be within rel_tol
        rel_tol      allowed deviation, relative to the expected value (0.01 = 1 %)
        abs_tol      allowed deviation as a fixed value (e.g. 0.5).  With both, the larger one counts:
                     band = max(rel_tol x |expected|, abs_tol)  - useful near 0, where 1 % of 0 is 0
        settings     signals that define a setting, e.g. ["AB", "EF", "I", "B"] (only with a table)
        merge_window changes of the settings signals less than this apart count as one setting
        end_margin   seconds before the next change that are not checked
        during       only check inside the test phase, e.g. ("Marker", 123): while Marker = 123.
                     The values at the start of the phase count as the first setting / value,
                     and nothing after the end of the phase is checked.
        """
        result = Result(name)
        result.where = _caller()
        self.results.append(result)
        reference = expected if isinstance(expected, str) else None
        result.signals = [signal] + ([reference] if reference else []) + list(settings or [])
        if during is not None:
            result.signals.append(during[0])
        source = f"the last {reference}" if reference else "the table value"
        allowed = [f"{100 * rel_tol:g} %"] if rel_tol else []
        allowed += [f"+/- {abs_tol:g}"] if abs_tol else []
        result.summary = (f"{signal} reaches {source} ({' or '.join(allowed) or 'exactly'}) "
                          f"within {max_delay:g} s and stays there")

        # NOT TESTABLE if a signal is missing in the recording
        missing = [n for n in result.signals if n not in self.signals]
        if missing:
            result.not_testable("not in the recording: " + ", ".join(missing))
            return result

        phases = None
        if during is not None:
            phases = self._phases(result, during)
            if not phases:
                return result

        if reference:
            targets = self._targets_from_signal(reference, phases)
            result.note(f"{len(targets)} value(s) of {reference} checked")
        elif settings:
            targets = self._targets_from_table(expected, settings, merge_window, phases)
            result.note(f"{len(targets)} setting(s) of {', '.join(settings)}")
        else:
            raise ValueError("expected=<table> needs settings=[...]")
        if end_margin:
            result.note(f"the last {end_margin:.3f} s before each new value are not checked (end_margin)")
        if not targets:
            result.not_testable("nothing to check: no new value / no setting")
            return result

        s = self.signals[signal]
        times, values = s[TIME_COLUMN].to_numpy(), s[signal].to_numpy(dtype=float)
        delays, too_short = [], 0
        for start, end, value, label in targets:
            if value is None:
                result.add_fail(f"{label}: no row in the table", time=start)
                continue
            stop = end - end_margin
            if stop <= start + max_delay:          # the next change comes before the time limit
                too_short += 1
                continue
            bad = reports_outside(self.signals, signal, start + max_delay, stop, value, rel_tol, abs_tol)
            if len(bad) == 0:
                delay = _settle_delay(times, values, start, stop, value, band(value, rel_tol, abs_tol))
                if delay is None:
                    result.add_pass(f"{label}: no report of {signal} after the time limit")
                else:
                    delays.append(delay)
                    result.add_pass(f"{label}: in the band after {delay:.3f} s")
            else:
                first = bad.iloc[0]
                result.add_fail(f"{label}: expected {value:g}, but {signal} = {first[signal]:g} "
                                f"at {first[TIME_COLUMN]:.3f} s ({len(bad)} reports outside)",
                                time=float(first[TIME_COLUMN]), since=start)
        if too_short:
            result.note(f"{too_short} value(s) not checked: the next change came before the time limit")
        result.set_delays(delays, max_delay)
        return result

    def _phases(self, result, during):
        """The test phases for during=(signal, value); NOT TESTABLE if there is none."""
        name, value = during
        phases = phases_while(self.signals, name, value)
        if not phases:
            result.not_testable(f"no test phase: {name} is never {value:g}")
            return []
        text = ", ".join(f"{a:.3f} s ... " + ("end" if b == float("inf") else f"{b:.3f} s") for a, b in phases)
        result.note(f"{len(phases)} test phase(s) while {name} = {value:g}: {text}")
        if phases[-1][1] == float("inf"):
            result.warn(f"{name} is still {value:g} at the end of the recording - "
                        "was the recording stopped too early?")
        return phases

    # ---- where the expected values come from: lists of (start, end, value, label) ----------

    def _targets_from_signal(self, reference, phases=None):
        """Every new value of the reference signal, valid until its next change.
        With phases: the value at the start of each phase and every new value inside it."""
        changes = change_times(self.signals, reference)
        if phases is None:
            pieces = [(changes, float("inf"))]
        else:
            pieces = [([a] + [t for t in changes if a < t < b], b) for a, b in phases]
        targets = []
        for starts, last_end in pieces:
            targets += self._reference_targets(reference, starts, last_end)
        return targets

    def _reference_targets(self, reference, starts, last_end):
        ends = starts[1:] + [last_end]
        targets = []
        for start, end in zip(starts, ends):
            value = value_at(self.signals, reference, start)
            targets.append((start, end, value, f"{reference} = {value:g} from {start:.3f} s"))
        return targets

    def _targets_from_table(self, table, settings, merge_window, phases=None):
        """Every setting, with its value from the table (None if the table has no row for it)."""
        targets = []
        for start, end, values in find_settings(self.signals, settings, merge_window, phases):
            value = lookup_setpoint(table, values)
            text = ", ".join(f"{k}={v:g}" for k, v in values.items())
            targets.append((start, end, value, f"{text} from {start:.3f} s"))
        return targets


def _settle_delay(times, values, start, stop, value, band):
    """Seconds from `start` until the signal entered the band for the last time (None: no report)."""
    inside = (times >= start) & (times < stop)
    t, v = times[inside], values[inside]
    if not len(t):
        return None
    out = abs(v - value) > band
    if not out.any():
        return max(t[0] - start, 0.0)
    last_out = out.nonzero()[0][-1]
    if last_out == len(t) - 1:
        return None
    return max(t[last_out + 1] - start, 0.0)
