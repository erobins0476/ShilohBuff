import os, json, time, threading, functools
from datetime import datetime
from PySide6.QtCore import QObject, Signal, Slot, Property
from motor import Pico

defaultGeneralCommands = [
    {"name": "Take Control", "hand": "None", "gesture": "None", "direction": "None", "movement": "None"}, 
    {"name": "Emergency Stop", "hand": "None", "gesture": "None", "direction": "None", "movement": "None"}, 
    {"name": "Camera Toggle", "hand": "None", "gesture": "None", "direction": "None", "movement": "None"}, 
    {"name": "Microphone Toggle", "hand": "None", "gesture": "None", "direction": "None", "movement": "None"}, 
    {"name": "Assistant Toggle", "hand": "None", "gesture": "None", "direction": "None", "movement": "None"}, 
    {"name": "Monitor Platform Select", "hand": "None", "gesture": "None", "direction": "None", "movement": "None"}, 
    {"name": "Shelf Platform Select", "hand": "None", "gesture": "None", "direction": "None", "movement": "None"}, 
    {"name": "Workbench Platform Select", "hand": "None", "gesture": "None", "direction": "None", "movement": "None"},
    {"name": "Monitor Platform Up", "hand": "None", "gesture": "None", "direction": "None", "movement": "None"}, 
    {"name": "Shelf Platform Up", "hand": "None", "gesture": "None", "direction": "None", "movement": "None"}, 
    {"name": "Workbench Platform Up", "hand": "None", "gesture": "None", "direction": "None", "movement": "None"},
    {"name": "Monitor Platform Down", "hand": "None", "gesture": "None", "direction": "None", "movement": "None"}, 
    {"name": "Shelf Platform Down", "hand": "None", "gesture": "None", "direction": "None", "movement": "None"}, 
    {"name": "Workbench Platform Down", "hand": "None", "gesture": "None", "direction": "None", "movement": "None"},
]

defaultSettings = {
    "Assistant Name": "Computer",
    "Assistant Model": "American Woman",
    "Desk Name": "Gideon's Desk",
    "Volume": 0,    
    "Assistant Speed": 1.0,
}

defaultStates = {
    "Monitor Height": 0,
    "Shelf Height": 0,
    "Workbench Height": 0
}

monitorMax = 18.59
shelfMax = 18.59
workbenchMax = 18.59

def _background(fn):
    @functools.wraps(fn)
    def wrapper(self, *args):
        if getattr(self._local, "worker", False):
            return fn(self, *args)      # already inside the move thread: just run
        if self._busy:
            return                      # motors moving: ignore it
        self._busy = True
        self._abort = False
        def run():
            self._local.worker = True
            try:
                fn(self, *args)
            finally:
                self._local.worker = False
                self._busy = False
        threading.Thread(target=run, daemon=True).start()
    return wrapper

