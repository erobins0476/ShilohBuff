import QtQuick
import QtQuick.Window

Window {
    id: appWindow
    visible: true
    flags: Qt.FramelessWindowHint
    visibility: Window.FullScreen
    //width: 1024
    //height: 600
    title: "Desk Control"

    Main {
        anchors.fill: parent
    }
}
