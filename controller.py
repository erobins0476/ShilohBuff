import os, json
from PySide6.QtCore import QObject, Signal, Slot, Property

defaultGeneralCommands = [
    {"name": "Camera Toggle", "hand": "None", "gesture": "None"}, 
    {"name": "Microphone Toggle", "hand": "None", "gesture": "None"}, 
    {"name": "Assistant Toggle", "hand": "None", "gesture": "None"}, 
    {"name": "Monitor Platform Select", "hand": "None", "gesture": "None"}, 
    {"name": "Shelf Platform Select", "hand": "None", "gesture": "None"}, 
    {"name": "Workbench Platform Select", "hand": "None", "gesture": "None"} 
]

defaultSettings = {
    "Assistant Name": "Computer",
    "Assistant Model": "American Woman",
    "Desk Name": "Gideon's Desk",
    "Volume": 0,
}

class DeskController(QObject):
    # Accessory Activity
    cameraOnline = Signal(bool)
    micOnline = Signal(bool)
    assistantOnline = Signal(bool)
    emergencyStop = Signal(bool)

    # Height Signals
    monitorHeightChanged = Signal()
    workbenchHeightChanged = Signal()
    shelfHeightChanged = Signal()

    # Preset Signals
    presetSelected = Signal(str)
    presetsUpdated = Signal()

    settingsUpdated = Signal()

    # Console String
    console = Signal(str, str)

    def __init__(self, motors, gestures):
        super().__init__()
        self._motors = motors
        self._presets = self._loadPresets()
        self._gestures = gestures
        self._generalCommands = self._loadGeneralCommands()
        self._cameraOnline = False
        self._micOnline = False
        self._assistantOnline = False
        self._monitorHeight = 0.0
        self._workbenchHeight = 0.0
        self._shelfHeight = 0.0
        self._emergencyStop = False
        self._settings = self._loadSettings()

    def _loadSettings(self):
        settings = dict(defaultSettings)
        try:
            with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "settings.json")) as settingsFile:
                loaded = json.load(settingsFile)
            if isinstance(loaded, dict):
                settings.update(loaded)
        except (FileNotFoundError, json.JSONDecodeError):
            pass
        return settings
        
    def _saveSettings(self):
        with open (os.path.join(os.path.dirname(os.path.abspath(__file__)), "settings.json"), "w") as f:
            json.dump(self._settings, f, indent=2)
        self.presetsUpdated.emit()

    def _loadPresets(self):
        try:
            with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "presets.json")) as presetFile:
                return json.load(presetFile)
        except (FileNotFoundError, json.JSONDecodeError):
            return []

    def _savePresets(self):
        with open (os.path.join(os.path.dirname(os.path.abspath(__file__)), "presets.json"), "w") as f:
            json.dump(self._presets, f, indent=2)
        self.presetsUpdated.emit()

    @Slot(str, int, int, int)
    def setPresetValues(self, name: str, monitor: int, shelf: int, workbench: int):
        for p in self._presets:
            if p["name"] == name:
                p["monitorValue"], p["shelfValue"], p["workbenchValue"] = monitor, shelf, workbench
                break
        self._savePresets()

    @Slot(str, str)
    def renamePreset(self, old: str, new: str):
        new = new.strip()
        if not new or any(p["name"].lower() == new.lower() for p in self._presets if p["name"] != old):
            return
        for p in self._presets:
            if p["name"] == old:
                p["name"] = new
                break
        self._savePresets()

    @Slot(str)
    def addPreset(self, name: str):
        self._presets.insert(0, {"name": name, "monitorValue": 0, "shelfValue": 0,
                                "workbenchValue": 0, "hand": "None", "gesture": "None"})
        self._savePresets()

    @Slot("QVariantList")
    def reorderPresets(self, names):
        by_name = {p["name"]: p for p in self._presets}
        ordered = [by_name[n] for n in names if n in by_name]
        if len(ordered) != len(self._presets):
            return
        if [p["name"] for p in ordered] == [p["name"] for p in self._presets]:
            return
        self._presets = ordered
        self._savePresets()

    @Slot(str)
    def deletePreset(self, name: str):
        self._presets = [p for p in self._presets if p["name"] != name]
        self._savePresets()

    @Slot(str, result=bool)
    def createPresetFromCurrent(self, name: str) -> bool:
        name = name.strip()
        if not name or any(p["name"].lower() == name.lower() for p in self._presets):
            return False
        self._presets.insert(0, {
            "name": name,
            "monitorValue": round(self._monitorHeight),
            "shelfValue": round(self._shelfHeight),
            "workbenchValue": round(self._workbenchHeight),
            "hand": "None",
            "gesture": "None",
        })
        self._savePresets()
        self.updateConsole(f'Created "{name}" Preset', name)
        return True

    def _loadGeneralCommands(self):
        try: 
            with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "generalCommands.json")) as f:
                saved = {c["name"]: c for c in json.load(f)}
        except (FileNotFoundError, json.JSONDecodeError):
            saved = {}
        return [{**d, **{k: saved[d["name"]][k] for k in ("hand", "gesture")
                     if d["name"] in saved and k in saved[d["name"]]}}
            for d in defaultGeneralCommands]

    def handleGesture(self, hands: dict):
        for hand, gesture, direction, movement in hands.items():
            for preset in self._presets:
                if (preset.get("hand") == hand or preset.get("hand") == "Both") and preset.get("gesture") == gesture:
                    if (preset.get("direction") == direction or preset.get("direction") == "None"):
                        key = hand + " " + gesture
                        self.updateConsole(f"Gesture Detected: {hand} {gesture}", key)
                        self.setPresetSelected(preset["name"])

            for command in self._generalCommands:
                if (command.get("hand") == hand or command.get("hand") == "Both") and command.get("gesture") == gesture:
                    key = hand + " " + gesture
                    self.updateConsole(f"Gesture Detected: {hand} {gesture}", key)
                    match (command["name"]):
                        case "Camera Toggle":
                            self.setCameraStatus(not self._cameraOnline)
                            break
                        case "Microphone Toggle":
                            self.setMicStatus(not self._micOnline)
                            break
                        case "Assistant Toggle":
                            self.setAssistantStatus(not self._assistantOnline)
                            break
                        
    def handleVocal(self):
        return
     
    @Property(bool, notify=cameraOnline)
    def cameraStatus(self):
        return self._cameraOnline

    @Slot(bool)
    def setCameraStatus(self, online: bool):
        self._cameraOnline = online
        self.cameraOnline.emit(online)
        if(online):
            self.updateConsole("Camera Online", "Online")
        else:
            self.updateConsole("Camera Offline", "Offline")

    @Property(bool, notify=micOnline)
    def micStatus(self):
        return self._micOnline

    @Slot(bool)
    def setMicStatus(self, online: bool):
        self._micOnline = online
        self.micOnline.emit(online)
        if(online):
            self.updateConsole("Microphone Online", "Online")
        else:
            self.updateConsole("Microphone Offline", "Offline")

    @Property(bool, notify=assistantOnline)
    def assistantStatus(self):
        return self._assistantOnline

    @Slot(bool)
    def setAssistantStatus(self, online: bool):
        self._assistantOnline = online
        self.assistantOnline.emit(online)
        if(online):
            self.updateConsole("Assistant Online", "Online")
        else:
            self.updateConsole("Assistant Offline", "Offline")
            

    @Property("QVariantList", notify=presetsUpdated)
    def presets(self):
        return self._presets

    @Slot(str)
    def setPresetSelected(self, name: str):
        preset = next((p for p in self._presets if p["name"] == name), None)
        if preset is None:
            return
        self.setMonitorHeight(preset["monitorValue"], True)
        self.setWorkbenchHeight(preset["workbenchValue"], True)
        self.setShelfHeight(preset["shelfValue"], True)
        self.presetSelected.emit(name)
        self.updateConsole(f'Activating "{name}" Preset', name)

    @Property("QVariantList", constant=True)
    def gestures(self):
        return self._gestures

    @Property("QVariantList", constant=True)
    def generalCommands(self):
        return self._generalCommands

    @Slot(str, str, str, bool)
    def setGestureCommand(self, name: str, hand: str, gesture: str, isPreset: bool):
        commands = self._presets if isPreset else self._generalCommands
        path = "presets.json" if isPreset else "generalCommands.json"
        for x in commands:
            if x["name"] == name:
                x["hand"], x["gesture"] = hand, gesture
                break   
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), path), "w") as f:
            json.dump(commands, f, indent=2)

    @Slot()
    def checkPresetMatch(self):
        count = 0
        for p in self._presets:
            if (p["monitorValue"] == self._monitorHeight and p["shelfValue"] == self._shelfHeight and p["workbenchValue"] == self._workbenchHeight):
                self.presetSelected.emit(p["name"])
                count += 1
        if (count == 0):
            self.presetSelected.emit("None")            

    @Property(float, notify=monitorHeightChanged)
    def monitorHeight(self):
        return self._monitorHeight

    @Slot(float, bool)
    def setMonitorHeight(self, height: float, preset: bool):
        if self._emergencyStop:
            return
        self._monitorHeight = height
        self.monitorHeightChanged.emit()
        if not preset:
            self.checkPresetMatch()
            self.updateConsole(f'Adjusting Monitor Height to {height:.0f}"', "Monitor")
        # Move monitor motor

    @Property(float, notify=shelfHeightChanged)
    def shelfHeight(self):
        return self._shelfHeight

    @Slot(float, bool)
    def setShelfHeight(self, height: float, preset: bool):
        if self._emergencyStop:
            return
        self._shelfHeight = height
        self.shelfHeightChanged.emit()
        if not preset:
            self.checkPresetMatch()
            self.updateConsole(f'Adjusting Shelf Height to {height:.0f}"', "Shelf")
        # Move shelf motor

    @Property(float, notify=workbenchHeightChanged)
    def workbenchHeight(self):
        return self._workbenchHeight

    @Slot(float, bool)
    def setWorkbenchHeight(self, height: float, preset: bool):
        if self._emergencyStop:
            return
        self._workbenchHeight = height
        self.workbenchHeightChanged.emit()
        if not preset:
            self.checkPresetMatch()
            self.updateConsole(f'Adjusting Workbench Height to {height:.0f}"', "Workbench")
        # Move workbench motor

    @Slot(bool)
    def setEmergencyStop(self, stop: bool):
        self._emergencyStop = stop
        self.emergencyStop.emit(stop)
        if stop:
            self.updateConsole("Emergency Stop Activated", "Stop")
            # Stop motors

    # Settings
    @Property("QVariantMap", notify=settingsUpdated)
    def settings(self):
        return self._settings

    @Slot(str, str, str, int)
    def setSettings(self, newAssistantName, newAssistantModel, newDeskName, newVolume):
        self._settings = {
            "Assistant Name": newAssistantName,
            "Assistant Model": newAssistantModel,
            "Desk Name": newDeskName,
            "Volume": newVolume,
        }
        self._saveSettings()
        self.settingsUpdated.emit()

    def updateConsole(self, message: str, key: str):
        self.console.emit(message, key)
        