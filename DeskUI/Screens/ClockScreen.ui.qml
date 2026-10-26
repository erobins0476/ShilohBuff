import QtQuick
// Constants.qml lives one folder up (in the project root).
import "../"

// This is your original clock screen, cleaned up so it's a valid
// pure .ui.qml form: no JS logic, no Timer. Just structure + a property
// the logic file can drive.
Rectangle {
    id: root
    width: Constants.width
    height: Constants.height
    color: Constants.pageBackgroundColor

    property alias timeText: clockText.text

    Text {
        id: clockText
        anchors.centerIn: parent
        font.pixelSize: 500
        font.family: Constants.font.family
        color: Constants.textPrimaryColor
        text: "00:00:00"
    }
}
