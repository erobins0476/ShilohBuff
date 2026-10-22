import QtQuick
import QtQuick.Controls
// Constants.qml lives one folder up (in the project root).
import "../"

// Pure "form" component: layout + signals only, no behavior.
// The parent screen's Logic file listens to these signals and decides what to do.
Rectangle {
    id: root
    color: Constants.cardBackgroundColor
    radius: Constants.cardRadius
    border.color: Constants.cardBorderColor
    border.width: 2

    signal emergencyStopClicked
    signal cameraToggled(bool online)
    signal micToggled(bool online)

    Column {
        anchors.fill: parent
        anchors.margins: 20
        spacing: 6

        Text {
            text: "Status>>"
            font.pixelSize: 15
            color: Constants.textPrimaryColor
        }
    }
}
