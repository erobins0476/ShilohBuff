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
    property string monitorStateText: "Raised 0\""
    property string printerStateText: "Raised 0\""

    signal setTargetMonitorHeightClicked(string heightInches)
    signal setTargetPrinterHeightClicked(string heightInches)

    // Top content is anchored to the top; the Emergency Stop button is
    // anchored to the bottom, so it always sits at the base of the card
    // no matter how tall the card is.
    Column {
        id: topContent
        anchors.top: parent.top
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.margins: 24
        spacing: 14

        Text {
            text: "Platforms"
            font.pixelSize: 20
            font.bold: true
            color: Constants.textPrimaryColor
        }

        Item {
            width: 1
            height: 4
        }

        Text {
            text: "Monitor Height"
            font.pixelSize: 14
            color: Constants.textPrimaryColor
        }

        Rectangle {
            id: monitorHeightBar
            width: parent.width
            height: 10
            radius: 5
            color: Constants.cardBorderColor

            Rectangle {
                width: parent.width * (root.monitorValue / 12)
                height: parent.height
                radius: 5
                color: Constants.primaryColor
            }
        }

        Row {
            spacing: 4
            Text {
                text: "Current state: "
                font.pixelSize: 13
                color: Constants.textSecondaryColor
            }
            Text {
                text: root.monitorStateText
                font.pixelSize: 13
                font.bold: true
                color: Constants.textPrimaryColor
            }
        }

        Row {
            width: parent.width
            spacing: 16

            TextField {
                id: targetMonitorHeightField
                width: parent.width * 0.62 - parent.spacing / 2
                height: Constants.buttonHeight
                placeholderText: "Enter target height (inches)"
                color: Constants.textPrimaryColor
                placeholderTextColor: Constants.textMutedColor
                validator: DoubleValidator {
                    bottom: 0
                    top: 12
                    decimals: 2
                }

                background: Rectangle {
                    radius: Constants.buttonRadius
                    color: Constants.cardBackgroundColor
                    border.color: Constants.cardBorderColor
                    border.width: 1
                }
            }

            Button {
                id: setMonitorHeightButton
                text: "Set Target Height"
                width: parent.width * 0.38 - parent.spacing / 2
                height: Constants.buttonHeight
                enabled: targetMonitorHeightField.text.length > 0
                         && targetMonitorHeightField.acceptableInput
                onClicked: root.setTargetMonitorHeightClicked(
                               targetMonitorHeightField.text)

                contentItem: Text {
                    text: setMonitorHeightButton.text
                    color: setMonitorHeightButton.enabled ? Constants.primaryColor : Constants.textPrimaryColor
                    font.pixelSize: 14
                    horizontalAlignment: Text.AlignHCenter
                    verticalAlignment: Text.AlignVCenter
                    wrapMode: Text.WordWrap
                }
                background: Rectangle {
                    radius: Constants.buttonRadius
                    color: Constants.cardBackgroundColor
                    border.color: setMonitorHeightButton.enabled ? Constants.primaryColor : Constants.cardBorderColor
                    border.width: 1
                }
            }
        }

        Item {
            width: 1
            height: 6
        }

        Text {
            text: "3D Printer Height"
            font.pixelSize: 14
            color: Constants.textPrimaryColor
        }

        Rectangle {
            id: printerHeightBar
            width: parent.width
            height: 10
            radius: 5
            color: Constants.cardBorderColor

            Rectangle {
                width: parent.width * (root.printerValue / 12)
                height: parent.height
                radius: 5
                color: Constants.primaryColor
            }
        }

        Row {
            spacing: 4
            Text {
                text: "Current state: "
                font.pixelSize: 13
                color: Constants.textSecondaryColor
            }
            Text {
                text: root.printerStateText
                font.pixelSize: 13
                font.bold: true
                color: Constants.textPrimaryColor
            }
        }

        Row {
            width: parent.width
            spacing: 16

            TextField {
                id: targetPrinterHeightField
                width: parent.width * 0.62 - parent.spacing / 2
                height: Constants.buttonHeight
                placeholderText: "Enter target height (inches)"
                color: Constants.textPrimaryColor
                placeholderTextColor: Constants.textMutedColor
                validator: DoubleValidator {
                    bottom: 1
                    top: 12
                    decimals: 2
                }

                background: Rectangle {
                    radius: Constants.buttonRadius
                    color: Constants.cardBackgroundColor
                    border.color: Constants.cardBorderColor
                    border.width: 1
                }
            }

            Button {
                id: setPrinterHeightButton
                text: "Set Target Height"
                width: parent.width * 0.38 - parent.spacing / 2
                height: Constants.buttonHeight
                enabled: targetPrinterHeightField.text.length > 0
                         && targetPrinterHeightField.acceptableInput
                onClicked: root.setTargetPrinterHeightClicked(
                               targetPrinterHeightField.text)

                contentItem: Text {
                    text: setPrinterHeightButton.text
                    color: setPrinterHeightButton.enabled ? Constants.primaryColor : Constants.textPrimaryColor
                    font.pixelSize: 14
                    horizontalAlignment: Text.AlignHCenter
                    verticalAlignment: Text.AlignVCenter
                    wrapMode: Text.WordWrap
                }
                background: Rectangle {
                    radius: Constants.buttonRadius
                    color: Constants.cardBackgroundColor
                    border.color: setPrinterHeightButton.enabled ? Constants.primaryColor : Constants.cardBorderColor
                    border.width: 1
                }
            }
        }
    }
}