class DeskController(QObject):
    # Accessory Activity
    cameraOnline = Signal(bool)
    micOnline = Signal(bool)
    assistantOnline = Signal(bool)

    # Assistant Announcements
    announceRequested = Signal(object)

    # Height Signals
    monitorHeightChanged = Signal()
    workbenchHeightChanged = Signal()
    shelfHeightChanged = Signal()

    # Preset Signals
    presetSelected = Signal(str)
    presetsUpdated = Signal()

    settingsUpdated = Signal()

    # History Tracking Strings
    console = Signal(str, str)
    history = Signal(str, str, str)

    def __init__(self, motors, gestures):
        super().__init__()
        self._motors = Pico()
        self._presets = self._loadPresets()
        self._gestures = gestures
        self._generalCommands = self._loadGeneralCommands()
        self._cameraOnline = False
        self._micOnline = False
        self._assistantOnline = False
        self._settings = self._loadSettings()
        self._platformSelect = ""
        self._busy = False            
        self._abort = False
        self._local = threading.local()   
        self._selectTime = 0.0
        self._states = self._loadStates()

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

    def _loadStates(self):
        states = dict(defaultStates)
        try:
            with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "states.json")) as statesFile:
                loaded = json.load(statesFile)
            if isinstance(loaded, dict):
                states.update(loaded)
        except (FileNotFoundError, json.JSONDecodeError):
            pass
        return states
    
    def _saveStates(self):
        with open (os.path.join(os.path.dirname(os.path.abspath(__file__)), "states.json"), "w") as f:
            json.dump(self._states, f, indent=2)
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

    @Property("QVariantList", notify=presetsUpdated)
    def getPresets(self):
        return self._presets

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
            "monitorValue": round(self._states["Monitor Height"]),
            "shelfValue": round(self._states["Shelf Height"]),
            "workbenchValue": round(self._states["Workbench Height"]),
            "hand": "None",
            "gesture": "None",
        })
        self._savePresets()
        self.updateConsole(f'Created "{name}" Preset', name)
        self.updateHistory(f'Created "{name}" Preset', datetime.now().strftime("%I:%M:%S %p"), name)
        return True

    def _loadGeneralCommands(self):
        try: 
            with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "generalCommands.json")) as f:
                saved = {c["name"]: c for c in json.load(f)}
        except (FileNotFoundError, json.JSONDecodeError):
            saved = {}
        return [{**d, **{k: saved[d["name"]][k] for k in ("hand", "gesture", "direction", "movement")
                     if d["name"] in saved and k in saved[d["name"]]}}
            for d in defaultGeneralCommands]

    def getStates(self):
        return {
            "heights": {
                "Monitor": self._states["Monitor Height"],
                "Shelf": self._states["Shelf Height"],
                "Workbench": self._states["Workbench Height"],
            },
            "max_height": 100,
            "camera_on": self._cameraOnline,
            "mic_on": self._micOnline,
            "assistant_on": self._assistantOnline,
        }

    def announceControl(self, inControl):
        if inControl:
            self.updateConsole("Gesture Control Taken", "")
            self.updateHistory("Gesture Control Taken", datetime.now().strftime("%I:%M:%S %p"), "")
        else:
            self.updateConsole("Gesture Control Released", "")
            self.updateHistory("Gesture Control Released", datetime.now().strftime("%I:%M:%S %p"), "")

    def moveMonitor(self, height):
        current = self._states["Monitor Height"] * monitorMax / 100
        distance = abs(current - height)
        if (current > height):
            direction = "down"
        elif (current < height):
            direction = "up"
        else:
            self._platformSelect = ""
            return
        if self._abort: return
        self._motors.move(1, direction, distance, 420)
        self._platformSelect = ""

    def moveShelf(self, height):
        current = self._states["Shelf Height"] * shelfMax / 100
        distance = abs(current - height)
        if (current > height):
            direction = "down"
        elif (current < height):
            direction = "up"
        else:
            self._platformSelect = ""
            return
        if self._abort: return
        self._motors.move(2, direction, distance, 300)
        self._platformSelect = ""

    def moveWorkbench(self, height):
        current = self._states["Workbench Height"] * monitorMax / 100
        distance = abs(current - height)
        if (current > height):
            direction = "down"
        elif (current < height):
            direction = "up"
        else:
            self._platformSelect = ""
            return
        if self._abort: return
        self._motors.move(3, direction, distance, 300)
        self._platformSelect = ""

    def handleCommand(self, command):        
        if self._busy and command["command"] != "Emergency Stop":
            return
        self.updateHistory(f"Vocal Command Recognized: \"{command['text']}\"", datetime.now().strftime("%I:%M:%S %p"), command['text'])
        match command["command"]:
            case "Preset":
                for p in self._presets:
                    if command["value"] == p["name"]:
                        self.setPresetSelected(p["name"])
            case "Create New Preset":
                self.addPreset(command["preset"])
                heights = command["value"]
                self.setPresetValues(command["preset"], heights["monitorValue"], heights["shelfValue"], heights["workbenchValue"])
            case "Create New Preset From Current": 
                self.createPresetFromCurrent(command["preset"])
            case "Edit Preset Name": 
                self.renamePreset(command["preset"], command["value"])
            case "Edit Preset Values":
                heights = command["value"]
                self.setPresetValues(command["preset"], heights["monitorValue"], heights["shelfValue"], heights["workbenchValue"])
            case "Delete Preset":
                self.deletePreset(command["value"])
            case "Monitor Platform Set":
                self.setMonitorHeight(command["value"], False)
            case "Shelf Platform Set":
                self.setShelfHeight(command["value"], False)
            case "Workbench Platform Set":
                self.setWorkbenchHeight(command["value"], False)
            case "Camera Toggle":
                self.setCameraStatus(command["value"])
            case "Microphone Toggle":
                self.setMicStatus(command["value"])
            case "Assistant Toggle":
                self.setAssistantStatus(command["value"])
            case "Assistant Name": 
                self.setSettings(command["value"], self._settings["Assistant Model"], self._settings["Desk Name"], self._settings["Volume"], self._settings["Assistant Speed"])
            case "Assistant Model": 
                self.setSettings(self._settings["Assistant Name"], command["value"], self._settings["Desk Name"], self._settings["Volume"], self._settings["Assistant Speed"])
            case "Desk Name": 
                self.setSettings(self._settings["Assistant Name"], self._settings["Assistant Model"], command["value"], self._settings["Volume"], self._settings["Assistant Speed"])
            case "Volume": 
                self.setSettings(self._settings["Assistant Name"], self._settings["Assistant Model"], self._settings["Desk Name"], command["value"], self._settings["Assistant Speed"])
            case "Assistant Speed": 
                self.setSettings(self._settings["Assistant Name"], self._settings["Assistant Model"], self._settings["Desk Name"], self._settings["Volume"], command["value"])
            case "Emergency Stop":
                self.setEmergencyStop()

    def handleGesture(self, detection: dict):       
        if time.monotonic() - self._selectTime > 5:
            self._platformSelect = ""
        selects = [(c["hand"], c["gesture"]) for c in self._generalCommands if c["name"].endswith("Platform Select")]
        for hand, details in sorted(detection.items(), key=lambda item: not any(
                gesture == item[1]["gesture"] and h in (item[0], "Either") for h, gesture in selects)):
            found = False
            gesture, direction, movement = details["gesture"], details["direction"], details["movement"]
            for command in self._generalCommands:
                if self._busy and command["name"] != "Emergency Stop":
                    continue
                commandHand = command.get("hand")
                if (commandHand == hand or (commandHand == "Either" and hand != "Both")) and command.get("gesture") == gesture:
                    if (command.get("direction") == direction or command.get("direction") == "None"):
                        if command.get("movement", "None") not in ("None", movement):
                            continue
                        if command["name"].endswith((" Up", " Down")) and not command["name"].startswith(self._platformSelect or "?"):
                            found = True
                            continue
                        key = hand + " " + gesture
                        if (command.get("direction") != "None"):
                            key += " Angled " + direction
                        if (movement != "None"):
                            key += " Moving " + movement
                        self.updateHistory(f"Gesture Detected: {key}", datetime.now().strftime("%I:%M:%S %p"), key)
                        match (command["name"]):                            
                            case "Emergency Stop":
                                self.setEmergencyStop()
                                found = True
                                break
                            case "Camera Toggle":
                                self.setCameraStatus(not self._cameraOnline)
                                found = True
                                break
                            case "Microphone Toggle":
                                self.setMicStatus(not self._micOnline)
                                found = True
                                break
                            case "Assistant Toggle":
                                self.setAssistantStatus(not self._assistantOnline)
                                found = True
                                break
                            case "Monitor Platform Select":
                                self._platformSelect = "Monitor Platform"                                
                                self._selectTime = time.monotonic()
                                found = True
                                break
                            case "Shelf Platform Select":
                                self._platformSelect = "Shelf Platform"                                
                                self._selectTime = time.monotonic()
                                found = True
                                break
                            case "Workbench Platform Select":
                                self._platformSelect = "Workbench Platform"                            
                                self._selectTime = time.monotonic()
                                found = True
                                break
                            case "Monitor Platform Up":
                                if (self._platformSelect == "Monitor Platform"):
                                    self.setMonitorHeight(self._states["Monitor Height"] + 20, False)
                                found = True
                                break
                            case "Shelf Platform Up":
                                if (self._platformSelect == "Shelf Platform"):
                                    self.setShelfHeight(self._states["Shelf Height"] + 20, False)
                                found = True
                                break
                            case "Workbench Platform Up":
                                if (self._platformSelect == "Workbench Platform"):
                                    self.setWorkbenchHeight(self._states["Workbench Height"] + 20, False)
                                found = True
                                break
                            case "Monitor Platform Down":
                                if (self._platformSelect == "Monitor Platform"):
                                    self.setMonitorHeight(self._states["Monitor Height"] - 20, False)
                                found = True
                                break
                            case "Shelf Platform Down":
                                if (self._platformSelect == "Shelf Platform"):
                                    self.setShelfHeight(self._states["Shelf Height"] - 20, False)
                                found = True
                                break
                            case "Workbench Platform Down":
                                if (self._platformSelect == "Workbench Platform"):
                                    self.setWorkbenchHeight(self._states["Workbench Height"] - 20, False)
                                found = True
                                break
            if found:
                continue            
            if self._busy:
                continue
            for preset in self._presets:
                presetHand = preset.get("hand")
                if (presetHand == hand or (presetHand == "Either" and hand != "Both")) and preset.get("gesture") == gesture:
                    if preset.get("direction", "None") in ("None", direction):
                        key = hand + " " + gesture
                        if (preset.get("direction", "None") != "None"):
                            key += " Angled " + direction
                        if (movement != "None"):
                            key += " Moving " + movement
                        self.updateHistory(f"Gesture Detected: {key}", datetime.now().strftime("%I:%M:%S %p"), key)
                        self.setPresetSelected(preset["name"])

    @Property(bool, notify=cameraOnline)
    def cameraStatus(self):
        return self._cameraOnline

    @Slot(bool)
    def setCameraStatus(self, online: bool):
        self._cameraOnline = online
        self.cameraOnline.emit(online)
        if(online):
            self.updateConsole("Camera Online", "Online")
            self.updateHistory("Camera Online", datetime.now().strftime("%I:%M:%S %p"), "Online")
        else:
            self.updateConsole("Camera Offline", "Offline")
            self.updateHistory("Camera Offline", datetime.now().strftime("%I:%M:%S %p"), "Offline")

    @Property(bool, notify=micOnline)
    def micStatus(self):
        return self._micOnline

    @Slot(bool)
    def setMicStatus(self, online: bool):
        self._micOnline = online
        self.micOnline.emit(online)
        if(online):
            self.updateConsole("Microphone Online", "Online")
            self.updateHistory("Microphone Online", datetime.now().strftime("%I:%M:%S %p"), "Online")
        else:
            self.updateConsole("Microphone Offline", "Offline")
            self.updateHistory("Microphone Offline", datetime.now().strftime("%I:%M:%S %p"), "Offline")

    @Property(bool, notify=assistantOnline)
    def assistantStatus(self):
        return self._assistantOnline

    @Slot(bool)
    def setAssistantStatus(self, online: bool):
        self._assistantOnline = online
        self.assistantOnline.emit(online)
        if(online):
            self.updateConsole("Assistant Online", "Online")
            self.updateHistory("Assistant Online", datetime.now().strftime("%I:%M:%S %p"), "Online")
        else:
            self.updateConsole("Assistant Offline", "Offline")
            self.updateHistory("Assistant Offline", datetime.now().strftime("%I:%M:%S %p"), "Offline")
            

    @Property("QVariantList", notify=presetsUpdated)
    def presets(self):
        return self._presets

    @Slot(str)
    @_background
    def setPresetSelected(self, name: str):
        preset = next((p for p in self._presets if p["name"] == name), None)
        if preset is None:
            return
        self.setMonitorHeight(preset["monitorValue"], True)
        self.setWorkbenchHeight(preset["workbenchValue"], True)
        self.setShelfHeight(preset["shelfValue"], True)
        self.presetSelected.emit(name)
        self.updateConsole(f'Activating "{name}" Preset', name)
        self.updateHistory(f'Activating "{name}" Preset', datetime.now().strftime("%I:%M:%S %p"), name)

    @Property("QVariantList", constant=True)
    def gestures(self):
        return self._gestures

    @Property("QVariantList", constant=True)
    def generalCommands(self):
        return self._generalCommands

    @Slot(str, str, str, str, str, bool)
    def setGestureCommand(self, name: str, hand: str, gesture: str, direction: str, movement: str, isPreset: bool):
        commands = self._presets if isPreset else self._generalCommands
        path = "presets.json" if isPreset else "generalCommands.json"
        for x in commands:
            if x["name"] == name:
                x["hand"], x["gesture"], x["direction"], x["movement"] = hand, gesture, direction, movement
                break
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), path), "w") as f:
            json.dump(commands, f, indent=2)

    @Slot()
    def checkPresetMatch(self):
        count = 0
        for p in self._presets:
            if (p["monitorValue"] == self._states["Monitor Height"] and p["shelfValue"] == self._states["Shelf Height"] and p["workbenchValue"] == self._states["Workbench Height"]):
                self.presetSelected.emit(p["name"])
                count += 1
        if (count == 0):
            self.presetSelected.emit("None")            

    @Property(float, notify=monitorHeightChanged)
    def monitorHeight(self):
        return self._states["Monitor Height"]

    @Slot(float, bool)
    @_background
    def setMonitorHeight(self, height: float, preset: bool):
        height = max(0, min(100, height))
        motorHeight = (monitorMax * height) / 100
        if not preset:
            self.updateConsole(f'Adjusting Monitor Height to {height:.0f}%', "Monitor")
            self.updateHistory(f'Adjusting Monitor Height to {height:.0f}%', datetime.now().strftime("%I:%M:%S %p"), "Monitor")
        self.moveMonitor(motorHeight)
        self._states["Monitor Height"] = height
        self._saveStates()
        if not preset:
            self.checkPresetMatch()
        self.monitorHeightChanged.emit()

    @Property(float, notify=shelfHeightChanged)
    def shelfHeight(self):
        return self._states["Shelf Height"]

    @Slot(float, bool)
    @_background
    def setShelfHeight(self, height: float, preset: bool):
        height = max(0, min(100, height))
        motorHeight = (shelfMax * height) / 100
        if not preset:
            self.updateConsole(f'Adjusting Shelf Height to {height:.0f}%', "Shelf")
            self.updateHistory(f'Adjusting Shelf Height to {height:.0f}%', datetime.now().strftime("%I:%M:%S %p"), "Shelf")
        self.moveShelf(motorHeight)
        self._states["Shelf Height"] = height
        self._saveStates()
        if not preset:
            self.checkPresetMatch()
        self.shelfHeightChanged.emit()

    @Property(float, notify=workbenchHeightChanged)
    def workbenchHeight(self):
        return self._states["Workbench Height"]

    @Slot(float, bool)
    @_background
    def setWorkbenchHeight(self, height: float, preset: bool):
        height = max(0, min(100, height))
        motorHeight = (workbenchMax * height) / 100
        if not preset:
            self.updateConsole(f'Adjusting Workbench Height to {height:.0f}%', "Workbench")
            self.updateHistory(f'Adjusting Workbench Height to {height:.0f}%', datetime.now().strftime("%I:%M:%S %p"), "Workbench")
        #self.moveWorkbench(motorHeight)
        self._states["Workbench Height"] = height
        self._saveStates()
        if not preset:
            self.checkPresetMatch()
        self.workbenchHeightChanged.emit()

    @Slot()
    def setEmergencyStop(self):
        self.updateConsole("Emergency Stop Activated", "Stop")
        self.updateHistory("Emergency Stop Activated", datetime.now().strftime("%I:%M:%S %p"), "Stop")
        self._abort = True
        self._motors.stop()

    # Settings
    @Property("QVariantMap", notify=settingsUpdated)
    def settings(self):
        return self._settings

    @Slot(str, str, str, int, float)
    def setSettings(self, newAssistantName, newAssistantModel, newDeskName, newVolume, newSpeed):
        voices = {
            "American Man": "en_US-bryce-medium",
            "American Woman": "en_US-kristin-medium",
            "British Man": "en_GB-alan-medium",
            "British Woman": "en_GB-cori-medium",
        }
        newPiperModel = voices.get(newAssistantModel, newAssistantModel)

        self._settings = {
            "Assistant Name": newAssistantName,
            "Assistant Model": newPiperModel,
            "Desk Name": newDeskName,
            "Volume": newVolume,
            "Assistant Speed": newSpeed
        }
        self._saveSettings()
        self.settingsUpdated.emit()

    def updateConsole(self, message: str, key: str):
        self.console.emit(message, key)

    def updateHistory(self, message: str, timestamp: str, key: str):
        self.history.emit(message, timestamp, key)
        