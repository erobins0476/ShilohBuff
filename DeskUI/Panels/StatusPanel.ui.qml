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
    // These fire every time the toggle changes, carrying the new state,
    // so the Logic file can (eventually) tell real hardware to actually
    // turn the camera/mic on or off.
    signal cameraToggled(bool online)
    signal micToggled(bool online)

    Column {
        id: topContent
        anchors.top: parent.top
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.margins: 24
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
            width: parent.width

            Text {
                text: cameraToggle.checked ? "Camera Status: Online" : "Camera Status: Offline"
                font.pixelSize: 15
                leftPadding: 8
                color: Constants.textPrimaryColor
                anchors.verticalCenter: parent.verticalCenter
            }

            Switch {
                id: cameraToggle
                checked: false
                leftPadding: -8
                anchors.verticalCenter: parent.verticalCenter
                anchors.right: parent.right

                indicator: Rectangle {
                    implicitWidth: 60
                    implicitHeight: 28
                    radius: height / 2
                    color: cameraToggle.checked ? Constants.onlineColor : Constants.dangerColor
                    border.color: Constants.cardBorderColor
                    border.width: 1

                    // The little circle that slides left/right
                    Rectangle {
                        x: cameraToggle.checked ? parent.width - width - 3 : 3
                        y: 3
                        width: parent.height - 6
                        height: parent.height - 6
                        radius: height / 2
                        color: "#ffffff"

                        Behavior on x {
                            NumberAnimation {
                                duration: 150
                            }
                        }
                    }
                }
                onToggled: root.cameraToggled(!checked)
            }
        }

        Row {
            height: parent.height / 7
            spacing: 16
            width: parent.width

            Text {
                text: micToggle.checked ? "Microphone Status: Online" : "Microphone Status: Offline"
                font.pixelSize: 15
                color: Constants.textPrimaryColor
                leftPadding: 8
                anchors.verticalCenter: parent.verticalCenter
            }

            Switch {
                id: micToggle
                checked: false
                leftPadding: -8
                anchors.verticalCenter: parent.verticalCenter
                anchors.right: parent.right

                indicator: Rectangle {
                    implicitWidth: 60
                    implicitHeight: 28
                    radius: height / 2
                    color: micToggle.checked ? Constants.onlineColor : Constants.dangerColor
                    border.color: Constants.cardBorderColor
                    border.width: 1

                    // The little circle that slides left/right
                    Rectangle {
                        x: micToggle.checked ? parent.width - width - 3 : 3
                        y: 3
                        width: parent.height - 6
                        height: parent.height - 6
                        radius: height / 2
                        color: "#ffffff"

                        Behavior on x {
                            NumberAnimation {
                                duration: 150
                            }
                        }
                    }
                }
                onToggled: root.micToggled(!checked)
            }
        }

        Row {
            height: parent.height / 7
            spacing: 16
            leftPadding: 8
            width: parent.width

            Text {
                text: "Active Preset: Active Monitor"
                font.pixelSize: 15
                color: Constants.textPrimaryColor
                anchors.verticalCenter: parent.verticalCenter
            }
        }

        Row {
            height: parent.height / 3 + 8
            spacing: 16
            width: parent.width

            Rectangle {
                width: parent.width
                height: parent.height
                radius: Constants.buttonRadius
                color: Constants.cardBackgroundColor
                border.color: Constants.cardBorderColor
                border.width: 1

                Column {
                    id: listeningColumn
                    anchors.fill: parent
                    anchors.margins: 16
                    anchors.verticalCenter: parent.verticalCenter
                    Text {
                        text: "Console:"
                        font.pixelSize: 15
                        font.bold: true
                        color: Constants.textPrimaryColor
                    }
                }
            }
        }
    }

    Button {
        id: emergencyStopButton
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        anchors.margins: 24
        height: parent.height / 7
        onClicked: root.emergencyStopClicked()

        contentItem: Text {
            text: "Emergency Stop"
            color: Constants.textPrimaryColor
            font.pixelSize: 14
            font.bold: true
            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter
        }
        background: Rectangle {
            radius: Constants.buttonRadius
            // Emergency stop stays this exact red no matter what theme
            // the rest of the app uses.
            color: Constants.dangerColor
        }
    }
}
