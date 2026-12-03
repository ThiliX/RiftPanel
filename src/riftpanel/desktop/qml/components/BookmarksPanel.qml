import QtQuick
import QtQuick.Controls.Basic as Basic

// Bookmarks of the open comic.
Basic.Drawer {
    id: panel
    signal pagePicked(int page)
    edge: Qt.RightEdge
    width: Math.min(360, parent ? parent.width : 360)
    height: parent ? parent.height : 600
    background: Rectangle {
        color: Theme.panel
        Rectangle { width: 1; height: parent.height; color: Theme.border }
    }
    Basic.Overlay.modal: Rectangle { color: "#66000000" }

    NameDialog { id: noteDialog; label: "Note" }

    Item {
        anchors { fill: parent; margins: 24 }
        Label { text: "Bookmarks"; font.family: Theme.display; font.pixelSize: 22; y: 6 }
        IconButton { iconName: "close"; hint: "Close bookmarks"; anchors.right: parent.right; onClicked: panel.close() }

        Label {
            visible: bookmarks.items.length === 0
            y: 64
            width: parent.width
            wrapMode: Text.WordWrap
            color: Theme.textSoft
            text: "No bookmarks yet. Press B while reading to mark a page."
        }
        ListView {
            anchors { fill: parent; topMargin: 56 }
            clip: true
            spacing: 8
            boundsBehavior: Flickable.StopAtBounds
            model: panel.opened || panel.position > 0 ? bookmarks.items : []
            Basic.ScrollBar.vertical: Basic.ScrollBar { }
            delegate: Rectangle {
                id: row
                required property var modelData
                width: ListView.view.width
                height: 88
                radius: Theme.radius
                color: hover.hovered ? Theme.surfaceHover : Theme.surface
                border.width: activeFocus ? 2 : 0
                border.color: Theme.accent2
                activeFocusOnTab: true
                Accessible.role: Accessible.Button
                Accessible.name: "Go to page " + (modelData.page + 1) + " " + modelData.label
                Accessible.onPressAction: panel.pagePicked(modelData.page)
                Keys.onReturnPressed: panel.pagePicked(modelData.page)
                Keys.onEnterPressed: panel.pagePicked(modelData.page)
                HoverHandler { id: hover }
                TapHandler { onTapped: panel.pagePicked(row.modelData.page) }
                Image {
                    id: thumb
                    x: 8; y: 8
                    width: 48; height: 72
                    asynchronous: true
                    fillMode: Image.PreserveAspectFit
                    source: reader.isOpen ? "image://riftpanel/thumb/" + reader.session + "/" + row.modelData.page : ""
                }
                Column {
                    anchors { left: thumb.right; leftMargin: 12; right: buttons.left; rightMargin: 4; verticalCenter: parent.verticalCenter }
                    spacing: 4
                    Label { text: "Page " + (row.modelData.page + 1); font.weight: Font.DemiBold }
                    Label {
                        width: parent.width
                        visible: text !== ""
                        text: row.modelData.label
                        color: Theme.textSoft
                        font.pixelSize: 13
                        wrapMode: Text.Wrap
                        maximumLineCount: 2
                        elide: Text.ElideRight
                    }
                }
                Row {
                    id: buttons
                    anchors { right: parent.right; rightMargin: 4; verticalCenter: parent.verticalCenter }
                    IconButton {
                        iconName: "edit"; hint: "Edit note"
                        onClicked: {
                            library.clearNotice()
                            const id = row.modelData.id
                            noteDialog.ask("Page " + (row.modelData.page + 1), row.modelData.label, text => bookmarks.setLabel(id, text))
                        }
                    }
                    IconButton { iconName: "trash"; hint: "Remove bookmark"; onClicked: bookmarks.remove(row.modelData.id) }
                }
            }
        }
    }
}
