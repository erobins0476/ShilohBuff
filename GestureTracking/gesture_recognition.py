"""
Gesture recognition (Python 3.12 / MediaPipe Tasks API).

This module only SEES gestures. It does not know what a gesture should do.
When a gesture is held long enough, it calls on_trigger(hands) in a
background thread so the camera never freezes.

`hands` is a dict of {hand: gesture_name} holding every hand that is making
a recognised gesture:

    {"Right": "Six"}                    one hand
    {"Left": "Bird", "Right": "Six"}    both hands at once

"Left" and "Right" are the PERSON's own hands. A hand that is visible but not
making a known gesture is left out, so a relaxed hand never blocks the other.

Distance/angle robustness comes from two changes:
  1. Geometry uses hand_world_landmarks (real 3D meters, centered on the
     hand), so hand size on screen no longer matters.
  2. Each finger is classified by how much it BENDS at its joints (angles),
     not by tip-to-wrist distance. Angles don't change with distance or
     rotation.

Every gesture is just a pattern of which fingers are extended:
    [thumb, index, middle, ring, pinky]
"""

import cv2
import mediapipe as mp
import time
import math
import os
import platform
import threading
import urllib.request

from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision

IS_WINDOWS = platform.system() == "Windows"
CAMERA_INDEX = 0      # USB cam: usually 1 on a laptop, 0 on Jetson
CAMERA_BACKEND = cv2.CAP_DSHOW if IS_WINDOWS else cv2.CAP_V4L2
HEADLESS = not IS_WINDOWS and not os.environ.get("DISPLAY")  # no window over SSH

MODEL_PATH = "hand_landmarker.task"
MODEL_URL = (
    "https://storage.googleapis.com/mediapipe-models/hand_landmarker/"
    "hand_landmarker/float16/latest/hand_landmarker.task"
)

# ---------------- Tunable thresholds ----------------
FINGER_BEND_THRESHOLD = 80   # degrees; finger total bend below this = extended
THUMB_BEND_THRESHOLD = 50    # degrees; thumb total bend below this = straight
THUMB_REACH_THRESHOLD = 1.0  # thumb tip-to-pinky-knuckle / palm length

# Timing is in seconds, so it behaves the same at 5 fps or 30 fps
HOLD_SECONDS = 1.0           # how long a gesture must be held to trigger
TIMEOUT_SECONDS = 3.0        # give up if nothing triggers within this window
RELEASE_SECONDS = 0.3        # gesture must be gone this long before re-arming

NUM_HANDS = 2

# True  = the frame is flipped like a mirror before detection (the preview
#         then behaves like a mirror, and MediaPipe's Left/Right labels are
#         the person's real hands).
# False = raw camera image; the labels are inverted to compensate.
# If your hands come out swapped, flip this value.
MIRROR_VIEW = True
# ----------------------------------------------------

# Joint chains: (MCP, PIP, DIP, TIP)
FINGERS = {
    "index":  (5, 6, 7, 8),
    "middle": (9, 10, 11, 12),
    "ring":   (13, 14, 15, 16),
    "pinky":  (17, 18, 19, 20),
}

# Gesture name -> [thumb, index, middle, ring, pinky]
GESTURES = {
    "One":       [0, 1, 0, 0, 0],
    "Two":       [0, 1, 1, 0, 0],
    "Three":     [1, 1, 1, 0, 0], #ASL 3
    "Four":      [0, 1, 1, 1, 1],
    "Five":      [1, 1, 1, 1, 1],
    "Six":       [0, 1, 1, 1, 0], #ASL 6
    "Seven":     [0, 1, 1, 0, 1], #ASL 7
    "Eight":     [0, 1, 0, 1, 1], #ASL 8
    "Nine":      [0, 0, 1, 1, 1], #ASL 9
    "Ten":       [1, 0, 0, 0, 0], #ASL 10
    "Middle":    [0, 0, 1, 0, 0],
    "Ring":      [0, 0, 0, 1, 0],
    "Pinky":     [0, 0, 0, 0, 1],
    "Fist Bump": [0, 0, 0, 0, 0],
    "Guns Up": [1, 1, 0, 0, 0],
    "Bird":      [1, 0, 1, 0, 0],
}

