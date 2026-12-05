import QtQuick
import QtQuick.Controls.Basic as Basic

// Add a Komga, Kavita, Calibre or other OPDS server.
Basic.Popup {
    id: dialog
    parent: Basic.Overlay.overlay
    anchors.centerIn: parent
    width: Math.min(560, parent ? parent.width - 48 : 560)
    modal: true
    focus: true
    padding: 24
    property string name: ""
    property string address: ""
    property string user: ""
    property string password: ""
    function start() { name = ""; address = ""; user = ""; password = ""; passwordBox.text = ""; open() }
    Basic.Overlay.modal: Rectangle { color: "#99000000" }
    background: Rectangle { color: Theme.panel; radius: 12; border.color: Theme.border }
    Connections { target: servers; function onAdded() { dialog.close() } }

    contentItem: Column {
        spacing: 14
        Item {
            width: parent.width; height: 36
            Label { text: "Add your comic server"; font.family: Theme.display; font.pixelSize: 22; anchors.verticalCenter: parent.verticalCenter }
            IconButton { anchors.right: parent.right; iconName: "close"; hint: "Close"; onClicked: dialog.close() }
        }
        Label {
            width: parent.width; wrapMode: Text.Wrap; color: Theme.textSoft; font.pixelSize: 13; lineHeight: 1.3
            text: "Use the OPDS address your server shows. Komga: http://your-pc:25600/opds/v1.2/catalog. Kavita: copy the OPDS link from your user settings. Calibre: http://your-pc:8080/opds."
        }
        Field { width: parent.width; label: "Name (optional)"; value: dialog.name; onEdited: v => dialog.name = v }
        Field { objectName: "serverAddress"; width: parent.width; label: "Address"; value: dialog.address; onEdited: v => dialog.address = v }
        Row {
            width: parent.width
            spacing: 10
            Field { width: (parent.width - 10) / 2; label: "User name (if needed)"; value: dialog.user; onEdited: v => dialog.user = v }
            Column {
                width: (parent.width - 10) / 2
                spacing: 6
                Label { text: "Password (if needed)"; color: Theme.textSoft; font.pixelSize: 13 }
                Rectangle {
                    width: parent.width; height: 40
                    radius: Theme.radius
                    color: Theme.surface
                    border.width: passwordBox.activeFocus ? 2 : 1
                    border.color: passwordBox.activeFocus ? Theme.accent2 : Theme.border
                    Basic.TextField {
                        id: passwordBox
                        anchors { fill: parent; leftMargin: 10; rightMargin: 10 }
                        background: null
                        color: Theme.text
                        echoMode: TextInput.Password
                        font.pixelSize: 14
                        Accessible.name: "Password"
                        onTextEdited: dialog.password = text
                    }
                }
            }
        }
        Label {
            width: parent.width; wrapMode: Text.Wrap; font.pixelSize: 13; color: Theme.textSoft
            text: "Your password is locked to your Windows account and only ever sent to this server. Addresses starting with http:// are only allowed on your home network."
        }
        // http:// sends the password unencrypted: anyone on the same Wi-Fi could read it.
        Label {
            objectName: "plainHttpWarning"
            visible: dialog.address.trim().toLowerCase().startsWith("http://") && (dialog.password !== "" || dialog.user.trim() !== "")
            width: parent.width; wrapMode: Text.Wrap; color: Theme.warning; font.pixelSize: 13
            text: "This address starts with http://, so your user name and password travel unencrypted. Only use it on a network you trust, like your own home Wi-Fi, not a café or hotel. If your server offers https://, use that instead."
        }
        Label { visible: servers.addError !== ""; width: parent.width; wrapMode: Text.Wrap; color: Theme.warning; text: servers.addError }
        Label { visible: !appSettings.internetEnabled; width: parent.width; wrapMode: Text.Wrap; color: Theme.warning; text: "Internet use is switched off in Settings, so the server can't be reached." }
        Row {
            anchors.right: parent.right
            spacing: 10
            AppButton { text: "Cancel"; onClicked: dialog.close() }
            AppButton {
                objectName: "addServer"
                primary: true
                enabled: !servers.adding && dialog.address.trim() !== "" && appSettings.internetEnabled
                text: servers.adding ? "Checking…" : "Add server"
                onClicked: servers.add(dialog.name, dialog.address, dialog.user, dialog.password)
            }
        }
    }
}
