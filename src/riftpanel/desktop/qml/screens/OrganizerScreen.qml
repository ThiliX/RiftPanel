import QtQuick
import QtQuick.Controls.Basic
import "../components" as C

// Check the page order and details before reading.
Item {
    id: screen
    readonly property var organizer: importer.organizer
    readonly property int panelWidth: Math.min(330, width * 0.4)
    property string tab: "page"

    function cancel() { organizer.hasEdits() ? discard.open() : importer.cancel() }
    onVisibleChanged: if (visible) { tab = "page"; pages.forceActiveFocus() }

    C.ConfirmDialog {
        id: discard
        objectName: "discardDialog"
        heading: "Discard your changes?"
        message: importer.editing ? "Your latest changes will be lost. The comic stays as it was last saved."
                                    : "Your page order and comic details will be lost. Your original files stay as they are."
        confirmText: "Discard"
        cancelText: "Keep editing"
        onConfirmed: importer.cancel()
    }

    C.ExtrasDialog { id: extrasDialog; objectName: "extrasDialog"; session: importer.session }
    Connections { target: extras; function onReady() { extrasDialog.open() } }

    Item {
        id: header
        x: 28; y: 16
        width: parent.width - 56
        height: 60
        Column {
            anchors.verticalCenter: parent.verticalCenter
            width: parent.width - actions.width - 24
            spacing: 4
            C.Label { width: parent.width; text: screen.organizer.title || importer.title; font.family: C.Theme.display; font.pixelSize: 24; elide: Text.ElideRight }
            C.Label {
                width: parent.width
                elide: Text.ElideRight
                color: C.Theme.textSoft
                text: screen.organizer.count + (screen.organizer.count === 1 ? " page" : " pages")
                      + (screen.organizer.automaticOrder ? ", automatic order" : ", your order") + ". Drag pages to rearrange them."
            }
        }
        Row {
            id: actions
            anchors { right: parent.right; verticalCenter: parent.verticalCenter }
            spacing: 10
            C.AppButton { text: "Cancel"; onClicked: screen.cancel() }
            C.AppButton { visible: !importer.editing; text: "Add to library"; onClicked: importer.save(false) }
            C.AppButton { primary: true; text: importer.editing ? "Save changes" : "Add and read"; onClicked: importer.save(!importer.editing) }
        }
    }

    Column {
        id: notes
        anchors { left: header.left; top: header.bottom; topMargin: 8 }
        width: header.width
        spacing: 4
        C.Label { visible: text !== ""; width: parent.width; text: importer.error; color: "#FCA5A5"; wrapMode: Text.WordWrap }
        C.Toggle {
            objectName: "separateBooks"
            visible: importer.books > 1
            width: Math.min(parent.width, 420)
            text: importer.books + " books found. Keep them separate"
            checked: importer.separate
            onToggled: importer.separate = checked
        }
        Row {
            spacing: 12
            C.AppButton {
                objectName: "findExtras"
                implicitHeight: 38
                iconName: "search"
                enabled: extras.state !== "scanning"
                text: extras.state === "scanning" ? "Checking page " + extras.done + " of " + extras.total
                    : extras.state === "done" && extras.count > 0 ? "Review " + extras.count + (extras.count === 1 ? " page" : " pages") + " that may not belong"
                    : "Find ads and extra pages"
                onClicked: extras.review()
            }
            C.Label {
                anchors.verticalCenter: parent.verticalCenter
                visible: text !== ""
                color: C.Theme.textSoft
                font.pixelSize: 14
                text: extras.state === "failed" ? "The pages couldn't be checked."
                    : extras.state === "done" && extras.count === 0 ? "No more extra pages found." : ""
            }
        }
        Repeater {
            model: importer.orderNotes.slice(0, 3)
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
            text: importer.skipped.length + (importer.skipped.length === 1 ? " file" : " files") + " left out. "
                  + importer.skipped.slice(0, 3).join("  ") + (importer.skipped.length > 3 ? " …" : "")
        }
    }

    C.PageGrid {
        id: pages
        anchors { left: header.left; right: panel.left; rightMargin: 20; top: notes.bottom; topMargin: 12; bottom: parent.bottom; bottomMargin: 16 }
        organizer: screen.organizer
        session: importer.session
    }

    Rectangle {
        id: panel
        anchors { right: header.right; top: pages.top; bottom: pages.bottom }
        width: screen.panelWidth
        radius: 12
        color: C.Theme.glass

        C.Choice {
            id: tabs
            x: 16; y: 12
            width: parent.width - 32
            label: ""
            options: [{ text: "Page", value: "page" }, { text: "Comic details", value: "details" }]
            value: screen.tab
            onPicked: v => screen.tab = v
        }

        Item {
            visible: screen.tab === "page"
            anchors { fill: parent; margins: 16; topMargin: tabs.y + tabs.height + 12 }
            Image {
                id: preview
                anchors { top: parent.top; bottom: controls.top; bottomMargin: 12 }
                width: parent.width
                asynchronous: true
                retainWhileLoading: true
                fillMode: Image.PreserveAspectFit
                sourceSize.height: 768
                source: importer.session && screen.organizer.selectedSource >= 0
                        ? "image://riftpanel/page/" + importer.session + "/" + screen.organizer.selectedSource + "/" + screen.organizer.selectedTurn : ""
                C.Label { anchors.centerIn: parent; visible: preview.status === Image.Error; text: "This page can't be shown."; color: C.Theme.textSoft }
            }
            Column {
                id: controls
                anchors.bottom: parent.bottom
                width: parent.width
                spacing: 10
                Row {
                    spacing: 8
                    C.Label { text: "Page"; anchors.verticalCenter: parent.verticalCenter }
                    Rectangle {
                        width: 64; height: 36; radius: C.Theme.radius
                        color: C.Theme.surface
                        border.width: position.activeFocus ? 2 : 1
                        border.color: position.activeFocus ? C.Theme.accent2 : C.Theme.border
                        TextInput {
                            id: position
                            objectName: "positionInput"
                            anchors.fill: parent
                            horizontalAlignment: TextInput.AlignHCenter
                            verticalAlignment: TextInput.AlignVCenter
                            color: C.Theme.text
                            font.family: C.Theme.body
                            font.pixelSize: 15
                            selectByMouse: true
                            activeFocusOnTab: true
                            validator: IntValidator { bottom: 1; top: Math.max(1, screen.organizer.count) }
                            function show() { text = String(screen.organizer.selected + 1) }
                            Component.onCompleted: show()
                            onAccepted: { pages.moveSelected(parseInt(text) - 1); show(); pages.forceActiveFocus() }
                            onActiveFocusChanged: activeFocus ? selectAll() : show()
                            Accessible.name: "Move page to position"
                            Connections {
                                target: screen.organizer
                                function onSelectedChanged() { position.show() }
                                function onPagesChanged() { position.show() }
                            }
                        }
                    }
                    C.Label { text: "of " + screen.organizer.count; color: C.Theme.textSoft; anchors.verticalCenter: parent.verticalCenter }
                }
                C.Label { width: parent.width; text: "Type a number and press Enter to move this page."; color: C.Theme.textSoft; font.pixelSize: 13; wrapMode: Text.WordWrap }
                Row {
                    readonly property real fit: Math.min(40, (parent.width - 10) / 6)
                    spacing: 2
                    C.IconButton { width: parent.fit; iconName: "left"; hint: "Move earlier (Ctrl+Left)"; enabled: screen.organizer.selected > 0; onClicked: pages.moveSelected(screen.organizer.selected - 1) }
                    C.IconButton { width: parent.fit; iconName: "right"; hint: "Move later (Ctrl+Right)"; enabled: screen.organizer.selected < screen.organizer.count - 1; onClicked: pages.moveSelected(screen.organizer.selected + 1) }
                    C.IconButton { width: parent.fit; iconName: "star"; hint: "Use as cover (C)"; enabled: screen.organizer.selected !== screen.organizer.coverIndex; onClicked: screen.organizer.setCover(screen.organizer.selected) }
                    C.IconButton { width: parent.fit; iconName: "rotate"; hint: "Rotate (R)"; onClicked: screen.organizer.rotate(screen.organizer.selected) }
                    C.IconButton { width: parent.fit; iconName: "trash"; hint: "Leave this page out (Delete)"; enabled: screen.organizer.count > 1; onClicked: screen.organizer.remove(screen.organizer.selected) }
                    C.IconButton { width: parent.fit; iconName: "undo"; hint: "Undo (Ctrl+Z)"; enabled: screen.organizer.canUndo; onClicked: screen.organizer.undo() }
                }
                C.AppButton {
                    objectName: "backCoverButton"
                    width: parent.width
                    iconName: screen.organizer.backIsSelected ? "check" : "flip"
                    text: screen.organizer.backIsSelected ? "This is the back cover" : "Use as back cover"
                    onClicked: screen.organizer.setBack(screen.organizer.selected)
                }
                C.AppButton {
                    width: parent.width
                    text: "Reset to automatic order"
                    enabled: !screen.organizer.automaticOrder
                    opacity: enabled ? 1 : 0.4
                    onClicked: screen.organizer.resetOrder()
                }
            }
        }

        Flickable {
            visible: screen.tab === "details"
            anchors { fill: parent; margins: 16; topMargin: tabs.y + tabs.height + 12 }
            contentHeight: form.height
            clip: true
            boundsBehavior: Flickable.StopAtBounds
            ScrollBar.vertical: ScrollBar { }
            Column {
                id: form
                width: parent.width
                spacing: 14
                C.Field { width: parent.width; label: "Title"; value: screen.organizer.title; onEdited: v => screen.organizer.title = v }
                C.Field { width: parent.width; label: "Series"; value: screen.organizer.series; onEdited: v => screen.organizer.series = v }
                Row {
                    width: parent.width
                    spacing: 12
                    C.Field { width: (parent.width - 12) / 2; label: "Issue number"; maximum: 20; value: screen.organizer.issueNumber; onEdited: v => screen.organizer.issueNumber = v }
                    C.Field { width: (parent.width - 12) / 2; label: "Volume"; maximum: 20; value: screen.organizer.volume; onEdited: v => screen.organizer.volume = v }
                }
                C.Field { width: parent.width; label: "Description"; lines: 5; value: screen.organizer.description; onEdited: v => screen.organizer.description = v }
            }
        }
    }
}
