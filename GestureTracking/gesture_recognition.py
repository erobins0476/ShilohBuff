"""
Gesture recognition v3 (Python 3.12 / MediaPipe Tasks API).

This module only SEES gestures. It does not know what a gesture should do.

HOW YOUR CODE CONNECTS
----------------------
    run(on_trigger, stop_event=None, on_motion=None)

  on_trigger(info)   a gesture was HELD         (info entries have "event": "hold")
  on_motion(info)    a gesture was MOVED        (info entries have "event": "move")

  `info` is ONE flat dictionary, keyed by hand:

      {"Right": {...}}                one hand
      {"Left": {...}, "Right": {...}} two separate one-handed gestures
      {"Both": {...}}                 a two-handed gesture (Heart, Pray, ...)

  "Both" is never mixed with "Left"/"Right". A one-handed gesture is keyed by which hand made
  it, a two-handed gesture by "Both", so your loop is always `for hand, e in info.items()`.

  Every entry has the same keys (anything that does not apply is None):

      "gesture"         "Palm Up", "Heart", ...
      "event"           "hold" | "move"
      "direction"       where the hand POINTS: "Up"|"Down"|"Left"|"Right"|"Toward"|"Away"
                        ("None" for Both)
      "angle"           degrees, 0 = up, +90 = right, +-180 = down, -90 = left      (None for Both)
      "tilt"            degrees toward (+) / away (-) from the camera              (None for Both)
      "palm"            where the PALM faces, same six words                        ("None" for Both)
      "palm_elevation"  degrees above horizontal, +90 = palm up                     (None for Both)
      "movement"        "Up"|"Down"|"Left"|"Right"|"Toward"|"Away", or "None" when not moving
                        ("move" events: the direction that triggered it)
      "speed"           hand-lengths per second
      "velocity"        (right, up, toward) hand-lengths per second
      "position"        (x, y) 0..1 in the frame (middle of the two hands for Both)
      "size"            hand size in pixels (bigger = closer)
      "source"          "rules" or "classifier": which one decided the gesture
      single hands also have: "fingers", "bends", "spread", "contacts",
                        "palm_normal", "point_vector"
      Both also has:    "info" (e.g. {"fist_hand": "Left"} for Fist In Hand)

  The label words match your dropdown text exactly: "None", "Up", "Down", "Left", "Right",
  "Toward", "Away". Numbers that do not apply (angle, tilt, ...) are Python None.

  Left / right / up / down are ALWAYS from the PERSON's point of view (set MIRROR_VIEW
  the same way you did before). "toward" / "away" are relative to the camera.

LEARNED CLASSIFIER (optional, recommended)
------------------------------------------
  With gesture_classifier.py next to this file, press keys in the preview window to RECORD
  examples of each gesture on your own desk (see class Recorder). The classifier then decides
  when it is confident and the rules decide otherwise (CLASSIFIER_MODE). Record a label called
  "None" for poses that should NOT count. Delete gesture_samples.json to start over.

HOW THE RULES WORK
------------------
  * Finger bends are joint ANGLES in real 3D (hand_world_landmarks), so hand size, distance and
    rotation do not matter. Everything has hysteresis and light smoothing so values near a
    threshold cannot flicker.
  * Palm facing: cross product of wrist->index-knuckle and wrist->pinky-knuckle, corrected for
    which hand it is. Pointing: direction of the extended fingers (thumb for thumbs up/down).
  * Movement is measured in hand-lengths per second, so it is distance independent.
  * Two-handed gestures use fingertip / palm geometry in the image, scaled by hand size.
"""

import cv2
import mediapipe as mp
import time
import math
import os
import platform
import threading
import urllib.request
from collections import deque, Counter

try:                                   # optional learned classifier (needs numpy)
    from gesture_classifier import GestureClassifier
except ImportError:
    GestureClassifier = None

from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision

_t = time.perf_counter()
def lap(label):
    global _t
    now = time.perf_counter()
    print(f"[startup] {label}: {now - _t:.2f}s")
    _t = now

IS_WINDOWS = platform.system() == "Windows"
CAMERA_INDEX = 0
CAMERA_BACKEND = cv2.CAP_DSHOW if IS_WINDOWS else cv2.CAP_V4L2
SHOW_PREVIEW = IS_WINDOWS

MODEL_PATH = "hand_landmarker.task"
MODEL_URL = (
    "https://storage.googleapis.com/mediapipe-models/hand_landmarker/"
    "hand_landmarker/float16/latest/hand_landmarker.task"
)

# ---------------- Tunable thresholds ----------------
# --- fingers ---
FINGER_BEND_THRESHOLD = 60   # degrees; finger total bend below this = extended
THUMB_BEND_THRESHOLD = 50    # degrees; thumb total bend below this = straight
THUMB_REACH_THRESHOLD = 0.5  # thumb tip-to-pinky-knuckle / palm length
HYSTERESIS_DEG = 8           # a finger must cross threshold +- this to change state
REACH_HYSTERESIS = 0.08

# --- finger spread (angles between neighbouring extended fingers) ---
APART_ON_DEG = 15            # mean gap above this = "apart"
APART_OFF_DEG = 10           # mean gap below this = "together"
VULCAN_SPLIT_DEG = 20        # middle|ring gap at least this...
VULCAN_TOGETHER_DEG = 12     # ...while the other two gaps stay below this

# --- contacts (distance / palm length) ---
CONTACT_RATIO = 0.35         # thumb tip this close to a fingertip = touching
PINCH_RATIO = 0.25           # thumb-index tip distance / palm length to START a pinch (3D)...
PINCH_ON_2D = 0.30           # ...and the same distance measured in the picture (both must agree)
PINCH_OFF_RATIO = 0.40       # a pinch only ENDS above this (3D) ...
PINCH_OFF_2D = 0.50          # ...or this (picture). The gap between on and off stops flicker.
PINCH_MAX_INDEX_BEND = 100   # a fist has a fully curled index; a pinch does not
TEN_MIN_GAP = 0.55           # thumb-only hand (Ten): thumb tip must be at least this far from the
                             # index tip, otherwise it is "in between" and reports nothing

# --- orientation ---
DEPTH_TILT_DEG = 55          # tilted this far toward/away from the camera = "toward"/"away";
                             # otherwise up/right/down/left by angle (+-45 degree sectors)
PALM_FLIP = False            # if palm up/down or toward/away come out inverted, set True
PALM_VERTICAL_ON = 55        # palm must tilt this far above/below horizontal to be Palm Up/Down
PALM_VERTICAL_OFF = 40       # ...and stays Palm Up/Down until it drops below this
SMOOTH_ALPHA = 0.5           # 1 = no smoothing; lower = steadier but laggier measurements

# --- smoothing (frames, majority vote) ---
GESTURE_VOTES = 3
PALM_VOTES = 5
DIRECTION_VOTES = 5
PAIR_VOTES = 5

