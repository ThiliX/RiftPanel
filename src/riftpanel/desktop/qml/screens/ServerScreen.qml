import QtQuick
import QtQuick.Controls.Basic
import "../components" as C

// Browse one of your own comic servers, and download books from it.
FocusScope {
    id: screen
    signal backRequested()
    signal downloadsRequested()
    readonly property var item: servers.detail
    readonly property bool open: item.title !== undefined

    onVisibleChanged: if (visible) grid.forceActiveFocus()
    Keys.onEscapePressed: open ? servers.choose(-1) : servers.depth > 1 ? servers.back() : screen.backRequested()

    Rectangle { anchors.fill: parent; color: "#80060716" }
    C.ConfirmDialog {
        id: removeServer
        heading: "Remove this server?"
        message: "RiftPanel forgets its address and password. Comics you downloaded from it stay in your library."
        confirmText: "Remove server"
        onConfirmed: { servers.remove(servers.current); screen.backRequested() }
    }

    Item {
        id: header
        x: 24; width: parent.width - 48; height: 128
        Row {
            y: 18
            spacing: 6
            C.IconButton {
                objectName: "serverBack"
                anchors.verticalCenter: parent.verticalCenter
                iconName: "back"; hint: servers.depth > 1 ? "Back" : "Back to library (Esc)"
                onClicked: servers.depth > 1 ? servers.back() : screen.backRequested()
            }
            Column {
                anchors.verticalCenter: parent.verticalCenter
                C.Label { text: servers.currentName; font.family: C.Theme.display; font.pixelSize: 28 }
                C.Label { text: servers.depth > 1 ? servers.title : "Your comic server"; color: C.Theme.textSoft; font.pixelSize: 14 }
            }
        }
        Row {
            anchors { right: parent.right; top: parent.top; topMargin: 20 }
            spacing: 8
            C.AppButton { iconName: "archive"; text: downloads.active > 0 ? "Downloads (" + downloads.active + ")" : "Downloads"; onClicked: screen.downloadsRequested() }
            C.AppButton { iconName: "trash"; text: "Remove server"; onClicked: removeServer.open() }
        }
        Rectangle {
            visible: servers.canSearch
            y: 82
            width: Math.min(360, header.width - 200); height: 40
            radius: C.Theme.radius
            color: C.Theme.surface
            border.width: search.activeFocus ? 2 : 1
            border.color: search.activeFocus ? C.Theme.accent2 : C.Theme.border
            Image { x: 12; anchors.verticalCenter: parent.verticalCenter; source: iconPath + "search.svg"; sourceSize: Qt.size(18, 18); opacity: 0.7 }
            TextField {
                id: search
                anchors { fill: parent; leftMargin: 34 }
                background: null
                color: C.Theme.text
                placeholderText: "Search this server, then press Enter"
                placeholderTextColor: C.Theme.textSoft
                font.pixelSize: 15
                selectByMouse: true
                Accessible.name: "Search this server"
                onAccepted: if (text.trim() !== "") servers.search(text)
            }
        }
    }

    C.Label {
        visible: servers.state === "loading" && servers.depth === 0
        anchors.centerIn: parent
        text: "Opening your server…"
        color: C.Theme.textSoft
    }
    Column {
        visible: servers.state === "failed"
        anchors.centerIn: parent
        width: Math.min(parent.width - 64, 440)
        spacing: 12
        C.Label { width: parent.width; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.Wrap; color: C.Theme.warning; text: servers.error }
        C.AppButton { anchors.horizontalCenter: parent.horizontalCenter; text: "Try again"; onClicked: servers.openServer(servers.current) }
    }

    GridView {
        id: grid
        objectName: "serverGrid"
        visible: servers.depth > 0
        anchors { left: parent.left; right: panel.left; top: header.bottom; bottom: parent.bottom; leftMargin: 24; rightMargin: 8; bottomMargin: more.visible ? 40 : 8 }
        clip: true
        focus: true
        model: servers.entries
        readonly property int columns: Math.max(1, Math.floor(width / 176))
        cellWidth: Math.floor(width / columns)
        cellHeight: (cellWidth - 18) * 1.5 + 64
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: ScrollBar { }
        onAtYEndChanged: if (atYEnd && servers.hasMore) servers.more()
        delegate: Item {
            id: card
            required property var modelData
            width: grid.cellWidth; height: grid.cellHeight
            Accessible.role: Accessible.Button
            Accessible.name: modelData.title + (modelData.folder ? ", folder" : "")
            Rectangle {
                id: frame
                width: parent.width - 18; height: width * 1.5
                radius: 6
                color: card.modelData.folder ? "#CC171D44" : C.Theme.panel
                y: over.hovered && !C.Theme.still ? -4 : 0
                Behavior on y { NumberAnimation { duration: C.Theme.quick } }
                Image {
                    visible: card.modelData.folder
                    anchors.centerIn: parent
                    source: iconPath + "folder.svg"; sourceSize: Qt.size(64, 64)
                    opacity: 0.8
                }
                C.Label {
                    visible: !card.modelData.folder && art.status !== Image.Ready
                    anchors { fill: parent; margins: 12 }
                    text: card.modelData.title
                    color: C.Theme.textSoft
                    wrapMode: Text.Wrap; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
                }
                Image {
                    id: art
                    visible: !card.modelData.folder
                    anchors.fill: parent
                    asynchronous: true; mipmap: true; clip: true
                    fillMode: Image.PreserveAspectCrop
                    source: card.modelData.cover
                }
                Rectangle {
                    visible: card.modelData.kind !== "" && !card.modelData.readable
                    anchors { left: parent.left; bottom: parent.bottom; margins: 8 }
                    width: kind.implicitWidth + 12; height: 20; radius: 10
                    color: "#E6060716"
                    C.Label { id: kind; anchors.centerIn: parent; text: card.modelData.kind; font.pixelSize: 11 }
                }
                Rectangle { anchors.fill: parent; radius: 6; color: "transparent"; border.width: 1; border.color: over.hovered ? C.Theme.accent2 : "#33FFFFFF" }
            }
            Column {
                anchors { top: frame.bottom; topMargin: 8; left: parent.left; right: parent.right; rightMargin: 18 }
                spacing: 2
                C.Label { width: parent.width; text: card.modelData.title; font.pixelSize: 14; font.weight: Font.DemiBold; elide: Text.ElideRight }
                C.Label { visible: text !== ""; width: parent.width; text: card.modelData.author; color: C.Theme.textSoft; font.pixelSize: 13; elide: Text.ElideRight }
            }
            HoverHandler { id: over; cursorShape: Qt.PointingHandCursor }
            TapHandler { onTapped: card.modelData.folder ? servers.openFolder(card.modelData.index) : servers.choose(card.modelData.index) }
        }
    }
    C.Label {
        visible: grid.visible && grid.count === 0 && servers.state === "ready"
        anchors.centerIn: grid
        text: "Nothing here."
        color: C.Theme.textSoft
    }
    C.Label {
        id: more
        anchors { left: parent.left; bottom: parent.bottom; margins: 24; bottomMargin: 12 }
        visible: servers.depth > 0 && (servers.state === "loading" || servers.error !== "")
        text: servers.state === "loading" ? "Loading…" : servers.error
        color: servers.error !== "" && servers.state !== "loading" ? C.Theme.warning : C.Theme.textSoft
    }

    Rectangle {
        id: panel
        anchors { right: parent.right; top: parent.top; bottom: parent.bottom }
        width: screen.open ? Math.min(400, screen.width * 0.42) : 0
        Behavior on width { NumberAnimation { duration: C.Theme.gentle; easing.type: Easing.OutCubic } }
        color: C.Theme.glass
        clip: true
        Rectangle { width: 1; height: parent.height; color: C.Theme.border }
        Flickable {
            anchors.fill: parent
            contentHeight: info.height + 48
            boundsBehavior: Flickable.StopAtBounds
            Column {
                id: info
                x: 24; y: 18
                width: Math.max(260, panel.width - 48)
                spacing: 14
                readonly property var job: downloads.byKey[screen.item.key ?? ""] ?? null
                C.IconButton { anchors.right: parent.right; iconName: "close"; hint: "Close"; onClicked: servers.choose(-1) }
                Rectangle {
                    anchors.horizontalCenter: parent.horizontalCenter
                    width: Math.min(parent.width, 220); height: width * 1.5
                    radius: 6
                    color: C.Theme.panel
                    Image { anchors.fill: parent; asynchronous: true; mipmap: true; clip: true; fillMode: Image.PreserveAspectCrop; source: screen.item.cover ?? "" }
                }
                C.Label { width: parent.width; text: screen.item.title ?? ""; font.family: C.Theme.display; font.pixelSize: 22; wrapMode: Text.Wrap }
                C.Label { visible: text !== ""; width: parent.width; text: screen.item.author ?? ""; color: C.Theme.textSoft; wrapMode: Text.Wrap }
                C.Label { visible: text !== ""; width: parent.width; text: screen.item.facts ?? ""; color: C.Theme.textSoft; font.pixelSize: 14 }
                C.Label { visible: text !== ""; width: parent.width; text: screen.item.summary ?? ""; wrapMode: Text.Wrap; font.pixelSize: 14; maximumLineCount: 12; elide: Text.ElideRight }
                C.Label {
                    visible: !(screen.item.readable ?? true)
                    width: parent.width; wrapMode: Text.Wrap; color: C.Theme.warning
                    text: "RiftPanel can't open " + (screen.item.kind ?? "") + " files yet. CBZ and ZIP files work."
                }
                Column {
                    width: parent.width
                    spacing: 8
                    visible: info.job !== null && info.job.state !== "done" && info.job.state !== "failed"
                    C.ProgressBar { width: parent.width; value: info.job ? info.job.share : 0 }
                    C.AppButton { implicitHeight: 38; text: "Show downloads"; onClicked: screen.downloadsRequested() }
                }
                C.AppButton {
                    objectName: "serverDownload"
                    visible: (screen.item.readable ?? false) && (info.job === null || info.job.state === "failed")
                    primary: true
                    iconName: "archive"
                    text: info.job ? "Try again" : "Download and add to library"
                    onClicked: servers.download()
                }
                C.AppButton {
                    visible: info.job !== null && info.job.state === "done"
                    primary: true
                    text: "In your library. Open it"
                    onClicked: library.select(info.job.comicId)
                }
            }
        }
    }
}
