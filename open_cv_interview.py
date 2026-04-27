"""
=============================================================================
  REAL-TIME INTERVIEW FRAUD DETECTION SYSTEM  (v3 — rewritten)
  Uses: OpenCV + MediaPipe Face Mesh
=============================================================================

CORE RULES:
  - User should face the camera/screen at all times.
  - If user looks LEFT, RIGHT, UP, or DOWN for >= 3 seconds → WARNING.
  - If user returns to center (facing screen) → warning clears immediately.

KEY FIX (v3):
  The RAW camera frame is used for MediaPipe + solvePnP so that
  2D landmarks match the 3D model correctly.  The frame is flipped
  (mirrored) ONLY for the on-screen display.

REQUIREMENTS:
    pip install opencv-python mediapipe numpy
=============================================================================
"""

import cv2
import mediapipe as mp
import numpy as np
import time
from collections import deque


# ─────────────────────────────────────────────────────────────────────────────
#  CONFIGURABLE THRESHOLDS
# ─────────────────────────────────────────────────────────────────────────────

EAR_BLINK_THRESHOLD      = 0.21
EAR_CONSEC_FRAMES        = 2
NO_BLINK_WARNING_SECONDS = 10.0

HEAD_YAW_THRESHOLD       = 15.0    # degrees off-center horizontally
HEAD_PITCH_THRESHOLD     = 15.0    # degrees off-center vertically

GAZE_H_LEFT_THRESHOLD    = 0.35
GAZE_H_RIGHT_THRESHOLD   = 0.65
GAZE_V_UP_THRESHOLD      = 0.35
GAZE_V_DOWN_THRESHOLD    = 0.65

LOOK_AWAY_WARNING_SECONDS = 3.0
SMOOTHING_WINDOW_SIZE     = 7
WARNING_HOLD_SECONDS      = 1.5

# Set True to show yaw/pitch/gaze numbers on screen for tuning
DEBUG_OVERLAY = True


# ─────────────────────────────────────────────────────────────────────────────
#  MEDIAPIPE LANDMARK INDICES
# ─────────────────────────────────────────────────────────────────────────────

LEFT_EAR_POINTS    = [362, 385, 387, 263, 373, 380]
RIGHT_EAR_POINTS   = [33,  160, 158, 133, 153, 144]

LEFT_IRIS_INDICES   = [474, 475, 476, 477]
RIGHT_IRIS_INDICES  = [469, 470, 471, 472]

# Head pose — standard 6-point model (FIXED: use 152 for chin, not 9)
HEAD_POSE_LANDMARK_IDS = [1, 152, 33, 263, 61, 291]

MODEL_3D_POINTS = np.array([
    (  0.0,    0.0,    0.0),     # Nose tip          [1]
    (  0.0, -330.0,  -65.0),     # Chin               [152]
    (-225.0,  170.0, -135.0),    # Right eye outer    [33]
    ( 225.0,  170.0, -135.0),    # Left eye outer     [263]
    (-150.0, -150.0, -125.0),    # Right mouth corner [61]
    ( 150.0, -150.0, -125.0),    # Left mouth corner  [291]
], dtype=np.float64)

LEFT_EYE_TOP_BOT   = [386, 374]
RIGHT_EYE_TOP_BOT  = [159, 145]


# ─────────────────────────────────────────────────────────────────────────────
#  UTILITY
# ─────────────────────────────────────────────────────────────────────────────

class MovingAverage:
    def __init__(self, size: int):
        self._buf = deque(maxlen=size)

    def update(self, val: float) -> float:
        if val is not None:
            self._buf.append(val)
        return float(np.mean(self._buf)) if self._buf else 0.0

    def reset(self):
        self._buf.clear()


# ─────────────────────────────────────────────────────────────────────────────
#  MEASUREMENT FUNCTIONS  (all operate on the RAW / unflipped frame)
# ─────────────────────────────────────────────────────────────────────────────

