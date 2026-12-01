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
    width: 600
    height: 400
    padding: 20

    readonly property int contentInset: 12

    Overlay.modal: Rectangle { color: "#99000000" }
    
    property alias historyModel: historyListModel
    property var presets: controller.getPresets

    enter: Transition { NumberAnimation { property: "opacity"; from: 0; to: 1; duration: 150 } }
    exit:  Transition { NumberAnimation { property: "opacity"; from: 1; to: 0; duration: 150 } }

    background: Rectangle {
        color: Constants.cardBackgroundColor
        radius: Constants.cardRadius
        border.color: Constants.cardBorderColor
        border.width: 2
    }

    function esc(s) {
        return s.replace(/&/g, "&amp;")
                .replace(/</g, "&lt;")
                .replace(/>/g, "&gt;")
    }

    function rx(s) {
        return s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")
    }

    function isPreset(name) {
        if (!presets)
            return false
        var plain = presets.count === undefined     // a list, not a ListModel
        var total = plain ? presets.length : presets.count
        for (var i = 0; i < total; i++)
            if ((plain ? presets[i] : presets.get(i)).name === name)
                return true
        return false
    }

    // Components
    component AssignRow: Item {
        id: row
        property string label: ""
        property int rowIndex: -1
        property string timestampLabel: ""
        property string richLabel: ""
        property string keyWord: ""

        height: Math.max(46, messageText.implicitHeight + 28)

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
                        id: messageText
                        anchors.left: parent.left
                        anchors.right: parent.right
                        anchors.top: parent.top
                        anchors.topMargin: 14
                        text: row.richLabel
                        textFormat: Text.StyledText
                        wrapMode: Text.Wrap
                        font.pixelSize: 14
                        lineHeight: 1.2

                        color: row.keyWord === "Online" ? Constants.onlineColor
                            : row.keyWord === "Offline" ? Constants.dangerColor
                            : Constants.textPrimaryColor
                    }
                }

                Item {
                    Layout.preferredWidth: 90
                    Layout.fillHeight: true

                    Text {
                        anchors.left: parent.left
                        anchors.right: parent.right
                        anchors.top: parent.top
                        anchors.topMargin: 14
                        text: row.timestampLabel
                        horizontalAlignment: Text.AlignRight
                        elide: Text.ElideLeft
                        font.pixelSize: 14
                        color: Constants.textPrimaryColor
                        lineHeight: 1.2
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
                    required property string key

                    width: historyList.width
                    label: message
                    rowIndex: index
                    timestampLabel: timestamp
                    keyWord: key
                    richLabel: {
                        var safe = root.esc(message).replace(/("[^"]*")|(\d)"/g, function(m, quoted, digit) { return quoted || digit + "%" })

                        // Emergency stop: only the word "Stop" turns red
                        if (key === "Stop" || key === "Emergency Stop")
                            return safe.replace(/\bstop\b/gi,
                                "<font color='" + Constants.dangerColor + "'>$&</font>")

                        // Platforms and preset names are blue, other keys orange
                        var highlightBlue = key === "Monitor" || key === "Shelf"
                                         || key === "Workbench" || root.isPreset(key)
                        var color = highlightBlue ? Constants.primaryColor : Constants.cautionColor

                        var pattern = "\\d+(?:\\.\\d+)?%"
                        if (key !== "" && key !== "None" && key !== "Online" && key !== "Offline")
                            pattern = root.rx(root.esc(key)) + "|" + pattern

                        return safe.replace(new RegExp(pattern, "g"),
                            "<font color='" + color + "'>$&</font>")
                    }
                }
            }
        }
    }
}