# --- motion ---
MOTION_WINDOW = 0.40         # seconds of history used to measure speed
MOVE_SPEED = 2.0             # hand-lengths per second to count as moving up/down/left/right
MOVE_DEPTH_SPEED = 1.5       # change of log(hand size) per second to count as toward/away
MOTION_GESTURE_STABLE = 0.25 # a gesture must be steady this long before its motion counts
MOTION_REARM_SECONDS = 0.30  # hand must be still this long before another motion event
MOTION_REQUIRES_GESTURE = True   # only report motion of a hand making a recognised gesture
TRACK_TIMEOUT = 0.5          # forget a hand's history after it is gone this long
HISTORY_SECONDS = 1.0

# --- two-handed (distances are divided by hand size) ---
PAIR_MIN_FRAMES = 2          # a two-handed gesture must be seen in this many of the last PAIR_VOTES frames
PAIR_BRIDGE_SECONDS = 0.35   # keep a pair alive this long if one hand is momentarily lost (overlap)
FIST_IN_HAND_DIST = 0.70     # fist knuckles to the other palm centre
FIST_MAX_EXTENDED = 1        # a "fist" may have up to this many fingers detected as extended
TIMEOUT_TIP_DIST = 0.60      # fingertip of the vertical hand to the flat hand's palm
TIMEOUT_MIN_ANGLE = 60       # the two hands must be roughly perpendicular
TIMEOUT_MAX_ANGLE = 120
HEART_THUMB_DIST = 0.70      # thumb tips touching
HEART_INDEX_DIST = 0.80      # index tips touching
HEART_MIN_HEIGHT = 0.50      # index contact must sit this far above thumb contact
HEART_UPRIGHT_ONLY = True
TIPS_TOUCH_DIST = 0.55       # a fingertip this close to any fingertip of the other hand = touching
TIPS_MIN_TOUCHING = 3        # ...and at least this many on each hand, for Pray / Fingertips Touching
STEEPLE_MIN_EXTENDED = 3     # Fingertips Touching needs this many EXTENDED fingers on each hand
                             # (this is what separates it from Heart, whose fingers are curled)
PRAY_PALM_DIST = 1.20        # palm centres closer than this = palms pressed together
PRAY_MAX_AXIS_ANGLE = 50     # hands must point the same way
W_INNER_TIP_DIST = 1.20      # inner fingertips of the two V signs
W_MIN_GAP_DEG = 8            # index/middle must be at least this far apart in each V
W_MAX_LEAN_DEG = 50          # each V may lean this far from straight up

# --- trigger timing (seconds, same behaviour at 5 fps or 30 fps) ---
HOLD_SECONDS = 0.5           # how long a gesture must be held to trigger
RELEASE_SECONDS = 0.3        # gesture must be gone this long before re-arming
TRIGGER_ON_DIRECTION_CHANGE = True  # turning the same shape to point elsewhere = a new gesture

# --- learned classifier + recorder (see gesture_classifier.py) ---
CLASSIFIER_FILE = "gesture_samples.json"
CLASSIFIER_MODE = "assist"   # "off"    : rules only
                             # "assist" : the classifier wins when it is confident, rules otherwise
                             # "only"   : the classifier alone decides (unsure = no gesture)
RECORD_INTERVAL = 0.05       # seconds between recorded samples
RECORD_MAX = 400             # stop recording a label after this many samples
ORIENT_SCALE = 0.5           # how much palm/finger orientation counts next to hand SHAPE in features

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
FINGER_NAMES = ("thumb", "index", "middle", "ring", "pinky")
TIPS = (4, 8, 12, 16, 20)

# Gesture name -> [thumb, index, middle, ring, pinky]
# "Five" is split into "Five Apart" / "Five Together" after matching.
GESTURES = {
    "One":       [0, 1, 0, 0, 0],
    "Two":       [0, 1, 1, 0, 0],
    "Three":     [1, 1, 1, 0, 0], #ASL 3
    "Four":      [0, 1, 1, 1, 1],
    "Five":      [1, 1, 1, 1, 1],
    "Six":       [0, 1, 1, 1, 0], #ASL 6 (also ASL W)
    "Seven":     [0, 1, 1, 0, 1], #ASL 7
    "Eight":     [0, 1, 0, 1, 1], #ASL 8
    "Nine":      [0, 0, 1, 1, 1], #ASL 9 (this is also the OK sign)
    "Ten":       [1, 0, 0, 0, 0], #ASL 10 (thumbs up/down: check the entry's "direction")
    "Middle":    [0, 0, 1, 0, 0],
    "Ring":      [0, 0, 0, 1, 0],
    "Pinky":     [0, 0, 0, 0, 1],
    "Fist Bump": [0, 0, 0, 0, 0],
    "Guns Up":   [1, 1, 0, 0, 0],
    "Bird":      [1, 0, 1, 0, 0],
    # new
    "Phone":     [1, 0, 0, 0, 1],
    "Rock On":   [0, 1, 0, 0, 1],
    "Love You":  [1, 1, 0, 0, 1],
}

PAIR_LABELS = ["Heart", "Pray", "Fingertips Touching", "W", "Fist In Hand", "Timeout"]
ORIENTATION_GESTURES = ("Palm Up", "Palm Down")   # decided by palm direction; shape alone can't tell
RECORD_LABELS = ([n for n in GESTURES if n != "Five"]
                 + ["Five Apart", "Five Together", "Palm Up", "Palm Down", "Vulcan", "Pinch"]
                 + PAIR_LABELS + ["None"])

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


def d2(a, b):
    """2D distance between two (x, y) points."""
    return math.hypot(a[0] - b[0], a[1] - b[1])


def dot(a, b):
    return sum(p * q for p, q in zip(a, b))


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1],
            a[2] * b[0] - a[0] * b[2],
            a[0] * b[1] - a[1] * b[0])


def unit(v):
    n = math.sqrt(sum(c * c for c in v))
    return tuple(c / n for c in v) if n else (0.0, 0.0, 0.0)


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


def to_view(v):
    """
    Landmark-space vector -> the person's frame: (right, up, toward-camera).
    Landmark space is x = image right, y = image down, z = away from camera.
    In a mirrored frame image-right IS the person's right; in a raw frame it is their left.
    """
    x, y, z = v
    return (x if MIRROR_VIEW else -x, -y, -z)


def face_label(v):
    """
    Label a (right, up, toward) unit vector:
      tilted >= DEPTH_TILT_DEG toward/away from the camera -> "toward" / "away"
      otherwise by its angle in the picture (0 = up, +90 = right):
        up -45..+45 | right +45..+135 | down beyond +-135 | left -135..-45
    """
    r, u, t = v
    if abs(t) >= math.sin(math.radians(DEPTH_TILT_DEG)):
        return "toward" if t > 0 else "away"
    a = math.degrees(math.atan2(r, u))
    if abs(a) <= 45:
        return "up"
    if abs(a) >= 135:
        return "down"
    return "right" if a > 0 else "left"


