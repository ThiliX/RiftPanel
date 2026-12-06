import QtQuick
import QtQuick.Window
import "../components"

// A webtoon: every page one under the other in a single column, read by scrolling.
// Tall pages are shown in slices, because graphics cards can't draw very tall pictures.
ListView {
    id: strip
    property real edge: 56
    property bool following: false   // the reader moved because of scrolling here

    // ---- the column, and zoom: zooming widens the column ----------------------------
    readonly property real base: Math.max(200, Math.min(width - 32, 760))
    property real zoom: 1
    readonly property real maxZoom: Math.max(1, (width - 16) / base)
    readonly property real minZoom: 0.5
    readonly property bool zoomed: zoom > 1.001
    readonly property real column: Math.round(base * zoom)
    function zoomBy(factor) { zoomTo(zoom * factor) }
    function resetZoom() { zoomTo(1) }
    function zoomTo(value) {
        const page = current(), within = withinPage(page)
        zoom = Math.max(minZoom, Math.min(maxZoom, value))
        Qt.callLater(() => { positionViewAtIndex(page, ListView.Beginning); contentY += within * (itemAtIndex(page)?.height ?? 0) })
    }

    // Decoded a little wider than shown, in steps, so small zoom changes reuse the same pictures.
    readonly property int wantedWidth: Math.ceil(column * Screen.devicePixelRatio / 128) * 128
    property int decodeWidth: 0
    onWantedWidthChanged: settle.restart()
    Timer {
        id: settle
        interval: 150
        running: true
        onTriggered: { strip.decodeWidth = strip.wantedWidth; reader.setDecodeWidth(strip.wantedWidth) }
    }

    // ---- where the reader is --------------------------------------------------------------
    readonly property real readLine: height * 0.35   // the page under this line is the one being read
    function current() {
        const at = indexAt(width / 2, contentY + readLine)
        return at >= 0 ? at : Math.max(0, reader.spreadIndex)
    }
    function withinPage(page) {
        const item = itemAtIndex(page)
        return item ? (contentY - item.y) / Math.max(1, item.height) : 0
    }
    function report() {
        if (!reader.isOpen || count === 0) return
        const page = atYEnd ? count - 1 : current()
        if (page !== reader.spreadIndex) {
            following = true
            reader.goToSpread(page)
            following = false
        }
    }
    onContentYChanged: report()
    function goTo(page) {
        scroller.stop()
        positionViewAtIndex(Math.max(0, Math.min(count - 1, page)), ListView.Beginning)
    }
    function step(pages) { goTo(current() + pages) }
    function scrollBy(pixels) {
        const to = Math.max(originY, Math.min(contentY + pixels, originY + contentHeight - height))
        scroller.stop()
        scroller.from = contentY
        scroller.to = to
        scroller.start()
    }
    NumberAnimation { id: scroller; target: strip; property: "contentY"; duration: Theme.still ? 0 : 220; easing.type: Easing.OutCubic }
    Connections {
        target: reader
        function onSpreadIndexChanged() { if (!strip.following && strip.visible) strip.goTo(reader.spreadIndex) }
    }
    onCountChanged: if (count > 0) Qt.callLater(() => goTo(reader.spreadIndex))
    onVisibleChanged: if (visible && count > 0) Qt.callLater(() => goTo(reader.spreadIndex))

    clip: true
    model: visible && reader.isOpen ? reader.pageCount : 0
    spacing: 0
    cacheBuffer: Math.max(0, height * 2)   // the next pages are ready before they scroll in
    reuseItems: false
    boundsBehavior: Flickable.StopAtBounds
    flickDeceleration: 2200
    maximumFlickVelocity: 6000
    keyNavigationEnabled: false
    topMargin: edge
    bottomMargin: edge

    // Ctrl and the wheel zooms; the wheel alone scrolls, as on any long page.
    WheelHandler {
        acceptedModifiers: Qt.ControlModifier
        onWheel: event => strip.zoomBy(event.angleDelta.y > 0 ? 1.1 : 1 / 1.1)
    }

    delegate: Item {
        id: cell
        required property int index
        width: strip.width
        height: Math.max(40, Math.round(strip.column / reader.aspectOf(index)))
        Accessible.role: Accessible.Graphic
        Accessible.name: "Page " + (index + 1)
        Rectangle {   // while the picture loads
            x: (cell.width - strip.column) / 2
            width: strip.column; height: cell.height
            color: Theme.surface
            Label {
                anchors.centerIn: parent
                visible: parts.loading
                text: "Page " + (cell.index + 1)
                color: Theme.textSoft
            }
        }
        Column {
            id: parts
            property bool loading: false
            readonly property var shares: strip.decodeWidth > 0 && reader.session ? reader.slicesOf(cell.index, strip.decodeWidth) : []
            readonly property real each: shares.length ? Math.round(cell.height * shares[0]) : cell.height
            x: (cell.width - strip.column) / 2
            width: strip.column
            Repeater {
                id: slices
                model: parts.shares
                Image {
                    required property real modelData
                    required property int index
                    width: strip.column
                    // Whole pixels, the last slice taking what's left, so no seam shows between slices.
                    height: index === parts.shares.length - 1 ? cell.height - parts.each * index : parts.each
                    source: "image://riftpanel/strip/" + reader.session + "/" + cell.index + "/" + index + "/" + strip.decodeWidth
                    asynchronous: true
                    cache: false
                    retainWhileLoading: true
                    smooth: true
                    fillMode: Image.Stretch
                    onStatusChanged: parts.loading = status === Image.Loading
                }
            }
        }
    }
}
