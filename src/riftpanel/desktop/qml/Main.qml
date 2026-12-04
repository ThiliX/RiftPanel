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
        atHome = appSettings.startScreen === "home"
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
        : library.selectedId > 0 ? "details" : atServer ? "server" : atDiscover ? "discover" : library.empty ? "home" : atHome ? "start" : "library"
    property bool atDiscover: false   // finding free comics
    property bool atServer: false     // browsing one of your own servers
    property bool atHome: true   // the home page, rather than the whole shelf
    readonly property var shelf: atHome ? startScreen : libraryScreen
    function showHome() { library.leaveSeries(); startScreen.go(0); atHome = true }
    property string lastScreen: ""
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
        if (closing.running) return
        // Let the open pages be drawn by the closing book before they go.
        readerScreen.showPagesIn(flight)
        closing.waited = 0
        closing.start()
        if (C.Theme.still) closing.close()
    }
    Timer {
        id: closing
        property int waited: 0
        interval: 16
        repeat: true
        onTriggered: { waited += interval; if (flight.ready || waited > 400) close() }
        function close() {
            stop()
            if (!reader.isOpen) return
            sounds.play("book_close")
            reader.close()
        }
    }
    onCurrentScreenChanged: {
        if (currentScreen === "reader") {
            readerScreen.forceActiveFocus()
            readerScreen.wake()
        }
        const before = lastScreen
        lastScreen = currentScreen
        arrive.hold = 0
        flight.stop()
        arrive.stop()
        screens.opacity = currentScreen === before ? screens.opacity : 0
        screens.scale = 1
        // Let the new screen lay itself out, then send the comic there.
        Qt.callLater(travel, before, currentScreen)
    }
    function travel(before, after) {
        if (after !== currentScreen) return
        const id = library.selectedId, cover = library.detail.cover ?? ""
        const open = detailsScreen.coverRect()
        const showing = detailsScreen.flipped ? detailsScreen.backSource() : ""
        let off = false, opening = false
        if (after === "details" && (before === "library" || before === "start")) {
            const card = shelf.cardFor(id)
            off = card !== null && flight.fly(card.source, card.rect, open)
            if (off) flight.fromAngle = card.angle ?? 0
        } else if (after === "details" && before === "reader") {
            const was = readerScreen.lastLayout
            off = was.spread ? flight.flyClosed(cover, was.rect, open, was.rtl)
                : was.atCover ? flight.fly(cover, was.rect, open) : flight.flyLoose(cover, was.rect, open)
        } else if (after === "reader" && before === "start") {
            const card = startScreen.cardFor(id)
            if (card && readerScreen.opensToSpread) {
                readerScreen.showPagesIn(flight)
                off = opening = flight.flyOpen(card.source, card.rect, readerScreen.bookRect(true), "", reader.rightToLeft)
            } else if (card) {
                off = flight.fly(card.source, card.rect, readerScreen.bookRect(false))
            }
            if (off) flight.fromAngle = card.angle ?? 0
        } else if (after === "reader" && before === "details") {
            if (readerScreen.opensToSpread) {
                readerScreen.showPagesIn(flight)
                off = opening = flight.flyOpen(cover, open, readerScreen.bookRect(true), showing, reader.rightToLeft)
            } else {
                off = flight.fly(cover, open, readerScreen.bookRect(false), showing)
            }
        } else if ((after === "library" || after === "start") && before === "details") {
            const card = shelf.cardFor(leaving.id)
            off = card !== null && flight.fly(card.source, leaving.rect, card.rect, showing)
            if (off) flight.toAngle = card.angle ?? 0
        }
        // The tendrils sweep towards the comic as it opens or closes.
        if (after === "details") energy.surgeTo(open.x + open.width / 2, open.y + open.height / 2)
        else if (after === "reader" || before === "reader") energy.surgeTo(width / 2, height / 2)
        else energy.settle()   // back home or to the shelf: no detour, straight into place
        detailsScreen.showFront()
        flight.landsOnDetails = off && after === "details"
        if (after === "details") leaving.id = id
        arrive.hold = C.Theme.still ? 0
            : off ? (after === "reader" ? flight.flightTime - 60 : 140)
            : energy.shown && (after === "reader" || before === "reader") ? 300 : 0
        if (opening) screens.opacity = 0   // shown when the book has landed
        else arrive.restart()
    }
    // The comic last shown, for the way back to the shelf.
    QtObject {
        id: leaving
        property int id: 0
        property rect rect
    }
    Connections {
        target: library
        function onChanged() { if (library.inSeries) window.atHome = false }
        function onSelectionChanged() {
            if (library.selectedId === 0) leaving.rect = detailsScreen.coverRect()
        }
    }

    RealityEnergyBackground {
        id: energy
        objectName: "energy"
        anchors.fill: parent
        // On the home screen every tendril runs into the orb.
        anchor: startScreen.orbCenter
        pull: window.currentScreen === "start" && startScreen.showPortal && !settingsScreen.shown ? 1 : 0
        // Calm where you work, strongest on the welcome screen.
        strength: settingsScreen.shown ? (settingsScreen.section === "look" ? 1 : 0.45)
            : ({ home: 1, server: 0.35, discover: 0.35, start: 0.6, library: 0.4, details: 0.42, "import": 0.4, reader: 0.55 })[window.currentScreen]
        spread: settingsScreen.shown ? 0.1 : ({ home: 1, server: 0, discover: 0, start: 0.15, library: 0.0, details: 0.0, "import": 0, reader: 0.3 })[window.currentScreen]
    }

    Item {
        id: screens
        anchors.fill: parent
        // Hidden, not only covered: the settings show the background.
        visible: settingsScreen.opacity < 1
        // Opening or closing a comic shows the bloom first, on clean space.
        SequentialAnimation {
            id: arrive
            property int hold: 0
            PropertyAction { target: screens; property: "opacity"; value: 0 }
            PauseAnimation { duration: arrive.hold }
            ParallelAnimation {
                NumberAnimation { target: screens; property: "opacity"; from: 0; to: 1; duration: C.Theme.gentle }
                NumberAnimation { target: screens; property: "scale"; from: window.currentScreen === "reader" ? 1 : 0.985; to: 1; duration: C.Theme.gentle; easing.type: Easing.OutCubic }
            }
        }

    Connections {
        target: reader
        function onComicChanged() { if (reader.isOpen) sounds.play("book_open") }
    }

        DiscoverScreen {
            id: discoverScreen
            objectName: "discoverScreen"
            anchors.fill: parent
            visible: window.currentScreen === "discover"
            onBackRequested: window.atDiscover = false
            onInternetRequested: { settingsScreen.section = "internet"; settingsScreen.open() }
            onDownloadsRequested: downloadsPanel.open()
        }
        ServerScreen {
            objectName: "serverScreen"
            anchors.fill: parent
            visible: window.currentScreen === "server"
            onBackRequested: window.atServer = false
            onDownloadsRequested: downloadsPanel.open()
        }
        HomeScreen {
            anchors.fill: parent
            visible: window.currentScreen === "home"
            onDiscoverRequested: window.atDiscover = true
            onSettingsRequested: settingsScreen.open()
            onArchiveRequested: fileDialog.open()
            onFolderRequested: folderDialog.open()
        }
        StartScreen {
            id: startScreen
            objectName: "startScreen"
            fading: screens.opacity < 1
            anchors.fill: parent
            visible: window.currentScreen === "start"
            awayId: flight.flying && !flight.landsOnDetails && window.currentScreen === "start" ? leaving.id : 0
            onSettingsRequested: settingsScreen.open()
            onArchiveRequested: fileDialog.open()
            onFolderRequested: folderDialog.open()
            onDiscoverRequested: window.atDiscover = true
            onLibraryRequested: { library.category = "all"; window.atHome = false }
            onReadingRequested: { library.category = "reading"; window.atHome = false }
            onDownloadsRequested: downloadsPanel.open()
            onServersRequested: {
                const list = servers.servers
                if (list.length === 0) addServerDialog.start()
                else if (list.length === 1) { servers.openServer(list[0].id); window.atServer = true }
                else { library.category = "all"; window.atHome = false }   // the list is in the sidebar
            }
            onSeriesRequested: id => { library.category = "all"; library.openSeries(id) }
        }
        LibraryScreen {
            id: libraryScreen
            awayId: flight.flying && !flight.landsOnDetails && window.currentScreen === "library" ? leaving.id : 0
            objectName: "libraryScreen"
            onHomeRequested: window.showHome()
            onDiscoverRequested: window.atDiscover = true
            onServerRequested: id => { servers.openServer(id); window.atServer = true }
            onAddServerRequested: addServerDialog.start()
            anchors.fill: parent
            visible: window.currentScreen === "library"
            onSettingsRequested: settingsScreen.open()
            onArchiveRequested: fileDialog.open()
            onFolderRequested: folderDialog.open()
        }
        DetailsScreen {
            id: detailsScreen
            coverAway: flight.flying && flight.landsOnDetails
            objectName: "detailsScreen"
            onInternetSettingsRequested: { settingsScreen.section = "internet"; settingsScreen.open() }
            onDiscoverSearchRequested: words => { discover.query = words; library.select(0); window.atDiscover = true }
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
            onSettingsRequested: quickSettings.open()
            onFullScreenRequested: window.toggleFullScreen()
            onCloseRequested: window.closeComic()
        }

    }

    SettingsScreen {
        id: settingsScreen
        objectName: "settingsScreen"
        anchors.fill: parent
        onComicRequested: id => { reader.close(); library.select(id) }
        onClosed: if (reader.isOpen) readerScreen.forceActiveFocus()
    }

    BookFlight {
        id: flight
        onLanded: { arrive.hold = 0; arrive.restart() }
        onFlyingChanged: if (!flying) clearPages()
        objectName: "flight"
        anchors.fill: parent
    }

    DropArea {
        id: drop
        anchors.fill: parent
        enabled: !settingsScreen.shown && ["home", "start", "library", "details", "discover", "server"].includes(window.currentScreen)
        onDropped: event => { if (event.hasUrls) importer.openUrl(event.urls[0]) }
        Rectangle {
            anchors.fill: parent
            anchors.margins: 12
            visible: drop.containsDrag
            color: "#CC060716"
            radius: 12
            border { width: 2; color: C.Theme.accent }
            C.Label { anchors.centerIn: parent; text: "Drop to import"; font.family: C.Theme.display; font.pixelSize: 30 }
        }
    }
    FolderDialog { id: folderDialog; title: "Choose a comic folder"; onAccepted: importer.openUrl(selectedFolder) }
    FileDialog {
        id: fileDialog
        title: "Choose a comic archive"
        nameFilters: ["Comic archives (*.cbz *.zip *.cbr *.rar)"]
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
    C.AddServerDialog { id: addServerDialog; objectName: "addServerDialog" }
    Connections { target: servers; function onAdded(id) { servers.openServer(id); window.atServer = true } }
    C.DownloadsPanel {
        id: downloadsPanel
        objectName: "downloadsPanel"
        onComicRequested: id => library.select(id)
    }
    C.QuickSettings {
        id: quickSettings
        objectName: "quickSettings"
        onClosed: if (settingsScreen.shown) settingsScreen.forceActiveFocus(); else if (reader.isOpen) readerScreen.forceActiveFocus()
        onAllRequested: settingsScreen.open()
    }
}
