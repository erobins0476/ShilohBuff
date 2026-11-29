import QtQuick
import QtQuick.Controls
import QtQuick.Shapes

import "../"
import "../Panels"
import "../Modals"

Rectangle {
    id: root
    color: Constants.pageBackgroundColor


    property var settings: controller.settings
    property string deskName: settings["Desk Name"]
    property string dateText: "-------------"
    property string timeText: "--:--:-- AM"

    property alias platformsPanel: platformsPanelItem
    property alias voiceGesturePanel: voiceGesturePanelItem
    property alias presetsPanel: presetsPanelItem

    property alias gestureControlModal: gestureControlCenter
    property alias presetsModal: presetsModal
    property alias settingsModal: settingsModal
    property alias namePresetModal: namePresetModal
    property alias commandHistoryModal: commandHistoryModal

    GestureControlCenter { id: gestureControlCenter }
    PresetsModal { id: presetsModal }
    SettingsModal { id: settingsModal }
    NamePresetModal { id: namePresetModal }
    CommandHistoryModal { id: commandHistoryModal }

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
                        text: root.deskName
                        font.pixelSize: 20
                        font.bold: true
                        color: Constants.textPrimaryColor
                    }
                }
            }

            Text {
                text: root.dateText
                font.pixelSize: 16
                color: Constants.textPrimaryColor
                anchors.verticalCenter: parent.verticalCenter
                anchors.horizontalCenter: parent.horizontalCenter
            }

            Row {
                anchors.right: parent.right
                anchors.verticalCenter: parent.verticalCenter
                padding: 12
                spacing: 12
                
                
                Rectangle {
                    id: settingsButton
                    width: 36
                    height: 36
                    radius: 100
                    color: settingsButtonMouseArea.containsMouse ? Constants.cardBackgroundColor : Constants.barBackgroundColor

                    Item {
                        id: settingsIcon
                        anchors.centerIn: parent
                        width: 20
                        height: 20

                        Shape {
                            width: 24
                            height: 24
                            scale: settingsIcon.width / 24
                            transformOrigin: Item.TopLeft
                            layer.enabled: true
                            layer.samples: 4

                            ShapePath {
                                fillColor: Constants.textPrimaryColor
                                strokeColor: "transparent"
                                fillRule: ShapePath.OddEvenFill
                                PathSvg {
                                    path: "M19.14 12.94c.04-.3.06-.61.06-.94 0-.32-.02-.64-.07-.94l2.03-1.58a.49.49 0 0 0 .12-.61l-1.92-3.32a.49.49 0 0 0-.59-.22l-2.39.96c-.5-.38-1.03-.7-1.62-.94l-.36-2.54a.484.484 0 0 0-.48-.41h-3.84c-.24 0-.43.17-.47.41l-.36 2.54c-.59.24-1.13.57-1.62.94l-2.39-.96c-.22-.08-.47 0-.59.22L2.74 8.87c-.12.21-.08.47.12.61l2.03 1.58c-.05.3-.09.63-.09.94s.02.64.07.94l-2.03 1.58a.49.49 0 0 0-.12.61l1.92 3.32c.12.22.37.29.59.22l2.39-.96c.5.38 1.03.7 1.62.94l.36 2.54c.05.24.24.41.48.41h3.84c.24 0 .44-.17.47-.41l.36-2.54c.59-.24 1.13-.56 1.62-.94l2.39.96c.22.08.47 0 .59-.22l1.92-3.32c.12-.22.07-.47-.12-.61zM12 15.6c-1.98 0-3.6-1.62-3.6-3.6s1.62-3.6 3.6-3.6 3.6 1.62 3.6 3.6-1.62 3.6-3.6 3.6"
                                }
                            }
                        }
                    }

                    MouseArea {
                        id: settingsButtonMouseArea
                        anchors.fill: parent
                        hoverEnabled: true
                        onClicked: root.settingsModal.open()
                    }
                }

                Rectangle {
                    id: closeAppButton
                    width: 36
                    height: 36
                    radius: 100
                    color: closeAppButtonMouseArea.containsMouse
                        ? Constants.cardBackgroundColor
                        : Constants.barBackgroundColor

                    Text {
                        anchors.centerIn: parent
                        text: "×"
                        color: Constants.textPrimaryColor
                        font.pixelSize: 32
                        font.bold: true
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
                    height: parent.height
                }
            }

            PlatformsPanel {
                id: platformsPanelItem
                width: columnGuide.width
                height: columnGuide.height
            }

            PresetsPanel {
                id: presetsPanelItem
                width: columnGuide.width
                height: columnGuide.height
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
                anchors.leftMargin: 14
                spacing: 14

                
                Rectangle {
                    id: cameraButton
                    width: 36
                    height: 36
                    radius: 100
                    color: cameraButtonMouseArea.containsMouse ? Constants.cardBackgroundColor : Constants.barBackgroundColor

                    Item {
                        id: cameraIcon
                        anchors.centerIn: parent
                        width: 20
                        height: 20

                        Shape {
                            width: 24
                            height: 24
                            scale: cameraIcon.width / 24
                            transformOrigin: Item.TopLeft
                            layer.enabled: true
                            layer.samples: 4

                            ShapePath {
                                fillColor: controller.cameraStatus ? Constants.onlineColor : Constants.textPrimaryColor
                                strokeColor: "transparent"
                                fillRule: ShapePath.OddEvenFill
                                PathSvg {
                                    path: "M4 4h3l2-2h6l2 2h3a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2m8 3a5 5 0 0 0-5 5 5 5 0 0 0 5 5 5 5 0 0 0 5-5 5 5 0 0 0-5-5m0 2a3 3 0 0 1 3 3 3 3 0 0 1-3 3 3 3 0 0 1-3-3 3 3 0 0 1 3-3"
                                }
                            }
                        }
                    }

                    MouseArea {
                        id: cameraButtonMouseArea
                        anchors.fill: parent
                        hoverEnabled: true
                        onClicked: controller.setCameraStatus(!controller.cameraStatus)
                    }
                }


                Rectangle {
                    id: micButton
                    width: 36
                    height: 36
                    radius: 100
                    color: micButtonMouseArea.containsMouse ? Constants.cardBackgroundColor : Constants.barBackgroundColor

                    Item {
                        id: micIcon
                        anchors.centerIn: parent
                        width: 20
                        height: 20

                        Shape {
                            width: 24
                            height: 24
                            scale: micIcon.width / 24
                            transformOrigin: Item.TopLeft
                            layer.enabled: true
                            layer.samples: 4

                            ShapePath {
                                fillColor: controller.micStatus ? Constants.onlineColor : Constants.textPrimaryColor
                                strokeColor: "transparent"
                                fillRule: ShapePath.OddEvenFill
                                PathSvg {
                                    path: "M12 14c1.66 0 2.99-1.34 2.99-3L15 5c0-1.66-1.34-3-3-3S9 3.34 9 5v6c0 1.66 1.34 3 3 3m5.3-3c0 3-2.54 5.1-5.3 5.1S6.7 14 6.7 11H5c0 3.41 2.72 6.23 6 6.72V21h2v-3.28c3.28-.48 6-3.3 6-6.72z"
                                }
                            }
                        }
                    }

                    MouseArea {
                        id: micButtonMouseArea
                        anchors.fill: parent
                        hoverEnabled: true
                        onClicked: controller.setMicStatus(!controller.micStatus)
                    }
                }
                
                Rectangle {
                    id: assistantButton
                    width: 36
                    height: 36
                    radius: 100
                    color: assistantButtonMouseArea.containsMouse ? Constants.cardBackgroundColor : Constants.barBackgroundColor

                    Item {
                        id: assistantIcon
                        anchors.centerIn: parent
                        width: 20
                        height: 20

                        Shape {
                            width: 24
                            height: 24
                            scale: assistantIcon.width / 24
                            transformOrigin: Item.TopLeft
                            layer.enabled: true
                            layer.samples: 4

                            ShapePath {
                                fillColor: controller.assistantStatus ? Constants.onlineColor : Constants.textPrimaryColor
                                strokeColor: "transparent"
                                fillRule: ShapePath.OddEvenFill
                                PathSvg {
                                    path: "M17.5 15.5c0 1.11-.89 2-2 2s-2-.89-2-2 .9-2 2-2 2 .9 2 2m-9-2c-1.1 0-2 .9-2 2s.9 2 2 2 2-.89 2-2-.89-2-2-2M23 15v3c0 .55-.45 1-1 1h-1v1c0 1.11-.89 2-2 2H5a2 2 0 0 1-2-2v-1H2c-.55 0-1-.45-1-1v-3c0-.55.45-1 1-1h1c0-3.87 3.13-7 7-7h1V5.73c-.6-.34-1-.99-1-1.73 0-1.1.9-2 2-2s2 .9 2 2c0 .74-.4 1.39-1 1.73V7h1c3.87 0 7 3.13 7 7h1c.55 0 1 .45 1 1m-2 1h-2v-2c0-2.76-2.24-5-5-5h-4c-2.76 0-5 2.24-5 5v2H3v1h2v3h14v-3h2z"
                                }
                            }
                        }
                    }

                    MouseArea {
                        id: assistantButtonMouseArea
                        anchors.fill: parent
                        hoverEnabled: true
                        onClicked: controller.setAssistantStatus(!controller.assistantStatus)
                    }
                }
            }

            Rectangle {
                id: emergencyStopButton
                anchors.horizontalCenter: parent.horizontalCenter
                anchors.verticalCenter: parent.verticalCenter
                width: 124
                height: Constants.buttonHeight - 16
                radius: Constants.buttonRadius
                border.color: Constants.dangerColor
                border.width: 1
                color: Constants.dangerColor
                Column {
                    anchors.verticalCenter: parent.verticalCenter
                    anchors.horizontalCenter: parent.horizontalCenter
                    anchors.leftMargin: 12
                    spacing: 2

                    Text {
                        text: "Emergency Stop"
                        color: Constants.textPrimaryColor
                        font.bold: true
                        font.pixelSize: 14
                    }
                }

                MouseArea {
                    id: emergencyStopButtonMouseArea
                    anchors.fill: parent
                    hoverEnabled: true
                    onClicked: controller.setEmergencyStop()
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
         