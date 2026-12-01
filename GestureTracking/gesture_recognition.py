import cv2
import mediapipe as mp
import json
import time
import math
import os
import platform
import threading
import urllib.request
from collections import deque, Counter, namedtuple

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
CAMERA_WIDTH = 1280          # more pixels on each hand = steadier landmarks at a distance
CAMERA_HEIGHT = 720          # (use 640 x 480 if the frame rate drops too far)

MODEL_PATH = "hand_landmarker.task"
MODEL_URL = (
    "https://storage.googleapis.com/mediapipe-models/hand_landmarker/"
    "hand_landmarker/float16/latest/hand_landmarker.task"
)

# ---------------- Tunable thresholds ----------------
# --- detection ---
DETECT_CONFIDENCE = 0.4      # lower = finds more hands (palm up, edge-on), more false ones
PRESENCE_CONFIDENCE = 0.4
TRACKING_CONFIDENCE = 0.4
RESCUE_SECONDS = 0.6         # look again, zoomed in, for a hand lost less than this long ago (0 = off)
RESCUE_ZOOM = 5.0            # side of the zoomed crop, in hand sizes
RESCUE_MIN_CROP = 160        # ...but never smaller than this many pixels
DUPLICATE_DIST = 0.20        # two detections whose landmarks are this close are the same hand

# --- take control (who the camera listens to) ---
TAKE_CONTROL_ENABLED = True
CONTROLS_FILE = "generalCommands.json"   # or set the CONTROLS_FILE environment variable
TAKE_CONTROL_NAMES = ("take control", "take control toggle")   # accepted entry names
TAKE_CONTROL_SECONDS = 1.0   # hold this long to take (or give up) control
TAKE_FLICKER_SECONDS = 0.3   # misreadings shorter than this do not restart that hold
CONTROL_TIMEOUT = 10.0       # control ends after this long without the owner's hands
CONTROL_IDLE_TIMEOUT = 30.0  # ...or after this long without any command (0 = never)
CONTROL_MIN_HAND = 0.045     # hand size / frame height; smaller (farther) hands cannot take control
CONTROL_ZONE = (0.0, 0.0, 1.0, 1.0)  # part of the picture (left, top, right, bottom) where it can be taken
CONTROL_REACH_X = 8.0        # the owner's hands stay within this many hand sizes sideways...
CONTROL_REACH_Y = 6.0        # ...and up/down of where the owner is
CONTROL_SIZE_RANGE = (0.6, 1.8)  # a newly seen hand must be this close to the owner's hand size
CONTROL_FOLLOW_DIST = 1.5    # a hand this close to where an owner's hand just was is that hand
REST_BELOW = 3.0             # relaxed hands hanging this far (hand sizes) below the owner are ignored
RELAXED_SHAPES = (None, "Five Apart", "Five Together", "Fist Bump")
DETECT_HANDS = 4             # hands MediaPipe looks for, so bystanders cannot use up the two slots

# --- which hand is which ---
TRACK_MAX_JUMP = 4.0         # further than this (hand sizes) between sightings = a different hand
HANDEDNESS_LIMIT = 12.0      # evidence cap; higher = Left/Right is harder to flip
HANDEDNESS_SWITCH = 4.0      # opposite evidence needed before a followed hand changes Left/Right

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
CONTACT_OFF_RATIO = 0.48     # ...and stays touching until it is further than this
CONTACT_MIN_BEND = 30        # for Six..Nine the touching finger must be at least this bent
PINCH_RATIO = 0.25           # thumb-index tip distance / palm length to START a pinch (3D)...
PINCH_ON_2D = 0.30           # ...and the same distance measured in the picture (both must agree)
PINCH_OFF_RATIO = 0.40       # a pinch only ENDS above this (3D) ...
PINCH_OFF_2D = 0.50          # ...or this (picture). The gap between on and off stops flicker.
PINCH_MAX_INDEX_BEND = 100   # a fist has a fully curled index; a pinch does not
TEN_MIN_GAP = 0.55           # thumb-only hand (Ten): thumb tip must be at least this far from the
                             # index tip, otherwise it is "in between" and reports nothing

# --- orientation ---
DEPTH_TILT_DEG = 55 
PALM_FLIP = False     
DIRECTION_MARGIN_DEG = 10    # a direction label only changes once clearly outside its range
PALM_VERTICAL_ON = 40        # palm must tilt this far above/below horizontal to be Palm Up/Down
PALM_VERTICAL_OFF = 25       # ...and stays Palm Up/Down until it drops below this
PALM_AXIS_ON = 50            # the hand itself must also be this close to level (an upright hand
PALM_AXIS_OFF = 65           # leaning back is not Palm Up/Down); looser once it is
PALM_OPEN_BEND = 80          # fingers bent less than this count as open for Palm Up/Down
PALM_OPEN_ON = 3             # open fingers needed to start Palm Up/Down...
PALM_OPEN_OFF = 2            # ...and to stay there
PALM_GRACE_SECONDS = 0.35    # ride out a blurred or misread moment this long
SMOOTH_ALPHA = 0.5           # 1 = no smoothing; lower = steadier but laggier measurements

# --- smoothing (frames, majority vote) ---
GESTURE_VOTES = 3
PALM_VOTES = 5
DIRECTION_VOTES = 5
PAIR_VOTES = 5

# --- motion ---
MOTION_WINDOW = 0.40         # seconds of history used to measure speed
MOVE_SPEED = 2.0             # hand-lengths per second to count as moving up/down/left/right
MOVE_DEPTH_SPEED = 1.5   
MOTION_GESTURE_STABLE = 0.15 # a gesture must be steady this long before it can be armed
MOTION_REARM_SECONDS = 0.30  # hand must be still this long (holding the shape) to arm a movement
MOTION_MEMORY_SECONDS = 0.6  # the armed shape may be unreadable this long while the hand moves
MOTION_CONFIRM_SECONDS = 0.07 # movement must last this long (ignores single-frame jumps)
MOTION_JOIN_SECONDS = 0.12   # wait this long for the other hand, so both arrive in one event
MOTION_MAX_GAP = 0.35        # a longer gap in sightings restarts the speed measurement
MOTION_MAX_STEP = 2.5        # a bigger jump between two frames (hand sizes) is a glitch
MOTION_REQUIRES_GESTURE = True   # only report motion of a hand making a recognised gesture
TRACK_TIMEOUT = 0.6          # forget a hand's history after it is gone this long
HISTORY_SECONDS = 1.0

