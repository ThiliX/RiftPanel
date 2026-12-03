import QtQuick
import QtQuick.Templates as T
import QtQuick.Controls.Basic as Basic

// A bookmark hanging out of a book, showing the page it marks.
T.Button {
    id: control
    required property int page
    property real size: 1
    readonly property string hint: "Continue from page " + page
    implicitWidth: 36 * size
    implicitHeight: 116 * size
    hoverEnabled: true
    focusPolicy: Qt.TabFocus
    Accessible.name: hint
    HoverHandler { cursorShape: Qt.PointingHandCursor }
    contentItem: Item {
        Item {
            width: control.width; height: control.height
            // Slides out a little when pointed at.
            y: control.down ? -2 : control.hovered || control.visualFocus ? -10 * control.size : 0
            Behavior on y { enabled: !Theme.still; NumberAnimation { duration: Theme.quick; easing.type: Easing.OutQuad } }
            Rectangle { x: 3; y: 4; width: parent.width; height: parent.height - 14; color: "#55000000"; radius: 3 }
            Image { anchors.fill: parent; source: iconPath + "ribbon.svg"; sourceSize: Qt.size(144, 464); mipmap: true }
            Label {
                anchors { horizontalCenter: parent.horizontalCenter; bottom: parent.bottom; bottomMargin: 30 * control.size }
                text: control.page
                color: "white"
                font.pixelSize: 14 * control.size
                font.bold: true
            }
            Rectangle {
                anchors { fill: parent; margins: -3 }
                visible: control.visualFocus
                color: "transparent"
                radius: 5
                border { width: 2; color: Theme.accent2 }
            }
        }
    }
    Basic.ToolTip {
        visible: control.hovered
        delay: 300
        text: control.hint
        contentItem: Label { text: control.hint; font.pixelSize: 13 }
        background: Rectangle { color: Theme.surface; radius: 6; border.color: Theme.border }
    }
}
