"""
Voice AI side: what each gesture DOES when it triggers.

This module never touches the camera. gesture_recognition.py calls
handle_gesture(name) with one of the gesture names it knows about.
Gesture names here must match the keys in GESTURES in gesture_recognition.py.
"""

from tts import speak


def preset_1():
    speak("Moving Platform 1 Up.")

def preset_2():
    speak("Moving Platform 2 Up.")

def preset_3():
    speak("Moving Platform 3 Up.")

def preset_4():
    speak("Preset four activated.")
     
def preset_5():
    speak("Preset five activated.")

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


def handle_gesture(name):
    """Called by gesture recognition when a gesture triggers."""
    action = ACTIONS.get(name)
    if action:
        action()
    else:
        print(f"No voice action for gesture: {name}")


if __name__ == "__main__":
    # Test the voice side alone (no camera): type a gesture name.
    while True:
        name = input("Gesture name (blank to quit): ").strip()
        if not name:
            break
        handle_gesture(name)
