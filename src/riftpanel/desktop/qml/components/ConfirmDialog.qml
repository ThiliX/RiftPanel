import QtQuick
import QtQuick.Controls.Basic as Basic

Basic.Popup {
    id: dialog
    property string heading: ""
    property string message: ""
    property string confirmText: "OK"
    property string cancelText: "Cancel"
    signal confirmed()
    parent: Basic.Overlay.overlay
    anchors.centerIn: parent
    width: Math.min(420, parent ? parent.width - 48 : 420)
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
    contentItem: Column {
        spacing: 14
        Label { width: parent.width; text: dialog.heading; font.family: Theme.display; font.pixelSize: 20; wrapMode: Text.WordWrap }
        Label { width: parent.width; text: dialog.message; color: Theme.textSoft; wrapMode: Text.WordWrap; lineHeight: 1.3 }
        Row {
            anchors.right: parent.right
            spacing: 10
            AppButton { text: dialog.cancelText; focus: true; onClicked: dialog.close() }
            AppButton { primary: true; text: dialog.confirmText; onClicked: { dialog.close(); dialog.confirmed() } }
        }
    }
}
