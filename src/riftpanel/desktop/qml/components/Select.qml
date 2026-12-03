import QtQuick
import QtQuick.Controls.Basic as Basic

// A drop-down list of { text, value } options.
Basic.ComboBox {
    id: control
    property string label: ""
    property string current: ""
    signal picked(string value)
    textRole: "text"
    valueRole: "value"
    implicitWidth: 176
    implicitHeight: 40
    hoverEnabled: true
    currentIndex: model.findIndex(o => o.value === current)
    onActivated: index => picked(model[index].value)
    Accessible.name: label
    background: Rectangle {
        radius: Theme.radius
        color: control.hovered ? Theme.surfaceHover : Theme.surface
        border.width: control.visualFocus ? 2 : 1
        border.color: control.visualFocus ? Theme.accent2 : Theme.border
    }
    contentItem: Label {
        leftPadding: 12
        text: control.displayText
        font.pixelSize: 14
        verticalAlignment: Text.AlignVCenter
        elide: Text.ElideRight
    }
    indicator: Image {
        x: control.width - width - 10
        anchors.verticalCenter: parent.verticalCenter
        source: iconPath + "down.svg"; sourceSize: Qt.size(18, 18)
    }
    delegate: Basic.ItemDelegate {
        id: option
        required property var modelData
        required property int index
        width: control.width - 2
        height: 36
        highlighted: control.highlightedIndex === index
        contentItem: Label { text: option.modelData.text; font.pixelSize: 14; verticalAlignment: Text.AlignVCenter }
        background: Rectangle { color: option.highlighted ? Theme.surfaceHover : "transparent"; radius: 6 }
    }
    popup: Basic.Popup {
        y: control.height + 4
        width: control.width
        padding: 1
        implicitHeight: contentItem.implicitHeight + 2
        background: Rectangle { color: Theme.panel; radius: Theme.radius; border.color: Theme.border }
        contentItem: ListView {
            implicitHeight: contentHeight
            model: control.popup.visible ? control.delegateModel : null
            currentIndex: control.highlightedIndex
        }
    }
}
