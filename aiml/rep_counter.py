import numpy as np
from scipy.signal import find_peaks, medfilt

IDX = dict(no=0, ls=11, rs=12, le=13, re=14, lw=15, rw=16,
           lh=23, rh=24, lk=25, rk=26, la=27, ra=28)

def _angle(a, b, c):
    ba, bc = a - b, c - b
    cos = (ba * bc).sum(1) / (np.linalg.norm(ba, axis=1) * np.linalg.norm(bc, axis=1) + 1e-8)
    return np.degrees(np.arccos(np.clip(cos, -1, 1)))

def angles8(L):
    """L: (T,33,>=2) landmarks -> (T,8) angles
    cols: 0 R knee, 1 L knee, 4 R elbow, 5 L elbow, 6 R shoulder, 7 L shoulder"""
    P = {n: L[:, i, :2] for n, i in IDX.items()}
    return np.stack([_angle(P['rh'], P['rk'], P['ra']), _angle(P['lh'], P['lk'], P['la']),
                     _angle(P['rs'], P['rh'], P['rk']), _angle(P['ls'], P['lh'], P['lk']),
                     _angle(P['rs'], P['re'], P['rw']), _angle(P['ls'], P['le'], P['lw']),
                     _angle(P['re'], P['rs'], P['rh']), _angle(P['le'], P['ls'], P['lh'])], axis=1)

COLS = {'BodyWeightSquats': (0, 1), 'PullUps': (4, 5), 'PushUps': (4, 5),
        'WallPushups': (4, 5), 'JumpingJack': (6, 7)}

# exercise: (mode, threshold, prominence, min_gap_frames)
PARAMS = {'BodyWeightSquats': ('valley', 120, 45, 20),
          'PullUps':          ('valley', 100, 50, 8),
          'PushUps':          ('valley', 150, 15, 10),
          'WallPushups':      ('valley', 125, 18, 25),
          'JumpingJack':      ('peak',   100, 50, 8)}

SUPPORTED = list(PARAMS)   # baaki exercises (Lunges, Handstand, BenchPress, JumpRope, CleanAndJerk) unsupported

def count_reps(landmarks, exercise):
    """landmarks: (T,33,>=2) array of one video/set. Returns rep count, ya None agar unsupported."""
    if exercise not in PARAMS:
        return None
    mode, thr, prom, gap = PARAMS[exercise]
    c0, c1 = COLS[exercise]
    A = angles8(np.asarray(landmarks)[:, :, :2])
    sig = (A[:, c0] + A[:, c1]) / 2
    s = medfilt(sig, 7)
    if mode == 'valley':
        pk, _ = find_peaks(-s, height=-thr, prominence=prom, distance=gap)
    else:
        pk, _ = find_peaks(s, height=thr, prominence=prom, distance=gap)
    return len(pk)

    #Ye function poori set (video ya buffer) par count deta hai, frame-by-frame live nahi. Live webcam ke liye backend har 1-2 second mein pichle ~10 second ke landmarks buffer par count_reps dobara chala kar count update kar sakta hai. Valley confirm hone mein thodi der lagti hai, ye normal hai.
