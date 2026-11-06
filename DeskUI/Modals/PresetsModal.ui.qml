import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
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
    
    readonly property var heightOptions: [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12]

    enter: Transition { NumberAnimation { property: "opacity"; from: 0; to: 1; duration: 150 } }
    exit:  Transition { NumberAnimation { property: "opacity"; from: 1; to: 0; duration: 150 } }

    background: Rectangle {
        color: Constants.cardBackgroundColor
        radius: Constants.cardRadius
        border.color: Constants.cardBorderColor
        border.width: 2
    }

    ListModel { id: presetModel }

    function reload() {
        presetModel.clear()
        var p = controller.presets
        for (var j = 0; j < p.length; ++j) {
            presetModel.append({
                name: p[j].name,
                monitorValue: p[j].monitorValue !== undefined ? p[j].monitorValue : 0,
                shelfValue: p[j].shelfValue !== undefined ? p[j].shelfValue : 0,
                workbenchValue: p[j].workbenchValue !== undefined ? p[j].workbenchValue : 0,
                hand: p[j].hand || "None",
                gesture: p[j].gesture || "None"
            })
        }
    }

    onAboutToShow: reload()

    // Components
    component StyledCombo: ComboBox {
        id: combo
        property string selected: ""
        implicitHeight: 32
        font.pixelSize: 13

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
            color: Constants.textPrimaryColor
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

    component AssignRow: Item {
        id: row
        property string label: ""
        property int monitorValue: 0
        property int shelfValue: 0
        property int workbenchValue: 0
        property var heightModel: []
        signal edited(string field, int value)

        height: 46

        Rectangle {
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.bottom: parent.bottom
            height: 1
            color: Constants.cardBorderColor
        }

        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 4
            anchors.bottomMargin: 1
            spacing: 12

            Text {
                text: row.label
                Layout.fillWidth: true
                Layout.alignment: Qt.AlignVCenter
                elide: Text.ElideRight
                font.pixelSize: 14
                color: Constants.textPrimaryColor
            }

            StyledCombo {
                Layout.preferredWidth: 150
                Layout.alignment: Qt.AlignVCenter
                model: row.heightModel
                selected: row.monitorValue.toString()
                onActivated: function(i) { row.edited("monitorValue", parseInt(currentText)) }
            }

            StyledCombo {
                Layout.preferredWidth: 110
                Layout.alignment: Qt.AlignVCenter
                model: row.heightModel
                selected: row.shelfValue.toString()
                onActivated: function(i) { row.edited("shelfValue", parseInt(currentText)) }
            }

            StyledCombo {
                Layout.preferredWidth: 110
                Layout.alignment: Qt.AlignVCenter
                model: row.heightModel
                selected: row.workbenchValue.toString()
                onActivated: function(i) { row.edited("workbenchValue", parseInt(currentText)) }
            }
        }
    }

    // Layout
    contentItem: ColumnLayout {
        spacing: 12

        RowLayout {
            Layout.fillWidth: true

            Text {
                text: "Preset Configurations"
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

        // Column headings
        RowLayout {
            Layout.fillWidth: true
            Layout.leftMargin: root.contentInset
            Layout.rightMargin: root.contentInset
            spacing: 12

            Text {
                text: "Preset"
                Layout.fillWidth: true
                font.pixelSize: 12
                color: Constants.textMutedColor
            }
            Text {
                text: "Monitor Height"
                Layout.preferredWidth: 150
                leftPadding: 10
                font.pixelSize: 12
                color: Constants.textMutedColor
            }
            Text {
                text: "Shelf Height"
                Layout.preferredWidth: 110
                leftPadding: 10
                font.pixelSize: 12
                color: Constants.textMutedColor
            }
            Text {
                text: "Workbench Height"
                Layout.preferredWidth: 110
                leftPadding: 10
                font.pixelSize: 12
                color: Constants.textMutedColor
            }
        }

        StackLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.leftMargin: root.contentInset
            Layout.rightMargin: root.contentInset

            ListView {
                id: presetList
                clip: true
                model: presetModel
                boundsBehavior: Flickable.StopAtBounds
                ScrollBar.vertical: ScrollBar { }

                delegate: AssignRow {
                    required property int index
                    required property string name
                    required property int monitor
                    required property int shelf
                    required property int workbench

                    width: presetList.width - 12
                    label: name
                    monitorValue: monitor
                    shelfValue: shelf
                    workbenchValue: workbench
                    heightModel: root.heightOptions

                    onEdited: function(field, value) {
                        presetModel.setProperty(index, field, value)
                        var r = presetModel.get(index)
                        controller.setPresetValues(r.name, r.monitorValue, r.shelfValue, r.workbenchValue)
                    }
                }
            }
        }
    }
}
