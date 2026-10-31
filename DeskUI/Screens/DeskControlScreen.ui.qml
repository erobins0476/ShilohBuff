import QtQuick
import QtQuick.Controls
// Constants.qml lives one folder up (in the project root).
import "../"
// PlatformsPanel, VoiceGesturePanel, PresetsPanel, SettingsPanel live
// in the sibling Panels/ folder — import it by relative path.
import "../Panels"

// Pure visual form: assembles the four panels, header, on a light
// page background. No behavior lives here — that's in
// DeskControlScreenLogic.qml. The "alias" properties expose each panel
// so the logic file can listen to their signals
// (e.g. root.platformsPanel.emergencyStopClicked).
Rectangle {
    id: root
    width: Constants.width
    height: Constants.height
    color: Constants.pageBackgroundColor

    property string appTitle: "Gideon's Desk"
    property string deskName: "Gideon's Desk"
    property string dateText: "-------------"
    property string timeText: "--:--:-- AM"

    property alias platformsPanel: platformsPanelItem
    property alias voiceGesturePanel: voiceGesturePanelItem
    property alias presetsPanel: presetsPanelItem
    property alias settingsPanel: settingsPanelItem
    property alias statusPanel: statusPanelItem

    Column {
        anchors.fill: parent

        // Header
        Rectangle {
            id: header
            width: parent.width
            height: 60
            color: Constants.barBackgroundColor

            Rectangle {
                anchors.bottom: parent.bottom
                width: parent.width
                height: 2
                color: Constants.cardBorderColor
            }

            Row {
                anchors.left: parent.left
                anchors.verticalCenter: parent.verticalCenter
                anchors.leftMargin: 14
                spacing: 12

                Rectangle {
                    width: 40
                    height: 40
                    radius: 10
                    color: Constants.primaryColor
                    anchors.verticalCenter: parent.verticalCenter
                    Text {
                        anchors.centerIn: parent
                        text: "G"
                        color: "#ffffff"
                        font.pixelSize: 18
                        font.bold: true
                    }
                }

                Row {
                    spacing: 8
                    anchors.verticalCenter: parent.verticalCenter
                    Text {
                        text: root.appTitle
                        font.pixelSize: 20
                        font.bold: true
                        font.family: Constants.font.family
                        color: Constants.textPrimaryColor
                    }
                }
            }

            Text {
                text: root.dateText
                font.pixelSize: 16
                font.family: Constants.font.family
                color: Constants.textPrimaryColor
                anchors.verticalCenter: parent.verticalCenter
                anchors.horizontalCenter: parent.horizontalCenter
            }

            Row {
                anchors.right: parent.right
                anchors.verticalCenter: parent.verticalCenter
                padding: 8
                spacing: 40

                Rectangle {
                    id: closeAppButton
                    width: 36
                    height: 36
                    radius: 100
                    color: closeAppButtonMouseArea.containsMouse
                        ? Constants.cardBackgroundColor
                        : Constants.barBackgroundColor

                    Column {
                        anchors.verticalCenter: parent.verticalCenter
                        anchors.horizontalCenter: parent.horizontalCenter
                        spacing: 2

                        Text {
                            text: "×"
                            color: Constants.textPrimaryColor
                            font.pixelSize: 32
                            font.bold: true
                            horizontalAlignment: Text.AlignHCenter
                            verticalAlignment: Text.AlignVCenter
                        }
                    }

                    MouseArea {
                        id: closeAppButtonMouseArea
                        anchors.fill: parent
                        hoverEnabled: true
                        onClicked: Qt.quit()
                    }
                }
            }
        }

        // ===== CONTENT AREA (3 columns of cards) =====
        Row {
            id: contentRow
            width: parent.width
            height: parent.height - header.height - footer.height
            spacing: 12
            leftPadding: 12
            rightPadding: 12
            topPadding: 12
            bottomPadding: 12

            Column {
                id: columnGuide
                width: (contentRow.width - contentRow.leftPadding
                        - contentRow.rightPadding - contentRow.spacing * 2) / 3
                height: contentRow.height - contentRow.topPadding - contentRow.bottomPadding
                spacing: 12

                VoiceGesturePanel {
                    id: voiceGesturePanelItem
                    width: parent.width
                    height: parent.height * 0.64
                }

                StatusPanel {
                    id: statusPanelItem
                    width: parent.width
                    height: parent.height - voiceGesturePanelItem.height - parent.spacing
                }
            }

            PlatformsPanel {
                id: platformsPanelItem
                width: columnGuide.width
                height: columnGuide.height
            }

            Column {
                width: columnGuide.width
                height: columnGuide.height
                spacing: 12

                PresetsPanel {
                    id: presetsPanelItem
                    width: parent.width
                    height: parent.height * 0.54
                }
                SettingsPanel {
                    id: settingsPanelItem
                    width: parent.width
                    height: parent.height - presetsPanelItem.height - parent.spacing
                }
            }
        }

        // Footer
        Rectangle {
            id: footer
            width: parent.width
            height: 48
            color: Constants.barBackgroundColor

            Rectangle {
                anchors.top: parent.top
                width: parent.width
                height: 2
                color: Constants.cardBorderColor
            }

            Row {
                anchors.left: parent.left
                anchors.verticalCenter: parent.verticalCenter
                anchors.leftMargin: 28
                spacing: 14

                Rectangle {
                    width: 10
                    height: 10
                    radius: 100
                    color: Constants.onlineColor
                    anchors.verticalCenter: parent.verticalCenter
                }

                Row {
                    spacing: 8
                    anchors.verticalCenter: parent.verticalCenter
                    Text {
                        text: "Status: idle"
                        font.pixelSize: 15
                        font.family: Constants.font.family
                        color: Constants.onlineColor
                        anchors.verticalCenter: parent.verticalCenter
                    }
                }
            }


            Button {
                id: emergencyStopButton
                anchors.horizontalCenter: parent.horizontalCenter
                anchors.verticalCenter: parent.verticalCenter
                anchors.bottom: parent.bottom
                anchors.margins: 10
                onClicked: root.emergencyStopClicked()

                contentItem: Text {
                    text: " Emergency Stop "
                    color: Constants.textPrimaryColor
                    font.pixelSize: 13
                    font.bold: true
                    horizontalAlignment: Text.AlignHCenter
                    verticalAlignment: Text.AlignVCenter
                }
                background: Rectangle {
                    radius: Constants.buttonRadius
                    // Emergency stop stays this exact red no matter what theme
                    // the rest of the app uses.
                    color: Constants.dangerColor
                }
            }

            Text {
                text: root.timeText
                font.pixelSize: 15
                font.family: Constants.font.family
                color: Constants.textPrimaryColor
                anchors.verticalCenter: parent.verticalCenter
                anchors.right: parent.right
                anchors.rightMargin: 28
            }
        }
    }
}
