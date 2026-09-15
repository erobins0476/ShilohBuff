import QtQuick
import QtQuick.Controls
// Constants.qml is in this same folder (no import needed).
// DeskControlScreenLogic / ClockScreenLogic live in Screens/, so we
// import that folder directly by relative path — this always works,
// regardless of QML_IMPORT_PATH or project settings.
import "Screens"

// The "content" of the app, separate from the Window itself.
// Uses a StackView so you can later push/pop between screens
// (e.g. show ClockScreen as a screensaver, then DeskControlScreen).
Item {
    id: mainRoot
    width: Constants.width
    height: Constants.height

    StackView {
        id: stackView
        anchors.fill: parent
        initialItem: deskControlComponent
    }

    Component {
        id: deskControlComponent
        DeskControlScreenLogic { }
    }

    Component {
        id: clockComponent
        ClockScreenLogic { }
    }

    // Example of how you'd switch screens later:
    // stackView.push(clockComponent)
}
