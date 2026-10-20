"""
Hand gesture presets - normalized version (Python 3.12 / MediaPipe Tasks API).

Distance/angle robustness comes from two changes:
  1. Geometry uses hand_world_landmarks (real 3D meters, centered on the
     hand), so hand size on screen no longer matters.
  2. Each finger is classified by how much it BENDS at its joints (angles),
     not by tip-to-wrist distance. Angles don't change with distance or
     rotation.

Every gesture is then just a pattern of which fingers are extended:
    [thumb, index, middle, ring, pinky]

Run:
    py -3.12 recog_normalized.py
Tune the thresholds below using the "Bends" / "Thumb reach" printout.
"""

import cv2
import mediapipe as mp
import time
import math
import os
import platform
import threading
import urllib.request

from tts import speak

IS_WINDOWS = platform.system() == "Windows"
CAMERA_INDEX = 1 if IS_WINDOWS else 0      # USB cam: usually 1 on a laptop, 0 on Jetson
CAMERA_BACKEND = cv2.CAP_DSHOW if IS_WINDOWS else cv2.CAP_V4L2
HEADLESS = False                            # True when running on Jetson over SSH

from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision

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
# -------------------------------------------------


# ---------------- Actions ----------------
# What each gesture does when it triggers. Each runs in a background
# thread so speech/tasks never freeze the camera.
def preset_1():
    speak("Moving Platform 1 Up.")

def preset_2():
    speak("Moving Platform 2 Up.")

def preset_3():
    speak("Moving Platform 3 Up.")

def preset_4():
    speak("Preset four activated.")

def preset_5():
    speak("Preset five activated")

def preset_6():
    speak("Preset six activated.")

def preset_7():
    speak("Preset seven activated.")

def preset_8():
    speak("Preset eight activated.")

def preset_9():
    speak("Preset nine activated.")

def preset_10():
    speak("Preset ten activated.")

def wreck_em():
    speak("Wreck 'em Tech!")

def fist():
    speak("Fist Bump")


ACTIONS = {
    "One": preset_1,
    "Two": preset_2,
    "Three": preset_3,
    "Four": preset_4,
    "Five": preset_5,
    "Wreck 'Em": wreck_em,
    "Six": preset_6,
    "Seven": preset_7,
    "Eight": preset_8,
    "Nine": preset_9,
    "Ten": preset_10,
    "Fist Bump": fist,
}
# -----------------------------------------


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


def main():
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
            action = ACTIONS.get(name)
            if action:
                action()
        finally:
            busy.clear()

    camera = cv2.VideoCapture(0) #CAMERA_INDEX, CAMERA_BACKEND FOR WEBCAM, 0 for laptop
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
        num_hands=1,
        min_hand_detection_confidence=0.5,
        min_hand_presence_confidence=0.5,
        min_tracking_confidence=0.5,
    )
    hands = vision.HandLandmarker.create_from_options(options)
    start_time = time.monotonic()

    prev_time = time.time()
    print("Press 'q' to quit.")

    while True:
        ret, frame = camera.read()
        if not ret:
            print("Error: Failed to capture frame.")
            break

        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_frame)
        timestamp_ms = int((time.monotonic() - start_time) * 1000)
        results = hands.detect_for_video(mp_image, timestamp_ms)
        now = time.monotonic()

        gesture = None
        if results.hand_landmarks:
            for screen_lm, world_lm in zip(results.hand_landmarks,
                                           results.hand_world_landmarks):
                draw_landmarks(frame, screen_lm)          # draw with 2D
                states, dbg = finger_states(world_lm)     # measure with 3D

                if DEBUG_PRINT:
                    print(f"States {states} | Bends  T:{dbg['thumb_bend']:.0f} "
                          f"I:{dbg['index']:.0f} M:{dbg['middle']:.0f} "
                          f"R:{dbg['ring']:.0f} P:{dbg['pinky']:.0f} "
                          f"| Thumb reach {dbg['thumb_reach']:.2f}")

                gesture = classify(states)
                if gesture:
                    color = (0, 0, 225) if gesture == "Wreck 'Em" else (255, 0, 0)
                    cv2.putText(frame, gesture, (10, 200),
                                cv2.FONT_HERSHEY_SIMPLEX, 1, color, 2)

        # ---------------- Trigger state machine ----------------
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

        curr_time = time.time()
        fps = 1.0 / (curr_time - prev_time) if curr_time > prev_time else 0
        prev_time = curr_time
        cv2.putText(frame, f"FPS: {fps:.2f}", (10, 30),
                    cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)

        if not HEADLESS:
            cv2.imshow("Gesture Recognition", frame)
            if cv2.waitKey(1) & 0xFF == ord('q'):
                break

    hands.close()
    camera.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()