# --- two-handed (distances are divided by hand size) ---
PAIR_MIN_FRAMES = 2          # a two-handed gesture must be seen in this many of the last PAIR_VOTES frames
PAIR_BRIDGE_SECONDS = 0.6    # keep a pair alive this long if one hand is momentarily lost (overlap)
PAIR_MERGE_DIST = 1.5        # ...provided the remaining hand is this close to where the pair was
HANDS_TOUCHING_DIST = 0.25   # hands this close never count as two separate one-handed gestures
PRAY_APPROACH_GAP = 2.2      # open upright hands this close, then merging into one, = Pray
PRAY_MAX_LEAN_DEG = 40       # the merged (pressed) hands must point up within this
PRAY_SIDEWAYS = 0.5          # ...and be seen edge-on (sideways part of the palm direction)
PRAY_LOST_SECONDS = 1.0      # Pray survives this long with no hand detected at all
FIST_IN_HAND_DIST = 0.70     # fist knuckles to the other palm centre
FIST_MAX_EXTENDED = 1        # a "fist" may have up to this many fingers detected as extended
TIMEOUT_TIP_DIST = 0.60      # fingertip of the vertical hand to the flat hand's palm
TIMEOUT_MIN_ANGLE = 60       # the two hands must be roughly perpendicular
TIMEOUT_MAX_ANGLE = 120
HEART_THUMB_DIST = 0.70      # thumb tips touching
HEART_INDEX_DIST = 0.80      # index tips touching
HEART_MIN_HEIGHT = 0.35      # index contact must sit this far above thumb contact
HEART_MIN_PALM_SPLIT = 0.6   # the two palms must be side by side, at least this far apart
HEART_MAX_EXTENDED = 1       # of middle/ring/pinky, this many per hand may read as straight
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
HOLD_SECONDS = 0.3           # how long a gesture must be held to trigger
RELEASE_SECONDS = 0.3        # gesture must be gone this long before re-arming
TRIGGER_ON_DIRECTION_CHANGE = True  # turning the same shape to point elsewhere = a new gesture
                             # (not for Palm Up/Down, whose pointing direction is too unsteady)
HOLD_FLICKER_SECONDS = 0.15  # a different reading shorter than this does not restart the hold
HOLD_REQUIRES_STILL = True   # a travelling hand does not count as "held"
HOLD_STILL_SPEED = 1.2       # hand-lengths per second; faster than this = travelling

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
CONTACT_NUMBERS = {"pinky": "Six", "ring": "Seven", "middle": "Eight", "index": "Nine"}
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
    x, y, z = v
    return (x if MIRROR_VIEW else -x, -y, -z)


def face_label(v, previous=None):
    r, u, t = v
    a = math.degrees(math.atan2(r, u))
    if previous:                  # stay with the previous label until clearly outside its range
        m = DIRECTION_MARGIN_DEG
        if previous in ("forward", "backward"):
            if (t if previous == "forward" else -t) >= math.sin(math.radians(DEPTH_TILT_DEG - m)):
                return previous
        elif abs(t) < math.sin(math.radians(min(DEPTH_TILT_DEG + m, 89))):
            centre = {"up": 0, "right": 90, "down": 180, "left": -90}[previous]
            if abs((a - centre + 180) % 360 - 180) <= 45 + m:
                return previous
    if abs(t) >= math.sin(math.radians(DEPTH_TILT_DEG)):
        return "forward" if t > 0 else "backward"
    if abs(a) <= 45:
        return "up"
    if abs(a) >= 135:
        return "down"
    return "right" if a > 0 else "left"


