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

    signal saved(string assistantName, string assistantModel, string deskName, int volume)

    function save() {
        var newAssistantName = targetAssistantName.text.trim()
        var newDeskName = targetDeskName.text.trim()
        root.saved(newAssistantName, assistantModelCombo.selected, newDeskName, volumeSlider.value)
        root.close()
    }

    onAboutToShow: {
        var settings = controller.settings
        targetAssistantName.text = settings["Assistant Name"]
        root.selectedVoice = settings["Assistant Model"]
        targetDeskName.text = settings["Desk Name"]
        volumeSlider.value = settings["Volume"]
    }

    Overlay.modal: Rectangle { color: "#99000000" }

    readonly property int contentInset: 12

    enter: Transition { NumberAnimation { property: "opacity"; from: 0; to: 1; duration: 150 } }
    exit:  Transition { NumberAnimation { property: "opacity"; from: 1; to: 0; duration: 150 } }
    
    readonly property var voiceOptions: ["American Woman", "American Man", "British Woman", "British Man"]
    property string selectedVoice: "American Woman"

    component StyledCombo: ComboBox {
        id: combo
        property string selected: ""
        implicitHeight: Constants.buttonHeight - 8
        font.pixelSize: 14

        function syncIndex() {
            var i = find(selected)
            currentIndex = i >= 0 ? i : 0
        }
        onSelectedChanged: syncIndex()
        onModelChanged: syncIndex()
        Component.onCompleted: syncIndex()

        background: Rectangle {
            radius: Constants.buttonRadius
            color: combo.hovered ? Constants.cardBorderColor : Constants.cardBackgroundColor
            border.color: combo.visualFocus ? Constants.primaryColor : Constants.cardBorderColor
            border.width: 1
        }

        contentItem: Text {
            leftPadding: 10
            rightPadding: 26
            text: combo.displayText
            font: combo.font
            color: combo.displayText === "None" ? Constants.textMutedColor : Constants.textPrimaryColor
            verticalAlignment: Text.AlignVCenter
            elide: Text.ElideRight
        }

        indicator: Text {
            x: combo.width - width - 10
            y: (combo.height - height) / 2
            text: "\u25BE"
            font.pixelSize: 12
            color: Constants.textMutedColor
        }

        delegate: ItemDelegate {
            id: optionRow
            width: combo.width
            height: 30
            highlighted: combo.highlightedIndex === index

            contentItem: Text {
                text: modelData
                font: combo.font
                color: Constants.textPrimaryColor
                verticalAlignment: Text.AlignVCenter
                leftPadding: 4
            }
            background: Rectangle {
                color: optionRow.highlighted ? Constants.cardBorderColor : "transparent"
                radius: 4
            }
        }

        popup: Popup {
            y: combo.height + 2
            width: combo.width
            implicitHeight: Math.min(contentItem.implicitHeight + 2, 220)
            padding: 1

            contentItem: ListView {
                clip: true
                implicitHeight: contentHeight
                model: combo.popup.visible ? combo.delegateModel : null
                currentIndex: combo.highlightedIndex
                ScrollBar.vertical: ScrollBar { }
            }
            background: Rectangle {
                color: Constants.cardBackgroundColor
                border.color: Constants.cardBorderColor
                radius: Constants.buttonRadius
            }
        }
    }

    background: Rectangle {
        color: Constants.cardBackgroundColor
        radius: Constants.cardRadius
        border.color: Constants.cardBorderColor
        border.width: 2
    }

    contentItem: ColumnLayout {
        spacing: 20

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
            spacing: 12

            
            Text {
                text: "Set Assistant Name"
                font.pixelSize: 14
                font.bold: true
                color: Constants.textPrimaryColor
            }

            Row {
                Layout.fillWidth: true

                TextField {
                    id: targetAssistantName
                    width: parent.width
                    height: Constants.buttonHeight - 8
                    placeholderText: "Enter new assistant name"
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
                text: "Choose Assistant Voice Model"
                font.pixelSize: 14
                font.bold: true
                color: Constants.textPrimaryColor
            }
            
            StyledCombo {
                id: assistantModelCombo
                Layout.fillWidth: true
                Layout.alignment: Qt.AlignVCenter
                model: root.voiceOptions
                selected: root.selectedVoice
                onActivated: function(i) { root.selectedVoice = currentText }
            }

            Text {
                text: "Set Desk Name"
                font.pixelSize: 14
                font.bold: true
                color: Constants.textPrimaryColor
            }

            Row {
                Layout.fillWidth: true

                TextField {
                    id: targetDeskName
                    width: parent.width
                    height: Constants.buttonHeight - 8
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

            RowLayout {
                Layout.fillWidth: true

                Text {
                    text: "Set Speaker Volume"
                    font.pixelSize: 14
                    font.bold: true
                    color: Constants.textPrimaryColor
                    Layout.rightMargin: 16
                    Layout.alignment: Qt.AlignVCenter
                }

                Item {
                    id: volumeSlider
                    Layout.fillWidth: true
                    Layout.preferredHeight: 32
                    Layout.rightMargin: 8

                    property int from: 0
                    property int to: 100
                    property int value: 50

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
                    }
                }

                Text {
                    text: volumeSlider.value + "%"
                    font.pixelSize: 14
                    color: Constants.textPrimaryColor
                    Layout.alignment: Qt.AlignVCenter
                }

                Item {
                    id: volumeIcon
                    Layout.preferredWidth: 22
                    Layout.preferredHeight: 22
                    Layout.alignment: Qt.AlignVCenter
                    Layout.rightMargin: 8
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
            
            Item { Layout.fillHeight: true }
            
            RowLayout {
                Layout.fillWidth: true
                Layout.preferredHeight: Constants.buttonHeight - 8
                Layout.bottomMargin: 8


                Item { Layout.fillWidth: true }

                Rectangle {
                    id: settingsButton
                    Layout.preferredWidth: parent.width * 0.25
                    Layout.preferredHeight: Constants.buttonHeight - 8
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