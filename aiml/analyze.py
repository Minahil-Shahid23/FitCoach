import json, os
import numpy as np
from scipy.signal import find_peaks, medfilt
from rep_counter import angles8, PARAMS, COLS

try:
    import tensorflow as tf
    from tensorflow.keras.layers import Layer

    class AttentionLayer(Layer):          # form models ka layer (training jaisa)
        def build(self, input_shape):
            self.W = self.add_weight(name='attention_weight', shape=(input_shape[-1], 1),
                                     initializer='random_normal', trainable=True)
            self.b = self.add_weight(name='attention_bias', shape=(input_shape[1], 1),
                                     initializer='zeros', trainable=True)
            super().build(input_shape)

        def call(self, x):
            e = tf.squeeze(tf.tanh(tf.tensordot(x, self.W, axes=1) + self.b), -1)
            a = tf.nn.softmax(e, axis=1)
            return tf.reduce_sum(x * tf.expand_dims(a, -1), axis=1), a
except ImportError:                       # sirf logic test ke liye (TF ke baghair)
    tf = None

# exercise: (joint, mode), training wali settings
FORM_CFG = {'BodyWeightSquats': ('knee', 'min'), 'Lunges': ('knee', 'min'),
            'JumpingJack': ('elbow', 'max'),     'PushUps': ('elbow', 'min'),
            'PullUps': ('elbow', 'min'),         'BenchPress': ('elbow', 'min'),
            'WallPushups': ('elbow', 'min'),     'HandstandPushups': ('elbow', 'min'),
            'JumpRope': ('knee', 'min'),         'CleanAndJerk': ('elbow', 'min')}

# test accuracy of each form model (reliable = 0.70 ya zyada)
RELIABLE = {'PushUps': .95, 'WallPushups': .923, 'HandstandPushups': .846, 'PullUps': .80,
            'Lunges': .769, 'JumpRope': .72, 'BenchPress': .615, 'CleanAndJerk': .591,
            'JumpingJack': .556, 'BodyWeightSquats': .522}
MIN_RELIABLE = 0.70

ANGLE_NAMES = ['right_knee_angle', 'left_knee_angle', 'right_hip_angle',
               'left_hip_angle', 'right_elbow_angle', 'left_elbow_angle']
JNAME = ['right knee', 'left knee', 'right hip', 'left hip', 'right elbow', 'left elbow']

MSG = {'shallow': 'Your {j} does not bend enough. Go deeper.',
       'deep':    'Your {j} bends too much. Control the depth.',
       'notext':  'Your {j} does not fully straighten. Extend fully at the top.',
       'over':    'Your {j} over-extends. Keep a slight bend at the top.'}

CORRECT_IDX = 0     # LabelEncoder: correct=0, incorrect=1 (PushUps incorrect clip par probs[1]=0.996 se verify hua)
TOL = 5.0           # degrees: rules se itna bahar ho to hi "galat" maana jaye


