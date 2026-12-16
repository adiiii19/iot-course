# PC tests for the pure logic (gesture.py and garage.py). No Pico needed.
# Run from the project root:   python tests/test_logic.py     (or: pytest tests)
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from gesture import GestureDetector, LEFT, RIGHT, FORWARD
from garage import Garage, LOCKED, WAITING, UNLOCKED, OPEN, OPEN_TOO_LONG

DT = 20  # 50 Hz


# ---------- helpers: simulated gyro data ----------
def swing(axis, peak, dur_ms=200):
    """Triangular peak on one axis (rise and fall)."""
    n = dur_ms // DT
    out = []
    for i in range(n + 1):
        k = 1 - abs(2 * i / n - 1)
        v = [0.0, 0.0, 0.0]
        v[axis] = peak * k
        out.append(tuple(v))
    return out


def still(ms):
    return [(0.0, 0.0, 0.0)] * (ms // DT)


def run(det, samples, t0=0):
    moves = []
    t = t0
    for s in samples:
        m = det.update(s, t)
        if m:
            moves.append(m)
        t += DT
    return moves


def detector():
    return GestureDetector(threshold=150, release=40, cooldown_ms=300, return_ignore_ms=800,
                           axis_turn=2, sign_left=1, axis_forward=0, sign_forward=1)


# ---------- gesture ----------
def test_single_left_detected_once():
    assert run(detector(), still(100) + swing(2, 250) + still(500)) == [LEFT]


def test_right_and_forward():
    d = detector()
    data = swing(2, -250) + still(1000) + swing(0, 250) + still(500)
    assert run(d, data) == [RIGHT, FORWARD]


def test_small_motion_ignored():
    assert run(detector(), swing(2, 100) + swing(0, 120) + still(200)) == []


def test_return_movement_ignored():
    # left and straight back to the middle -> only LEFT
    data = swing(2, 250) + still(100) + swing(2, -200) + still(500)
    assert run(detector(), data) == [LEFT]


def test_real_opposite_after_pause_counts():
    data = swing(2, 250) + still(1000) + swing(2, -250) + still(200)
    assert run(detector(), data) == [LEFT, RIGHT]


def test_backward_tilt_ignored():
    data = swing(0, 250) + still(100) + swing(0, -250) + still(300)
    assert run(detector(), data) == [FORWARD]


def test_sign_setting():
    d = GestureDetector(axis_turn=1, sign_left=-1)
    assert run(d, swing(1, -250) + still(200)) == [LEFT]


def test_full_secret_sequence():
    data = (swing(2, 250) + still(100) + swing(2, -200) + still(900)    # LEFT + return
            + swing(2, -250) + still(100) + swing(2, 200) + still(900)  # RIGHT + return
            + swing(0, 250) + still(100) + swing(0, -200) + still(500))  # FORWARD + return
    assert run(detector(), data) == [LEFT, RIGHT, FORWARD]


# ---------- garage ----------
SECRET = (LEFT, RIGHT, FORWARD)


def garage():
    return Garage(SECRET, move_timeout_ms=5000, unlock_timeout_ms=30000, open_too_long_ms=20000)


def unlock(g, t=0):
    g.on_move(LEFT, t)
    g.on_move(RIGHT, t + 1000)
    return g.on_move(FORWARD, t + 2000)


def test_correct_sequence_unlocks():
    g = garage()
    assert g.on_move(LEFT, 0) == ["move_ok"] and g.state == WAITING
    assert g.on_move(RIGHT, 1000) == ["move_ok"] and g.state == WAITING
    assert g.on_move(FORWARD, 2000) == ["move_ok", "unlocked"] and g.state == UNLOCKED


def test_wrong_first_move_not_revealed():
    # a wrong move looks the same as a right one (yellow) until all 3 are entered
    g = garage()
    assert g.on_move(RIGHT, 0) == ["move_ok"] and g.state == WAITING
    assert g.on_move(RIGHT, 1000) == ["move_ok"] and g.state == WAITING
    assert g.on_move(FORWARD, 2000) == ["wrong_key"]
    assert g.state == LOCKED and g.wrong_tries == 1


def test_wrong_move_in_middle_resets():
    g = garage()
    g.on_move(LEFT, 0)
    g.on_move(FORWARD, 500)
    assert g.on_move(FORWARD, 1000) == ["wrong_key"]
    assert g.state == LOCKED and g.progress == 0
    unlock(g, 2000)
    assert g.state == UNLOCKED and g.wrong_tries == 0


def test_long_pause_resets():
    g = garage()
    g.on_move(LEFT, 0)
    assert g.tick(4000) == []
    assert g.tick(5001) == ["move_timeout"] and g.state == LOCKED


def test_pause_timer_restarts_on_each_move():
    g = garage()
    g.on_move(LEFT, 0)
    g.on_move(RIGHT, 4000)
    assert g.tick(8000) == [] and g.state == WAITING


def test_open_only_when_unlocked():
    g = garage()
    assert g.on_open(0) == ["open_denied"] and g.state == LOCKED
    unlock(g)
    assert g.on_open(3000) == ["opened"] and g.state == OPEN and g.is_door_open()


def test_close_locks():
    g = garage()
    unlock(g)
    g.on_open(3000)
    assert g.on_close(4000) == ["closed"] and g.state == LOCKED


def test_close_when_unlocked_relocks():
    g = garage()
    unlock(g)
    assert g.on_close(3000) == ["locked"] and g.state == LOCKED


def test_unlock_timeout():
    g = garage()
    unlock(g)                     # unlocked at time 2000
    assert g.tick(31000) == []
    assert g.tick(32001) == ["relocked"] and g.state == LOCKED


def test_open_too_long_and_close():
    g = garage()
    unlock(g)
    g.on_open(3000)
    assert g.tick(22000) == []
    assert g.tick(23001) == ["open_too_long"] and g.state == OPEN_TOO_LONG
    assert g.is_door_open()
    assert g.on_close(24000) == ["closed"] and g.state == LOCKED


def test_moves_ignored_while_open():
    g = garage()
    unlock(g)
    g.on_open(3000)
    assert g.on_move(RIGHT, 3500) == [] and g.state == OPEN


def test_wrong_tries_accumulate():
    g = garage()
    for attempt in range(3):            # 3 whole wrong sequences
        for i in range(3):
            g.on_move(FORWARD, attempt * 10000 + i * 1000)
    assert g.wrong_tries == 3 and g.state == LOCKED


if __name__ == "__main__":
    tests = [(n, f) for n, f in sorted(globals().items()) if n.startswith("test_")]
    failed = 0
    for name, fn in tests:
        try:
            fn()
            print("OK    ", name)
        except AssertionError:
            failed += 1
            print("FAIL  ", name)
    print("\n%d/%d tests passed" % (len(tests) - failed, len(tests)))
    sys.exit(1 if failed else 0)
