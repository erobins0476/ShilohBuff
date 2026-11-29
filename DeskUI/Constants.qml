pragma Singleton
import QtQuick

// Central place for design tokens: colors, sizes, fonts.
// Every screen/panel reads from here instead of hardcoding values,
// so changing a color here updates the whole app.
//
// This palette matches the "Gideon" dark theme reference sheet:
// Backgrounds, Text, Accent & Interactive, and two Status groups
// (platform height bar, and system states).
QtObject {

    // ---- Backgrounds ----
    readonly property color pageBackgroundColor: "#111111"   // Page background
    readonly property color cardBackgroundColor: "#1a1a1a"   // Panel / card background
    readonly property color cardBorderColor: "#2a2a2a"       // Borders & dividers
    readonly property color barBackgroundColor: "#0d0d0d"    // Top bar & bottom bar

    // ---- Text ----
    readonly property color textPrimaryColor: "#ffffff"      // Primary text
    readonly property color textSecondaryColor: "#cccccc"    // Secondary text (dates, values)
    readonly property color textMutedColor: "#888888"        // Muted text (labels, hints)
    // Kept as an alias so any older code using textDisabledColor still works.
    readonly property color textDisabledColor: textMutedColor

    // ---- Accent & interactive ----
    readonly property color primaryColor: "#00a8ff"          // Headers, active borders, links
    readonly property color contrastColor: '#ffb400'          // Headers, active borders, links
    readonly property color presetButtonColor: "#1e2a3a"     // Preset buttons (default state)
    // NOTE: the reference sheet lists this as "#00A8FF22" — that's
    // RRGGBB + alpha-as-suffix (a common web/Figma format). QML wants
    // alpha FIRST, as "#AARRGGBB", so 22 (~13% opacity) + 00A8FF becomes:
    readonly property color activeTintColor: "#2200a8ff"     // Active preset / active platform tint

    // ---- Status: platform height bar ----
    readonly property color heightLowColor: "#ffb300"         // Low height (0-33%)
    readonly property color heightMidColor: "#00cc66"         // Mid height (34-66%)
    readonly property color heightHighColor: "#00a8ff"        // High / fully raised (67-100%)

    // ---- Status: system states ----
    readonly property color onlineColor: "#00cc66"            // Online / active / listening / raise arrow
    readonly property color cautionColor: "#ff6600"           // Lower arrow / caution
    readonly property color warningColor: "#ffb300"           // Warning / low confidence
    readonly property color dangerColor: "#ff2222"            // Emergency stop
    readonly property color idleColor: "#888888"              // Idle / offline / inactive

    // Shape
    readonly property int cardRadius: 14
    readonly property int buttonRadius: 8
    readonly property int buttonHeight: 46

    readonly property QtObject font: QtObject {
        readonly property string family: "Segoe UI"
    }
}
