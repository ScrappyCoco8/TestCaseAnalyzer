"""Result of one requirement.

Statuses:  PASS, FAIL, NOT TESTABLE (a signal is missing, or nothing could be checked).
"""
import numpy as np

DETAIL_LIMIT = 20          # failed / passed lines kept for the report


class Result:
    """Outcome of one requirement.

        result = Result("Req31: PosRSP follows PosDMD")      # id "Req31", description "PosRSP follows PosDMD"
        result.add_pass("PosDMD = 52.09 from 0.00 s: in the band after 0.030 s")
        result.add_fail("at 150.10 s PosRSP is too slow", time=152.13, since=150.10)
        result.status()          # "FAIL"
    """

    def __init__(self, name):
        self.name = name
        req_id, sep, description = name.partition(":")
        self.id, self.description = (req_id.strip(), description.strip()) if sep else (name, "")
        self.summary = ""          # what is checked, in one line
        self.n_passed = 0
        self.n_failed = 0
        self.passed_lines = []
        self.failed_lines = []
        self.fail_times = []       # times of the failures (red lines in the plot)
        self.zoom = None           # (start, end) of the first failure, for the zoom plot
        self.notes = []            # extra information for the report
        self.warnings = []         # hints that do not change the status
        self.delays = None         # measured delays, for the statistics line
        self.limit = None          # the time limit the delays are compared with
        self.signals = []          # signals the requirement looks at (for the plot)
        self.reason = ""           # why it could not be tested (NOT TESTABLE)
        self.where = ""            # "setpoint_test.py, line 12"

    @property
    def n_checked(self):
        return self.n_passed + self.n_failed

    def add_pass(self, text=""):
        """Record a check that passed."""
        self.n_passed += 1
        if text and len(self.passed_lines) < DETAIL_LIMIT:
            self.passed_lines.append(text)

    def add_fail(self, text, time=None, since=None):
        """Record a check that failed.  time = when it went wrong (red line in the plot),
        since = start of the time window that belongs to it (the plot shows since ... time)."""
        self.n_failed += 1
        if len(self.failed_lines) < DETAIL_LIMIT:
            self.failed_lines.append(text)
        if time is not None:
            if len(self.fail_times) < DETAIL_LIMIT:
                self.fail_times.append(time)
            if self.zoom is None:
                self.zoom = (time if since is None else since, time)

    def note(self, text):
        self.notes.append(text)

    def warn(self, text):
        if text not in self.warnings:
            self.warnings.append(text)

    def set_delays(self, delays, limit=None):
        self.delays = np.asarray(delays, dtype=float)
        self.limit = limit

    def not_testable(self, reason):
        """The requirement cannot be checked, e.g. because a signal is missing."""
        self.reason = reason

    def status(self):
        """PASS, FAIL, or NOT TESTABLE if nothing could be checked."""
        if self.reason or self.n_checked == 0:
            return "NOT TESTABLE"
        return "FAIL" if self.n_failed else "PASS"
