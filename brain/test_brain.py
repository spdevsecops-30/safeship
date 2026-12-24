from release_brain import decide, judge

def test_judge():
    assert judge(5, 5, 0) == "WAIT"
    assert judge(100, 50, 0.1) == "BAD"
    assert judge(100, 0, 0.9) == "BAD"
    assert judge(100, 0, 0.1) == "GOOD"

def test_baseline():
    assert judge(100, 0, 0.24, 0.0, 0.005) == "BAD"
    assert judge(100, 50, 0.1, 0.5, 0.005) == "WAIT"
    assert judge(100, 1, 0.005, 0.0, 0.005) == "GOOD"

def test_decide():
    assert decide(["BAD"]) is None
    assert decide(["BAD", "BAD"]) == "ROLLBACK"
    assert decide(["GOOD"] * 4) == "PROMOTE"
