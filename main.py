from analyzer.loader import load_recording
from analyzer.settings import find_setting_starts, setting_values
from analyzer.setpoints import load_setpoints, lookup_setpoint
from analyzer.values import reports_outside

SETTING_SIGNALS = ["AB", "EF", "I", "B"]
MERGE_WINDOW = 1.0
REQ30_DELAY = 0.3
REQ30_TOLERANCE = 0.001


if __name__ == "__main__":
    signals = load_recording("test_case_data/testcase2.csv")
    starts = find_setting_starts(signals, SETTING_SIGNALS, MERGE_WINDOW)
    # print(len(starts))

    table = load_setpoints("test_case_data/testcase2_setpoints.csv")

    for start in starts[:]:
        values = setting_values(signals, SETTING_SIGNALS, start + MERGE_WINDOW)
        setpoint = lookup_setpoint(table, values)
        # print(f"{start:7.2f} s  {values}  ->  setpoint {setpoint}")

    ends = starts[1:] + [float("inf")]  # each setting ends where the next one starts
    failed = 0

    for start, end in zip(starts, ends):
        values = setting_values(signals, SETTING_SIGNALS, start + MERGE_WINDOW)
        setpoint = lookup_setpoint(table, values)
        if setpoint is None:
            print(f"{start:7.2f} s  {values}: not in the table")
            failed += 1
            continue

        bad = reports_outside(signals, "PosDMD", start + REQ30_DELAY, end, setpoint, REQ30_TOLERANCE)
        if len(bad) > 0:
            failed += 1
            first = bad.iloc[0]
            print(f"{start:7.2f} s  expected {setpoint}, but PosDMD = {first['PosDMD']} "
                  f"at {first['Time']:.2f} s ({len(bad)} reports outside)")

    print("Req30:", "PASS" if failed == 0 else f"FAIL ({failed} of {len(starts)} settings)")