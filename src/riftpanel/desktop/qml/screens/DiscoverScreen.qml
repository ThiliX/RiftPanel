import QtQuick
import QtQuick.Controls.Basic
import "../components" as C

// Free comics you are allowed to download.
FocusScope {
    id: screen
    signal backRequested()
    signal internetRequested()   // open the Internet settings
    signal downloadsRequested()
    readonly property bool online: appSettings.internetEnabled
    readonly property var item: discover.detail
    readonly property bool open: item.key !== undefined
    property string language: "en"

    onVisibleChanged: if (visible) { search.text = discover.query; discover.load(); search.forceActiveFocus() }
    onOnlineChanged: if (online && visible) discover.load()
    Connections { target: discover; function onPicked() { screen.language = "en" } }
    Keys.onEscapePressed: open ? discover.close() : screen.backRequested()

    Rectangle { anchors.fill: parent; color: "#80060716" }

    // -- header ---------------------------------------------------------------------
    Item {
        id: header
        x: 24; width: parent.width - 48; height: 132
        Row {
            y: 18
            spacing: 6
            C.IconButton { objectName: "discoverBack"; iconName: "back"; hint: "Back (Esc)"; onClicked: screen.backRequested(); anchors.verticalCenter: parent.verticalCenter }
            Column {
                anchors.verticalCenter: parent.verticalCenter
                C.Label { text: "Discover"; font.family: C.Theme.display; font.pixelSize: 28 }
                C.Label { text: "Free comics you're allowed to download and keep"; color: C.Theme.textSoft; font.pixelSize: 14 }
            }
        }
        C.AppButton {
            objectName: "showDownloads"
            anchors { right: parent.right; top: parent.top; topMargin: 20 }
            iconName: "archive"
            text: downloads.active > 0 ? "Downloads (" + downloads.active + ")" : "Downloads"
            onClicked: screen.downloadsRequested()
        }
        Flow {
            y: 84
            width: parent.width
            spacing: 10
            visible: screen.online && discover.state === "ready"
            Rectangle {
                width: Math.max(220, Math.min(360, header.width - 420)); height: 40
                radius: C.Theme.radius
                color: C.Theme.surface
                border.width: search.activeFocus ? 2 : 1
                border.color: search.activeFocus ? C.Theme.accent2 : C.Theme.border
                Image { x: 12; anchors.verticalCenter: parent.verticalCenter; source: iconPath + "search.svg"; sourceSize: Qt.size(18, 18); opacity: 0.7 }
                TextField {
                    id: search
                    objectName: "discoverSearch"
                    anchors { fill: parent; leftMargin: 34 }
                    background: null
                    color: C.Theme.text
                    placeholderText: "Search titles and creators"
                    placeholderTextColor: C.Theme.textSoft
                    font.family: C.Theme.body
                    font.pixelSize: 15
                    selectByMouse: true
                    Accessible.name: "Search free comics"
                    onTextEdited: discover.query = text
                }
            }
            Repeater {
                model: [{ text: "All", value: "" }, { text: "Pepper&Carrot", value: "peppercarrot" }, { text: "Classic comics", value: "archive" }, { text: "Marvel & DC", value: "metron" }]
                C.AppButton {
                    required property var modelData
                    implicitHeight: 40
                    primary: discover.source === modelData.value
                    text: modelData.text
                    onClicked: discover.source = modelData.value
                }
            }
        }
    }

    // -- states ----------------------------------------------------------------------
    Column {
        objectName: "discoverOffline"
        visible: !screen.online
        anchors.centerIn: parent
        width: Math.min(parent.width - 64, 460)
        spacing: 14
        Image { anchors.horizontalCenter: parent.horizontalCenter; source: iconPath + "globe.svg"; sourceSize: Qt.size(64, 64) }
        C.Label { width: parent.width; horizontalAlignment: Text.AlignHCenter; text: "Discover needs the internet"; font.family: C.Theme.display; font.pixelSize: 24 }
        C.Label {
            width: parent.width; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.Wrap; color: C.Theme.textSoft; lineHeight: 1.3
            text: "RiftPanel only goes online when you allow it. It will contact the Internet Archive and Pepper&Carrot, and never sends your library or what you read."
        }
        Row {
            anchors.horizontalCenter: parent.horizontalCenter
            spacing: 10
            C.AppButton { objectName: "allowInternet"; primary: true; iconName: "globe"; text: "Allow the internet"; onClicked: appSettings.internetEnabled = true }
            C.AppButton { text: "Learn more"; onClicked: screen.internetRequested() }
        }
    }
    Column {
        visible: screen.online && discover.state !== "ready"
        anchors.centerIn: parent
        width: Math.min(parent.width - 64, 420)
        spacing: 14
        C.Label {
            width: parent.width; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.Wrap
            text: discover.state === "failed" ? discover.error : "Finding free comics…"
            color: discover.state === "failed" ? C.Theme.warning : C.Theme.textSoft
        }
        C.AppButton { visible: discover.state === "failed"; anchors.horizontalCenter: parent.horizontalCenter; text: "Try again"; onClicked: discover.retry() }
    }

    // -- results -----------------------------------------------------------------------
    Item {
        id: strip
        readonly property bool showsRow: screen.online && discover.state === "ready" && discover.source === "" && discover.query === ""
        anchors { left: parent.left; right: panel.left; top: header.bottom; leftMargin: 24; rightMargin: 8 }
        clip: true
            height: !showsRow ? 0 : discover.featured.length > 0 ? 300 : discover.bigNote !== "" ? 96 : 0
            visible: height > 0
            Column {
                visible: discover.featured.length > 0
                width: parent.width - 18
                spacing: 10
                Row {
                    width: parent.width
                    C.Label { text: "New from Marvel and DC"; font.family: C.Theme.display; font.pixelSize: 20; anchors.verticalCenter: parent.verticalCenter }
                }
                ListView {
                    id: row
                    objectName: "featuredRow"
                    width: parent.width
                    height: 236
                    orientation: ListView.Horizontal
                    spacing: 14
                    clip: true
                    boundsBehavior: Flickable.StopAtBounds
                    model: discover.featured
                    ScrollBar.horizontal: ScrollBar { }
                    delegate: Item {
                        id: release
                        required property var modelData
                        width: 128; height: 232
                        Accessible.role: Accessible.Button
                        Accessible.name: modelData.title + ", " + modelData.source
                        Rectangle {
                            id: shot
                            width: parent.width; height: width * 1.5
                            radius: 5
                            color: C.Theme.panel
                            y: hit.hovered && !C.Theme.still ? -3 : 0
                            Behavior on y { NumberAnimation { duration: C.Theme.quick } }
                            C.Label {
                                anchors { fill: parent; margins: 10 }
                                visible: art.status !== Image.Ready
                                text: release.modelData.title
                                color: C.Theme.textSoft; font.pixelSize: 13
                                wrapMode: Text.Wrap; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
                            }
                            Image { id: art; anchors.fill: parent; asynchronous: true; mipmap: true; clip: true; fillMode: Image.PreserveAspectCrop; source: release.modelData.cover }
                            Rectangle {
                                anchors { left: parent.left; top: parent.top; margins: 6 }
                                width: who.implicitWidth + 12; height: 20; radius: 10
                                color: release.modelData.source === "Marvel" ? "#E6B91C1C" : "#E61D4ED8"
                                C.Label { id: who; anchors.centerIn: parent; text: release.modelData.source; font.pixelSize: 11; font.weight: Font.DemiBold }
                            }
                            Rectangle { anchors.fill: parent; radius: 5; color: "transparent"; border.width: screen.item.key === release.modelData.key ? 3 : 1; border.color: screen.item.key === release.modelData.key || hit.hovered ? C.Theme.accent2 : "#33FFFFFF" }
                        }
                        C.Label { anchors.top: shot.bottom; anchors.topMargin: 6; width: parent.width; text: release.modelData.title; font.pixelSize: 12; font.weight: Font.DemiBold; elide: Text.ElideRight }
                        C.Label { anchors.top: shot.bottom; anchors.topMargin: 22; width: parent.width; text: release.modelData.date; font.pixelSize: 11; color: C.Theme.textSoft }
                        HoverHandler { id: hit; cursorShape: Qt.PointingHandCursor }
                        TapHandler { onTapped: discover.choose(release.modelData.key) }
                    }
                }
                C.Label { text: "Free comics you can download"; font.family: C.Theme.display; font.pixelSize: 20 }
            }
            Rectangle {
                visible: discover.featured.length === 0 && discover.bigNote !== ""
                width: parent.width - 18; height: 80
                radius: 10
                color: "#CC171D44"
                border { width: 1; color: C.Theme.border }
                Row {
                    anchors { left: parent.left; leftMargin: 16; verticalCenter: parent.verticalCenter }
                    spacing: 14
                    C.Label {
                        anchors.verticalCenter: parent.verticalCenter
                        width: Math.min(560, strip.width - 260)
                        wrapMode: Text.Wrap
                        text: discover.bigNote === "token" ? "See new Marvel and DC comics here by adding your free Metron token." : "New Marvel and DC comics couldn't be shown: " + discover.bigNote
                    }
                    C.AppButton { visible: discover.bigNote === "token"; anchors.verticalCenter: parent.verticalCenter; text: "Add token"; onClicked: screen.internetRequested() }
                }
            }
        }

    GridView {
        id: grid
        objectName: "discoverGrid"
        visible: screen.online && discover.state === "ready"
        anchors { left: parent.left; right: panel.left; top: strip.bottom; bottom: footer.top; leftMargin: 24; rightMargin: 8 }
        clip: true
        model: discover.results
        readonly property int columns: Math.max(1, Math.floor(width / 176))
        cellWidth: Math.floor(width / columns)
        cellHeight: (cellWidth - 18) * 1.5 + 74
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: ScrollBar { }
        delegate: Item {
            id: card
            required property var modelData
            width: grid.cellWidth; height: grid.cellHeight
            readonly property bool chosen: screen.item.key === modelData.key
            Accessible.role: Accessible.Button
            Accessible.name: modelData.title + ", " + modelData.source
            Rectangle {
                id: frame
                width: parent.width - 18; height: width * 1.5
                radius: 6
                color: C.Theme.panel
                y: over.hovered && !C.Theme.still ? -4 : 0
                Behavior on y { NumberAnimation { duration: C.Theme.quick } }
                // The title, until the cover arrives.
                C.Label {
                    anchors { fill: parent; margins: 14; topMargin: 40 }
                    visible: cover.status !== Image.Ready
                    text: card.modelData.title
                    color: C.Theme.textSoft
                    font.family: C.Theme.display
                    font.pixelSize: 16
                    wrapMode: Text.Wrap
                    horizontalAlignment: Text.AlignHCenter
                    verticalAlignment: Text.AlignVCenter
                    elide: Text.ElideRight
                }
                Image {
                    id: cover
                    anchors.fill: parent
                    asynchronous: true
                    mipmap: true
                    clip: true
                    fillMode: Image.PreserveAspectCrop
                    source: card.modelData.cover
                    opacity: status === Image.Ready ? 1 : 0
                    Behavior on opacity { NumberAnimation { duration: C.Theme.quick } }
                }
                Rectangle {
                    anchors { left: parent.left; top: parent.top; margins: 8 }
                    width: badge.implicitWidth + 14; height: 22; radius: 11
                    color: "#E6060716"
                    C.Label { id: badge; anchors.centerIn: parent; text: card.modelData.source; font.pixelSize: 12 }
                }
                Rectangle {
                    anchors.fill: parent
                    radius: 6
                    color: "transparent"
                    border.width: card.chosen ? 3 : 1
                    border.color: card.chosen || over.hovered ? C.Theme.accent2 : "#33FFFFFF"
                }
            }
            Column {
                anchors { top: frame.bottom; topMargin: 8; left: parent.left; right: parent.right; rightMargin: 18 }
                spacing: 2
                C.Label { width: parent.width; text: card.modelData.title; font.pixelSize: 14; font.weight: Font.DemiBold; wrapMode: Text.Wrap; maximumLineCount: 2; elide: Text.ElideRight }
                C.Label { width: parent.width; text: card.modelData.line; color: C.Theme.textSoft; font.pixelSize: 13; elide: Text.ElideRight }
            }
            HoverHandler { id: over; cursorShape: Qt.PointingHandCursor }
            TapHandler { onTapped: discover.choose(card.modelData.key) }
        }
    }
    C.Label {
        visible: grid.visible && grid.count === 0
        anchors.centerIn: grid
        text: discover.wideState === "searching" ? "Searching library scans on the Internet Archive…" : "No free comics match your search."
        color: C.Theme.textSoft
    }
    C.Label {
        id: footer
        anchors { left: parent.left; right: panel.left; bottom: parent.bottom; margins: 24; bottomMargin: 14 }
        visible: grid.visible
        wrapMode: Text.Wrap
        color: C.Theme.textSoft
        font.pixelSize: 12
        objectName: "discoverFooter"
        text: discover.wideState === "searching" ? "Also searching library scans on the Internet Archive…"
            : discover.wideState === "failed" ? "The wider search didn't work: " + discover.wideNote
            : discover.wideNote !== "" ? discover.wideNote + ". Only books a library or museum scanned, published long enough ago to be public domain, are shown."
            : "Pepper&Carrot by David Revoy, licensed under Creative Commons Attribution 4.0. Classic comics come from the Internet Archive."
    }

    // -- details ---------------------------------------------------------------------
    Rectangle {
        id: panel
        objectName: "discoverPanel"
        anchors { right: parent.right; top: parent.top; bottom: parent.bottom }
        width: screen.open ? Math.min(420, screen.width * 0.42) : 0
        Behavior on width { NumberAnimation { duration: C.Theme.gentle; easing.type: Easing.OutCubic } }
        color: C.Theme.glass
        clip: true
        Rectangle { width: 1; height: parent.height; color: C.Theme.border }
        Flickable {
            anchors.fill: parent
            contentHeight: info.height + 48
            boundsBehavior: Flickable.StopAtBounds
            ScrollBar.vertical: ScrollBar { }
            Column {
                id: info
                x: 24; y: 18
                width: Math.max(260, panel.width - 48)
                spacing: 14
                C.IconButton { anchors.right: parent.right; iconName: "close"; hint: "Close"; onClicked: discover.close() }
                Rectangle {
                    anchors.horizontalCenter: parent.horizontalCenter
                    width: Math.min(parent.width, 230); height: width * 1.5
                    radius: 6
                    color: C.Theme.panel
                    Image { anchors.fill: parent; asynchronous: true; mipmap: true; clip: true; fillMode: Image.PreserveAspectCrop; source: screen.item.cover ?? "" }
                }
                C.Label { objectName: "discoverTitle"; width: parent.width; text: screen.item.title ?? ""; font.family: C.Theme.display; font.pixelSize: 24; wrapMode: Text.Wrap }
                C.Label { width: parent.width; text: screen.item.line ?? ""; color: C.Theme.textSoft; wrapMode: Text.Wrap }
                C.Label { visible: text !== ""; width: parent.width; text: screen.item.facts ?? ""; color: C.Theme.textSoft; font.pixelSize: 14 }
                Column {
                    id: free
                    visible: screen.item.kind !== "metron"
                    width: parent.width
                    spacing: 14
                    Rectangle {
                        width: parent.width
                        height: rights.height + 28
                        radius: 10
                        color: "#CC171D44"
                        border { width: 1; color: "#5534D399" }
                        Column {
                            id: rights
                            x: 14; y: 14
                            width: parent.width - 28
                            spacing: 6
                            C.Label { text: "Why you may download it"; color: "#86EFAC"; font.pixelSize: 13; font.weight: Font.DemiBold }
                            C.Label { width: parent.width; text: screen.item.rights ?? ""; wrapMode: Text.Wrap; font.pixelSize: 13; lineHeight: 1.25 }
                            C.Label {
                                visible: screen.item.checked === true
                                width: parent.width; wrapMode: Text.Wrap; font.pixelSize: 12; color: C.Theme.textSoft; lineHeight: 1.25
                                text: "Found by search, not picked by hand. RiftPanel checked that a library or museum scanned it, that every date on it is old enough, and that the Internet Archive doesn't restrict it."
                            }
                            C.Label { width: parent.width; text: screen.item.credit ?? ""; color: C.Theme.textSoft; font.pixelSize: 12 }
                        }
                    }
                    C.Select {
                        visible: (screen.item.languages ?? []).length > 1
                        width: parent.width
                        label: "Language"
                        model: screen.item.languages ?? []
                        current: screen.language
                        onPicked: v => screen.language = v
                    }
                    C.Label { visible: text !== ""; width: parent.width; text: screen.item.problem ?? ""; color: C.Theme.warning; wrapMode: Text.Wrap }
                    // This comic's download, if there is one.
                    readonly property var job: downloads.byKey[(screen.item.key ?? "") + "|" + ((screen.item.languages ?? []).length ? screen.language : "")] ?? null
                    Column {
                        width: parent.width
                        spacing: 8
                        visible: free.job !== null && free.job.state !== "done" && free.job.state !== "failed"
                        C.Label { text: free.job ? ({ queued: "Waiting its turn", downloading: "Downloading", paused: "Paused", waiting: "Waiting for the internet", adding: "Adding to your library" })[free.job.state] ?? "" : ""; color: C.Theme.textSoft; font.pixelSize: 13 }
                        C.ProgressBar { width: parent.width; value: free.job ? free.job.share : 0 }
                        C.AppButton { implicitHeight: 38; text: "Show downloads"; onClicked: screen.downloadsRequested() }
                    }
                    C.AppButton {
                        objectName: "discoverDownload"
                        visible: free.job === null || free.job.state === "failed"
                        primary: true
                        iconName: "archive"
                        text: free.job ? "Try again" : "Download and add to library"
                        onClicked: downloads.add(screen.item.key, screen.item.title + ((screen.item.languages ?? []).length > 1 && screen.language !== "en" ? " (" + screen.language + ")" : ""), (screen.item.languages ?? []).length ? screen.language : "")
                    }
                    C.AppButton {
                        visible: free.job !== null && free.job.state === "done"
                        primary: true
                        text: "In your library. Open it"
                        onClicked: library.select(free.job.comicId)
                    }
                    C.Label { width: parent.width; wrapMode: Text.WrapAnywhere; color: C.Theme.textSoft; font.pixelSize: 12; text: "Saved in " + downloads.folder }
                    C.AppButton { implicitHeight: 36; text: "View the source page"; onClicked: Qt.openUrlExternally(screen.item.link) }
                }
                Column {
                    objectName: "bigPublisher"
                    visible: screen.item.kind === "metron"
                    width: parent.width
                    spacing: 14
                    C.Label { visible: text !== ""; width: parent.width; text: screen.item.creators ?? ""; wrapMode: Text.Wrap; font.pixelSize: 14 }
                    C.Label { visible: text !== ""; width: parent.width; text: screen.item.description ?? ""; wrapMode: Text.Wrap; font.pixelSize: 14; lineHeight: 1.3; maximumLineCount: 12; elide: Text.ElideRight }
                    Rectangle {
                        width: parent.width
                        height: where.height + 28
                        radius: 10
                        color: "#CC171D44"
                        border { width: 1; color: C.Theme.border }
                        Column {
                            id: where
                            x: 14; y: 14
                            width: parent.width - 28
                            spacing: 8
                            C.Label { text: "Where to read it"; font.weight: Font.DemiBold }
                            C.Label { width: parent.width; wrapMode: Text.Wrap; color: C.Theme.textSoft; font.pixelSize: 13; text: "This comic isn't free to share, so RiftPanel can't download it. Read it on the publisher's app or buy it from a shop." }
                            Flow {
                                width: parent.width
                                spacing: 8
                                Repeater {
                                    model: screen.item.where ?? []
                                    C.AppButton {
                                        required property var modelData
                                        required property int index
                                        implicitHeight: 36
                                        primary: index === 0
                                        text: modelData.text
                                        onClicked: Qt.openUrlExternally(modelData.url)
                                    }
                                }
                            }
                        }
                    }
                    C.Label { visible: text !== ""; width: parent.width; text: screen.item.problem ?? ""; color: C.Theme.warning; wrapMode: Text.Wrap }
                    C.Label { width: parent.width; wrapMode: Text.Wrap; color: C.Theme.textSoft; font.pixelSize: 12; text: screen.item.credit ?? "" }
                }
            }
        }
    }
}
