from analyzer.loader import load_recording
from testcases import setpoint_test

if __name__ == "__main__":
    signals = load_recording("test_case_data/testcase2.csv")
    print(setpoint_test.TITLE)
    setpoint_test.run(signals)
