import QtQuick
import QtQuick.Controls.Basic
import "screens"
import "components" as C

ApplicationWindow {
    id: window
    objectName: "mainWindow"
    width: 1280
    height: 800
    minimumWidth: 640
    minimumHeight: 480
    visible: true
    title: reader.isOpen ? reader.title + " - RiftPanel" : "RiftPanel"
    color: C.Theme.background

    readonly property string currentScreen:
        importer.state === "scanning" || importer.state === "review" ? "import" : reader.isOpen ? "reader" : "home"
    property int windowedState: Window.Windowed

    function toggleFullScreen() {
        if (visibility === Window.FullScreen) {
            visibility = windowedState
        } else {
            windowedState = visibility === Window.Maximized ? Window.Maximized : Window.Windowed
            visibility = Window.FullScreen
        }
    }
    function closeComic() {
        if (visibility === Window.FullScreen) toggleFullScreen()
        sounds.play("book_close")
        reader.close()
    }
    onCurrentScreenChanged: if (currentScreen === "reader") { readerScreen.forceActiveFocus(); readerScreen.wake() }

    Connections {
        target: reader
        function onComicChanged() { if (reader.isOpen) sounds.play("book_open") }
    }

    HomeScreen {
        anchors.fill: parent
        visible: window.currentScreen === "home"
        onSettingsRequested: settingsPanel.open()
    }
    ImportScreen {
        anchors.fill: parent
        visible: window.currentScreen === "import"
    }
    ReaderScreen {
        id: readerScreen
        objectName: "readerScreen"
        anchors.fill: parent
        visible: window.currentScreen === "reader"
        isFullScreen: window.visibility === Window.FullScreen
        onSettingsRequested: settingsPanel.open()
        onFullScreenRequested: window.toggleFullScreen()
        onCloseRequested: window.closeComic()
    }

    DropArea {
        id: drop
        anchors.fill: parent
        enabled: window.currentScreen === "home"
        onDropped: event => { if (event.hasUrls) importer.openUrl(event.urls[0]) }
        Rectangle {
            anchors.fill: parent
            anchors.margins: 12
            visible: drop.containsDrag
            color: "#CC0B1020"
            radius: 12
            border { width: 2; color: C.Theme.accent }
            C.Label { anchors.centerIn: parent; text: "Drop to open"; font.family: C.Theme.display; font.pixelSize: 30 }
        }
    }
    C.SettingsPanel {
        id: settingsPanel
        objectName: "settingsPanel"
        onClosed: if (reader.isOpen) readerScreen.forceActiveFocus()
    }
}
