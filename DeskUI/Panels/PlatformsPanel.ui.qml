import QtQuick
import QtQuick.Controls
// Constants.qml lives one folder up (in the project root).
import "../"

// Pure "form" component: layout + signals only, no behavior.
// The parent screen's Logic file listens to these signals and decides what to do.
Rectangle {
    id: root
    color: Constants.cardBackgroundColor
    radius: Constants.cardRadius
    border.color: Constants.cardBorderColor
    border.width: 2

    property int monitorValue: 0
    property int workbenchValue: 0
    property int shelfValue: 0
    property string monitorStateText: "Raised 0\""
    property string workbenchStateText: "Raised 0\""
    property string shelfStateText: "Raised 0\""

    signal monitorHeight(string height)
    signal workbenchHeight(string height)
    signal shelfHeight(string height)

    Column {
        anchors.fill: parent
        anchors.margins: 20
        spacing: 4

        Text {
            text: "Platforms"
            font.pixelSize: 20
            font.bold: true
            color: Constants.textPrimaryColor
        }

        
        Row {
            topPadding: 20
            leftPadding: 8
            bottomPadding: 8
            Text {
                text: "Monitor Height - "
                font.pixelSize: 16
                color: Constants.textPrimaryColor
            }
            Text {
                text: controller.monitorHeight
                font.pixelSize: 16
                color: Constants.textPrimaryColor
            }
            Text {
                text: "\""
                font.pixelSize: 16
                color: Constants.textPrimaryColor
            }
        }


        Rectangle {
            id: monitorHeightBar
            anchors.rightMargin: 8
            width: parent.width - 16
            anchors.right: parent.right
            height: 12
            radius: 5
            color: Constants.cardBorderColor

            Rectangle {
                width: parent.width * (controller.monitorHeight / 12)
                height: parent.height
                radius: 5
                color: Constants.primaryColor
            }
        }

        HeightRuler {
            id: monitorHeightRuler

            width: parent.width
            height: 80

            minHeight: 0
            maxHeight: 12
            step: 1

            onCommitted: function(finalValue) {
                if (controller.monitorHeight !== finalValue)
                    controller.setMonitorHeight(finalValue, false)
            }
        }

        Binding {
            target: monitorHeightRuler
            property: "value"
            value: controller.monitorHeight
            when: !monitorHeightRuler.dragging
        }
        
        Row {
            leftPadding: 8
            Text {
                text: "Shelf Height - "
                font.pixelSize: 16
                color: Constants.textPrimaryColor
            }
            Text {
                text: controller.shelfHeight
                font.pixelSize: 16
                color: Constants.textPrimaryColor
            }
            Text {
                text: "\""
                font.pixelSize: 16
                color: Constants.textPrimaryColor
            }
        }
                
        Rectangle {
            id: shelfHeightBar
            anchors.rightMargin: 8
            width: parent.width - 16
            anchors.right: parent.right
            height: 12
            radius: 5
            color: Constants.cardBorderColor

            Rectangle {
                width: parent.width * (controller.shelfHeight / 12)
                height: parent.height
                radius: 5
                color: Constants.primaryColor
            }
        }
        
        HeightRuler {
            id: shelfHeightRuler

            width: parent.width
            height: 80

            minHeight: 0
            maxHeight: 12
            step: 1

            onCommitted: function(finalValue) {
                if (controller.shelfHeight !== finalValue)
                    controller.setShelfHeight(finalValue, false)
            }
        }
        
        Binding {
            target: shelfHeightRuler
            property: "value"
            value: controller.shelfHeight
            when: !shelfHeightRuler.dragging
        }

        Row {
            leftPadding: 8
            bottomPadding: 8
            Text {
                text: "Workbench Height - "
                font.pixelSize: 16
                color: Constants.textPrimaryColor
            }
            Text {
                text: controller.workbenchHeight
                font.pixelSize: 16
                color: Constants.textPrimaryColor
            }
            Text {
                text: "\""
                font.pixelSize: 16
                color: Constants.textPrimaryColor
            }
        }


        Rectangle {
            id: workbenchHeightBar
            anchors.rightMargin: 8
            width: parent.width - 16
            height: 12
            radius: 5
            color: Constants.cardBorderColor
            anchors.right: parent.right

            Rectangle {
                width: parent.width * (controller.workbenchHeight / 12)
                height: parent.height
                radius: 5
                color: Constants.primaryColor
            }
        }
        
        HeightRuler {
            id: workbenchHeightRuler

            width: parent.width
            height: 80

            minHeight: 0
            maxHeight: 12

            onCommitted: function(finalValue) {
                if (controller.workbenchHeight !== finalValue)
                    controller.setWorkbenchHeight(finalValue, false)
            }
        }
        
        Binding {
            target: workbenchHeightRuler
            property: "value"
            value: controller.workbenchHeight
            when: !workbenchHeightRuler.dragging
        }
    }
}
