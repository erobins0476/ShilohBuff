import QtQuick
import QtQuick.Controls
// Constants.qml lives one folder up (in the project root).
import "../"

Rectangle {
    id: root
    color: Constants.cardBackgroundColor
    radius: Constants.cardRadius
    border.color: Constants.cardBorderColor
    border.width: 2

    property string lastHeardText: "\"Raise Monitor\""
    property string selectedPreset: "Preset 2"

    signal viewHistoryClicked
    signal controlGesturesClicked
    signal voiceCommandsClicked
    signal presetSelected(string name)

    Column {
        anchors.fill: parent
        anchors.margins: 24
        spacing: 14

        Text {
            text: "Voice & Gesture"
            font.pixelSize: 20
            font.bold: true
            color: Constants.textPrimaryColor
        }

        Item {
            width: 1
            height: 4
        }


        // Listening indicator card-within-a-card
        Rectangle {
            width: parent.width
            height: listeningColumn.implicitHeight + 32
            radius: Constants.buttonRadius
            color: Constants.cardBackgroundColor
            border.color: Constants.cardBorderColor
            border.width: 1

            Column {
                id: listeningColumn
                anchors.fill: parent
                anchors.margins: 16
                spacing: 10

                Row {
                    spacing: 10
                    Rectangle {
                        width: 34
                        height: 34
                        radius: 17
                        // Active/listening tint from the theme, instead
                        // of a flat light color.
                        color: Constants.activeTintColor
                        anchors.verticalCenter: parent.verticalCenter
                        Rectangle {
                            width: 12
                            height: 12
                            radius: 6
                            color: Constants.primaryColor
                            anchors.centerIn: parent
                        }
                    }
                    Column {
                        anchors.verticalCenter: parent.verticalCenter
                        Text {
                            text: "LISTENING"
                            font.pixelSize: 13
                            font.bold: true
                            font.letterSpacing: 0.5
                            color: Constants.primaryColor
                        }
                    }
                }

                Rectangle {
                    width: parent.width
                    height: 1
                    color: Constants.cardBorderColor
                }

                Row {
                    spacing: 6
                    Text {
                        text: "Last heard:"
                        font.pixelSize: 14
                        color: Constants.textPrimaryColor
                    }
                    Text {
                        text: root.lastHeardText
                        font.pixelSize: 14
                        font.bold: true
                        // "Heard something" is an active/listening state,
                        // so it uses the theme's online/active green.
                        color: Constants.onlineColor
                    }
                }
            }
        }

        Item {
            width: 1
            height: 4
        }

        Button {
            id: historyButton
            text: "View Command History"
            width: parent.width
            height: Constants.buttonHeight
            onClicked: root.viewHistoryClicked()
            contentItem: Text {
                text: historyButton.text
                color: Constants.textPrimaryColor
                font.pixelSize: 14
                horizontalAlignment: Text.AlignHCenter
                verticalAlignment: Text.AlignVCenter
            }
            background: Rectangle {
                radius: Constants.buttonRadius
                color: Constants.cardBackgroundColor
                border.color: Constants.cardBorderColor
                border.width: 1
            }
        }

        Button {
            id: gesturesButton
            text: "Gesture Control Center"
            width: parent.width
            height: Constants.buttonHeight
            onClicked: root.controlGesturesClicked()
            contentItem: Text {
                text: gesturesButton.text
                color: Constants.textPrimaryColor
                font.pixelSize: 14
                horizontalAlignment: Text.AlignHCenter
                verticalAlignment: Text.AlignVCenter
            }
            background: Rectangle {
                radius: Constants.buttonRadius
                color: Constants.cardBackgroundColor
                border.color: Constants.cardBorderColor
                border.width: 1
            }
        }

        Button {
            id: voiceButton
            text: "Voice Command Center"
            width: parent.width
            height: Constants.buttonHeight
            onClicked: root.voiceCommandsClicked()
            contentItem: Text {
                text: voiceButton.text
                color: Constants.textPrimaryColor
                font.pixelSize: 14
                horizontalAlignment: Text.AlignHCenter
                verticalAlignment: Text.AlignVCenter
            }
            background: Rectangle {
                radius: Constants.buttonRadius
                color: Constants.cardBackgroundColor
                border.color: Constants.cardBorderColor
                border.width: 1
            }
        }

        Button {
            id: assistantButton
            text: "Customize Computer Assistant"
            width: parent.width
            height: Constants.buttonHeight
            onClicked: root.openAssistantMenu()
            contentItem: Text {
                text: assistantButton.text
                color: Constants.textPrimaryColor
                font.pixelSize: 14
                horizontalAlignment: Text.AlignHCenter
                verticalAlignment: Text.AlignVCenter
            }
            background: Rectangle {
                radius: Constants.buttonRadius
                color: Constants.cardBackgroundColor
                border.color: Constants.cardBorderColor
                border.width: 1
            }
        }
    }
}
