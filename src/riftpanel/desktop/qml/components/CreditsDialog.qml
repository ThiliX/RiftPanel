import QtQuick
import QtQuick.Controls.Basic as Basic

// Corrects the credits by hand, one role on each line.
Basic.Popup {
    id: dialog
    property string text: ""
    parent: Basic.Overlay.overlay
    anchors.centerIn: parent
    width: Math.min(460, parent ? parent.width - 48 : 460)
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
    onAboutToShow: text = credits.text
    contentItem: Column {
        spacing: 16
        Label { text: "Credits"; font.family: Theme.display; font.pixelSize: 20 }
        Field { width: parent.width; label: "One line for each role, like Writer: Full Name"; lines: 8; value: dialog.text; onEdited: v => dialog.text = v }
        Row {
            anchors.right: parent.right
            spacing: 10
            AppButton { text: "Cancel"; onClicked: dialog.close() }
            AppButton { primary: true; text: "Save"; onClicked: { credits.save(dialog.text); dialog.close() } }
        }
    }
}
