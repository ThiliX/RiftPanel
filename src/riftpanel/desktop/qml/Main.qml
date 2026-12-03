import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Dialogs
import "screens"
import "components" as C
import "effects"

ApplicationWindow {
    id: window
    objectName: "mainWindow"
    width: 1280
    height: 800
    Component.onCompleted: {
        // Fit small screens, leaving room for the title bar.
        width = Math.max(minimumWidth, Math.min(width, Screen.desktopAvailableWidth - 40))
        height = Math.max(minimumHeight, Math.min(height, Screen.desktopAvailableHeight - 60))
    }
    minimumWidth: 640
    minimumHeight: 480
    visible: true
    title: reader.isOpen ? reader.title + " - RiftPanel" : "RiftPanel"
    color: C.Theme.background

    readonly property string currentScreen:
        importer.state === "scanning" || importer.state === "review" ? "import" : reader.isOpen ? "reader"
        : library.selectedId > 0 ? "details" : library.empty ? "home" : "library"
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
    onCurrentScreenChanged: {
        if (currentScreen === "reader") {
            readerScreen.forceActiveFocus()
            readerScreen.wake()
            energy.rippleFrom(width / 2, height / 2)
        }
        if (currentScreen === "details")   // a pulse from the chosen comic
            energy.rippleFrom((energy.pointer.x + 1) / 2 * width, (energy.pointer.y + 1) / 2 * height)
        arrive.restart()
    }

    RealityEnergyBackground {
        id: energy
        objectName: "energy"
        anchors.fill: parent
        // Calm where you work, strongest on the welcome screen.
        strength: ({ home: 1, library: 0.5, details: 0.55, "import": 0.34, reader: 0.4 })[window.currentScreen]
        spread: ({ home: 1, library: 0.1, details: 0.25, "import": 0, reader: 0.1 })[window.currentScreen]
        paused: readerScreen.turning
    }
    HoverHandler {
        enabled: appSettings.energyEnabled && appSettings.energyParallax && window.currentScreen !== "reader"
        onPointChanged: energy.pointer = Qt.point(2 * point.position.x / window.width - 1, 2 * point.position.y / window.height - 1)
    }

    Item {
        id: screens
        anchors.fill: parent
        ParallelAnimation {
            id: arrive
            NumberAnimation { target: screens; property: "opacity"; from: 0; to: 1; duration: C.Theme.gentle }
            NumberAnimation { target: screens; property: "scale"; from: window.currentScreen === "reader" ? 1 : 0.985; to: 1; duration: C.Theme.gentle; easing.type: Easing.OutCubic }
        }

    Connections {
        target: reader
        function onComicChanged() { if (reader.isOpen) sounds.play("book_open") }
    }

        HomeScreen {
            anchors.fill: parent
            visible: window.currentScreen === "home"
            onSettingsRequested: settingsPanel.open()
            onArchiveRequested: fileDialog.open()
            onFolderRequested: folderDialog.open()
        }
        LibraryScreen {
            objectName: "libraryScreen"
            anchors.fill: parent
            visible: window.currentScreen === "library"
            onSettingsRequested: settingsPanel.open()
            onArchiveRequested: fileDialog.open()
            onFolderRequested: folderDialog.open()
        }
        DetailsScreen {
            objectName: "detailsScreen"
            anchors.fill: parent
            visible: window.currentScreen === "details"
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

    }

    DropArea {
        id: drop
        anchors.fill: parent
        enabled: ["home", "library", "details"].includes(window.currentScreen)
        onDropped: event => { if (event.hasUrls) importer.openUrl(event.urls[0]) }
        Rectangle {
            anchors.fill: parent
            anchors.margins: 12
            visible: drop.containsDrag
            color: "#CC080B17"
            radius: 12
            border { width: 2; color: C.Theme.accent }
            C.Label { anchors.centerIn: parent; text: "Drop to import"; font.family: C.Theme.display; font.pixelSize: 30 }
        }
    }
    FolderDialog { id: folderDialog; title: "Choose a comic folder"; onAccepted: importer.openUrl(selectedFolder) }
    FileDialog {
        id: fileDialog
        title: "Choose a comic archive"
        nameFilters: ["Comic archives (*.cbz *.zip)"]
        onAccepted: importer.openUrl(selectedFile)
    }

    // Messages. A library that cannot be saved stays visible until dismissed.
    Rectangle {
        id: notice
        property bool warningSeen: false
        readonly property string message: importer.state === "error" ? importer.error
            : library.notice !== "" ? library.notice : warningSeen ? "" : library.warning
        visible: message !== "" && window.currentScreen !== "import"
        anchors { horizontalCenter: parent.horizontalCenter; bottom: parent.bottom; bottomMargin: 20 }
        width: Math.min(noticeText.implicitWidth + 72, parent.width - 40)
        height: noticeText.height + 24
        radius: C.Theme.radius
        color: "#2A2440"
        border.color: C.Theme.accent
        C.Label {
            id: noticeText
            objectName: "noticeText"
            x: 16; y: 12
            width: parent.width - 64
            text: notice.message
            wrapMode: Text.Wrap
            Accessible.role: Accessible.AlertMessage
        }
        C.IconButton {
            anchors { right: parent.right; rightMargin: 4; verticalCenter: parent.verticalCenter }
            iconName: "close"; hint: "Dismiss"
            onClicked: {
                if (importer.state === "error") importer.cancel()
                else if (library.notice !== "") library.clearNotice()
                else notice.warningSeen = true
            }
        }
    }
    C.SettingsPanel {
        id: settingsPanel
        objectName: "settingsPanel"
        onClosed: if (reader.isOpen) readerScreen.forceActiveFocus()
    }
}
