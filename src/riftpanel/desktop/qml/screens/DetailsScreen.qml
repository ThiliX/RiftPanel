import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Dialogs
import "../components" as C

// One comic: cover, facts, reading and organizing actions.
FocusScope {
    id: screen
    // Kept while leaving, so the covers stay in place for the flight back.
    property var comic: ({})
    Connections {
        target: library
        function onSelectionChanged() { if (library.selectedId > 0) screen.comic = library.detail }
    }
    property bool coverAway: false   // the cover is still travelling here
    function coverRect() {
        const at = front.mapToItem(null, 0, 0)
        return Qt.rect(at.x, at.y, front.width, front.height)
    }
    property bool flipped: false     // the back cover faces you
    property real flip: 0            // degrees turned
    // What the book shows when it flies off with its back to you.
    property var madePicture: null
    function backSource() { return text("back") !== "" ? text("back") : madePicture ? String(madePicture.url) : "" }
    function turnOver() {
        flipped = !flipped
        turning.stop()
        turning.to = flipped ? 180 : 0
        turning.duration = C.Theme.still ? 0 : 620
        turning.start()
    }
    function showFront() { turning.stop(); flipped = false; flip = 0 }
    onFlippedChanged: if (flipped) madePicture = null
    NumberAnimation {
        id: turning
        target: screen; property: "flip"; easing.type: Easing.InOutCubic
        onFinished: if (screen.flipped && madeBack.visible) madeBack.grabToImage(picture => screen.madePicture = picture)
    }
    // Started, past the first page, and not finished.
    readonly property bool canContinue: (comic.started ?? false) && !comic.completed && (comic.page ?? 1) > 1
    // The book opens at its cover; the button continues where you left off.
    function readCover() { if (!library.busy) library.readCover(library.selectedId) }
    function read() { if (!library.busy) library.read(library.selectedId) }
    readonly property bool narrow: width < 860
    readonly property int pages: comic.pages ?? 0
    readonly property string pageCount: pages + (pages === 1 ? " page" : " pages")
    function text(key) { return comic[key] ?? "" }
    Keys.onEscapePressed: library.select(0)
    onVisibleChanged: if (visible) readButton.forceActiveFocus()

    FolderDialog { id: folderDialog; title: "Find this comic's folder"; onAccepted: library.relink(selectedFolder) }
    FileDialog { id: fileDialog; title: "Find this comic's file"; nameFilters: ["Comic archives (*.cbz *.zip *.cbr *.rar)"]; onAccepted: library.relink(selectedFile) }
    C.NameDialog { id: nameDialog }
    C.CreditsDialog { id: creditsDialog }
    signal internetSettingsRequested()
    signal discoverSearchRequested(string words)
    C.ElsewhereDialog {
        id: elsewhereDialog
        objectName: "elsewhereDialog"
        groups: library.detail.elsewhere ?? []
        lookFor: library.detail.lookFor ?? ""
        onDiscoverRequested: words => screen.discoverSearchRequested(words)
    }
    C.SendDialog { id: sendDialog; objectName: "sendDialog" }
    C.MetronDialog { id: metronDialog; objectName: "metronDialog"; onSettingsRequested: screen.internetSettingsRequested() }
    C.ConfirmDialog {
        id: removeDialog
        objectName: "removeDialog"
        heading: "Remove this comic?"
        message: "It leaves your library, along with its page order and reading progress. Your original files are not deleted."
        confirmText: "Remove from library"
        onConfirmed: library.removeSelected()
    }

    C.IconButton { x: 16; y: 14; iconName: "back"; hint: "Back (Esc)"; onClicked: library.select(0) }

    Flickable {
        anchors { fill: parent; topMargin: 64 }
        contentHeight: body.height + 58
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: ScrollBar { }

        Item {
            id: body
            x: Math.max(28, (screen.width - width) / 2)
            y: 18   // room for the bookmark above the book
            width: Math.min(1160, screen.width - 56)
            height: Math.max(cover.height, info.height)

            Item {
                id: cover
                opacity: screen.coverAway ? 0 : 1
                readonly property bool hasBack: screen.pages > 1
                readonly property real aspect: Math.max(0.58, screen.comic.aspect ?? 0.667)
                // As large as fits beside the facts without scrolling.
                width: Math.round(screen.narrow ? 240 : Math.max(300, Math.min(460, body.width * 0.42,
                    (screen.height - 64 - 42 - controls.height) * aspect)))
                height: front.height + controls.height

                Item {
                    id: front
                    width: parent.width
                    height: Math.round(width / cover.aspect)
                    activeFocusOnTab: true
                    Accessible.role: Accessible.Button
                    Accessible.name: "Open at the cover"
                    Accessible.onPressAction: screen.readCover()
                    Keys.onReturnPressed: screen.readCover()
                    Keys.onSpacePressed: screen.readCover()
                    HoverHandler { id: over; cursorShape: Qt.PointingHandCursor }
                    TapHandler { onTapped: screen.readCover() }

                    Item {
                        id: turned
                        anchors.fill: parent
                        // Lifts a little when pointed at, and while it turns.
                        readonly property real lift: Math.sin(Math.PI * screen.flip / 180)
                        property real hover: over.hovered && !C.Theme.still ? 0.012 : 0
                        Behavior on hover { NumberAnimation { duration: C.Theme.quick; easing.type: Easing.OutQuad } }
                        readonly property bool showsBack: screen.flip > 90
                        scale: 1 + hover - lift * 0.15
                        transform: Rotation {
                            origin.x: turned.width / 2; origin.y: turned.height / 2
                            axis { x: 0; y: 1; z: 0 }
                            distanceToPlane: turned.height * 2.5
                            // The back is drawn facing you, so it never appears mirrored.
                            angle: turned.showsBack ? screen.flip - 180 : screen.flip
                        }
                        Repeater {
                            model: 6
                            Rectangle {
                                required property int index
                                anchors.fill: parent
                                anchors.margins: -index * 2
                                anchors.topMargin: 6 - index * 2
                                anchors.bottomMargin: -index * 2 - 5
                                radius: 4 + index * 2
                                color: "#14000000"
                            }
                        }
                        Rectangle { anchors.fill: parent; color: C.Theme.panel; radius: 3 }
                        component Picture: Image {
                            anchors.fill: parent
                            asynchronous: true
                            mipmap: true
                            clip: true
                            fillMode: Image.PreserveAspectCrop
                            verticalAlignment: Image.AlignTop
                        }
                        Picture { id: art; source: screen.text("cover"); visible: !turned.showsBack }
                        Picture { id: backArt; source: screen.text("back"); visible: turned.showsBack && screen.text("back") !== "" }
                        // No back cover in the files: one made from the front.
                        C.MadeBack {
                            id: madeBack
                            anchors.fill: parent
                            visible: turned.showsBack && screen.text("back") === ""
                            cover: screen.text("cover")
                            title: screen.text("title")
                            description: screen.text("description")
                        }
                        C.Label {
                            anchors.centerIn: parent
                            visible: !madeBack.visible && (turned.showsBack ? backArt : art).status === Image.Error
                            text: turned.showsBack ? "No back cover" : "No cover"
                            color: C.Theme.textSoft
                        }
                        Rectangle { anchors.fill: parent; color: "black"; opacity: turned.lift * 0.35 }
                    }
                    C.Ribbon {
                        objectName: "detailsRibbon"
                        visible: screen.canContinue && screen.flip < 1
                        page: screen.comic.page ?? 1
                        x: parent.width * 0.84 - width / 2
                        y: -16
                        onClicked: screen.read()
                    }
                    Rectangle {   // keyboard focus
                        anchors { fill: parent; margins: -4 }
                        visible: front.activeFocus
                        color: "transparent"
                        radius: 6
                        border { width: 2; color: C.Theme.accent2 }
                    }
                }
                Column {
                    id: controls
                    anchors { top: front.bottom; horizontalCenter: parent.horizontalCenter }
                    topPadding: 16
                    spacing: 8
                    C.AppButton {
                        objectName: "flipButton"
                        anchors.horizontalCenter: parent.horizontalCenter
                        visible: cover.hasBack
                        implicitHeight: 38
                        iconName: "flip"
                        text: screen.flipped ? "Flip to front" : "Flip to back"
                        onClicked: screen.turnOver()
                    }
                    C.Label { text: screen.canContinue ? "Click the book to open it, or the bookmark to continue" : "Click the book to open it"; color: C.Theme.textSoft; font.pixelSize: 13 }
                }
            }

            Column {
                id: info
                anchors { left: cover.right; leftMargin: screen.narrow ? 24 : 48; right: parent.right }
                spacing: 16
                C.Label { width: parent.width; text: screen.text("title"); font.family: C.Theme.display; font.pixelSize: screen.narrow ? 26 : 36; wrapMode: Text.Wrap }
                C.Label {
                    visible: text !== ""
                    width: parent.width
                    wrapMode: Text.Wrap
                    color: C.Theme.textSoft
                    text: [screen.text("series"), screen.text("volume") && "Volume " + screen.text("volume"),
                           screen.text("issue") && "Issue " + screen.text("issue")].filter(t => t).join(", ")
                }
                Column {
                    width: Math.min(parent.width, 420)
                    spacing: 8
                    C.Label {
                        text: screen.comic.completed ? "Completed, " + screen.pageCount
                            : screen.comic.started ? "Page " + screen.comic.page + " of " + screen.pages
                            : screen.pageCount + ", not started"
                    }
                    C.ProgressBar { width: parent.width; value: screen.comic.fraction ?? 0 }
                }
                Flow {
                    width: parent.width
                    spacing: 10
                    C.AppButton {
                        id: readButton
                        primary: true
                        enabled: !library.busy
                        text: library.busy ? "Opening…" : screen.comic.started ? "Continue reading" : "Start reading"
                        onClicked: screen.read()
                    }
                    C.AppButton {
                        visible: screen.comic.started ?? false
                        enabled: !library.busy
                        text: "Read from start"
                        onClicked: library.readFromStart(library.selectedId)
                    }
                    C.IconButton {
                        width: 44; height: 44
                        iconName: screen.comic.favorite ? "heart_full" : "heart"
                        hint: screen.comic.favorite ? "Remove from favorites" : "Add to favorites"
                        onClicked: library.setFavorite(library.selectedId, !screen.comic.favorite)
                    }
                }
                C.AppButton {
                    objectName: "splitBooks"
                    visible: (screen.comic.books ?? 0) > 1
                    implicitHeight: 38
                    iconName: "list"
                    text: screen.comic.books + " books found. Separate them"
                    onClicked: library.splitSelected()
                }
                C.AppButton {
                    objectName: "reviewExtras"
                    visible: check.count > 0
                    implicitHeight: 38
                    iconName: "search"
                    text: check.count === 1 ? "1 page may not belong. Review it" : check.count + " pages may not belong. Review them"
                    onClicked: extras.editAndReview(library.selectedId)
                }
                C.Label { visible: text !== ""; width: parent.width; text: screen.text("description"); wrapMode: Text.Wrap; lineHeight: 1.35 }
                // Who made it.
                Column {
                    objectName: "credits"
                    width: Math.min(parent.width, 480)
                    spacing: 6
                    Row {
                        spacing: 4
                        C.Label { text: "Credits"; color: C.Theme.textSoft; font.pixelSize: 13; anchors.verticalCenter: parent.verticalCenter }
                        C.IconButton { width: 32; height: 32; iconName: "edit"; hint: "Edit credits"; onClicked: creditsDialog.open() }
                        C.IconButton { width: 32; height: 32; visible: !credits.busy; iconName: "search"; hint: "Scan the pages for credits again"; onClicked: credits.scanAgain() }
                    }
                    C.Label {
                        visible: text !== ""
                        width: parent.width
                        wrapMode: Text.Wrap
                        color: C.Theme.textSoft
                        font.pixelSize: 14
                        text: credits.busy && credits.items.length === 0 ? "Looking through the pages for credits…"
                            : credits.items.length === 0 ? "No credits found. Use the pencil to add them." : ""
                    }
                    Repeater {
                        model: credits.items
                        Row {
                            id: line
                            required property var modelData
                            width: parent.width
                            C.Label { width: 130; text: line.modelData.role; color: C.Theme.textSoft; font.pixelSize: 14; elide: Text.ElideRight }
                            C.Label { width: parent.width - 130; text: line.modelData.names; font.pixelSize: 14; wrapMode: Text.Wrap }
                        }
                    }
                }
                C.Toggle {
                    width: Math.min(parent.width, 420)
                    text: "Completed"
                    checked: screen.comic.completed ?? false
                    onToggled: library.setCompleted(checked)
                }

                C.Choice {
                    width: Math.min(parent.width, 420)
                    label: "Reading direction"
                    options: [{ text: "Default", value: "" }, { text: "Left to right", value: "ltr" }, { text: "Right to left", value: "rtl" }]
                    value: screen.text("direction")
                    onPicked: v => library.setDirection(library.selectedId, v)
                }
                C.Choice {
                    objectName: "readAs"
                    width: Math.min(parent.width, 420)
                    label: "Read as"
                    options: [{ text: screen.comic.looksLikeWebtoon ? "Automatic (webtoon)" : "Automatic (book)", value: "" },
                              { text: "Book", value: "book" }, { text: "Webtoon", value: "webtoon" }]
                    value: screen.text("layout")
                    onPicked: v => library.setLayout(library.selectedId, v)
                }
                C.Label { text: "Collections"; color: C.Theme.textSoft; font.pixelSize: 13 }
                Flow {
                    width: parent.width
                    spacing: 8
                    Repeater {
                        model: library.collections
                        C.AppButton {
                            required property var modelData
                            implicitHeight: 36
                            primary: modelData.member
                            iconName: modelData.member ? "check" : "plus"
                            text: modelData.name
                            Accessible.name: (modelData.member ? "Remove from " : "Add to ") + modelData.name
                            onClicked: library.setMember(modelData.id, !modelData.member)
                        }
                    }
                    C.AppButton {
                        implicitHeight: 36
                        text: "New collection"
                        onClicked: { library.clearNotice(); nameDialog.ask("New collection", "", name => library.addCollection(name)) }
                    }
                }
                Rectangle { width: parent.width; height: 1; color: C.Theme.border }
                C.Label {
                    width: parent.width
                    color: C.Theme.textSoft
                    font.pixelSize: 13
                    lineHeight: 1.5
                    wrapMode: Text.WrapAnywhere
                    text: "Added " + screen.text("added")
                          + (screen.text("opened") ? "\nLast opened " + screen.text("opened") : "") + "\n" + screen.text("location")
                }
                Flow {
                    width: parent.width
                    spacing: 10
                    C.AppButton { implicitHeight: 38; iconName: "edit"; text: "Edit pages and details"; onClicked: importer.edit(library.selectedId) }
                    C.AppButton { objectName: "sendToServer"; visible: servers.servers.length > 0; implicitHeight: 38; iconName: "folder"; text: "Send to my server"; onClicked: sendDialog.start(library.selectedId) }
                    C.AppButton { objectName: "findElsewhere"; visible: (library.detail.elsewhere ?? []).length > 0; implicitHeight: 38; iconName: "search"; text: "Find it elsewhere"; onClicked: elsewhereDialog.open() }
                    C.AppButton { objectName: "metronLookup"; implicitHeight: 38; iconName: "globe"; text: "Look up on Metron"; onClicked: metronDialog.start(library.selectedId) }
                    C.AppButton { implicitHeight: 38; iconName: "trash"; text: "Remove"; onClicked: removeDialog.open() }
                }
                C.Label { text: "Files moved?"; color: C.Theme.textSoft; font.pixelSize: 13 }
                Flow {
                    width: parent.width
                    spacing: 10
                    C.AppButton { implicitHeight: 38; iconName: "folder"; text: "Find folder"; onClicked: folderDialog.open() }
                    C.AppButton { implicitHeight: 38; iconName: "archive"; text: "Find comic file"; onClicked: fileDialog.open() }
                }
            }
        }
    }
}
