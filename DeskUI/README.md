# DeskUI — Project Guide

This is a Qt Quick / QML project for the desk control screen, styled as
a card-based dashboard (white rounded cards, blue accent color, on a
light gray page background) rather than the boxed black-border
wireframe look of the first draft.

## How to open it

**Qt Design Studio:** File > Open Project > select `DeskUI.qmlproject`.
Design Studio will show `Screens/DeskControlScreen.ui.qml` in the visual
editor (that's the `mainUiFile`).

**Command line (if you have Qt installed):** from inside the `DeskUI`
folder, run:
```
qml App.qml
```
No extra flags needed — see below for why.

## Why there's no `import DeskUI` anymore

Earlier versions of this project used a named module import
(`import DeskUI`) so files in `Panels/` and `Screens/` could reach
`Constants.qml` and each other. That requires Qt to find a folder
literally named `DeskUI` somewhere on its `QML_IMPORT_PATH` — and
because this *project* folder is also named `DeskUI`, that led to a
confusing chicken-and-egg problem (`module "DeskUI" is not installed`)
that behaved differently across Design Studio's cache, the `qml`
command line, and its reduced/Community edition.

The fix: every file now uses plain **relative directory imports**
instead, e.g.:
```qml
import "../"          // reach Constants.qml one folder up
import "../Panels"    // reach the Panels/ folder from Screens/
import "Screens"      // reach the Screens/ folder from the project root
```
Files in the *same* folder as something they use (e.g.
`DeskControlScreenLogic.qml` using `DeskControlScreen.ui.qml`) need no
import at all — QML always makes same-directory types available
automatically.

Relative imports resolve purely from the file's own location on disk,
so they don't depend on `QML_IMPORT_PATH`, `.qmlproject` settings, or
any cache file. This is why the project should now open and run with
zero extra configuration, in Design Studio or from the command line.

## The core idea: "form" + "logic" pairs

Qt Design Studio splits every screen into two files with the same name:

- **`Thing.ui.qml`** — the *form*. Pure visual structure: rectangles,
  text, buttons, layout, colors, `signal` declarations. Design Studio
  edits this visually and will complain (or silently misbehave) if you
  put real logic (like a `Timer` doing calculations, or JavaScript) in
  here. Buttons only call `root.someSignal()` — they don't decide what
  happens.
- **`Thing.qml`** (sometimes named `ThingLogic.qml` here to avoid
  confusion) — the *logic*. This file does `Thing { ... }` — it wraps
  the form and adds the real behavior: `Connections` blocks that react
  to the form's signals, `Timer`s, calculations, etc.

Your original clock file mixed both in one `.ui.qml` (the `Timer` with
`onTriggered` doing an assignment). I split it into:
- `Screens/ClockScreen.ui.qml` — just the `Text` showing a time string
- `Screens/ClockScreenLogic.qml` — the `Timer` that updates it every second

The desk control screen follows the same pattern:
- `Screens/DeskControlScreen.ui.qml` — form
- `Screens/DeskControlScreenLogic.qml` — logic (button click handlers, clock timer)

## File-by-file map

```
DeskUI/
├── DeskUI.qmlproject          Project file — open this in Qt Design Studio
├── qmldir                     Declares Constants.qml as a singleton so
│                              plain relative imports (e.g. import "../")
│                              can find it as a global instance
├── Constants.qml              Singleton: colors, sizes, fonts (design tokens)
├── App.qml                    The actual application Window — run this
│                              from the command line to launch the app
├── Main.qml                   Content shown inside the Window. Uses a
│                              StackView so you can switch screens later
├── Screens/
│   ├── DeskControlScreen.ui.qml    Desk control FORM (layout only)
│   ├── DeskControlScreenLogic.qml  Desk control LOGIC (behavior)
│   ├── ClockScreen.ui.qml          Clock FORM (layout only)
│   └── ClockScreenLogic.qml        Clock LOGIC (the ticking Timer)
└── Panels/
    ├── PlatformsPanel.ui.qml       Monitor height + Emergency Stop
    ├── VoiceGesturePanel.ui.qml    Listening indicator, command buttons
    ├── PresetsPanel.ui.qml         Clear Desk / All Up / Add / Modify
    └── SettingsPanel.ui.qml        Date/Time, Desk Name, Camera/Mic
```

## How the pieces connect (top to bottom)

1. **`App.qml`** is the Window. It's what you'd double-click to run the
   app. It just loads `Main.qml` and fills the window with it.
2. **`Main.qml`** decides *which screen* to show, using a `StackView`.
   Right now it shows `DeskControlScreenLogic` by default.
3. **`DeskControlScreenLogic.qml`** is `DeskControlScreen { ... }` with
   extra stuff added — `Connections` blocks and a `Timer`. Because QML
   lets one component "extend" another just by using it as the root
   type and adding children, this is a normal, clean way to attach
   behavior to a form without editing the form itself.
4. **`DeskControlScreen.ui.qml`** (the form) lays out the top bar,
   the three-column content area, and the status bar. It places the four
   panel components (`PlatformsPanel`, `VoiceGesturePanel`,
   `PresetsPanel`, `SettingsPanel`) and exposes each one through a
   `property alias` (e.g. `platformsPanel: platformsPanelItem`) so the
   Logic file can reach into them.
5. **Each panel** (`Panels/*.ui.qml`) is self-contained: its own layout,
   its own buttons, and its own `signal` declarations (e.g.
   `signal emergencyStopClicked()`). A panel never decides what a click
   *does* — it just announces "this happened" and lets whoever is
   listening (the screen's Logic file) decide.
6. **`Constants.qml`** is a singleton — any file that imports the folder
   it lives in (e.g. `import "../"` from a panel) can read
   `Constants.width`, `Constants.dangerColor`, etc. Change a value here
   and it updates everywhere at once. This is why panels use
   `Constants.dangerColor` instead of hardcoding `"#e53d2b"` in more
   than one place.
7. **`qmldir`** tells QML that `Constants.qml` is a singleton (so you
   get one shared instance, not a new one per import) and lists the
   other types for documentation purposes. You only need to edit it by
   hand if you add a new file and Design Studio doesn't register it
   automatically.

## Wiring up real hardware / behavior

Right now every button click just does `console.log(...)` inside
`DeskControlScreenLogic.qml`. That's the file you'll edit to make things
actually happen — for example, replace:

```qml
function onEmergencyStopClicked() {
    console.log("EMERGENCY STOP triggered")
    form.statusText = "Status: STOPPED"
}
```

with a call into a C++ backend object, a REST API call, a serial/GPIO
command, or whatever your desk's motors actually listen to.

## Next steps you might want help with

- Wiring a real C++ (or Python via PySide) backend object into QML as a
  context property, so button clicks can control actual hardware
- Adding a second screen (e.g. `ClockScreen` as an idle/screensaver
  state) and switching to it with `stackView.push(...)`
- Persisting settings (desk name, presets) so they survive a restart
