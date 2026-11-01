class DeskController:
    def __init__(self, motors, presets):
        self._ui = None
        self._motors = motors
        self._presets = presets
        self._cameraOnline = False
        self._micOnline = False
        self._assistantOnline = False
        self._monitorHeight = 0.0
        self._printerHeight = 0.0
        self._shelfHeight = 0.0
        self._emergencyStop = False

    def wireUI(self, ui):
        self._ui = ui
           
    def handleDirective(self, inputType: str, name: str):
        match inputType:
            case "gesture":
                match name:
                    case "Six":
                        print("SIX EXECUTED")
                        
        return
    
    def setCameraStatus(self, online: bool):
        self._cameraOnline = online
        self._ui.cameraStatusChanged.emit(online)
        # _cameraOnline = False should block camera input

    def setMicStatus(self, online: bool):
        self._micOnline = online
        self._ui.micStatusChanged.emit(online)
        # _micOnline = False should block mic input

    def presetSelected(self, name: str):
        self.setTargetMonitorHeight(self._presets.name.monitorHeight)
        self.setTargetPrinterHeight(self._presets.name.printerHeight)
        self.setTargetShelfHeight(self._presets.name.shelfHeight)
        self._ui.presetSelectedChanged.emit(name)
        
    def setTargetMonitorHeight(self, height: float):
        if self._emergencyStop:
            return
        self._monitorHeight = height
        self._ui.monitorHeightChanged.emit(height)
        # Move monitor motor

    def setTargetPrinterHeight(self, height: float):
        if self._emergencyStop:
            return
        self._printerHeight = height
        self._ui.printerHeightChanged.emit(height)
        # Move printer motor

    def setTargetShelfHeight(self, height: float):
        if self._emergencyStop:
            return
        self._shelfHeight = height
        self._ui.shelfHeightChanged.emit(height)
        # Move shelf motor

    def emergencyStop(self, stop: bool):
        self._emergencyStop = stop
        self._ui.emergencyStopChanged.emit(stop)
        if stop:
            # Lock all motor movement
            print("Motors Disabled")
        else:
            # Allow motor movement again
            print("Motors Enabled")