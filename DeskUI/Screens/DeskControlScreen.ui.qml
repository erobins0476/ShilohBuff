import QtQuick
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
            height: 76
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
                anchors.leftMargin: 28
                spacing: 14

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
                anchors.rightMargin: 28
                spacing: 40

                Text {
                    text: root.timeText
                    font.pixelSize: 20
                    font.bold: true
                    font.family: Constants.font.family
                    color: Constants.textPrimaryColor
                    anchors.verticalCenter: parent.verticalCenter
                }
            }
        }

        // ===== CONTENT AREA (3 columns of cards) =====
        Row {
            id: contentRow
            width: parent.width
            height: parent.height - header.height - footer.height
            spacing: 24
            leftPadding: 24
            rightPadding: 24
            topPadding: 24
            bottomPadding: 24

            Column {
                id: columnGuide
                width: (contentRow.width - contentRow.leftPadding
                        - contentRow.rightPadding - contentRow.spacing * 2) / 3
                height: contentRow.height - contentRow.topPadding - contentRow.bottomPadding
                spacing: 20

                PlatformsPanel {
                    id: platformsPanelItem
                    width: parent.width
                    height: parent.height * 0.54
                }

                StatusPanel {
                    id: statusPanelItem
                    width: parent.width
                    height: parent.height - platformsPanelItem.height - parent.spacing
                }
            }

            VoiceGesturePanel {
                id: voiceGesturePanelItem
                width: columnGuide.width
                height: columnGuide.height
            }

            Column {
                width: columnGuide.width
                height: columnGuide.height
                spacing: 20

                PresetsPanel {
                    id: presetsPanelItem
                    width: parent.width
                    height: parent.height * 0.49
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
            height: 50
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
        }
    }
}
