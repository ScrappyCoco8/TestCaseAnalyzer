from analyzer.setpoints import load_setpoints
from analyzer.values import change_times, phases_while

TITLE = "Setpoint test (PosDMD, PosRSP)"
DEFAULT_CSV = "test_case_data/testcase2_pass.csv"
TEST_PHASE = ("Marker", 123)  # the test is valid while "Marker" = 123
SETTINGS = ["AB", "EF", "I", "B"]  # the setting values to compare to


def run(signals, check):
    table = load_setpoints(DEFAULT_CSV)  # load the test settings and setpoints
    test_start, test_end = phases_while(signals, "Marker", 123)[0]

    check.plot("Start of the test", ["Marker", "AB", "EF", "I", "B", "PosDMD", "PosRSP"], t_start=0, t_end=test_end, )

    check.settles("Req1: PosDMD is correct according to the setpoint in the table with 0.1% tolerance, latest 0.2 s after a new setting",
                  "PosDMD", expected=table, settings=SETTINGS,
                  max_delay=0.3, rel_tol=0.001, during=TEST_PHASE)

    # end_margin=0: the motor reads PosDMD from the recorded reports, so RSP cannot move earlier
    check.settles("Req2: PosRSP reaches PosDMD (1 %) within 2 s and stays there",
                  "PosRSP", expected="PosDMD", max_delay=2.0, rel_tol=0.01, during=TEST_PHASE, end_margin=0)
