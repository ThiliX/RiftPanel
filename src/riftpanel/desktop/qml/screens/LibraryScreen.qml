import QtQuick
import QtQuick.Controls.Basic
import "../components" as C

// The bookshelf.
Item {
    id: screen
    signal settingsRequested()
    signal archiveRequested()
    signal folderRequested()
    signal homeRequested()
    signal discoverRequested()
    signal serverRequested(string id)
    signal addServerRequested()
    property int awayId: 0   // this comic is still flying back to the shelf
    // Where a comic's cover is on screen, or nothing when it is out of view.
    function cardFor(id) {
        const item = grid.currentItem
        if (!item || item.comicId !== id) return null
        const at = item.mapToItem(null, 0, 0), top = grid.mapToItem(null, 0, 0).y
        if (at.y < top - 12 || at.y + item.width * 0.5 > top + grid.height) return null
        return { source: item.cover, rect: Qt.rect(at.x, at.y, item.width, item.width * 1.5) }
    }

    onVisibleChanged: if (visible) grid.forceActiveFocus()
    // A card is one comic, or a series to look into.
    property int seriesAt: 0
    function openCard(card, index) {
        if (card.books > 1) { seriesAt = index; library.openSeries(card.comicId); grid.currentIndex = 0; appear.restart() }
        else library.select(card.comicId)
    }
    function leaveSeries() { library.leaveSeries(); grid.currentIndex = Math.min(seriesAt, grid.count - 1); appear.restart() }
    NumberAnimation { id: appear; target: grid; property: "opacity"; from: 0; to: 1; duration: C.Theme.still ? 0 : C.Theme.gentle }

    C.NameDialog { id: nameDialog; objectName: "nameDialog" }
    C.ConfirmDialog {
        id: removeCollection
        heading: "Delete this collection?"
        message: "The comics in it stay in your library."
        confirmText: "Delete collection"
        onConfirmed: library.removeCollection(library.collectionId)
    }

    Rectangle {
        id: side
        width: screen.width < 900 ? 190 : 230
        height: parent.height
        color: C.Theme.glass
        Row {
            x: 18; y: 20
            spacing: 10
            Image { source: iconPath + "riftpanel.svg"; sourceSize: Qt.size(30, 30) }
            C.Label { text: "RiftPanel"; font.family: C.Theme.display; font.pixelSize: 20; anchors.verticalCenter: parent.verticalCenter }
        }
        Flickable {
            anchors { fill: parent; topMargin: 72; bottomMargin: 64; leftMargin: 10; rightMargin: 10 }
            contentHeight: list.height
            clip: true
            boundsBehavior: Flickable.StopAtBounds
            Column {
                id: list
                width: parent.width
                spacing: 2
                C.SideItem { objectName: "homeItem"; width: list.width; text: "Home"; onClicked: screen.homeRequested() }
                C.SideItem { objectName: "discoverItem"; width: list.width; text: "Discover free comics"; onClicked: screen.discoverRequested() }
                Repeater {
                    model: [
                        { text: "All comics", value: "all" }, { text: "Recently added", value: "added" },
                        { text: "Recently read", value: "read" }, { text: "Currently reading", value: "reading" },
                        { text: "Completed", value: "completed" }, { text: "Favorites", value: "favorites" }
                    ]
                    C.SideItem {
                        required property var modelData
                        width: list.width
                        text: modelData.text
                        detail: modelData.value === "all" ? library.total : ""
                        active: library.category === modelData.value
                        onClicked: library.category = modelData.value
                    }
                }
                Item {
                    width: parent.width; height: 52
                    C.Label {
                        x: 14
                        anchors { bottom: parent.bottom; bottomMargin: 9 }
                        text: "Your servers"; color: C.Theme.textSoft; font.pixelSize: 13
                    }
                    C.IconButton {
                        objectName: "addServerButton"
                        anchors { right: parent.right; bottom: parent.bottom }
                        iconName: "plus"; hint: "Add your comic server (Komga, Kavita, OPDS)"
                        onClicked: screen.addServerRequested()
                    }
                }
                Repeater {
                    model: servers.servers
                    C.SideItem {
                        required property var modelData
                        width: list.width
                        text: modelData.name
                        detail: modelData.host
                        onClicked: screen.serverRequested(modelData.id)
                    }
                }
                Item {
                    width: parent.width; height: 52
                    C.Label {
                        x: 14
                        anchors { bottom: parent.bottom; bottomMargin: 9 }
                        text: "Collections"; color: C.Theme.textSoft; font.pixelSize: 13
                    }
                    C.IconButton {
                        anchors { right: parent.right; bottom: parent.bottom }
                        iconName: "plus"; hint: "New collection"
                        onClicked: { library.clearNotice(); nameDialog.ask("New collection", "", name => library.addCollection(name)) }
                    }
                }
                Repeater {
                    model: library.collections
                    C.SideItem {
                        required property var modelData
                        width: list.width
                        text: modelData.name
                        detail: modelData.count
                        active: library.category === "collection" && library.collectionId === modelData.id
                        onClicked: library.showCollection(modelData.id)
                    }
                }
            }
        }
        C.SideItem {
            anchors { left: parent.left; right: parent.right; bottom: parent.bottom; margins: 10; bottomMargin: 14 }
            text: "Settings"
            onClicked: screen.settingsRequested()
        }
    }

    Item {
        anchors { left: side.right; right: parent.right; top: parent.top; bottom: parent.bottom; leftMargin: 28; rightMargin: 20 }

        Item {
            id: header
            width: parent.width
            height: 76
            Row {
                anchors { left: parent.left; right: imports.left; rightMargin: 12; verticalCenter: parent.verticalCenter }
                spacing: 4
                clip: true
                C.IconButton {
                    id: seriesBack
                    objectName: "seriesBack"
                    visible: library.inSeries
                    anchors.verticalCenter: parent.verticalCenter
                    iconName: "back"; hint: "Back to all comics (Esc)"
                    onClicked: screen.leaveSeries()
                }
                C.Label {
                    text: library.heading
                    width: Math.min(implicitWidth, parent.width - (tools.visible ? tools.width + 8 : 0) - (seriesBack.visible ? seriesBack.width + 8 : 0))
                    elide: Text.ElideRight
                    font.family: C.Theme.display
                    font.pixelSize: screen.width < 800 ? 20 : 26
                    anchors.verticalCenter: parent.verticalCenter
                }
                Row {
                    id: tools
                    visible: library.category === "collection" && !library.inSeries
                    C.IconButton {
                        iconName: "edit"; hint: "Rename collection"
                        onClicked: {
                            library.clearNotice()
                            const id = library.collectionId
                            nameDialog.ask("Rename collection", library.heading, name => library.renameCollection(id, name))
                        }
                    }
                    C.IconButton { iconName: "trash"; hint: "Delete collection"; onClicked: removeCollection.open() }
                }
            }
            Row {
                id: imports
                anchors { right: parent.right; verticalCenter: parent.verticalCenter }
                spacing: 10
                C.AppButton { visible: screen.width >= 800; iconName: "folder"; text: "Folder"; Accessible.name: "Import folder"; onClicked: screen.folderRequested() }
                C.IconButton { visible: screen.width < 800; width: 44; height: 44; iconName: "folder"; hint: "Import folder"; onClicked: screen.folderRequested() }
                C.AppButton { primary: true; iconName: "archive"; text: "Import"; Accessible.name: "Import CBZ, ZIP, CBR or RAR"; onClicked: screen.archiveRequested() }
            }
        }

        Flow {
            id: filters
            anchors.top: header.bottom
            width: parent.width
            spacing: 10
            Rectangle {
                width: Math.max(180, Math.min(320, filters.width - 380))
                height: 40
                radius: C.Theme.radius
                color: C.Theme.surface
                border.width: search.activeFocus ? 2 : 1
                border.color: search.activeFocus ? C.Theme.accent2 : C.Theme.border
                Image { x: 12; anchors.verticalCenter: parent.verticalCenter; source: iconPath + "search.svg"; sourceSize: Qt.size(18, 18); opacity: 0.7 }
                TextField {
                    id: search
                    objectName: "searchField"
                    anchors { fill: parent; leftMargin: 34 }
                    background: null
                    color: C.Theme.text
                    placeholderText: "Search titles"
                    placeholderTextColor: C.Theme.textSoft
                    font.family: C.Theme.body
                    font.pixelSize: 15
                    selectByMouse: true
                    Accessible.name: "Search titles"
                    onTextEdited: library.search = text
                    Keys.onEscapePressed: { clear(); library.search = ""; grid.forceActiveFocus() }
                    Keys.onDownPressed: grid.forceActiveFocus()
                }
            }
            C.Select {
                label: "Show"
                current: library.status
                model: [{ text: "Any status", value: "any" }, { text: "Not started", value: "unread" }, { text: "Reading", value: "reading" }, { text: "Completed", value: "completed" }]
                onPicked: v => library.status = v
            }
            C.Select {
                visible: !library.inSeries && library.category !== "added" && library.category !== "read"
                label: "Sort by"
                current: library.sort
                model: [{ text: "Title", value: "title" }, { text: "Recently added", value: "added" }, { text: "Recently opened", value: "opened" }, { text: "Progress", value: "progress" }]
                onPicked: v => library.sort = v
            }
        }

        GridView {
            id: grid
            objectName: "comicGrid"
            anchors { left: parent.left; right: parent.right; top: filters.bottom; topMargin: 16; bottom: parent.bottom }
            topMargin: 10
            clip: true
            focus: true
            activeFocusOnTab: true
            readonly property int wanted: ({ small: 136, medium: 176, large: 240 })[appSettings.coverSize]
            readonly property int columns: Math.max(1, Math.floor(width / wanted))
            cellWidth: Math.floor(width / columns)
            readonly property real cardWidth: Math.min(cellWidth - 18, wanted + 14)
            cellHeight: cardWidth * 1.5 + 78
            model: library.model
            boundsBehavior: Flickable.StopAtBounds
            ScrollBar.vertical: ScrollBar { }
            Accessible.role: Accessible.List
            Accessible.name: library.heading
            property real keptY: 0
            property bool keyboard: false   // show the selection frame only for keyboard use
            Connections {
                target: library.model
                function onModelAboutToBeReset() { grid.keptY = grid.contentY }
                function onModelReset() {
                    grid.forceLayout()
                    grid.contentY = Math.max(-grid.topMargin, Math.min(grid.keptY, grid.contentHeight - grid.height))
                }
            }
            delegate: C.ComicCard {
                id: cell
                required property int index
                required property int comicId
                width: grid.cardWidth
                height: grid.cellHeight
                opacity: comicId === screen.awayId ? 0 : 1
                chosen: grid.activeFocus && grid.keyboard && GridView.isCurrentItem
                Accessible.role: Accessible.ListItem
                Accessible.name: title + (books > 1 ? ", series of " + books + " books" : issue ? ", issue " + issue : "") + (favorite ? ", favorite" : "")
                    + (completed ? ", completed" : fraction > 0 ? ", " + Math.round(fraction * 100) + " percent read" : "")
                Accessible.focusable: true
                Accessible.onPressAction: screen.openCard(cell, index)
                TapHandler { onTapped: { grid.currentIndex = cell.index; grid.keyboard = false; screen.openCard(cell, cell.index) } }
            }
            Keys.onPressed: event => {
                if ([Qt.Key_Left, Qt.Key_Right, Qt.Key_Up, Qt.Key_Down].includes(event.key)) keyboard = true
                event.accepted = false
            }
            Keys.onEscapePressed: event => { if (library.inSeries) screen.leaveSeries(); else screen.homeRequested() }
            Keys.onReturnPressed: if (currentItem) screen.openCard(currentItem, currentIndex)
            Keys.onEnterPressed: if (currentItem) screen.openCard(currentItem, currentIndex)
        }
        Column {
            readonly property bool filtered: library.search !== "" || library.status !== "any"
            visible: library.count === 0
            anchors.centerIn: grid
            width: Math.min(grid.width - 40, 380)
            spacing: 8
            C.Label {
                width: parent.width
                horizontalAlignment: Text.AlignHCenter
                text: parent.filtered ? "No matching comics" : "Nothing here yet"
                font.family: C.Theme.display
                font.pixelSize: 22
            }
            C.Label {
                width: parent.width
                horizontalAlignment: Text.AlignHCenter
                wrapMode: Text.WordWrap
                color: C.Theme.textSoft
                text: parent.filtered ? "Try a different search or status."
                    : library.category === "collection" ? "Open a comic's details to add it to this collection."
                    : library.category === "favorites" ? "Use the heart on a comic's page to keep it here."
                    : "Comics appear here as you read them."
            }
        }
    }
}