def range_text(label):
    """Human-readable description of the range a label covers (for the debug screen)."""
    return {
        "up": "-45..+45", "right": "+45..+135", "left": "-135..-45", "down": "beyond +-135",
        "forward": f"tilt >= +{DEPTH_TILT_DEG}", "backward": f"tilt <= -{DEPTH_TILT_DEG}",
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


class MotionState:
    """Arm-then-move bookkeeping for one hand (or for the pair)."""
    def __init__(self):
        self.armed = None          # snapshot of what was held still, or None
        self.armed_seen = 0.0      # last time that same shape was still readable
        self.still_since = None
        self.moving = None         # (label, since) of a movement not yet confirmed

    def update(self, now, shape, steady, velocity, snapshot):
        """
        shape: gesture name now (may be None while blurred); steady: it has lasted long enough.
        Returns (snapshot, movement label) when an armed shape has just moved, else None.
        """
        label = motion_label(*velocity)
        if self.armed is not None:
            if shape == self.armed["gesture"]:
                self.armed_seen = now
            elif (shape and steady) or now - self.armed_seen > MOTION_MEMORY_SECONDS:
                self.armed = None                      # a different shape took over
        if label == "still":
            self.moving = None
            self.still_since = self.still_since or now
            if shape and steady and now - self.still_since >= MOTION_REARM_SECONDS:
                self.armed, self.armed_seen = snapshot, now
            return None
        self.still_since = None
        if self.armed is None:
            return None
        if self.moving is None or self.moving[0] != label:
            self.moving = (label, now)
        if now - self.moving[1] < MOTION_CONFIRM_SECONDS:
            return None
        fired, self.armed, self.moving = self.armed, None, None
        return fired, label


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
        self.hand = None             # "Left" / "Right" (the person's hand)
        self.evidence = 0.0          # > 0 says Right, < 0 says Left
        self.pos = None              # last (x_px, y_px) of the palm
        self.size = 0.0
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
        self.palm_seen = 0.0
        self.gesture = None
        self.gesture_since = 0.0
        self.pinch = False
        self.touch = None            # finger the thumb is touching
        self.motion_state = MotionState()

    def set_hand(self, hand):
        """Change Left/Right. The palm direction was computed with the old one, so forget it."""
        if self.hand is not None and hand != self.hand:
            self.smoothed.pop("palm_n", None)
            self.palm_vote = Vote(PALM_VOTES)
            self.palm_vertical = None
            self.motion_state = MotionState()
        self.hand = hand

    def vote_hand(self, hand, score):
        """One frame of MediaPipe's Left/Right opinion."""
        step = score if hand == "Right" else -score
        self.evidence = max(-HANDEDNESS_LIMIT, min(HANDEDNESS_LIMIT, self.evidence + step))
        if self.hand is None:
            self.set_hand("Right" if self.evidence >= 0 else "Left")
        elif self.hand == "Right" and self.evidence <= -min(HANDEDNESS_SWITCH, HANDEDNESS_LIMIT):
            self.set_hand("Left")
        elif self.hand == "Left" and self.evidence >= min(HANDEDNESS_SWITCH, HANDEDNESS_LIMIT):
            self.set_hand("Right")

    def update_touch(self, ratios):
        """Which fingertip the thumb is touching (None = none), with hysteresis."""
        if self.touch and ratios[self.touch] <= CONTACT_OFF_RATIO:
            return self.touch
        name = min(ratios, key=ratios.get)
        self.touch = name if ratios[name] < CONTACT_RATIO else None
        return self.touch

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

    def update_palm_vertical(self, elevation, axis_elevation, bends, touching, now):
        """None / "up" / "down": is this an open, level hand with the palm up or down?"""
        opened = sum(bends[n] < PALM_OPEN_BEND for n in FINGERS)
        for name, sign in (("up", 1), ("down", -1)):
            staying = self.palm_vertical == name
            if (sign * elevation >= (PALM_VERTICAL_OFF if staying else PALM_VERTICAL_ON)
                    and abs(axis_elevation) <= (PALM_AXIS_OFF if staying else PALM_AXIS_ON)
                    and opened >= (PALM_OPEN_OFF if staying else PALM_OPEN_ON)
                    and (staying or not touching)):
                self.palm_vertical, self.palm_seen = name, now
                return name
        if self.palm_vertical and now - self.palm_seen <= PALM_GRACE_SECONDS:
            sign = 1 if self.palm_vertical == "up" else -1
            if sign * elevation > -PALM_VERTICAL_OFF and opened >= 1:    # not flipped, not a fist
                return self.palm_vertical
        self.palm_vertical = None
        return None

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
        if self.history:
            t, px, py, _ = self.history[-1]
            if now - t > MOTION_MAX_GAP or math.hypot(x - px, y - py) > MOTION_MAX_STEP * size:
                self.history.clear()      # a gap or a teleport is not a movement
        self.history.append((now, x, y, size))
        while self.history and now - self.history[0][0] > HISTORY_SECONDS:
            self.history.popleft()

    def velocity(self, now):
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
    return "forward" if vz > 0 else "backward"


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


def contact_number(info):
    """ASL 6-9: thumb touching one fingertip while the other three fingers stand."""
    name = info.touch
    if name is None or info.bends[name] < CONTACT_MIN_BEND:
        return None
    if any(info.bends[n] > FINGER_BEND_THRESHOLD + HYSTERESIS_DEG for n in FINGERS if n != name):
        return None
    return CONTACT_NUMBERS[name]


def classify_hand(info, thumb_index_ratio):
    f = info.fingers
    if info.palm_vertical:
        return "Palm Up" if info.palm_vertical == "up" else "Palm Down"
    number = contact_number(info)
    if number:
        return number
    four = all(f[1:])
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
    P = [to_view((p.x, p.y, p.z)) for p in world_lm]
    rel = lambda i: tuple(P[i][k] - P[0][k] for k in range(3))
    palm_len = math.sqrt(dot(rel(9), rel(9))) or 1.0
    n = normal
    a = rel(9)
    a = unit(tuple(a[k] - dot(a, n) * n[k] for k in range(3)))
    lateral = cross(n, a)     
    if hand == "Left":
        lateral = tuple(-c for c in lateral)
    f = []
    for i in range(1, 21):
        r = rel(i)
        f += [dot(r, a) / palm_len, dot(r, lateral) / palm_len, dot(r, n) / palm_len]
    f += [c * ORIENT_SCALE for c in n] + [c * ORIENT_SCALE for c in a]
    return f


def analyze_hand(screen_lm, world_lm, w, h, track, now, classifier=None):
    info = HandInfo()
    hand = info.hand = track.hand
    info.track = track

    info.fingers = finger_states(world_lm, track)
    bends, thumb_bend, _, palm_len = measure_fingers(world_lm, track)
    info.bends = {"thumb": thumb_bend, **bends}
    info.gaps = finger_gaps(world_lm, info.fingers, track)
    info.apart = track.update_apart(info.gaps)

    # image-space geometry (for two-handed gestures and motion)
    info.px = [(p.x * w, p.y * h) for p in screen_lm]
    info.size = hand_size_px(screen_lm, w, h)
    info.center = palm_center(info.px)
    cx, cy = info.center
    info.knuckles = (sum(info.px[i][0] for i in (5, 9, 13, 17)) / 4,
                     sum(info.px[i][1] for i in (5, 9, 13, 17)) / 4)
    info.position = (cx / w, cy / h)
    info.axis = unit(to_view(vec(world_lm[0], world_lm[9])))

    # thumb contacts
    ratios = {
        name: (dist(world_lm[4], world_lm[idx[3]]) / palm_len if palm_len else 9.9)
        for name, idx in FINGERS.items()
    }
    info.contacts = {name: r < CONTACT_RATIO for name, r in ratios.items()}
    thumb_index_ratio = track.smooth("thumb_index", ratios["index"])
    ratio_2d = d2(info.px[4], info.px[8]) / info.size if info.size else 9.9
    info.pinch = track.update_pinch(thumb_index_ratio, ratio_2d)
    info.touch = track.update_touch(ratios)
    if info.pinch:
        info.touch = "index"
    elif info.touch == "index":
        info.touch = None            # thumb-index needs the picture to agree too (see update_pinch)

    # where the palm faces
    n = unit(track.smooth("palm_n", palm_normal(world_lm, hand)))
    info.palm_normal = n
    info.palm_elevation = math.degrees(math.asin(max(-1.0, min(1.0, n[1]))))
    info.palm = track.palm_vote.update(face_label(n))
    axis = unit(track.smooth("axis", info.axis))
    axis_elevation = math.degrees(math.asin(max(-1.0, min(1.0, axis[1]))))
    touching = info.pinch or any(info.contacts.values())
    info.palm_vertical = track.update_palm_vertical(info.palm_elevation, axis_elevation,
                                                    bends, touching, now)
    if info.palm_vertical:
        info.palm = info.palm_vertical

    # where the hand / fingers point (a level palm uses the hand's axis: fingers are foreshortened)
    raw = world_lm[0], world_lm[9]
    pointing = vec(*raw) if info.palm_vertical else pointing_vector(world_lm, info.fingers)
    pv = unit(track.smooth("point", unit(to_view(pointing))))
    info.point_vector = pv
    previous = track.dir_vote.value
    info.direction = track.dir_vote.update(face_label(pv, None if previous is _UNSET else previous))
    info.angle = math.degrees(math.atan2(pv[0], pv[1]))
    info.tilt = math.degrees(math.asin(max(-1.0, min(1.0, pv[2]))))

    track.push(now, cx, cy, track.smooth("size", info.size))
    info.motion = motion_dict(*track.velocity(now))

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
            and sum(a.fingers[2:]) <= HEART_MAX_EXTENDED
            and sum(b.fingers[2:]) <= HEART_MAX_EXTENDED
            and abs(a.center[0] - b.center[0]) / S >= HEART_MIN_PALM_SPLIT):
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


def hands_touching(a, b):
    S = (a.size + b.size) / 2 or 1.0
    return min(d2(p, q) for p in a.px for q in b.px) / S < HANDS_TOUCHING_DIST


def open_upright(i):
    return sum(i.fingers[1:]) >= 3 and abs(i.angle) <= PRAY_MAX_LEAN_DEG


