import numpy as np
VIS_IDX = [11, 12, 23, 24, 25, 26, 27, 28]

class PersonIsolator:
    def __init__(self, max_jump=0.25):
        self.prev, self.max_jump = None, max_jump
    def reset(self): self.prev = None
    def select(self, poses):
        """poses: list of (33,4) arrays. Wohi banda wapas karta hai jo pehle chuna tha."""
        cands = []
        for p in poses:
            p = np.asarray(p, 'float32')
            if p[VIS_IDX, 3].mean() < 0.5: continue
            xy = p[:, :2]
            area = (xy[:, 0].max() - xy[:, 0].min()) * (xy[:, 1].max() - xy[:, 1].min())
            cands.append((p, area, xy[[11, 12, 23, 24]].mean(0)))
        if not cands: return None
        if self.prev is not None:                       # pichle banday ke sab se qareeb wala
            best = min(cands, key=lambda t: np.linalg.norm(t[2] - self.prev))
            if np.linalg.norm(best[2] - self.prev) <= self.max_jump:
                self.prev = best[2]; return best[0]
        best = max(cands, key=lambda t: t[1])           # warna sab se bada banda
        self.prev = best[2]; return best[0]
