import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Dialogs
import "../components" as C

// One comic: cover, facts, reading and organizing actions.
FocusScope {
    id: screen
    readonly property var comic: library.detail
    readonly property bool narrow: width < 860
    readonly property int pages: comic.pages ?? 0
    readonly property string pageCount: pages + (pages === 1 ? " page" : " pages")
    function text(key) { return comic[key] ?? "" }
    Keys.onEscapePressed: library.select(0)
    onVisibleChanged: if (visible) readButton.forceActiveFocus()

    FolderDialog { id: folderDialog; title: "Find this comic's folder"; onAccepted: library.relink(selectedFolder) }
    FileDialog { id: fileDialog; title: "Find this comic's file"; nameFilters: ["Comic archives (*.cbz *.zip)"]; onAccepted: library.relink(selectedFile) }
    C.NameDialog { id: nameDialog }
    C.ConfirmDialog {
        id: removeDialog
        objectName: "removeDialog"
        heading: "Remove this comic?"
        message: "It leaves your library, along with its page order and reading progress. Your original files are not deleted."
        confirmText: "Remove from library"
        onConfirmed: library.removeSelected()
    }

    C.IconButton { x: 16; y: 14; iconName: "back"; hint: "Back to library (Esc)"; onClicked: library.select(0) }

    Flickable {
        anchors { fill: parent; topMargin: 64 }
        contentHeight: body.height + 40
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: ScrollBar { }

        Item {
            id: body
            x: Math.max(28, (screen.width - width) / 2)
            width: Math.min(1040, screen.width - 56)
            height: Math.max(cover.height, info.height)

            Rectangle {
                id: cover
                width: screen.narrow ? 190 : 340
                height: width * 1.5
                color: C.Theme.panel
                radius: 6
                Image {
                    id: art
                    anchors.fill: parent
                    asynchronous: true
                    mipmap: true
                    fillMode: Image.PreserveAspectFit
                    source: screen.text("cover")
                }
                C.Label { anchors.centerIn: parent; visible: art.status === Image.Error; text: "No cover"; color: C.Theme.textSoft }
            }

            Column {
                id: info
                anchors { left: cover.right; leftMargin: screen.narrow ? 24 : 48; right: parent.right }
                spacing: 16
                C.Label { width: parent.width; text: screen.text("title"); font.family: C.Theme.display; font.pixelSize: screen.narrow ? 26 : 36; wrapMode: Text.Wrap }
                C.Label {
                    visible: text !== ""
                    width: parent.width
                    wrapMode: Text.Wrap
                    color: C.Theme.textSoft
                    text: [screen.text("series"), screen.text("volume") && "Volume " + screen.text("volume"),
                           screen.text("issue") && "Issue " + screen.text("issue")].filter(t => t).join(", ")
                }
                Column {
                    width: Math.min(parent.width, 420)
                    spacing: 8
                    C.Label {
                        text: screen.comic.completed ? "Completed, " + screen.pageCount
                            : screen.comic.started ? "Page " + screen.comic.page + " of " + screen.pages
                            : screen.pageCount + ", not started"
                    }
                    Rectangle {
                        width: parent.width; height: 6; radius: 3; color: C.Theme.surface
                        Rectangle { width: parent.width * (screen.comic.fraction ?? 0); height: 6; radius: 3; color: C.Theme.accent }
                    }
                }
                Flow {
                    width: parent.width
                    spacing: 10
                    C.AppButton {
                        id: readButton
                        primary: true
                        enabled: !library.busy
                        text: library.busy ? "Opening…" : screen.comic.started ? "Continue reading" : "Start reading"
                        onClicked: library.read(library.selectedId)
                    }
                    C.AppButton {
                        visible: screen.comic.started ?? false
                        enabled: !library.busy
                        text: "Read from start"
                        onClicked: library.readFromStart(library.selectedId)
                    }
                    C.IconButton {
                        width: 44; height: 44
                        iconName: screen.comic.favorite ? "heart_full" : "heart"
                        hint: screen.comic.favorite ? "Remove from favorites" : "Add to favorites"
                        onClicked: library.setFavorite(library.selectedId, !screen.comic.favorite)
                    }
                }
                C.Label { visible: text !== ""; width: parent.width; text: screen.text("description"); wrapMode: Text.Wrap; lineHeight: 1.35 }
                C.Toggle {
                    width: Math.min(parent.width, 420)
                    text: "Completed"
                    checked: screen.comic.completed ?? false
                    onToggled: library.setCompleted(checked)
                }

                C.Choice {
                    width: Math.min(parent.width, 420)
                    label: "Reading direction"
                    options: [{ text: "Default", value: "" }, { text: "Left to right", value: "ltr" }, { text: "Right to left", value: "rtl" }]
                    value: screen.text("direction")
                    onPicked: v => library.setDirection(library.selectedId, v)
                }
                C.Label { text: "Collections"; color: C.Theme.textSoft; font.pixelSize: 13 }
                Flow {
                    width: parent.width
                    spacing: 8
                    Repeater {
                        model: library.collections
                        C.AppButton {
                            required property var modelData
                            implicitHeight: 36
                            primary: modelData.member
                            iconName: modelData.member ? "check" : "plus"
                            text: modelData.name
                            Accessible.name: (modelData.member ? "Remove from " : "Add to ") + modelData.name
                            onClicked: library.setMember(modelData.id, !modelData.member)
                        }
                    }
                    C.AppButton {
                        implicitHeight: 36
                        text: "New collection"
                        onClicked: { library.clearNotice(); nameDialog.ask("New collection", "", name => library.addCollection(name)) }
                    }
                }
                Rectangle { width: parent.width; height: 1; color: C.Theme.border }
                C.Label {
                    width: parent.width
                    color: C.Theme.textSoft
                    font.pixelSize: 13
                    lineHeight: 1.5
                    wrapMode: Text.WrapAnywhere
                    text: "Added " + screen.text("added")
                          + (screen.text("opened") ? "\nLast opened " + screen.text("opened") : "") + "\n" + screen.text("location")
                }
                Flow {
                    width: parent.width
                    spacing: 10
                    C.AppButton { implicitHeight: 38; iconName: "edit"; text: "Edit pages and details"; onClicked: importer.edit(library.selectedId) }
                    C.AppButton { implicitHeight: 38; iconName: "trash"; text: "Remove"; onClicked: removeDialog.open() }
                }
                C.Label { text: "Files moved?"; color: C.Theme.textSoft; font.pixelSize: 13 }
                Flow {
                    width: parent.width
                    spacing: 10
                    C.AppButton { implicitHeight: 38; iconName: "folder"; text: "Find folder"; onClicked: folderDialog.open() }
                    C.AppButton { implicitHeight: 38; iconName: "archive"; text: "Find CBZ or ZIP"; onClicked: fileDialog.open() }
                }
            }
        }
    }
}
