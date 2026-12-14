"""Geometric calculations for Eye Aspect Ratio (EAR) and 3D head pose estimation."""

from __future__ import annotations

import cv2
import numpy as np

# 6-point MediaPipe FaceMesh eye contours: (outer, top-outer, top-inner, inner, bottom-inner, bottom-outer)
LEFT_EYE_IDX = (33, 160, 158, 133, 153, 144)
RIGHT_EYE_IDX = (362, 385, 387, 263, 373, 380)

# 6-point face subset for solvePnP head pose estimation:
# Nose tip (1), Chin (152), Left eye outer (33), Right eye outer (263), Left mouth (61), Right mouth (291)
POSE_LANDMARK_IDX = (1, 152, 33, 263, 61, 291)

# Canonical 3D face model in camera-aligned coordinates (+X right, +Y down, +Z away from camera)
CANONICAL_FACE_3D = np.array(
    [
        [0.0, 0.0, 0.0],          # Nose tip (1)
        [0.0, 330.0, -65.0],      # Chin (152)
        [-225.0, -170.0, -135.0], # Left eye outer corner (33)
        [225.0, -170.0, -135.0],  # Right eye outer corner (263)
        [-150.0, 150.0, -125.0],  # Left mouth corner (61)
        [150.0, 150.0, -125.0],   # Right mouth corner (291)
    ],
    dtype=np.float64,
)


def compute_ear(eye_points: np.ndarray) -> float:
    """Compute the 6-point Eye Aspect Ratio (Soukupova & Cech, 2016)."""
    if eye_points.shape[0] < 6:
        return 0.0
    p1, p2, p3, p4, p5, p6 = eye_points[:6]
    horiz = float(np.linalg.norm(p1 - p4))
    if horiz <= 1e-6:
        return 0.0
    vert_a = float(np.linalg.norm(p2 - p6))
    vert_b = float(np.linalg.norm(p3 - p5))
    return (vert_a + vert_b) / (2.0 * horiz)


def compute_bilateral_ear(landmarks_px: np.ndarray) -> tuple[float, float, float]:
    """Return (average_ear, left_ear, right_ear) from (N, 2) pixel landmarks."""
    left_pts = landmarks_px[list(LEFT_EYE_IDX)]
    right_pts = landmarks_px[list(RIGHT_EYE_IDX)]
    left_ear = compute_ear(left_pts)
    right_ear = compute_ear(right_pts)
    return (left_ear + right_ear) / 2.0, left_ear, right_ear


def _normalize_angle_deg(angle: float) -> float:
    """Wrap Euler angle into [-180, 180] and mirror back-facing wraparound cleanly."""
    wrapped = ((angle + 180.0) % 360.0) - 180.0
    if wrapped > 90.0:
        wrapped = 180.0 - wrapped
    elif wrapped < -90.0:
        wrapped = -180.0 - wrapped
    return float(wrapped)


def estimate_head_pose(
    landmarks_px: np.ndarray,
    img_w: int,
    img_h: int,
) -> tuple[float, float, float]:
    """Estimate (yaw_deg, pitch_deg, roll_deg) where (0, 0, 0) means facing the camera."""
    if landmarks_px.shape[0] <= max(POSE_LANDMARK_IDX) or img_w <= 0 or img_h <= 0:
        return 0.0, 0.0, 0.0

    image_points = landmarks_px[list(POSE_LANDMARK_IDX)].astype(np.float64)
    focal_length = float(max(img_w, img_h))
    camera_matrix = np.array(
        [
            [focal_length, 0.0, img_w / 2.0],
            [0.0, focal_length, img_h / 2.0],
            [0.0, 0.0, 1.0],
        ],
        dtype=np.float64,
    )
    dist_coeffs = np.zeros((4, 1), dtype=np.float64)

    success, rvec, _tvec = cv2.solvePnP(
        CANONICAL_FACE_3D,
        image_points,
        camera_matrix,
        dist_coeffs,
        flags=cv2.SOLVEPNP_ITERATIVE,
    )
    if not success:
        return 0.0, 0.0, 0.0

    rot_mat, _ = cv2.Rodrigues(rvec)
    angles, _mtx_r, _mtx_q, _qx, _qy, _qz = cv2.RQDecomp3x3(rot_mat)
    pitch = _normalize_angle_deg(float(angles[0]))
    yaw = _normalize_angle_deg(float(angles[1]))
    roll = _normalize_angle_deg(float(angles[2]))
    return yaw, pitch, roll
