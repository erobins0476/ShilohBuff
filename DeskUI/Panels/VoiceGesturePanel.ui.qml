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
    signal presetSelected(string name)
    
    property alias consoleModel: consoleListModel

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
            height: 4
        }

        Row {
            spacing: 8
            width: parent.width

            Rectangle {
                id: historyButton
                width: parent.width / 2 - parent.spacing / 2
                height: Constants.buttonHeight * 1.5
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
                    onClicked: form.commandHistoryModal.open()
                }
            }

            Rectangle {
                id: gesturesButton
                width: parent.width / 2 - parent.spacing / 2
                height: Constants.buttonHeight * 1.5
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
                    onClicked: form.gestureControlModal.open()
                }
            }
        }

        Rectangle {
            id: consoleBox 
            width: parent.width
            height: parent.height * 0.72
            radius: Constants.buttonRadius
            color: Constants.cardBackgroundColor
            border.color: Constants.cardBorderColor
            border.width: 1

            ListView {
                id: consoleList
                anchors.fill: parent
                anchors.margins: 16
                clip: true
                spacing: 8
                boundsBehavior: Flickable.StopAtBounds
                model: ListModel { id: consoleListModel }
                onCountChanged: Qt.callLater(positionViewAtBeginning)

                delegate: Text {
                    width: consoleList.width
                    wrapMode: Text.WordWrap
                    textFormat: Text.RichText
                    font.pixelSize: 14
                    color: key === "Online"  ? Constants.onlineColor
                        : key === "Offline" ? Constants.dangerColor
                        : Constants.textPrimaryColor

                    function esc(s) {
                        return s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
                    }
                    function rx(s) {
                        return s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")
                    }

                    text: {
                        var safe = esc(message).replace(/("[^"]*")|(\d)"/g, function(m, quoted, digit) { return quoted || digit + "%" })
                        var pattern = "\\d+(?:\\.\\d+)?%"

                        if (key === "Stop" || key === "Emergency Stop")
                            return safe.replace(/\bstop\b/gi,
                                "<span style='color:" + Constants.dangerColor + ";'>$&</span>")

                        var highlightKey = key !== "Online" && key !== "Offline"
                                        && key !== "None" && key !== ""
                        if (highlightKey)
                            pattern = rx(esc(key)) + "|" + pattern

                        var span = "<span style='color:" + Constants.primaryColor + ";'>$1</span>"
                        return safe.replace(new RegExp("(" + pattern + ")", "g"), span)
                    }
                }
            }

            Rectangle {
                anchors.top: consoleList.top
                anchors.left: consoleList.left
                anchors.right: consoleList.right
                height: 28
                opacity: Math.min(1, Math.max(0, consoleList.contentY / height))
                gradient: Gradient {
                    GradientStop { position: 0.0; color: consoleBox.color }
                    GradientStop { position: 1.0; color: Qt.rgba(consoleBox.color.r, consoleBox.color.g, consoleBox.color.b, 0) }
                }
            }

            Rectangle {
                anchors.bottom: consoleList.bottom
                anchors.left: consoleList.left
                anchors.right: consoleList.right
                height: 28
                opacity: Math.min(1, Math.max(0,
                        (consoleList.contentHeight - consoleList.height - consoleList.contentY) / height))
                gradient: Gradient {
                    GradientStop { position: 0.0; color: Qt.rgba(consoleBox.color.r, consoleBox.color.g, consoleBox.color.b, 0) }
                    GradientStop { position: 1.0; color: consoleBox.color }
                }
            }
        }
    }
}