def compute_ear(landmarks, eye_indices, img_w, img_h):
    pts = [np.array([landmarks[i].x * img_w, landmarks[i].y * img_h])
           for i in eye_indices]
    A = np.linalg.norm(pts[1] - pts[5])
    B = np.linalg.norm(pts[2] - pts[4])
    C = np.linalg.norm(pts[0] - pts[3])
    return float((A + B) / (2.0 * C + 1e-6))


def compute_gaze_h(landmarks, corner_ids, iris_ids, img_w, img_h):
    iris_cx = np.mean([landmarks[i].x for i in iris_ids]) * img_w
    left_x  = landmarks[corner_ids[0]].x * img_w
    right_x = landmarks[corner_ids[1]].x * img_w
    width   = abs(right_x - left_x) + 1e-6
    return float(np.clip((iris_cx - min(left_x, right_x)) / width, 0.0, 1.0))


def compute_gaze_v(landmarks, top_bot_ids, iris_ids, img_w, img_h):
    iris_cy = np.mean([landmarks[i].y for i in iris_ids]) * img_h
    top_y   = landmarks[top_bot_ids[0]].y * img_h
    bot_y   = landmarks[top_bot_ids[1]].y * img_h
    height  = abs(bot_y - top_y) + 1e-6
    return float(np.clip((iris_cy - min(top_y, bot_y)) / height, 0.0, 1.0))


def estimate_head_pose(landmarks, img_w, img_h):
    """
    solvePnP on the RAW frame.
    Returns (yaw, pitch) in degrees, or (None, None).
    """
    img_pts = np.array([
        (landmarks[idx].x * img_w, landmarks[idx].y * img_h)
        for idx in HEAD_POSE_LANDMARK_IDS
    ], dtype=np.float64)

    fl  = float(img_w)
    cam = np.array([[fl, 0, img_w / 2.0],
                    [0, fl, img_h / 2.0],
                    [0,  0,         1.0]], dtype=np.float64)

    ok, rvec, _ = cv2.solvePnP(MODEL_3D_POINTS, img_pts, cam,
                                np.zeros((4, 1)),
                                flags=cv2.SOLVEPNP_ITERATIVE)
    if not ok:
        return None, None

    rmat, _ = cv2.Rodrigues(rvec)
    sy = np.sqrt(rmat[0, 0] ** 2 + rmat[1, 0] ** 2)

    if sy > 1e-6:
        pitch = float(np.degrees(np.arctan2( rmat[2, 1], rmat[2, 2])))
        yaw   = float(np.degrees(np.arctan2(-rmat[2, 0], sy)))
    else:
        pitch = float(np.degrees(np.arctan2(-rmat[1, 2], rmat[1, 1])))
        yaw   = float(np.degrees(np.arctan2(-rmat[2, 0], sy)))

    return yaw, pitch


# ─────────────────────────────────────────────────────────────────────────────
#  ZONE CLASSIFIERS  (RAW frame — no mirror correction needed)
# ─────────────────────────────────────────────────────────────────────────────

def head_zone(yaw, pitch):
    """
    On the raw frame:
      yaw > 0  → user looking to their RIGHT
      yaw < 0  → user looking to their LEFT
      pitch > 0 → looking UP
      pitch < 0 → looking DOWN
    """
    if abs(yaw) > HEAD_YAW_THRESHOLD:
        return "right" if yaw > 0 else "left"
    if pitch > HEAD_PITCH_THRESHOLD:
        return "up"
    if pitch < -HEAD_PITCH_THRESHOLD:
        return "down"
    return "center"


def gaze_zone(h_ratio, v_ratio):
    if h_ratio < GAZE_H_LEFT_THRESHOLD:
        return "right"
    if h_ratio > GAZE_H_RIGHT_THRESHOLD:
        return "left"
    if v_ratio < GAZE_V_UP_THRESHOLD:
        return "up"
    if v_ratio > GAZE_V_DOWN_THRESHOLD:
        return "down"
    return "center"


def combine_zones(h_zone, g_zone):
    """Head pose is authoritative. Gaze alone cannot trigger."""
    if h_zone != "center":
        return h_zone
    return "center"


# ─────────────────────────────────────────────────────────────────────────────
#  MAIN DETECTOR
# ─────────────────────────────────────────────────────────────────────────────

