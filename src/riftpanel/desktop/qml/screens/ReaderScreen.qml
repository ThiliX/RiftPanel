import QtQuick
import "../components"
import "../effects"

FocusScope {
    id: screen
    readonly property alias turning: bookView.turning
    readonly property bool zoomed: view.zoomed
    readonly property var view: reader.webtoon ? webtoon : bookView   // what zoom acts on
    readonly property bool opensToSpread: !reader.singlePage && reader.pageAt(reader.spreadIndex, "left") >= 0
                                          && reader.pageAt(reader.spreadIndex, "right") >= 0
    // Where the closed book sits: beside the spine, or in the middle for one page.
    function bookRect(spread) {
        const w = bookView.pageWidth, h = bookView.pageHeight
        const x = !spread ? (width - w) / 2 : reader.rightToLeft ? width / 2 - w : width / 2
        return Qt.rect(x, (height - h) / 2, w, h)
    }
    // Where the book was, kept after the comic closes.
    property var lastLayout: ({ spread: false, atCover: true, rect: Qt.rect(0, 0, 0, 0), rtl: false })
    function showPagesIn(flight) {
        const left = reader.pageAt(reader.spreadIndex, "left"), right = reader.pageAt(reader.spreadIndex, "right")
        const spread = opensToSpread
        lastLayout = { spread: spread, atCover: !spread && Math.max(left, right) === 0,
                       rect: bookRect(spread), rtl: reader.rightToLeft }
        flight.setPages(left, right, reader.session, bookView.decodeHeight || bookView.wantedDecode)
    }
    property bool isFullScreen: false
    property bool pinnedHidden: false
    signal settingsRequested()
    signal fullScreenRequested()
    signal closeRequested()

    // Controls fade while you read and return when the mouse moves.
    property bool awake: true
    readonly property bool controlsShown: awake && !pinnedHidden
    function wake() { awake = true; sleep.restart() }
    Timer {
        id: sleep
        interval: 2600
        onTriggered: barHover.hovered || footerHover.hovered || zoomHover.hovered || marks.opened ? restart() : screen.awake = false
    }

    Rectangle {
        anchors.fill: parent
        gradient: Gradient {
            GradientStop { position: 0; color: "#66060716" }
            GradientStop { position: 0.5; color: "#A6060716" }
            GradientStop { position: 1; color: "#CC05070F" }
        }
    }

    BookView {
        id: bookView
        objectName: "bookView"
        anchors.fill: parent
        visible: !reader.webtoon
        edge: screen.isFullScreen ? 20 : 56
    }
    WebtoonView {
        id: webtoon
        objectName: "webtoonView"
        anchors.fill: parent
        visible: reader.webtoon
        edge: screen.isFullScreen ? 0 : 56
    }
    HoverHandler { onPointChanged: screen.wake() }

    // Keeps controls readable when a zoomed page reaches under them.
    Rectangle {
        visible: opacity > 0
        opacity: screen.controlsShown && (screen.zoomed || reader.webtoon) ? 1 : 0
        Behavior on opacity { NumberAnimation { duration: 220 } }
        width: parent.width; height: 56
        color: "#E6060716"
    }
    Rectangle {
        visible: opacity > 0
        opacity: screen.controlsShown && (screen.zoomed || reader.webtoon) ? 1 : 0
        Behavior on opacity { NumberAnimation { duration: 220 } }
        anchors.bottom: parent.bottom
        width: parent.width; height: 60
        color: "#E6060716"
    }
    Item {
        id: bar
        HoverHandler { id: barHover }
        width: parent.width; height: 56
        opacity: screen.controlsShown ? 1 : 0
        visible: opacity > 0
        Behavior on opacity { NumberAnimation { duration: 220 } }
        IconButton { x: 12; anchors.verticalCenter: parent.verticalCenter; iconName: "back"; hint: "Close comic"; onClicked: screen.closeRequested() }
        Label {
            anchors.centerIn: parent
            width: parent.width - 2 * (tools.width + 24)
            horizontalAlignment: Text.AlignHCenter
            elide: Text.ElideRight
            text: reader.title
            color: Theme.textSoft
        }
        Row {
            id: tools
            anchors { right: parent.right; rightMargin: 12; verticalCenter: parent.verticalCenter }
            spacing: 4
            IconButton {
                iconName: bookmarks.here ? "bookmark_full" : "bookmark"
                hint: bookmarks.here ? "Remove bookmark (B)" : "Add bookmark (B)"
                onClicked: screen.toggleBookmark()
            }
            IconButton { iconName: "list"; hint: "Bookmarks"; onClicked: marks.open() }
            IconButton {
                iconName: appSettings.soundEnabled ? "sound" : "mute"
                hint: appSettings.soundEnabled ? "Turn sound off" : "Turn sound on"
                onClicked: appSettings.soundEnabled = !appSettings.soundEnabled
            }
            IconButton { iconName: "settings"; hint: "Settings"; onClicked: screen.settingsRequested() }
            IconButton { iconName: "fullscreen"; hint: screen.isFullScreen ? "Leave full screen (F)" : "Full screen (F)"; onClicked: screen.fullScreenRequested() }
        }
    }

    Row {
        HoverHandler { id: zoomHover }
        anchors { right: parent.right; rightMargin: 12; bottom: parent.bottom; bottomMargin: 8 }
        opacity: screen.controlsShown ? 1 : 0
        visible: opacity > 0
        Behavior on opacity { NumberAnimation { duration: 220 } }
        IconButton { iconName: "minus"; hint: "Zoom out (-)"; enabled: reader.webtoon ? webtoon.zoom > webtoon.minZoom : bookView.zoomed; onClicked: screen.view.zoomBy(1 / 1.25) }
        AppButton {
            visible: Math.abs(screen.view.zoom - 1) > 0.001
            implicitWidth: 64; implicitHeight: 40
            text: Math.round(screen.view.zoom * 100) + "%"
            Accessible.name: "Reset zoom"
            onClicked: screen.view.resetZoom()
        }
        IconButton { iconName: "plus"; hint: "Zoom in (+)"; enabled: screen.view.zoom < screen.view.maxZoom - 0.001; onClicked: screen.view.zoomBy(1.25) }
    }
    BookmarksPanel {
        id: marks
        objectName: "bookmarksPanel"
        onClosed: if (reader.isOpen) screen.forceActiveFocus()
        onPagePicked: page => { screen.goToPage(page); close() }
    }
    function toggleBookmark() { sounds.play("bookmark"); bookmarks.toggle(); wake() }
    function goToPage(page) { if (!reader.webtoon) bookView.cancelTurn(); reader.goToPage(page) }
    // The footer's arrows and the side keys: a page turn, or the next page of a webtoon.
    function side(left) {
        if (!reader.webtoon) bookView.turnSide(left)
        else webtoon.step(left ? -1 : 1)
    }

    Row {
        id: footer
        HoverHandler { id: footerHover }
        anchors { bottom: parent.bottom; bottomMargin: 8; horizontalCenter: parent.horizontalCenter }
        spacing: 12
        opacity: screen.controlsShown ? 1 : 0
        visible: opacity > 0
        Behavior on opacity { NumberAnimation { duration: 220 } }
        readonly property bool atStart: reader.spreadIndex <= 0
        readonly property bool atEnd: reader.spreadIndex >= reader.spreadCount - 1
        IconButton {
            iconName: "left"
            hint: reader.rightToLeft ? "Next page" : "Previous page"
            enabled: reader.rightToLeft ? !footer.atEnd : !footer.atStart
            onClicked: screen.side(true)
        }
        Column {
            anchors.verticalCenter: parent.verticalCenter
            spacing: 6
            Label { width: 160; horizontalAlignment: Text.AlignHCenter; text: reader.pageLabel; Accessible.name: "Page " + reader.pageLabel.replace("/", "of"); font.pixelSize: 13 }
            Rectangle {
                width: 160; height: 3; radius: 2; color: Theme.surface
                Rectangle {
                    height: 3; radius: 2; color: Theme.accent
                    width: parent.width * (reader.spreadCount > 1 ? reader.spreadIndex / (reader.spreadCount - 1) : 1)
                    x: reader.rightToLeft ? parent.width - width : 0
                    Behavior on width { NumberAnimation { duration: 250 } }
                }
            }
        }
        IconButton {
            iconName: "right"
            hint: reader.rightToLeft ? "Previous page" : "Next page"
            enabled: reader.rightToLeft ? !footer.atStart : !footer.atEnd
            onClicked: screen.side(false)
        }
    }

    Keys.onPressed: event => {
        if (event.modifiers & Qt.AltModifier) return
        const zoomKeys = [Qt.Key_Plus, Qt.Key_Equal, Qt.Key_Minus, Qt.Key_0]
        if (event.modifiers & Qt.ControlModifier && !zoomKeys.includes(event.key)) return
        event.accepted = true
        if (reader.webtoon) {   // a long page: the keys scroll it
            switch (event.key) {
            case Qt.Key_Down: webtoon.scrollBy(height * 0.2); return
            case Qt.Key_Up: webtoon.scrollBy(-height * 0.2); return
            case Qt.Key_Space: webtoon.scrollBy(event.modifiers & Qt.ShiftModifier ? -height * 0.85 : height * 0.85); return
            case Qt.Key_PageDown: webtoon.scrollBy(height * 0.85); return
            case Qt.Key_PageUp: webtoon.scrollBy(-height * 0.85); return
            }
        }
        switch (event.key) {
        case Qt.Key_Right: screen.side(false); break
        case Qt.Key_Left: screen.side(true); break
        case Qt.Key_Home: screen.goToPage(0); break
        case Qt.Key_End: screen.goToPage(reader.pageCount - 1); break
        case Qt.Key_Up: bookView.panTo(bookView.panX, bookView.panY + height * 0.2); break
        case Qt.Key_Down: bookView.panTo(bookView.panX, bookView.panY - height * 0.2); break
        case Qt.Key_Plus:
        case Qt.Key_Equal: screen.view.zoomBy(1.25); screen.wake(); break
        case Qt.Key_Minus: screen.view.zoomBy(1 / 1.25); screen.wake(); break
        case Qt.Key_0: screen.view.resetZoom(); screen.wake(); break
        case Qt.Key_B: if (!event.isAutoRepeat) screen.toggleBookmark(); break
        case Qt.Key_F: if (!event.isAutoRepeat) screen.fullScreenRequested(); break
        case Qt.Key_H: screen.pinnedHidden = !screen.pinnedHidden; screen.wake(); break
        case Qt.Key_Escape: screen.isFullScreen ? screen.fullScreenRequested() : screen.closeRequested(); break
        default: event.accepted = false
        }
    }
}
