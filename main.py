from analyzer.loader import load_recording

if __name__ == "__main__":
    signals = load_recording("test_case_data/testdata_big.csv")
    print(signals.keys())