class InterviewFraudDetector:
    def __init__(self):
        self.face_mesh = mp.solutions.face_mesh.FaceMesh(
            max_num_faces=1,
            refine_landmarks=True,
            min_detection_confidence=0.6,
            min_tracking_confidence=0.6,
        )
        self._yaw_avg   = MovingAverage(SMOOTHING_WINDOW_SIZE)
        self._pitch_avg = MovingAverage(SMOOTHING_WINDOW_SIZE)
        self._gaze_h    = MovingAverage(SMOOTHING_WINDOW_SIZE)
        self._gaze_v    = MovingAverage(SMOOTHING_WINDOW_SIZE)
        self._ear_below  = 0
        self._last_blink = time.time()
        self._away_since = None
        self._away_zone  = "center"
        self._warnings   = {}
        self._debug_info = {}
        self._fps_buf    = deque(maxlen=30)
        self._prev_time  = time.time()

    # ── Public API ────────────────────────────────────────────────────────

    def process_frame(self, raw_frame):
        """
        Takes a RAW (unflipped) BGR frame.
        Returns a FLIPPED (mirrored) frame with annotations for display.
        """
        fps  = self._tick_fps()
        h, w = raw_frame.shape[:2]

        rgb = cv2.cvtColor(raw_frame, cv2.COLOR_BGR2RGB)
        rgb.flags.writeable = False
        results = self.face_mesh.process(rgb)

        if results.multi_face_landmarks:
            self._clear_warning("no_face")
            lm = results.multi_face_landmarks[0].landmark
            self._check_blink(lm, w, h)
            self._check_attention(lm, w, h)
        else:
            self._away_since = None
            self._away_zone  = "center"
            self._set_warning("no_face", "WARNING: Face Not Detected")

        self._expire_warnings()

        # Flip ONLY for display
        display = cv2.flip(raw_frame, 1)
        self._render_warnings(display, w, h)
        if DEBUG_OVERLAY:
            self._render_debug(display)
        self._render_fps(display, fps)
        return display

    def release(self):
        self.face_mesh.close()

    # ── Blink ─────────────────────────────────────────────────────────────

    def _check_blink(self, lm, w, h):
        le = compute_ear(lm, LEFT_EAR_POINTS,  w, h)
        re = compute_ear(lm, RIGHT_EAR_POINTS, w, h)
        avg_ear = (le + re) / 2.0

        if avg_ear < EAR_BLINK_THRESHOLD:
            self._ear_below += 1
        else:
            if self._ear_below >= EAR_CONSEC_FRAMES:
                self._last_blink = time.time()
                self._clear_warning("no_blink")
            self._ear_below = 0

        no_blink = time.time() - self._last_blink
        if no_blink > NO_BLINK_WARNING_SECONDS:
            self._set_warning("no_blink",
                              f"WARNING: No Blink ({int(no_blink)}s)")

    # ── Attention ─────────────────────────────────────────────────────────

    def _check_attention(self, lm, w, h):
        yaw, pitch = estimate_head_pose(lm, w, h)
        if yaw is None:
            return

        s_yaw   = self._yaw_avg.update(yaw)
        s_pitch = self._pitch_avg.update(pitch)
        h_zone  = head_zone(s_yaw, s_pitch)

        try:
            lh = compute_gaze_h(lm, [362, 263], LEFT_IRIS_INDICES,  w, h)
            rh = compute_gaze_h(lm, [33,  133], RIGHT_IRIS_INDICES, w, h)
            lv = compute_gaze_v(lm, LEFT_EYE_TOP_BOT,  LEFT_IRIS_INDICES,  w, h)
            rv = compute_gaze_v(lm, RIGHT_EYE_TOP_BOT, RIGHT_IRIS_INDICES, w, h)
            s_h = self._gaze_h.update((lh + rh) / 2.0)
            s_v = self._gaze_v.update((lv + rv) / 2.0)
            g_zone = gaze_zone(s_h, s_v)
        except Exception:
            g_zone = "center"
            s_h, s_v = 0.5, 0.5

        final_zone = combine_zones(h_zone, g_zone)
        now = time.time()

        self._debug_info = {
            "yaw": s_yaw, "pitch": s_pitch,
            "gaze_h": s_h if 's_h' in dir() else 0,
            "gaze_v": s_v if 's_v' in dir() else 0,
            "head": h_zone, "gaze": g_zone, "final": final_zone,
        }

        if final_zone == "center":
            self._away_since = None
            self._away_zone  = "center"
            self._clear_warning("look_away")
        else:
            if self._away_since is None or self._away_zone != final_zone:
                self._away_since = now
                self._away_zone  = final_zone

            away_secs = now - self._away_since
            if away_secs >= LOOK_AWAY_WARNING_SECONDS:
                direction = final_zone.capitalize()
                self._set_warning(
                    "look_away",
                    f"WARNING: Looking {direction} — Not Facing Screen "
                    f"({int(away_secs)}s)"
                )

    # ── Warning helpers ───────────────────────────────────────────────────

    def _set_warning(self, key, msg):
        self._warnings[key] = (time.time(), msg)

    def _clear_warning(self, key):
        self._warnings.pop(key, None)

    def _expire_warnings(self):
        now = time.time()
        for k in [k for k, (t, _) in self._warnings.items()
                  if now - t > WARNING_HOLD_SECONDS]:
            del self._warnings[k]

    # ── Rendering ─────────────────────────────────────────────────────────

    def _render_warnings(self, frame, w, h):
        if not self._warnings:
            return
        msgs      = [m for (_, m) in self._warnings.values()]
        font      = cv2.FONT_HERSHEY_DUPLEX
        scale     = 0.65
        thickness = 2
        padding   = 12
        line_h    = 36
        box_h     = len(msgs) * line_h + padding * 2

        overlay = frame.copy()
        cv2.rectangle(overlay, (0, h - box_h - 4), (w, h), (0, 0, 0), -1)
        cv2.addWeighted(overlay, 0.55, frame, 0.45, 0, frame)
        cv2.line(frame, (0, h - box_h - 4), (w, h - box_h - 4),
                 (30, 30, 210), 2)

        for i, msg in enumerate(msgs):
            y = h - box_h + padding + i * line_h + 18
            cv2.putText(frame, msg, (13, y + 1), font, scale,
                        (0, 0, 0), thickness + 1, cv2.LINE_AA)
            cv2.putText(frame, msg, (12, y), font, scale,
                        (55, 55, 255), thickness, cv2.LINE_AA)

    def _render_debug(self, frame):
        if not self._debug_info:
            return
        d = self._debug_info
        font  = cv2.FONT_HERSHEY_SIMPLEX
        scale = 0.45
        color = (0, 255, 0)
        lines = [
            f"Yaw:{d.get('yaw',0):+.1f}  Pitch:{d.get('pitch',0):+.1f}",
            f"GazeH:{d.get('gaze_h',0):.2f}  GazeV:{d.get('gaze_v',0):.2f}",
            f"Head:{d.get('head','?')}  Gaze:{d.get('gaze','?')}  "
            f"Final:{d.get('final','?')}",
        ]
        for i, line in enumerate(lines):
            y = 18 + i * 20
            cv2.putText(frame, line, (10, y), font, scale,
                        (0, 0, 0), 2, cv2.LINE_AA)
            cv2.putText(frame, line, (10, y), font, scale,
                        color, 1, cv2.LINE_AA)

    def _render_fps(self, frame, fps):
        label = f"FPS: {fps}"
        (tw, _), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.45, 1)
        cv2.putText(frame, label,
                    (frame.shape[1] - tw - 8, 20),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.45, (90, 90, 90), 1,
                    cv2.LINE_AA)

    def _tick_fps(self):
        now = time.time()
        self._fps_buf.append(1.0 / max(now - self._prev_time, 1e-6))
        self._prev_time = now
        return int(np.mean(self._fps_buf))


