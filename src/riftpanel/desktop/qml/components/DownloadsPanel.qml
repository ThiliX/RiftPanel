import QtQuick
import QtQuick.Controls.Basic as Basic

// Every download: running, waiting, paused, finished or failed.
Basic.Drawer {
    id: panel
    signal comicRequested(int id)
    edge: Qt.RightEdge
    width: Math.min(400, parent ? parent.width : 400)
    height: parent ? parent.height : 600
    background: Rectangle {
        color: "#F210142F"
        Rectangle { width: 1; height: parent.height; color: Theme.border }
    }
    Basic.Overlay.modal: Rectangle { color: "#55000000" }

    readonly property var words: ({
        queued: "Waiting its turn", downloading: "", paused: "Paused", waiting: "Waiting for the internet",
        adding: "Adding to your library", done: "In your library", failed: ""
    })

    Item {
        anchors.fill: parent
        Item {
            id: top
            x: 20; y: 16
            width: parent.width - 40; height: 44
            Label { text: "Downloads"; font.family: Theme.display; font.pixelSize: 22; anchors.verticalCenter: parent.verticalCenter }
            IconButton { anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; iconName: "close"; hint: "Close"; onClicked: panel.close() }
        }
        Label {
            x: 20; anchors { top: top.bottom; topMargin: 4 }
            width: parent.width - 40
            visible: downloads.items.length === 0
            wrapMode: Text.Wrap
            color: Theme.textSoft
            text: "Nothing here yet. Choose a comic in Discover and download it."
        }
        ListView {
            id: list
            objectName: "downloadList"
            anchors { top: top.bottom; topMargin: 8; bottom: foot.top; bottomMargin: 8; left: parent.left; right: parent.right; leftMargin: 20; rightMargin: 20 }
            clip: true
            spacing: 10
            model: downloads.items
            boundsBehavior: Flickable.StopAtBounds
            Basic.ScrollBar.vertical: Basic.ScrollBar { }
            delegate: Rectangle {
                id: row
                required property var modelData
                readonly property string state: modelData.state
                width: list.width
                height: body.height + 24
                radius: 10
                color: "#CC171D44"
                border { width: 1; color: state === "failed" ? "#66FBBF24" : Theme.border }
                Column {
                    id: body
                    x: 14; y: 12
                    width: parent.width - 28
                    spacing: 6
                    Label { width: parent.width; text: row.modelData.title; font.weight: Font.DemiBold; wrapMode: Text.Wrap; maximumLineCount: 2; elide: Text.ElideRight }
                    Label {
                        width: parent.width
                        wrapMode: Text.Wrap
                        font.pixelSize: 13
                        color: row.state === "failed" ? Theme.warning : row.state === "done" ? "#86EFAC" : Theme.textSoft
                        text: row.state === "failed" ? row.modelData.error
                            : row.state === "downloading" ? (row.modelData.what || "Downloading") + "  " + Math.round(row.modelData.share * 100) + "%"
                            : panel.words[row.state] ?? ""
                    }
                    ProgressBar {
                        visible: ["downloading", "paused", "queued", "waiting", "adding"].includes(row.state)
                        width: parent.width
                        value: row.modelData.share
                    }
                    Flow {
                        width: parent.width
                        spacing: 8
                        AppButton { visible: row.state === "downloading" || row.state === "queued" || row.state === "waiting"; implicitHeight: 34; text: "Pause"; onClicked: downloads.pause(row.modelData.id) }
                        AppButton { visible: row.state === "paused"; implicitHeight: 34; primary: true; text: "Resume"; onClicked: downloads.resume(row.modelData.id) }
                        AppButton { visible: row.state === "failed"; implicitHeight: 34; primary: true; text: "Try again"; onClicked: downloads.resume(row.modelData.id) }
                        AppButton { visible: row.state === "done" && row.modelData.comicId > 0; implicitHeight: 34; primary: true; text: "Open"; onClicked: { panel.close(); panel.comicRequested(row.modelData.comicId) } }
                        AppButton { visible: row.state !== "adding"; implicitHeight: 34; text: row.state === "done" ? "Remove from list" : "Cancel"; onClicked: downloads.cancel(row.modelData.id) }
                    }
                }
            }
        }
        Column {
            id: foot
            x: 20; width: parent.width - 40
            anchors { bottom: parent.bottom; bottomMargin: 16 }
            spacing: 8
            Label { width: parent.width; wrapMode: Text.WrapAnywhere; color: Theme.textSoft; font.pixelSize: 12; text: "Saved in " + downloads.folder }
            Flow {
                width: parent.width
                spacing: 8
                AppButton { implicitHeight: 34; iconName: "folder"; text: "Open folder"; onClicked: downloads.openFolder() }
                AppButton { visible: downloads.finished > 0; implicitHeight: 34; text: "Clear finished"; onClicked: downloads.clearFinished() }
            }
        }
    }
}
