import os
import sys
import time

from analyzer.checker import Checker
from analyzer.loader import load_recording
from analyzer.report import summary_text, write_reports
from testcases import tc000_motor_ctrl


if __name__ == "__main__":
    testcase, testcase_name = tc000_motor_ctrl, "MotorCtrl-Test"
    csv_path = sys.argv[1] if len(sys.argv) > 1 else testcase.DEFAULT_CSV    # python main.py <file.csv>

    t0 = time.perf_counter()
    signals = load_recording(csv_path)
    t1 = time.perf_counter()
    check = Checker(signals, title=testcase.TITLE, testcase=testcase_name, csv_path=csv_path)
    testcase.run(signals, check)
    check.timing = {"loading": t1 - t0, "checks": time.perf_counter() - t1}

    csv_name = os.path.splitext(os.path.basename(csv_path))[0]
    txt, html = write_reports(check, os.path.join("reports", f"{testcase_name}_{csv_name}"))

    print(summary_text(check))
    print()
    print("Report:", html)
    print("       ", txt)
