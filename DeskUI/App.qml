import QtQuick
import QtQuick.Window
// Constants.qml and Main.qml are in this same folder, so no import
// is needed to use them — QML automatically makes same-directory
// types available.

// This is the actual application window. It's the file you "run" to
// launch the app. It just sizes itself from Constants and loads Main.qml.
Window {
    id: appWindow
    visible: true
    flags: Qt.FramelessWindowHint
    // visibility: Window.FullScreen
    width: 1024
    height: 600
    title: "Desk Control"

    Main {
        anchors.fill: parent
    }
}
