import QtQuick
import QtQuick.Controls.Basic as Basic

// Page thumbnails that can be dragged into a new order.
FocusScope {
    id: root
    required property var organizer
    required property int session
    readonly property bool dragging: mouse.dragging

    function reveal() { grid.positionViewAtIndex(organizer.selected, GridView.Contain) }
    function moveSelected(target) { organizer.move(organizer.selected, target); reveal() }

    Connections {
        target: root.organizer.model
        property real keptY: 0
        // Undo and reset rebuild the list; stay where the user was looking.
        function onModelAboutToBeReset() { keptY = grid.contentY }
        function onModelReset() { grid.forceLayout(); grid.contentY = Math.max(0, Math.min(keptY, grid.contentHeight - grid.height)) }
    }

    GridView {
        id: grid
        objectName: "pageGrid"
        anchors.fill: parent
        anchors.rightMargin: 14
        focus: true
        activeFocusOnTab: true
        clip: true
        readonly property int columns: Math.max(1, Math.floor(width / (width < 400 ? 110 : 150)))
        cellWidth: Math.floor(width / columns)
        cellHeight: 246
        model: root.organizer.model
        boundsBehavior: Flickable.StopAtBounds
        Basic.ScrollBar.vertical: Basic.ScrollBar { parent: root; x: root.width - width; height: root.height }
        move: Transition { NumberAnimation { properties: "x,y"; duration: 160; easing.type: Easing.OutQuad } }
        displaced: Transition { NumberAnimation { properties: "x,y"; duration: 160; easing.type: Easing.OutQuad } }
        Accessible.role: Accessible.List
        Accessible.name: "Pages in reading order"

        delegate: Item {
            id: cell
            required property int index
            required property int source
            required property string name
            required property int turn
            required property bool isCover
            readonly property bool chosen: index === root.organizer.selected
            width: grid.cellWidth; height: grid.cellHeight
            opacity: mouse.dragging && mouse.from === index ? 0.3 : 1
            Accessible.role: Accessible.ListItem
            Accessible.name: "Page " + (index + 1) + ", " + name + (isCover ? ", cover" : "")

            Column {
                x: 4; y: 4
                width: parent.width - 14
                spacing: 6
                Rectangle {
                    width: parent.width; height: 204
                    radius: 6
                    color: Theme.panel
                    border.width: cell.chosen ? 3 : 1
                    border.color: cell.chosen ? (grid.activeFocus ? Theme.accent2 : Theme.accent) : Theme.border
                    Image {
                        id: thumb
                        anchors.fill: parent
                        anchors.margins: 6
                        asynchronous: true
                        fillMode: Image.PreserveAspectFit
                        source: root.session ? "image://riftpanel/thumb/" + root.session + "/" + cell.source + "/" + cell.turn : ""
                    }
                    Label {
                        anchors.centerIn: parent
                        visible: thumb.status === Image.Error
                        text: "No preview"; color: Theme.textSoft; font.pixelSize: 13
                    }
                    Rectangle {
                        visible: cell.isCover
                        anchors { right: parent.right; top: parent.top; margins: 8 }
                        width: coverLabel.width + 14; height: 22; radius: 4
                        color: Theme.accentStrong
                        Label { id: coverLabel; anchors.centerIn: parent; text: "Cover"; font.pixelSize: 12; font.weight: Font.DemiBold }
                    }
                }
                Row {
                    width: parent.width
                    spacing: 8
                    Label { id: number; text: cell.index + 1; font.pixelSize: 13; font.weight: Font.DemiBold }
                    Label { text: cell.name; width: parent.width - number.width - 8; elide: Text.ElideMiddle; color: Theme.textSoft; font.pixelSize: 13 }
                }
            }
        }

        Keys.onPressed: event => {
            const o = root.organizer, at = o.selected
            const step = { [Qt.Key_Left]: -1, [Qt.Key_Right]: 1, [Qt.Key_Up]: -columns, [Qt.Key_Down]: columns }[event.key]
            event.accepted = true
            if (step !== undefined) {
                if (event.modifiers & Qt.ControlModifier) root.moveSelected(Math.max(0, Math.min(at + step, o.count - 1)))
                else { if (at + step >= 0 && at + step < o.count) o.selected = at + step; root.reveal() }
            } else if (event.key === Qt.Key_Delete) o.remove(at)
            else if (event.key === Qt.Key_R && !event.modifiers) o.rotate(at)
            else if (event.key === Qt.Key_C && !event.modifiers) o.setCover(at)
            else if (event.matches(StandardKey.Undo)) o.undo()
            else event.accepted = false
        }
    }

    MouseArea {
        id: mouse
        anchors.fill: grid
        property bool dragging: false
        property int from: -1
        property int gap: -1        // the dragged page would go before this one
        property point start

        function cellAt(x, y) { return grid.indexAt(x + grid.contentX, y + grid.contentY) }
        function updateGap() {
            const column = Math.max(0, Math.min(grid.columns - 1, Math.floor(mouseX / grid.cellWidth)))
            const row = Math.max(0, Math.floor((mouseY + grid.contentY) / grid.cellHeight))
            const after = mouseX > (column + 0.5) * grid.cellWidth ? 1 : 0
            gap = Math.min(root.organizer.count, row * grid.columns + column + after)
        }
        onPressed: event => {
            grid.forceActiveFocus()
            from = cellAt(event.x, event.y)
            start = Qt.point(event.x, event.y)
            if (from >= 0) root.organizer.selected = from
        }
        onPositionChanged: event => {
            if (from < 0) return
            if (!dragging && Math.hypot(event.x - start.x, event.y - start.y) < 10) return
            dragging = true
            updateGap()
        }
        onReleased: {
            if (dragging) root.organizer.move(from, gap > from ? gap - 1 : gap)
            stop()
        }
        onCanceled: stop()
        function stop() { dragging = false; from = -1; gap = -1 }
        cursorShape: dragging ? Qt.ClosedHandCursor : Qt.ArrowCursor

        // Dragging near the top or bottom scrolls long comics.
        Timer {
            running: mouse.dragging
            interval: 16
            repeat: true
            onTriggered: {
                const zone = 60
                let speed = 0
                if (mouse.mouseY < zone) speed = -(zone - mouse.mouseY) / 4
                else if (mouse.mouseY > grid.height - zone) speed = (mouse.mouseY - grid.height + zone) / 4
                if (!speed) return
                grid.contentY = Math.max(0, Math.min(Math.max(0, grid.contentHeight - grid.height), grid.contentY + speed))
                mouse.updateGap()
            }
        }
    }

    // Where the page will land.
    Rectangle {
        visible: mouse.dragging
        // After the last cell of a row the marker stays on that row's right side.
        readonly property bool rowEnd: mouse.gap > 0 && mouse.gap % grid.columns === 0
                                       && mouse.mouseX > grid.width / 2
        readonly property int slot: rowEnd ? mouse.gap - 1 : mouse.gap
        x: (slot % grid.columns + (rowEnd ? 1 : 0)) * grid.cellWidth - 3
        y: Math.floor(slot / grid.columns) * grid.cellHeight - grid.contentY + 4
        width: 4; height: 204; radius: 2
        color: Theme.accent2
    }
    Image {
        visible: mouse.dragging
        x: mouse.mouseX - width / 2; y: mouse.mouseY - height / 2
        width: 96; height: 140
        fillMode: Image.PreserveAspectFit
        opacity: 0.9
        source: mouse.dragging ? "image://riftpanel/thumb/" + root.session + "/" + root.organizer.selectedSource + "/" + root.organizer.selectedTurn : ""
    }
}
