import QtQuick
import QtQuick.Controls.Basic
import "../components" as C
import "../effects"
import QtQuick.Dialogs

// A studio for how reading feels: sections, controls, and a live preview beside them.
FocusScope {
    id: screen
    property bool shown: false
    property string section: "reading"
    readonly property bool bookTurning: bookLoader.item ? bookLoader.item.turning : false
    signal comicRequested(int id)
    signal closed()

    readonly property var sections: [
        { key: "reading", text: "Reading", title: "Reading", about: "How pages are laid out in a comic." },
        { key: "turn", text: "Page turn", title: "Page turn", about: "How pages move. Drag a page in the preview to feel it." },
        { key: "sound", text: "Sound", title: "Sound", about: "What you hear while you read." },
        { key: "look", text: "Look", title: "Look", about: "The moving energy behind everything. You see every change right away." },
        { key: "library", text: "Library", title: "Library", about: "Your shelf, and where RiftPanel opens." },
        { key: "internet", text: "Internet", title: "Internet", about: "Off until you turn it on. Reading never needs it." },
        { key: "storage", text: "Storage", title: "Storage and files", about: "Space RiftPanel uses, and comics that moved." },
        { key: "keys", text: "Shortcuts", title: "Shortcuts", about: "Keys that work while you read." },
        { key: "about", text: "About", title: "About RiftPanel", about: "Stories Beyond Reality." }
    ]
    readonly property var now: sections.find(s => s.key === section)
    readonly property bool wide: width >= 940
    readonly property bool hasPreview: ["reading", "turn", "sound", "look", "library"].includes(section)
    readonly property bool bookShown: section === "reading" || section === "turn"
    readonly property real railWidth: wide ? 210 : 144

    function open() {
        if (shown) return
        shown = true
        maintenance.measure()
        forceActiveFocus()
        showBook()
    }
    function close() {
        if (!shown) return
        shown = false
        preview.close()
        closed()
    }
    function showBook() {
        if (!shown) return
        if (section === "reading") preview.show(0)
        else if (section === "turn") preview.show(1)
    }
    onSectionChanged: { controls.contentY = 0; arrive.restart(); showBook() }
    Keys.onEscapePressed: close()

    visible: opacity > 0
    enabled: shown
    opacity: shown ? 1 : 0
    Behavior on opacity { NumberAnimation { duration: C.Theme.gentle } }

    MouseArea { anchors.fill: parent; hoverEnabled: true; acceptedButtons: Qt.AllButtons; onWheel: event => event.accepted = true }
    Rectangle { anchors.fill: parent; color: "#060716"; opacity: screen.section === "look" ? 0.12 : 0.5; Behavior on opacity { NumberAnimation { duration: C.Theme.gentle } } }

    // -- sections ----------------------------------------------------------------
    Rectangle {
        id: rail
        width: screen.railWidth
        height: parent.height
        color: C.Theme.glass
        Row {
            x: 8; y: 16
            spacing: 4
            C.IconButton { objectName: "settingsBack"; iconName: "back"; hint: "Close settings (Esc)"; onClicked: screen.close() }
            C.Label { text: "Settings"; font.family: C.Theme.display; font.pixelSize: screen.wide ? 20 : 17; anchors.verticalCenter: parent.verticalCenter }
        }
        Flickable {
            anchors { fill: parent; topMargin: 74; bottomMargin: 10; leftMargin: 10; rightMargin: 10 }
            contentHeight: list.height
            clip: true
            boundsBehavior: Flickable.StopAtBounds
            Column {
                id: list
                width: parent.width
                spacing: 4
                Repeater {
                    model: screen.sections
                    C.SideItem {
                        required property var modelData
                        objectName: "section_" + modelData.key
                        width: list.width
                        text: modelData.text
                        active: screen.section === modelData.key
                        onClicked: screen.section = modelData.key
                    }
                }
            }
        }
    }

    // -- controls ------------------------------------------------------------------
    Flickable {
        id: controls
        x: rail.width
        width: screen.wide && screen.hasPreview ? Math.max(380, Math.min(480, (screen.width - rail.width) * 0.44)) : screen.width - rail.width
        y: stage.narrowOn ? stage.height : 0
        height: parent.height - y
        contentHeight: page.height + 60
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: ScrollBar { }
        Column {
            id: page
            x: screen.wide ? 36 : 24
            y: screen.wide ? 26 : 18
            width: Math.min(controls.width - 2 * x, screen.hasPreview ? 520 : 720)
            spacing: 24
            NumberAnimation on opacity { id: arrive; running: false; from: 0; to: 1; duration: C.Theme.gentle }
            Column {
                width: parent.width
                spacing: 6
                C.Label { objectName: "settingsTitle"; width: parent.width; text: screen.now.title; font.family: C.Theme.display; font.pixelSize: screen.wide ? 30 : 24; wrapMode: Text.Wrap }
                C.Label { width: parent.width; text: screen.now.about; color: C.Theme.textSoft; font.pixelSize: 14; wrapMode: Text.Wrap }
            }
            Loader {
                width: parent.width
                sourceComponent: ({ reading: reading, turn: turn, sound: sound, look: look, library: shelf,
                                    internet: internet, storage: storage, keys: keys, about: about })[screen.section]
            }
            C.AppButton {
                objectName: "resetSection"
                visible: appSettings.modified.includes(screen.section)
                implicitHeight: 38
                iconName: "undo"
                text: "Reset " + screen.now.text.toLowerCase() + " settings"
                onClicked: appSettings.reset(screen.section)
            }
        }
    }
    component Help: C.Label {
        width: parent ? parent.width : 0
        color: C.Theme.textSoft
        font.pixelSize: 13
        lineHeight: 1.25
        wrapMode: Text.Wrap
    }
    component Group: Column { width: parent ? parent.width : 0; spacing: 24 }
    component Pair: Column { width: parent ? parent.width : 0; spacing: 6 }

    Component {
        id: reading
        Group {
            C.OptionTiles {
                width: parent.width
                label: "Pages shown"
                options: [{ text: "Two pages", value: "double", glyph: "two" }, { text: "One page", value: "single", glyph: "one" }]
                value: appSettings.pageMode
                onPicked: v => appSettings.pageMode = v
            }
            Pair {
                C.OptionTiles {
                    width: parent.width
                    label: "Reading direction for all comics"
                    options: [{ text: "Left to right", value: "ltr", glyph: "ltr" }, { text: "Right to left", value: "rtl", glyph: "rtl" }]
                    value: appSettings.readingDirection
                    onPicked: v => appSettings.readingDirection = v
                }
                Help { text: "Manga is usually read right to left. Each comic can have its own direction on its page." }
            }
            Pair {
                C.Toggle {
                    width: parent.width
                    text: "Show the cover on its own"
                    enabled: appSettings.pageMode === "double"
                    checked: appSettings.coverAlone
                    onToggled: { appSettings.coverAlone = checked; preview.show(0) }
                }
                Help { text: "Keeps the pages paired the way they were printed." }
            }
        }
    }
    Component {
        id: turn
        Group {
            C.OptionTiles {
                width: parent.width
                label: "Style"
                options: [{ text: "Paper curl", value: "curl", glyph: "curl" }, { text: "Fold", value: "fold", glyph: "fold" }, { text: "None", value: "none", glyph: "none" }]
                value: appSettings.pageEffect
                onPicked: v => { appSettings.pageEffect = v; Qt.callLater(screen.demo) }
            }
            C.LabeledSlider {
                width: parent.width
                label: "Turn time"
                enabled: appSettings.pageEffect !== "none"
                opacity: enabled ? 1 : 0.4
                from: 250; to: 2000
                value: appSettings.animationMs
                valueText: (appSettings.animationMs / 1000).toFixed(2) + " s"
                onMoved: v => appSettings.animationMs = Math.round(v)
            }
            C.LabeledSlider {
                width: parent.width
                label: "Curl size"
                enabled: appSettings.pageEffect === "curl"
                opacity: enabled ? 1 : 0.4
                from: 0.1
                value: appSettings.curlAmount
                onMoved: v => appSettings.curlAmount = v
            }
            C.LabeledSlider {
                width: parent.width
                label: "Shadows"
                enabled: appSettings.pageEffect !== "none"
                opacity: enabled ? 1 : 0.4
                value: appSettings.shadowStrength
                onMoved: v => appSettings.shadowStrength = v
            }
            Help { visible: C.Theme.still; text: "Pages turn at once because Reduce motion is on. You can change that under Look." }
        }
    }
    Component {
        id: sound
        Group {
            C.Toggle {
                width: parent.width
                text: "Sound"
                checked: appSettings.soundEnabled
                onToggled: appSettings.soundEnabled = checked
            }
            C.LabeledSlider {
                width: parent.width
                label: "Volume"
                enabled: appSettings.soundEnabled
                opacity: enabled ? 1 : 0.4
                value: appSettings.soundVolume
                onMoved: v => appSettings.soundVolume = v
            }
            Rectangle { width: parent.width; height: 1; color: C.Theme.border }
            C.Toggle { width: parent.width; enabled: appSettings.soundEnabled; text: "Page turning"; checked: appSettings.soundPageTurn; onToggled: appSettings.soundPageTurn = checked }
            C.Toggle { width: parent.width; enabled: appSettings.soundEnabled; text: "Opening a comic"; checked: appSettings.soundBookOpen; onToggled: appSettings.soundBookOpen = checked }
            C.Toggle { width: parent.width; enabled: appSettings.soundEnabled; text: "Closing a comic"; checked: appSettings.soundBookClose; onToggled: appSettings.soundBookClose = checked }
            C.Toggle { width: parent.width; enabled: appSettings.soundEnabled; text: "Bookmarks"; checked: appSettings.soundBookmark; onToggled: appSettings.soundBookmark = checked }
        }
    }
    Component {
        id: look
        Group {
            C.Toggle {
                width: parent.width
                text: "Reality energy background"
                checked: appSettings.energyEnabled
                onToggled: appSettings.energyEnabled = checked
            }
            C.LabeledSlider {
                width: parent.width
                label: "Energy brightness"
                enabled: appSettings.energyEnabled
                opacity: enabled ? 1 : 0.4
                from: 0.1
                value: appSettings.energyIntensity
                onMoved: v => appSettings.energyIntensity = v
            }
            C.LabeledSlider {
                width: parent.width
                label: "Energy speed"
                enabled: appSettings.energyEnabled && !appSettings.reduceMotion
                opacity: enabled ? 1 : 0.4
                to: 2
                value: appSettings.energySpeed
                valueText: appSettings.energySpeed < 0.05 ? "Still" : Math.round(appSettings.energySpeed * 100) + "%"
                onMoved: v => appSettings.energySpeed = v < 0.05 ? 0 : v
            }
            Rectangle { width: parent.width; height: 1; color: C.Theme.border }
            Pair {
                C.Toggle {
                    width: parent.width
                    text: "Reduce motion"
                    checked: appSettings.reduceMotion
                    onToggled: appSettings.reduceMotion = checked
                }
                Help { text: "Stops the moving background, flying books and page animations." }
            }
        }
    }
    Component {
        id: shelf
        Group {
            C.OptionTiles {
                width: parent.width
                label: "When RiftPanel starts, open"
                options: [{ text: "Home", value: "home", glyph: "home" }, { text: "All comics", value: "library", glyph: "shelf" }]
                value: appSettings.startScreen
                onPicked: v => appSettings.startScreen = v
            }
            C.OptionTiles {
                width: parent.width
                label: "Cover size in All comics"
                options: [{ text: "Small", value: "small", glyph: "small" }, { text: "Medium", value: "medium", glyph: "medium" }, { text: "Large", value: "large", glyph: "large" }]
                value: appSettings.coverSize
                onPicked: v => appSettings.coverSize = v
            }
            Rectangle { width: parent.width; height: 1; color: C.Theme.border }
            Pair {
                objectName: "watchFolders"
                C.Label { text: "Watch folders" }
                Help { text: "New comics you put in these folders, or in folders inside them, join your library on their own. RiftPanel only reads them. A comic you remove from your library isn't added again." }
                Repeater {
                    model: watch.folders
                    Rectangle {
                        id: watched
                        required property string modelData
                        width: parent.width; height: 48
                        radius: 8
                        color: "#CC171D44"
                        border { width: 1; color: C.Theme.border }
                        Image { x: 12; anchors.verticalCenter: parent.verticalCenter; source: iconPath + "folder.svg"; sourceSize: Qt.size(18, 18); opacity: 0.8 }
                        C.Label {
                            anchors { left: parent.left; leftMargin: 40; right: stop.left; rightMargin: 8; verticalCenter: parent.verticalCenter }
                            text: watched.modelData; elide: Text.ElideMiddle; font.pixelSize: 14
                        }
                        C.IconButton {
                            id: stop
                            anchors { right: parent.right; rightMargin: 6; verticalCenter: parent.verticalCenter }
                            iconName: "close"; hint: "Stop watching this folder"
                            onClicked: watch.removeFolder(watched.modelData)
                        }
                    }
                }
                Flow {
                    width: parent.width
                    spacing: 8
                    FolderDialog { id: watchFolder; title: "Choose a folder to watch for new comics"; onAccepted: watch.addFolder(selectedFolder) }
                    C.AppButton { objectName: "addWatchFolder"; implicitHeight: 38; iconName: "plus"; text: "Add folder"; onClicked: watchFolder.open() }
                    C.AppButton { visible: watch.folders.length > 0; enabled: !watch.checking; implicitHeight: 38; text: watch.checking ? "Checking…" : "Check now"; onClicked: watch.checkNow() }
                }
                Help { visible: watch.note !== ""; text: watch.note }
            }
        }
    }
    Component {
        id: internet
        Group {
            Pair {
                C.Toggle {
                    objectName: "internetSwitch"
                    width: Math.min(parent.width, 460)
                    text: "Allow RiftPanel to use the internet"
                    checked: appSettings.internetEnabled
                    onToggled: appSettings.internetEnabled = checked
                }
                Help { text: "For finding and downloading free comics in Discover. Turning it off stops everything at once." }
            }
            Pair {
                C.Toggle {
                    objectName: "syncSwitch"
                    width: Math.min(parent.width, 460)
                    text: "Share reading progress with your Komga and Kavita servers"
                    enabled: appSettings.internetEnabled
                    opacity: enabled ? 1 : 0.5
                    checked: appSettings.syncProgress
                    onToggled: appSettings.syncProgress = checked
                }
                Help { text: "For comics you downloaded from your own server: the page you're on goes back to that server, and when you've read further there (in its own reader or another app), RiftPanel carries on from that page." }
                Help { visible: sync.note !== ""; text: sync.note }
            }
            Rectangle { width: parent.width; height: 1; color: C.Theme.border }
            Column {
                width: parent.width
                spacing: 12
                C.Label { text: "Places RiftPanel may contact" }
                Help { text: "Only these, only over secure connections, and only when you search, download or test." }
                Repeater {
                    model: connection.services
                    Rectangle {
                        id: place
                        required property var modelData
                        width: Math.min(parent.width, 560)
                        height: facts.height + 28
                        radius: 10
                        color: "#CC171D44"
                        border { width: 1; color: C.Theme.border }
                        Column {
                            id: facts
                            x: 16; y: 14
                            width: parent.width - 32
                            spacing: 3
                            C.Label { text: place.modelData.name; font.weight: Font.DemiBold }
                            Help { text: place.modelData.purpose + ", from " + place.modelData.host }
                            C.Label {
                                visible: text !== ""
                                width: parent.width
                                wrapMode: Text.Wrap
                                font.pixelSize: 13
                                color: place.modelData.works ? "#86EFAC" : place.modelData.checking ? C.Theme.textSoft : C.Theme.warning
                                text: place.modelData.checking ? "Checking…" : place.modelData.result
                            }
                        }
                    }
                }
                C.AppButton {
                    objectName: "testConnection"
                    implicitHeight: 38
                    enabled: appSettings.internetEnabled && !connection.checking
                    opacity: enabled ? 1 : 0.4
                    text: connection.checking ? "Checking…" : "Test the connection"
                    onClicked: connection.check()
                }
            }
            Rectangle { width: parent.width; height: 1; color: C.Theme.border }
            Column {
                width: parent.width
                spacing: 10
                C.Label { text: "Metron (optional)" }
                Help { text: "Metron is a free comic database. With your own token, RiftPanel can fill in a comic's series, issue, description and credits. You choose what to keep. Make a token on your Metron profile page, under API Tokens." }
                C.Label {
                    width: parent.width
                    wrapMode: Text.Wrap
                    font.pixelSize: 14
                    color: metron.hasToken ? "#86EFAC" : C.Theme.textSoft
                    text: metron.hasToken ? "A token is saved, locked to your Windows account." : "No token saved."
                }
                Row {
                    visible: !metron.hasToken
                    spacing: 10
                    Rectangle {
                        width: Math.min(320, page.width - 120); height: 40
                        radius: C.Theme.radius
                        color: C.Theme.surface
                        border.width: tokenBox.activeFocus ? 2 : 1
                        border.color: tokenBox.activeFocus ? C.Theme.accent2 : C.Theme.border
                        TextField {
                            id: tokenBox
                            objectName: "metronToken"
                            anchors { fill: parent; leftMargin: 10; rightMargin: 10 }
                            background: null
                            color: C.Theme.text
                            echoMode: TextInput.Password
                            placeholderText: "Paste your Metron token"
                            placeholderTextColor: C.Theme.textSoft
                            font.pixelSize: 14
                            Accessible.name: "Metron token"
                            onAccepted: { metron.saveToken(text); text = "" }
                        }
                    }
                    C.AppButton { implicitHeight: 40; text: "Save"; enabled: tokenBox.text.trim() !== ""; onClicked: { metron.saveToken(tokenBox.text); tokenBox.text = "" } }
                }
                Row {
                    visible: metron.hasToken
                    spacing: 10
                    C.AppButton { implicitHeight: 38; text: "Test the token"; enabled: appSettings.internetEnabled; opacity: enabled ? 1 : 0.4; onClicked: metron.testToken() }
                    C.AppButton { implicitHeight: 38; text: "Remove the token"; onClicked: metron.removeToken() }
                }
                C.Label {
                    visible: text !== ""
                    width: parent.width
                    wrapMode: Text.Wrap
                    font.pixelSize: 13
                    color: metron.tokenNote.startsWith("Metron accepted") || metron.tokenNote.startsWith("Saved") ? "#86EFAC" : C.Theme.warning
                    text: metron.tokenNote
                }
                Help { text: metron.attribution + "." }
            }
            Rectangle { width: parent.width; height: 1; color: C.Theme.border }
            Pair {
                C.Label { text: "Your privacy" }
                Help { text: "RiftPanel never sends your library, what you read, or your name to anyone else. Only your own Komga or Kavita server hears which of its books you're reading and the page you're on, when sharing progress is on. When you look a comic up on Metron, it sends only what you search for, with your token. As with any website, a service sees your internet address and what you search for. RiftPanel keeps no cookies." }
            }
        }
    }
    Component {
        id: storage
        Group {
            Pair {
                C.LabeledSlider {
                    width: parent.width
                    label: "Memory for pages"
                    from: 128; to: 1024
                    value: appSettings.cacheMb
                    valueText: appSettings.cacheMb + " MB"
                    onMoved: v => appSettings.cacheMb = Math.round(v / 32) * 32
                }
                Help { text: "More memory keeps more pages ready, so large comics turn faster. It is freed when you close the comic." }
            }
            Rectangle { width: parent.width; height: 1; color: C.Theme.border }
            Pair {
                C.Label { text: "Downloaded comics" }
                Help { text: "Comics from Discover are saved here as CBZ files, then added to your library." }
                C.Label { width: parent.width; wrapMode: Text.WrapAnywhere; font.pixelSize: 14; text: downloads.folder }
                Flow {
                    width: parent.width
                    spacing: 8
                    FolderDialog { id: saveFolder; title: "Where should downloaded comics go?"; onAccepted: downloads.chooseFolder(selectedFolder) }
                    C.AppButton { implicitHeight: 38; iconName: "folder"; text: "Change folder"; onClicked: saveFolder.open() }
                    C.AppButton { implicitHeight: 38; text: "Open folder"; onClicked: downloads.openFolder() }
                    C.AppButton { visible: downloads.customFolder; implicitHeight: 38; text: "Use the usual folder"; onClicked: downloads.useDefaultFolder() }
                }
            }
            Rectangle { width: parent.width; height: 1; color: C.Theme.border }
            Pair {
                C.Label { text: "Saved previews: " + maintenance.previewSize }
                Help { text: "Small pictures of covers and pages. They are made again when needed." }
                C.AppButton { implicitHeight: 38; text: "Clear previews"; enabled: !maintenance.busy; onClicked: maintenance.clearPreviews() }
            }
            Rectangle { width: parent.width; height: 1; color: C.Theme.border }
            Pair {
                C.Label { text: "Comic files" }
                Help { text: "Finds comics whose files were moved or deleted." }
                C.AppButton {
                    implicitHeight: 38
                    text: maintenance.busy ? "Checking…" : "Check for missing files"
                    enabled: !maintenance.busy
                    onClicked: maintenance.checkFiles()
                }
                C.Label { visible: text !== ""; width: parent.width; text: maintenance.result; wrapMode: Text.WordWrap; font.pixelSize: 14 }
                Repeater {
                    model: maintenance.missing
                    C.SideItem {
                        required property var modelData
                        width: parent.width
                        text: modelData.title
                        onClicked: { screen.close(); screen.comicRequested(modelData.id) }
                    }
                }
            }
        }
    }
    Component {
        id: keys
        Column {
            width: parent ? parent.width : 0
            spacing: 12
            Repeater {
                model: [
                    { keys: ["←", "→"], text: "Turn the page" }, { keys: ["Home", "End"], text: "First or last page" },
                    { keys: ["+", "−"], text: "Zoom in or out (or the mouse wheel; Shift and the wheel moves around)" }, { keys: ["0"], text: "Reset zoom" },
                    { keys: ["↑", "↓"], text: "Move up or down when zoomed" }, { keys: ["B"], text: "Add or remove a bookmark" },
                    { keys: ["F"], text: "Full screen" }, { keys: ["H"], text: "Hide or show the controls" },
                    { keys: ["Esc"], text: "Leave full screen, or close the comic (the mouse's back button does too)" },
                    { keys: ["Space"], text: "In a webtoon: scroll down a screen (Shift and Space goes back up)" },
                    { keys: ["PgUp", "PgDn"], text: "In a webtoon: scroll up or down a screen" },
                    { keys: ["Ctrl"], text: "In a webtoon: hold it and turn the mouse wheel to zoom" }
                ]
                Row {
                    id: line
                    required property var modelData
                    spacing: 16
                    Row {
                        width: 136
                        spacing: 6
                        Repeater {
                            model: line.modelData.keys
                            Rectangle {
                                required property string modelData
                                width: Math.max(38, cap.implicitWidth + 22); height: 36
                                radius: 7
                                color: "#CC171D44"
                                border { width: 1; color: C.Theme.border }
                                Rectangle { x: 4; width: parent.width - 8; height: 2; anchors.bottom: parent.bottom; anchors.bottomMargin: 3; radius: 1; color: C.Theme.accent; opacity: 0.6 }
                                C.Label { id: cap; anchors.centerIn: parent; text: parent.modelData; font.pixelSize: 14; font.weight: Font.DemiBold }
                            }
                        }
                    }
                    C.Label { width: page.width - 152; anchors.verticalCenter: parent.verticalCenter; text: line.modelData.text; wrapMode: Text.Wrap }
                }
            }
        }
    }
    Component {
        id: about
        Group {
            Row {
                spacing: 18
                Image { source: iconPath + "riftpanel.svg"; sourceSize: Qt.size(84, 84) }
                Column {
                    anchors.verticalCenter: parent.verticalCenter
                    spacing: 4
                    C.Label { text: "RiftPanel"; font.family: C.Theme.display; font.pixelSize: 30 }
                    C.Label { text: "Version " + Qt.application.version; color: C.Theme.textSoft }
                }
            }
            Help { text: "A comic reader that feels like holding a real book. Your comics stay on this PC, and RiftPanel never changes your comic files." }
            Rectangle {
                width: Math.min(parent.width, 460)
                height: maker.height + 36
                radius: 12
                color: "#CC171D44"
                border { width: 1; color: C.Theme.border }
                Rectangle { x: 18; y: 18; width: 3; height: maker.height; radius: 2; color: C.Theme.spark }
                Column {
                    id: maker
                    x: 36; y: 18
                    width: parent.width - 54
                    spacing: 4
                    C.Label { text: "Created by"; color: C.Theme.textSoft; font.pixelSize: 13 }
                    C.Label { objectName: "maker"; width: parent.width; text: "Thilina Wickramanayake"; font.family: C.Theme.display; font.pixelSize: 24; wrapMode: Text.Wrap }
                    C.Label { text: "ThiliX on GitHub"; color: C.Theme.accent2; font.pixelSize: 14 }
                }
            }
            Pair {
                C.Label { text: "Comics and comic details" }
                Help { text: "Pepper&Carrot comics in Discover are by David Revoy, licensed under Creative Commons Attribution 4.0. Comic details looked up on Metron come from Metron, licensed under CC BY-SA 4.0." }
            }
            Pair {
                C.Label { text: "Sounds" }
                Help { text: "Page turns by Kodack, opening by SoundsForHim, closing by Zyanya (Freesound, Pixabay Content License). Edited for RiftPanel." }
            }
            Pair {
                C.Label { text: "Built with" }
                Help { text: "Python, Qt and PySide6, and Pillow." }
            }
            Help { text: "Copyright © 2026 Thilina Wickramanayake (ThiliX). Free software under the GPL-3.0 license, with no warranty." }
            C.AppButton { implicitHeight: 38; text: "Open the project page"; onClicked: Qt.openUrlExternally("https://github.com/ThiliX/RiftPanel") }
        }
    }

    // -- the live preview --------------------------------------------------------------
    function demo() {
        const book = bookLoader.item
        if (!book || book.turning) return
        book.turn(preview.spreadIndex >= preview.spreadCount - 1 ? -1 : 1)
    }
    Item {
        id: stage
        readonly property bool narrowOn: !screen.wide && screen.hasPreview && screen.section !== "look" && screen.height >= 440
        visible: screen.hasPreview && (screen.wide || narrowOn)
        x: screen.wide ? controls.x + controls.width : rail.width
        width: screen.width - x
        height: screen.wide ? screen.height : Math.round(Math.min(260, screen.height * 0.42))

        Loader {
            id: bookLoader
            anchors { fill: parent; bottomMargin: screen.wide ? 60 : 0 }
            active: screen.visible && preview.isOpen && screen.bookShown && stage.visible
            sourceComponent: BookView {
                objectName: "previewBook"
                source: preview
                marks: false
                edge: screen.wide ? 44 : 18
            }
        }
        C.AppButton {
            objectName: "previewTurn"
            visible: screen.bookShown && screen.wide
            anchors.horizontalCenter: parent.horizontalCenter
            y: Math.min(stage.height - height - 16, bookLoader.height / 2 + (bookLoader.item ? bookLoader.item.pageHeight / 2 : 0) + 34)
            primary: true
            text: "Turn a page"
            onClicked: screen.demo()
        }

        // Sound: try each one.
        Column {
            visible: screen.section === "sound"
            anchors.centerIn: parent
            width: Math.min(parent.width - 48, 360)
            spacing: screen.wide ? 12 : 8
            Row {
                id: bars
                anchors.horizontalCenter: parent.horizontalCenter
                height: screen.wide ? 120 : 34
                spacing: 6
                property real pulse: 0
                NumberAnimation on pulse { id: wave; running: false; from: 1; to: 0; duration: 900; easing.type: Easing.OutQuad }
                Repeater {
                    model: 24
                    Rectangle {
                        required property int index
                        readonly property real level: 0.25 + 0.75 * Math.abs(Math.sin(index * 1.7 + bars.pulse * 9))
                        anchors.verticalCenter: parent.verticalCenter
                        width: 6; radius: 3
                        height: Math.max(6, bars.height * level * bars.pulse * (0.3 + 0.7 * appSettings.soundVolume))
                        color: index % 3 === 0 ? C.Theme.accent2 : index % 3 === 1 ? C.Theme.accent : C.Theme.magenta
                    }
                }
            }
            Grid {
                width: parent.width
                columns: 2
                spacing: screen.wide ? 12 : 8
                Repeater {
                    model: [
                        { name: "page_turn", text: "Page turn", on: appSettings.soundPageTurn }, { name: "book_open", text: "Open", on: appSettings.soundBookOpen },
                        { name: "book_close", text: "Close", on: appSettings.soundBookClose }, { name: "bookmark", text: "Bookmark", on: appSettings.soundBookmark }
                    ]
                    C.AppButton {
                        required property var modelData
                        width: (parent.width - parent.spacing) / 2
                        enabled: appSettings.soundEnabled && modelData.on
                        opacity: enabled ? 1 : 0.4
                        iconName: enabled ? "sound" : "mute"
                        text: modelData.text
                        Accessible.name: "Play " + modelData.text
                        onClicked: { sounds.play(modelData.name); if (!C.Theme.still) wave.restart() }
                    }
                }
            }
            C.Label { anchors.horizontalCenter: parent.horizontalCenter; text: "Click to listen"; color: C.Theme.textSoft; font.pixelSize: 13 }
        }

        // Library: covers at the chosen size.
        Item {
            visible: screen.section === "library"
            anchors { fill: parent; margins: screen.wide ? 44 : 16 }
            clip: true
            Flow {
                id: covers
                anchors.centerIn: parent
                readonly property real one: ({ small: 136, medium: 176, large: 240 })[appSettings.coverSize] * Math.min(1, stage.width / 620) * (screen.wide ? 1 : 0.7)
                readonly property int across: Math.max(1, Math.floor((parent.width + 16) / (one + 16)))
                readonly property int down: Math.max(1, Math.floor((parent.height + 16) / (one * 1.5 + 16)))
                width: across * (one + 16) - 16
                spacing: 16
                Repeater {
                    model: Math.min(24, covers.across * covers.down)
                    Rectangle {
                        required property int index
                        readonly property var book: library.home[index] ?? null
                        width: covers.one; height: width * 1.5
                        radius: 5
                        color: ["#1f6f9e", "#5b49e0", "#b02f80", "#b88a22", "#0f6e56", "#7a3a86"][index % 6]
                        Behavior on width { NumberAnimation { duration: C.Theme.gentle; easing.type: Easing.OutCubic } }
                        Image {
                            anchors.fill: parent
                            asynchronous: true
                            mipmap: true
                            clip: true
                            fillMode: Image.PreserveAspectCrop
                            verticalAlignment: Image.AlignTop
                            source: screen.visible && screen.section === "library" && parent.book ? parent.book.cover : ""
                        }
                        Rectangle { anchors.fill: parent; radius: 5; color: "transparent"; border { width: 1; color: "#33FFFFFF" } }
                    }
                }
            }
        }
    }
}
