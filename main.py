import os
import sys

from PySide6.QtCore import QObject, Signal, Slot
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine
## Voice control PR created

class DeskBackend(QObject):
    """
    The bridge object between QML and Python.

    Every method below is decorated with @Slot so QML can call it directly
    (e.g. backend.setCameraOnline(true)). Every Signal can be connected to
    from QML too, if a panel ever needs to react to something Python-side
    initiated (e.g. gesture recognition detecting a wave).
    """

    cameraStatusChanged = Signal(bool)
    micStatusChanged = Signal(bool)

    @Slot(bool)
    def setCameraOnline(self, online: bool) -> None:
        print(f"[backend] camera online -> {online}")
        # TODO: tell gesture_recognition.py's process to start/stop capture
        self.cameraStatusChanged.emit(online)

    @Slot(bool)
    def setMicOnline(self, online: bool) -> None:
        print(f"[backend] mic online -> {online}")
        # TODO: tell voice_recognition.py to start/stop listening
        self.micStatusChanged.emit(online)

    @Slot()
    def emergencyStop(self) -> None:
        print("[backend] EMERGENCY STOP triggered")
        # TODO: send stop command to all motors immediately

    @Slot(str)
    def presetSelected(self, name: str) -> None:
        print(f"[backend] preset selected -> {name}")
        # TODO: recall the saved desk height/position for this preset

    @Slot(float)
    def setTargetMonitorHeight(self, height_inches: float) -> None:
        print(f"[backend] set monitor height -> {height_inches} in")
        # TODO: send this value to the monitor's motor controller


def main() -> int:
    app = QGuiApplication(sys.argv)
    engine = QQmlApplicationEngine()

    # Make the backend visible inside QML as the name "backend", e.g.
    # backend.setCameraOnline(online) inside DeskControlScreenLogic.qml
    backend = DeskBackend()
    engine.rootContext().setContextProperty("backend", backend)

    # Build the path from this file's location so it works no matter what
    # folder you launched "python main.py" from.
    qml_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "DeskUI", "App.qml")
    engine.load(qml_path)

    if not engine.rootObjects():
        print(f"Failed to load QML from: {qml_path}")
        print("Check that DeskUI/App.qml exists at that path, and look above")
        print("for any QML syntax/import errors printed by the engine.")
        return -1

    return app.exec()


if __name__ == "__main__":
    sys.exit(main())