class Analyzer:
    def __init__(self, pkg_dir):
        self.rules = json.load(open(f'{pkg_dir}/form_rules.json'))
        self.models = {}
        for ex in FORM_CFG:
            p = f'{pkg_dir}/trained_models/{ex}_form_model.h5'
            if os.path.exists(p):
                self.models[ex] = tf.keras.models.load_model(
                    p, compile=False, custom_objects={'AttentionLayer': AttentionLayer})

    # ---------- rep detection (rep_counter.count_reps wali hi logic) ----------
    @staticmethod
    def _centers(A8, exercise):
        if exercise not in PARAMS:
            return []
        mode, thr, prom, gap = PARAMS[exercise]
        c0, c1 = COLS[exercise]
        s = medfilt((A8[:, c0] + A8[:, c1]) / 2, 7)
        pk, _ = find_peaks(-s if mode == 'valley' else s,
                           height=-thr if mode == 'valley' else thr,
                           prominence=prom, distance=gap)
        return [int(c) for c in pk]

    # ---------- har rep ka poora segment (peak-to-peak), sirf 30-frame window nahi ----------
    @staticmethod
    def _segments(centers, T):
        cuts = [0] + [(a + b) // 2 for a, b in zip(centers[:-1], centers[1:])] + [T]
        return list(zip(cuts[:-1], cuts[1:]))

    # ---------- training jaisi window: poori clip ke sab se extreme angle ke gird ----------
    @staticmethod
    def _extreme_center(A6, exercise):
        joint, mode_f = FORM_CFG[exercise]
        r, l = (0, 1) if joint == 'knee' else (4, 5)
        f, a = (np.min, np.argmin) if mode_f == 'min' else (np.max, np.argmax)
        use_r = f(A6[:, r]) <= f(A6[:, l]) if mode_f == 'min' else f(A6[:, r]) >= f(A6[:, l])
        return int(a(A6[:, r] if use_r else A6[:, l]))

    # ---------- rules: poore rep segment ke min/max ko correct videos ki range se compare ----------
    def _rule_issues(self, seg, exercise, rel):
        ref = self.rules.get(exercise)
        if ref is None:
            return []
        mn, mx = seg.min(0), seg.max(0)
        issues = []
        for j in rel:
            rule = ref[ANGLE_NAMES[j]]
            for d, kind in ((mn[j] - rule['min_hi'], 'shallow'), (rule['min_lo'] - mn[j], 'deep'),
                            (rule['max_lo'] - mx[j], 'notext'),  (mx[j] - rule['max_hi'], 'over')):
                if d > 0:
                    issues.append((float(d), j, kind))
        return sorted(issues, reverse=True)

    def analyze(self, landmarks, exercise):
        A8 = angles8(np.asarray(landmarks)[:, :, :2])
        return self.analyze_angles(A8, exercise)

    def analyze_angles(self, A8, exercise):
        A6 = A8[:, :6]                                   # RK, LK, RH, LH, RE, LE
        T = len(A6)
        out = dict(exercise=exercise, frames=int(T))

        centers = self._centers(A8, exercise)
        supported = exercise in PARAMS
        out['reps'] = len(centers) if supported else None
        out['rep_counter_supported'] = supported

        if exercise not in self.models:
            out['feedback'] = 'No form model for this exercise'
            return out

        joint, mode_f = FORM_CFG[exercise]
        r, l = (0, 1) if joint == 'knee' else (4, 5)
        rel = [0, 1, 2, 3] if joint == 'knee' else [4, 5]
        m = self.models[exercise]

        if centers:
            segs = self._segments(centers, T)
        else:                                            # counter ne kuch nahi diya / unsupported
            centers = [self._extreme_center(A6, exercise)]   # training jaisa fallback
            segs = [(0, T)]

        ext = float(A6[:, [r, l]].min() if mode_f == 'min' else A6[:, [r, l]].max())  # 13-feature models
        reliable = RELIABLE.get(exercise, 0) >= MIN_RELIABLE

        per_rep = []
        for i, (c, (s0, s1)) in enumerate(zip(centers, segs)):
            st = int(np.clip(c - 15, 0, max(0, T - 30)))
            W = A6[st:st + 30]
            if len(W) < 30:
                W = np.pad(W, ((0, 30 - len(W)), (0, 0)), mode='edge')
            X = np.concatenate([W, np.diff(W, axis=0, prepend=W[0:1])], axis=1)
            if m.input_shape[-1] == 13:
                X = np.concatenate([X, np.full((30, 1), ext)], axis=1)
            p_model = float(m(X[None].astype('float32'), training=False).numpy()[0][CORRECT_IDX])

            issues = self._rule_issues(A6[s0:s1], exercise, rel)
            worst_dev = issues[0][0] if issues else 0.0

            if reliable and abs(p_model - 0.5) > 0.1:     # model faisla kare, rules batayen kahan galti
                ok, score, src = p_model >= 0.5, int(round(100 * p_model)), 'model'
            else:                                         # model ~chance hai -> rules faisla karen
                ok = worst_dev <= TOL
                score, src = int(round(max(0.0, 100 - 3 * worst_dev))), 'rules'

            joint_name, msg, frame, phase = None, 'Good form', None, None
            if not ok:
                if issues:
                    _, j, kind = issues[0]
                    joint_name = JNAME[j]
                    msg = MSG[kind].format(j=joint_name)
                    seg_j = A6[s0:s1, j]
                    frame = s0 + int(np.argmin(seg_j) if kind in ('shallow', 'deep') else np.argmax(seg_j))
                    phase = 'bottom' if kind in ('shallow', 'deep') else 'top'
                else:
                    msg = 'Form issue, check your technique'
            per_rep.append(dict(rep=i + 1, score=score, correct=bool(ok), feedback=msg,
                                joint=joint_name, frame=frame, phase=phase,
                                model_p_correct=round(p_model, 3), source=src))

        out['per_rep'] = per_rep
        out['avg_score'] = int(round(np.mean([x['score'] for x in per_rep])))
        out['form_model_reliable'] = reliable
        out['verdict_source'] = per_rep[0]['source'] if len({x['source'] for x in per_rep}) == 1 else 'mixed'

        bad = [x['feedback'] for x in per_rep if not x['correct']]
        out['good_reps'] = len(per_rep) - len(bad)
        out['summary'] = max(set(bad), key=bad.count) if bad else 'Good form'
        return out
