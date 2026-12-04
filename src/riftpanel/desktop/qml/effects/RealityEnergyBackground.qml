import QtQuick
import "../components"

// The moving energy behind every screen. One shader draws all of it.
Item {
    id: root
    property real strength: 1     // set by the screen being shown
    property real spread: 1
    property bool paused: false   // e.g. while a page turns

    readonly property bool gpu: GraphicsInfo.api !== GraphicsInfo.Software
                                && GraphicsInfo.api !== GraphicsInfo.Unknown
    readonly property bool shown: gpu && appSettings.energyEnabled
    readonly property bool moving: shown && visible && !paused && !Theme.still && appSettings.energySpeed > 0
                                   && Window.window !== null && Window.window.active
                                   && Window.window.visibility !== Window.Minimized

    property real clock: 40
    property real activation: 0   // wakes once, then stays awake
    readonly property bool still: Theme.still
    onStillChanged: if (still) { wake.stop(); wave.stop(); surging.stop(); relax.stop(); activation = 1; ripple = 0; surge = 0; toward = 0 }
    property real ripple: 0
    property point rippleCenter: Qt.point(0.5, 0.5)
    // Where the tendrils gather (window pixels), and how strongly they are drawn there.
    property point anchor: Qt.point(width * 0.7, height * 0.4)
    property real pull: 0
    Behavior on pull { enabled: !Theme.still; NumberAnimation { duration: 1400; easing.type: Easing.InOutSine } }
    // A surge: the tendrils whip towards one point (a comic's cover), glow, and relax.
    // Used when a comic opens or closes, instead of a ring of light.
    // Everything here changes by animating from where it is now, so switching screens
    // quickly never makes the tendrils jump.
    property real surgeX: width / 2
    property real surgeY: height / 2
    property bool gliding: false
    Behavior on surgeX { enabled: root.gliding; NumberAnimation { duration: 700; easing.type: Easing.InOutSine } }
    Behavior on surgeY { enabled: root.gliding; NumberAnimation { duration: 700; easing.type: Easing.InOutSine } }
    property real surge: 0      // 0..1, how strongly they are drawn there right now
    property real toward: 0     // 0 = the home screen's anchor, 1 = the surge's point
    function surgeTo(x, y) {
        if (!shown || Theme.still) return
        relax.stop()
        gliding = surge > 0.02 || toward > 0.02   // already sweeping: glide over to the new place
        surgeX = x
        surgeY = y
        surging.restart()
    }
    // Back on a calm screen: let any sweep fade out smoothly, from wherever it is.
    function settle() {
        if (!surging.running && surge < 0.001 && toward < 0.001) return
        surging.stop()
        relax.restart()
    }
    ParallelAnimation {
        id: relax
        NumberAnimation { target: root; property: "surge"; to: 0; duration: 900; easing.type: Easing.InOutSine }
        NumberAnimation { target: root; property: "toward"; to: 0; duration: 900; easing.type: Easing.InOutSine }
    }
    // Slow and smooth both ways, so the tendrils glide rather than whip.
    SequentialAnimation {
        id: surging
        ParallelAnimation {
            NumberAnimation { target: root; property: "toward"; to: 1; duration: 700; easing.type: Easing.InOutSine }
            NumberAnimation { target: root; property: "surge"; to: 1; duration: 800; easing.type: Easing.InOutSine }
        }
        PauseAnimation { duration: 300 }
        NumberAnimation { target: root; property: "surge"; to: 0; duration: 1800; easing.type: Easing.InOutSine }
        NumberAnimation { target: root; property: "toward"; to: 0; duration: 800; easing.type: Easing.InOutSine }
    }
    readonly property point gatherAt: Qt.point(anchor.x + (surgeX - anchor.x) * toward, anchor.y + (surgeY - anchor.y) * toward)
    function rippleFrom(x, y) {
        if (!shown || Theme.still) return
        rippleCenter = Qt.point(x / width, y / height)
        wave.restart()
    }

    Behavior on strength { enabled: !Theme.still; NumberAnimation { duration: 700; easing.type: Easing.InOutQuad } }
    Behavior on spread { enabled: !Theme.still; NumberAnimation { duration: 900; easing.type: Easing.InOutQuad } }
    Component.onCompleted: if (Theme.still) activation = 1; else wake.start()
    NumberAnimation { id: wake; target: root; property: "activation"; from: 0; to: 1; duration: 2600; easing.type: Easing.OutCubic }
    NumberAnimation { id: wave; target: root; property: "ripple"; from: 1; to: 0; duration: 1300 }
    // Slow movement does not need more than 30 pictures a second. The clock follows real
    // time, not the number of ticks: Windows timers tick unevenly and skip while the app is
    // busy, which used to make the tendrils slow down and speed up.
    property real lastTick: 0
    onMovingChanged: lastTick = 0   // carry on from where they were, without a jump
    Timer {
        interval: 33
        repeat: true
        running: root.moving
        onTriggered: {
            const now = Date.now()
            const seconds = root.lastTick > 0 ? Math.min(0.1, (now - root.lastTick) / 1000) : 0.033
            root.lastTick = now
            root.clock += seconds * appSettings.energySpeed
        }
    }

    // Plain backdrop when the effect is off or there is no graphics card.
    Rectangle {
        anchors.fill: parent
        visible: !root.shown || (loader.item && loader.item.status === ShaderEffect.Error)
        gradient: Gradient {
            orientation: Gradient.Horizontal
            GradientStop { position: 0; color: "#10122B" }
            GradientStop { position: 0.4; color: Theme.background }
            GradientStop { position: 1; color: "#14102E" }
        }
    }
    Loader {
        id: loader
        anchors.fill: parent
        active: root.shown
        sourceComponent: ShaderEffect {
            readonly property vector2d resolution: Qt.vector2d(width, height)
            readonly property vector2d rippleCenter: Qt.vector2d(root.rippleCenter.x, root.rippleCenter.y)
            readonly property real time: root.clock
            readonly property real energy: root.strength * appSettings.energyIntensity * (1 + 0.3 * root.surge)
            readonly property real activation: root.activation
            readonly property real spread: root.spread
            readonly property real ripple: root.ripple
            readonly property real glow: 0.4 + appSettings.energyIntensity
            readonly property vector2d anchor: Qt.vector2d(root.gatherAt.x / Math.max(1, width), root.gatherAt.y / Math.max(1, height))
            readonly property real pull: Math.max(root.pull, root.surge * 0.6)
            blending: false
            visible: status !== ShaderEffect.Error
            fragmentShader: Qt.resolvedUrl("../../shaders/reality_energy.frag.qsb")
        }
    }
}
