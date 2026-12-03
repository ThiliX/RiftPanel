import QtQuick
import QtQuick.Controls.Basic
import "../components" as C

// Scan progress, then the proposed page order.
Item {
    id: screen

    Column {
        visible: importer.state === "scanning"
        anchors.centerIn: parent
        width: Math.min(parent.width - 64, 420)
        spacing: 18
        C.Label { text: "Reading your comic"; font.family: C.Theme.display; font.pixelSize: 26 }
        Rectangle {
            width: parent.width; height: 6; radius: 3; color: C.Theme.surface
            Rectangle {
                height: 6; radius: 3; color: C.Theme.accent
                width: importer.total ? parent.width * importer.done / importer.total : 0
            }
        }
        C.Label {
            color: C.Theme.textSoft
            text: importer.total ? "Checked " + importer.done + " of " + importer.total + " images" : "Looking for pages…"
        }
        C.AppButton { text: "Cancel"; onClicked: importer.cancel() }
    }

    Item {
        visible: importer.state === "review"
        anchors.fill: parent
        anchors.margins: 32

        Item {
            id: header
            width: parent.width
            height: 64
            Column {
                anchors.verticalCenter: parent.verticalCenter
                width: parent.width - actions.width - 24
                spacing: 4
                C.Label { width: parent.width; text: importer.title; font.family: C.Theme.display; font.pixelSize: 26; elide: Text.ElideRight }
                C.Label {
                    color: C.Theme.textSoft
                    text: importer.pageNames.length + (importer.pageNames.length === 1 ? " page" : " pages") + ", in reading order"
                }
            }
            Row {
                id: actions
                anchors { right: parent.right; verticalCenter: parent.verticalCenter }
                spacing: 12
                C.AppButton { text: "Cancel"; onClicked: importer.cancel() }
                C.AppButton { primary: true; text: "Start reading"; onClicked: importer.startReading() }
            }
        }
        Column {
            id: notes
            anchors.top: header.bottom
            anchors.topMargin: 12
            width: parent.width
            spacing: 4
            Repeater {
                model: importer.orderNotes.slice(0, 4)
                C.Label {
                    required property string modelData
                    text: "Check the order: " + modelData
                    color: C.Theme.warning
                    width: notes.width
                    wrapMode: Text.WordWrap
                    font.pixelSize: 14
                }
            }
            C.Label {
                visible: importer.skipped.length > 0
                width: parent.width
                wrapMode: Text.WordWrap
                color: C.Theme.warning
                font.pixelSize: 14
                text: importer.skipped.length + " file(s) left out. " + importer.skipped.slice(0, 3).join("  ")
                      + (importer.skipped.length > 3 ? " …" : "")
            }
        }
        GridView {
            id: grid
            anchors { top: notes.bottom; topMargin: 16; bottom: parent.bottom }
            width: parent.width
            clip: true
            cellWidth: width / Math.max(1, Math.floor(width / 164))
            cellHeight: 262
            model: importer.pageNames
            boundsBehavior: Flickable.StopAtBounds
            ScrollBar.vertical: ScrollBar { }
            delegate: Item {
                id: cell
                required property int index
                required property string modelData
                width: grid.cellWidth; height: grid.cellHeight
                Column {
                    width: 148
                    spacing: 6
                    Rectangle {
                        width: 148; height: 212
                        radius: 4
                        color: C.Theme.panel
                        Image {
                            id: thumb
                            anchors.fill: parent
                            anchors.margins: 4
                            asynchronous: true
                            fillMode: Image.PreserveAspectFit
                            source: importer.session ? "image://riftpanel/thumb/" + importer.session + "/" + cell.index : ""
                        }
                        C.Label {
                            anchors.centerIn: parent
                            visible: thumb.status === Image.Error
                            text: "No preview"; color: C.Theme.textSoft; font.pixelSize: 13
                        }
                    }
                    Row {
                        spacing: 8
                        C.Label { text: cell.index + 1; font.pixelSize: 13; font.weight: Font.DemiBold }
                        C.Label { text: cell.modelData; width: 118; elide: Text.ElideMiddle; color: C.Theme.textSoft; font.pixelSize: 13 }
                    }
                }
            }
        }
    }
}
