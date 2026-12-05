import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Effects
import "../components" as C

// Where the app opens: the rift gateway. The book you are reading glows inside a portal,
// every part of RiftPanel is one labelled tile away, and your other books wait below.
FocusScope {
    id: screen
    signal settingsRequested()
    signal archiveRequested()
    signal folderRequested()
    signal libraryRequested()
    signal readingRequested()
    signal discoverRequested()
    signal serversRequested()
    signal downloadsRequested()
    signal seriesRequested(int id)
    property int awayId: 0          // this book is still flying back
    property string via: "row"      // where the book left from, and so where it comes back to

    readonly property var books: library.home
    property int current: 0
    property bool fading: false     // the whole screen is fading in
    property int shownId: 0         // keeps its place when the order changes
    readonly property var book: books[current] ?? null
    readonly property bool small: height < 640 || width < 900
    readonly property real margin: small ? 28 : Math.max(40, width * 0.045)
    readonly property real topHeight: small ? 60 : 78
    readonly property real tileHeight: Math.round(Math.max(84, Math.min(170, height * 0.16)))
    readonly property real rowHeight: tileHeight + (small ? 58 : 74)
    readonly property real dockHeight: small ? 64 : 88
    readonly property real heroTop: topHeight
    readonly property real heroHeight: height - topHeight - rowHeight - dockHeight - (small ? 14 : 26)
    readonly property bool showPortal: width >= 900 && heroHeight >= 250
    readonly property bool moving: !C.Theme.still && visible && Window.active
    // The orb's centre in the window, so the background's tendrils can run into it.
    readonly property point orbCenter: Qt.point(portal.x + portal.width / 2, portal.y + portal.height / 2)

    function go(index) {
        if (index < 0 || index >= books.length) return
        shownId = books[index].id
        current = index
    }
    function open(from) {
        if (!book) return
        via = from ?? (showPortal ? "portal" : "row")
        library.select(book.id)
    }
    function cardFor(id) {
        const i = books.findIndex(b => b.id === id)
        if (i < 0) return null
        go(i)
        if (via === "portal" && showPortal && book !== null) {   // (the screen is already hidden by now)
            // The card is tilted: give its upright size around its centre, and the tilt.
            const middle = card.mapToItem(null, card.width / 2, card.height / 2)
            const w = card.width * card.scale, h = card.height * card.scale
            return { source: books[i].cover, angle: card.rotation, rect: Qt.rect(middle.x - w / 2, middle.y - h / 2, w, h) }
        }
        row.positionViewAtIndex(i, ListView.Contain)
        const tile = row.itemAtIndex(i)
        if (!tile) return null
        const at = tile.mapToItem(null, 0, 0)
        return { source: books[i].cover, rect: Qt.rect(at.x, at.y, tile.width, tile.height) }
    }
    function greeting() {
        const hour = new Date().getHours()
        return hour < 5 ? "Reading late" : hour < 12 ? "Good morning" : hour < 18 ? "Good afternoon" : "Good evening"
    }
    onBooksChanged: {
        const same = books.findIndex(b => b.id === shownId)
        current = same >= 0 ? same : 0
        shownId = books[current] ? books[current].id : 0
        hero.show()
    }
    onCurrentChanged: { hero.show(); if (!C.Theme.still) swap.restart() }
    onVisibleChanged: if (visible) forceActiveFocus()

    focus: true
    Keys.onLeftPressed: go(current - 1)
    Keys.onRightPressed: go(current + 1)
    Keys.onReturnPressed: open()
    Keys.onEnterPressed: open()

    // A soft dark pool on the left keeps the words clear of the energy behind them.
    Rectangle {
        width: parent.width * 0.62; height: parent.height
        gradient: Gradient {
            orientation: Gradient.Horizontal
            GradientStop { position: 0; color: "#C8060716" }
            GradientStop { position: 0.7; color: "#66060716" }
            GradientStop { position: 1; color: "#00060716" }
        }
    }

    // -- the rift portal -------------------------------------------------------------
    Item {
        id: portal
        objectName: "startPortal"
        visible: screen.showPortal
        readonly property real size: Math.min(screen.heroHeight * 0.98, screen.width * 0.36, 620)
        width: size; height: size
        x: Math.round(screen.width * 0.7 - size / 2)
        y: Math.round(screen.heroTop + (screen.heroHeight - size) / 2)
        layer.enabled: screen.fading   // fades in as one picture

        // The orb: the book's art inside a sphere of light, with flares of energy all around.
        // Drawn by a shader (energy_orb.frag); a plain round window if it can't run.
        property real clock: 0
        NumberAnimation on clock {
            from: 0; to: 1000; duration: 1000 * 1000
            loops: Animation.Infinite
            running: screen.moving && portal.visible
        }
        Item {
            id: lens
            anchors.centerIn: parent
            width: parent.width * 0.8; height: width
            Item {
                id: hero
                objectName: "startHero"
                anchors.fill: parent
                // Two pictures take turns, so one fades into the next.
                property bool second: false
                readonly property int shown: (second ? two : one).bookId
                function show() {
                    const b = screen.books[screen.current]
                    const front = second ? two : one
                    if (!b || front.bookId === b.id && front.cover === b.cover) return
                    second = !second
                    const next = second ? two : one
                    next.bookId = b.id
                    next.cover = b.cover
                    next.wide = b.wide
                    next.begin()
                }
                Rectangle { anchors.fill: parent; color: C.Theme.panel }
                component Art: Image {
                    width: parent.width
                    height: Math.max(parent.height, width * (implicitWidth > 0 ? implicitHeight / implicitWidth : 1.5))
                    y: -(height - parent.height) * parent.pan
                    asynchronous: true
                    mipmap: true
                    fillMode: Image.PreserveAspectCrop
                }
                component Scene: Item {
                    id: scene
                    property int bookId: 0
                    property string cover: ""
                    property string wide: ""
                    property real pan: 0.12
                    function begin() { drift.restart() }
                    anchors.fill: parent
                    visible: opacity > 0
                    Behavior on opacity { NumberAnimation { duration: C.Theme.still ? 0 : 800; easing.type: Easing.InOutQuad } }
                    // Kept loaded while Home is hidden, so coming back never shows an empty orb.
                    Art { source: scene.cover; visible: sharp.status !== Image.Ready }
                    Art { id: sharp; source: scene.wide }
                    // Slowly travels over the cover and back.
                    SequentialAnimation {
                        id: drift
                        loops: Animation.Infinite
                        paused: running && !screen.moving
                        NumberAnimation { target: scene; property: "pan"; from: 0.08; to: 0.55; duration: 26000; easing.type: Easing.InOutSine }
                        NumberAnimation { target: scene; property: "pan"; to: 0.08; duration: 26000; easing.type: Easing.InOutSine }
                    }
                }
                Scene { id: one; opacity: hero.second ? 0 : 1 }
                Scene { id: two; opacity: hero.second ? 1 : 0 }
            }
            ShaderEffectSource {
                id: art
                sourceItem: hero
                hideSource: true
                live: true
                smooth: true
                textureSize: Qt.size(Math.round(hero.width * 1.5), Math.round(hero.height * 1.5))
            }
            TapHandler { onTapped: screen.open("portal") }
            HoverHandler { cursorShape: Qt.PointingHandCursor }
        }
        ShaderEffect {
            id: orb
            objectName: "startOrb"
            anchors.centerIn: parent
            width: lens.width / radius; height: width   // room around the orb for the flares
            readonly property real radius: 0.5
            readonly property var source: art
            readonly property real time: portal.clock
            readonly property real hasArt: screen.book !== null ? 1 : 0
            fragmentShader: Qt.resolvedUrl("../../shaders/energy_orb.frag.qsb")
            visible: status !== ShaderEffect.Error
        }
        // Without a graphics card that runs shaders: the art in a plain round window.
        Item {
            anchors.fill: lens
            visible: orb.status === ShaderEffect.Error
            Rectangle { id: round; anchors.fill: parent; radius: width / 2; visible: false; layer.enabled: true }
            MultiEffect { anchors.fill: parent; source: art; maskEnabled: true; maskSource: round; maskThresholdMin: 0.5; maskSpreadAtMin: 0.6 }
            Rectangle { anchors.fill: parent; radius: width / 2; color: "transparent"; border { width: 2; color: "#997FDCFF" } }
        }

        // Sparks orbiting the rift.
        Item {
            anchors.fill: parent
            RotationAnimator on rotation { from: 0; to: 360; duration: 70000; loops: Animation.Infinite; running: screen.moving && portal.visible }
            Repeater {
                model: 7
                Rectangle {
                    required property int index
                    readonly property real angle: index * 51.4 * Math.PI / 180
                    readonly property real reach: portal.width * (0.5 + (index % 3) * 0.035)
                    width: 3 + index % 3 * 2; height: width; radius: width / 2
                    x: portal.width / 2 + Math.cos(angle) * reach - width / 2
                    y: portal.height / 2 + Math.sin(angle) * reach - height / 2
                    color: index % 2 ? C.Theme.accent2 : "#BFEFFF"
                    opacity: 0.55 + (index % 3) * 0.15
                }
            }
        }

        // The book itself, stepping out of the rift.
        Item {
            id: card
            readonly property real w: Math.round(portal.width * 0.3)
            width: w; height: Math.round(w * 1.5)
            x: Math.round(-w * 0.12); y: Math.round(portal.height - height * 1.05)
            rotation: -7
            visible: screen.book !== null
            opacity: screen.via === "portal" && screen.awayId !== 0 && screen.awayId === screen.book?.id ? 0 : 1
            Rectangle { x: 10; y: 14; width: parent.width; height: parent.height; radius: 6; color: "#99000000" }
            Repeater {
                model: 3
                Rectangle {
                    required property int index
                    anchors { fill: parent; margins: -3 - index * 3 }
                    radius: 8 + index * 3
                    color: "transparent"
                    border { width: 2; color: index === 0 ? C.Theme.accent2 : C.Theme.accent }
                    opacity: 0.5 - index * 0.15
                }
            }
            Rectangle { anchors.fill: parent; radius: 6; color: C.Theme.panel }
            Image {
                anchors.fill: parent
                asynchronous: true
                mipmap: true
                fillMode: Image.PreserveAspectCrop
                verticalAlignment: Image.AlignTop
                source: screen.book ? screen.book.cover : ""
            }
            Rectangle { anchors.fill: parent; radius: 6; color: "transparent"; border { width: 1; color: "#66FFFFFF" } }
            scale: lift.hovered && !C.Theme.still ? 1.04 : 1
            Behavior on scale { NumberAnimation { duration: C.Theme.quick } }
            HoverHandler { id: lift; cursorShape: Qt.PointingHandCursor }
            TapHandler { onTapped: screen.open("portal") }
        }
    }

    // -- the words ------------------------------------------------------------------
    Column {
        id: words
        x: screen.margin
        width: screen.showPortal ? Math.min(620, portal.x - screen.margin - 90) : Math.min(620, screen.width - screen.margin * 2)
        y: Math.round(screen.heroTop + (screen.heroHeight - height) / 2)
        spacing: screen.small ? 10 : 18
        C.Label {
            text: "STORIES BEYOND REALITY"
            color: C.Theme.accent2
            font.family: C.Theme.display
            font.pixelSize: screen.small ? 12 : 14
            font.letterSpacing: 3
        }
        Column {
            id: facts
            width: parent.width
            spacing: screen.small ? 5 : 10
            NumberAnimation { id: swap; target: facts; property: "opacity"; from: 0; to: 1; duration: 500; easing.type: Easing.OutQuad }
            C.Label {
                text: screen.book ? screen.book.note : ""
                color: C.Theme.spark
                font.pixelSize: screen.small ? 14 : 16
                font.weight: Font.DemiBold
            }
            C.Label {
                objectName: "startTitle"
                width: parent.width
                text: screen.book ? screen.book.title : ""
                font.family: C.Theme.display
                font.pixelSize: screen.small ? 26 : Math.max(34, Math.min(58, screen.width * 0.036))
                lineHeight: 1.04
                wrapMode: Text.Wrap
                maximumLineCount: screen.small ? 2 : 3
                elide: Text.ElideRight
            }
            C.Label {
                text: screen.book ? screen.book.place + ((screen.book.books ?? 0) > 1 ? "  ·  " + screen.book.books + " books in this series" : "") : ""
                color: C.Theme.text; opacity: 0.8
                font.pixelSize: screen.small ? 14 : 16
            }
            C.ProgressBar { visible: (screen.book?.fraction ?? 0) > 0; width: Math.min(parent.width, 340); value: screen.book?.fraction ?? 0 }
        }
        Flow {
            width: parent.width
            spacing: 10
            C.AppButton {
                objectName: "startRead"
                primary: true
                enabled: !library.busy && screen.book !== null
                text: library.busy ? "Opening…" : screen.book ? screen.book.action : ""
                onClicked: { screen.via = screen.showPortal ? "portal" : "row"; library.read(screen.book.id) }
            }
            C.AppButton { text: "Details"; onClicked: screen.open() }   // from the portal, when it shows
            C.AppButton {
                visible: (screen.book?.books ?? 0) > 1 && screen.width >= 820
                iconName: "list"
                text: "All " + (screen.book?.books ?? 0) + " books"
                onClicked: screen.seriesRequested(screen.book.id)
            }
        }
        // -- reading stats: kept on this computer, from the pages turned in the reader ----------
        Row {
            objectName: "startStats"
            readonly property var s: library.stats
            visible: s.anything === true
            spacing: screen.small ? 16 : 26
            topPadding: screen.small ? 2 : 8
            Row {   // the last seven days, today brightest
                id: week
                spacing: 4
                anchors.bottom: parent.bottom
                readonly property int most: parent.s.week.reduce((a, b) => Math.max(a, b), 1)
                Repeater {
                    model: 7
                    Column {
                        spacing: 4
                        Item {
                            width: 8; height: screen.small ? 26 : 34
                            Rectangle {
                                readonly property int pages: week.parent.s.week[index]
                                anchors.bottom: parent.bottom
                                width: parent.width; radius: 2
                                height: pages > 0 ? Math.max(4, parent.height * pages / week.most) : 2
                                color: index === 6 ? C.Theme.spark : C.Theme.accent
                                opacity: pages > 0 ? (index === 6 ? 1 : 0.75) : 0.25
                                Behavior on height { NumberAnimation { duration: C.Theme.gentle; easing.type: Easing.OutCubic } }
                            }
                        }
                        C.Label {
                            width: 8; horizontalAlignment: Text.AlignHCenter
                            text: week.parent.s.days[index]
                            color: C.Theme.textSoft; font.pixelSize: 10
                        }
                    }
                }
            }
            Stat {
                objectName: "statStreak"
                value: parent.s.streak > 0 ? parent.s.streak : parent.s.bestStreak
                label: parent.s.streak > 0 ? (parent.s.streak === 1 ? "day of reading" : "days in a row") : "best streak"
                tint: C.Theme.spark
            }
            Stat {
                objectName: "statPages"
                value: parent.s.pagesWeek
                label: parent.s.pagesWeek === 1 ? "page this week" : "pages this week"
                tint: C.Theme.accent
            }
            Stat {
                objectName: "statFinished"
                value: parent.s.finished
                label: parent.s.finishedThisYear > 0 && parent.s.finishedThisYear < parent.s.finished
                       ? "finished, " + parent.s.finishedThisYear + " this year"
                       : parent.s.finished === 1 ? "comic finished" : "comics finished"
                tint: C.Theme.accent2
            }
        }
    }
    component Stat: Column {
        property int value: 0
        property string label: ""
        property color tint: C.Theme.accent
        spacing: 0
        anchors.bottom: parent ? parent.bottom : undefined
        C.Label {
            text: parent.value
            color: parent.tint
            font.family: C.Theme.display
            font.pixelSize: screen.small ? 20 : 26
        }
        C.Label { text: parent.label; color: C.Theme.textSoft; font.pixelSize: screen.small ? 11 : 12 }
    }

    // -- one labelled tile for each part of RiftPanel ------------------------------------
    component Badge: Rectangle {
        property real size: 40
        property color tint: C.Theme.accent
        property string icon: ""
        width: size; height: size; radius: size / 2
        color: Qt.rgba(tint.r, tint.g, tint.b, 0.2)
        border { width: 1; color: Qt.rgba(tint.r, tint.g, tint.b, 0.55) }
        Image { anchors.centerIn: parent; source: iconPath + parent.icon + ".svg"; sourceSize: Qt.size(parent.size * 0.5, parent.size * 0.5) }
    }
    component Tile: Item {
        id: tile
        property string icon: ""
        property string label: ""
        property string detail: ""
        property color tint: C.Theme.accent
        signal clicked()
        Accessible.role: Accessible.Button
        Accessible.name: label + ", " + detail
        Accessible.onPressAction: clicked()
        activeFocusOnTab: true
        Keys.onReturnPressed: clicked()
        Keys.onEnterPressed: clicked()
        Keys.onSpacePressed: clicked()
        Rectangle {
            id: face
            width: parent.width; height: parent.height
            y: press.hovered && !C.Theme.still ? -3 : 0
            Behavior on y { NumberAnimation { duration: C.Theme.quick } }
            radius: 14
            color: press.hovered ? "#E61C2356" : C.Theme.glass
            border { width: tile.activeFocus ? 2 : 1; color: press.hovered || tile.activeFocus ? C.Theme.accent2 : C.Theme.border }
            Behavior on color { ColorAnimation { duration: C.Theme.quick } }
            Rectangle {   // a thin line of the tile's colour along the top
                anchors { top: parent.top; horizontalCenter: parent.horizontalCenter; topMargin: 1 }
                width: parent.width * 0.5; height: 2; radius: 1
                color: tile.tint
                opacity: press.hovered ? 1 : 0.6
            }
            // Side by side when there is room, the icon above the words when there isn't.
            readonly property bool stacked: width < 170
            Row {
                visible: !face.stacked
                x: 14
                anchors.verticalCenter: parent.verticalCenter
                spacing: 12
                Badge { tint: tile.tint; icon: tile.icon; size: screen.small ? 34 : 40; anchors.verticalCenter: parent.verticalCenter }
                Column {
                    anchors.verticalCenter: parent.verticalCenter
                    width: face.width - (screen.small ? 68 : 74)
                    spacing: 2
                    C.Label { width: parent.width; text: tile.label; elide: Text.ElideRight; font.pixelSize: screen.small ? 13 : 15; font.weight: Font.DemiBold }
                    C.Label { width: parent.width; visible: face.height >= 70; text: tile.detail; elide: Text.ElideRight; color: C.Theme.textSoft; font.pixelSize: 12 }
                }
            }
            Column {
                visible: face.stacked
                anchors.centerIn: parent
                width: face.width - 12
                spacing: 3
                Badge { tint: tile.tint; icon: tile.icon; size: screen.small ? 26 : 32; anchors.horizontalCenter: parent.horizontalCenter }
                C.Label { width: parent.width; text: tile.label; elide: Text.ElideRight; horizontalAlignment: Text.AlignHCenter; font.pixelSize: 13; font.weight: Font.DemiBold }
                C.Label { width: parent.width; visible: face.height >= 80; text: tile.detail; elide: Text.ElideRight; horizontalAlignment: Text.AlignHCenter; color: C.Theme.textSoft; font.pixelSize: 11 }
            }
        }
        HoverHandler { id: press; cursorShape: Qt.PointingHandCursor }
        TapHandler { onTapped: tile.clicked() }
    }

    Row {
        id: dock
        objectName: "startDock"
        x: screen.margin
        y: screen.height - screen.rowHeight - screen.dockHeight - (screen.small ? 10 : 18)
        width: screen.width - screen.margin * 2
        height: screen.dockHeight
        spacing: screen.small ? 8 : 14
        readonly property real each: (width - spacing * 5) / 6
        Tile {
            objectName: "allComics"
            width: dock.each; height: dock.height
            icon: "books"; label: "All comics"; tint: C.Theme.accent
            detail: library.total + (library.total === 1 ? " comic" : " comics")
            onClicked: screen.libraryRequested()
        }
        Tile {
            objectName: "startReading"
            width: dock.each; height: dock.height
            icon: "reading"; label: "Reading"; tint: C.Theme.spark
            detail: library.reading > 0 ? library.reading + " in progress" : "Nothing started"
            onClicked: screen.readingRequested()
        }
        Tile {
            objectName: "startDiscover"
            width: dock.each; height: dock.height
            icon: "globe"; label: "Discover"; tint: "#34D399"
            detail: appSettings.internetEnabled ? "Free comics" : "Internet is off"
            onClicked: screen.discoverRequested()
        }
        Tile {
            objectName: "startServers"
            width: dock.each; height: dock.height
            icon: "server"; label: "Your servers"; tint: C.Theme.accent2
            detail: servers.servers.length === 0 ? "Add a server" : servers.servers.length === 1 ? servers.servers[0].name : servers.servers.length + " servers"
            onClicked: screen.serversRequested()
        }
        Tile {
            objectName: "startDownloads"
            width: dock.each; height: dock.height
            icon: "download"; label: "Downloads"; tint: C.Theme.magenta
            detail: downloads.active > 0 ? downloads.active + " running" : "None running"
            onClicked: screen.downloadsRequested()
        }
        Tile {
            id: addTile
            objectName: "startAdd"
            width: dock.each; height: dock.height
            icon: "plus"; label: "Add comic"; tint: "#A78BFA"
            detail: "File or folder"
            onClicked: addMenu.open()
            Menu {
                id: addMenu
                x: addTile.width - width
                y: -implicitHeight - 8
                topPadding: 6; bottomPadding: 6
                background: Rectangle { implicitWidth: 240; color: C.Theme.panel; radius: 10; border.color: C.Theme.border }
                component Choice: MenuItem {
                    id: choice
                    property string glyph: ""
                    implicitHeight: 42
                    contentItem: Row {
                        spacing: 12
                        leftPadding: 6
                        Image { anchors.verticalCenter: parent.verticalCenter; source: iconPath + choice.glyph + ".svg"; sourceSize: Qt.size(18, 18) }
                        C.Label { anchors.verticalCenter: parent.verticalCenter; text: choice.text; font.pixelSize: 14 }
                    }
                    background: Rectangle { radius: 6; color: choice.highlighted ? C.Theme.surfaceHover : "transparent" }
                }
                Choice { text: "CBZ, ZIP, CBR or RAR file"; glyph: "archive"; onTriggered: screen.archiveRequested() }
                Choice { text: "Folder of pictures"; glyph: "folder"; onTriggered: screen.folderRequested() }
            }
        }
    }

    // -- your books --------------------------------------------------------------------
    Item {
        y: screen.height - screen.rowHeight
        width: parent.width
        height: screen.rowHeight
        C.Label {
            id: rowTitle
            x: screen.margin
            text: "Your books"
            font.family: C.Theme.display
            font.pixelSize: screen.small ? 16 : 19
        }
        C.Label {
            anchors { right: parent.right; rightMargin: screen.margin; verticalCenter: rowTitle.verticalCenter }
            visible: !screen.small
            text: "← → to choose  ·  Enter for details"
            color: C.Theme.textSoft
            font.pixelSize: 12
        }
        ListView {
            id: row
            objectName: "startRow"
            anchors { left: parent.left; right: parent.right; top: rowTitle.bottom; topMargin: screen.small ? 8 : 12 }
            height: screen.tileHeight + 18
            orientation: ListView.Horizontal
            leftMargin: screen.margin
            rightMargin: screen.margin
            spacing: screen.small ? 12 : 16
            boundsBehavior: Flickable.StopAtBounds
            model: screen.books   // kept while hidden, so a book can fly from its place
            currentIndex: screen.current
            highlightFollowsCurrentItem: true
            highlightMoveDuration: C.Theme.gentle
            interactive: contentWidth + leftMargin + rightMargin > width
            WheelHandler {   // the wheel moves from book to book
                property real sum: 0
                acceptedDevices: PointerDevice.Mouse | PointerDevice.TouchPad
                onWheel: event => {
                    sum += event.angleDelta.y - event.angleDelta.x
                    if (Math.abs(sum) < 100) return
                    screen.go(screen.current + (sum < 0 ? 1 : -1))
                    sum = 0
                }
            }
            delegate: Item {
                id: book
                required property var modelData
                required property int index
                readonly property bool chosen: index === screen.current
                y: 9
                width: Math.round(screen.tileHeight / 1.5)
                height: screen.tileHeight
                opacity: modelData.id === screen.awayId && screen.via === "row" ? 0 : 1
                scale: chosen || over.hovered ? 1.05 : 1
                Behavior on scale { NumberAnimation { duration: C.Theme.quick } }
                Accessible.role: Accessible.Button
                Accessible.name: modelData.title
                Accessible.onPressAction: screen.go(index)
                Repeater {
                    model: book.chosen ? 3 : 0
                    Rectangle {
                        required property int index
                        anchors { fill: parent; margins: -2 - index * 2 }
                        radius: 6 + index * 2
                        color: "transparent"
                        border { width: 2; color: index < 1 ? C.Theme.accent2 : C.Theme.accent }
                        opacity: 0.45 - index * 0.12
                    }
                }
                Rectangle { anchors.fill: parent; radius: 4; color: C.Theme.panel }
                Image {
                    anchors.fill: parent
                    asynchronous: true
                    mipmap: true
                    clip: true
                    fillMode: Image.PreserveAspectCrop
                    verticalAlignment: Image.AlignTop
                    source: book.modelData.cover
                }
                Rectangle { anchors.fill: parent; color: "#060716"; opacity: book.chosen || over.hovered ? 0 : 0.3 }
                Rectangle {
                    anchors.fill: parent
                    color: "transparent"
                    border { width: book.chosen ? 2 : 1; color: book.chosen ? C.Theme.accent2 : "#40FFFFFF" }
                }
                Rectangle {
                    visible: book.modelData.books > 1
                    anchors { right: parent.right; top: parent.top; margins: 5 }
                    width: count.implicitWidth + 12; height: 20; radius: 10
                    color: "#E6060716"
                    C.Label { id: count; anchors.centerIn: parent; text: book.modelData.books + " books"; font.pixelSize: 11 }
                }
                C.ProgressBar {
                    visible: book.modelData.fraction > 0
                    anchors { left: parent.left; right: parent.right; bottom: parent.bottom; margins: 5 }
                    height: 4
                    value: book.modelData.fraction
                }
                HoverHandler { id: over; cursorShape: Qt.PointingHandCursor }
                TapHandler { onTapped: book.chosen ? screen.open("row") : screen.go(book.index) }
            }
        }
    }

    // -- the top ------------------------------------------------------------------------
    Row {
        x: screen.margin; y: screen.small ? 14 : 20
        spacing: 10
        Image { source: iconPath + "riftpanel.svg"; sourceSize: Qt.size(32, 32) }
        C.Label { text: "RiftPanel"; font.family: C.Theme.display; font.pixelSize: 21; anchors.verticalCenter: parent.verticalCenter }
    }
    Row {
        anchors { right: parent.right; rightMargin: screen.margin - 8; top: parent.top; topMargin: screen.small ? 10 : 16 }
        spacing: 12
        C.Label {
            anchors.verticalCenter: parent.verticalCenter
            visible: screen.width > 700
            text: screen.greeting()
            color: C.Theme.textSoft
            font.pixelSize: 15
        }
        C.IconButton { objectName: "startSettings"; iconName: "settings"; hint: "Settings"; onClicked: screen.settingsRequested() }
    }
}
