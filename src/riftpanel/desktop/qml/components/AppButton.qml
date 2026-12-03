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
        radius: Theme.radius
        color: control.primary ? (control.hovered ? Theme.accent : Theme.accentStrong)
                               : (control.hovered ? Theme.surfaceHover : Theme.surface)
        border.width: control.visualFocus ? 2 : 1
        border.color: control.visualFocus || control.hovered ? Theme.accent2 : (control.primary ? "transparent" : Theme.border)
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
