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

    readonly property int contentInset: 12

    Overlay.modal: Rectangle { color: "#99000000" }
    
    property alias historyModel: historyListModel

    enter: Transition { NumberAnimation { property: "opacity"; from: 0; to: 1; duration: 150 } }
    exit:  Transition { NumberAnimation { property: "opacity"; from: 1; to: 0; duration: 150 } }

    background: Rectangle {
        color: Constants.cardBackgroundColor
        radius: Constants.cardRadius
        border.color: Constants.cardBorderColor
        border.width: 2
    }

    // Components
    component AssignRow: Item {
        id: row
        property string label: ""
        property int rowIndex: -1
        property string timestampLabel: ""

        height: 46

        Rectangle {
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.bottom: parent.bottom
            height: 1
            color: Constants.cardBorderColor
        }

        Item {
            id: content
            width: row.width
            height: row.height

            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: 4
                anchors.rightMargin: 4
                anchors.bottomMargin: 1
                spacing: 24

                Item {
                    Layout.fillWidth: true
                    Layout.fillHeight: true

                    Text {
                        anchors.left: parent.left
                        anchors.right: parent.right
                        anchors.verticalCenter: parent.verticalCenter
                        text: row.label
                        elide: Text.ElideRight
                        font.pixelSize: 14
                        color: Constants.textPrimaryColor
                    }
                }

                Item {
                    Layout.preferredWidth: 90
                    Layout.preferredHeight: 28
                    Layout.alignment: Qt.AlignVCenter

                    Text {
                        anchors.left: parent.left
                        anchors.right: parent.right
                        anchors.verticalCenter: parent.verticalCenter
                        text: row.timestampLabel
                        horizontalAlignment: Text.AlignRight
                        elide: Text.ElideLeft
                        font.pixelSize: 14
                        color: Constants.textPrimaryColor
                    }
                }
            }
        }
    }

    // Layout
    contentItem: ColumnLayout {
        spacing: 12

        RowLayout {
            Layout.fillWidth: true

            Text {
                text: "Command History"
                Layout.fillWidth: true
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

        Item {
            id: listArea
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.leftMargin: root.contentInset
            Layout.rightMargin: root.contentInset
            clip: true

            ListView {
                id: historyList
                anchors.fill: parent
                clip: true
                model: ListModel { id: historyListModel }
                boundsBehavior: Flickable.StopAtBounds
                ScrollBar.vertical: ScrollBar { }

                move: Transition { NumberAnimation { properties: "y"; duration: 120 } }
                displaced: Transition { NumberAnimation { properties: "y"; duration: 120 } }

                delegate: AssignRow {
                    required property int index
                    required property string message
                    required property var timestamp

                    width: historyList.width
                    label: message
                    rowIndex: index
                    timestampLabel: timestamp
                }
            }
        }
    }
}
