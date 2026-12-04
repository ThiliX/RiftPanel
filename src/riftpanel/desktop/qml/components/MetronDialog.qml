import QtQuick
import QtQuick.Controls.Basic as Basic

// Look a comic up on Metron, then choose which suggestions to keep.
Basic.Popup {
    id: dialog
    signal settingsRequested()
    parent: Basic.Overlay.overlay
    anchors.centerIn: parent
    width: Math.min(620, parent ? parent.width - 48 : 620)
    height: Math.min(640, parent ? parent.height - 48 : 640)
    modal: true
    focus: true
    padding: 24
    property string series: ""
    property string number: ""
    property string year: ""
    function start(comicId) {
        metron.begin(comicId)
        series = metron.form.series ?? ""; number = metron.form.number ?? ""; year = metron.form.year ?? ""
        open()
    }
    readonly property bool ready: appSettings.internetEnabled && metron.hasToken
    Basic.Overlay.modal: Rectangle { color: "#99000000" }
    background: Rectangle { color: Theme.panel; radius: 12; border.color: Theme.border }
    enter: Transition { NumberAnimation { property: "opacity"; from: 0; to: 1; duration: Theme.quick } }

    contentItem: Item {
        Item {
            id: top
            width: parent.width; height: 40
            Label { text: "Look up on Metron"; font.family: Theme.display; font.pixelSize: 22; anchors.verticalCenter: parent.verticalCenter }
            IconButton { anchors.right: parent.right; iconName: "close"; hint: "Close"; onClicked: dialog.close() }
        }
        Basic.ScrollView {
            anchors { top: top.bottom; topMargin: 12; left: parent.left; right: parent.right; bottom: credit.top; bottomMargin: 12 }
            contentWidth: availableWidth
            clip: true
            Column {
                width: parent.width
                spacing: 14

                // Not ready: say what's missing.
                Column {
                    visible: !dialog.ready
                    width: parent.width
                    spacing: 12
                    Label {
                        width: parent.width; wrapMode: Text.Wrap; lineHeight: 1.3
                        text: !appSettings.internetEnabled ? "Metron needs the internet, which is switched off."
                            : "Add your free Metron token first. You can make one on your Metron profile page."
                    }
                    AppButton { primary: true; text: "Open Internet settings"; onClicked: { dialog.close(); dialog.settingsRequested() } }
                }

                // Search.
                Column {
                    visible: dialog.ready && (metron.state === "idle" || metron.state === "searching" || metron.state === "results")
                    width: parent.width
                    spacing: 10
                    Row {
                        width: parent.width
                        spacing: 10
                        Field { objectName: "metronSeries"; width: parent.width - 190; label: "Series"; value: dialog.series; onEdited: v => dialog.series = v }
                        Field { width: 80; label: "Issue"; value: dialog.number; onEdited: v => dialog.number = v }
                        Field { width: 80; label: "Year"; value: dialog.year; onEdited: v => dialog.year = v }
                    }
                    AppButton {
                        objectName: "metronSearch"
                        primary: true
                        enabled: metron.state !== "searching" && dialog.series.trim() !== ""
                        text: metron.state === "searching" ? "Searching…" : "Search"
                        onClicked: metron.search(dialog.series, dialog.number, dialog.year)
                    }
                    Repeater {
                        model: metron.results
                        SideItem {
                            required property var modelData
                            width: parent.width
                            text: modelData.label
                            detail: modelData.date
                            onClicked: metron.pick(modelData.id)
                        }
                    }
                }
                Label { visible: metron.state === "loading"; text: "Getting the details…"; color: Theme.textSoft }

                // Suggestions.
                Column {
                    visible: metron.state === "suggest"
                    width: parent.width
                    spacing: 12
                    Label { width: parent.width; text: metron.suggestion.label ?? ""; font.family: Theme.display; font.pixelSize: 20; wrapMode: Text.Wrap }
                    Label { width: parent.width; color: Theme.textSoft; wrapMode: Text.Wrap; text: [metron.suggestion.publisher, metron.suggestion.date, metron.suggestion.stories].filter(t => t).join(" · ") }
                    Label {
                        width: parent.width; wrapMode: Text.Wrap; font.pixelSize: 14
                        text: metron.rows.length ? "Tick what you'd like to use. Empty details are ticked for you; nothing you typed changes unless you tick it."
                            : "Your details already match Metron."
                    }
                    Repeater {
                        model: metron.rows
                        Rectangle {
                            id: row
                            required property var modelData
                            width: parent.width
                            height: lines.height + 24
                            radius: 10
                            color: modelData.chosen ? "#CC2A2470" : "#CC171D44"
                            border { width: 1; color: modelData.chosen ? Theme.accent2 : Theme.border }
                            Accessible.role: Accessible.CheckBox
                            Accessible.checked: modelData.chosen
                            Accessible.name: modelData.label
                            Row {
                                x: 12; y: 12
                                spacing: 12
                                Rectangle {
                                    width: 22; height: 22; radius: 5
                                    color: row.modelData.chosen ? Theme.accentStrong : "transparent"
                                    border { width: 2; color: row.modelData.chosen ? Theme.accent2 : Theme.textSoft }
                                    Image { anchors.centerIn: parent; visible: row.modelData.chosen; source: iconPath + "check.svg"; sourceSize: Qt.size(16, 16) }
                                }
                                Column {
                                    id: lines
                                    width: row.width - 58
                                    spacing: 4
                                    Label { text: row.modelData.label; font.weight: Font.DemiBold }
                                    Label { width: parent.width; wrapMode: Text.Wrap; maximumLineCount: 6; elide: Text.ElideRight; textFormat: Text.PlainText; text: row.modelData.proposed }
                                    Label {
                                        visible: row.modelData.current !== ""
                                        width: parent.width; wrapMode: Text.Wrap; maximumLineCount: 2; elide: Text.ElideRight
                                        textFormat: Text.PlainText; color: Theme.textSoft; font.pixelSize: 13
                                        text: "Now: " + row.modelData.current
                                    }
                                }
                            }
                            TapHandler { onTapped: metron.toggle(row.modelData.key) }
                        }
                    }
                    Row {
                        spacing: 10
                        AppButton { text: "Back"; onClicked: metron.back() }
                        AppButton { objectName: "metronApply"; primary: true; text: "Use ticked details"; enabled: metron.rows.some(r => r.chosen); onClicked: metron.apply() }
                        AppButton { visible: (metron.suggestion.link ?? "") !== ""; text: "Open on Metron"; onClicked: Qt.openUrlExternally(metron.suggestion.link) }
                    }
                }
                Column {
                    visible: metron.state === "applied"
                    width: parent.width
                    spacing: 12
                    Label { text: "Saved. Your comic's details are updated." }
                    AppButton { primary: true; text: "Done"; onClicked: dialog.close() }
                }
                Label { visible: metron.error !== ""; width: parent.width; wrapMode: Text.Wrap; color: Theme.warning; text: metron.error }
            }
        }
        Label {
            id: credit
            anchors { left: parent.left; right: parent.right; bottom: parent.bottom }
            wrapMode: Text.Wrap
            color: Theme.textSoft
            font.pixelSize: 12
            text: metron.attribution + ". Metron's cover pictures are not used."
        }
    }
}