# ─────────────────────────────────────────────────────────────────────────────
#  CALIBRATION
# ─────────────────────────────────────────────────────────────────────────────

def run_calibration(cap, detector, duration_sec=5.0):
    global EAR_BLINK_THRESHOLD, HEAD_YAW_THRESHOLD, HEAD_PITCH_THRESHOLD

    print(f"[CALIBRATION] Look straight at the camera for {duration_sec}s "
          "(press any key to skip)...")

    ears, yaws, pitches = [], [], []
    start = time.time()

    while time.time() - start < duration_sec:
        ret, frame = cap.read()
        if not ret:
            break
        h, w = frame.shape[:2]

        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        rgb.flags.writeable = False
        res = detector.face_mesh.process(rgb)

        if res.multi_face_landmarks:
            lm = res.multi_face_landmarks[0].landmark
            le = compute_ear(lm, LEFT_EAR_POINTS,  w, h)
            re = compute_ear(lm, RIGHT_EAR_POINTS, w, h)
            ears.append((le + re) / 2.0)
            yaw, pitch = estimate_head_pose(lm, w, h)
            if yaw is not None:
                yaws.append(yaw)
                pitches.append(pitch)

        display = cv2.flip(frame, 1)
        remaining = int(duration_sec - (time.time() - start)) + 1
        cv2.putText(display, f"CALIBRATING... {remaining}s",
                    (20, 45), cv2.FONT_HERSHEY_DUPLEX, 0.9,
                    (0, 210, 210), 2, cv2.LINE_AA)
        cv2.putText(display, "Look straight at camera. Stay still.",
                    (20, 80), cv2.FONT_HERSHEY_SIMPLEX, 0.6,
                    (180, 180, 180), 1, cv2.LINE_AA)
        cv2.imshow("Interview Monitor", display)

        if cv2.waitKey(1) & 0xFF != 255:
            print("[CALIBRATION] Skipped.")
            return

    if ears:
        baseline            = float(np.mean(ears))
        EAR_BLINK_THRESHOLD = round(baseline * 0.78, 3)
        print(f"[CALIBRATION] Baseline EAR {baseline:.3f} "
              f"-> blink threshold {EAR_BLINK_THRESHOLD:.3f}")

    if yaws and pitches:
        HEAD_YAW_THRESHOLD   = max(15.0, float(np.std(yaws))   * 3 + 10.0)
        HEAD_PITCH_THRESHOLD = max(15.0, float(np.std(pitches)) * 3 + 10.0)
        print(f"[CALIBRATION] Head thresholds -> "
              f"Yaw +/-{HEAD_YAW_THRESHOLD:.1f} deg  "
              f"Pitch +/-{HEAD_PITCH_THRESHOLD:.1f} deg")

    print("[CALIBRATION] Done.\n")


