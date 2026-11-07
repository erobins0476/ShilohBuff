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
    width: 640
    height: 440
    padding: 20
        
    signal setDeskNameClicked
    signal speakerClicked
    signal openSettingsClicked

    signal saved(string deskName)

    function save() {
        var name = targetDeskName.text.trim()
        if (name !== "")
            root.saved(name)
        root.close()
    }

    onAboutToShow: {
        var v = controller.systemVolume()
        if (v >= 0)
            volumeSlider.value = v
    }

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

        RowLayout {
            Layout.fillWidth: true

            Text {
                Layout.fillWidth: true
                text: "Settings"
                font.pixelSize: 20
                font.bold: true
                color: Constants.textPrimaryColor
            }

            Rectangle {
                width: 32
                height: 32
                radius: 16
                color: closeMouse.containsMouse ? Constants.cardBorderColor : "transparent"

                Text {
                    anchors.centerIn: parent
                    anchors.verticalCenterOffset: -2
                    text: "×"
                    font.pixelSize: 24
                    font.bold: true
                    color: Constants.textPrimaryColor
                }
                MouseArea {
                    id: closeMouse
                    anchors.fill: parent
                    hoverEnabled: true
                    onClicked: root.close()
                }
            }
        }

        ColumnLayout {
            Layout.leftMargin: root.contentInset
            Layout.rightMargin: root.contentInset + 4
            Layout.fillWidth: true
            spacing: 16

            Text {
                text: "Set Desk Name"
                font.pixelSize: 14
                font.bold: true
                color: Constants.textPrimaryColor
            }

            Row {
                Layout.fillWidth: true
                spacing: 8

                TextField {
                    id: targetDeskName
                    width: parent.width
                    height: Constants.buttonHeight
                    placeholderText: "Enter new desk name"
                    color: Constants.textPrimaryColor
                    placeholderTextColor: Constants.textMutedColor
                    horizontalAlignment: Text.AlignLeft
                    verticalAlignment: Text.AlignVCenter
                    font.pixelSize: 14
                    onAccepted: root.save()

                    background: Rectangle {
                        radius: Constants.buttonRadius
                        color: Constants.cardBackgroundColor
                        border.color: Constants.cardBorderColor
                        border.width: 1
                    }
                }
            }

            Text {
                text: "Set Speaker Volume"
                font.pixelSize: 14
                font.bold: true
                color: Constants.textPrimaryColor
                Layout.topMargin: 8
            }

            RowLayout {
                Layout.fillWidth: true
                spacing: 12

                Item {
                    id: volumeSlider
                    Layout.fillWidth: true
                    Layout.preferredHeight: 32
                    Layout.alignment: Qt.AlignVCenter

                    property int from: 0
                    property int to: 100
                    property int value: 50
                    signal committed(int level)
                    onCommitted: function(level) { controller.setSystemVolume(level) }

                    Rectangle {
                        id: track
                        anchors.left: parent.left
                        anchors.right: parent.right
                        anchors.verticalCenter: parent.verticalCenter
                        height: 6
                        radius: 3
                        color: Constants.cardBorderColor

                        Rectangle {
                            width: handle.x + handle.width / 2
                            height: parent.height
                            radius: parent.radius
                            color: Constants.primaryColor
                        }
                    }

                    Rectangle {
                        id: handle
                        width: 20
                        height: 20
                        radius: 10
                        anchors.verticalCenter: parent.verticalCenter
                        color: Constants.textPrimaryColor
                        border.color: Constants.primaryColor
                        border.width: 2
                        scale: dragArea.pressed ? 1.15 : 1.0

                        x: (volumeSlider.value - volumeSlider.from)
                        / (volumeSlider.to - volumeSlider.from)
                        * (track.width - width)

                        Behavior on scale { NumberAnimation { duration: 100 } }
                        Behavior on x {
                            enabled: !dragArea.pressed          // no lag while dragging
                            NumberAnimation { duration: 100 }
                        }
                    }

                    // Value bubble that floats above the handle
                    Rectangle {
                        id: bubble
                        width: Math.max(32, bubbleText.implicitWidth + 16)
                        height: 22
                        radius: 6
                        color: Constants.textPrimaryColor
                        x: handle.x + handle.width / 2 - width / 2
                        y: handle.y - height - 8
                        opacity: (dragArea.pressed || dragArea.containsMouse) ? 1 : 0

                        Behavior on opacity { NumberAnimation { duration: 120 } }

                        Rectangle {                              // little pointer under the bubble
                            width: 8
                            height: 8
                            rotation: 45
                            color: parent.color
                            anchors.horizontalCenter: parent.horizontalCenter
                            y: parent.height - 4
                        }

                        Text {
                            id: bubbleText
                            anchors.centerIn: parent
                            text: volumeSlider.value
                            color: Constants.cardBackgroundColor
                            font.pixelSize: 12
                            font.bold: true
                        }
                    }

                    MouseArea {
                        id: dragArea
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor

                        function update(mx) {
                            var usable = track.width - handle.width
                            var ratio = Math.max(0, Math.min(1, (mx - handle.width / 2) / usable))
                            volumeSlider.value = Math.round(
                                volumeSlider.from + ratio * (volumeSlider.to - volumeSlider.from))
                        }

                        onPressed: function(mouse) { update(mouse.x) }
                        onPositionChanged: function(mouse) { if (pressed) update(mouse.x) }
                        onReleased: volumeSlider.committed(volumeSlider.value)
                    }
                }

                Item {
                    id: volumeIcon
                    Layout.preferredWidth: 22
                    Layout.preferredHeight: 22
                    Layout.alignment: Qt.AlignVCenter
                    opacity: volumeSlider.value === 0 ? 0.4 : 1.0

                    Shape {
                        width: 24
                        height: 24
                        scale: volumeIcon.width / 24
                        transformOrigin: Item.TopLeft
                        layer.enabled: true
                        layer.samples: 4

                        ShapePath {
                            fillColor: Constants.textPrimaryColor
                            strokeColor: "transparent"
                            fillRule: ShapePath.OddEvenFill
                            PathSvg {
                                path: "M14 3.23v2.06c2.89.86 5 3.54 5 6.71s-2.11 5.84-5 6.7v2.07c4-.91 7-4.49 7-8.77s-3-7.86-7-8.77M16.5 12c0-1.77-1-3.29-2.5-4.03V16c1.5-.71 2.5-2.24 2.5-4M3 9v6h4l5 5V4L7 9z"
                            }
                        }
                    }
                }
            }

            Item {
                Layout.fillHeight: true
            }

            RowLayout {
                Layout.fillWidth: true
                Layout.preferredHeight: Constants.buttonHeight

                Item {
                    Layout.fillWidth: true
                }

                Rectangle {
                    id: settingsButton
                    Layout.preferredWidth: parent.width * 0.25
                    Layout.preferredHeight: Constants.buttonHeight
                    radius: Constants.buttonRadius
                    border.color: Constants.cardBorderColor
                    border.width: 1
                    color: settingsButtonMouseArea.containsMouse
                        ? Constants.cardBorderColor
                        : Constants.cardBackgroundColor

                    Column {
                        anchors.verticalCenter: parent.verticalCenter
                        anchors.horizontalCenter: parent.horizontalCenter
                        anchors.leftMargin: 12
                        spacing: 2

                        Text {
                            text: "Save Settings"
                            color: Constants.textPrimaryColor
                            font.pixelSize: 14
                            font.bold: true
                        }
                    }

                    MouseArea {
                        id: settingsButtonMouseArea
                        anchors.fill: parent
                        hoverEnabled: true
                        onClicked: root.save()
                    }
                }
            }
        }
    }
}