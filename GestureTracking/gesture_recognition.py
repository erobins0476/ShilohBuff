"""
Gesture recognition (Python 3.12 / MediaPipe Tasks API).
 
This module only SEES gestures. It does not know what a gesture should do.
When a gesture is held long enough, it calls the `on_trigger(name)` function
it was given (see main.py), in a background thread so the camera never freezes.
 
Distance/angle robustness comes from two changes:
  1. Geometry uses hand_world_landmarks (real 3D meters, centered on the
     hand), so hand size on screen no longer matters.
  2. Each finger is classified by how much it BENDS at its joints (angles),
     not by tip-to-wrist distance. Angles don't change with distance or
     rotation.
 
Every gesture is just a pattern of which fingers are extended:
    [thumb, index, middle, ring, pinky]
 
TWO HANDS:
  - One hand in view  -> single-hand GESTURES work exactly as before.
  - Two hands in view -> each hand is classified on its own, then the pair
    (left_name, right_name) is looked up in TWO_HAND_GESTURES.
    If the pair isn't listed, nothing fires (prevents accidental triggers).
  The trigger state machine is unchanged: a two-hand gesture is just another
  name passed to on_trigger().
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
CAMERA_INDEX = 0      # USB cam: usually 1 on a laptop, 0s on Jetson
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
DEBUG_PRINT = True           # print bends each frame for tuning
 
# Timing is in seconds, so it behaves the same at 5 fps or 30 fps
HOLD_SECONDS = 1.0           # how long a gesture must be held to trigger
TIMEOUT_SECONDS = 3.0        # give up if nothing triggers within this window
RELEASE_SECONDS = 0.3        # gesture must be gone this long before re-arming
 
# Two-hand settings
NUM_HANDS = 2
MIRRORED_VIEW = False        # set True if you cv2.flip(frame, 1) before detection
# ----------------------------------------------------
 
# Joint chains: (MCP, PIP, DIP, TIP)
FINGERS = {
    "index":  (5, 6, 7, 8),
    "middle": (9, 10, 11, 12),
    "ring":   (13, 14, 15, 16),
    "pinky":  (17, 18, 19, 20),
}
 
# Gesture name -> [thumb, index, middle, ring, pinky]
# These names are the "contract" with voice_actions.py: keep them in sync.
GESTURES = {
    "Ten":       [1, 0, 0, 0, 0], #ASL 10
    "Nine":      [0, 0, 1, 1, 1], #ASL 9
    "Eight":     [0, 1, 0, 1, 1], #ASL 8
    "Seven":     [0, 1, 1, 0, 1], #ASL 7
    "Six":       [0, 1, 1, 1, 0], #ASL 6
    "Five":      [1, 1, 1, 1, 1],
    "Four":      [0, 1, 1, 1, 1],
    "Three":     [1, 1, 1, 0, 0], #ASL 3
    "Two":       [0, 1, 1, 0, 0],
    "One":       [0, 1, 0, 0, 0],
    "Wreck 'Em": [1, 1, 0, 0, 0],
    "Fist Bump": [0, 0, 0, 0 ,0],
    "Middle":    [0, 0, 1, 0, 0],
    "Ring":      [0, 0, 0, 1, 0],
    "Pinky":     [0, 0, 0, 0, 1],
    'Bird':      [1, 0, 1, 0, 0]
 
}
 
# Every combination of single-hand gestures (15 x 15 = 225 pairs).
# (person's LEFT hand gesture, person's RIGHT hand gesture) -> combined name
# These names are ALSO part of the contract with voice_actions.py.
TWO_HAND_GESTURES = { 
    (left, right): f"{left} + {right}"
    for left in GESTURES
    for right in GESTURES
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
    """Returns ([thumb, index, middle, ring, pinky] as 0/1, debug info)."""
    bends = {name: chain_bend(world_lm, *idx) for name, idx in FINGERS.items()}
 
    # Thumb: must be fairly straight AND reaching away from the palm.
    # Reach is divided by palm length (wrist -> middle knuckle), so it's
    # scale-free too.
    palm_len = dist(world_lm[0], world_lm[9])
    thumb_bend = chain_bend(world_lm, 1, 2, 3, 4)
    thumb_reach = dist(world_lm[4], world_lm[17]) / palm_len if palm_len else 0
 
    thumb_up = thumb_bend < THUMB_BEND_THRESHOLD and thumb_reach > THUMB_REACH_THRESHOLD
    states = [int(thumb_up)] + [
        int(bends[name] < FINGER_BEND_THRESHOLD) for name in FINGERS
    ]
    debug = {"thumb_bend": thumb_bend, "thumb_reach": thumb_reach, **bends}
    return states, debug
 
 
def classify(states):
    for name, pattern in GESTURES.items():
        if states == pattern:
            return name
    return None
 
 
def order_hands(hand_a, hand_b):
    """
    Given two (wrist_x, gesture_name) tuples, return (left_name, right_name)
    from the PERSON's point of view.
 
    Uses screen position instead of MediaPipe's handedness label, because
    handedness is often wrong when hands are close or the image isn't mirrored.
    Unmirrored camera: the person's right hand appears on the LEFT of the image.
    """
    on_screen_left, on_screen_right = sorted([hand_a, hand_b], key=lambda h: h[0])
    if MIRRORED_VIEW:
        return on_screen_left[1], on_screen_right[1]
    return on_screen_right[1], on_screen_left[1]
 
 
def classify_two(left_name, right_name):
    if left_name is None or right_name is None:
        return None
    return TWO_HAND_GESTURES.get((left_name, right_name))
# -------------------------------------------------
 
 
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
 
 
def run(on_trigger):
    """Run the camera loop. Calls on_trigger(gesture_name) when a gesture fires."""
    # Detection state
    candidate = None         # gesture currently being held
    hold_start = 0.0         # when the candidate gesture started
    window_start = None      # when the current attempt started (for timeout)
    busy = threading.Event() # set while an action (speech etc.) is running
    last_triggered = None    # must be released before it can fire again
    release_start = None     # when the triggered gesture was released
 
    def run_action(name):
        busy.set()
        try:
            on_trigger(name)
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
    hands = vision.HandLandmarker.create_from_options(options)
    start_time = time.monotonic()
 
    prev_time = time.time()
    print("Press 'q' to quit.")
 
    try:
        while not (stop_event and stop_event.is_set()):
            ret, frame = camera.read()
            if not ret:
                print("Error: Failed to capture frame.")
                break
 
            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_frame)
            timestamp_ms = int((time.monotonic() - start_time) * 1000)
            results = hands.detect_for_video(mp_image, timestamp_ms)
            now = time.monotonic()
 
            # ---------- Classify every visible hand on its own ----------
            seen = []  # list of (wrist_x, gesture_name)
            if results.hand_landmarks:
                for i, (screen_lm, world_lm) in enumerate(
                        zip(results.hand_landmarks, results.hand_world_landmarks)):
                    draw_landmarks(frame, screen_lm)          # draw with 2D
                    states, dbg = finger_states(world_lm)     # measure with 3D
                    name = classify(states)
                    seen.append((screen_lm[0].x, name))
                    draw_hand_label(frame, screen_lm, name or "?")
 
                    if DEBUG_PRINT:
                        print(f"Hand {i} States {states} | Bends  T:{dbg['thumb_bend']:.0f} "
                              f"I:{dbg['index']:.0f} M:{dbg['middle']:.0f} "
                              f"R:{dbg['ring']:.0f} P:{dbg['pinky']:.0f} "
                              f"| Thumb reach {dbg['thumb_reach']:.2f}")
 
            # ---------- Combine into ONE gesture name for the state machine ----------
            gesture = None
            if len(seen) == 1:
                gesture = seen[0][1]                       # single-hand, as before
            elif len(seen) == 2:
                left_name, right_name = order_hands(seen[0], seen[1])
                gesture = classify_two(left_name, right_name)
                if DEBUG_PRINT:
                    print(f"Pair  L:{left_name}  R:{right_name}  -> {gesture}")
 
            if gesture:
                color = (0, 0, 225) if "Wreck 'Em" in gesture else (255, 0, 0)
                cv2.putText(frame, gesture, (10, 200),
                            cv2.FONT_HERSHEY_SIMPLEX, 1, color, 2)
 
            # ---------------- Trigger state machine (unchanged) ----------------
            if busy.is_set():
                # 1. An action is running: ignore all gestures until it finishes
                status, status_color = "Running action...", (0, 165, 255)
                candidate = window_start = None
 
            elif last_triggered is not None:
                # 2. Action finished: wait for the hand to drop or change,
                #    so holding the same gesture doesn't fire it again
                status, status_color = "Lower hand or change gesture", (0, 165, 255)
                if gesture == last_triggered:
                    release_start = None
                else:
                    release_start = release_start or now
                    if now - release_start >= RELEASE_SECONDS:
                        last_triggered = release_start = None
                        print("Ready for next gesture")
 
            else:
                # 3. Ready: a gesture must be held for HOLD_SECONDS to trigger
                status, status_color = "Ready", (0, 255, 0)
                if gesture:
                    if window_start is None:
                        window_start = now
                    if gesture != candidate:
                        candidate, hold_start = gesture, now
                    held = now - hold_start
                    status = f"Holding {gesture}: {held:.1f}/{HOLD_SECONDS:.1f}s"
                    if held >= HOLD_SECONDS:
                        print(f"Triggered: {gesture}")
                        last_triggered = gesture
                        candidate = window_start = None
                        threading.Thread(target=run_action, args=(gesture,),
                                         daemon=True).start()
 
                if window_start is not None and now - window_start >= TIMEOUT_SECONDS:
                    print("Command not recognized in time...trying again")
                    candidate = window_start = None
            # --------------------------------------------------------
 
            cv2.putText(frame, status, (10, 70),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.8, status_color, 2)
            cv2.putText(frame, f"Hands: {len(seen)}", (10, 110),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 0), 2)
 
            curr_time = time.time()
            fps = 1.0 / (curr_time - prev_time) if curr_time > prev_time else 0
            prev_time = curr_time
            cv2.putText(frame, f"FPS: {fps:.2f}", (10, 30),
                        cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)
 
            if not HEADLESS:
                cv2.imshow("Gesture Recognition", frame)
                if cv2.waitKey(1) & 0xFF == ord('q'):
                    break
    except KeyboardInterrupt:
        print("Stopped with Ctrl+C")
    finally:
        hands.close()
        camera.release()
        cv2.destroyAllWindows()
 
 
if __name__ == "__main__":
    # Run gesture recognition alone (no voice): just print what fires.
    run(on_trigger=lambda name: print(f"[no voice] {name}"))
 
