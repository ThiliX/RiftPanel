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
        ProgressBar { width: parent.width; value: importer.total ? importer.done / importer.total : 0 }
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
