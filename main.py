import os, sys, threading
from datetime import datetime
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuickControls2 import QQuickStyle
from GestureTracking import gesture_recognition
from VoiceAssistant.voice_assistant import VoiceAssistant
from controller import DeskController

class Service:
    def __init__(self):
        self._stop = threading.Event()
        self._thread = None

    def start(self):
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()

class GestureRecognitionService(Service):
    def __init__(self, controller):
        super().__init__()
        self._controller = controller

    def _run(self):
        gesture_recognition.run(
            on_trigger=self._controller.handleGesture, 
            on_motion=self._controller.handleGesture,
            on_control=self._controller.announceControl,
            stop_event=self._stop,
        )

class AssistantService(Service):
    def __init__(self, controller):
        super().__init__()
        self.voice = VoiceAssistant(get_state=controller.getStates)
        self.voice.commandRecognized.connect(controller.handleCommand)

    def start(self):
        self.voice.start()

    def stop(self):
        self.voice.stop()

def loadGestures():
    gestures = []
    for g in gesture_recognition.RECORD_LABELS:
        gestures.append(g)
    return gestures

def main():
    app = QGuiApplication(sys.argv)
    app.setOrganizationName("MicroProjectLab")
    app.setApplicationName("DeskUI")

    # Controller Setup
    motors = None
    gestures = loadGestures()
    controller = DeskController(motors, gestures)

    # Service Setup
    gestureRecognition = GestureRecognitionService(controller)
    assistant = AssistantService(controller)

    controller.cameraOnline.connect(lambda on: gestureRecognition.start() if on else gestureRecognition.stop())
    controller.micOnline.connect(lambda on: assistant.start() if on else assistant.stop())
    controller.assistantOnline.connect(assistant.voice.set_vocalize)
    controller.announceRequested.connect(assistant.voice.announce)

    # Shutdown
    app.aboutToQuit.connect(lambda: [gestureRecognition.stop()])
    app.aboutToQuit.connect(assistant.voice.shutdown)

    controller.setAssistantStatus(False)
    controller.setMicStatus(False)

    # UI Setup
    engine = QQmlApplicationEngine()
    engine.rootContext().setContextProperty("controller", controller)
    QQuickStyle.setStyle("Basic") 
    engine.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), "DeskUI", "App.qml"))

    controller.updateConsole("System Online", "Online")
    controller.updateHistory("System Online", datetime.now().strftime("%I:%M:%S %p"), "Online")

    return app.exec()

if __name__ == "__main__":
    sys.exit(main())