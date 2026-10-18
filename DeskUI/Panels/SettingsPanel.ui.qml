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

    signal setDateTimeClicked
    signal setDeskNameClicked
    signal cameraMicToggleClicked
    signal speakerClicked
    signal openSettingsClicked

    Column {
        anchors.fill: parent
        anchors.margins: 20
        spacing: 6

        Text {
            text: "Settings"
            font.pixelSize: 20
            font.bold: true
            color: Constants.textPrimaryColor
        }

        Item {
            width: 1
            height: 2
        }

        Column {
            height: parent.height - 54
            width: parent.width
            leftPadding: 8
            spacing: 8

            Row {
                height: parent.height / 4 - parent.spacing / 4
                spacing: 16
                width: parent.width

                Text {
                    text: cameraToggle.checked ? "Camera Status: Online" : "Camera Status: Offline"
                    font.pixelSize: 15
                    color: Constants.textPrimaryColor
                    verticalAlignment: Text.AlignVCenter
                }

                Switch {
                    id: cameraToggle
                    checked: false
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
                height: parent.height / 4 - parent.spacing / 4
                spacing: 16
                width: parent.width

                Text {
                    text: micToggle.checked ? "Microphone Status: Online" : "Microphone Status: Offline"
                    font.pixelSize: 15
                    color: Constants.textPrimaryColor
                    verticalAlignment: Text.AlignVCenter
                }

                Switch {
                    id: micToggle   
                    checked: false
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
                width: parent.width - parent.spacing - 8
                spacing: 8
                height: parent.height / 4 - parent.spacing / 4

                TextField {
                    id: targetDeskName
                    width: parent.width * 0.60 - parent.spacing / 2
                    height: parent.height
                    placeholderText: "Enter new desk name"
                    color: Constants.textPrimaryColor
                    placeholderTextColor: Constants.textMutedColor
                    horizontalAlignment: Text.AlignLeft
                    verticalAlignment: Text.AlignVCenter
                    font.pixelSize: 14
                    validator: DoubleValidator {
                        bottom: 0
                        top: 23
                        decimals: 0
                    }

                    background: Rectangle {
                        radius: Constants.buttonRadius
                        color: Constants.cardBackgroundColor
                        border.color: Constants.cardBorderColor
                        border.width: 1
                    }
                }

                
                Rectangle {
                    id: deskNameButton
                    width: parent.width * 0.40 - parent.spacing / 2
                    height: parent.height
                    radius: Constants.buttonRadius
                    border.color: Constants.cardBorderColor
                    border.width: 1
                    color: deskNameButtonMouseArea.containsMouse
                        ? Constants.cardBorderColor
                        : Constants.cardBackgroundColor

                    Column {
                        anchors.verticalCenter: parent.verticalCenter
                        anchors.horizontalCenter: parent.horizontalCenter
                        anchors.leftMargin: 12
                        spacing: 2

                        Text {
                            text: "Set Desk Name"
                            color: Constants.textPrimaryColor
                            font.pixelSize: 14
                        }
                    }

                    MouseArea {
                        id: deskNameButtonMouseArea
                        anchors.fill: parent
                        hoverEnabled: true
                        onClicked: root.setDeskNameClicked()
                    }
                }
            }

            Row {
                width: parent.width - parent.spacing - 8
                spacing: 8
                height: parent.height / 4 - parent.spacing / 4

                Item {
                    id: volumeSlider

                    width: parent.width * 0.60 - parent.spacing / 2
                    height: Constants.buttonHeight
                    anchors.verticalCenter: parent.verticalCenter

                    property real value: 0
                    property real from: 0
                    property real to: 100

                    Rectangle {
                        id: track
                        anchors.verticalCenter: parent.verticalCenter
                        anchors.left: parent.left
                        anchors.right: parent.right

                        height: 6
                        radius: height / 2
                        color: Constants.cardBorderColor

                        Rectangle {
                            width: handle.x + handle.width / 2
                            height: parent.height
                            radius: height / 2
                            color: Constants.textMutedColor
                        }
                    }

                    Rectangle {
                        id: handle

                        width: 18
                        height: 18
                        radius: Constants.buttonRadius

                        x: (volumeSlider.value - volumeSlider.from)
                        / (volumeSlider.to - volumeSlider.from)
                        * (track.width - width)

                        anchors.verticalCenter: track.verticalCenter

                        color: mouseArea.pressed
                            ? Constants.textPrimaryColor
                            : Constants.textMutedColor

                        border.color: Constants.cardBorderColor
                        border.width: 1

                        Behavior on x {
                            NumberAnimation {
                                duration: 75
                            }
                        }

                        MouseArea {
                            id: mouseArea

                            anchors.fill: parent
                            hoverEnabled: true

                            drag.target: handle
                            drag.axis: Drag.XAxis
                            drag.minimumX: 0
                            drag.maximumX: track.width - handle.width

                            onPositionChanged: {
                                if (pressed) {
                                    volumeSlider.value =
                                        volumeSlider.from +
                                        (handle.x / (track.width - handle.width)) *
                                        (volumeSlider.to - volumeSlider.from)
                                }
                            }
                        }
                    }

                    MouseArea {
                        anchors.fill: track
                        z: -1

                        onClicked: function(mouse) {
                            var position = mouse.x
                            position = Math.max(0, Math.min(track.width, position))

                            volumeSlider.value =
                                volumeSlider.from +
                                (position / track.width) *
                                (volumeSlider.to - volumeSlider.from)
                        }
                    }
                }

                Rectangle {
                    id: speakerButton
                    width: parent.width * 0.40 - parent.spacing / 2
                    height: parent.height
                    radius: Constants.buttonRadius
                    border.color: Constants.cardBorderColor
                    border.width: 1
                    color: speakerButtonMouseArea.containsMouse
                        ? Constants.cardBorderColor
                        : Constants.cardBackgroundColor

                    Column {
                        anchors.verticalCenter: parent.verticalCenter
                        anchors.horizontalCenter: parent.horizontalCenter
                        anchors.leftMargin: 12
                        spacing: 2

                        Text {
                            text: "Set Volume"
                            color: Constants.textPrimaryColor
                            font.pixelSize: 14
                        }
                    }

                    MouseArea {
                        id: speakerButtonMouseArea
                        anchors.fill: parent
                        hoverEnabled: true
                        onClicked: root.speakerClicked()
                    }
                }
            }
        }
    }
}
