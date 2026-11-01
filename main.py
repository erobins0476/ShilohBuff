import os, sys, threading, queue, time
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuickControls2 import QQuickStyle
from GestureTracking import gesture_recognition
from backend import DeskBackend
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
            on_trigger=lambda name: self._controller.handleDirective("gesture", name), 
            stop_event=self._stop,
        )

class VoiceRecognitionService(Service):
    def __init__(self, controller, buffer, assistant):
        super().__init__()
        self._controller = controller
        self._buffer = buffer
        self._assistant = assistant

    def _run(self):
        while not self._stop.is_set():
            if self._assistant.is_set():
                time.sleep(0.1)
                continue
            # Implement voice recognition
            text = ""
            if not text:
                continue
            handled = self._controller.handleDirective("voice", text)
            if not handled:
                self._buffer.put(text)

class AssistantService(Service):
    def __init__(self, assistant):
        super().__init__()
        self.buffer = queue.Queue()
        self._assistant = assistant

    def _run(self):
        # Implement voice assistant
        print("Voice Assistant Running")


def main():
    app = QGuiApplication(sys.argv)

    # Controller Setup
    motors = None
    presets = {}
    controller = DeskController(motors, presets)

    # Connect UI
    backend = DeskBackend(controller)
    controller.wireUI(backend)

    # Camera Setup
    gestureRecognition = GestureRecognitionService(controller)
    #assistantTTS = AssistantService(assistant)
    #voiceRecognition = VoiceRecognitionService(controller, assistant.buffer, assistant)

    backend.cameraStatusChanged.connect(lambda on: gestureRecognition.start() if on else gestureRecognition.stop())
    #backend.micStatusChanged.connect(lambda on: voiceRecognition.start() if on else voiceRecognition.stop())
    #backend.assistantStatusChanged.connect(lambda on: assistantTTS.start() if on else assistantTTS.stop())

    # Shutdown
    app.aboutToQuit.connect(lambda: [gestureRecognition.stop()])

    # UI Setup
    engine = QQmlApplicationEngine()
    engine.rootContext().setContextProperty("backend", backend)
    QQuickStyle.setStyle("Basic") 
    engine.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), "DeskUI", "App.qml"))

    return app.exec()

if __name__ == "__main__":
    sys.exit(main())