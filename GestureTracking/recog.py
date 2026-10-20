"""
Hand gesture presets - ported to Python 3.12 / MediaPipe Tasks API.

Newer MediaPipe versions (1.x) removed the old `mp.solutions.hands` API,
so this version uses `HandLandmarker` from the Tasks API instead.
All gesture functions and preset logic are unchanged.

Setup:
    py -3.12 -m pip install mediapipe opencv-contrib-python
Run:
    py -3.12 recog_312.py
"""

import cv2
import mediapipe as mp
import time
import math
import os
import urllib.request

from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision

MODEL_PATH = "hand_landmarker.task"
MODEL_URL = (
    "https://storage.googleapis.com/mediapipe-models/hand_landmarker/"
    "hand_landmarker/float16/latest/hand_landmarker.task"
)

# Replaces mp_hands.HAND_CONNECTIONS for drawing
HAND_CONNECTIONS = [
    (0, 1), (1, 2), (2, 3), (3, 4),          # thumb
    (0, 5), (5, 6), (6, 7), (7, 8),          # index
    (5, 9), (9, 10), (10, 11), (11, 12),     # middle
    (9, 13), (13, 14), (14, 15), (15, 16),   # ring
    (13, 17), (17, 18), (18, 19), (19, 20),  # pinky
    (0, 17),                                 # palm base
]


class HandLandmarks:
    """Small wrapper so the new API's landmark list still works with
    `hand_landmarks.landmark[i]`, like the old API. This lets every
    gesture function below stay exactly the same."""
    def __init__(self, landmark_list):
        self.landmark = landmark_list


def ensure_model():
    if not os.path.exists(MODEL_PATH):
        print("Downloading hand landmark model...")
        urllib.request.urlretrieve(MODEL_URL, MODEL_PATH)
        print("Done.")


def draw_landmarks(frame, hand_landmarks):
    """Replaces mp_draw.draw_landmarks (same look: red dots, green lines)."""
    h, w, _ = frame.shape
    pts = [(int(lm.x * w), int(lm.y * h)) for lm in hand_landmarks.landmark]
    for a, b in HAND_CONNECTIONS:
        cv2.line(frame, pts[a], pts[b], (0, 255, 0), 2)
    for p in pts:
        cv2.circle(frame, p, 4, (0, 0, 255), -1)


def all_five(hand_landmarks,dist):
    finger_tips = [4, 8, 12, 16, 20]
    palm = hand_landmarks.landmark[0]
    distances = [
        math.sqrt((hand_landmarks.landmark[tip].x - palm.x) ** 2 +
                  (hand_landmarks.landmark[tip].y - palm.y) ** 2 +
                  (hand_landmarks.landmark[tip].z - palm.z) ** 2) 
        
        for tip in finger_tips
    ]
    open_palm_threshold = 0.20
    return all(distance > open_palm_threshold for distance in distances)

# def is_good_gesture(hand_landmarks):
#     thumb_tip = hand_landmarks.landmark[4]
#     thumb_mcp = hand_landmarks.landmark[2]
#     other_fingers = [8, 12, 16, 20]
#     is_thumb_up = thumb_tip.y < thumb_mcp.y
#     palm = hand_landmarks.ladistancesndmark[0]
#     curled_threshold = 0.5
#     are_fingers_curled = all(
#         math.sqrt((hand_landmarks.landmark[tip].x - palm.x) ** 2 +
#                   (hand_landmarks.landmark[tip].y - palm.y) ** 2 +
#                   (hand_landmarks.landmark[tip].z - palm.z) ** 2) < curled_threshold
#         for tip in other_fingers
#     )
#     return is_thumb_up and are_fingers_curled



# def is_bad_gesture(hand_landmarks):
#     thumb_tip = hand_landmarks.landmark[4]
#     thumb_mcp = hand_landmarks.landmark[2]
#     other_fingers = [8, 12, 16, 20]
#     is_thumb_down = thumb_tip.y > thumb_mcp.y
#     palm = hand_landmarks.landmark[0]
#     curled_threshold = 0.5
#     are_fingers_curled = all(
#         math.sqrt((hand_landmarks.landmark[tip].x - palm.x) ** 2 +
#                   (hand_landmarks.landmark[tip].y - palm.y) ** 2 +
#                   (hand_landmarks.landmark[tip].z - palm.z) ** 2) < curled_threshold
#         for tip in other_fingers
#     )
#     return is_thumb_down and are_fingers_curled

def is_only_one_gesture(hand_landmarks,dist):
    palm = hand_landmarks.landmark[0]
    extended_threshold = 0.20
    curled_threshold = 0.20

    index_tip = hand_landmarks.landmark[8]
    index_dist = math.sqrt((index_tip.x - palm.x) ** 2 +
                            (index_tip.y - palm.y) ** 2 +
                            (index_tip.z - palm.z) ** 2)
    
    other_fingers = [4,12,16,20]  # thumb, middle, ring, pinky
    others_curled = all(
        math.sqrt((hand_landmarks.landmark[tip].x - palm.x) ** 2 +
                   (hand_landmarks.landmark[tip].y - palm.y) ** 2 +
                   (hand_landmarks.landmark[tip].z - palm.z) ** 2) < curled_threshold
        for tip in other_fingers
    )

    return index_dist > extended_threshold and others_curled

