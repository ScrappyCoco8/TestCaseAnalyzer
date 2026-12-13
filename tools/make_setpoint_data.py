"""
Test data for the setpoint test:

    python tools/make_setpoint_data.py            -> test_case_data/testcase2_pass.csv  (should PASS)
    python tools/make_setpoint_data.py --faults   -> test_case_data/testcase2_fail.csv  (2 faults)
    python main.py test_case_data/testcase2_pass.csv

The recording is longer than the test, as on the real test bench:

    0 s ... 15 s    before the test: the parameters hold values that are NOT in the table,
                    PosDMD is moved by hand twice (10 -> 15)
    15 s            Marker = 123: the test phase starts
    15.05 s ...     60 settings (AB, EF, I, B) from the setpoint table, 10 s each
    615.05 s        Marker = 7: the test phase ends (after the last setting was held 10 s)
    616 s ... 625 s after the test: PosDMD is moved by hand again

Like the real test bench:
  - the four parameters are switched a few ms apart and each one reports every 100 ms
  - PosDMD follows a new setting after DMD_DELAY and reports every 50 ms
  - the motor reads PosDMD from these reports: PosRSP starts to move only after the
    recorded PosDMD report with the new value (never earlier)
  - PosRSP follows with a time constant (first-order lag) plus a little noise
  - Marker reports every 100 ms; jitter on the time stamps

--faults builds in:  setting 7: PosDMD is 4 % off the table (Req30 fails once)
                     setting 15: PosRSP is much slower, tau 1.5 s (Req31 fails once)
All times in the script are in milliseconds; the CSV has Time in seconds.
"""
import argparse
import os

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TABLE = os.path.join(ROOT, "test_case_data", "testcase2_setpoints.csv")
OUTPUT_PASS = os.path.join(ROOT, "test_case_data", "testcase2_pass.csv")
OUTPUT_FAIL = os.path.join(ROOT, "test_case_data", "testcase2_fail.csv")

KEYS = ["AB", "EF", "I", "B"]
VALUE_COLUMN = "Setpoint"
MARKER = "Marker"
MARKER_TEST, MARKER_IDLE, MARKER_END = 123, 0, 7

N_SETTINGS = 60                  # settings in the test run
SETTING_TIME = 10_000            # each setting lasts 10 s
TEST_START = 15_000              # Marker = 123
FIRST_SETTING = TEST_START + 50  # the script sets the first setting 50 ms after the marker
AFTER_TEST = 10_000              # recording continues 10 s after the test
IDLE_PARAMS = [99, 99, 99, 99]   # parameter values before/after the test (not in the table)
MANUAL_MOVES = [(0, 10.0), (6_000, 15.0)]   # PosDMD set by hand before the test (time, value)
MANUAL_AFTER = 1_000             # ... and once more, 1 s after the test, to 12.0

TIME_STEP = 10                   # time grid of the recording
TIME_JITTER = 0.2                # +/- ms on every time stamp
SWITCH_SKEW = 40                 # the 4 parameters are switched 0 ... 40 ms apart
PARAM_PERIOD = 100               # every parameter reports every 100 ms ...
PARAM_OFFSETS = [0, 20, 40, 60]  # ... with its own offset
MARKER_OFFSET = 80
DMD_DELAY = 60                   # PosDMD follows a new setting after 60 ms
DMD_PERIOD = 50
RSP_PERIOD = 50
RSP_OFFSET = 30
TAU = 250                        # time constant of PosRSP
RSP_NOISE = 0.0005               # +/- 0.05 % (standard deviation)
FAULT_DMD, FAULT_DMD_FACTOR = 7, 1.04
FAULT_SLOW, FAULT_TAU = 15, 1_500
RANDOM_SEED = 7


