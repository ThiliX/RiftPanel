import QtQuick
import "../components"

// A comic that travels between screens: off the shelf, towards you, and open on
// its real pages. Going back it closes the same way.
Item {
    id: root
    property bool flying: false
    property bool landsOnDetails: false
    property rect from
    property rect to
    property real t: 0            // 0 = leaving, 1 = arrived
    property real fromAngle: 0    // a tilted cover straightens (or tilts) on the way
    property real toAngle: 0
    property real swing: 0        // 0 = closed, 1 = cover fully open
    property bool opens: false
    property bool closes: false
    property bool loose: false    // leaves from a lone page rather than the cover
    property bool spineRight: false
    property url source
    // A book that was showing its back turns to its front on the way.
    property url backSource
    readonly property real over: String(backSource) === "" ? 0 : 180 * (1 - Math.min(1, t / 0.8))
    readonly property int flightTime: 620
    readonly property int swingTime: 760
    signal landed()   // open, and lying exactly on the reader's pages

    // The pages inside. They keep their pictures after the comic is closed.
    property int leftPage: -1
    property int rightPage: -1
    property int session: 0
    property int decodeHeight: 0
    readonly property bool ready: (leftPage < 0 || leftFace.loadedPage === leftPage)
                                  && (rightPage < 0 || rightFace.loadedPage === rightPage)
    function setPages(left, right, id, height) {
        session = id
        decodeHeight = height
        leftPage = left
        rightPage = right
    }
    function clearPages() { leftPage = -1; rightPage = -1 }

    function start(picture, begin, end) {
        if (Theme.still || String(picture) === "" || begin.width < 1 || end.width < 1) return false
        stop()
        source = picture
        from = begin
        to = end
        t = 0
        swing = 0
        opens = false
        closes = false
        loose = false
        spineRight = false
        backSource = ""
        fromAngle = 0
        toAngle = 0
        return true
    }
    function fly(picture, begin, end, showing) {
        if (!start(picture, begin, end)) return false
        backSource = showing ?? ""
        flying = true
        motion.start()
        return true
    }
    function flyOpen(picture, begin, end, showing, rightSpine) {
        if (!start(picture, begin, end)) return false
        backSource = showing ?? ""
        opens = true
        spineRight = rightSpine
        flying = true
        motion.start()
        swingStart.waited = 0
        swingStart.start()
        return true
    }
    function flyClosed(picture, begin, end, rightSpine) {
        if (!start(picture, begin, end)) return false
        closes = true
        spineRight = rightSpine
        swing = 1
        flying = true
        swinger.to = 0
        swinger.start()
        motion.start()
        return true
    }
    function flyLoose(picture, begin, end) {
        if (!start(picture, begin, end)) return false
        loose = true
        flying = true
        motion.start()
        return true
    }
    function stop() { motion.stop(); swinger.stop(); swingStart.stop(); rest.stop(); flying = false }
    function done() {
        if (motion.running || swinger.running || swingStart.running) return
        if (opens) { landed(); rest.start() } else flying = false
    }

    NumberAnimation {
        id: motion
        target: root; property: "t"; from: 0; to: 1
        duration: root.closes ? root.swingTime : root.flightTime
        easing.type: Easing.InOutCubic
        onFinished: root.done()
    }
    NumberAnimation {
        id: swinger
        target: root; property: "swing"
        duration: root.swingTime
        easing.type: Easing.InOutSine
        onFinished: root.done()
    }
    // The cover lifts during the flight, as soon as the pages inside are there.
    Timer {
        id: swingStart
        property int waited: 0
        interval: 30
        repeat: true
        onTriggered: {
            waited += interval
            if (waited < 170 || (!root.ready && waited < 1200)) return
            stop()
            swinger.to = 1
            swinger.start()
        }
    }
    // Stays until the reader has faded in underneath.
    Timer { id: rest; interval: Theme.gentle + 80; onTriggered: root.flying = false }

    Item {
        id: bookItem
        visible: root.flying
        readonly property real arc: Math.sin(Math.PI * root.t)
        readonly property real tilt: arc * 24 * (1 - root.swing)
        x: root.from.x + (root.to.x - root.from.x) * root.t
        y: root.from.y + (root.to.y - root.from.y) * root.t - arc * 18
        width: root.from.width + (root.to.width - root.from.width) * root.t
        height: root.from.height + (root.to.height - root.from.height) * root.t
        scale: 1 + arc * 0.07 * (1 - root.swing)
        rotation: root.fromAngle + (root.toAngle - root.fromAngle) * root.t
        transform: Rotation {
            origin.x: bookItem.width / 2
            origin.y: bookItem.height / 2
            axis { x: 0; y: 1; z: 0 }
            angle: bookItem.tilt * (root.spineRight ? -1 : 1) + (root.over > 90 ? root.over - 180 : root.over)
        }

        component Shade: Repeater {   // soft shadow, deeper while lifted
            model: 8
            Rectangle {
                required property int index
                anchors.fill: parent
                anchors.margins: -index * 3
                anchors.topMargin: 8 - index * 2 + bookItem.arc * 10
                anchors.bottomMargin: -index * 3 - 6 - bookItem.arc * 12
                radius: 6 + index * 3
                color: "#12000000"
            }
        }
        component Art: Image {
            anchors.fill: parent
            mipmap: true
            clip: true
            fillMode: Image.PreserveAspectCrop
            verticalAlignment: Image.AlignTop
        }

        Shade { }
        Repeater {   // page edges
            model: 4
            Rectangle {
                required property int index
                x: root.spineRight ? -index - 1 : bookItem.width + index
                y: 2 + index; width: 1; height: bookItem.height - 4 - index * 2
                color: index % 2 ? "#B9B2A4" : Theme.paper
                opacity: Math.max(bookItem.arc, root.swing)
            }
        }
        // The page the open cover lies beside.
        Rectangle { anchors.fill: parent; visible: root.swing > 0; color: Theme.paper }
        PageFace {
            id: rightFace
            onLeft: false
            x: 0
            width: bookItem.width; height: bookItem.height
            visible: exists && (root.spineRight ? root.swing >= 0.5 : root.swing > 0 || root.loose)
            page: root.rightPage
            session: root.session
            decodeHeight: root.decodeHeight
            // In a right-to-left comic this is the inside of the cover.
            transform: [
                Translate { x: root.spineRight ? bookItem.width : 0 },
                Swing { angle: root.spineRight ? -180 * (1 - root.swing) : 0 }
            ]
            z: root.spineRight || root.loose ? 3 : 0
            opacity: root.loose ? 1 - Math.min(1, root.t * 2.2) : 1
        }
        PageFace {
            id: leftFace
            onLeft: true
            x: 0
            width: bookItem.width; height: bookItem.height
            visible: exists && (root.spineRight ? root.swing > 0 || root.loose : root.swing >= 0.5)
            page: root.leftPage
            session: root.session
            decodeHeight: root.decodeHeight
            transform: [
                Translate { x: root.spineRight ? 0 : -bookItem.width },
                Swing { angle: root.spineRight ? 0 : 180 * (1 - root.swing) }
            ]
            z: root.spineRight && !root.loose ? 0 : 3
            opacity: root.loose ? 1 - Math.min(1, root.t * 2.2) : 1
        }
        component Swing: Rotation {
            origin.x: root.spineRight ? bookItem.width : 0
            origin.y: bookItem.height / 2
            axis { x: 0; y: 1; z: 0 }
            distanceToPlane: bookItem.height * 2.2
        }
        Item {   // the cover
            id: cover
            anchors.fill: parent
            visible: root.swing < 0.5
            z: 2
            transform: Swing { angle: root.swing * (root.spineRight ? 180 : -180) }
            Rectangle { anchors.fill: parent; color: Theme.panel; radius: 2 }
            Art { source: root.source }
            Art { visible: root.over > 90; source: root.backSource }
            Rectangle {   // light slides across while it turns
                anchors.fill: parent
                opacity: bookItem.arc * 0.5
                gradient: Gradient {
                    orientation: Gradient.Horizontal
                    GradientStop { position: 0; color: "#66000000" }
                    GradientStop { position: 0.5; color: "#00FFFFFF" }
                    GradientStop { position: 1; color: "#557FDCFF" }
                }
            }
        }
    }
}