class PairTracker:
    """
    Turns per-frame two-handed detections into a steady answer, including the moments where
    the two hands overlap so much that only one (or none) of them is detected.
    """
    def __init__(self, classifier=None):
        self.clf = classifier
        self.buf = deque(maxlen=PAIR_VOTES)   # recent raw two-handed detections
        self.latch = None       # {"time", "name", "extra", "source", "center", "S"}
        self.approach = None    # (time, centre, hand size) of two open hands coming together
        self.metrics = None

    def _remember(self, now, name, extra, source, center, S):
        self.latch = {"time": now, "name": name, "extra": extra, "source": source,
                      "center": center, "S": S}

    def _two(self, infos, now):
        a, b = infos
        m = self.metrics = pair_metrics(a, b)
        S = m["S"]
        centre = ((a.center[0] + b.center[0]) / 2, (a.center[1] + b.center[1]) / 2)
        if open_upright(a) and open_upright(b) and m["palm_gap"] < PRAY_APPROACH_GAP:
            self.approach = (now, centre, S)

        raw_name, raw_extra = detect_pair(infos, m)
        source = "rules"
        clf = self.clf
        if clf is not None and CLASSIFIER_MODE != "off" and clf.has_data("pair"):
            label, conf = clf.predict("pair", pair_features(a, b))
            m["clf"] = (label, conf)
            if label is not None:
                guess = None if label == "None" else label
                if guess != raw_name:
                    raw_extra = {}
                raw_name, source = guess, "classifier"
            elif CLASSIFIER_MODE == "only":
                raw_name, raw_extra, source = None, {}, "classifier"
        self.buf.append((raw_name, raw_extra, source))

        names = Counter(n for n, _, _ in self.buf if n)
        if names:
            best, count = names.most_common(1)[0]
            if count >= PAIR_MIN_FRAMES:
                _, extra, source = next(e for e in reversed(self.buf) if e[0] == best)
                self._remember(now, best, extra, source, centre, S)
                return best, extra, source
        if m["palm_gap"] > PRAY_APPROACH_GAP and not hands_touching(a, b):
            self.latch = self.approach = None          # clearly apart again
        return None, {}, "rules"

    def _one(self, hand, now):
        """Only one hand visible: is it really two hands on top of each other?"""
        self.buf.clear()
        edge_on = open_upright(hand) and abs(hand.palm_normal[0]) >= PRAY_SIDEWAYS
        latch = self.latch

        def near(centre, S):
            return d2(hand.center, centre) / (S or 1.0) <= PAIR_MERGE_DIST

        if latch and latch["name"] == "Pray" and edge_on and near(latch["center"], latch["S"]):
            self._remember(now, "Pray", {}, "latched", hand.center, latch["S"])
        elif (self.approach and edge_on and now - self.approach[0] <= PAIR_BRIDGE_SECONDS
                and near(self.approach[1], self.approach[2])):
            self._remember(now, "Pray", {}, "latched", hand.center, self.approach[2])
        elif not (latch and now - latch["time"] <= PAIR_BRIDGE_SECONDS
                  and near(latch["center"], latch["S"])):
            return None, {}, "rules"
        return self.latch["name"], self.latch["extra"], self.latch["source"]

    def update(self, infos, now):
        """Returns (name or None, extra, source)."""
        self.metrics = None
        if len(infos) == 2:
            return self._two(infos, now)
        if infos:
            return self._one(infos[0], now)
        self.buf.clear()
        latch = self.latch
        if latch and now - latch["time"] <= (PRAY_LOST_SECONDS if latch["name"] == "Pray"
                                             else PAIR_BRIDGE_SECONDS):
            return latch["name"], latch["extra"], latch["source"]
        self.latch = self.approach = None
        return None, {}, "rules"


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


# ---------------- Following hands from frame to frame ----------------
Point = namedtuple("Point", "x y z")


def palm_center(px):
    return (sum(px[i][0] for i in (0, 5, 9, 13, 17)) / 5,
            sum(px[i][1] for i in (0, 5, 9, 13, 17)) / 5)


def make_detection(label, score, screen_lm, world_lm, w, h):
    """One hand from MediaPipe. `hand` is the person's hand according to this frame alone."""
    if MIRROR_VIEW:
        hand = "Left" if label == "Right" else "Right"
    else:
        hand = label
    px = [(p.x * w, p.y * h) for p in screen_lm]
    return {"hand": hand, "score": score, "screen": screen_lm, "world": world_lm, "px": px,
            "center": palm_center(px), "size": hand_size_px(screen_lm, w, h) or 1.0}


def same_hand(a, b, limit=DUPLICATE_DIST):
    mean = sum(d2(p, q) for p, q in zip(a["px"], b["px"])) / len(a["px"])
    return mean < limit * max(a["size"], b["size"])


def unique_detections(detections):
    """Drop second sightings of the same hand (best score wins)."""
    unique = []
    for d in sorted(detections, key=lambda d: -d["score"]):
        if not any(same_hand(d, u) for u in unique):
            unique.append(d)
    return unique


class HandTracker:
    """Follows up to `limit` hands and decides which detection belongs to which."""
    def __init__(self, limit=NUM_HANDS):
        self.tracks = []
        self.limit = limit

    def update(self, detections, now, rescue=None):
        """
        Returns [(detection, track)], Left first. `rescue(track)` may return a detection for a
        recently seen hand that the full-frame pass missed.
        """
        unique = unique_detections(detections)
        self.tracks = [t for t in self.tracks if now - t.last_seen <= TRACK_TIMEOUT]

        options = sorted(
            (d2(d["center"], t.pos) / max(d["size"], t.size), di, ti)
            for di, d in enumerate(unique) for ti, t in enumerate(self.tracks))
        matched, used = {}, set()
        for jump, di, ti in options:
            if jump <= TRACK_MAX_JUMP and di not in matched and ti not in used:
                matched[di] = self.tracks[ti]
                used.add(ti)

        pairs = [(d, matched.get(di)) for di, d in enumerate(unique)][:self.limit]
        if rescue is not None:
            for ti, t in enumerate(self.tracks):
                if ti in used or len(pairs) >= self.limit or now - t.last_seen > RESCUE_SECONDS:
                    continue
                found = rescue(t)
                if found and not any(same_hand(found, d, 2 * DUPLICATE_DIST) for d, _ in pairs):
                    pairs.append((found, t))
                    used.add(ti)

        pairs = [(d, t or HandTrack()) for d, t in pairs]
        for d, t in pairs:
            t.vote_hand(d["hand"], d["score"])
            t.pos, t.size, t.last_seen = d["center"], d["size"], now

        # two hands at once can't both be Left (or Right): the surer one keeps its name
        if self.limit == 2 and len(pairs) == 2 and pairs[0][1].hand == pairs[1][1].hand:
            (da, a), (db, b) = pairs
            if min(abs(a.evidence), abs(b.evidence)) < 1.5 and abs(a.evidence - b.evidence) < 1.5:
                left, right = sorted((a, b), key=lambda t: t.pos[0])     # both new: use position
                if not MIRROR_VIEW:
                    left, right = right, left
                changes = ((left, "Left"), (right, "Right"))
            else:
                weak = b if abs(a.evidence) >= abs(b.evidence) else a
                changes = ((weak, "Left" if weak.hand == "Right" else "Right"),)
            for t, hand in changes:
                t.set_hand(hand)
                t.evidence = 1.0 if hand == "Right" else -1.0

        kept = [t for _, t in pairs]
        spare = [t for t in self.tracks if t not in kept]
        spare.sort(key=lambda t: -t.last_seen)
        self.tracks = kept + spare[:max(0, self.limit - len(kept))]
        return sorted(pairs, key=lambda p: p[1].hand)


