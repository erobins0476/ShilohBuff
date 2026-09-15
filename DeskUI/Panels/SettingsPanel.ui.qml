import QtQuick
import QtQuick.Controls
// Constants.qml lives one folder up (in the project root).
import "../"

Rectangle {
    id: root
    color: Constants.cardBackgroundColor
    radius: Constants.cardRadius
    border.color: Constants.cardBorderColor
    border.width: 2

    signal setDateTimeClicked
    signal setDeskNameClicked
    signal cameraMicToggleClicked
    signal speakerClicked
    signal openSettingsClicked

    Column {
        anchors.fill: parent
        anchors.margins: 30
        spacing: 12

        Text {
            text: "Settings"
            font.pixelSize: 20
            font.bold: true
            color: Constants.textPrimaryColor
        }

        Item {
            width: 1
            height: 4
        }

        Row {
            width: parent.width
            spacing: 16
            anchors.horizontalCenter: parent.horizontalCenter
            height: parent.height / 6

            TextField {
                id: targetHour
                width: parent.width * 0.19 - parent.spacing / 2
                height: parent.height
                placeholderText: "HH"
                color: Constants.textPrimaryColor
                placeholderTextColor: Constants.textMutedColor
                validator: DoubleValidator {
                    bottom: 0
                    top: 23
                    decimals: 0
                }

                background: Rectangle {
                    radius: Constants.buttonRadius
                    color: Constants.cardBackgroundColor
                    border.color: Constants.cardBorderColor
                    border.width: 1
                }
            }

            TextField {
                id: targetMinute
                width: parent.width * 0.19 - parent.spacing / 2
                height: parent.height
                placeholderText: "MM"
                color: Constants.textPrimaryColor
                placeholderTextColor: Constants.textMutedColor
                validator: DoubleValidator {
                    bottom: 0
                    top: 59
                    decimals: 0
                }

                background: Rectangle {
                    radius: Constants.buttonRadius
                    color: Constants.cardBackgroundColor
                    border.color: Constants.cardBorderColor
                    border.width: 1
                }
            }

            ComboBox {
                id: timeModeCombo
                width: parent.width * 0.19 - parent.spacing / 2
                height: parent.height
                model: ["AM", "PM", "Military"]
                currentIndex: 1
                onActivated: root.timeModeSelected(currentText)

                contentItem: Text {
                    text: timeModeCombo.displayText
                    font.pixelSize: 14
                    color: Constants.textPrimaryColor
                    verticalAlignment: Text.AlignVCenter
                    leftPadding: 12
                }
                background: Rectangle {
                    radius: Constants.buttonRadius
                    color: Constants.cardBackgroundColor
                    border.color: Constants.cardBorderColor
                    border.width: 1.5
                }
                delegate: ItemDelegate {
                    width: timeModeCombo.width
                    height: Constants.buttonHeight
                    highlighted: timeModeCombo.highlightedIndex === index

                    contentItem: Text {
                        text: modelData
                        color: Constants.textPrimaryColor
                        font.pixelSize: 14
                        verticalAlignment: Text.AlignVCenter
                        leftPadding: 12
                    }
                    background: Rectangle {
                        color: highlighted ? Constants.activeTintColor : Constants.cardBackgroundColor
                    }
                }

                popup: Popup {
                    y: timeModeCombo.height + 4
                    width: timeModeCombo.width
                    implicitHeight: contentItem.implicitHeight
                    padding: 1

                    contentItem: ListView {
                        clip: true
                        implicitHeight: contentHeight
                        model: timeModeCombo.popup.visible ? timeModeCombo.delegateModel : null
                        currentIndex: timeModeCombo.highlightedIndex
                    }

                    background: Rectangle {
                        radius: Constants.buttonRadius
                        color: Constants.cardBackgroundColor
                        border.color: Constants.cardBorderColor
                        border.width: 1
                    }
                }
            }

            Button {
                id: timeButton
                text: "Set System Time"
                width: parent.width * 0.40 - parent.spacing / 2
                height: parent.height
                enabled: targetHour.text.length > 0
                         && targetMinute.text.length > 0
                         && targetHour.acceptableInput
                         && targetMinute.acceptableInput
                onClicked: root.setDateTimeClicked()
                contentItem: Text {
                    text: timeButton.text
                    color: Constants.textPrimaryColor
                    font.pixelSize: 14
                    horizontalAlignment: Text.AlignHCenter
                    verticalAlignment: Text.AlignVCenter
                }
                background: Rectangle {
                    radius: Constants.buttonRadius
                    color: Constants.cardBackgroundColor
                    border.color: Constants.cardBorderColor
                    border.width: 1
                }
            }
        }

        Row {
            width: parent.width
            spacing: 16
            anchors.horizontalCenter: parent.horizontalCenter
            height: parent.height / 6

            ComboBox {
                id: monthCombo
                width: parent.width * 0.27 - parent.spacing / 2
                height: parent.height
                model: ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
                currentIndex: 1
                onActivated: root.timeModeSelected(currentText)

                contentItem: Text {
                    text: monthCombo.displayText
                    font.pixelSize: 14
                    color: Constants.textPrimaryColor
                    verticalAlignment: Text.AlignVCenter
                    leftPadding: 12
                }
                background: Rectangle {
                    radius: Constants.buttonRadius
                    color: Constants.cardBackgroundColor
                    border.color: Constants.cardBorderColor
                    border.width: 1.5
                }
                delegate: ItemDelegate {
                    width: monthCombo.width
                    height: Constants.buttonHeight
                    highlighted: monthCombo.highlightedIndex === index

                    contentItem: Text {
                        text: modelData
                        color: Constants.textPrimaryColor
                        font.pixelSize: 14
                        verticalAlignment: Text.AlignVCenter
                        leftPadding: 12
                    }
                    background: Rectangle {
                        color: highlighted ? Constants.activeTintColor : Constants.cardBackgroundColor
                    }
                }

                popup: Popup {
                    y: monthCombo.height + 4
                    width: monthCombo.width
                    implicitHeight: contentItem.implicitHeight
                    padding: 1

                    contentItem: ListView {
                        clip: true
                        implicitHeight: contentHeight
                        model: monthCombo.popup.visible ? monthCombo.delegateModel : null
                        currentIndex: monthCombo.highlightedIndex
                    }

                    background: Rectangle {
                        radius: Constants.buttonRadius
                        color: Constants.cardBackgroundColor
                        border.color: Constants.cardBorderColor
                        border.width: 1
                    }
                }
            }

            ComboBox {
                id: dayCombo
                width: parent.width * 0.15 - parent.spacing / 2
                height: parent.height
                model: ["1", "2", "3", "4", "5", "6", "7", "8", "9", "10", "11", "12", "13", "14", "15", "16", "17", "18", "19", "20", "21", "22", "23", "24", "25", "26", "27", "28", "29", "30", "31"]
                currentIndex: 1
                onActivated: root.timeModeSelected(currentText)

                contentItem: Text {
                    text: dayCombo.displayText
                    font.pixelSize: 14
                    color: Constants.textPrimaryColor
                    verticalAlignment: Text.AlignVCenter
                    leftPadding: 12
                }
                background: Rectangle {
                    radius: Constants.buttonRadius
                    color: Constants.cardBackgroundColor
                    border.color: Constants.cardBorderColor
                    border.width: 1.5
                }
                delegate: ItemDelegate {
                    width: dayCombo.width
                    height: Constants.buttonHeight
                    highlighted: dayCombo.highlightedIndex === index

                    contentItem: Text {
                        text: modelData
                        color: Constants.textPrimaryColor
                        font.pixelSize: 14
                        verticalAlignment: Text.AlignVCenter
                        leftPadding: 12
                    }
                    background: Rectangle {
                        color: highlighted ? Constants.activeTintColor : Constants.cardBackgroundColor
                    }
                }

                popup: Popup {
                    y: dayCombo.height + 4
                    width: dayCombo.width
                    implicitHeight: contentItem.implicitHeight
                    padding: 1

                    contentItem: ListView {
                        clip: true
                        implicitHeight: contentHeight
                        model: dayCombo.popup.visible ? dayCombo.delegateModel : null
                        currentIndex: dayCombo.highlightedIndex
                    }

                    background: Rectangle {
                        radius: Constants.buttonRadius
                        color: Constants.cardBackgroundColor
                        border.color: Constants.cardBorderColor
                        border.width: 1
                    }
                }
            }

            TextField {
                id: targetYear
                width: parent.width * 0.15 - parent.spacing / 2
                height: parent.height
                placeholderText: "YYYY"
                color: Constants.textPrimaryColor
                placeholderTextColor: Constants.textMutedColor
                validator: DoubleValidator {
                    bottom: 0
                    top: 3000
                    decimals: 0
                }

                background: Rectangle {
                    radius: Constants.buttonRadius
                    color: Constants.cardBackgroundColor
                    border.color: Constants.cardBorderColor
                    border.width: 1
                }
            }

            Button {
                id: dateButton
                text: "Set System Date"
                width: parent.width * 0.40 - parent.spacing / 2
                height: parent.height
                onClicked: root.setDeskNameClicked()
                contentItem: Text {
                    text: dateButton.text
                    color: Constants.textPrimaryColor
                    font.pixelSize: 14
                    horizontalAlignment: Text.AlignHCenter
                    verticalAlignment: Text.AlignVCenter
                }
                background: Rectangle {
                    radius: Constants.buttonRadius
                    color: Constants.cardBackgroundColor
                    border.color: Constants.cardBorderColor
                    border.width: 1
                }
            }
        }

        Row {
            width: parent.width
            spacing: 16
            anchors.horizontalCenter: parent.horizontalCenter
            height: parent.height / 6

            TextField {
                id: targetDeskName
                width: parent.width * 0.60 - parent.spacing / 2
                height: parent.height
                placeholderText: "Enter new desk name"
                color: Constants.textPrimaryColor
                placeholderTextColor: Constants.textMutedColor
                validator: DoubleValidator {
                    bottom: 0
                    top: 23
                    decimals: 0
                }

                background: Rectangle {
                    radius: Constants.buttonRadius
                    color: Constants.cardBackgroundColor
                    border.color: Constants.cardBorderColor
                    border.width: 1
                }
            }

            Button {
                id: deskNameButton
                text: "Set Desk Name"
                width: parent.width * 0.40 - parent.spacing / 2
                height: parent.height
                onClicked: root.setDeskNameClicked()
                contentItem: Text {
                    text: deskNameButton.text
                    color: Constants.textPrimaryColor
                    font.pixelSize: 14
                    horizontalAlignment: Text.AlignHCenter
                    verticalAlignment: Text.AlignVCenter
                }
                background: Rectangle {
                    radius: Constants.buttonRadius
                    color: Constants.cardBackgroundColor
                    border.color: Constants.cardBorderColor
                    border.width: 1
                }
            }
        }

        Row {
            width: parent.width
            spacing: 16
            height: parent.height / 6

            Slider {
                width: parent.width * 0.60 - parent.spacing / 2
                anchors.verticalCenter: parent.verticalCenter
            }

            Button {
                id: speakerButton
                text: "Set Speaker Volume"
                width: parent.width * 0.40 - parent.spacing / 2
                height: parent.height
                onClicked: root.speakerClicked()
                contentItem: Text {
                    text: speakerButton.text
                    color: Constants.textPrimaryColor
                    font.pixelSize: 14
                    horizontalAlignment: Text.AlignHCenter
                    verticalAlignment: Text.AlignVCenter
                }
                background: Rectangle {
                    radius: Constants.buttonRadius
                    color: Constants.cardBackgroundColor
                    border.color: Constants.cardBorderColor
                    border.width: 1
                }
            }
        }
    }
}