def range_text(label):
    """Human-readable description of the range a label covers (for the debug screen)."""
    return {
        "up": "-45..+45", "right": "+45..+135", "left": "-135..-45", "down": "beyond +-135",
        "toward": f"tilt >= +{DEPTH_TILT_DEG}", "away": f"tilt <= -{DEPTH_TILT_DEG}",
    }.get(label, "")


def hysteresis(prev, value, on_below, off_above):
    """Schmitt trigger. 1 if value < on_below, 0 if value > off_above, else keep prev."""
    if value < on_below:
        return 1
    if value > off_above:
        return 0
    if prev is None:
        return int(value < (on_below + off_above) / 2)
    return prev


_UNSET = object()


class Vote:
    """Remembers the last n values and reports the majority (keeps the old value on a tie)."""
    def __init__(self, n):
        self.buf = deque(maxlen=n)
        self.value = _UNSET

    def update(self, x):
        self.buf.append(x)
        best, count = Counter(self.buf).most_common(1)[0]
        if self.value is _UNSET or count * 2 > len(self.buf):
            self.value = best
        return self.value


class HandTrack:
    """Everything remembered about one hand between frames."""
    def __init__(self):
        self.fingers = [None] * 5
        self.thumb_parts = [None, None]
        self.apart = None
        self.palm_vote = Vote(PALM_VOTES)
        self.dir_vote = Vote(DIRECTION_VOTES)
        self.gesture_vote = Vote(GESTURE_VOTES)
        self.history = deque()       # (time, x_px, y_px, size_px)
        self.last_seen = 0.0
        self.smoothed = {}
        self.palm_vertical = None    # None / "up" / "down" (with hysteresis)
        self.gesture = None
        self.gesture_since = 0.0
        self.pinch = False

    def update_pinch(self, ratio_3d, ratio_2d):
        """Thumb-index contact with hysteresis, confirmed by both the 3D and the picture distance."""
        if self.pinch:
            if ratio_3d > PINCH_OFF_RATIO or ratio_2d > PINCH_OFF_2D:
                self.pinch = False
        elif ratio_3d < PINCH_RATIO and ratio_2d < PINCH_ON_2D:
            self.pinch = True
        return self.pinch

    def smooth(self, key, value):
        """Exponential smoothing of a number or a tuple of numbers."""
        prev = self.smoothed.get(key)
        if prev is None:
            new = value
        elif isinstance(value, tuple):
            new = tuple(SMOOTH_ALPHA * v + (1 - SMOOTH_ALPHA) * p for v, p in zip(value, prev))
        else:
            new = SMOOTH_ALPHA * value + (1 - SMOOTH_ALPHA) * prev
        self.smoothed[key] = new
        return new

    def update_palm_vertical(self, elevation):
        if elevation >= (PALM_VERTICAL_OFF if self.palm_vertical == "up" else PALM_VERTICAL_ON):
            self.palm_vertical = "up"
        elif elevation <= -(PALM_VERTICAL_OFF if self.palm_vertical == "down" else PALM_VERTICAL_ON):
            self.palm_vertical = "down"
        else:
            self.palm_vertical = None
        return self.palm_vertical

    def update_apart(self, gaps):
        vals = [g for g in gaps if g is not None]
        if not vals:
            self.apart = False
            return False
        mean = sum(vals) / len(vals)
        prev = None if self.apart is None else int(self.apart)
        self.apart = bool(hysteresis(prev, -mean, -APART_ON_DEG, -APART_OFF_DEG))
        return self.apart

    def push(self, now, x, y, size):
        self.history.append((now, x, y, size))
        while self.history and now - self.history[0][0] > HISTORY_SECONDS:
            self.history.popleft()

    def velocity(self, now):
        """(right, up, toward) velocity in hand-lengths/second (toward = log-size growth/s)."""
        pts = [p for p in self.history if now - p[0] <= MOTION_WINDOW]
        if len(pts) < 2 or pts[-1][0] - pts[0][0] < 0.15:
            return 0.0, 0.0, 0.0
        k = max(1, len(pts) // 3)
        head, tail = pts[:k], pts[-k:]

        def avg(group, i):
            return sum(p[i] for p in group) / len(group)

        dt = avg(tail, 0) - avg(head, 0)
        s0, s1 = avg(head, 3), avg(tail, 3)
        size = (s0 + s1) / 2
        if dt <= 0 or size <= 0:
            return 0.0, 0.0, 0.0
        vx = (avg(tail, 1) - avg(head, 1)) / dt / size
        vy = (avg(tail, 2) - avg(head, 2)) / dt / size
        vz = math.log(s1 / s0) / dt if s0 > 0 and s1 > 0 else 0.0
        return (vx if MIRROR_VIEW else -vx), -vy, vz


def motion_label(vr, vu, vz):
    sr = abs(vr) / MOVE_SPEED
    su = abs(vu) / MOVE_SPEED
    sz = abs(vz) / MOVE_DEPTH_SPEED
    best = max(sr, su, sz)
    if best < 1.0:
        return "still"
    if best == su:
        return "up" if vu > 0 else "down"
    if best == sr:
        return "right" if vr > 0 else "left"
    return "toward" if vz > 0 else "away"


def motion_dict(vr, vu, vz):
    return {"direction": motion_label(vr, vu, vz),
            "speed": round(math.hypot(vr, vu), 2),
            "vx": round(vr, 2), "vy": round(vu, 2), "vz": round(vz, 2)}


# ---------------- Per-hand measurements ----------------
def measure_fingers(world_lm, track=None):
    """Numbers: finger bends (deg), thumb bend, thumb reach, palm length (m). Smoothed if a track is given."""
    sm = (lambda k, v: track.smooth(k, v)) if track else (lambda k, v: v)
    bends = {name: sm("bend_" + name, chain_bend(world_lm, *idx)) for name, idx in FINGERS.items()}
    palm_len = dist(world_lm[0], world_lm[9])
    thumb_bend = sm("bend_thumb", chain_bend(world_lm, 1, 2, 3, 4))
    reach = sm("reach", dist(world_lm[4], world_lm[17]) / palm_len if palm_len else 0.0)
    return bends, thumb_bend, reach, palm_len


def finger_states(world_lm, track=None):
    """Returns [thumb, index, middle, ring, pinky] as 0/1 (with hysteresis if a track is given)."""
    bends, thumb_bend, reach, _ = measure_fingers(world_lm, track)
    prev = track.fingers if track else [None] * 5
    prev_thumb = track.thumb_parts if track else [None, None]

    straight = hysteresis(prev_thumb[0], thumb_bend,
                          THUMB_BEND_THRESHOLD - HYSTERESIS_DEG,
                          THUMB_BEND_THRESHOLD + HYSTERESIS_DEG)
    # reach is "bigger is better", so it is negated to reuse the same helper
    reaching = hysteresis(prev_thumb[1], -reach,
                          -(THUMB_REACH_THRESHOLD + REACH_HYSTERESIS),
                          -(THUMB_REACH_THRESHOLD - REACH_HYSTERESIS))
    states = [int(bool(straight and reaching))]
    for k, name in enumerate(FINGERS):
        states.append(hysteresis(prev[1 + k], bends[name],
                                 FINGER_BEND_THRESHOLD - HYSTERESIS_DEG,
                                 FINGER_BEND_THRESHOLD + HYSTERESIS_DEG))
    if track:
        track.fingers = states[:]
        track.thumb_parts = [straight, reaching]
    return states


def finger_gaps(world_lm, states, track=None):
    """Angle (deg) between neighbouring EXTENDED fingers: [index-middle, middle-ring, ring-pinky]."""
    dirs = [vec(world_lm[i[0]], world_lm[i[3]]) for i in FINGERS.values()]
    gaps = []
    for k in range(3):
        if states[1 + k] and states[2 + k]:
            g = angle_between(dirs[k], dirs[k + 1])
            gaps.append(track.smooth(f"gap{k}", g) if track else g)
        else:
            if track:
                track.smoothed.pop(f"gap{k}", None)
            gaps.append(None)
    return gaps


def palm_normal(world_lm, hand):
    """
    Unit vector pointing OUT of the palm, as (right, up, toward-camera).
    `hand` is the PERSON's hand ("Left"/"Right"); the sign of the cross product depends on it
    (and on whether the frame is mirrored), because a left and right hand are mirror images.
    """
    a = vec(world_lm[0], world_lm[5])
    b = vec(world_lm[0], world_lm[17])
    n = cross(a, b)
    k = -1.0 if hand == "Right" else 1.0
    if MIRROR_VIEW:
        k = -k
    if PALM_FLIP:
        k = -k
    return unit(to_view(tuple(-k * c for c in n)))


def pointing_vector(world_lm, states):
    """Where the hand is pointing, in landmark space."""
    ext = [n for n, s in zip(FINGERS, states[1:]) if s]
    if ext:
        vs = [unit(vec(world_lm[FINGERS[n][0]], world_lm[FINGERS[n][3]])) for n in ext]
        return tuple(sum(c) / len(vs) for c in zip(*vs))
    if states[0]:
        return vec(world_lm[2], world_lm[4])        # thumbs up / down
    return vec(world_lm[0], world_lm[9])            # fist: the hand's own axis


def hand_size_px(lm, w, h):
    """Apparent hand size in pixels, using pixel-scaled 3D so rotating the hand does not change it."""
    def p(i):
        return (lm[i].x * w, lm[i].y * h, lm[i].z * w)

    def d3(i, j):
        a, b = p(i), p(j)
        return math.sqrt(sum((q - r) ** 2 for q, r in zip(a, b)))
    return (d3(0, 9) + 1.3 * d3(5, 17)) / 2


def vulcan(gaps):
    if any(g is None for g in gaps):
        return False
    g_im, g_mr, g_rp = gaps
    return (g_mr >= VULCAN_SPLIT_DEG and g_im <= VULCAN_TOGETHER_DEG
            and g_rp <= VULCAN_TOGETHER_DEG)


def classify(states):
    """Finger pattern -> gesture name (pattern table only)."""
    for name, pattern in GESTURES.items():
        if states == pattern:
            return name
    return None


def classify_hand(info, thumb_index_ratio):
    f = info.fingers
    four = all(f[1:])
    if four and info.palm_vertical:
        return "Palm Up" if info.palm_vertical == "up" else "Palm Down"
    if four and vulcan(info.gaps):
        return "Vulcan"
    if info.pinch and not any(f[2:]) and info.bends["index"] < PINCH_MAX_INDEX_BEND:
        return "Pinch"
    name = classify(f)
    if name == "Ten" and thumb_index_ratio < TEN_MIN_GAP:
        return None      # thumb is hovering near the index: too close to call, say nothing
    if name == "Five":
        name = "Five Apart" if info.apart else "Five Together"
    return name


class HandInfo:
    """Everything measured about one hand in one frame."""

    def public(self):
        r = lambda v, n=1: None if v is None else round(v, n)
        return {
            "hand": self.hand,
            "gesture": self.gesture,
            "fingers": list(self.fingers),
            "bends": {k: r(v) for k, v in self.bends.items()},
            "spread": {"apart": bool(self.apart), "gaps": [r(g) for g in self.gaps]},
            "contacts": dict(self.contacts),
            "palm": self.palm,
            "palm_normal": tuple(round(c, 3) for c in self.palm_normal),
            "palm_elevation": r(self.palm_elevation),
            "direction": self.direction,
            "angle": r(self.angle),
            "tilt": r(self.tilt),
            "point_vector": tuple(round(c, 3) for c in self.point_vector),
            "motion": dict(self.motion),
            "position": (round(self.position[0], 3), round(self.position[1], 3)),
            "size": r(self.size),
        }


def hand_features(world_lm, hand, normal):
    """
    Feature vector for the learned classifier: the 20 non-wrist landmarks expressed in the hand's
    OWN frame (along the palm, toward the thumb side, out of the palm), divided by palm length,
    so it does not depend on distance or rotation. Left hands are mirrored into right-hand form so
    one model serves both. The last 6 numbers say how the hand is oriented in the room.
    """
    P = [to_view((p.x, p.y, p.z)) for p in world_lm]
    rel = lambda i: tuple(P[i][k] - P[0][k] for k in range(3))
    palm_len = math.sqrt(dot(rel(9), rel(9))) or 1.0
    n = normal
    a = rel(9)
    a = unit(tuple(a[k] - dot(a, n) * n[k] for k in range(3)))
    lateral = cross(n, a)                      # toward the thumb for a right hand
    if hand == "Left":
        lateral = tuple(-c for c in lateral)
    f = []
    for i in range(1, 21):
        r = rel(i)
        f += [dot(r, a) / palm_len, dot(r, lateral) / palm_len, dot(r, n) / palm_len]
    f += [c * ORIENT_SCALE for c in n] + [c * ORIENT_SCALE for c in a]
    return f


def analyze_hand(hand, screen_lm, world_lm, w, h, track, now, classifier=None):
    info = HandInfo()
    info.hand = hand

    info.fingers = finger_states(world_lm, track)
    bends, thumb_bend, _, palm_len = measure_fingers(world_lm, track)
    info.bends = {"thumb": thumb_bend, **bends}
    info.gaps = finger_gaps(world_lm, info.fingers, track)
    info.apart = track.update_apart(info.gaps)

    info.contacts = {
        name: bool(palm_len and dist(world_lm[4], world_lm[idx[3]]) / palm_len < CONTACT_RATIO)
        for name, idx in FINGERS.items()
    }
    thumb_index_ratio = (track.smooth("thumb_index", dist(world_lm[4], world_lm[8]) / palm_len)
                         if palm_len else 9.9)

    # where the palm faces
    n = unit(track.smooth("palm_n", palm_normal(world_lm, hand)))
    info.palm_normal = n
    info.palm_elevation = math.degrees(math.asin(max(-1.0, min(1.0, n[1]))))
    info.palm = track.palm_vote.update(face_label(n))
    info.palm_vertical = track.update_palm_vertical(info.palm_elevation)

    # where the hand / fingers point
    pv = unit(track.smooth("point", unit(to_view(pointing_vector(world_lm, info.fingers)))))
    info.point_vector = pv
    info.direction = track.dir_vote.update(face_label(pv))
    info.angle = math.degrees(math.atan2(pv[0], pv[1]))
    info.tilt = math.degrees(math.asin(max(-1.0, min(1.0, pv[2]))))

    # image-space geometry (for two-handed gestures and motion)
    info.px = [(p.x * w, p.y * h) for p in screen_lm]
    info.size = hand_size_px(screen_lm, w, h)
    cx = sum(info.px[i][0] for i in (0, 5, 9, 13, 17)) / 5
    cy = sum(info.px[i][1] for i in (0, 5, 9, 13, 17)) / 5
    info.center = (cx, cy)
    info.knuckles = (sum(info.px[i][0] for i in (5, 9, 13, 17)) / 4,
                     sum(info.px[i][1] for i in (5, 9, 13, 17)) / 4)
    info.position = (cx / w, cy / h)
    info.axis = unit(to_view(vec(world_lm[0], world_lm[9])))

    track.push(now, cx, cy, info.size)
    info.motion = motion_dict(*track.velocity(now))

    ratio_2d = d2(info.px[4], info.px[8]) / info.size if info.size else 9.9
    info.pinch = track.update_pinch(thumb_index_ratio, ratio_2d)
    info.features = hand_features(world_lm, hand, n)

    info.rule_gesture = classify_hand(info, thumb_index_ratio)
    info.gesture_raw, info.source = info.rule_gesture, "rules"
    info.clf = None
    if classifier is not None and CLASSIFIER_MODE != "off" and classifier.has_data("hand"):
        label, conf = classifier.predict("hand", info.features)
        info.clf = (label, conf)
        if label is not None:
            guess = None if label == "None" else label
            # Palm Up/Down depend on which way the palm faces; shape alone can't tell them apart
            if not (info.rule_gesture in ORIENTATION_GESTURES and guess not in ORIENTATION_GESTURES):
                info.gesture_raw, info.source = guess, "classifier"
        elif CLASSIFIER_MODE == "only":
            info.gesture_raw, info.source = None, "classifier"
    info.gesture = track.gesture_vote.update(info.gesture_raw)
    if info.gesture != track.gesture:
        track.gesture, track.gesture_since = info.gesture, now
    info.gesture_age = now - track.gesture_since
    return info


# ---------------- Two-handed gestures ----------------
def is_fist(info):
    return sum(info.fingers[1:]) <= FIST_MAX_EXTENDED


def inside_hand(point, hand, grow=1.2):
    """Is `point` inside (a slightly enlarged) outline of the hand's palm?"""
    cx, cy = hand.center
    poly = [(cx + (hand.px[i][0] - cx) * grow, cy + (hand.px[i][1] - cy) * grow)
            for i in (0, 1, 5, 9, 13, 17)]
    x, y = point
    inside = False
    for k in range(len(poly)):
        (x1, y1), (x2, y2) = poly[k], poly[(k + 1) % len(poly)]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            inside = not inside
    return inside


def pair_metrics(a, b):
    """The numbers the two-handed detectors look at (all distances divided by hand size)."""
    S = (a.size + b.size) / 2 or 1.0

    def touching(x, y, extended_only=False):
        n = 0
        for k, t in enumerate(TIPS):
            if extended_only and not x.fingers[k]:
                continue
            others = [u for j, u in enumerate(TIPS) if not extended_only or y.fingers[j]]
            if others and min(d2(x.px[t], y.px[u]) for u in others) / S < TIPS_TOUCH_DIST:
                n += 1
        return n
    return {
        "S": S,
        "palm_gap": d2(a.center, b.center) / S,
        "tips_touching": min(touching(a, b), touching(b, a)),
        "ext_tips_touching": min(touching(a, b, True), touching(b, a, True)),
        "thumbs": d2(a.px[4], b.px[4]) / S,
        "indexes": d2(a.px[8], b.px[8]) / S,
        "axis_angle": angle_between(a.axis, b.axis),
        "fist_dist": min(d2(a.knuckles, b.center), d2(b.knuckles, a.center)) / S,
    }


def detect_pair(infos, m=None):
    """Returns (name, extra) for a two-handed gesture, or (None, {})."""
    if len(infos) != 2:
        return None, {}
    a, b = infos
    m = m or pair_metrics(a, b)
    S = m["S"]

    # Heart: thumb tips touch at the bottom, index tips touch at the top, other fingers curled
    if (m["thumbs"] < HEART_THUMB_DIST and m["indexes"] < HEART_INDEX_DIST
            and not any(a.fingers[2:]) and not any(b.fingers[2:])):
        top_y = (a.px[8][1] + b.px[8][1]) / 2
        bottom_y = (a.px[4][1] + b.px[4][1]) / 2
        height = (bottom_y - top_y) / S        # image y grows downward
        if height >= HEART_MIN_HEIGHT or (not HEART_UPRIGHT_ONLY and abs(height) >= HEART_MIN_HEIGHT):
            return "Heart", {}

    # Timeout "T": fingertips of one hand touch the middle of the other, hands perpendicular
    for vert, flat in ((a, b), (b, a)):
        if (sum(vert.fingers[1:]) >= 2
                and d2(vert.px[12], flat.center) / S < TIMEOUT_TIP_DIST
                and TIMEOUT_MIN_ANGLE <= angle_between(vert.axis, flat.axis) <= TIMEOUT_MAX_ANGLE):
            return "Timeout", {"vertical_hand": vert.hand, "flat_hand": flat.hand}

    # Fist In Hand: one (loose) fist sitting in / on the other hand, any orientation
    for fist, cup in ((a, b), (b, a)):
        if is_fist(fist) and (d2(fist.knuckles, cup.center) / S < FIST_IN_HAND_DIST
                              or inside_hand(fist.knuckles, cup)):
            return "Fist In Hand", {"fist_hand": fist.hand, "cupping_hand": cup.hand}

    # Pray / Fingertips Touching: several fingertips of each hand touch the other hand's
    if m["tips_touching"] >= TIPS_MIN_TOUCHING:
        if m["palm_gap"] < PRAY_PALM_DIST and m["axis_angle"] < PRAY_MAX_AXIS_ANGLE:
            return "Pray", {}
        if (m["palm_gap"] >= PRAY_PALM_DIST and m["ext_tips_touching"] >= TIPS_MIN_TOUCHING
                and sum(a.fingers[1:]) >= STEEPLE_MIN_EXTENDED
                and sum(b.fingers[1:]) >= STEEPLE_MIN_EXTENDED):
            return "Fingertips Touching", {}

    # W: two V signs (index + middle, ring optional) side by side, inner fingertips meeting
    def v_sign(i):
        f = i.fingers
        return (f[1] and f[2] and not f[4]
                and i.gaps[0] is not None and i.gaps[0] >= W_MIN_GAP_DEG
                and abs(i.angle) <= W_MAX_LEAN_DEG and abs(i.tilt) < 60)
    if v_sign(a) and v_sign(b):
        left, right = sorted((a, b), key=lambda i: i.center[0])
        side_by_side = (right.center[0] - left.center[0]) / S >= 0.6 \
            and abs(right.center[1] - left.center[1]) / S < 0.8
        tips_l = [t for t, on in ((8, left.fingers[1]), (12, left.fingers[2]), (16, left.fingers[3])) if on]
        tips_r = [t for t, on in ((8, right.fingers[1]), (12, right.fingers[2]), (16, right.fingers[3])) if on]
        inner_l = max(tips_l, key=lambda t: left.px[t][0])
        inner_r = min(tips_r, key=lambda t: right.px[t][0])
        if side_by_side and d2(left.px[inner_l], right.px[inner_r]) / S < W_INNER_TIP_DIST:
            return "W", {}

    return None, {}


def pair_features(a, b):
    """Feature vector for the learned two-hand classifier (Left hand first, then Right)."""
    left, right = (a, b) if a.hand == "Left" else (b, a)
    m = pair_metrics(a, b)
    S = m["S"]
    f = list(left.features) + list(right.features)
    f += [(right.center[0] - left.center[0]) / S, (right.center[1] - left.center[1]) / S]
    f += [m["palm_gap"], m["tips_touching"], m["thumbs"], m["indexes"], m["axis_angle"] / 90.0, m["fist_dist"]]
    for x, y in ((left, right), (right, left)):
        for t in TIPS:
            f += [(x.px[t][0] - y.center[0]) / S, (x.px[t][1] - y.center[1]) / S]
    return f


# ---------------- Left/Right assignment, model, drawing ----------------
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


FONT = cv2.FONT_HERSHEY_SIMPLEX


def put_text(frame, text, x, y, color=(255, 255, 0), scale=0.5):
    """Text with a dark outline so it stays readable on any background."""
    cv2.putText(frame, text, (int(x), int(y)), FONT, scale, (0, 0, 0), 3, cv2.LINE_AA)
    cv2.putText(frame, text, (int(x), int(y)), FONT, scale, color, 1, cv2.LINE_AA)


def draw_hand_label(frame, landmark_list, text, line=0):
    """Small per-hand label just below the wrist (line = 0, 1, 2... stacks more lines)."""
    h, w, _ = frame.shape
    x = int(landmark_list[0].x * w)
    y = min(int(landmark_list[0].y * h) + 25 + 22 * line, h - 10)
    put_text(frame, text, max(x - 40, 0), y, scale=0.55)


def draw_arrow(frame, landmark_list, vec_view, color):
    """Arrow from the wrist along a (right, up, toward) vector, as it appears in the picture."""
    h, w, _ = frame.shape
    x0, y0 = int(landmark_list[0].x * w), int(landmark_list[0].y * h)
    dx = vec_view[0] if MIRROR_VIEW else -vec_view[0]
    dy = -vec_view[1]
    cv2.arrowedLine(frame, (x0, y0), (int(x0 + dx * 90), int(y0 + dy * 90)), color, 3, tipLength=0.3)


def hand_panel_lines(i):
    """Debug text for one hand: what it points at, where the palm faces, whether it moves."""
    pt = f"POINTING {i.direction.upper()}  angle {i.angle:+.0f}  tilt {i.tilt:+.0f}  [{range_text(i.direction)}]"
    palm = f"PALM {i.palm.upper()}  elevation {i.palm_elevation:+.0f}"
    m = i.motion
    if m["direction"] == "still":
        mv = f"MOVING: STILL  ({m['speed']:.1f} hl/s, needs {MOVE_SPEED:g})"
    else:
        mv = f"MOVING {m['direction'].upper()}  ({m['speed']:.1f} hl/s)"
    lines = [f"{i.hand.upper()} HAND: {i.gesture or '?'}", pt, palm, mv]
    if i.clf is not None:
        label, conf = i.clf
        lines.append(f"rules: {i.rule_gesture or '-'} | AI: {label or 'unsure'} ({conf:.2f}) | used: {i.source}")
    else:
        lines.append(f"pinch contact: {'YES' if i.pinch else 'no'}")
    return lines


def pair_panel_lines(pair_name, m, motion, source="rules"):
    lines = [f"BOTH HANDS: {pair_name}  ({source})" if pair_name else "BOTH HANDS: (no two-handed gesture)"]
    if m:
        lines.append(f"tips touching {m['tips_touching']} / extended-only {m['ext_tips_touching']} "
                     f"(need {TIPS_MIN_TOUCHING}+)  palm gap {m['palm_gap']:.2f} (pray < {PRAY_PALM_DIST:g})")
        lines.append(f"thumbs {m['thumbs']:.2f} (<{HEART_THUMB_DIST:g})  index tips {m['indexes']:.2f} "
                     f"(<{HEART_INDEX_DIST:g})  fist-to-palm {m['fist_dist']:.2f} (<{FIST_IN_HAND_DIST:g})")
        if m.get("clf") is not None:
            label, conf = m["clf"]
            lines.append(f"AI: {label or 'unsure'} ({conf:.2f})")
    if motion:
        lines.append(f"MOVING {motion['direction'].upper()}  ({motion['speed']:.1f} hl/s)")
    return lines


def draw_debug(frame, seen, infos, pair_name, metrics, pair_motion, pair_source="rules", recorder=None):
    h, w, _ = frame.shape
    for i, s in zip(infos, seen):
        draw_landmarks(frame, s["screen"])
        draw_arrow(frame, s["screen"], i.point_vector, (0, 200, 255))
        if not pair_name:
            draw_hand_label(frame, s["screen"], f'{i.hand}: {i.gesture or "?"}')

    pair_lines = []
    if pair_name or (len(infos) == 2):
        pair_lines = pair_panel_lines(pair_name, metrics, pair_motion, pair_source)
        for k, text in enumerate(pair_lines):
            color = (0, 255, 0) if (k == 0 and pair_name) else (200, 200, 200) if k else (180, 180, 255)
            put_text(frame, text, 10, 24 + 20 * k, color, 0.55 if k == 0 else 0.45)
    if not pair_name:
        for i in infos:
            x = 10 if i.hand == "Left" else w // 2 + 10
            y0 = 24 + 20 * len(pair_lines)
            for k, text in enumerate(hand_panel_lines(i)):
                put_text(frame, text, x, y0 + 20 * k, (255, 255, 0) if k == 0 else (255, 255, 255),
                         0.55 if k == 0 else 0.42)
    if recorder is not None:
        lines = recorder.lines()
        for k, (text, color) in enumerate(lines):
            put_text(frame, text, 10, h - 12 - 20 * (len(lines) - 1 - k), color, 0.5)


# ---------------- Sample recorder (teaches the learned classifier) ----------------
class Recorder:
    """
    Keys (in the preview window):
        [  ]   previous / next gesture label
        r      start / stop recording samples of the current label (hold the pose, move it around a bit)
        u      undo the last recording
        d      delete ALL samples of the current label (press twice)
        s      save now (also saved whenever you stop recording and when you quit)
        q      quit
    One-handed labels need exactly one hand in view; two-handed labels need both.
    Label "None" = "this should NOT count": relaxed hands, in-between poses, near misses.
    """
    def __init__(self, classifier):
        self.clf = classifier
        self.index = 0
        self.recording = False
        self.last_add = 0.0
        self.batch = {}
        self.undo_stack = []
        self.confirm_delete = False
        self.message = "[ ] label   r record   u undo   d delete label   s save"

    @property
    def label(self):
        return RECORD_LABELS[self.index]

    def _stop(self):
        if self.recording:
            self.recording = False
            if self.batch:
                self.undo_stack.append(self.batch)
            self.batch = {}
            self.clf.save()

    def _add(self, kind, vec):
        self.clf.add(kind, self.label, vec)
        self.batch[(kind, self.label)] = self.batch.get((kind, self.label), 0) + 1

    def handle_key(self, key):
        ch = chr(key) if 32 <= key < 127 else ""
        if ch != "d":
            self.confirm_delete = False
        if ch in ("[", "]"):
            self._stop()
            self.index = (self.index + (1 if ch == "]" else -1)) % len(RECORD_LABELS)
            self.message = f"label: {self.label}"
        elif ch == "r":
            if self.recording:
                self._stop()
                self.message = "stopped and saved"
            else:
                self.recording = True
                self.message = "recording: hold the pose, then rotate / move it slightly"
        elif ch == "u":
            self._stop()
            if self.undo_stack:
                for (kind, label), n in self.undo_stack.pop().items():
                    self.clf.pop(kind, label, n)
                self.clf.save()
                self.message = "undid the last recording"
            else:
                self.message = "nothing to undo"
        elif ch == "d":
            self._stop()
            if self.confirm_delete:
                self.clf.delete_label(self.label)
                self.clf.save()
                self.confirm_delete = False
                self.message = f"deleted all samples of {self.label}"
            else:
                self.confirm_delete = True
                self.message = f"press d again to delete ALL samples of {self.label}"
        elif ch == "s":
            self.clf.save()
            self.message = "saved"

    def step(self, infos, now):
        if not self.recording or now - self.last_add < RECORD_INTERVAL:
            return
        label, n = self.label, len(infos)
        if self.clf.total(label) >= RECORD_MAX:
            self._stop()
            self.message = f"{label}: reached {RECORD_MAX} samples"
            return
        if label == "None":
            if n == 0:
                return
            for i in infos:
                self._add("hand", i.features)
            if n == 2:
                self._add("pair", pair_features(*infos))
        elif label in PAIR_LABELS:
            if n != 2:
                self.message = "need BOTH hands in view"
                return
            self._add("pair", pair_features(*infos))
        else:
            if n != 1:
                self.message = "show exactly ONE hand"
                return
            self._add("hand", infos[0].features)
        self.last_add = now

    def lines(self):
        label = self.label
        counts = (f"{self.clf.count('pair', label)} pair samples" if label in PAIR_LABELS
                  else f"{self.clf.count('hand', label)} hand samples")
        head = (f"RECORDING  label: {label}  ({counts})" if self.recording
                else f"recorder  label: {label}  ({counts})")
        return [(head, (0, 0, 255) if self.recording else (0, 255, 255)),
                (self.message, (255, 255, 255))]


# ---------------- Output: one flat dictionary per event ----------------
def label_text(value):
    """Output format for direction / palm / movement labels: "Up", "Left", ... or "None"."""
    return "None" if value in (None, "still") else str(value).capitalize()


def hand_entry(i, event, movement=None):
    e = i.public()
    e.pop("hand")
    m = e.pop("motion")
    e.update(event=event, movement=label_text(movement or m["direction"]), speed=m["speed"],
             velocity=(m["vx"], m["vy"], m["vz"]), source=i.source)
    e["direction"] = label_text(e["direction"])
    e["palm"] = label_text(e["palm"])
    return e


def pair_entry(infos, name, extra, source, motion, event, movement=None):
    m = motion or {"direction": "still", "speed": 0.0, "vx": 0.0, "vy": 0.0, "vz": 0.0}
    position = size = None
    if infos:
        position = (round(sum(i.position[0] for i in infos) / len(infos), 3),
                    round(sum(i.position[1] for i in infos) / len(infos), 3))
        size = round(sum(i.size for i in infos) / len(infos), 1)
    return {
        "gesture": name, "event": event,
        "direction": "None", "angle": None, "tilt": None, "palm": "None", "palm_elevation": None,
        "movement": label_text(movement or m["direction"]), "speed": m["speed"],
        "velocity": (m["vx"], m["vy"], m["vz"]),
        "position": position, "size": size, "source": source,
        "info": dict(extra),
    }


def build_flat(infos, pair_name, pair_extra, pair_source, pair_motion, event, only, movement=None):
    """
    The single dictionary your callback receives.
      one or two single-hand gestures:  {"Right": {...}, "Left": {...}}
      a two-handed gesture:             {"Both": {...}}        (never mixed with Left / Right)
    Every entry has the same keys; things that do not apply are None.
    """
    if pair_name:
        return {"Both": pair_entry(infos, pair_name, pair_extra, pair_source, pair_motion, event, movement)}
    return {i.hand: hand_entry(i, event, movement)
            for i in infos if i.gesture and i.hand in only}


def average_motion(infos):
    """Combined movement of several hands as (right, up, toward), or None if there are none."""
    if not infos:
        return None
    return tuple(sum(i.motion[k] for i in infos) / len(infos) for k in ("vx", "vy", "vz"))


def run(on_trigger, stop_event=None, on_motion=None):
    """
    Run the camera loop.

    on_trigger(info) - a gesture was held long enough (info["event"] == "hold").
    on_motion(info)  - optional; a recognised gesture was moved (info["event"] == "move");
                       the entry's "movement" says which way.
    `info` is one flat dictionary, see build_flat().
    """
    candidate = None         # signature currently being held
    hold_start = 0.0         # when the candidate signature started
    busy = threading.Event() # set while an action (speech etc.) is running
    last_triggered = None    # must be released before it can fire again
    release_start = None     # when the triggered signature was released

    def launch(callback, info):
        busy.set()   # set BEFORE the thread starts so nothing can sneak in between

        def worker():
            try:
                callback(info)
            finally:
                busy.clear()
        threading.Thread(target=worker, daemon=True).start()

    classifier = GestureClassifier(CLASSIFIER_FILE) if GestureClassifier is not None else None
    recorder = Recorder(classifier) if (classifier is not None and SHOW_PREVIEW) else None

    tracks = {"Left": HandTrack(), "Right": HandTrack()}
    pair_buf = deque(maxlen=PAIR_VOTES)   # recent raw two-handed detections
    last_pair = None         # (time, name, extra, source) of the last confirmed two-handed gesture
    pair_name_prev, pair_since = None, 0.0
    motion_state = {}        # key -> {"armed": bool, "still_since": float|None}

    camera = cv2.VideoCapture(CAMERA_INDEX, CAMERA_BACKEND)
    if not camera.isOpened():
        print("Error: Could not access the camera.")
        return

    ensure_model()
    options = vision.HandLandmarkerOptions(
        base_options=mp_python.BaseOptions(model_asset_path=MODEL_PATH),
        running_mode=vision.RunningMode.VIDEO,
        num_hands=NUM_HANDS,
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

            frame_h, frame_w = frame.shape[:2]
            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_frame)
            timestamp_ms = int((time.monotonic() - start_time) * 1000)
            results = hands_model.detect_for_video(mp_image, timestamp_ms)
            now = time.monotonic()

            # ---------- Measure every visible hand on its own ----------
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
                        "world": world_lm,
                    })
                assign_hands(seen)

            present = {s["hand"] for s in seen}
            for name in tracks:                       # forget hands that have been gone a while
                if name not in present and now - tracks[name].last_seen > TRACK_TIMEOUT:
                    tracks[name] = HandTrack()

            infos = []
            for s in seen:
                track = tracks[s["hand"]]
                track.last_seen = now
                infos.append(analyze_hand(s["hand"], s["screen"], s["world"],
                                          frame_w, frame_h, track, now, classifier))

            if recorder is not None:
                recorder.step(infos, now)

            # ---------- Two-handed gestures ----------
            metrics = pair_metrics(*infos) if len(infos) == 2 else None
            pair_name, pair_extra, pair_source = None, {}, "rules"
            if len(infos) == 2:
                raw_name, raw_extra = detect_pair(infos, metrics)
                source = "rules"
                if classifier is not None and CLASSIFIER_MODE != "off" and classifier.has_data("pair"):
                    label, conf = classifier.predict("pair", pair_features(*infos))
                    metrics["clf"] = (label, conf)
                    if label is not None:
                        guess = None if label == "None" else label
                        if guess != raw_name:
                            raw_extra = {}
                        raw_name, source = guess, "classifier"
                    elif CLASSIFIER_MODE == "only":
                        raw_name, raw_extra, source = None, {}, "classifier"
                pair_buf.append((raw_name, raw_extra, source))
                names = Counter(n for n, _, _ in pair_buf if n)
                if names:
                    best, count = names.most_common(1)[0]
                    if count >= PAIR_MIN_FRAMES:
                        pair_name = best
                        _, pair_extra, pair_source = next(e for e in reversed(pair_buf) if e[0] == best)
                if pair_name:
                    last_pair = (now, pair_name, pair_extra, pair_source)
            else:
                pair_buf.clear()
                # one hand vanished for a moment (hands overlapping): keep the pair briefly
                if last_pair and now - last_pair[0] <= PAIR_BRIDGE_SECONDS and infos:
                    _, pair_name, pair_extra, pair_source = last_pair
            if pair_name != pair_name_prev:
                pair_name_prev, pair_since = pair_name, now
            pair_vel = average_motion(infos) if len(infos) == 2 else None
            pair_motion = motion_dict(*pair_vel) if pair_vel else None

            # ---------- Collect what is being shown ----------
            if pair_name:
                found = {"Both": pair_name}
                directions = {"Both": None}
            else:
                found = {i.hand: i.gesture for i in infos if i.gesture}
                directions = {i.hand: i.direction for i in infos if i.gesture}

            if SHOW_PREVIEW:
                draw_debug(frame, seen, infos, pair_name, metrics, pair_motion, pair_source, recorder)

            # One hashable value the state machine can compare; None = nothing seen
            signature = tuple(sorted(
                ((k, v, directions[k] if TRIGGER_ON_DIRECTION_CHANGE else None)
                 for k, v in found.items()),
                key=lambda item: item[0])) or None

            # ---------------- Trigger state machine ----------------
            if busy.is_set():
                # 1. An action is running: ignore all gestures until it finishes
                candidate = None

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
                if signature:
                    if signature != candidate:
                        candidate, hold_start = signature, now
                    if now - hold_start >= HOLD_SECONDS:
                        last_triggered = signature
                        candidate = None
                        launch(on_trigger, build_flat(infos, pair_name, pair_extra, pair_source,
                                                      pair_motion, "hold", set(found)))
                else:
                    candidate = None
            # --------------------------------------------------------

            # ---------------- Motion events ----------------
            if on_motion is not None:
                events = []   # (key, (vr, vu, vz))
                if pair_name:
                    if pair_vel and now - pair_since >= MOTION_GESTURE_STABLE:
                        events.append(("Both", pair_vel))
                else:
                    for i in infos:
                        if ((i.gesture or not MOTION_REQUIRES_GESTURE)
                                and i.gesture_age >= MOTION_GESTURE_STABLE):
                            events.append((i.hand, (i.motion["vx"], i.motion["vy"], i.motion["vz"])))
                for key, vel in events:
                    state = motion_state.setdefault(key, {"armed": True, "still_since": None})
                    label = motion_label(*vel)
                    if label == "still":
                        state["still_since"] = state["still_since"] or now
                        if now - state["still_since"] >= MOTION_REARM_SECONDS:
                            state["armed"] = True
                    else:
                        state["still_since"] = None
                        if state["armed"] and not busy.is_set():
                            state["armed"] = False
                            launch(on_motion, build_flat(infos, pair_name, pair_extra, pair_source,
                                                         pair_motion, "move", {key}, movement=label))
            # --------------------------------------------------------

            if SHOW_PREVIEW:
                cv2.imshow("Gesture Recognition", frame)
                key = cv2.waitKey(1) & 0xFF
                if key == ord('q'):
                    break
                if recorder is not None:
                    recorder.handle_key(key)
    except KeyboardInterrupt:
        pass
    finally:
        if classifier is not None and recorder is not None:
            recorder.recording = False
            classifier.save()
        hands_model.close()
        camera.release()
        if SHOW_PREVIEW:
            cv2.destroyAllWindows()


if __name__ == "__main__":
    # Run gesture recognition alone: just print what fires.
    def show(info):
        for hand, e in info.items():
            if hand == "Both":
                print(f"{e['event'].upper():5} Both: {e['gesture']}  moving {e['movement']}  ({e['source']})")
            else:
                print(f"{e['event'].upper():5} {hand}: {e['gesture']}  points {e['direction']} "
                      f"({e['angle']:+.0f} deg)  palm {e['palm']}  moving {e['movement']}  ({e['source']})")

    run(on_trigger=show, on_motion=show)
