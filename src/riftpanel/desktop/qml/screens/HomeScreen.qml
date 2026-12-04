import QtQuick
import "../components"

// Shown while the library is empty.
Item {
    id: home
    signal settingsRequested()
    signal archiveRequested()
    signal folderRequested()
    signal discoverRequested()

    // A soft dark pool keeps the words clear of the energy behind them.
    Rectangle {
        anchors.centerIn: parent
        width: Math.min(parent.width, 820); height: parent.height
        gradient: Gradient {
            orientation: Gradient.Horizontal
            GradientStop { position: 0; color: "#00060716" }
            GradientStop { position: 0.5; color: "#66060716" }
            GradientStop { position: 1; color: "#00060716" }
        }
    }
    Column {
        id: content
        anchors.centerIn: parent
        width: Math.min(parent.width - 64, 680)
        spacing: home.height < 600 ? 12 : 18
        opacity: Theme.still ? 1 : 0
        NumberAnimation on opacity { running: !Theme.still; to: 1; duration: 1400; easing.type: Easing.InOutQuad }

        Image {
            anchors.horizontalCenter: parent.horizontalCenter
            source: iconPath + "riftpanel.svg"
            sourceSize: Qt.size(96, 96)
            width: home.height < 600 ? 56 : 88; height: width
        }
        Label {
            width: parent.width
            horizontalAlignment: Text.AlignHCenter
            text: "RiftPanel"
            font.family: Theme.display
            font.pixelSize: Math.max(40, Math.min(72, home.width * 0.055))
        }
        Label {
            width: parent.width
            horizontalAlignment: Text.AlignHCenter
            text: "Stories Beyond Reality."
            font.family: Theme.display
            font.pixelSize: Math.max(20, Math.min(28, home.width * 0.024))
            color: Theme.accent2
            wrapMode: Text.WordWrap
        }
        Label {
            anchors.horizontalCenter: parent.horizontalCenter
            width: Math.min(parent.width, 460)
            horizontalAlignment: Text.AlignHCenter
            text: "Build your comic library and turn pages like the real thing. Start with a folder of images, or a CBZ, ZIP, CBR or RAR file."
            font.pixelSize: 16
            lineHeight: 1.35
            wrapMode: Text.WordWrap
        }
        Row {
            anchors.horizontalCenter: parent.horizontalCenter
            spacing: 12
            topPadding: 8
            AppButton { primary: true; iconName: "archive"; text: "Import comic file"; onClicked: home.archiveRequested() }
            AppButton { iconName: "folder"; text: "Import folder"; onClicked: home.folderRequested() }
        }
        AppButton {
            objectName: "homeDiscover"
            anchors.horizontalCenter: parent.horizontalCenter
            iconName: "globe"
            text: "Find free comics"
            onClicked: home.discoverRequested()
        }
        Label {
            width: parent.width
            horizontalAlignment: Text.AlignHCenter
            text: "You can also drop a comic onto this window."
            color: Theme.textSoft
            font.pixelSize: 13
        }
    }
    IconButton {
        anchors { right: parent.right; top: parent.top; margins: 16 }
        iconName: "settings"; hint: "Settings"
        onClicked: home.settingsRequested()
    }
}
