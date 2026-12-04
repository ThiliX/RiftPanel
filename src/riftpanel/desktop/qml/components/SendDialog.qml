import QtQuick
import QtQuick.Controls.Basic as Basic
import QtQuick.Dialogs

// Copy a comic into the folder one of your servers watches.
Basic.Popup {
    id: dialog
    property int comicId: 0
    property string choosing: ""   // the server whose folder is being chosen
    parent: Basic.Overlay.overlay
    anchors.centerIn: parent
    width: Math.min(560, parent ? parent.width - 48 : 560)
    modal: true
    focus: true
    padding: 24
    function start(id) { comicId = id; servers.clearSend(); open() }
    readonly property bool busy: (servers.sending.state ?? "") === "sending"
    closePolicy: busy ? Basic.Popup.NoAutoClose : Basic.Popup.CloseOnEscape | Basic.Popup.CloseOnPressOutside
    Basic.Overlay.modal: Rectangle { color: "#99000000" }
    background: Rectangle { color: Theme.panel; radius: 12; border.color: Theme.border }
    FolderDialog {
        id: picker
        title: "Choose the folder your server watches"
        onAccepted: servers.setFolder(dialog.choosing, selectedFolder)
    }

    contentItem: Column {
        spacing: 14
        Item {
            width: parent.width; height: 36
            Label { text: "Send to my server"; font.family: Theme.display; font.pixelSize: 22; anchors.verticalCenter: parent.verticalCenter }
            IconButton { anchors.right: parent.right; visible: !dialog.busy; iconName: "close"; hint: "Close"; onClicked: dialog.close() }
        }
        Label {
            width: parent.width; wrapMode: Text.Wrap; color: Theme.textSoft; font.pixelSize: 13; lineHeight: 1.3
            text: "RiftPanel copies the comic into the folder your server watches, for example \\\\your-nas\\comics. Your server adds it on its next scan. Nothing already there is replaced."
        }
        Repeater {
            model: servers.servers
            Rectangle {
                id: row
                required property var modelData
                width: parent.width
                height: facts.height + 28
                radius: 10
                color: "#CC171D44"
                border { width: 1; color: Theme.border }
                Column {
                    id: facts
                    x: 14; y: 14
                    width: parent.width - 28
                    spacing: 8
                    Label { text: row.modelData.name; font.weight: Font.DemiBold }
                    Label {
                        width: parent.width; wrapMode: Text.WrapAnywhere; font.pixelSize: 13
                        color: row.modelData.folder ? Theme.textSoft : Theme.warning
                        text: row.modelData.folder || "Choose the folder this server watches first."
                    }
                    Flow {
                        width: parent.width
                        spacing: 8
                        AppButton {
                            objectName: "sendTo"
                            visible: row.modelData.folder !== ""
                            enabled: !dialog.busy
                            implicitHeight: 36
                            primary: true
                            iconName: "archive"
                            text: "Send"
                            onClicked: servers.send(row.modelData.id, dialog.comicId)
                        }
                        AppButton {
                            enabled: !dialog.busy
                            implicitHeight: 36
                            iconName: "folder"
                            text: row.modelData.folder ? "Change folder" : "Choose folder"
                            onClicked: { dialog.choosing = row.modelData.id; picker.open() }
                        }
                    }
                }
            }
        }
        ProgressBar { visible: dialog.busy; width: parent.width; value: servers.sending.share ?? 0 }
        Label {
            visible: text !== ""
            width: parent.width; wrapMode: Text.Wrap
            color: (servers.sending.state ?? "") === "failed" ? Theme.warning : (servers.sending.state ?? "") === "sent" ? "#86EFAC" : Theme.textSoft
            text: servers.sending.message ?? ""
        }
        Row {
            anchors.right: parent.right
            spacing: 10
            AppButton { visible: dialog.busy; text: "Stop"; onClicked: servers.cancelSend() }
            AppButton { visible: !dialog.busy; text: "Done"; onClicked: dialog.close() }
        }
    }
}
