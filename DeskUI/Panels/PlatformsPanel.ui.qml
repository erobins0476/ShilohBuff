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
    property int printerValue: 0
    property int shelfValue: 0
    property string monitorStateText: "Raised 0\""
    property string printerStateText: "Raised 0\""
    property string shelfStateText: "Raised 0\""

    signal setTargetMonitorHeightClicked(string heightInches)
    signal setTargetPrinterHeightClicked(string heightInches)
    signal setTargetShelfHeightClicked(string heightInches)

    // Top content is anchored to the top; the Emergency Stop button is
    // anchored to the bottom, so it always sits at the base of the card
    // no matter how tall the card is.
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
            topPadding: 24
            leftPadding: 8
            bottomPadding: 8
            Text {
                text: "Monitor Height - "
                font.pixelSize: 16
                color: Constants.textPrimaryColor
            }
            Text {
                text: root.monitorValue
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
                width: parent.width * (root.monitorValue / 12)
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

            value: root.monitorValue

            onValueChanged: {
                if (root.monitorValue !== value)
                    root.monitorValue = value
            }
        }

        Row {
            leftPadding: 8
            bottomPadding: 8
            Text {
                text: "3D Printer Height - "
                font.pixelSize: 16
                color: Constants.textPrimaryColor
            }
            Text {
                text: root.printerValue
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
            id: printerHeightBar
            anchors.rightMargin: 8
            width: parent.width - 16
            height: 12
            radius: 5
            color: Constants.cardBorderColor
            anchors.right: parent.right

            Rectangle {
                width: parent.width * (root.printerValue / 12)
                height: parent.height
                radius: 5
                color: Constants.primaryColor
            }
        }
        
        HeightRuler {
            id: printerHeightRuler

            width: parent.width
            height: 80

            minHeight: 0
            maxHeight: 12

            value: root.printerValue

            onValueChanged: {
                if (root.printerValue !== value)
                    root.printerValue = value
            }
        }
        
        Row {
            leftPadding: 8
            Text {
                text: "Shelf Height - "
                font.pixelSize: 16
                color: Constants.textPrimaryColor
            }
            Text {
                text: root.shelfValue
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
                width: parent.width * (root.shelfValue / 12)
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

            value: root.shelfValue

            onValueChanged: {
                if (root.shelfValue !== value)
                    root.shelfValue = value
            }
        }
    }
}