def wreck_em(hand_landmarks, dist):
    palm = hand_landmarks.landmark[0]
    extended_threshold = 0.20
    curled_threshold = 0.20

    index_tip = hand_landmarks.landmark[8]
    thumb_tip = hand_landmarks.landmark[4]
    index_dist = math.sqrt((index_tip.x - palm.x) ** 2 +
                                (index_tip.y - palm.y) ** 2 +
                                (index_tip.z - palm.z) ** 2)
    thumb_dist = math.sqrt((thumb_tip.x - palm.x) ** 2 +
                                    (thumb_tip.y - palm.y) ** 2 +
                                    (thumb_tip.z - palm.z) ** 2)
    index_ratio = index_dist / dist 
    thumb_ratio = thumb_dist / dist
    
    other_fingers = [12,16,20] # middle, ring, pinky
    others_curled = all(
            math.sqrt((hand_landmarks.landmark[tip].x - palm.x) ** 2 +
                       (hand_landmarks.landmark[tip].y - palm.y) ** 2 +
                       (hand_landmarks.landmark[tip].z - palm.z) ** 2) < curled_threshold
            for tip in other_fingers
        )
    return index_dist > extended_threshold and thumb_dist > extended_threshold and others_curled


def is_only_two_gesture(hand_landmarks,dist):
    palm = hand_landmarks.landmark[0]
    extended_threshold = 0.18
    curled_threshold = 0.20

    index_tip = hand_landmarks.landmark[8]
    middle_tip = hand_landmarks.landmark[12]
    index_dist = math.sqrt((index_tip.x - palm.x) ** 2 +
                            (index_tip.y - palm.y) ** 2 +
                            (index_tip.z - palm.z) ** 2)
    middle_dist = math.sqrt((middle_tip.x - palm.x) ** 2 +
                                (middle_tip.y - palm.y) ** 2 +
                                (middle_tip.z - palm.z) ** 2)

    other_fingers = [4, 16, 20]  # thumb ring, pinky
    others_curled = all(
        math.sqrt((hand_landmarks.landmark[tip].x - palm.x) ** 2 +
                   (hand_landmarks.landmark[tip].y - palm.y) ** 2 +
                   (hand_landmarks.landmark[tip].z - palm.z) ** 2) < curled_threshold
        for tip in other_fingers
    )

    return index_dist > extended_threshold and middle_dist > extended_threshold and others_curled

def is_only_three_gesture(hand_landmarks, dist):
    palm = hand_landmarks.landmark[0]
    extended_threshold = 0.2
    curled_threshold = 0.2

    index_tip = hand_landmarks.landmark[8]
    middle_tip = hand_landmarks.landmark[12]
    ring_tip = hand_landmarks.landmark[16]
    index_dist = math.sqrt((index_tip.x - palm.x) ** 2 +
                            (index_tip.y - palm.y) ** 2 +
                            (index_tip.z - palm.z) ** 2)
    middle_dist = math.sqrt((middle_tip.x - palm.x) ** 2 +
                                (middle_tip.y - palm.y) ** 2 +
                                (middle_tip.z - palm.z) ** 2)
    ring_dist = math.sqrt((ring_tip.x - palm.x) ** 2 +
                                    (ring_tip.y - palm.y) ** 2 +
                                    (ring_tip.z - palm.z) ** 2)

    index_ratio = index_dist / dist
    middle_ratio = middle_dist / dist
    ring_ratio = ring_dist / dist    

    other_fingers = [4, 20] # thumb pinky
    others_curled = all(
       math.sqrt((hand_landmarks.landmark[tip].x - palm.x) ** 2 +
                   (hand_landmarks.landmark[tip].y - palm.y) ** 2 +
                   (hand_landmarks.landmark[tip].z - palm.z) ** 2) < curled_threshold
        for tip in other_fingers
    )

    return index_dist > extended_threshold and middle_dist > extended_threshold and ring_dist > extended_threshold and others_curled

