import QtQuick
import "../components"
import "../effects"

FocusScope {
    id: screen
    property bool isFullScreen: false
    property bool pinnedHidden: false
    signal settingsRequested()
    signal fullScreenRequested()
    signal closeRequested()

    // Controls fade while you read and return when the mouse moves.
    property bool awake: true
    readonly property bool controlsShown: awake && !pinnedHidden
    function wake() { awake = true; sleep.restart() }
    Timer {
        id: sleep
        interval: 2600
        onTriggered: barHover.hovered || footerHover.hovered ? restart() : screen.awake = false
    }

    Rectangle {
        anchors.fill: parent
        gradient: Gradient {
            GradientStop { position: 0; color: "#0E1526" }
            GradientStop { position: 1; color: "#070A14" }
        }
    }

    BookView {
        id: bookView
        objectName: "bookView"
        anchors.fill: parent
        edge: screen.isFullScreen ? 20 : 56
    }
    HoverHandler { onPointChanged: screen.wake() }

    Item {
        id: bar
        HoverHandler { id: barHover }
        width: parent.width; height: 56
        opacity: screen.controlsShown ? 1 : 0
        visible: opacity > 0
        Behavior on opacity { NumberAnimation { duration: 220 } }
        IconButton { x: 12; anchors.verticalCenter: parent.verticalCenter; iconName: "back"; hint: "Close comic"; onClicked: screen.closeRequested() }
        Label {
            anchors.centerIn: parent
            width: parent.width - 320
            horizontalAlignment: Text.AlignHCenter
            elide: Text.ElideRight
            text: reader.title
            color: Theme.textSoft
        }
        Row {
            anchors { right: parent.right; rightMargin: 12; verticalCenter: parent.verticalCenter }
            spacing: 4
            IconButton {
                iconName: appSettings.soundEnabled ? "sound" : "mute"
                hint: appSettings.soundEnabled ? "Turn sound off" : "Turn sound on"
                onClicked: appSettings.soundEnabled = !appSettings.soundEnabled
            }
            IconButton { iconName: "settings"; hint: "Settings"; onClicked: screen.settingsRequested() }
            IconButton { iconName: "fullscreen"; hint: screen.isFullScreen ? "Leave full screen (F)" : "Full screen (F)"; onClicked: screen.fullScreenRequested() }
        }
    }

    Row {
        id: footer
        HoverHandler { id: footerHover }
        anchors { bottom: parent.bottom; bottomMargin: 8; horizontalCenter: parent.horizontalCenter }
        spacing: 12
        opacity: screen.controlsShown ? 1 : 0
        visible: opacity > 0
        Behavior on opacity { NumberAnimation { duration: 220 } }
        readonly property bool atStart: reader.spreadIndex <= 0
        readonly property bool atEnd: reader.spreadIndex >= reader.spreadCount - 1
        IconButton {
            iconName: "left"
            hint: reader.rightToLeft ? "Next page" : "Previous page"
            enabled: reader.rightToLeft ? !footer.atEnd : !footer.atStart
            onClicked: bookView.turnSide(true)
        }
        Column {
            anchors.verticalCenter: parent.verticalCenter
            spacing: 6
            Label { width: 160; horizontalAlignment: Text.AlignHCenter; text: reader.pageLabel; font.pixelSize: 13 }
            Rectangle {
                width: 160; height: 3; radius: 2; color: Theme.surface
                Rectangle {
                    height: 3; radius: 2; color: Theme.accent
                    width: parent.width * (reader.spreadCount > 1 ? reader.spreadIndex / (reader.spreadCount - 1) : 1)
                    x: reader.rightToLeft ? parent.width - width : 0
                    Behavior on width { NumberAnimation { duration: 250 } }
                }
            }
        }
        IconButton {
            iconName: "right"
            hint: reader.rightToLeft ? "Previous page" : "Next page"
            enabled: reader.rightToLeft ? !footer.atStart : !footer.atEnd
            onClicked: bookView.turnSide(false)
        }
    }

    Keys.onPressed: event => {
        if (event.modifiers & (Qt.ControlModifier | Qt.AltModifier)) return
        event.accepted = true
        switch (event.key) {
        case Qt.Key_Right: bookView.turnSide(false); break
        case Qt.Key_Left: bookView.turnSide(true); break
        case Qt.Key_F: if (!event.isAutoRepeat) screen.fullScreenRequested(); break
        case Qt.Key_H: screen.pinnedHidden = !screen.pinnedHidden; screen.wake(); break
        case Qt.Key_Escape: screen.isFullScreen ? screen.fullScreenRequested() : screen.closeRequested(); break
        default: event.accepted = false
        }
    }
}