HAND_CONNECTIONS = [
    (0, 1), (1, 2), (2, 3), (3, 4),
    (0, 5), (5, 6), (6, 7), (7, 8),
    (5, 9), (9, 10), (10, 11), (11, 12),
    (9, 13), (13, 14), (14, 15), (15, 16),
    (13, 17), (17, 18), (18, 19), (19, 20),
    (0, 17),
]


# ---------------- Geometry helpers ----------------
def vec(a, b):
    return (b.x - a.x, b.y - a.y, b.z - a.z)


def dist(a, b):
    return math.sqrt(sum(c * c for c in vec(a, b)))


def angle_between(u, v):
    """Angle in degrees between two 3D vectors (0 = same direction)."""
    dot = sum(p * q for p, q in zip(u, v))
    nu = math.sqrt(sum(p * p for p in u))
    nv = math.sqrt(sum(q * q for q in v))
    if nu == 0 or nv == 0:
        return 0.0
    return math.degrees(math.acos(max(-1.0, min(1.0, dot / (nu * nv)))))


def chain_bend(lm, a, b, c, d):
    """Total bend along a 4-point joint chain. ~0 = straight, 150+ = curled."""
    return (angle_between(vec(lm[a], lm[b]), vec(lm[b], lm[c])) +
            angle_between(vec(lm[b], lm[c]), vec(lm[c], lm[d])))


def finger_states(world_lm):
    """Returns [thumb, index, middle, ring, pinky] as 0/1."""
    bends = {name: chain_bend(world_lm, *idx) for name, idx in FINGERS.items()}

    # Thumb: must be fairly straight AND reaching away from the palm.
    # Reach is divided by palm length (wrist -> middle knuckle), so it's
    # scale-free too.
    palm_len = dist(world_lm[0], world_lm[9])
    thumb_bend = chain_bend(world_lm, 1, 2, 3, 4)
    thumb_reach = dist(world_lm[4], world_lm[17]) / palm_len if palm_len else 0

    thumb_up = thumb_bend < THUMB_BEND_THRESHOLD and thumb_reach > THUMB_REACH_THRESHOLD
    return [int(thumb_up)] + [
        int(bends[name] < FINGER_BEND_THRESHOLD) for name in FINGERS
    ]


def classify(states):
    for name, pattern in GESTURES.items():
        if states == pattern:
            return name
    return None
# -------------------------------------------------


def assign_hands(hands):
    for h in hands:
        if MIRROR_VIEW:
            h["hand"] = "Left" if h["label"] == "Right" else "Right"
        else:
            h["hand"] = h["label"]

    if len(hands) == 2 and hands[0]["hand"] == hands[1]["hand"]:
        on_screen_left, on_screen_right = sorted(hands, key=lambda h: h["x"])
        if MIRROR_VIEW:
            on_screen_left["hand"], on_screen_right["hand"] = "Right", "Left"
        else:
            on_screen_left["hand"], on_screen_right["hand"] = "Left", "Right"


def ensure_model():
    if not os.path.exists(MODEL_PATH):
        print("Downloading hand landmark model...")
        urllib.request.urlretrieve(MODEL_URL, MODEL_PATH)
        print("Done.")


def draw_landmarks(frame, landmark_list):
    h, w, _ = frame.shape
    pts = [(int(lm.x * w), int(lm.y * h)) for lm in landmark_list]
    for a, b in HAND_CONNECTIONS:
        cv2.line(frame, pts[a], pts[b], (0, 255, 0), 2)
    for p in pts:
        cv2.circle(frame, p, 4, (0, 0, 255), -1)


def draw_hand_label(frame, landmark_list, text):
    """Small per-hand label just below the wrist."""
    h, w, _ = frame.shape
    x = int(landmark_list[0].x * w)
    y = min(int(landmark_list[0].y * h) + 25, h - 10)
    cv2.putText(frame, text, (max(x - 40, 0), y),
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 0), 2)


