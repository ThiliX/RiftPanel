import QtQuick
import "../components"

// One printed page: paper, artwork and the soft shading near the spine.
Item {
    id: face
    required property bool onLeft
    property int page: -1
    property int session: 0
    property int decodeHeight: 0
    property real shade: 0
    property bool marks: true
    property int loadedPage: -1
    readonly property bool exists: page >= 0

    function reload() {
        // Keep the old picture only while the same page reloads at a new size.
        art.retainWhileLoading = loadedPage === page
        if (page < 0 || !session || !decodeHeight) {
            art.source = ""
            loadedPage = -1
            return
        }
        art.sourceSize = Qt.size(0, decodeHeight)
        art.source = "image://riftpanel/page/" + session + "/" + page
    }
    onPageChanged: reload()
    onSessionChanged: { loadedPage = -1; reload() }
    onDecodeHeightChanged: reload()
    Component.onCompleted: reload()

    Accessible.role: Accessible.Graphic
    Accessible.name: "Page " + (page + 1)
    Accessible.ignored: !visible
    Rectangle { anchors.fill: parent; color: Theme.paper }
    Image {
        id: art
        anchors.fill: parent
        asynchronous: true
        cache: false
        smooth: true
        mipmap: true
        fillMode: Image.PreserveAspectFit
        onStatusChanged: if (status === Image.Ready) face.loadedPage = face.page
    }
    Label {
        anchors.centerIn: parent
        width: parent.width * 0.7
        visible: face.exists && art.status !== Image.Ready && face.loadedPage !== face.page
        color: "#6B6558"
        horizontalAlignment: Text.AlignHCenter
        wrapMode: Text.WordWrap
        text: art.status === Image.Error
              ? "Page " + (face.page + 1) + " can't be shown. Its file may be missing or damaged."
              : "Loading page " + (face.page + 1) + "…"
    }
    // Bookmark ribbon, on the outer edge.
    Image {
        visible: face.marks && face.exists && bookmarks.revision >= 0 && bookmarks.isMarked(face.page)
        width: parent.height * 0.05; height: width
        sourceSize: Qt.size(96, 96)
        x: face.onLeft ? width * 0.5 : parent.width - width * 1.5
        y: -height * 0.2
        source: iconPath + "bookmark_full.svg"
    }
    Rectangle { anchors.fill: parent; color: "black"; opacity: face.shade * 0.6; visible: face.shade > 0 }
    // Pages dip into the binding.
    Rectangle {
        width: parent.width * 0.09
        height: parent.height
        x: face.onLeft ? parent.width - width : 0
        rotation: face.onLeft ? 180 : 0
        gradient: Gradient {
            orientation: Gradient.Horizontal
            GradientStop { position: 0; color: "#58000000" }
            GradientStop { position: 0.5; color: "#16000000" }
            GradientStop { position: 1; color: "#00000000" }
        }
    }
}
