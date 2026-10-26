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
        id: topContent
        anchors.top: parent.top
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.margins: 20
        spacing: 8

        Text {
            text: "Voice & Gesture"
            font.pixelSize: 20
            font.bold: true
            color: Constants.textPrimaryColor
        }

        Item {
            width: 1
            height: 1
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
                        width: 20
                        height: 20
                        radius: 10
                        // Active/listening tint from the theme, instead
                        // of a flat light color.
                        color: Constants.activeTintColor
                        anchors.verticalCenter: parent.verticalCenter
                        Rectangle {
                            width: 8
                            height: 8
                            radius: 4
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

        Row {
            spacing: 8
            width: parent.width

            Rectangle {
                id: historyButton
                width: parent.width / 2 - parent.spacing / 2
                height: Constants.buttonHeight * 1.25
                radius: Constants.buttonRadius
                border.color: Constants.cardBorderColor
                border.width: 1
                color: historyButtonMouseArea.containsMouse
                    ? Constants.cardBorderColor
                    : Constants.cardBackgroundColor

                Column {
                    anchors.verticalCenter: parent.verticalCenter
                    anchors.horizontalCenter: parent.horizontalCenter
                    anchors.leftMargin: 12
                    spacing: 2

                    Text {
                        text: "View Command History"
                        color: Constants.textPrimaryColor
                        font.pixelSize: 14
                        width: 125
                        wrapMode: Text.WordWrap
                        horizontalAlignment: Text.AlignHCenter
                    }
                }

                MouseArea {
                    id: historyButtonMouseArea
                    anchors.fill: parent
                    hoverEnabled: true
                    onClicked: root.viewHistoryClicked()
                }
            }

            Rectangle {
                id: gesturesButton
                width: parent.width / 2 - parent.spacing / 2
                height: Constants.buttonHeight * 1.25
                radius: Constants.buttonRadius
                border.color: Constants.cardBorderColor
                border.width: 1
                color: gesturesButtonMouseArea.containsMouse
                    ? Constants.cardBorderColor
                    : Constants.cardBackgroundColor

                Column {
                    anchors.verticalCenter: parent.verticalCenter
                    anchors.horizontalCenter: parent.horizontalCenter
                    anchors.leftMargin: 12
                    spacing: 2

                    Text {
                        text: "Gesture Control Center"
                        color: Constants.textPrimaryColor
                        font.pixelSize: 14
                        width: 125
                        wrapMode: Text.WordWrap
                        horizontalAlignment: Text.AlignHCenter
                    }
                }

                MouseArea {
                    id: gesturesButtonMouseArea
                    anchors.fill: parent
                    hoverEnabled: true
                    onClicked: root.viewHistoryClicked()
                }
            }
        }

        Row {
            spacing: 8
            width: parent.width

            Rectangle {
                id: voiceButton
                width: parent.width / 2 - parent.spacing / 2
                height: Constants.buttonHeight * 1.25
                radius: Constants.buttonRadius
                border.color: Constants.cardBorderColor
                border.width: 1
                color: voiceButtonMouseArea.containsMouse
                    ? Constants.cardBorderColor
                    : Constants.cardBackgroundColor

                Column {
                    anchors.verticalCenter: parent.verticalCenter
                    anchors.horizontalCenter: parent.horizontalCenter
                    anchors.leftMargin: 12
                    spacing: 2

                    Text {
                        text: "Voice Command Center"
                        color: Constants.textPrimaryColor
                        font.pixelSize: 15
                        width: 125
                        wrapMode: Text.WordWrap
                        horizontalAlignment: Text.AlignHCenter
                    }
                }

                MouseArea {
                    id: voiceButtonMouseArea
                    anchors.fill: parent
                    hoverEnabled: true
                    onClicked: root.viewHistoryClicked()
                }
            }
            
            Rectangle {
                id: assistantButton
                width: parent.width / 2 - parent.spacing / 2
                height: Constants.buttonHeight * 1.25
                radius: Constants.buttonRadius
                border.color: Constants.cardBorderColor
                border.width: 1
                color: assistantButtonMouseArea.containsMouse
                    ? Constants.cardBorderColor
                    : Constants.cardBackgroundColor

                Column {
                    anchors.verticalCenter: parent.verticalCenter
                    anchors.horizontalCenter: parent.horizontalCenter
                    anchors.leftMargin: 12
                    spacing: 2

                    Text {
                        text: "Customize Computer Assistant"
                        color: Constants.textPrimaryColor
                        font.pixelSize: 14
                        width: 150
                        wrapMode: Text.WordWrap
                        horizontalAlignment: Text.AlignHCenter
                    }
                }

                MouseArea {
                    id: assistantButtonMouseArea
                    anchors.fill: parent
                    hoverEnabled: true
                    onClicked: root.viewHistoryClicked()
                }
            }   
        }
    }
}