def run(on_trigger, stop_event=None):
    """
    Run the camera loop. Calls on_trigger({hand: gesture_name}) when a
    gesture (or a pair of gestures, one per hand) has been held long enough.
    """
    # Detection state. A "signature" is the full set of recognised
    # gestures right now, e.g. (("Left", "Bird"), ("Right", "Six")).
    candidate = None         # signature currently being held
    hold_start = 0.0         # when the candidate signature started
    window_start = None      # when the current attempt started (for timeout)
    busy = threading.Event() # set while an action (speech etc.) is running
    last_triggered = None    # must be released before it can fire again
    release_start = None     # when the triggered signature was released

    def run_action(hands):
        busy.set()
        try:
            on_trigger(hands)
        finally:
            busy.clear()

    camera = cv2.VideoCapture(CAMERA_INDEX, CAMERA_BACKEND)
    if not camera.isOpened():
        print("Error: Could not access the camera.")
        return
    # MJPG must be set before the resolution, or USB cams fall back to ~5 fps
    camera.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
    camera.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    camera.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
    camera.set(cv2.CAP_PROP_FPS, 30)

    ensure_model()
    options = vision.HandLandmarkerOptions(
        base_options=mp_python.BaseOptions(model_asset_path=MODEL_PATH),
        running_mode=vision.RunningMode.VIDEO,
        num_hands=NUM_HANDS,
        min_hand_detection_confidence=0.5,
        min_hand_presence_confidence=0.5,
        min_tracking_confidence=0.5,
    )
    hands_model = vision.HandLandmarker.create_from_options(options)
    start_time = time.monotonic()

    try:
        while not (stop_event and stop_event.is_set()):
            ret, frame = camera.read()
            if not ret:
                print("Error: Failed to capture frame.")
                break

            if MIRROR_VIEW:
                frame = cv2.flip(frame, 1)

            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_frame)
            timestamp_ms = int((time.monotonic() - start_time) * 1000)
            results = hands_model.detect_for_video(mp_image, timestamp_ms)
            now = time.monotonic()

            # ---------- Classify every visible hand on its own ----------
            seen = []
            if results.hand_landmarks:
                for screen_lm, world_lm, handedness in zip(
                        results.hand_landmarks,
                        results.hand_world_landmarks,
                        results.handedness):
                    seen.append({
                        "label": handedness[0].category_name,   # MediaPipe's own Left/Right
                        "x": screen_lm[0].x,                    # wrist position on screen
                        "screen": screen_lm,
                        "gesture": classify(finger_states(world_lm)),
                    })
                assign_hands(seen)

            # ---------- Draw, and collect {hand: gesture} ----------
            found = {}
            for h in seen:
                draw_landmarks(frame, h["screen"])
                draw_hand_label(frame, h["screen"],
                                f'{h["hand"]}: {h["gesture"] or "?"}')
                if h["gesture"]:
                    found[h["hand"]] = h["gesture"]

            # One hashable value the state machine can compare; None = nothing seen
            signature = tuple(sorted(found.items())) or None

            # ---------------- Trigger state machine ----------------
            if busy.is_set():
                # 1. An action is running: ignore all gestures until it finishes
                candidate = window_start = None

            elif last_triggered is not None:
                # 2. Action finished: wait for the hands to drop or change,
                #    so holding the same gesture doesn't fire it again
                if signature == last_triggered:
                    release_start = None
                else:
                    release_start = release_start or now
                    if now - release_start >= RELEASE_SECONDS:
                        last_triggered = release_start = None

            else:
                # 3. Ready: a signature must be held for HOLD_SECONDS to trigger
                if signature:
                    if window_start is None:
                        window_start = now
                    if signature != candidate:
                        candidate, hold_start = signature, now
                    if now - hold_start >= HOLD_SECONDS:
                        last_triggered = signature
                        candidate = window_start = None
                        threading.Thread(target=run_action, args=(dict(signature),),
                                         daemon=True).start()

                if window_start is not None and now - window_start >= TIMEOUT_SECONDS:
                    candidate = window_start = None
            # --------------------------------------------------------

            if not HEADLESS:
                cv2.imshow("Gesture Recognition", frame)
                if cv2.waitKey(1) & 0xFF == ord('q'):
                    break
    except KeyboardInterrupt:
        pass
    finally:
        hands_model.close()
        camera.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    # Run gesture recognition alone: just print what fires.
    run(on_trigger=lambda hands: print(hands))
