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
        anchors.margins: 24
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

        Button {
            id: modifyPresetsButton
            text: "⋮"
            width: 20
            height: 32
            anchors.right: parent.right
            anchors.verticalCenter: parent.verticalCenter
            onClicked: root.modifyPresetsClicked()
            contentItem: Text {
                text: modifyPresetsButton.text
                color: Constants.textPrimaryColor
                font.pixelSize: 32
                font.bold: true
                horizontalAlignment: Text.AlignHCenter
                verticalAlignment: Text.AlignVCenter
            }
            background: Rectangle {
                radius: Constants.buttonRadius
                color: Constants.cardBackgroundColor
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

        ScrollBar.vertical: ScrollBar {
            policy: ScrollBar.AlwaysOn
        }

        delegate: Rectangle {
            width: presetsListView.width
            height: 54
            radius: Constants.buttonRadius
            color: Constants.cardBackgroundColor
            border.color: Constants.cardBorderColor
            border.width: 1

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
                anchors.fill: parent
                onClicked: root.onPresetActivated()
            }
        }
    }

    // actionType is "" for a real, saved preset. Any other value marks
    // the row as an action row instead of an applyable preset — the
    // delegate above and the MouseArea handler both branch on it.
    ListModel {
        id: presetListModel
        ListElement { name: "Active Monitor & Printer"; monitorValue: 12; printerValue: 12 }
        ListElement { name: "Active Monitor"; monitorValue: 12; printerValue: 0 }
        ListElement { name: "Active Printer"; monitorValue: 0; printerValue: 12 }
        ListElement { name: "Clear Desk"; monitorValue: 0; printerValue: 0 }
        ListElement { name: "+ Add Preset"; monitorValue: 0;   printerValue: 0 }
    }
}
