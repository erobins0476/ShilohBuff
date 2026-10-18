import QtQuick
// DeskControlScreen.ui.qml is in this same folder — no import needed to use it.

// This file "wraps" the pure form (DeskControlScreen.ui.qml) and adds
// real behavior: reacting to button clicks, updating the clock, etc.
// This is the file Main.qml actually instantiates.
//
// EVERY panel signal from every card is wired up below in its own
// Connections block. To make a button do something real, find its
// "function on..." below and replace the console.log / TODO with your
// own code — you don't need to touch any of the .ui.qml files to do it.
DeskControlScreen {
    id: form

    // --- Platforms panel (Monitor + 3D Printer height) ---
    Connections {
        target: form.platformsPanel

        function onSetTargetMonitorHeightClicked(heightInches) {
            console.log("Set Target Monitor Height clicked:", heightInches, "inches")
            var inches = parseFloat(heightInches)
            if (isNaN(inches)) return

            form.platformsPanel.monitorValue = Math.max(0, Math.min(12, inches))
            form.platformsPanel.monitorStateText = "Raised " + inches + "\""
            // TODO: send this value to the monitor's motor controller.
        }

        function onSetTargetPrinterHeightClicked(heightInches) {
            console.log("Set Target 3D Printer Height clicked:", heightInches, "inches")
            var inches = parseFloat(heightInches)
            if (isNaN(inches)) return

            form.platformsPanel.printerValue = Math.max(0, Math.min(12, inches))
            form.platformsPanel.printerStateText = "Raised  " + inches + "\""
            // TODO: send this value to the printer platform's motor controller.
        }
        
        function onSetTargetShelfHeightClicked(heightInches) {
            console.log("Set Target Shelf Height clicked:", heightInches, "inches")
            var inches = parseFloat(heightInches)
            if (isNaN(inches)) return

            form.platformsPanel.shelfValue = Math.max(0, Math.min(12, inches))
            form.platformsPanel.shelfStateText = "Raised  " + inches + "\""
            // TODO: send this value to the shelf platform's motor controller.
        }
    }

    // --- Status panel (Camera/Mic toggles + Emergency Stop) ---
    Connections {
        target: form.statusPanel

        function onEmergencyStopClicked() {
            console.log("EMERGENCY STOP triggered")
            // TODO: send stop command to all motors immediately.
        }

        function onCameraToggled(online) {
            console.log("Camera toggled — now online:", online)
            // TODO: actually enable/disable the camera hardware here.
        }

        function onMicToggled(online) {
            console.log("Microphone toggled — now online:", online)
            // TODO: actually enable/disable the microphone hardware here.
        }
    }

    // --- Voice & Gesture panel ---
    Connections {
        target: form.voiceGesturePanel

        function onViewHistoryClicked() {
            console.log("View Command History clicked")
        }
        function onControlGesturesClicked() {
            console.log("Control Gestures clicked")
        }
        function onVoiceCommandsClicked() {
            console.log("Voice Commands clicked")
        }
        function onPresetSelected(name) {
            console.log("Preset selected:", name)
        }
    }

    // --- Presets panel ---
    Connections {
        target: form.presetsPanel

        function onClearDeskClicked() {
            console.log("Clear Desk clicked")
        }
        function onAllUpClicked() {
            console.log("All Up clicked")
        }
        function onAddPresetClicked() {
            // Saves whatever height the platforms are AT RIGHT NOW as a
            // brand new row at the bottom of the scrollable list.
            form.presetsPanel.presetsModel.append({
                name: "Preset " + (form.presetsPanel.presetsModel.count + 1),
                monitorValue: form.platformsPanel.monitorValue,
                printerValue: form.platformsPanel.printerValue
            })
        }
        function onModifyPresetsClicked() {
            console.log("Modify Presets clicked")
        }
        function onPresetActivated(index, monitorHeight, printerHeight, shelfHeight) {
            // Tapping a saved preset in the scrollable list applies its
            // heights straight to both platforms.
            applyMonitorHeight(monitorHeight)
            applyPrinterHeight(printerHeight)
            applyShelfHeight(shelfHeight)
        }
    }

    // --- Settings panel ---
    Connections {
        target: form.settingsPanel

        function onSetDateTimeClicked() {
            console.log("Set Date/Time clicked")
        }
        function onSetDeskNameClicked() {
            console.log("Set Desk Name clicked")
        }
        function onCameraMicToggleClicked() {
            console.log("Camera/Mic Toggle clicked")
        }
        function onSpeakerClicked() {
            console.log("Set Speaker Volume clicked")
        }
        function onOpenSettingsClicked() {
            console.log("Open Settings clicked")
        }
    }

    // Keep the top-bar clock live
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