class Rescuer:
    """Second look for a hand that just vanished, in a zoomed-in crop around where it was."""
    def __init__(self):
        self.model = vision.HandLandmarker.create_from_options(
            landmarker_options(vision.RunningMode.IMAGE))

    def find(self, rgb, track):
        h, w = rgb.shape[:2]
        side = int(min(max(RESCUE_ZOOM * track.size, RESCUE_MIN_CROP), w, h))
        x0 = int(max(0, min(w - side, track.pos[0] - side / 2)))
        y0 = int(max(0, min(h - side, track.pos[1] - side / 2)))
        crop = rgb[y0:y0 + side, x0:x0 + side].copy()
        results = self.model.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=crop))
        best = None
        for lm, world_lm, handedness in zip(results.hand_landmarks or [],
                                            results.hand_world_landmarks, results.handedness):
            screen = [Point((x0 + p.x * side) / w, (y0 + p.y * side) / h, p.z * side / w)
                      for p in lm]
            found = make_detection(handedness[0].category_name, handedness[0].score,
                                   screen, world_lm, w, h)
            backward = d2(found["center"], track.pos)
            if backward <= 2.0 * max(track.size, found["size"]) and (best is None or backward < best[0]):
                best = (backward, found)
        return best[1] if best else None

    def close(self):
        self.model.close()


# ---------------- Model, drawing ----------------
def landmarker_options(mode):
    return vision.HandLandmarkerOptions(
        base_options=mp_python.BaseOptions(model_asset_path=MODEL_PATH),
        running_mode=mode,
        num_hands=max(DETECT_HANDS, NUM_HANDS),
        min_hand_detection_confidence=DETECT_CONFIDENCE,
        min_hand_presence_confidence=PRESENCE_CONFIDENCE,
        min_tracking_confidence=TRACKING_CONFIDENCE,
    )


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
    armed = i.track.motion_state.armed
    lines.append(f"MOVE READY: {armed['gesture']}" if armed else "move: hold still to arm")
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
    """`seen` are the detections matching `infos`, in the same order."""
    h, w, _ = frame.shape
    for i, s in zip(infos, seen):
        draw_landmarks(frame, s["screen"])
        draw_arrow(frame, s["screen"], i.point_vector, (0, 200, 255))
        if not pair_name:
            draw_hand_label(frame, s["screen"], f'{i.hand}: {i.gesture or "?"}')

    pair_lines = []
    if pair_name or (len(infos) == 2):
        # (a latched pair keeps showing while only one hand is detected)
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


def draw_waiting(frame, seen, infos, recorder):
    """Preview while nobody is in control: just the hands, what they read as, and their size."""
    h = frame.shape[0]
    for i, d in zip(infos, seen):
        draw_landmarks(frame, d["screen"])
        draw_hand_label(frame, d["screen"], f'{i.hand}: {i.gesture or "?"}  size {i.size / h:.3f}')
    if recorder is not None:
        lines = recorder.lines()
        for k, (text, color) in enumerate(lines):
            put_text(frame, text, 10, h - 12 - 20 * (len(lines) - 1 - k), color, 0.5)


def draw_control(frame, engine, now):
    """The take-control banner, the zone, and a grey mark on hands that are being ignored."""
    h, w = frame.shape[:2]
    put_text(frame, engine.control_status(now), 10, h - 58,
             (0, 255, 0) if engine.owner else (0, 200, 255), 0.6)
    for d in engine.ignored:
        x, y = int(d["center"][0]), int(d["center"][1])
        cv2.circle(frame, (x, y), int(d["size"]), (150, 150, 150), 2)
        put_text(frame, "ignored", x - 28, y, (180, 180, 180), 0.45)
    if engine.spec is not None and engine.owner is None and CONTROL_ZONE != (0.0, 0.0, 1.0, 1.0):
        left, top, right, bottom = CONTROL_ZONE
        cv2.rectangle(frame, (int(left * w), int(top * h)), (int(right * w) - 1, int(bottom * h) - 1),
                      (0, 200, 255), 1)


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
    if not infos:
        return None
    return tuple(sum(i.motion[k] for i in infos) / len(infos) for k in ("vx", "vy", "vz"))


# ---------------- Who the camera listens to ----------------
ControlSpec = namedtuple("ControlSpec", "hand gesture direction movement")   # None = "any" / "held"


class ControlFile:
    """The "Take Control" entry of generalCommands.json, re-read when the file changes."""
    def __init__(self):
        here = os.path.dirname(os.path.abspath(__file__))
        self.paths = [os.environ.get("CONTROLS_FILE"), CONTROLS_FILE,
                      os.path.join(here, CONTROLS_FILE), os.path.join(here, "..", CONTROLS_FILE)]
        self.stamp = None
        self.checked = None
        self.value = None
        self.message = None

    def _say(self, message):
        if message != self.message:
            self.message = message
            print(f"[take control] {message}")

    def spec(self, now):
        """ControlSpec, or None when there is no usable entry."""
        if self.checked is not None and now - self.checked < 1.0:
            return self.value
        self.checked = now
        path = next((p for p in self.paths if p and os.path.isfile(p)), None)
        if path is None:
            self.value = self.stamp = None
            self._say(f"{CONTROLS_FILE} not found: filter OFF, anyone can control")
            return None
        try:
            stamp = (path, os.stat(path).st_mtime_ns)
            if stamp == self.stamp:
                return self.value
            with open(path, encoding="utf-8") as f:
                entries = [e for e in json.load(f) if isinstance(e, dict)]
        except (OSError, ValueError, TypeError) as e:
            self._say(f"could not read {path} ({e}); keeping the last setting")
            return self.value
        self.stamp = stamp
        self.value = self._parse(entries, path)
        return self.value

    def _parse(self, entries, path):
        def field(entry, key):
            text = str(entry.get(key) or "None").strip()
            return None if text.lower() == "none" else text

        mine = [e for e in entries
                if str(e.get("name", "")).strip().lower() in TAKE_CONTROL_NAMES]
        if not mine or not field(mine[0], "gesture"):
            self._say(f'no "Take Control" gesture in {path}: filter OFF, anyone can control')
            return None
        spec = ControlSpec(*(field(mine[0], k) for k in ControlSpec._fields))
        if spec.gesture not in RECORD_LABELS + ["Five"]:
            self._say(f'unknown gesture "{spec.gesture}": filter OFF, anyone can control')
            return None

        others = [e for e in entries if e is not mine[0]]
        try:
            with open(os.path.join(os.path.dirname(path) or ".", "presets.json"), encoding="utf-8") as f:
                others += [e for e in json.load(f) if isinstance(e, dict)]
        except (OSError, ValueError, TypeError):
            pass
        clashes = [str(e.get("name")) for e in others
                   if field(e, "gesture") == spec.gesture and field(e, "movement") == spec.movement
                   and (spec.hand is None or field(e, "hand") in (None, spec.hand))]
        shown = " ".join(x for x in (spec.hand, spec.gesture) if x)
        warning = f"; WARNING: also used by {', '.join(clashes)}, which will not work" if clashes else ""
        self._say(f"gesture is {shown}{warning}")
        return spec


