from PySide6.QtCore import QObject, Signal, Slot

class DeskBackend(QObject):
    # Accessory Activity
    cameraStatusChanged = Signal(bool)
    micStatusChanged = Signal(bool)
    assistantStatusChanged = Signal(bool)
    emergencyStopChanged = Signal(bool)

    # Height Signals
    monitorHeightChanged = Signal(float)
    printerHeightChanged = Signal(float)
    shelfHeightChanged = Signal(float)

    # Preset Signal
    presetSelectedChanged = Signal(str)

    def __init__(self, controller):
        super().__init__()
        self._controller = controller

    @Slot(bool)
    def setCameraOnline(self, online: bool):
        self._controller.setCameraStatus(online)

    @Slot(bool)
    def setMicOnline(self, online: bool):
        self._controller.setMicStatus(online)

    @Slot(str)
    def presetSelected(self, name: str):
        self._controller.presetSelected(name)
        
    @Slot(float)
    def setTargetMonitorHeight(self, height: float):
        self._controller.setTargetMonitorHeight(height)

    @Slot(float)
    def setTargetPrinterHeight(self, height: float):
        self._controller.setTargetPrinterHeight(height)

    @Slot(float)
    def setTargetShelfHeight(self, height: float):
        self._controller.setTargetShelfHeight(height)

    @Slot(bool)
    def emergencyStop(self, stop: bool):
        self._controller.emergencyStop(stop)