def is_only_four_gesture(hand_landmarks, dist):
    palm = hand_landmarks.landmark[0]
    extended_threshold = 0.20
    curled_threshold = 0.20

    index_tip = hand_landmarks.landmark[8]
    middle_tip = hand_landmarks.landmark[12]
    ring_tip = hand_landmarks.landmark[16]
    pinky_tip = hand_landmarks.landmark[20]
    index_dist = math.sqrt((index_tip.x - palm.x) ** 2 +
                            (index_tip.y - palm.y) ** 2 +
                            (index_tip.z - palm.z) ** 2)
    middle_dist = math.sqrt((middle_tip.x - palm.x) ** 2 +
                                (middle_tip.y - palm.y) ** 2 +
                                (middle_tip.z - palm.z) ** 2)
    ring_dist = math.sqrt((ring_tip.x - palm.x) ** 2 +
                                    (ring_tip.y - palm.y) ** 2 +
                                    (ring_tip.z - palm.z) ** 2)
    pinky_dist = math.sqrt((pinky_tip.x - palm.x) ** 2 +
                                        (pinky_tip.y - palm.y) ** 2 +
                                        (pinky_tip.z - palm.z) ** 2)
    index_ratio = index_dist / dist
    middle_ratio = middle_dist / dist
    ring_ratio = ring_dist / dist    
    pinky_ratio = pinky_dist / dist
    

    other_fingers = [4] # thumb
    others_curled = all(
        math.sqrt((hand_landmarks.landmark[tip].x - palm.x) ** 2 +
                   (hand_landmarks.landmark[tip].y - palm.y) ** 2 +
                   (hand_landmarks.landmark[tip].z - palm.z) ** 2) < curled_threshold
        for tip in other_fingers
    )

    return index_dist > extended_threshold and middle_dist > extended_threshold and ring_dist > extended_threshold and pinky_dist > extended_threshold and others_curled


def main():
    
    five = 0
    four = 0
    three = 0 
    two = 0 
    one = 0 
    ttu = 0
    i = 0
    camera = cv2.VideoCapture(0)
    if not camera.isOpened():
        print("Error: Could not access the camera.")
        return
    
    # Set resolution to 1280x720
    camera.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
    camera.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
    
    # --- New Tasks API setup (replaces mp.solutions.hands.Hands) ---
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

    # FPS calculation
    fps = 0.0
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
        i = i + 1      

        if results.hand_landmarks:
            for landmark_list in results.hand_landmarks:
                hand_landmarks = HandLandmarks(landmark_list)
                draw_landmarks(frame, hand_landmarks)

                palm = hand_landmarks.landmark[0]
                m_joint = hand_landmarks.landmark [9]
                d = math.sqrt((m_joint.x - palm.x) ** 2 +
                           (m_joint.y - palm.y) ** 2 +
                           (m_joint.z - palm.z) ** 2)

                ratios = [
                    math.sqrt((hand_landmarks.landmark[tip].x - palm.x) ** 2 +
                            (hand_landmarks.landmark[tip].y - palm.y) ** 2 +
                            (hand_landmarks.landmark[tip].z - palm.z) ** 2) / d
                    for tip in [4, 8, 12, 16, 20]
                ]
                print("Ratios:", [f"{r:.2f}" for r in ratios])

                # Detect gestures
                if all_five(hand_landmarks,d):
                    cv2.putText(frame, "Five", (10, 200), cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 0, 0), 2)
                    five = five + 1
                    four = three = two = one = ttu = 0
                elif is_only_one_gesture(hand_landmarks,d):
                    cv2.putText(frame, "One", (10, 200), cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 0, 0), 2)
                    one = one + 1
                    five = four = three = two = ttu = 0
                elif is_only_two_gesture(hand_landmarks,d):
                    cv2.putText(frame, "Two", (10, 200), cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 0, 0), 2)
                    two = two + 1
                    five = four = three = one = ttu = 0
                elif is_only_three_gesture(hand_landmarks,d):
                    cv2.putText(frame, "Three", (10, 200), cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 0, 0), 2)
                    three = three + 1
                    five = four = two = one = ttu = 0
                elif is_only_four_gesture(hand_landmarks,d):
                    cv2.putText(frame, "Four", (10, 200), cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 0, 0), 2)
                    four = four + 1
                    five = three = two = one = ttu = 0
                elif wreck_em(hand_landmarks,d):
                    cv2.putText(frame, "Wreck 'Em", (10, 200), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 225), 2)
                    ttu = ttu + 1
                    five = four = three = two = one = 0

        print ("Five = ",five,"Four = ",four, "Three = ",three,"Two = ",two, "One = ",one,"TTU = ",ttu)

        if five == 20:
            print("Preset 5 initiated")
            five = four = three = two = one = ttu = 0
            i = 0
        elif four == 20:
            print("Preset 4 initiated")
            five = four = three = two = one = ttu = 0
            i = 0
        elif three == 20:
            print("Preset 3 initiated")
            five = four = three = two = one = ttu = 0
            i = 0
        elif two == 20:
            print("Preset 2 initiated")
            five = four = three = two = one = ttu = 0
            i = 0
        elif one == 20:
            print("Preset 1 initiated")
            five = four = three = two = one = ttu = 0
            i = 0
        elif ttu == 20:
            print("Wreck 'Em!")
            five = four = three = two = one = ttu = 0
            i = 0
        elif i >= 60:
            print("Command not recognized in time...trying again")
            five = four = three = two = one = ttu = 0
            i = 0        
                        
        # Display FPS
        curr_time = time.time()
        fps = 1.0 / (curr_time - prev_time)
        prev_time = curr_time
        fps_text = f"FPS: {fps:.2f}"
        cv2.putText(frame, fps_text, (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)

        cv2.imshow("Gesture Recognition", frame)
        if cv2.waitKey(1) & 0xFF == ord('q'):
            break

    hands.close()
    camera.release()
    cv2.destroyAllWindows()

if __name__ == "__main__":
    main()