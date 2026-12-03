import QtQuick
import QtQuick.Templates as T

// A row of options where exactly one is selected.
Column {
    id: root
    required property string label
    required property var options   // [{ text, value }]
    required property var value
    signal picked(var value)
    spacing: 8

    Label { visible: text !== ""; text: root.label; color: Theme.textSoft; font.pixelSize: 13 }
    Row {
        spacing: 6
        Repeater {
            model: root.options
            T.Button {
                id: option
                required property var modelData
                readonly property bool active: modelData.value === root.value
                width: (root.width - 6 * (root.options.length - 1)) / root.options.length
                height: 38
                hoverEnabled: true
                Accessible.name: root.label + ": " + modelData.text
                Accessible.role: Accessible.RadioButton
                Accessible.checked: active
                onClicked: root.picked(modelData.value)
                background: Rectangle {
                    radius: Theme.radius
                    color: option.active ? Theme.accentStrong : (option.hovered ? Theme.surfaceHover : Theme.surface)
                    border.width: option.visualFocus ? 2 : 0
                    border.color: Theme.accent2
                    Behavior on color { ColorAnimation { duration: Theme.quick } }
                }
                contentItem: Label {
                    text: option.modelData.text
                    font.pixelSize: 13
                    horizontalAlignment: Text.AlignHCenter
                    verticalAlignment: Text.AlignVCenter
                }
            }
        }
    }
}
