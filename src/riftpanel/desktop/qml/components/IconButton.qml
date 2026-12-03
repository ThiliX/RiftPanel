import QtQuick
import QtQuick.Controls.Basic as Basic
import QtQuick.Templates as T

T.Button {
    id: control
    required property string iconName
    required property string hint
    implicitWidth: 40
    implicitHeight: 40
    hoverEnabled: true
    focusPolicy: Qt.TabFocus
    Accessible.name: hint

    background: Rectangle {
        radius: Theme.radius
        color: control.hovered ? Theme.surfaceHover : "transparent"
        border.width: control.visualFocus ? 2 : 0
        border.color: Theme.accent2
        Behavior on color { ColorAnimation { duration: Theme.quick } }
    }
    contentItem: Item {
        opacity: control.enabled ? (control.hovered ? 1 : 0.8) : 0.25
        Image {
            anchors.centerIn: parent
            source: iconPath + control.iconName + ".svg"
            sourceSize: Qt.size(22, 22)
        }
    }
    Basic.ToolTip {
        id: tip
        visible: control.hovered && control.enabled
        delay: 500
        text: control.hint
        contentItem: Label { text: control.hint; font.pixelSize: 13 }
        background: Rectangle { color: Theme.surface; radius: 6; border.color: Theme.border }
    }
}
