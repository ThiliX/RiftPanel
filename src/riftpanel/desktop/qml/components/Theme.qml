pragma Singleton
import QtQuick

QtObject {
    readonly property color background: "#0B1020"
    readonly property color panel: "#141C2E"
    readonly property color surface: "#1B2740"
    readonly property color surfaceHover: "#243354"
    readonly property color accent: "#8B5CF6"
    readonly property color accentStrong: "#7C4DEB"
    readonly property color accent2: "#38BDF8"
    readonly property color text: "#F5F7FF"
    readonly property color textSoft: "#9CA9C2"
    readonly property color border: "#2A3650"
    readonly property color warning: "#FBBF24"
    readonly property color paper: "#F1ECE2"
    readonly property string display: "Bahnschrift"
    readonly property string body: "Segoe UI"
    readonly property int radius: 8
    readonly property bool still: appSettings.reduceMotion
    readonly property int quick: still ? 0 : 140
}
