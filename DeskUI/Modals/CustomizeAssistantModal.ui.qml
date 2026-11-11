import QtQuick
import QtQuick.Controls
import "../"

Popup {
    id: root
    modal: true
    focus: true
    closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutside
    anchors.centerIn: Overlay.overlay
    width: 520
    height: 380
    padding: 20

    Overlay.modal: Rectangle { color: "#99000000" }    // the dimmed backdrop

    enter: Transition { NumberAnimation { property: "opacity"; from: 0; to: 1; duration: 150 } }
    exit:  Transition { NumberAnimation { property: "opacity"; from: 1; to: 0; duration: 150 } }

    background: Rectangle {
        color: Constants.cardBackgroundColor
        radius: Constants.cardRadius
        border.color: Constants.cardBorderColor
        border.width: 2
    }

    contentItem: Column {
        spacing: 12
        width: parent.width
        height: parent.height

        Text {
            text: "Gesture Control Center"
            font.pixelSize: 20
            font.bold: true
            color: Constants.textPrimaryColor
        }
 
        Item {
            width: 1
            height: 4
        }

        Rectangle {
            id: consoleBox 
            width: parent.width
            height: parent.height * 0.8
            color: Constants.cardBackgroundColor

            ListView {
                id: consoleList
                anchors.fill: parent
                anchors.margins: 16
                clip: true
                spacing: 8
                model: controller.gestures
                ScrollBar.vertical: ScrollBar {}

                delegate: Text {
                    width: consoleList.width
                    wrapMode: Text.WordWrap
                    font.pixelSize: 14
                    color: Constants.textPrimaryColor
                    text: modelData
                }
            }
        }
    }
}