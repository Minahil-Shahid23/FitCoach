"""REFERENCE ONLY: functions copied verbatim from ml_assets/notebooks/model_training.ipynb.

Used by the parity tests. Do not edit: the point is to compare our code with the original.
"""

import numpy as np
import pandas as pd

LANDMARKS = {
    'left_shoulder': 11, 'right_shoulder': 12,
    'left_elbow': 13, 'right_elbow': 14,
    'left_wrist': 15, 'right_wrist': 16,
    'left_hip': 23, 'right_hip': 24,
    'left_knee': 25, 'right_knee': 26,
    'left_ankle': 27, 'right_ankle': 28,
}
SEQUENCE_LENGTH = 30  # har sequence mein 30 frames honge
ANGLE_COLUMNS = [
    'right_knee_angle', 'left_knee_angle',
    'right_hip_angle', 'left_hip_angle',
    'right_elbow_angle', 'left_elbow_angle'
]


def calculate_angle(a, b, c):
    """
    Teen points (a, b, c) le kar b (middle point) pe kitna angle
    bana hai, wo calculate karta hai. Jaise knee angle ke liye:
    a = hip, b = knee, c = ankle

    a, b, c har ek [x, y] coordinate hai.
    Return: angle degrees mein (0-180)
    """
    a = np.array(a)
    b = np.array(b)
    c = np.array(c)

    # Do vectors banao: b se a, aur b se c
    ba = a - b
    bc = c - b

    # Vectors ke beech ka angle nikalo (cosine rule use karke)
    cosine_angle = np.dot(ba, bc) / (np.linalg.norm(ba) * np.linalg.norm(bc) + 1e-8)
    cosine_angle = np.clip(cosine_angle, -1.0, 1.0)  # floating point errors se bachne ke liye
    angle = np.degrees(np.arccos(cosine_angle))

    return angle


def get_angles_from_row(row):
    """
    CSV ki ek row (ek frame ka data) leta hai aur us se
    knee, hip, elbow angles calculate karta hai (left aur right dono).
    """
    def get_point(landmark_name):
        idx = LANDMARKS[landmark_name]
        x = row[f'landmark_{idx}_x']
        y = row[f'landmark_{idx}_y']
        return [x, y]

    angles = {}

    # Right knee angle: hip -> knee -> ankle
    angles['right_knee_angle'] = calculate_angle(
        get_point('right_hip'), get_point('right_knee'), get_point('right_ankle')
    )

    # Left knee angle
    angles['left_knee_angle'] = calculate_angle(
        get_point('left_hip'), get_point('left_knee'), get_point('left_ankle')
    )

    # Right hip angle: shoulder -> hip -> knee
    angles['right_hip_angle'] = calculate_angle(
        get_point('right_shoulder'), get_point('right_hip'), get_point('right_knee')
    )

    # Left hip angle
    angles['left_hip_angle'] = calculate_angle(
        get_point('left_shoulder'), get_point('left_hip'), get_point('left_knee')
    )

    # Right elbow angle: shoulder -> elbow -> wrist
    angles['right_elbow_angle'] = calculate_angle(
        get_point('right_shoulder'), get_point('right_elbow'), get_point('right_wrist')
    )

    # Left elbow angle
    angles['left_elbow_angle'] = calculate_angle(
        get_point('left_shoulder'), get_point('left_elbow'), get_point('left_wrist')
    )

    return angles


def create_sequences_from_csv(csv_path, sequence_length=SEQUENCE_LENGTH):
    """
    Ek angle CSV file leta hai aur usse fixed-length sequences banata hai.

    Ab sirf raw angles nahi, balki angle VELOCITY (angle kitni tezi se
    change ho raha hai frame se frame) bhi feature ke taur pe add kiya
    jata hai. Ye movement ki "speed" capture karta hai, jo alag alag
    exercises ko differentiate karne mein madad karta hai.

    Agar video mein 90 frames hain aur sequence_length=30, to is se
    3 sequences milenge (non-overlapping windows).

    Agar video 30 frames se chhoti hai, to skip kar diya jata hai.
    """
    df = pd.read_csv(csv_path)

    if len(df) < sequence_length:
        return []

    angles_data = df[ANGLE_COLUMNS].values  # shape: (frames, 6)

    # Angle velocity nikalo (consecutive frames ke beech ka farak)
    velocity_data = np.diff(angles_data, axis=0, prepend=angles_data[0:1])  # shape: (frames, 6)

    # Angles aur velocity dono ko jod do (ab 12 features honge)
    combined_data = np.concatenate([angles_data, velocity_data], axis=1)  # shape: (frames, 12)

    sequences = []
    for start in range(0, len(combined_data) - sequence_length + 1, sequence_length):
        seq = combined_data[start:start + sequence_length]
        sequences.append(seq)

    return sequences