def control_matches(spec, hand, gesture, direction):
    """Is this reading the take-control gesture? (`hand` is "Left", "Right" or "Both".)"""
    wanted = spec.gesture
    same = gesture == wanted or (wanted == "Five" and str(gesture).startswith("Five "))
    return (same and spec.hand in (None, hand)
            and (spec.direction is None or hand == "Both" or spec.direction == label_text(direction)))


def can_take_control(d, frame_w, frame_h):
    left, top, right, bottom = CONTROL_ZONE
    x, y = d["center"]
    return (d["size"] / frame_h >= CONTROL_MIN_HAND
            and left <= x / frame_w <= right and top <= y / frame_h <= bottom)


def owner_hands(detections, tracks, owner, now):
    """The (at most two) detections that belong to the person in control."""
    live = [t for t in tracks if now - t.last_seen <= TRACK_TIMEOUT]
    ranked = []
    for d in detections:
        jump = min((d2(d["center"], t.pos) / max(d["size"], t.size) for t in live
                    if 0.5 < d["size"] / (t.size or 1.0) < 2.0), default=None)
        if jump is not None and jump <= CONTROL_FOLLOW_DIST:
            ranked.append((0, jump, d))                    # a hand we are already following
            continue
        size = owner["size"]
        dx, dy = d["center"][0] - owner["x"], d["center"][1] - owner["y"]
        if (CONTROL_SIZE_RANGE[0] <= d["size"] / size <= CONTROL_SIZE_RANGE[1]
                and abs(dx) <= CONTROL_REACH_X * size and abs(dy) <= CONTROL_REACH_Y * size):
            ranked.append((1, math.hypot(dx, dy) / size, d))
    return [d for _, _, d in sorted(ranked, key=lambda r: r[:2])[:NUM_HANDS]]


def is_resting(info, owner):
    """A relaxed hand hanging well below where the owner is gesturing."""
    return (info.gesture in RELAXED_SHAPES and info.direction == "down"
            and info.center[1] - owner["y"] > REST_BELOW * owner["size"])


