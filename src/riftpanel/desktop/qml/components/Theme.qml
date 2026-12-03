pragma Singleton
import QtQuick

QtObject {
    readonly property color background: "#060716"
    readonly property color panel: "#10142F"
    readonly property color surface: "#171D44"
    readonly property color surfaceHover: "#262E6B"
    readonly property color accent: "#7C6BFF"
    readonly property color accentStrong: "#5B49E0"
    readonly property color accent2: "#7FDCFF"
    readonly property color text: "#F5F7FF"
    readonly property color textSoft: "#AEB9E0"
    readonly property color border: "#2E3770"
    readonly property color spark: "#FFD166"      // small accents on selected things only
    readonly property color magenta: "#FF4F93"
    readonly property color glass: "#D60B0E28"     // panels over the moving background
    readonly property color warning: "#FBBF24"
    readonly property color paper: "#F1ECE2"
    readonly property string display: "Bahnschrift"
    readonly property string body: "Segoe UI"
    readonly property int radius: 8
    readonly property bool still: appSettings.reduceMotion
    readonly property int gentle: still ? 0 : 260
    readonly property int quick: still ? 0 : 140
}
