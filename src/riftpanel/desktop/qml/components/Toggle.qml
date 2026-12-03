import QtQuick
import QtQuick.Templates as T

T.Switch {
    id: control
    implicitHeight: 32
    hoverEnabled: true
    Accessible.name: text
    contentItem: Label { text: control.text; verticalAlignment: Text.AlignVCenter; opacity: control.enabled ? 1 : 0.4 }
    indicator: Rectangle {
        x: control.width - width
        anchors.verticalCenter: parent.verticalCenter
        width: 42; height: 24; radius: 12
        opacity: control.enabled ? 1 : 0.4
        color: control.checked ? Theme.accentStrong : Theme.surface
        border.width: control.visualFocus ? 2 : 1
        border.color: control.visualFocus ? Theme.accent2 : Theme.border
        Rectangle {
            x: control.checked ? 21 : 3
            anchors.verticalCenter: parent.verticalCenter
            width: 18; height: 18; radius: 9
            color: control.checked ? Theme.spark : Theme.text
            Behavior on x { NumberAnimation { duration: Theme.quick } }
        }
    }
}
