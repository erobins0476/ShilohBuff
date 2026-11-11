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

    signal clearDeskClicked()
    signal allUpClicked()
    signal addPresetClicked()
    signal modifyPresetsClicked()
    signal createPresetFromCurrent(string name)
    signal presetSelected(string name, real monitorValue, real workbenchValue, real shelfValue)

    property string selectedPreset: ""

    Item {
        id: headerRow
        anchors.top: parent.top
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.margins: 20
        anchors.rightMargin: 8
        height: 32

        Text {
            text: "Presets"
            font.pixelSize: 20
            font.bold: true
            color: Constants.textPrimaryColor
            anchors.left: parent.left
            anchors.verticalCenter: parent.verticalCenter
        }

        Rectangle {
            id: addPresetButton
            width: 32
            height: 32
            radius: 100
            anchors.right: modifyPresetsButton.left

            color: addPresetButtonMouseArea.containsMouse
                ? Constants.cardBorderColor
                : Constants.cardBackgroundColor

            Text {
                text: "+"
                color: Constants.textPrimaryColor
                font.pixelSize: 32
                anchors.centerIn: parent
                anchors.verticalCenter: parent.verticalCenter
            }

            MouseArea {
                id: addPresetButtonMouseArea
                anchors.fill: parent
                hoverEnabled: true
                onClicked: form.namePresetModal.open()
            }

            ToolTip {
                id: addTip
                visible: addPresetButtonMouseArea.containsMouse
                text: "Create Preset"
                x: (parent.width - width) / 2
                y: parent.height - 72

                contentItem: Text {
                    text: addTip.text
                    font.pixelSize: 12
                    color: Constants.textPrimaryColor
                }
                background: Rectangle {
                    color: Constants.cardBorderColor
                    radius: Constants.buttonRadius
                }
            }
        }

        Rectangle {
            id: modifyPresetsButton
            width: 32
            height: 32
            radius: 100
            anchors.right: parent.right

            color: modifyPresetsButtonMouseArea.containsMouse
                ? Constants.cardBorderColor
                : Constants.cardBackgroundColor

            Text {
                text: "⋮"
                color: Constants.textPrimaryColor
                font.pixelSize: 28
                anchors.centerIn: parent
                anchors.verticalCenter: parent.verticalCenter
                anchors.horizontalCenter: parent.horizontalCenter
                anchors.verticalCenterOffset: -1
            }

            MouseArea {
                id: modifyPresetsButtonMouseArea
                anchors.fill: parent
                hoverEnabled: true
                onClicked: form.presetsModal.open()
            }
            
            ToolTip {
                id: presetMenuTip
                visible: modifyPresetsButtonMouseArea.containsMouse
                text: "Edit Presets"
                x: (parent.width - width) / 2
                y: parent.height - 72

                contentItem: Text {
                    text: presetMenuTip.text
                    font.pixelSize: 12
                    color: Constants.textPrimaryColor
                }
                background: Rectangle {
                    color: Constants.cardBorderColor
                    radius: Constants.buttonRadius
                }
            }
        }
    }

    ListView {
        id: presetsListView
        anchors.top: headerRow.bottom
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        anchors.margins: 24
        anchors.topMargin: 12
        clip: true
        spacing: 8
        model: controller.presets

        delegate: Rectangle {
            readonly property bool isSelected: modelData.name === root.selectedPreset
            width: presetsListView.width
            height: Constants.buttonHeight + 8
            radius: Constants.buttonRadius
            border.color: Constants.cardBorderColor
            border.width: 1
            color: isSelected
                ? Qt.rgba(Constants.activeTintColor.r, Constants.activeTintColor.g, Constants.activeTintColor.b, 1)
                : (presetItemMouseArea.containsMouse
                    ? Constants.cardBorderColor
                    : Constants.cardBackgroundColor)

            Column {
                anchors.verticalCenter: parent.verticalCenter
                anchors.horizontalCenter: parent.horizontalCenter
                anchors.leftMargin: 12
                spacing: 2

                Text {
                    text: modelData.name
                    color: Constants.textPrimaryColor
                    font.pixelSize: 14
                }
            }

            MouseArea {
                id: presetItemMouseArea
                anchors.fill: parent
                hoverEnabled: true
                onClicked: controller.setPresetSelected(modelData.name)
            }
        }

        Rectangle {
            anchors.left: presetsListView.left
            anchors.right: presetsListView.right
            anchors.bottom: presetsListView.bottom

            height: 30

            gradient: Gradient {
                GradientStop {
                    position: 0.0
                    color: Qt.rgba(
                        Constants.cardBackgroundColor.r,
                        Constants.cardBackgroundColor.g,
                        Constants.cardBackgroundColor.b,
                        0
                    )
                }

                GradientStop {
                    position: 1.0
                    color: Constants.cardBackgroundColor
                }
            }
        }
    }
}
