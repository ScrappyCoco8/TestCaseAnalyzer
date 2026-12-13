"""Setpoint test: a script sets AB, EF, I and B; each combination has a setpoint in a table.

The script marks the test phase: Marker = 123 while the test runs.  Only that phase is checked.
"""
from analyzer.setpoints import load_setpoints

TITLE = "Setpoint test (PosDMD, PosRSP)"
DEFAULT_CSV = "test_case_data/testcase2_pass.csv"

TEST_PHASE = ("Marker", 123)        # the test is valid while Marker = 123

SETTINGS = ["AB", "EF", "I", "B"]


def run(signals, check):
    table = load_setpoints("test_case_data/testcase2_setpoints.csv")

    check.plot("Start of the test", ["Marker", "AB", "EF", "I", "B", "PosDMD", "PosRSP"], t_start=0, t_end=46)

    check.settles("Req30: PosDMD is the table value (0.1 %) latest 0.3 s after a new setting",
                  "PosDMD", expected=table, settings=SETTINGS,
                  max_delay=0.3, rel_tol=0.001, during=TEST_PHASE)

    # end_margin=0: the motor reads PosDMD from the recorded reports, so RSP cannot move earlier
    check.settles("Req31: PosRSP reaches PosDMD (1 %) within 2 s and stays there",
                  "PosRSP", expected="PosDMD", max_delay=2.0, rel_tol=0.01, during=TEST_PHASE)