# ---------------- Everything that happens after detection ----------------
class GestureEngine:
    """
    Takes the hands found in one frame and decides when to call on_trigger / on_motion.
    It does not touch the camera or the screen.
    """
    def __init__(self, on_trigger, on_motion=None, classifier=None, controls=None, on_control=None):
        self.on_trigger, self.on_motion, self.classifier = on_trigger, on_motion, classifier
        self.controls, self.on_control = controls, on_control
        self.spec = None               # the take-control gesture, None = filter off
        self.owner = None              # {"x", "y", "size", "seen", "active"} of who is in control
        self.recording = False         # recording samples: no filter, and nothing is triggered
        self.now = 0.0                 # time of the frame being processed
        self.ignored = []              # detections that were left out of this frame
        self.watch = HandTracker(DETECT_HANDS)     # everybody's hands, while nobody is in control
        self.watch_pairs = PairTracker(classifier)
        self.taking = None             # {"who", "since", "seen"} take / release hold building up
        self.wait_release = False      # the control gesture must go away before it counts again
        self.wait_since = None
        self._reset_readers()
        self.busy = threading.Event()  # set while an action (speech etc.) is running

    def _reset_readers(self):
        """Forget everything about the hands being read (not who is in control)."""
        self.tracker = HandTracker()
        self.pairs = PairTracker(self.classifier)
        self.pair_name_prev, self.pair_since = None, 0.0
        self.pair_motion_state = MotionState()
        self.pending_moves = {}        # hand -> (time, entry) waiting for the other hand
        self.candidate = None          # signature currently being held
        self.hold_start = 0.0
        self.differs_since = None
        self.last_triggered = None     # must be released before it can fire again
        self.release_start = None

    def launch(self, callback, info):
        if self.recording:
            return
        if self.owner:
            self.owner["active"] = self.now      # a command: the owner is not idle
        self.busy.set()   # set BEFORE the thread starts so nothing can sneak in between

        def worker():
            try:
                callback(info)
            finally:
                self.busy.clear()
        threading.Thread(target=worker, daemon=True).start()

    # ---------------- Taking and releasing control ----------------
    def _tell(self, in_control):
        if self.on_control:
            threading.Thread(target=self.on_control, args=(in_control,), daemon=True).start()

    def _grant(self, infos, now, pairs=None):
        n = len(infos)
        self.owner = {"x": sum(i.center[0] for i in infos) / n, "y": sum(i.center[1] for i in infos) / n,
                      "size": sum(i.size for i in infos) / n, "seen": now, "active": now}
        self._reset_readers()
        if pairs is not None:
            self.pairs = pairs       # still knows that pressed-together hands look like one
        self.tracker.tracks = [i.track for i in infos]       # keep following these very hands
        for i in infos:
            i.track.motion_state = MotionState()
        self.taking, self.wait_release, self.wait_since = None, True, None
        self._tell(True)

    def release_control(self):
        if self.owner is None:
            return
        self.owner = None
        self._reset_readers()
        self.watch = HandTracker(DETECT_HANDS)
        self.watch_pairs = PairTracker(self.classifier)
        self.taking, self.wait_since = None, None
        self._tell(False)

    def _control_hold(self, matches, now):
        """
        matches: [(who, infos)] currently making the control gesture. Returns the infos once one
        of them has held it long enough.
        """
        if self.wait_release:
            if matches:
                self.wait_since = None
            else:
                self.wait_since = self.wait_since or now
                if now - self.wait_since >= RELEASE_SECONDS:
                    self.wait_release, self.wait_since = False, None
            return None
        current = next((m for m in matches if self.taking and m[0] == self.taking["who"]), None)
        if current:
            self.taking["seen"] = now
            if any(i.motion["speed"] >= HOLD_STILL_SPEED for i in current[1]):
                self.taking["since"] = now
            elif now - self.taking["since"] >= TAKE_CONTROL_SECONDS:
                self.taking = None
                return current[1]
        elif not self.taking or now - self.taking["seen"] > (
                # pressed-together hands can go undetected for longer than a misreading lasts
                PRAY_LOST_SECONDS if self.taking["who"] == "Both" else TAKE_FLICKER_SECONDS):
            self.taking = {"who": matches[0][0], "since": now, "seen": now} if matches else None
        return None

    def _wait_for_control(self, detections, frame_w, frame_h, now, rescue):
        """Nobody is in control: look only for the take-control gesture."""
        spec = self.spec
        eligible = [d for d in detections if can_take_control(d, frame_w, frame_h)]
        pairs = self.watch.update(eligible, now, rescue)
        seen = [d for d, _ in pairs]
        self.ignored = [d for d in detections if not any(d is e for e in eligible)]
        infos = [analyze_hand(d["screen"], d["world"], frame_w, frame_h, t, now, self.classifier)
                 for d, t in pairs]

        matches, moved_by = [], None
        if spec.hand == "Both" or spec.gesture in PAIR_LABELS:
            two = sorted(infos, key=lambda i: -i.size)[:2]        # the two nearest hands
            if len(two) == 2 and two[0].size > CONTROL_SIZE_RANGE[1] * two[1].size:
                two = two[:1]
            two.sort(key=lambda i: i.hand)
            name, _, _ = self.watch_pairs.update(two, now)
            if two and control_matches(spec, "Both", name, None):
                if spec.movement is None:
                    matches = [("Both", two)]
                else:
                    moved = self.pair_motion_state.update(
                        now, name, True, average_motion(two), {"gesture": name})
                    if moved and label_text(moved[1]) == spec.movement:
                        moved_by = two
        else:
            for i in infos:
                if spec.movement is None:
                    if control_matches(spec, i.hand, i.gesture, i.direction):
                        matches.append((i.track, [i]))
                    continue
                moved = i.track.motion_state.update(
                    now, i.gesture, i.gesture_age >= MOTION_GESTURE_STABLE,
                    (i.motion["vx"], i.motion["vy"], i.motion["vz"]),
                    {"gesture": i.gesture, "direction": i.direction})
                if (moved and label_text(moved[1]) == spec.movement
                        and control_matches(spec, i.hand, moved[0]["gesture"], moved[0]["direction"])):
                    moved_by = [i]

        if spec.movement is None:
            granted = self._control_hold(matches, now)
        else:
            granted, self.wait_release = moved_by, False
        if granted:
            self._grant(granted, now, self.watch_pairs if spec.hand == "Both" else None)
            self.watch_pairs = PairTracker(self.classifier)
        return seen, infos, (None, {}, "rules", None)

    def control_status(self, now):
        """One line for the preview window."""
        if self.recording:
            return "RECORDING: take-control filter paused, nothing is triggered"
        if self.spec is None:
            return "TAKE CONTROL NOT SET UP: anyone can control"
        wanted = " ".join(x for x in (self.spec.hand, self.spec.gesture, self.spec.movement) if x)
        if self.owner is None:
            held = f"  {min(now - self.taking['since'], TAKE_CONTROL_SECONDS):.1f}s" if self.taking else ""
            return f"NOBODY IN CONTROL: show {wanted}{held}"
        text = f"IN CONTROL  ({wanted} to release)"
        gone = now - self.owner["seen"]
        idle_left = CONTROL_IDLE_TIMEOUT - (now - self.owner["active"])
        if gone > 1.0:
            text += f"  no hands: releasing in {max(0.0, CONTROL_TIMEOUT - gone):.0f}s"
        elif CONTROL_IDLE_TIMEOUT and idle_left < 10:
            text += f"  no commands: releasing in {max(0.0, idle_left):.0f}s"
        return text

    # ---------------- One frame ----------------
    def step(self, detections, frame_w, frame_h, now, rescue=None):
        """Process one frame. Returns what the preview needs to draw it."""
        spec = self.controls.spec(now) if (self.controls and TAKE_CONTROL_ENABLED) else None
        if spec != self.spec:
            self.release_control()
            self.spec, self.taking, self.wait_release = spec, None, False
        detections = unique_detections(detections)
        self.ignored = []
        filtering = spec is not None and not self.recording
        self.now = now

        if filtering and self.owner:
            if self.busy.is_set():
                self.owner["active"] = now
            idle = CONTROL_IDLE_TIMEOUT and now - self.owner["active"] > CONTROL_IDLE_TIMEOUT
            if idle or now - self.owner["seen"] > CONTROL_TIMEOUT:
                self.release_control()
        if filtering and self.owner is None:
            return self._wait_for_control(detections, frame_w, frame_h, now, rescue)

        if filtering:
            chosen = owner_hands(detections, self.tracker.tracks, self.owner, now)
        else:
            chosen = sorted(detections, key=lambda d: -d["size"])[:NUM_HANDS]    # the nearest two
        self.ignored = [d for d in detections if not any(d is c for c in chosen)]

        pairs = self.tracker.update(chosen, now, rescue)
        seen = [d for d, _ in pairs]
        infos = []
        for d, track in pairs:
            info = analyze_hand(d["screen"], d["world"], frame_w, frame_h, track, now, self.classifier)
            infos.append(info)

        pair_name, pair_extra, pair_source = self.pairs.update(infos, now)
        if pair_name != self.pair_name_prev:
            self.pair_name_prev, self.pair_since = pair_name, now
        pair_vel = average_motion(infos) if (len(infos) == 2 or pair_name) else None
        pair_motion = motion_dict(*pair_vel) if pair_vel else None
        shown = (pair_name, pair_extra, pair_source, pair_motion)

        active = infos
        if filtering:
            active = [i for i in infos if pair_name or not is_resting(i, self.owner)]
            self._follow_owner(active, now)

        if pair_name:
            found, directions = {"Both": pair_name}, {"Both": None}
        elif len(infos) == 2 and hands_touching(*infos):
            found, directions = {}, {}       # forming a two-handed gesture: not two one-handed ones
        else:
            found = {i.hand: i.gesture for i in active if i.gesture}
            directions = {i.hand: (None if i.gesture in ORIENTATION_GESTURES else i.direction)
                          for i in active if i.gesture}

        reserved = False          # is the take-control gesture being shown right now?
        if filtering and spec.movement is None:
            if pair_name:
                matches = [("Both", infos)] if control_matches(spec, "Both", pair_name, None) else []
            else:
                matches = [(i.track, [i]) for i in active
                           if i.hand in found and control_matches(spec, i.hand, i.gesture, i.direction)]
            reserved = bool(matches)
            if self._control_hold(matches, now):
                self.release_control()
                self.wait_release = True
                return seen, infos, shown
        if reserved:
            found, directions = {}, {}
            self.pending_moves.clear()

        self._holds(active, found, directions, shown, now)
        if (self.on_motion is not None or (filtering and spec.movement)) and not reserved:
            self._moves(active, shown, pair_vel, now)

        return seen, infos, shown

    def _follow_owner(self, active, now):
        """The owner can walk around: move the remembered spot slowly after their hands."""
        if not active:
            return
        owner = self.owner
        blend = 1.0 - math.exp(-min(now - owner["seen"], 0.5) / 2.0)
        n = len(active)
        for key, value in (("x", sum(i.center[0] for i in active) / n),
                           ("y", sum(i.center[1] for i in active) / n),
                           ("size", sum(i.size for i in active) / n)):
            owner[key] += blend * (value - owner[key])
        owner["seen"] = now

    # ---------------- Trigger state machine ----------------
    def _holds(self, infos, found, directions, shown, now):
        pair_name, pair_extra, pair_source, pair_motion = shown
        # A travelling hand is not being "held"; the other hand's hold carries on without it
        travelling = set()
        if HOLD_REQUIRES_STILL:
            motions = {"Both": pair_motion} if pair_name else {i.hand: i.motion for i in infos}
            travelling = {k for k, m in motions.items()
                          if m and (m["speed"] >= HOLD_STILL_SPEED or m["direction"] != "still")}

        # One hashable value the state machine can compare; None = nothing seen
        def still_part(items):
            return tuple(item for item in items if item[0] not in travelling) or None

        signature = still_part(sorted(
            ((k, v, directions[k] if TRIGGER_ON_DIRECTION_CHANGE else None)
             for k, v in found.items()),
            key=lambda item: item[0]))

        if self.busy.is_set():
            # 1. An action is running: ignore all gestures until it finishes
            self.candidate = None

        elif self.last_triggered is not None:
            # 2. Action finished: wait for the hands to drop or change,
            #    so holding the same gesture doesn't fire it again
            if signature == still_part(self.last_triggered):
                self.release_start = None
            else:
                self.release_start = self.release_start or now
                if now - self.release_start >= RELEASE_SECONDS:
                    self.last_triggered = self.release_start = None

        else:
            if signature != self.candidate:
                # a short blip does not throw away the hold that is building up
                self.differs_since = self.differs_since or now
                if self.candidate is None or now - self.differs_since >= HOLD_FLICKER_SECONDS:
                    self.candidate, self.hold_start, self.differs_since = signature, now, None
                return
            self.differs_since = None
            if self.candidate is None:
                return
            if infos and now - self.hold_start >= HOLD_SECONDS:
                self.last_triggered, self.candidate = self.candidate, None
                self.launch(self.on_trigger, build_flat(
                    infos, pair_name, pair_extra, pair_source, pair_motion, "hold",
                    {k for k, _, _ in self.last_triggered}))

    # ---------------- Motion events ----------------
    def _moved_to_release(self, hand, gesture, direction, label):
        """If the take-control gesture is a movement, doing it again gives up control."""
        spec = self.spec
        if (not self.owner or self.recording or spec.movement != label_text(label)
                or not control_matches(spec, hand, gesture, direction)):
            return False
        self.release_control()
        return True

    def _moves(self, infos, shown, pair_vel, now):
        pair_name, pair_extra, pair_source, pair_motion = shown
        if pair_name:
            self.pending_moves.clear()
            for i in infos:             # what one hand was doing before no longer counts
                i.track.motion_state = MotionState()
            if not pair_vel:
                return
            moved = self.pair_motion_state.update(
                now, pair_name, now - self.pair_since >= MOTION_GESTURE_STABLE,
                pair_vel, {"gesture": pair_name})
            if moved and self._moved_to_release("Both", pair_name, None, moved[1]):
                return
            if moved and self.on_motion and not self.busy.is_set():
                self.launch(self.on_motion, build_flat(infos, pair_name, pair_extra, pair_source,
                                                       pair_motion, "move", {"Both"}, movement=moved[1]))
            return
        if not infos:
            self.pending_moves.clear()
        if len(infos) == 2 and hands_touching(*infos):
            return

        for i in infos:
            shape = i.gesture if (i.gesture or MOTION_REQUIRES_GESTURE) else "(none)"
            snapshot = {"gesture": shape, "palm": i.palm, "direction": i.direction}
            moved = i.track.motion_state.update(
                now, shape, i.gesture_age >= MOTION_GESTURE_STABLE,
                (i.motion["vx"], i.motion["vy"], i.motion["vz"]), snapshot)
            if moved:
                held, label = moved
                if self._moved_to_release(i.hand, held["gesture"], held["direction"], label):
                    return
                entry = hand_entry(i, "move", label)
                # report what was held when the movement started, not the blurred mid-air reading
                entry.update(gesture=None if held["gesture"] == "(none)" else held["gesture"],
                             palm=label_text(held["palm"]), direction=label_text(held["direction"]))
                self.pending_moves[i.hand] = (now, entry)

        if not self.pending_moves:
            return
        waiting_for_other = any(
            i.hand not in self.pending_moves and i.track.motion_state.armed for i in infos)
        oldest = min(t for t, _ in self.pending_moves.values())
        if waiting_for_other and now - oldest < MOTION_JOIN_SECONDS:
            return
        if self.on_motion and not self.busy.is_set():
            self.launch(self.on_motion, {hand: e for hand, (_, e) in sorted(self.pending_moves.items())})
        self.pending_moves.clear()


