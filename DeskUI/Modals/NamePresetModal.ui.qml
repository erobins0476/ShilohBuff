import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Shapes
import "../"

Popup {
    id: root
    modal: true
    focus: true
    closePolicy: Popup.CloseOnEscape
    anchors.centerIn: Overlay.overlay
    width: 320
    height: 120
    padding: 20

    property bool nameTaken: false

    function save() {
        var name = targetPresetName.text.trim()
        if (name === "")
            return
        if (controller.createPresetFromCurrent(name))
            root.close()
        else
            nameTaken = true
    }

    onAboutToShow: {
        targetPresetName.text = ""
        nameTaken = false
    }

    onOpened: targetPresetName.forceActiveFocus()

    Overlay.modal: Rectangle { color: "#99000000" }

    readonly property int contentInset: 8

    enter: Transition { NumberAnimation { property: "opacity"; from: 0; to: 1; duration: 150 } }
    exit:  Transition { NumberAnimation { property: "opacity"; from: 1; to: 0; duration: 150 } }

    background: Rectangle {
        color: Constants.cardBackgroundColor
        radius: Constants.cardRadius
        border.color: Constants.cardBorderColor
        border.width: 2
    }

    contentItem: ColumnLayout {

        RowLayout {
            Layout.fillWidth: true
            Layout.leftMargin: root.contentInset
            Layout.rightMargin: root.contentInset
            Layout.topMargin: root.contentInset
            spacing: 8

            TextField {
                id: targetPresetName
                Layout.fillWidth: true
                Layout.preferredHeight: Constants.buttonHeight
                placeholderText: "Enter new preset name"
                color: Constants.textPrimaryColor
                placeholderTextColor: Constants.textMutedColor
                horizontalAlignment: Text.AlignLeft
                verticalAlignment: Text.AlignVCenter
                font.pixelSize: 14
                onTextChanged: root.nameTaken = false
                onAccepted: root.save()

                background: Rectangle {
                    radius: Constants.buttonRadius
                    color: Constants.cardBackgroundColor
                    border.color: Constants.cardBorderColor
                    border.width: 1
                }
            }

            Rectangle {
                id: namePresetButton
                Layout.preferredWidth: Constants.buttonHeight
                Layout.preferredHeight: Constants.buttonHeight
                radius: Constants.buttonRadius
                border.color: Constants.cardBorderColor
                border.width: 1
                color: namePresetButtonMouseArea.containsMouse
                    ? Constants.cardBorderColor
                    : Constants.cardBackgroundColor

                Item {
                    id: checkIcon
                    anchors.centerIn: parent
                    width: 20
                    height: 20

                    Shape {
                        width: 24
                        height: 24
                        scale: checkIcon.width / 24
                        transformOrigin: Item.TopLeft
                        layer.enabled: true
                        layer.samples: 4

                        ShapePath {
                            fillColor: Constants.textPrimaryColor
                            strokeColor: "transparent"
                            fillRule: ShapePath.OddEvenFill
                            PathSvg {
                                path: "M21 7 9 19l-5.5-5.5 1.41-1.41L9 16.17 19.59 5.59z"
                            }
                        }
                    }
                }

                MouseArea {
                    id: namePresetButtonMouseArea
                    anchors.fill: parent
                    hoverEnabled: true
                    onClicked: root.save()
                }
            }
        }

        Text {
            Layout.fillWidth: true
            Layout.leftMargin: root.contentInset
            Layout.rightMargin: root.contentInset
            text: root.nameTaken ? "A preset with that name already exists" : "Each preset must have a unique name"
            color: root.nameTaken ? Constants.dangerColor : Constants.textMutedColor
            font.pixelSize: 12
        }

        Item { Layout.fillHeight: true }
    } 
}