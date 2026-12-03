import QtQuick
import QtQuick.Controls.Basic
import "../components" as C

// Where the app opens: the book you are reading on a big screen, the others below.
FocusScope {
    id: screen
    signal settingsRequested()
    signal archiveRequested()
    signal folderRequested()
    signal libraryRequested()
    signal seriesRequested(int id)
    property int awayId: 0          // this book is still flying back

    readonly property var books: library.home
    property int current: 0
    property bool fading: false     // the whole screen is fading in
    property int shownId: 0         // keeps its place when the order changes
    readonly property var book: books[current] ?? null
    readonly property bool small: height < 600 || width < 820
    readonly property real margin: small ? 28 : Math.max(40, width * 0.05)
    readonly property real tileHeight: Math.round(Math.max(96, Math.min(230, height * 0.235)))
    readonly property real rowHeight: tileHeight + (small ? 76 : 100)
    readonly property real heroHeight: height - rowHeight

    function go(index) {
        if (index < 0 || index >= books.length) return
        shownId = books[index].id
        current = index
    }
    function open() { if (book) library.select(book.id) }
    function cardFor(id) {
        const i = books.findIndex(b => b.id === id)
        if (i < 0) return null
        go(i)
        row.positionViewAtIndex(i, ListView.Contain)
        const tile = row.itemAtIndex(i)
        if (!tile) return null
        const at = tile.mapToItem(null, 0, 0)
        return { source: books[i].cover, rect: Qt.rect(at.x, at.y, tile.width, tile.height) }
    }
    onBooksChanged: {
        const same = books.findIndex(b => b.id === shownId)
        current = same >= 0 ? same : 0
        shownId = books[current] ? books[current].id : 0
        hero.show()
    }
    onCurrentChanged: { hero.show(); if (!C.Theme.still) swap.restart() }
    // The big picture is not loaded while the page is out of sight.
    readonly property bool seen: visible
    onVisibleChanged: if (visible) forceActiveFocus()

    focus: true
    Keys.onLeftPressed: go(current - 1)
    Keys.onRightPressed: go(current + 1)
    Keys.onReturnPressed: open()
    Keys.onEnterPressed: open()

    // -- the big picture ------------------------------------------------------
    Item {   // one layer, so it fades in as a single picture
    anchors.fill: parent
    layer.enabled: screen.fading
    Item {
        id: hero
        x: Math.round(screen.width * 0.36)
        width: screen.width - x
        height: screen.heroHeight + 40
        clip: true
        // Two pictures take turns, so one fades into the next.
        objectName: "startHero"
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
            function begin() { if (!C.Theme.still) drift.restart() }
            anchors.fill: parent
            visible: opacity > 0
            Behavior on opacity { NumberAnimation { duration: C.Theme.still ? 0 : 800; easing.type: Easing.InOutQuad } }
            Art { source: screen.seen ? scene.cover : ""; visible: sharp.status !== Image.Ready }
            Art { id: sharp; source: screen.seen ? scene.wide : "" }
            // Slowly travels over the cover and back.
            SequentialAnimation {
                id: drift
                loops: Animation.Infinite
                paused: running && !(screen.visible && screen.Window.active)
                NumberAnimation { target: scene; property: "pan"; from: 0.08; to: 0.55; duration: 26000; easing.type: Easing.InOutSine }
                NumberAnimation { target: scene; property: "pan"; to: 0.08; duration: 26000; easing.type: Easing.InOutSine }
            }
        }
        Scene { id: one; opacity: hero.second ? 0 : 1 }
        Scene { id: two; opacity: hero.second ? 1 : 0 }
        Rectangle {   // melts into the dark on the left
            width: parent.width * 0.75; height: parent.height
            gradient: Gradient {
                orientation: Gradient.Horizontal
                GradientStop { position: 0; color: C.Theme.background }
                GradientStop { position: 0.35; color: "#B8060716" }
                GradientStop { position: 1; color: "#00060716" }
            }
        }
        Rectangle {   // and below
            anchors.bottom: parent.bottom
            width: parent.width; height: parent.height * 0.55
            gradient: Gradient {
                GradientStop { position: 0; color: "#00060716" }
                GradientStop { position: 0.6; color: "#A0060716" }
                GradientStop { position: 1; color: C.Theme.background }
            }
        }
        Rectangle {   // keeps the buttons at the top readable
            width: parent.width; height: 90
            gradient: Gradient {
                GradientStop { position: 0; color: "#99060716" }
                GradientStop { position: 1; color: "#00060716" }
            }
        }
        TapHandler { onTapped: screen.open() }
        HoverHandler { cursorShape: Qt.PointingHandCursor }
    }
    Rectangle { width: hero.x; height: hero.height; color: C.Theme.background }
    }
    Rectangle {   // the moving background returns behind the row
        y: screen.heroHeight + 40
        width: parent.width; height: parent.height - y
        gradient: Gradient {
            GradientStop { position: 0; color: C.Theme.background }
            GradientStop { position: 1; color: "#33060716" }
        }
    }

    // -- the words --------------------------------------------------------------
    Column {
        id: words
        x: screen.margin
        width: Math.min(560, screen.width * 0.5)
        anchors { bottom: parent.bottom; bottomMargin: screen.rowHeight + (screen.small ? 14 : 34) }
        spacing: screen.small ? 10 : 20
        Column {
            id: facts
            width: parent.width
            spacing: screen.small ? 5 : 10
            NumberAnimation { id: swap; target: facts; property: "opacity"; from: 0; to: 1; duration: 500; easing.type: Easing.OutQuad }
            C.Label {
                text: screen.book ? screen.book.note : ""
                color: C.Theme.accent2
                font.pixelSize: screen.small ? 14 : 16
                font.weight: Font.DemiBold
            }
            C.Label {
                objectName: "startTitle"
                width: parent.width
                text: screen.book ? screen.book.title : ""
                font.family: C.Theme.display
                font.pixelSize: screen.small ? 26 : Math.max(34, Math.min(60, screen.width * 0.038))
                lineHeight: 1.04
                wrapMode: Text.Wrap
                maximumLineCount: screen.small ? 2 : 3
                elide: Text.ElideRight
            }
            C.Label { text: screen.book ? screen.book.place : ""; color: C.Theme.text; opacity: 0.8; font.pixelSize: screen.small ? 14 : 16 }
            C.ProgressBar { visible: (screen.book?.fraction ?? 0) > 0; width: Math.min(parent.width, 320); value: screen.book?.fraction ?? 0 }
        }
        Flow {
            width: parent.width
            spacing: 10
            C.AppButton {
                objectName: "startRead"
                primary: true
                enabled: !library.busy && screen.book !== null
                text: library.busy ? "Opening…" : screen.book ? screen.book.action : ""
                onClicked: library.read(screen.book.id)
            }
            C.AppButton { text: "Details"; onClicked: screen.open() }
            C.AppButton {
                visible: (screen.book?.books ?? 0) > 1 && screen.width >= 820
                iconName: "list"
                text: "All " + (screen.book?.books ?? 0) + " books"
                onClicked: screen.seriesRequested(screen.book.id)
            }
        }
    }

    // -- the row ------------------------------------------------------------------
    Item {
        y: screen.heroHeight
        width: parent.width
        height: screen.rowHeight
        C.Label {
            id: rowTitle
            x: screen.margin
            text: "Your books"
            font.family: C.Theme.display
            font.pixelSize: screen.small ? 17 : 20
        }
        C.AppButton {
            objectName: "allComics"
            anchors { right: parent.right; rightMargin: screen.margin; verticalCenter: rowTitle.verticalCenter }
            implicitHeight: 36
            iconName: "right"
            text: "All comics (" + library.total + ")"
            onClicked: screen.libraryRequested()
        }
        ListView {
            id: row
            objectName: "startRow"
            anchors { left: parent.left; right: parent.right; top: rowTitle.bottom; topMargin: screen.small ? 14 : 16 }
            height: screen.tileHeight + 18
            orientation: ListView.Horizontal
            leftMargin: screen.margin
            rightMargin: screen.margin
            spacing: screen.small ? 12 : 18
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
                id: tile
                required property var modelData
                required property int index
                readonly property bool chosen: index === screen.current
                y: 9
                width: Math.round(screen.tileHeight / 1.5)
                height: screen.tileHeight
                opacity: modelData.id === screen.awayId ? 0 : 1
                scale: chosen || over.hovered ? 1.04 : 1
                Behavior on scale { NumberAnimation { duration: C.Theme.quick } }
                Accessible.role: Accessible.Button
                Accessible.name: modelData.title
                Accessible.onPressAction: screen.go(index)
                Repeater {
                    model: tile.chosen ? 4 : 0
                    Rectangle {
                        required property int index
                        anchors { fill: parent; margins: -2 - index * 2 }
                        radius: 6 + index * 2
                        color: "transparent"
                        border { width: 2; color: index < 2 ? C.Theme.accent2 : C.Theme.accent }
                        opacity: 0.45 - index * 0.1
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
                    source: tile.modelData.cover
                }
                Rectangle { anchors.fill: parent; color: "#060716"; opacity: tile.chosen || over.hovered ? 0 : 0.28 }
                Rectangle {
                    anchors.fill: parent
                    color: "transparent"
                    border { width: tile.chosen ? 2 : 1; color: tile.chosen ? C.Theme.accent2 : "#40FFFFFF" }
                }
                Rectangle {
                    visible: tile.modelData.books > 1
                    anchors { right: parent.right; top: parent.top; margins: 6 }
                    width: count.implicitWidth + 14; height: 22; radius: 11
                    color: "#E6060716"
                    C.Label { id: count; anchors.centerIn: parent; text: tile.modelData.books + " books"; font.pixelSize: 12 }
                }
                C.ProgressBar {
                    visible: tile.modelData.fraction > 0
                    anchors { left: parent.left; right: parent.right; bottom: parent.bottom; margins: 6 }
                    height: 4
                    value: tile.modelData.fraction
                }
                HoverHandler { id: over; cursorShape: Qt.PointingHandCursor }
                TapHandler { onTapped: tile.chosen ? screen.open() : screen.go(tile.index) }
            }
        }
    }

    // -- the top ------------------------------------------------------------------
    Row {
        x: screen.margin; y: 18
        spacing: 10
        Image { source: iconPath + "riftpanel.svg"; sourceSize: Qt.size(30, 30) }
        C.Label { text: "RiftPanel"; font.family: C.Theme.display; font.pixelSize: 20; anchors.verticalCenter: parent.verticalCenter }
    }
    Row {
        anchors { right: parent.right; top: parent.top; margins: 16 }
        spacing: 4
        C.IconButton { iconName: "archive"; hint: "Import CBZ or ZIP"; onClicked: screen.archiveRequested() }
        C.IconButton { iconName: "folder"; hint: "Import folder"; onClicked: screen.folderRequested() }
        C.IconButton { iconName: "settings"; hint: "Settings"; onClicked: screen.settingsRequested() }
    }
}
