# garage.py - PURE LOGIC: state machine (Figure 2 of the plan)
# Uses no hardware, so it can be tested on a PC (tests/test_logic.py).
#
#   LOCKED --any 1st move--> WAITING --3 moves, all correct--> UNLOCKED --OPEN--> OPEN
#     ^                        |                                  |                 |
#     +--3 moves, wrong / pause+                                  |          timer ends
#     +--CLOSE / timeout------------------------------------------+                 v
#     +--CLOSE------------------------------------------------------------- OPEN_TOO_LONG
#     +--CLOSE------------------------------------------------------------- OPEN
#
# The moves are collected and checked only when the whole sequence has been
# entered. So the lights never reveal which single move was right or wrong.
#
# Every method returns a list of events (strings). Later the same events
# are sent over MQTT.

LOCKED = "LOCKED"
WAITING = "WAITING"
UNLOCKED = "UNLOCKED"
OPEN = "OPEN"
OPEN_TOO_LONG = "OPEN_TOO_LONG"

try:
    from time import ticks_diff as _diff
except ImportError:
    def _diff(a, b):
        return a - b


class Garage:
    def __init__(self, secret, move_timeout_ms=5000, unlock_timeout_ms=30000,
                 open_too_long_ms=20000, now_ms=0):
        self.secret = tuple(secret)
        self.move_timeout_ms = move_timeout_ms
        self.unlock_timeout_ms = unlock_timeout_ms
        self.open_too_long_ms = open_too_long_ms
        self.state = LOCKED
        self.moves = []          # moves entered so far in this attempt
        self.progress = 0        # how many moves entered so far (= len(self.moves))
        self.wrong_tries = 0     # consecutive wrong attempts (for the alert)
        self._since = now_ms     # when the current state / latest move started

    @classmethod
    def from_config(cls, now_ms=0):
        import config
        return cls(config.SECRET, config.MOVE_TIMEOUT_MS, config.UNLOCK_TIMEOUT_MS,
                   config.OPEN_TOO_LONG_MS, now_ms)

    def _go(self, state, now_ms, *events):
        self.state = state
        self._since = now_ms
        return list(events)

    def _reset_moves(self):
        self.moves = []
        self.progress = 0

    def is_door_open(self):
        return self.state in (OPEN, OPEN_TOO_LONG)

    # ----- inputs -----
    def on_move(self, move, now_ms):
        if self.state == LOCKED:
            self._reset_moves()                # a new attempt starts
        elif self.state != WAITING:
            return []                          # unlocked / open: moves are ignored

        self.moves.append(move)
        self.progress = len(self.moves)

        if len(self.moves) < len(self.secret):
            # any move (right or wrong) -> WAITING, yellow light
            return self._go(WAITING, now_ms, "move_ok")

        # whole sequence entered -> check it now
        correct = tuple(self.moves) == self.secret
        self._reset_moves()
        if correct:
            self.wrong_tries = 0
            return self._go(UNLOCKED, now_ms, "move_ok", "unlocked")
        self.wrong_tries += 1
        return self._go(LOCKED, now_ms, "wrong_key")

    def on_open(self, now_ms):
        if self.state == UNLOCKED:
            return self._go(OPEN, now_ms, "opened")
        if self.is_door_open():
            return []
        return ["open_denied"]

    def on_close(self, now_ms):
        if self.is_door_open():
            return self._go(LOCKED, now_ms, "closed")
        if self.state == UNLOCKED:
            return self._go(LOCKED, now_ms, "locked")
        return []

    def tick(self, now_ms):
        """Call regularly (e.g. 10 times per second): handles the timers."""
        t = _diff(now_ms, self._since)
        if self.state == WAITING and t > self.move_timeout_ms:
            self._reset_moves()
            return self._go(LOCKED, now_ms, "move_timeout")
        if self.state == UNLOCKED and t > self.unlock_timeout_ms:
            return self._go(LOCKED, now_ms, "relocked")
        if self.state == OPEN and t > self.open_too_long_ms:
            return self._go(OPEN_TOO_LONG, now_ms, "open_too_long")
        return []
