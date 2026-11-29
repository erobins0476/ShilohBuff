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
    width: 740
    height: 400
    padding: 20

    property int currentTab: 0               // 0 = General, 1 = Presets
    property string platformHand: "Right"    // hand chosen on the "Platform Select" row

    readonly property var handOptions: ["None", "Right", "Left", "Either", "Both"]
    readonly property var platformHandOptions: ["Right", "Left"]
    readonly property var gestureOptions: ["None"].concat(controller.gestures)
    readonly property var directionOptions: ["None", "Up", "Down", "Left", "Right", "Forward", "Backward"]
    readonly property var twoHandedGestures: ["Heart", "Pray", "Fingertips Touching", "W", "Fist In Hand", "Timeout"]
    readonly property int contentInset: 12

    Overlay.modal: Rectangle { color: "#99000000" }

    enter: Transition { NumberAnimation { property: "opacity"; from: 0; to: 1; duration: 150 } }
    exit:  Transition { NumberAnimation { property: "opacity"; from: 1; to: 0; duration: 150 } }

    background: Rectangle {
        color: Constants.cardBackgroundColor
        radius: Constants.cardRadius
        border.color: Constants.cardBorderColor
        border.width: 2
    }

    // ---------- Models: filled from the controller each time the dialog opens ----------
    ListModel { id: generalModel }
    ListModel { id: presetModel }

    function reload() {
        generalModel.clear()
        var g = controller.generalCommands
        for (var i = 0; i < g.length; ++i) {
            generalModel.append({
                name: g[i].name,
                hand: g[i].hand,
                gesture: g[i].gesture,
                direction: g[i].direction || "None",
                movement: g[i].movement || "None"
            })
            if (g[i].name === "Platform Select")
                platformHand = g[i].hand
        }

        presetModel.clear()
        var p = controller.presets
        for (var j = 0; j < p.length; ++j) {
            presetModel.append({
                name: p[j].name,
                hand: p[j].hand || "None",
                gesture: p[j].gesture || "None",
                direction: p[j].direction || "None",
                movement: p[j].movement || "None"
            })
        }
    }

    onAboutToShow: reload()

    function assignGeneral(i, field, value) {
        generalModel.setProperty(i, field, value)
        var r = generalModel.get(i)
        controller.setGeneralGesture(r.name, r.hand, r.gesture)
        if (r.name === "Platform Select")
            platformHand = r.hand
    }

    function assignPreset(i, field, value) {
        presetModel.setProperty(i, field, value)
        var r = presetModel.get(i)
        controller.setPresetGesture(r.name, r.hand, r.gesture)
    }

    function isTwoHanded(g) { return twoHandedGestures.indexOf(g) >= 0 }

    function autoHand(gesture, hand, handModel) {
        var target = hand
        if (isTwoHanded(gesture))
            target = "Both"
        else if (gesture !== "None" && hand === "Both")
            target = "Either"
        return handModel.indexOf(target) >= 0 ? target : hand
    }

    function applyEdit(model, index, field, value, handModel) {
        model.setProperty(index, field, value)
        if (field === "gesture") {
            model.setProperty(index, "hand", autoHand(value, model.get(index).hand, handModel))
            if (isTwoHanded(value))
                model.setProperty(index, "direction", "None")   // pointing angle doesn't apply to pairs
        }
        return model.get(index)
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

    component AssignRow: Item {
        id: row
        property string label: ""
        property string handValue: "None"
        property string gestureValue: "None"        
        property string directionValue: "None"
        property string movementValue: "None"
        property bool twoHanded: false
        property var handModel: []
        property var gestureModel: []
        signal edited(string field, string value)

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
                Layout.preferredWidth: 80
                Layout.alignment: Qt.AlignVCenter
                model: row.handModel
                selected: row.handValue
                onActivated: function(i) { row.edited("hand", currentText) }
            }

            StyledCombo {
                Layout.preferredWidth: 155
                Layout.alignment: Qt.AlignVCenter
                model: row.gestureModel
                selected: row.gestureValue
                onActivated: function(i) { row.edited("gesture", currentText) }
            }

            StyledCombo {
                Layout.preferredWidth: 100
                Layout.alignment: Qt.AlignVCenter
                enabled: !row.twoHanded
                opacity: enabled ? 1 : 0.4
                model: root.directionOptions
                selected: row.directionValue
                onActivated: function(i) { row.edited("direction", currentText) }
            }

            StyledCombo {
                Layout.preferredWidth: 100
                Layout.alignment: Qt.AlignVCenter
                model: root.directionOptions
                selected: row.movementValue
                onActivated: function(i) { row.edited("movement", currentText) }
            }
        }
    }

    // Layout
    contentItem: ColumnLayout {
        spacing: 12

        RowLayout {
            Layout.fillWidth: true

            Text {
                text: "Gesture Control Center"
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

        // Tabs
        Row {
            Layout.leftMargin: root.contentInset
            Layout.rightMargin: root.contentInset
            spacing: 28

            Repeater {
                model: ["General", "Presets"]

                delegate: Item {
                    id: tab
                    required property int index
                    required property string modelData
                    readonly property bool active: root.currentTab === index

                    width: tabLabel.implicitWidth
                    height: 30

                    Text {
                        id: tabLabel
                        text: tab.modelData
                        font.pixelSize: 15
                        font.bold: tab.active
                        color: tab.active ? Constants.textPrimaryColor : Constants.textMutedColor
                    }
                    Rectangle {
                        anchors.left: parent.left
                        anchors.right: parent.right
                        anchors.bottom: parent.bottom
                        height: 2
                        radius: 1
                        color: Constants.primaryColor
                        visible: tab.active
                    }
                    MouseArea {
                        anchors.fill: parent
                        onClicked: root.currentTab = tab.index
                    }
                }
            }
        }

        // Column headings
        RowLayout {
            Layout.fillWidth: true
            Layout.leftMargin: root.contentInset + 4
            Layout.rightMargin: root.contentInset
            spacing: 12

            Text {
                text: root.currentTab === 0 ? "Command" : "Preset"
                Layout.fillWidth: true
                font.pixelSize: 12
                color: Constants.textMutedColor
            }
            Text {
                text: "Hand"
                Layout.preferredWidth: 100
                leftPadding: 28
                font.pixelSize: 12
                color: Constants.textMutedColor
            }
            Text {
                text: "Gesture"
                Layout.preferredWidth: 145
                leftPadding: 40
                font.pixelSize: 12
                color: Constants.textMutedColor
            }
            Text {
                text: "Angle"
                Layout.preferredWidth: 85
                leftPadding: 28
                font.pixelSize: 12
                color: Constants.textMutedColor
            }
            Text {
                text: "Movement"
                Layout.preferredWidth: 120
                leftPadding: 28
                font.pixelSize: 12
                color: Constants.textMutedColor
            }
        }

        StackLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.leftMargin: root.contentInset
            Layout.rightMargin: root.contentInset
            currentIndex: root.currentTab

            // General Tab
            ListView {
                id: generalList
                clip: true
                model: generalModel
                boundsBehavior: Flickable.StopAtBounds
                ScrollBar.vertical: ScrollBar { }

                delegate: AssignRow {
                    required property int index
                    required property string name
                    required property string hand
                    required property string gesture                    
                    required property string direction
                    required property string movement

                    width: generalList.width - 12
                    label: name
                    handValue: hand
                    gestureValue: gesture                    
                    directionValue: direction
                    movementValue: movement
                    twoHanded: root.isTwoHanded(gesture)
                    handModel: name.includes("Platform Select") ? root.platformHandOptions : root.handOptions
                    gestureModel: root.gestureOptions

                    onEdited: function(field, value) {
                        var r = root.applyEdit(generalModel, index, field, value, handModel)
                        controller.setGestureCommand(r.name, r.hand, r.gesture,
                            r.direction, r.movement, false)
                    }
                }
            }

            // Presets Tab
            ListView {
                id: presetList
                clip: true
                model: presetModel
                boundsBehavior: Flickable.StopAtBounds
                ScrollBar.vertical: ScrollBar { }

                delegate: AssignRow {
                    required property int index
                    required property string name
                    required property string hand
                    required property string gesture                    
                    required property string direction
                    required property string movement

                    width: presetList.width - 12
                    label: name
                    handValue: hand
                    gestureValue: gesture
                    handModel: root.handOptions
                    gestureModel: root.gestureOptions                    
                    directionValue: direction
                    movementValue: movement
                    twoHanded: root.isTwoHanded(gesture)

                    onEdited: function(field, value) {
                        var r = root.applyEdit(presetModel, index, field, value, handModel)
                        controller.setGestureCommand(r.name, r.hand, r.gesture,
                            r.direction, r.movement, true)
                    }
                }
            }
        }
    }
}
