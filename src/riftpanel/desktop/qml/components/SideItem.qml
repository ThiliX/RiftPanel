import QtQuick
import QtQuick.Templates as T

T.Button {
    id: control
    property bool active: false
    property string detail: ""
    implicitHeight: 38
    hoverEnabled: true
    Accessible.name: text
    Keys.onReturnPressed: clicked()
    background: Rectangle {
        radius: Theme.radius
        color: control.hovered ? "#1AFFFFFF" : "transparent"
        gradient: control.active ? glowing : null
        Gradient {
            id: glowing
            orientation: Gradient.Horizontal
            GradientStop { position: 0; color: "#803A5BFF" }
            GradientStop { position: 0.6; color: "#407C4FFF" }
            GradientStop { position: 1; color: "#00FF4F93" }
        }
        border.width: control.visualFocus ? 2 : 0
        border.color: Theme.accent2
        Rectangle { visible: control.active; width: 3; height: 18; radius: 2; color: Theme.spark; anchors.verticalCenter: parent.verticalCenter }
    }
    contentItem: Item {
        Label {
            anchors { left: parent.left; leftMargin: 14; right: count.left; rightMargin: 6; verticalCenter: parent.verticalCenter }
            text: control.text
            elide: Text.ElideRight
            font.pixelSize: 14
            color: control.active || control.hovered ? Theme.text : Theme.textSoft
        }
        Label {
            id: count
            anchors { right: parent.right; rightMargin: 12; verticalCenter: parent.verticalCenter }
            text: control.detail; color: Theme.textSoft; font.pixelSize: 13
        }
    }
}
