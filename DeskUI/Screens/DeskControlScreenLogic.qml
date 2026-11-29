import QtQuick
import QtCore

DeskControlScreen {
    id: form

    Connections {
        target: controller

        function onPresetSelected(name) {
            form.presetsPanel.selectedPreset = name
        }

        function onConsole(text, key) {
            form.voiceGesturePanel.consoleModel.insert(0, { message: text, key: key })
        }

        function onHistory(text, timestamp, key) {
             form.commandHistoryModal.historyModel.insert(0, {message: text, timestamp: timestamp, key: key})
        }
    }
    
    // Header and Footer
    Connections {
        target: form

        function emergencyStopClicked() {
            console.log("EMERGENCY STOP triggered")
            // To do: send stop command to all motors immediately.
        }
    }
    
    // Voice and Gesture Panel
    Connections {
        target: form.voiceGesturePanel

        function onViewHistoryClicked() {
            console.log("View Command History clicked")
        }
    }

    // Platform Panel
    Connections {
        target: form.platformsPanel

        function onMonitorHeight(height) {
            var percent = parseFloat(height)
            if (isNaN(percent)) return

            form.platformsPanel.monitorValue = Math.max(0, Math.min(100, percent))
            form.platformsPanel.monitorStateText = "Raised " + percent + "%"
            
            controller.setMonitorHeight(height, false)
        }

        function onWorkbenchHeight(height) {
            var percent = parseFloat(height)
            if (isNaN(percent)) return

            form.platformsPanel.workbenchValue = Math.max(0, Math.min(100, percent))
            form.platformsPanel.workbenchStateText = "Raised  " + percent + "%"
            
            controller.setWorkbenchHeight(height, false)
        }
        
        function onShelfHeight(height) {
            var percent = parseFloat(height)
            if (isNaN(percent)) return

            form.platformsPanel.shelfValue = Math.max(0, Math.min(100, percent))
            form.platformsPanel.shelfStateText = "Raised  " + percent + "%"
            
            controller.setShelfHeight(height, false)
        }
    }

    // Preset Panel
    Connections {
        target: form.presetsPanel

        function createPresetFromCurrent(name) {
            form.presetsPanel.presetsModel.append({
                name: name,
                monitorValue: form.platformsPanel.monitorValue,
                workbenchValue: form.platformsPanel.workbenchValue
            })
        }
        function onPresetSelected(name, monitorHeight, workbenchHeight, shelfHeight) {
            form.presetsPanel.selectedPreset = name
        }
    }

    Connections {
        target: form.settingsModal
        function onSaved(newAssistantName, newAssistantModel, newDeskName, newVolume, newSpeed) {
            controller.setSettings(newAssistantName, newAssistantModel, newDeskName, newVolume, newSpeed)
        }
    }

    // Clock
    Timer {
        interval: 1000
        running: true
        repeat: true

        onTriggered: {
            var now = new Date()
            form.timeText = Qt.formatTime(now, "hh:mm:ss AP")
            form.dateText = Qt.formatDate(now, "dddd, MMMM d, yyyy")
        }
    }
}
