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
    // Fired only for real (non-action) rows — carries the saved heights
    // straight through, so the Logic file doesn't have to look anything up.
    signal presetActivated(int index, real monitorValue, real printerValue)

    property alias presetsModel: presetListModel

    Item {
        id: headerRow
        anchors.top: parent.top
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.margins: 20
        height: 32

        Text {
            text: "Presets"
            font.pixelSize: 20
            font.bold: true
            color: Constants.textPrimaryColor
            anchors.left: parent.left
            anchors.verticalCenter: parent.verticalCenter
        }

        Item {
            width: 1
            height: 4
        }

        Rectangle {
            id: modifyPresetsButton
            width: 20
            height: 32
            radius: 100
            anchors.right: parent.right
            color: modifyPresetsButtonMouseArea.containsMouse
                ? Constants.cardBorderColor
                : Constants.cardBackgroundColor

            Column {
                anchors.verticalCenter: parent.verticalCenter
                anchors.horizontalCenter: parent.horizontalCenter
                anchors.leftMargin: 12
                spacing: 2

                Text {
                    text: "⋮"
                    color: Constants.textPrimaryColor
                    font.pixelSize: 32
                    font.bold: true
                    horizontalAlignment: Text.AlignHCenter
                    verticalAlignment: Text.AlignVCenter
                }
            }

            MouseArea {
                id: modifyPresetsButtonMouseArea
                anchors.fill: parent
                hoverEnabled: true
                onClicked: root.modifyPresetsClicked()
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
        model: presetListModel

        delegate: Rectangle {
            width: presetsListView.width
            height: Constants.buttonHeight + 8
            radius: Constants.buttonRadius
            border.color: Constants.cardBorderColor
            border.width: 1
            color: presetItemMouseArea.containsMouse
                ? Constants.cardBorderColor
                : Constants.cardBackgroundColor

            Column {
                anchors.verticalCenter: parent.verticalCenter
                anchors.horizontalCenter: parent.horizontalCenter
                anchors.leftMargin: 12
                spacing: 2

                Text {
                    text: name
                    color: Constants.textPrimaryColor
                    font.pixelSize: 14
                }
            }

            MouseArea {
                id: presetItemMouseArea
                anchors.fill: parent
                hoverEnabled: true
                onClicked: root.onPresetActivated()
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
    
    ListModel {
        id: presetListModel
        ListElement { name: "Reveal All Compartments"; monitorValue: 12; printerValue: 12; shelfValue: 12 }
        ListElement { name: "Active Monitor & Printer"; monitorValue: 12; printerValue: 12; shelfValue: 0 }
        ListElement { name: "Active Monitor"; monitorValue: 12; printerValue: 0; shelfValue: 0 }
        ListElement { name: "Active Printer"; monitorValue: 0; printerValue: 12; shelfValue: 0 }
        ListElement { name: "Active Shelves"; monitorValue: 0; printerValue: 0; shelfValue: 12 }
        ListElement { name: "Clear Desk"; monitorValue: 0; printerValue: 0; shelfValue: 0 }
    }
}
