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
            text: "Status"
            font.pixelSize: 20
            font.bold: true
            color: Constants.textPrimaryColor
        }

        Row {
            height: parent.height / 7
            spacing: 16
            leftPadding: 13
            width: parent.width

            Text {
                text: "Active Preset: Active Monitor"
                font.pixelSize: 15
                color: Constants.textPrimaryColor
                anchors.verticalCenter: parent.verticalCenter
            }
        }

        Row {
            anchors.right: parent.right
            anchors.left: parent.left
            height: parent.height - 68

            Rectangle {
                radius: Constants.buttonRadius
                color: Constants.cardBackgroundColor
                border.color: Constants.cardBorderColor
                anchors.fill: parent
                border.width: 1

                Column {
                    id: listeningColumn
                    anchors.fill: parent
                    anchors.margins: 16
                    anchors.verticalCenter: parent.verticalCenter
                    Text {
                        text: "Console> "
                        font.pixelSize: 15
                        color: Constants.textPrimaryColor
                    }
                }
            }
        }
    }
}