def open_camera():
    camera = cv2.VideoCapture(CAMERA_INDEX, CAMERA_BACKEND)
    if not camera.isOpened():
        return None
    camera.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))  # needed for 30 fps at 720p
    camera.set(cv2.CAP_PROP_FRAME_WIDTH, CAMERA_WIDTH)
    camera.set(cv2.CAP_PROP_FRAME_HEIGHT, CAMERA_HEIGHT)
    camera.set(cv2.CAP_PROP_BUFFERSIZE, 1)                            # newest frame, less lag
    print(f"Camera: {int(camera.get(cv2.CAP_PROP_FRAME_WIDTH))} x "
          f"{int(camera.get(cv2.CAP_PROP_FRAME_HEIGHT))}")
    return camera


def run(on_trigger, stop_event=None, on_motion=None, on_control=None):
    """
    Run the camera loop.

    on_trigger(info) - a gesture was held long enough (info["event"] == "hold").
    on_motion(info)  - optional; a recognised gesture was moved (info["event"] == "move");
                       the entry's "movement" says which way.
    on_control(bool) - optional; control was taken (True) or released (False).
    `info` is one flat dictionary, see build_flat().
    """
    classifier = GestureClassifier(CLASSIFIER_FILE) if GestureClassifier is not None else None
    recorder = Recorder(classifier) if (classifier is not None and SHOW_PREVIEW) else None
    engine = GestureEngine(on_trigger, on_motion, classifier, ControlFile(), on_control)

    camera = open_camera()
    if camera is None:
        print("Error: Could not access the camera.")
        return

    ensure_model()
    hands_model = vision.HandLandmarker.create_from_options(
        landmarker_options(vision.RunningMode.VIDEO))
    rescuer = Rescuer() if RESCUE_SECONDS > 0 else None
    start_time = time.monotonic()
    timestamp_ms = -1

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
            # MediaPipe needs timestamps that always increase
            timestamp_ms = max(timestamp_ms + 1, int((time.monotonic() - start_time) * 1000))
            results = hands_model.detect_for_video(mp_image, timestamp_ms)
            now = time.monotonic()

            detections = [
                make_detection(handedness[0].category_name, handedness[0].score,
                               screen_lm, world_lm, frame_w, frame_h)
                for screen_lm, world_lm, handedness in zip(
                    results.hand_landmarks or [], results.hand_world_landmarks, results.handedness)
            ]
            rescue = (lambda track: rescuer.find(rgb_frame, track)) if rescuer else None
            engine.recording = recorder is not None and recorder.recording
            seen, infos, shown = engine.step(detections, frame_w, frame_h, now, rescue)

            if recorder is not None:
                recorder.step(infos, now)

            if SHOW_PREVIEW:
                pair_name, _, pair_source, pair_motion = shown
                if engine.spec is not None and engine.owner is None and not engine.recording:
                    draw_waiting(frame, seen, infos, recorder)
                else:
                    draw_debug(frame, seen, infos, pair_name, engine.pairs.metrics, pair_motion,
                               pair_source, recorder)
                draw_control(frame, engine, now)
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
        if rescuer is not None:
            rescuer.close()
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
