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
                workbenchValue: p[j].workbenchValue !== undefined ? p[j].workbenchValue : 0
            })
        }
    }

    onAboutToShow: reload()

    function nameTaken(name, exceptIndex) {
        var lower = name.toLowerCase()
        for (var k = 0; k < presetModel.count; ++k) {
            if (k !== exceptIndex && presetModel.get(k).name.toLowerCase() === lower)
                return true
        }
        return false
    }

    function createPreset() {
        var base = "New Preset"
        var name = base
        var n = 2
        while (nameTaken(name, -1)) {
            name = base + " " + n
            n++
        }
        presetModel.insert(0, { name: name, monitorValue: 0, shelfValue: 0, workbenchValue: 0 })
        controller.addPreset(name)
        presetList.positionViewAtBeginning()
        Qt.callLater(function() {
            var item = presetList.itemAtIndex(0)
            if (item)
                item.beginEdit()
        })
    }

    function renamePreset(i, newName) {
        var oldName = presetModel.get(i).name
        if (newName === "" || newName === oldName)
            return
        if (nameTaken(newName, i))
            return
        presetModel.setProperty(i, "name", newName)
        controller.renamePreset(oldName, newName)
    }

    function deletePreset(i) {
        var name = presetModel.get(i).name
        presetModel.remove(i)
        controller.deletePreset(name)
    }

    function savePresetOrder() {
        var names = []
        for (var k = 0; k < presetModel.count; ++k)
            names.push(presetModel.get(k).name)
        controller.reorderPresets(names)
    }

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
            x: combo.width - width - 12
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
        property int rowIndex: -1
        property int monitorSetting: 0
        property int shelfSetting: 0
        property int workbenchSetting: 0
        property var heightModel: []
        property Item dragLayer: null
        property bool editing: false
        readonly property bool dragging: gripMouse.drag.active

        signal edited(string field, int value)
        signal renamed(string newName)
        signal moveRequested(int from, int to)
        signal dropped()
        signal deleteRequested()

        height: 46

        function beginEdit() {
            nameEdit.text = row.label
            row.editing = true
            nameEdit.forceActiveFocus()
            nameEdit.selectAll()
        }

        function finishEdit(commit) {
            if (!row.editing)
                return
            row.editing = false
            if (commit)
                row.renamed(nameEdit.text.trim())
        }

        DropArea {
            anchors.fill: parent
            onEntered: function(drag) {
                if (drag.source.rowIndex !== row.rowIndex)
                    row.moveRequested(drag.source.rowIndex, row.rowIndex)
            }
        }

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

            Drag.active: gripMouse.drag.active
            Drag.source: row
            Drag.hotSpot.x: width / 2
            Drag.hotSpot.y: height / 2

            states: State {
                when: gripMouse.drag.active
                ParentChange { target: content; parent: row.dragLayer }
            }

            Rectangle {
                anchors.fill: parent
                anchors.bottomMargin: 1
                radius: Constants.buttonRadius
                color: Constants.cardBackgroundColor
                border.color: Constants.primaryColor
                border.width: 1
                visible: row.dragging
            }

            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: 4
                anchors.bottomMargin: 1
                spacing: 24

                Item {
                    Layout.preferredWidth: 20
                    Layout.preferredHeight: 30
                    Layout.alignment: Qt.AlignVCenter

                    Grid {
                        anchors.centerIn: parent
                        columns: 2
                        spacing: 3

                        Repeater {
                            model: 6
                            Rectangle {
                                width: 3
                                height: 3
                                radius: 1.5
                                color: (gripMouse.containsMouse || row.dragging)
                                    ? Constants.textPrimaryColor
                                    : Constants.textMutedColor
                            }
                        }
                    }

                    MouseArea {
                        id: gripMouse
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: drag.active ? Qt.ClosedHandCursor : Qt.OpenHandCursor
                        drag.target: content
                        drag.axis: Drag.YAxis
                        onReleased: row.dropped()
                    }
                }

                Item {
                    Layout.fillWidth: true
                    Layout.fillHeight: true

                    Text {
                        anchors.left: parent.left
                        anchors.right: parent.right
                        anchors.verticalCenter: parent.verticalCenter
                        visible: !row.editing
                        text: row.label
                        elide: Text.ElideRight
                        font.pixelSize: 14
                        color: Constants.textPrimaryColor
                    }

                    TextField {
                        id: nameEdit
                        anchors.left: parent.left
                        anchors.right: parent.right
                        anchors.verticalCenter: parent.verticalCenter
                        height: 32
                        visible: row.editing
                        font.pixelSize: 14
                        color: Constants.textPrimaryColor
                        selectByMouse: true
                        leftPadding: 8
                        verticalAlignment: Text.AlignVCenter

                        background: Rectangle {
                            radius: Constants.buttonRadius
                            color: Constants.cardBackgroundColor
                            border.color: Constants.primaryColor
                            border.width: 1
                        }

                        onAccepted: row.finishEdit(true)
                        onActiveFocusChanged: if (!activeFocus) row.finishEdit(true)
                        Keys.onEscapePressed: function(event) {
                            row.finishEdit(false)
                            event.accepted = true
                        }
                    }

                    MouseArea {
                        anchors.fill: parent
                        enabled: !row.editing
                        onDoubleClicked: row.beginEdit()
                    }
                }

                StyledCombo {
                    Layout.preferredWidth: 64
                    Layout.alignment: Qt.AlignVCenter
                    model: row.heightModel
                    selected: row.monitorSetting.toString()
                    onActivated: function(i) { row.edited("monitorValue", parseInt(currentText)) }
                }

                StyledCombo {
                    Layout.preferredWidth: 64
                    Layout.alignment: Qt.AlignVCenter
                    model: row.heightModel
                    selected: row.shelfSetting.toString()
                    onActivated: function(i) { row.edited("shelfValue", parseInt(currentText)) }
                }

                StyledCombo {
                    Layout.preferredWidth: 64
                    Layout.alignment: Qt.AlignVCenter
                    model: row.heightModel
                    selected: row.workbenchSetting.toString()
                    onActivated: function(i) { row.edited("workbenchValue", parseInt(currentText)) }
                }

                Item {
                    Layout.preferredWidth: 28
                    Layout.preferredHeight: 28
                    Layout.alignment: Qt.AlignVCenter

                    Rectangle {
                        anchors.fill: parent
                        radius: 14
                        color: trashMouse.containsMouse ? Constants.cardBorderColor : "transparent"
                    }

                    Item {
                        id: trashIcon
                        anchors.centerIn: parent
                        width: 18
                        height: 18

                        Shape {
                            width: 24
                            height: 24
                            scale: trashIcon.width / 24
                            transformOrigin: Item.TopLeft
                            layer.enabled: true
                            layer.samples: 4

                            ShapePath {
                                fillColor: Constants.textMutedColor
                                strokeColor: "transparent"
                                fillRule: ShapePath.OddEvenFill
                                PathSvg {
                                    path: "M9 3v1H4v2h1v13a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V6h1V4h-5V3zm0 5h2v9H9zm4 0h2v9h-2z"
                                }
                            }
                        }
                    }

                    MouseArea {
                        id: trashMouse
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: row.deleteRequested()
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
            Layout.leftMargin: root.contentInset + 4
            Layout.rightMargin: root.contentInset + 12
            spacing: 24

            Item { Layout.preferredWidth: 20 }

            Text {
                text: "Preset"
                Layout.fillWidth: true
                font.pixelSize: 12
                color: Constants.textMutedColor
            }
            Text {
                text: "Monitor"
                Layout.preferredWidth: 64
                leftPadding: 10
                font.pixelSize: 12
                color: Constants.textMutedColor
            }
            Text {
                text: "Shelf"
                Layout.preferredWidth: 64
                leftPadding: 10
                font.pixelSize: 12
                color: Constants.textMutedColor
            }
            Text {
                text: "Workbench"
                Layout.preferredWidth: 64
                leftPadding: 10
                font.pixelSize: 12
                color: Constants.textMutedColor
            }

            Item { Layout.preferredWidth: 28 }
        }

        Item {
            id: listArea
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.leftMargin: root.contentInset
            Layout.rightMargin: root.contentInset
            clip: true

            ListView {
                id: presetList
                anchors.fill: parent
                clip: true
                model: presetModel
                boundsBehavior: Flickable.StopAtBounds
                ScrollBar.vertical: ScrollBar { }

                move: Transition { NumberAnimation { properties: "y"; duration: 120 } }
                displaced: Transition { NumberAnimation { properties: "y"; duration: 120 } }

                delegate: AssignRow {
                    required property int index
                    required property string name
                    required property int monitorValue
                    required property int shelfValue
                    required property int workbenchValue

                    width: presetList.width - 12
                    label: name
                    rowIndex: index
                    monitorSetting: monitorValue
                    shelfSetting: shelfValue
                    workbenchSetting: workbenchValue
                    heightModel: root.heightOptions
                    dragLayer: dragLayerItem

                    onEdited: function(field, value) {
                        presetModel.setProperty(index, field, value)
                        var r = presetModel.get(index)
                        controller.setPresetValues(r.name, r.monitorValue, r.shelfValue, r.workbenchValue)
                    }
                    onRenamed: function(newName) { root.renamePreset(index, newName) }
                    onMoveRequested: function(from, to) { presetModel.move(from, to, 1) }
                    onDropped: root.savePresetOrder()
                    onDeleteRequested: root.deletePreset(index)
                }
            }

            Item {
                id: dragLayerItem
                anchors.fill: parent
            }
        }

        RowLayout {
            Layout.leftMargin: root.contentInset
            Layout.rightMargin: root.contentInset

            Text {
                text: "All heights are in inches"
                color: Constants.textMutedColor
                font.pixelSize: 12
            }

            Item {
                Layout.fillWidth: true
            }

            Rectangle {
                id: newPresetButton
                Layout.preferredWidth: 124
                Layout.preferredHeight: Constants.buttonHeight
                radius: Constants.buttonRadius
                border.color: Constants.cardBorderColor
                border.width: 1
                color: newPresetButtonMouseArea.containsMouse
                    ? Constants.cardBorderColor
                    : Constants.cardBackgroundColor

                Column {
                    anchors.verticalCenter: parent.verticalCenter
                    anchors.horizontalCenter: parent.horizontalCenter
                    anchors.leftMargin: 12
                    spacing: 2

                    Text {
                        text: "Create Preset +"
                        color: Constants.textPrimaryColor
                        font.pixelSize: 14
                    }
                }

                MouseArea {
                    id: newPresetButtonMouseArea
                    anchors.fill: parent
                    hoverEnabled: true
                    onClicked: root.createPreset()
                }
            }
        }
    }
}
