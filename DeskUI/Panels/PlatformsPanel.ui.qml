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
        spacing: 6

        Text {
            text: "Platforms"
            font.pixelSize: 20
            font.bold: true
            color: Constants.textPrimaryColor
        }

        Item {
            width: 1
            height: 8
        }
        
        Row {
            leftPadding: 8
            Text {
                text: "3D Monitor Height - "
                font.pixelSize: 16
                color: Constants.textPrimaryColor
            }
            Text {
                text: root.monitorStateText
                font.pixelSize: 16
                color: Constants.textPrimaryColor
            }
        }

        Item {
            width: 1
            height: 12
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

        Item {
            width: 1
            height: 12
        }

        Row {
            anchors.right: parent.right
            anchors.rightMargin: 16
            width: parent.width - 24
            spacing: 8

            TextField {
                leftPadding: 8
                id: targetMonitorHeightField
                width: parent.width / 3 - parent.spacing / 3
                height: Constants.buttonHeight
                placeholderText: "Inches"
                color: Constants.textPrimaryColor
                placeholderTextColor: Constants.textMutedColor
                horizontalAlignment: Text.AlignHCenter
                verticalAlignment: Text.AlignVCenter
                font.pixelSize: 14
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

            Rectangle {
                id: setMonitorHeightButton
                width: parent.width / 3 - parent.spacing / 3
                height: Constants.buttonHeight
                radius: Constants.buttonRadius
                border.color: Constants.cardBorderColor
                border.width: 1
                color: setMonitorHeightButtonMouseArea.containsMouse
                    ? Constants.cardBorderColor
                    : Constants.cardBackgroundColor

                Column {
                    anchors.verticalCenter: parent.verticalCenter
                    anchors.horizontalCenter: parent.horizontalCenter
                    anchors.leftMargin: 12
                    spacing: 2

                    Text {
                        text: "Set Height"
                        color: Constants.textPrimaryColor
                        font.pixelSize: 14
                    }
                }

                MouseArea {
                    id: setMonitorHeightButtonMouseArea
                    anchors.fill: parent
                    hoverEnabled: true
                    onClicked: root.setTargetMonitorHeightClicked(targetMonitorHeightField.text)
                }
            }

            Rectangle {
                id: retractMonitorButton
                width: parent.width / 3 - parent.spacing / 3
                height: Constants.buttonHeight
                radius: Constants.buttonRadius
                border.color: Constants.cardBorderColor
                border.width: 1
                color: retractMonitorButtonMouseArea.containsMouse
                    ? Constants.cardBorderColor
                    : Constants.cardBackgroundColor

                Column {
                    anchors.verticalCenter: parent.verticalCenter
                    anchors.horizontalCenter: parent.horizontalCenter
                    anchors.leftMargin: 12
                    spacing: 2

                    Text {
                        text: "Retract"
                        color: Constants.textPrimaryColor
                        font.pixelSize: 14
                    }
                }

                MouseArea {
                    id: retractMonitorButtonMouseArea
                    anchors.fill: parent
                    hoverEnabled: true
                    onClicked: root.setTargetMonitorHeightClicked(0)
                }
            }
        }

        Item {
            width: 1
            height: 36
        }

        Row {
            leftPadding: 8
            Text {
                text: "3D Printer Height - "
                font.pixelSize: 16
                color: Constants.textPrimaryColor
            }
            Text {
                text: root.printerStateText
                font.pixelSize: 16
                color: Constants.textPrimaryColor
            }
        }

        Item {
            width: 1
            height: 12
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
        
        Item {
            width: 1
            height: 12
        }

        Row {
            anchors.right: parent.right
            anchors.rightMargin: 16
            width: parent.width - 24
            spacing: 8

            TextField {
                id: targetPrinterHeightField
                width: parent.width / 3 - parent.spacing / 3
                height: Constants.buttonHeight
                anchors.verticalCenter: parent.verticalCenter
                placeholderText: "Inches"
                color: Constants.textPrimaryColor
                placeholderTextColor: Constants.textMutedColor
                horizontalAlignment: Text.AlignHCenter
                verticalAlignment: Text.AlignVCenter
                font.pixelSize: 14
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

            Rectangle {
                id: setPrinterHeightButton
                width: parent.width / 3 - parent.spacing / 3
                height: Constants.buttonHeight
                radius: Constants.buttonRadius
                border.color: Constants.cardBorderColor
                border.width: 1
                color: setPrinterHeightButtonMouseArea.containsMouse
                    ? Constants.cardBorderColor
                    : Constants.cardBackgroundColor

                Column {
                    anchors.verticalCenter: parent.verticalCenter
                    anchors.horizontalCenter: parent.horizontalCenter
                    anchors.leftMargin: 12
                    spacing: 2

                    Text {
                        text: "Set Height"
                        color: Constants.textPrimaryColor
                        font.pixelSize: 14
                    }
                }

                MouseArea {
                    id: setPrinterHeightButtonMouseArea
                    anchors.fill: parent
                    hoverEnabled: true
                    onClicked: root.setTargetPrinterHeightClicked(targetPrinterHeightField.text)
                }
            }

            Rectangle {
                id: retractPrinterButton
                width: parent.width / 3 - parent.spacing / 3
                height: Constants.buttonHeight
                radius: Constants.buttonRadius
                border.color: Constants.cardBorderColor
                border.width: 1
                color: retractPrinterButtonMouseArea.containsMouse
                    ? Constants.cardBorderColor
                    : Constants.cardBackgroundColor

                Column {
                    anchors.verticalCenter: parent.verticalCenter
                    anchors.horizontalCenter: parent.horizontalCenter
                    anchors.leftMargin: 12
                    spacing: 2

                    Text {
                        text: "Retract"
                        color: Constants.textPrimaryColor
                        font.pixelSize: 14
                    }
                }

                MouseArea {
                    id: retractPrinterButtonMouseArea
                    anchors.fill: parent
                    hoverEnabled: true
                    onClicked: root.setTargetPrinterHeightClicked(0)
                }
            }
        }

        Item {
            width: 1
            height: 36
        }
        
        Row {
            leftPadding: 8
            Text {
                text: "Shelf Height - "
                font.pixelSize: 16
                color: Constants.textPrimaryColor
            }
            Text {
                text: root.shelfStateText
                font.pixelSize: 16
                color: Constants.textPrimaryColor
            }
        }

        Item {
            width: 1
            height: 12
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

        Item {
            width: 1
            height: 12
        }

        Row {
            anchors.right: parent.right
            anchors.rightMargin: 16
            width: parent.width - 24
            spacing: 8

            TextField {
                id: targetShelfHeightField
                width: parent.width / 3 - parent.spacing / 3
                height: Constants.buttonHeight
                placeholderText: "Inches"
                color: Constants.textPrimaryColor
                placeholderTextColor: Constants.textMutedColor
                horizontalAlignment: Text.AlignHCenter
                verticalAlignment: Text.AlignVCenter
                font.pixelSize: 14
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

            Rectangle {
                id: setShelfHeightButton
                width: parent.width / 3 - parent.spacing / 3
                height: Constants.buttonHeight
                radius: Constants.buttonRadius
                border.color: Constants.cardBorderColor
                border.width: 1
                color: setShelfHeightButtonMouseArea.containsMouse
                    ? Constants.cardBorderColor
                    : Constants.cardBackgroundColor

                Column {
                    anchors.verticalCenter: parent.verticalCenter
                    anchors.horizontalCenter: parent.horizontalCenter
                    anchors.leftMargin: 12
                    spacing: 2

                    Text {
                        text: "Set Height"
                        color: Constants.textPrimaryColor
                        font.pixelSize: 14
                    }
                }

                MouseArea {
                    id: setShelfHeightButtonMouseArea
                    anchors.fill: parent
                    hoverEnabled: true
                    onClicked: root.setTargetShelfHeightClicked(targetShelfHeightField.text)
                }
            }

            Rectangle {
                id: retractShelfButton
                width: parent.width / 3 - parent.spacing / 3
                height: Constants.buttonHeight
                radius: Constants.buttonRadius
                border.color: Constants.cardBorderColor
                border.width: 1
                color: retractShelfButtonMouseArea.containsMouse
                    ? Constants.cardBorderColor
                    : Constants.cardBackgroundColor

                Column {
                    anchors.verticalCenter: parent.verticalCenter
                    anchors.horizontalCenter: parent.horizontalCenter
                    anchors.leftMargin: 12
                    spacing: 2

                    Text {
                        text: "Retract"
                        color: Constants.textPrimaryColor
                        font.pixelSize: 14
                    }
                }

                MouseArea {
                    id: retractShelfButtonMouseArea
                    anchors.fill: parent
                    hoverEnabled: true
                    onClicked: root.setTargetShelfHeightClicked(0)
                }
            }
        }
    }
}
