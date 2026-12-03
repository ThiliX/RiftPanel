pragma Singleton
import QtQuick

QtObject {
    readonly property color background: "#080B17"
    readonly property color panel: "#131C31"
    readonly property color surface: "#17243A"
    readonly property color surfaceHover: "#22345A"
    readonly property color accent: "#8957FF"
    readonly property color accentStrong: "#7443E6"
    readonly property color accent2: "#45DDF5"
    readonly property color text: "#F5F7FF"
    readonly property color textSoft: "#A7B4CC"
    readonly property color border: "#2A3650"
    readonly property color spark: "#B6FF52"      // small accents on selected things only
    readonly property color magenta: "#E64BCC"
    readonly property color glass: "#E0111930"     // panels over the moving background
    readonly property color warning: "#FBBF24"
    readonly property color paper: "#F1ECE2"
    readonly property string display: "Bahnschrift"
    readonly property string body: "Segoe UI"
    readonly property int radius: 8
    readonly property bool still: appSettings.reduceMotion
    readonly property int gentle: still ? 0 : 260
    readonly property int quick: still ? 0 : 140
}