# ─────────────────────────────────────────────────────────────────────────────
#  ENTRY POINT
# ─────────────────────────────────────────────────────────────────────────────

def main():
    print("=" * 62)
    print("  INTERVIEW FRAUD DETECTION SYSTEM  v3")
    print("  Q / ESC -> quit   |   C -> re-calibrate")
    print("=" * 62)

    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        print("[ERROR] Cannot open webcam.")
        return

    cap.set(cv2.CAP_PROP_FRAME_WIDTH,  1280)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT,  720)

    detector = InterviewFraudDetector()
    run_calibration(cap, detector, duration_sec=5.0)

    print(f"[INFO] Monitoring started. "
          f"Warnings after {LOOK_AWAY_WARNING_SECONDS:.0f}s of looking away.")

    while True:
        ret, frame = cap.read()
        if not ret:
            print("[ERROR] Frame capture failed.")
            break

        # Pass RAW frame — process_frame handles flip internally
        display = detector.process_frame(frame)
        cv2.imshow("Interview Monitor", display)

        key = cv2.waitKey(1) & 0xFF
        if key in (ord('q'), ord('Q'), 27):
            break
        elif key in (ord('c'), ord('C')):
            run_calibration(cap, detector, duration_sec=5.0)

    cap.release()
    detector.release()
    cv2.destroyAllWindows()
    print("[INFO] Session ended.")


if __name__ == "__main__":
    main()