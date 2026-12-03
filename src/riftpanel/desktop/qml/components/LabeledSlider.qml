import QtQuick
import QtQuick.Templates as T

Column {
    id: root
    required property string label
    required property real value
    property real from: 0
    property real to: 1
    property string valueText: Math.round(slider.value * 100) + "%"
    signal moved(real value)
    spacing: 6

    Item {
        width: parent.width; height: 20
        Label { text: root.label; color: Theme.textSoft; font.pixelSize: 13 }
        Label { text: root.valueText; font.pixelSize: 13; anchors.right: parent.right }
    }
    T.Slider {
        id: slider
        width: parent.width
        implicitHeight: 24
        from: root.from; to: root.to
        value: root.value
        Accessible.name: root.label
        onMoved: root.moved(value)
        background: Rectangle {
            y: 10; width: parent.width; height: 4; radius: 2
            color: Theme.surface
            Rectangle { width: slider.visualPosition * parent.width; height: 4; radius: 2; color: Theme.accent }
        }
        handle: Rectangle {
            x: slider.visualPosition * (slider.width - width); y: 4
            width: 16; height: 16; radius: 8
            color: Theme.text
            border.width: slider.visualFocus ? 3 : 0
            border.color: Theme.accent2
        }
    }
}
