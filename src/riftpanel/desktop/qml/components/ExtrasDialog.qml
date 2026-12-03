import QtQuick
import QtQuick.Controls.Basic as Basic

// Pages that may not belong to the story. Ticked ones are left out.
Basic.Popup {
    id: dialog
    required property int session
    parent: Basic.Overlay.overlay
    anchors.centerIn: parent
    width: Math.min(940, parent ? parent.width - 48 : 940)
    height: Math.min(700, parent ? parent.height - 48 : 700)
    modal: true
    focus: true
    padding: 24
    enter: Transition {
        NumberAnimation { property: "opacity"; from: 0; to: 1; duration: Theme.quick }
        NumberAnimation { property: "scale"; from: 0.94; to: 1; duration: Theme.gentle; easing.type: Easing.OutCubic }
    }
    exit: Transition { NumberAnimation { property: "opacity"; to: 0; duration: Theme.quick } }
    Basic.Overlay.modal: Rectangle { color: "#99000000" }
    background: Rectangle { color: Theme.panel; radius: 12; border.color: Theme.border }
    onOpened: { grid.keptY = 0; grid.positionViewAtBeginning(); grid.forceActiveFocus() }

    contentItem: Item {
        Label { id: heading; text: "Pages that may not belong"; font.family: Theme.display; font.pixelSize: 22 }
        Label {
            id: help
            anchors { top: heading.bottom; topMargin: 6 }
            width: parent.width
            wrapMode: Text.WordWrap
            color: Theme.textSoft
            text: "Ticked pages will be left out of the book. Click a page to keep it. Your files are not changed."
        }
        GridView {
            id: grid
            objectName: "extrasGrid"
            anchors { top: help.bottom; topMargin: 14; left: parent.left; right: parent.right; bottom: buttons.top; bottomMargin: 14 }
            clip: true
            boundsBehavior: Flickable.StopAtBounds
            Basic.ScrollBar.vertical: Basic.ScrollBar { }
            readonly property int columns: Math.max(2, Math.floor((width - 14) / 160))
            property real keptY: 0
            cellWidth: Math.floor((width - 14) / columns)
            cellHeight: 262
            model: extras.count
            Keys.onSpacePressed: if (currentItem) extras.toggle(currentItem.page.source)
            delegate: Item {
                id: cell
                required property int index
                readonly property var page: extras.pages[index] ?? ({ source: -1, turn: 0, number: 0, reason: "", chosen: false })
                width: grid.cellWidth; height: grid.cellHeight
                Accessible.role: Accessible.CheckBox
                Accessible.name: "Page " + page.number + ", " + page.reason
                Accessible.checkable: true
                Accessible.checked: page.chosen
                Accessible.onPressAction: extras.toggle(page.source)
                Rectangle {
                    id: frame
                    x: 4; y: 4
                    width: parent.width - 12; height: 204
                    radius: 6
                    color: Theme.surface
                    border.width: cell.page.chosen || (grid.activeFocus && grid.currentIndex === cell.index) ? 2 : 1
                    border.color: grid.activeFocus && grid.currentIndex === cell.index ? Theme.accent2
                        : cell.page.chosen ? Theme.accent : Theme.border
                    Image {
                        anchors { fill: parent; margins: 6 }
                        asynchronous: true
                        fillMode: Image.PreserveAspectFit
                        opacity: cell.page.chosen ? 1 : 0.4
                        source: dialog.session && cell.page.source >= 0
                            ? "image://riftpanel/thumb/" + dialog.session + "/" + cell.page.source + "/" + cell.page.turn : ""
                    }
                    Rectangle {
                        anchors { right: parent.right; top: parent.top; margins: 8 }
                        width: 26; height: 26; radius: 6
                        color: cell.page.chosen ? Theme.accentStrong : "#AA060716"
                        border.color: Theme.border
                        Image { anchors.centerIn: parent; visible: cell.page.chosen; source: iconPath + "check.svg"; sourceSize: Qt.size(18, 18) }
                    }
                }
                Label { x: 8; anchors.top: frame.bottom; anchors.topMargin: 6; text: "Page " + cell.page.number; font.pixelSize: 13 }
                Label { x: 8; anchors.top: frame.bottom; anchors.topMargin: 24; width: frame.width - 8; text: cell.page.reason; color: Theme.textSoft; font.pixelSize: 12; elide: Text.ElideRight }
                HoverHandler { cursorShape: Qt.PointingHandCursor }
                TapHandler { onTapped: { grid.currentIndex = cell.index; extras.toggle(cell.page.source) } }
            }
        }
        Row {
            id: buttons
            anchors { right: parent.right; bottom: parent.bottom }
            spacing: 10
            AppButton { text: "Cancel"; onClicked: dialog.close() }
            AppButton {
                objectName: "leaveOutButton"
                primary: true
                enabled: extras.chosen > 0
                text: "Leave out " + extras.chosen + (extras.chosen === 1 ? " page" : " pages")
                onClicked: { extras.leaveOut(); dialog.close() }
            }
        }
    }
}
