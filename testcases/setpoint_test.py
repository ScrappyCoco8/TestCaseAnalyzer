"""Setpoint test: a script sets AB, EF, I and B; each combination has a setpoint in a table.

Req30: PosDMD is the table value.
Req31: PosRSP follows PosDMD.
"""
from analyzer.settings import find_setting_starts, setting_values
from analyzer.setpoints import load_setpoints, lookup_setpoint
from analyzer.values import change_times, reports_outside, value_at

TITLE = "Setpoint test (PosDMD, PosRSP)"

SETTING_SIGNALS = ["AB", "EF", "I", "B"]
MERGE_WINDOW = 1.0
SETPOINT_TABLE = "test_case_data/testcase2_setpoints.csv"


def check_req30(signals):
    """Req30: PosDMD is the table value (0.1 %) latest 0.3 s after a new setting."""
    delay = 0.3
    tolerance = 0.001

    table = load_setpoints(SETPOINT_TABLE)
    starts = find_setting_starts(signals, SETTING_SIGNALS, MERGE_WINDOW)
    ends = starts[1:] + [float("inf")]  # each setting ends where the next one starts
    failed = 0

    for start, end in zip(starts, ends):
        values = setting_values(signals, SETTING_SIGNALS, start + MERGE_WINDOW)
        setpoint = lookup_setpoint(table, values)
        if setpoint is None:
            print(f"{start:7.2f} s  {values}: not in the table")
            failed += 1
            continue

        bad = reports_outside(signals, "PosDMD", start + delay, end, setpoint, tolerance)
        if len(bad) > 0:
            failed += 1
            first = bad.iloc[0]
            print(f"{start:7.2f} s  expected {setpoint}, but PosDMD = {first['PosDMD']} "
                  f"at {first['Time']:.2f} s ({len(bad)} reports outside)")

    print("Req30:", "PASS" if failed == 0 else f"FAIL ({failed} of {len(starts)} settings)")


def check_req31(signals):
    """Req31: PosRSP reaches PosDMD (1 %) within 2 s and stays there."""
    delay = 2.0
    tolerance = 0.01
    end_margin = 0.0   # the motor reads PosDMD from the recorded reports: RSP cannot move earlier

    dmd_changes = change_times(signals, "PosDMD")
    dmd_ends = dmd_changes[1:] + [float("inf")]
    failed = 0

    for start, end in zip(dmd_changes, dmd_ends):
        expected = value_at(signals, "PosDMD", start)
        bad = reports_outside(signals, "PosRSP", start + delay, end - end_margin, expected, tolerance)
        if len(bad) > 0:
            failed += 1
            first = bad.iloc[0]
            print(f"{start:7.2f} s  PosDMD = {expected}, but PosRSP = {first['PosRSP']} "
                  f"at {first['Time']:.2f} s ({len(bad)} reports outside)")

    print("Req31:", "PASS" if failed == 0 else f"FAIL ({failed} of {len(dmd_changes)} changes)")


def run(signals):
    """Run all requirements of this test."""
    check_req30(signals)
    check_req31(signals)
