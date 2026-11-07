import QtQuick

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
    }
    
    // Header and Footer
    Connections {
        target: form

        function emergencyStopClicked() {
            console.log("EMERGENCY STOP triggered")
            // TODO: send stop command to all motors immediately.
        }
    }
    
    // Voice and Gesture Panel
    Connections {
        target: form.voiceGesturePanel

        function onViewHistoryClicked() {
            console.log("View Command History clicked")
        }
        function onVoiceCommandsClicked() {
            console.log("Voice Commands clicked")
        }
        function onPresetSelected(name) {
            console.log("Preset selected:", name)
        }
    }

    // Platform Panel
    Connections {
        target: form.platformsPanel

        function onMonitorHeight(height) {
            console.log("Set Target Monitor Height clicked:", height, "inches")
            var inches = parseFloat(height)
            if (isNaN(inches)) return

            form.platformsPanel.monitorValue = Math.max(0, Math.min(12, inches))
            form.platformsPanel.monitorStateText = "Raised " + inches + "\""
            
            controller.setMonitorHeight(height, false)
        }

        function onWorkbenchHeight(height) {
            console.log("Set Target 3D Workbench Height clicked:", height, "inches")
            var inches = parseFloat(height)
            if (isNaN(inches)) return

            form.platformsPanel.workbenchValue = Math.max(0, Math.min(12, inches))
            form.platformsPanel.workbenchStateText = "Raised  " + inches + "\""
            
            controller.setWorkbenchHeight(height, false)
        }
        
        function onShelfHeight(height) {
            console.log("Set Target Shelf Height clicked:", height, "inches")
            var inches = parseFloat(height)
            if (isNaN(inches)) return

            form.platformsPanel.shelfValue = Math.max(0, Math.min(12, inches))
            form.platformsPanel.shelfStateText = "Raised  " + inches + "\""
            
            controller.setShelfHeight(height, false)
        }
    }

    // Preset Panel
    Connections {
        target: form.presetsPanel

        function onAddPresetClicked() {
            // Saves whatever height the platforms are AT RIGHT NOW as a
            // brand new row at the bottom of the scrollable list.
            form.presetsPanel.presetsModel.append({
                name: "Preset " + (form.presetsPanel.presetsModel.count + 1),
                monitorValue: form.platformsPanel.monitorValue,
                workbenchValue: form.platformsPanel.workbenchValue
            })
        }
        function onModifyPresetsClicked() {
            console.log("Modify Presets clicked")
        }

        function createPresetFromCurrent() {
            controller.addPreset("New Preset")
            controller.setPresetValues("New Preset", form.platformsPanel.monitorHeight, form.platformsPanel.shelfHeight, form.platformsPanel.workbenchHeight)
        }

        function onPresetSelected(name, monitorHeight, workbenchHeight, shelfHeight) {
            form.presetsPanel.selectedPreset = name
        }
    }

    // Settings Panel
    Connections {
        target: form.settingsModal

        function setSettings(newDeskName, newVolume) {
            form.deskName = newDeskName 
        }
        function onSpeakerClicked() {
            console.log("Set Speaker Volume clicked")
        }
        function onOpenSettingsClicked() {
            console.log("Open Settings clicked")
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
