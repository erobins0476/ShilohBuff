import QtQuick
// ClockScreen.ui.qml is in this same folder — no import needed to use it.

// The Timer that was originally inline in the .ui.qml file lives here
// instead — this is the "logic" half of the clock screen.
ClockScreen {
    id: form

    Timer {
        interval: 1000
        running: true
        repeat: true
        triggeredOnStart: true
        onTriggered: form.timeText = Qt.formatTime(new Date(), "hh:mm:ss")
    }
}
