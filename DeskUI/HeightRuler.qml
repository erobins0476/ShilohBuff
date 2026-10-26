
import QtQuick
import "."

Item {
    id: root

    property real minHeight: 0.0
    property real maxHeight: 24.0
    property real step: 1.0
    property real value: 12.0

    property real pixelsPerStep: 24
    property int stepCount: Math.max(
        0, Math.round((maxHeight - minHeight) / step)
    )

    readonly property int selectedIndex: Math.max(
        0,
        Math.min(stepCount, Math.round((value - minHeight) / step))
    )

    property real pressX: 0
    property int pressIndex: 0

    implicitWidth: 320
    implicitHeight: 80
    clip: true

    function setIndex(index) {
        var boundedIndex = Math.max(0, Math.min(stepCount, index))
        value = minHeight + boundedIndex * step
    }

    function normalizeValue() {
        if (step <= 0 || maxHeight < minHeight)
            return

        var index = Math.round((value - minHeight) / step)
        index = Math.max(0, Math.min(stepCount, index))

        var normalized = minHeight + index * step

        if (Math.abs(value - normalized) > 0.0001)
            value = normalized
    }

    onValueChanged: normalizeValue()
    onMinHeightChanged: normalizeValue()
    onMaxHeightChanged: normalizeValue()
    onStepChanged: normalizeValue()

    Component.onCompleted: normalizeValue()

    Repeater {
        model: root.stepCount + 1

        delegate: Item {
            id: tick

            readonly property real tickValue:
                root.minHeight + index * root.step

            readonly property real tickX:
                root.width / 2
                + (index - root.selectedIndex) * root.pixelsPerStep

            // Alternating long and short ticks.
            readonly property bool majorTick: index % 2 === 0

            // Fade toward both edges.
            readonly property real fade: Math.pow(
                Math.max(
                    0,
                    1 - Math.abs(tickX - root.width / 2)
                        / (root.width / 2)
                ),
                1.5
            )

            x: tickX
            y: 21
            width: 1
            height: 50

            visible: tickX >= -25 && tickX <= root.width + 25

            Rectangle {
                x: -width / 2
                y: 0

                width: tick.majorTick ? 2 : 1
                height: tick.majorTick ? 23 : 13

                radius: 1
                color: Constants.textPrimaryColor
                opacity: tick.fade
            }

            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                y: 25

                visible: tick.majorTick
                text: Math.round(tick.tickValue).toString()

                color: Constants.textSecondaryColor
                font.family: Constants.font.family
                font.pixelSize: 11

                horizontalAlignment: Text.AlignHCenter
                opacity: tick.fade
            }
        }
    }

    // Center indicator.
    Rectangle {
        x: Math.round(root.width / 2) - 1
        y: 19

        width: 2
        height: 29
        radius: 1

        color: Constants.primaryColor
        opacity: 1.0
        z: 2
    }

    MouseArea {
        id: rulerMouseArea

        anchors.fill: parent
        z: 3

        hoverEnabled: true
        cursorShape: pressed ? Qt.ClosedHandCursor : Qt.OpenHandCursor

        onPressed: function(mouse) {
            root.pressX = mouse.x
            root.pressIndex = root.selectedIndex
        }

        onPositionChanged: function(mouse) {
            if (!pressed)
                return

            var movement = Math.round(
                (root.pressX - mouse.x) / root.pixelsPerStep
            )

            root.setIndex(root.pressIndex + movement)
        }

        onClicked: function(mouse) {
            if (Math.abs(mouse.x - root.pressX) < 5) {
                var offset = Math.round(
                    (mouse.x - root.width / 2) / root.pixelsPerStep
                )

                root.setIndex(root.pressIndex + offset)
            }
        }
    }
}
