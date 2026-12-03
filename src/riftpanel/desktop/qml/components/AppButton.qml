import QtQuick
import QtQuick.Templates as T

T.Button {
    id: control
    property bool primary: false
    property string iconName: ""
    implicitWidth: row.implicitWidth + 36
    implicitHeight: 44
    hoverEnabled: true
    focusPolicy: Qt.StrongFocus
    Accessible.name: text
    Keys.onReturnPressed: clicked()
    Keys.onEnterPressed: clicked()

    background: Rectangle {
        radius: height / 2
        color: control.hovered ? Theme.surfaceHover : "#CC171D44"
        // Primary buttons carry the tendrils' light, left to right.
        gradient: control.primary ? light : null
        Gradient {
            id: light
            orientation: Gradient.Horizontal
            GradientStop { position: 0; color: control.hovered ? "#2F6BEB" : "#2459CF" }
            GradientStop { position: 0.55; color: control.hovered ? "#6C55F0" : "#5B49E0" }
            GradientStop { position: 1; color: control.hovered ? "#CB3A93" : "#B02F80" }
        }
        border.width: control.visualFocus ? 2 : 1
        border.color: control.visualFocus || control.hovered ? Theme.accent2 : (control.primary ? "#55FFFFFF" : Theme.border)
        opacity: control.down ? 0.8 : 1
        Behavior on border.color { ColorAnimation { duration: Theme.quick } }
        Behavior on color { ColorAnimation { duration: Theme.quick } }
    }
    contentItem: Item {
        Row {
            id: row
            anchors.centerIn: parent
            spacing: 10
            Image {
                visible: control.iconName !== ""
                source: control.iconName ? iconPath + control.iconName + ".svg" : ""
                sourceSize: Qt.size(20, 20)
                anchors.verticalCenter: parent.verticalCenter
            }
            Label {
                text: control.text
                font.weight: Font.DemiBold
                anchors.verticalCenter: parent.verticalCenter
            }
        }
    }
}
