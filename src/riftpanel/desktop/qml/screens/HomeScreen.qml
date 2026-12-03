import QtQuick
import QtQuick.Dialogs
import "../components"

Item {
    id: home
    signal settingsRequested()
    readonly property bool wide: width > 900

    FolderDialog { id: folderDialog; title: "Choose a comic folder"; onAccepted: importer.openUrl(selectedFolder) }
    FileDialog {
        id: fileDialog
        title: "Choose a comic archive"
        nameFilters: ["Comic archives (*.cbz *.zip)"]
        onAccepted: importer.openUrl(selectedFile)
    }

    Image {
        visible: home.wide
        source: iconPath + "rift_art.svg"
        anchors.verticalCenter: parent.verticalCenter
        x: home.width * 0.54
        height: Math.min(home.height * 0.86, home.width * 0.48)
        width: height * 560 / 640
        sourceSize: Qt.size(1120, 1280)
        mipmap: true
        fillMode: Image.PreserveAspectFit
    }

    Column {
        x: home.wide ? home.width * 0.09 : 32
        anchors.verticalCenter: parent.verticalCenter
        width: home.wide ? home.width * 0.42 : home.width - 64
        spacing: 20

        Row {
            spacing: 14
            Image { source: iconPath + "riftpanel.svg"; sourceSize: Qt.size(44, 44) }
            Label {
                text: "RiftPanel"
                font.family: Theme.display
                font.pixelSize: 26
                anchors.verticalCenter: parent.verticalCenter
            }
        }
        Label {
            width: parent.width
            text: "Stories Beyond Reality."
            font.family: Theme.display
            font.pixelSize: Math.max(34, Math.min(60, home.width * 0.045))
            wrapMode: Text.WordWrap
        }
        Label {
            width: Math.min(parent.width, 440)
            text: "Open a comic and turn its pages like the real thing. Choose a folder of images, or a CBZ or ZIP file."
            color: Theme.textSoft
            font.pixelSize: 17
            lineHeight: 1.35
            wrapMode: Text.WordWrap
        }
        Flow {
            width: parent.width
            spacing: 12
            topPadding: 8
            AppButton { primary: true; iconName: "archive"; text: "Open CBZ or ZIP"; onClicked: fileDialog.open() }
            AppButton { iconName: "folder"; text: "Open folder"; onClicked: folderDialog.open() }
        }
        Label { text: "You can also drop a comic onto this window."; color: Theme.textSoft; font.pixelSize: 13 }
        Rectangle {
            visible: importer.state === "error"
            width: Math.min(parent.width, 480)
            height: message.height + 28
            radius: Theme.radius
            color: "#2A1F2E"
            border.color: "#7F3B52"
            Label {
                id: message
                x: 16; y: 14
                width: parent.width - 32
                text: importer.error
                wrapMode: Text.WordWrap
                Accessible.role: Accessible.AlertMessage
            }
        }
    }
    IconButton {
        anchors { right: parent.right; top: parent.top; margins: 16 }
        iconName: "settings"; hint: "Settings"
        onClicked: home.settingsRequested()
    }
}
