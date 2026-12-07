# gesture.py - PURE LOGIC: gyro readings -> "LEFT" / "RIGHT" / "FORWARD"
# Uses no hardware, so it can be tested on a PC (tests/test_logic.py).
#
# How it works:
#  - a move = angular rate goes above the threshold (TURN_THRESHOLD_DPS)
#  - after a move the sensor must settle (below RELEASE_DPS) before the next one
#  - plus a minimum gap of GESTURE_COOLDOWN_MS
#  - the hand returning to the middle (opposite turn right after) is ignored
#  - a backward tilt (= return from a forward move) is always ignored

LEFT = "LEFT"
RIGHT = "RIGHT"
FORWARD = "FORWARD"
_OPPOSITE = {LEFT: RIGHT, RIGHT: LEFT}

try:
    from time import ticks_diff as _diff   # MicroPython: survives ticks_ms wrap-around
except ImportError:
    def _diff(a, b):                       # PC
        return a - b


class GestureDetector:
    def __init__(self, threshold=150, release=40, cooldown_ms=300, return_ignore_ms=800,
                 axis_turn=2, sign_left=1, axis_forward=0, sign_forward=1):
        self.threshold = threshold
        self.release = release
        self.cooldown_ms = cooldown_ms
        self.return_ignore_ms = return_ignore_ms
        self.axis_turn = axis_turn
        self.sign_left = sign_left
        self.axis_forward = axis_forward
        self.sign_forward = sign_forward
        self.reset()

    @classmethod
    def from_config(cls):
        import config
        return cls(config.TURN_THRESHOLD_DPS, config.RELEASE_DPS,
                   config.GESTURE_COOLDOWN_MS, config.RETURN_IGNORE_MS,
                   config.AXIS_TURN, config.SIGN_LEFT,
                   config.AXIS_FORWARD, config.SIGN_FORWARD)

    def reset(self):
        self._armed = True
        self._last = None
        self._last_ms = None

    def update(self, gyro, now_ms):
        """Feed one reading (x, y, z) in deg/s. Returns a move name or None."""
        turn = gyro[self.axis_turn] * self.sign_left        # + = left
        fwd = gyro[self.axis_forward] * self.sign_forward   # + = forward

        if not self._armed:
            if abs(turn) < self.release and abs(fwd) < self.release:
                self._armed = True
            return None

        if self._last_ms is not None and _diff(now_ms, self._last_ms) < self.cooldown_ms:
            return None

        if abs(turn) >= abs(fwd):
            if abs(turn) < self.threshold:
                return None
            move = LEFT if turn > 0 else RIGHT
        else:
            if abs(fwd) < self.threshold:
                return None
            if fwd < 0:                  # backward = return movement
                self._armed = False
                return None
            move = FORWARD

        self._armed = False
        if (self._last_ms is not None and move == _OPPOSITE.get(self._last)
                and _diff(now_ms, self._last_ms) < self.return_ignore_ms):
            return None                  # hand returning from the previous turn

        self._last = move
        self._last_ms = now_ms
        return move
