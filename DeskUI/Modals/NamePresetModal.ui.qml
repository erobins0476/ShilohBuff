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
    width: 360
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

    readonly property int contentInset: 12

    enter: Transition { NumberAnimation { property: "opacity"; from: 0; to: 1; duration: 150 } }
    exit:  Transition { NumberAnimation { property: "opacity"; from: 1; to: 0; duration: 150 } }

    background: Rectangle {
        color: Constants.cardBackgroundColor
        radius: Constants.cardRadius
        border.color: Constants.cardBorderColor
        border.width: 2
    }

    contentItem: ColumnLayout {
        spacing: 16
        
        Row {
            Layout.preferredWidth: parent.width
            spacing: 8

            TextField {
                id: targetPresetName
                width: parent.width - Constants.buttonHeight - parent.spacing
                height: Constants.buttonHeight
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
                width: Constants.buttonHeight
                height: Constants.buttonHeight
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
    }    

    Text {
        text: root.nameTaken ? "A preset with that name already exists" : ""
        color: Constants.dangerColor
        anchors.bottom: parent.bottom
        font.pixelSize: 12
    }
}