def main():
    ap = argparse.ArgumentParser(description="Generate test data for the setpoint test.")
    ap.add_argument("--faults", action="store_true", help="build in two faults (Req30 and Req31 fail)")
    args = ap.parse_args()
    rng = np.random.default_rng(RANDOM_SEED)

    table = pd.read_csv(TABLE, encoding="utf-8-sig")
    order = rng.permutation(len(table))[:N_SETTINGS]
    test = table.iloc[order].reset_index(drop=True)
    test_end = FIRST_SETTING + N_SETTINGS * SETTING_TIME
    duration = test_end + AFTER_TEST

    # ---- the schedule: one entry per switch (time, parameter values, PosDMD value, test setting no.)
    schedule = [(t, IDLE_PARAMS, v, None) for t, v in MANUAL_MOVES]
    for k in range(N_SETTINGS):
        dmd = float(test[VALUE_COLUMN][k]) * (FAULT_DMD_FACTOR if args.faults and k == FAULT_DMD else 1)
        schedule.append((FIRST_SETTING + k * SETTING_TIME, test[KEYS].iloc[k].tolist(), dmd, k))
    schedule.append((test_end + MANUAL_AFTER, IDLE_PARAMS, 12.0, None))
    switch = np.array([s[0] for s in schedule])
    params = np.array([s[1] for s in schedule], dtype=float)
    dmd_values = np.array([s[2] for s in schedule])
    slow = np.array([args.faults and s[3] == FAULT_SLOW for s in schedule])

    rows = duration // TIME_STEP + 1
    t = np.arange(rows) * TIME_STEP                       # ms
    skew = rng.integers(0, SWITCH_SKEW // TIME_STEP + 1, (len(schedule), len(KEYS))) * TIME_STEP

    def active(times, shift):
        """Number of the schedule entry that is active at these times (shift = takes effect later)."""
        return np.clip(np.searchsorted(switch + shift, times, side="right") - 1, 0, len(schedule) - 1)

    cols = {}
    r = np.arange(MARKER_OFFSET // TIME_STEP, rows, PARAM_PERIOD // TIME_STEP)
    marker = np.where(t[r] < TEST_START, MARKER_IDLE, np.where(t[r] < test_end, MARKER_TEST, MARKER_END))
    cols[MARKER] = (r, [str(v) for v in marker])

    for p, key in enumerate(KEYS):                        # the four parameters
        r = np.arange(PARAM_OFFSETS[p] // TIME_STEP, rows, PARAM_PERIOD // TIME_STEP)
        k = active(t[r], skew[:, p])
        cols[key] = (r, ["{:.2f}".format(v) for v in params[k, p]])

    # PosDMD: set DMD_DELAY after a setting (manual moves at once), recorded every 50 ms
    delay = np.array([0 if s[3] is None else DMD_DELAY for s in schedule])
    entry = active(t, delay)
    commanded = dmd_values[entry]                         # internal value, every 10 ms
    r_dmd = np.arange(0, rows, DMD_PERIOD // TIME_STEP)
    cols["PosDMD"] = (r_dmd, ["{:.3f}".format(v) for v in commanded[r_dmd]])

    # the motor only knows the reported PosDMD: last report at or before each row
    last_report = r_dmd[np.searchsorted(r_dmd, np.arange(rows), side="right") - 1]
    target = commanded[last_report]
    tau = np.where(slow[entry[last_report]], FAULT_TAU, TAU)

    y = np.empty(rows)                                    # PosRSP: first-order lag
    y[0] = target[0]
    alpha = 1 - np.exp(-TIME_STEP / tau)
    for i in range(1, rows):
        y[i] = y[i - 1] + (target[i - 1] - y[i - 1]) * alpha[i - 1]   # reacts to the row before
    r_rsp = np.arange(RSP_OFFSET // TIME_STEP, rows, RSP_PERIOD // TIME_STEP)
    noisy = y[r_rsp] * (1 + rng.normal(0, RSP_NOISE, len(r_rsp)))
    cols["PosRSP"] = (r_rsp, ["{:.4f}".format(v) for v in noisy])

    names = list(cols)
    cells = [[""] * len(names) for _ in range(rows)]
    for j, name in enumerate(names):
        for i, text in zip(*cols[name]):
            cells[i][j] = text
    stamps = np.maximum(t + rng.uniform(-TIME_JITTER, TIME_JITTER, rows), 0) / 1000.0
    out = OUTPUT_FAIL if args.faults else OUTPUT_PASS
    with open(out, "w", newline="", encoding="utf-8") as f:
        f.write(",".join(["Index", "Time"] + names) + "\n")
        for i in range(rows):
            f.write("{},{:.4f},{}\n".format(i, stamps[i], ",".join(cells[i])))
    print("{}: {:,} lines, test phase {:.2f} s ... {:.2f} s ({} = {}), {} settings".format(
        os.path.basename(out), rows, TEST_START / 1000, test_end / 1000, MARKER, MARKER_TEST, N_SETTINGS))
    if args.faults:
        for k, what in ((FAULT_DMD, "PosDMD 4 % off the table"), (FAULT_SLOW, "PosRSP slow")):
            print("  fault: setting {} at {:.2f} s: {}".format(k, (FIRST_SETTING + k * SETTING_TIME) / 1000, what))


if __name__ == "__main__":
    main()
