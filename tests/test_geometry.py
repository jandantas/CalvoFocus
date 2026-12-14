"""Unit tests for Eye Aspect Ratio (EAR) and 3D head pose estimation."""

from __future__ import annotations

import math
import unittest

import cv2
import numpy as np

from src.vision.geometry import (
    CANONICAL_FACE_3D,
    LEFT_EYE_IDX,
    POSE_LANDMARK_IDX,
    RIGHT_EYE_IDX,
    compute_bilateral_ear,
    estimate_head_pose,
)


def _euler_to_rvec(pitch_deg: float, yaw_deg: float, roll_deg: float) -> np.ndarray:
    rx, ry, rz = map(math.radians, (pitch_deg, yaw_deg, roll_deg))
    mx = np.array(
        [[1, 0, 0], [0, math.cos(rx), -math.sin(rx)], [0, math.sin(rx), math.cos(rx)]],
        dtype=np.float64,
    )
    my = np.array(
        [[math.cos(ry), 0, math.sin(ry)], [0, 1, 0], [-math.sin(ry), 0, math.cos(ry)]],
        dtype=np.float64,
    )
    mz = np.array(
        [[math.cos(rz), -math.sin(rz), 0], [math.sin(rz), math.cos(rz), 0], [0, 0, 1]],
        dtype=np.float64,
    )
    rot_mat = mz @ my @ mx
    rvec, _ = cv2.Rodrigues(rot_mat)
    return rvec


def _project_pose_landmarks(
    pitch_deg: float,
    yaw_deg: float,
    roll_deg: float,
    img_w: int = 640,
    img_h: int = 480,
) -> np.ndarray:
    focal = float(max(img_w, img_h))
    camera_matrix = np.array(
        [[focal, 0.0, img_w / 2.0], [0.0, focal, img_h / 2.0], [0.0, 0.0, 1.0]],
        dtype=np.float64,
    )
    dist = np.zeros((4, 1), dtype=np.float64)
    rvec = _euler_to_rvec(pitch_deg, yaw_deg, roll_deg)
    tvec = np.array([[0.0], [0.0], [1200.0]], dtype=np.float64)
    projected, _ = cv2.projectPoints(CANONICAL_FACE_3D, rvec, tvec, camera_matrix, dist)
    projected = projected.reshape(-1, 2)

    landmarks = np.zeros((468, 2), dtype=np.float64)
    for pt_2d, lm_idx in zip(projected, POSE_LANDMARK_IDX):
        landmarks[lm_idx] = pt_2d
    return landmarks


class TestGeometry(unittest.TestCase):
    def test_bilateral_ear_open_vs_closed(self) -> None:
        landmarks = np.zeros((468, 2), dtype=np.float64)

        # Open eyes: width = 20, height = 6 -> EAR = (6 + 6) / (2 * 20) = 0.30
        open_eye = np.array(
            [[100, 100], [106, 97], [114, 97], [120, 100], [114, 103], [106, 103]],
            dtype=np.float64,
        )
        for lm_idx, pt in zip(LEFT_EYE_IDX, open_eye):
            landmarks[lm_idx] = pt
        for lm_idx, pt in zip(RIGHT_EYE_IDX, open_eye + np.array([60.0, 0.0])):
            landmarks[lm_idx] = pt

        avg_open, left_open, right_open = compute_bilateral_ear(landmarks)
        self.assertAlmostEqual(avg_open, 0.30, places=2)
        self.assertAlmostEqual(left_open, 0.30, places=2)
        self.assertAlmostEqual(right_open, 0.30, places=2)

        # Closed eyes: height = 1 -> EAR = (1 + 1) / (2 * 20) = 0.05
        closed_eye = np.array(
            [[100, 100], [106, 99.5], [114, 99.5], [120, 100], [114, 100.5], [106, 100.5]],
            dtype=np.float64,
        )
        for lm_idx, pt in zip(LEFT_EYE_IDX, closed_eye):
            landmarks[lm_idx] = pt
        for lm_idx, pt in zip(RIGHT_EYE_IDX, closed_eye + np.array([60.0, 0.0])):
            landmarks[lm_idx] = pt

        avg_closed, _, _ = compute_bilateral_ear(landmarks)
        self.assertLess(avg_closed, 0.10)

    def test_head_pose_straight_and_turned(self) -> None:
        # Looking straight at the camera
        lms_straight = _project_pose_landmarks(0.0, 0.0, 0.0)
        yaw, pitch, roll = estimate_head_pose(lms_straight, 640, 480)
        self.assertLess(abs(yaw), 5.0)
        self.assertLess(abs(pitch), 5.0)
        self.assertLess(abs(roll), 5.0)

        # Head turned sideways (yaw +35 deg)
        lms_yaw = _project_pose_landmarks(0.0, 35.0, 0.0)
        yaw_turn, pitch_turn, _ = estimate_head_pose(lms_yaw, 640, 480)
        self.assertGreater(abs(yaw_turn), 25.0)
        self.assertLess(abs(pitch_turn), 10.0)

        # Head pitched down (pitch +30 deg)
        lms_pitch = _project_pose_landmarks(30.0, 0.0, 0.0)
        yaw_p, pitch_p, _ = estimate_head_pose(lms_pitch, 640, 480)
        self.assertGreater(abs(pitch_p), 22.0)
        self.assertLess(abs(yaw_p), 10.0)
