import numpy as np
from collections import deque
from rep_counter import angles8, PARAMS
from analyze import Analyzer

VIS_IDX = [11, 12, 23, 24, 25, 26, 27, 28]


class LiveAnalyzer:
    """Frame-by-frame live use. Har frame par push(lm) chalayen (lm: (33,4) = x,y,z,visibility).
    Reps cumulative gine jate hain (buffer slide hone par bhi), har rep ek hi baar score hota hai."""

    def __init__(self, analyzer, exercise, fps=25, buffer_sec=10, every=5, confirm_sec=1.0):
        self.an, self.ex = analyzer, exercise
        self.fps, self.every = fps, every
        self.confirm = int(confirm_sec * fps)       # valley ke itne frame baad rep confirm hota hai
        self.buf = deque(maxlen=int(buffer_sec * fps))
        self.reset()

    def reset(self):
        self.buf.clear()
        self.n = 0                  # ab tak ke valid frames
        self.counted = []           # confirmed reps ke absolute centre frames
        self.history = []           # har confirmed rep ka feedback
        self.status = 'warming_up'

    def set_exercise(self, exercise):
        self.ex = exercise
        self.reset()

    def push(self, lm):
        lm = np.asarray(lm, dtype='float32')
        if lm[VIS_IDX, 3].mean() < 0.5:
            self.status = 'person_not_fully_visible'
            return self._result([])
        self.buf.append(lm)
        self.n += 1
        if len(self.buf) < 30:
            self.status = 'warming_up'
            return self._result([])
        self.status = 'ok'
        if self.n % self.every != 0 or self.ex not in PARAMS:
            return self._result([])
        return self._result(self._process(self.confirm))

    def flush(self):
        """Session khatam hone par: aakhri adhoori rep bhi confirm kar do."""
        if len(self.buf) < 30 or self.ex not in PARAMS:
            return self._result([])
        return self._result(self._process(0))

    def warmup(self):
        """Model ka pehla (slow) call pehle hi kar do, taake live mein jhatka na aaye."""
        try:
            self.an.analyze_angles(np.random.rand(60, 8) * 100 + 40, self.ex)
        except Exception:
            pass

    def _process(self, confirm):
        A8 = angles8(np.stack(self.buf)[:, :, :2])
        T = len(A8)
        centers = Analyzer._centers(A8, self.ex)
        gap = max(PARAMS[self.ex][3], 8)
        first_abs = self.n - T
        cand = [i for i, c in enumerate(centers)
                if c <= T - 1 - confirm
                and not any(abs(first_abs + c - b) <= gap for b in self.counted)]
        if not cand:                                   # koi nayi rep nahi -> model call nahi
            return []
        per_rep = self.an.analyze_angles(A8, self.ex).get('per_rep', [])
        new = []
        for i in cand:
            rep = per_rep[i]
            self.counted.append(first_abs + centers[i])
            item = dict(rep=len(self.counted),
                        frame=None if rep['frame'] is None else first_abs + rep['frame'],
                        **{k: rep[k] for k in ('score', 'correct', 'feedback', 'joint', 'phase', 'source')})
            self.history.append(item)
            new.append(item)
        return new

    def _result(self, new):
        return dict(status=self.status, exercise=self.ex, reps=len(self.counted),
                    new_reps=new, history=self.history)
