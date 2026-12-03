import QtQuick
import "../components"

// Scan progress, then the page organizer.
Item {
    id: screen
    readonly property bool scanning: importer.state === "scanning"

    Column {
        visible: screen.scanning
        anchors.centerIn: parent
        width: Math.min(parent.width - 64, 420)
        spacing: 18
        Label { text: importer.editing ? "Opening your comic" : "Reading your comic"; font.family: Theme.display; font.pixelSize: 26 }
        Rectangle {
            width: parent.width; height: 6; radius: 3; color: Theme.surface
            Rectangle {
                height: 6; radius: 3; color: Theme.accent
                width: importer.total ? parent.width * importer.done / importer.total : 0
            }
        }
        Label {
            color: Theme.textSoft
            text: importer.total ? "Checked " + importer.done + " of " + importer.total + " images" : "Looking for pages…"
        }
        AppButton { text: "Cancel"; onClicked: importer.cancel() }
    }
    OrganizerScreen {
        objectName: "organizerScreen"
        anchors.fill: parent
        visible: importer.state === "review"
    }
}
