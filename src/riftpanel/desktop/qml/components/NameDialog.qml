import QtQuick
import QtQuick.Controls.Basic as Basic

// Asks for a name. "accept" returns false to keep the dialog open.
Basic.Popup {
    id: dialog
    property string heading: ""
    property string name: ""
    property string label: "Name"
    property var accept: text => true
    function ask(title, initial, action) { heading = title; name = initial; accept = action; open() }
    function submit() { if (accept(name)) close() }
    parent: Basic.Overlay.overlay
    anchors.centerIn: parent
    width: Math.min(380, parent ? parent.width - 48 : 380)
    modal: true
    focus: true
    padding: 24
    enter: Transition {
        NumberAnimation { property: "opacity"; from: 0; to: 1; duration: Theme.quick }
        NumberAnimation { property: "scale"; from: 0.94; to: 1; duration: Theme.gentle; easing.type: Easing.OutCubic }
    }
    exit: Transition { NumberAnimation { property: "opacity"; to: 0; duration: Theme.quick } }
    Basic.Overlay.modal: Rectangle { color: "#99000000" }
    background: Rectangle { color: Theme.panel; radius: 12; border.color: Theme.border }
    onOpened: { field.value = name; field.focusInput() }
    contentItem: Column {
        spacing: 16
        Label { text: dialog.heading; font.family: Theme.display; font.pixelSize: 20 }
        Field { id: field; width: parent.width; label: dialog.label; value: ""; maximum: 60; onEdited: v => dialog.name = v; onAccepted: dialog.submit() }
        Label { visible: library.notice !== ""; width: parent.width; text: library.notice; color: Theme.warning; wrapMode: Text.WordWrap; font.pixelSize: 14 }
        Row {
            anchors.right: parent.right
            spacing: 10
            AppButton { text: "Cancel"; onClicked: dialog.close() }
            AppButton { primary: true; text: "Save"; onClicked: dialog.submit() }
        }
    }
}
