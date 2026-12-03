import QtQuick
import "../components"

// An open book. Three spreads stay loaded (previous, current, next); turning
// animates the real page items, so nothing is decoded during an animation.
Item {
    id: book

    readonly property bool single: reader.singlePage
    readonly property bool rtl: reader.rightToLeft
    readonly property int current: reader.spreadIndex

    // ---- page size -------------------------------------------------------
    property real edge: 40
    readonly property real slots: single ? 1 : 2
    readonly property real pageHeight: Math.max(80, Math.round(Math.min(
        height - 2 * edge, (width - 2 * edge) / (slots * reader.pageAspect))))
    readonly property real pageWidth: Math.max(50, Math.round(pageHeight * reader.pageAspect))
    readonly property size layerSize: {
        const k = Math.min(2, zoom) * Screen.devicePixelRatio
        return Qt.size(Math.ceil(pageWidth * k), Math.ceil(pageHeight * k))
    }
    readonly property int wantedDecode: Math.ceil(pageHeight * Screen.devicePixelRatio / 256) * 256
    property int decodeHeight: 0
    onWantedDecodeChanged: settle.restart()
    // Zoomed pages load sharper, but only the open spread, to limit memory.
    readonly property int wantedSharp: Math.max(wantedDecode, Math.min(4096,
        Math.ceil(pageHeight * zoom * Screen.devicePixelRatio / 512) * 512))
    property int sharpHeight: 0
    onWantedSharpChanged: settle.restart()
    Timer {
        id: settle
        interval: 150
        running: true
        onTriggered: {
            book.decodeHeight = book.wantedDecode
            book.sharpHeight = book.zoom > 1 ? book.wantedSharp : book.wantedDecode
            reader.setDecodeHeight(book.wantedDecode)
        }
    }

    // ---- zoom and pan --------------------------------------------------------
    readonly property real maxZoom: 5
    property real zoom: 1
    property real panX: 0
    property real panY: 0
    readonly property bool zoomed: zoom > 1
    property bool panning: false
    readonly property real spareX: Math.max(0, ((body.hasLeft && body.hasRight ? 2 : 1) * pageWidth * zoom - width) / 2)
    readonly property real spareY: Math.max(0, (pageHeight * zoom - height) / 2)

    function panTo(x, y) {
        panX = Math.max(-spareX, Math.min(spareX, x))
        panY = Math.max(-spareY, Math.min(spareY, y))
    }
    // The point under (x, y) stays where it is.
    function zoomTo(value, x, y) {
        const next = value < 1.02 ? 1 : Math.min(maxZoom, value)
        if (next === zoom) return
        if (dragging) cancelTurn()
        const fx = x - width / 2, fy = y - height / 2, ratio = next / zoom
        zoom = next
        panTo(fx - (fx - panX) * ratio, fy - (fy - panY) * ratio)
    }
    function zoomBy(factor) { zoomTo(zoom * factor, width / 2, height / 2) }
    function resetZoom() { zoomTo(1, width / 2, height / 2) }
    // Start each page at its top, on the side where reading begins.
    function panToStart() { if (zoomed) panTo(rtl ? -spareX : spareX, spareY) }
    onSpareXChanged: panTo(panX, panY)
    onSpareYChanged: panTo(panX, panY)
    Connections {
        target: reader
        function onSpreadChanged() { book.panToStart() }
    }

    // ---- shader availability -------------------------------------------------
    readonly property bool gpu: GraphicsInfo.api !== GraphicsInfo.Software
                                && GraphicsInfo.api !== GraphicsInfo.Unknown
    readonly property bool shaderFailed: curlLoader.item ? curlLoader.item.status === ShaderEffect.Error : false
    readonly property bool curling: gpu && appSettings.pageEffect === "curl" && !shaderFailed

    readonly property bool instant: appSettings.pageEffect === "none" || Theme.still

    // ---- turn state ----------------------------------------------------------
    property bool turning: false
    property bool dragging: false
    property int target: 0
    property bool sheetOnLeft: false   // side the sheet rests on before a forward lift
    property bool reversed: false      // single page going back: the sheet returns
    property var frontFace: null
    property var backFace: null
    property point corner: Qt.point(pageWidth, pageHeight)
    property point lifted: corner
    property point fromPoint
    property point toPoint
    property real arc: 0
    property bool commitOnEnd: false
    property real t: 0
    // 0 = resting on its own side, 1 = fully turned.
    readonly property real progress: Math.max(0, Math.min(1, (pageWidth - lifted.x) / (2 * pageWidth)))

    readonly property real foldShade: appSettings.shadowStrength * (1 - Math.abs(Math.cos(Math.PI * progress)))

    onTChanged: if (turning && !dragging) lifted = constrain(Qt.point(
        fromPoint.x + (toPoint.x - fromPoint.x) * t,
        fromPoint.y + (toPoint.y - fromPoint.y) * t
            + (corner.y > 0 ? -1 : 1) * arc * Math.sin(Math.PI * t)))

    // The corner can never be pulled further from the spine than the paper reaches.
    function constrain(p) {
        let x = p.x, y = p.y
        for (let i = 0; i < 4; ++i) {
            for (const spineY of [0, pageHeight]) {
                const reach = Math.hypot(corner.x, corner.y - spineY)
                const d = Math.hypot(x, y - spineY)
                if (d > reach) { x *= reach / d; y = spineY + (y - spineY) * reach / d }
            }
        }
        return Qt.point(x, y)
    }

    function faceFor(spread, left) {
        const layer = spreads.itemAt(((spread % 3) + 3) % 3)
        return layer ? (left ? layer.leftFace : layer.rightFace) : null
    }

    function begin(delta, fromBottom) {
        finishNow()
        const next = current + delta
        if (next < 0 || next >= reader.spreadCount) return false
        target = next
        reversed = single && delta < 0
        sheetOnLeft = single ? rtl : ((delta > 0) === rtl)
        corner = Qt.point(pageWidth, fromBottom ? pageHeight : 0)
        frontFace = faceFor(reversed ? next : current, sheetOnLeft)
        backFace = single ? frontFace : faceFor(next, !sheetOnLeft)
        lifted = reversed ? Qt.point(-pageWidth, corner.y) : corner
        turning = true
        return true
    }

    function animateTo(commit, duration, arcHeight) {
        fromPoint = lifted
        const turned = commit !== reversed
        toPoint = turned ? Qt.point(-pageWidth, corner.y) : corner
        arc = arcHeight
        commitOnEnd = commit
        dragging = false
        mover.duration = duration
        mover.restart()
    }

    function turn(delta) {
        if (book.instant) {
            const next = current + delta
            if (next < 0 || next >= reader.spreadCount) return
            finishNow()
            sounds.play("page_turn")
            reader.goToSpread(next)
            return
        }
        if (!begin(delta, true)) return
        sounds.play("page_turn")
        animateTo(true, appSettings.animationMs, pageHeight * 0.14)
    }

    // "left" and "right" are physical sides, so they also suit right-to-left books.
    function turnSide(left) { turn(left === rtl ? 1 : -1) }

    function finish() {
        if (!turning) return
        const commit = commitOnEnd
        turning = false
        if (commit) reader.goToSpread(target)
        lifted = corner
    }
    function finishNow() {
        if (!turning) return
        if (dragging) { dragging = false; commitOnEnd = false }
        mover.stop()
        finish()
    }
    function cancelTurn() {
        if (turning) { commitOnEnd = false; dragging = false; mover.stop(); finish() }
    }
    // A layout change mid-turn would move pages under the animation.
    onPageWidthChanged: cancelTurn()
    onPageHeightChanged: cancelTurn()
    Connections {
        target: reader
        function onLayoutChanged() { book.cancelTurn() }
        function onComicChanged() { book.cancelTurn(); book.resetZoom() }
    }

    NumberAnimation {
        id: mover
        target: book; property: "t"
        from: 0; to: 1
        easing.type: Easing.InOutSine
        onFinished: book.finish()
    }

    // ---- the book --------------------------------------------------------------
    Item {
        id: body
        // Covers and other lone pages sit in the middle of the window.
        readonly property int shown: book.turning && !book.dragging && book.commitOnEnd ? book.target : book.current
        readonly property bool restsLeft: reader.revision >= 0 && reader.pageAt(book.current, "left") >= 0
        readonly property bool restsRight: reader.revision >= 0 && reader.pageAt(book.current, "right") >= 0
        readonly property bool hasLeft: reader.revision >= 0 && reader.pageAt(shown, "left") >= 0
        readonly property bool hasRight: reader.revision >= 0 && reader.pageAt(shown, "right") >= 0
        property real shift: hasLeft === hasRight ? 0 : (hasRight ? -book.pageWidth / 2 : book.pageWidth / 2)
        Behavior on shift {
            enabled: book.turning
            NumberAnimation { duration: appSettings.animationMs; easing.type: Easing.InOutSine }
        }
        width: book.pageWidth * 2
        height: book.pageHeight
        x: Math.round((book.width - width) / 2 + shift)
        y: Math.round((book.height - height) / 2)
        // Zoom around the middle of the window, then pan.
        transform: [
            Scale {
                origin.x: book.width / 2 - body.x
                origin.y: book.height / 2 - body.y
                xScale: body.shownZoom; yScale: body.shownZoom
            },
            Translate { x: body.shownX; y: body.shownY }
        ]
        property real shownZoom: book.zoom
        property real shownX: book.panX
        property real shownY: book.panY
        component Glide: NumberAnimation { duration: Theme.quick; easing.type: Easing.OutQuad }
        Behavior on shownZoom { Glide { } }
        Behavior on shownX { enabled: !book.panning; Glide { } }
        Behavior on shownY { enabled: !book.panning; Glide { } }

        // Soft shadow under the book.
        Repeater {
            model: 10
            Rectangle {
                required property int index
                readonly property bool l: body.restsLeft
                readonly property bool r: body.restsRight
                x: (l ? 0 : book.pageWidth) - index * 2
                width: ((l ? 1 : 0) + (r ? 1 : 0)) * book.pageWidth + index * 4
                y: 6 - index
                height: book.pageHeight + index * 3
                radius: 4 + index * 2
                color: "#0D000000"
            }
        }
        // Stacked page edges: thicker on the side with more pages.
        Repeater {
            model: book.single ? 0 : 12
            Rectangle {
                required property int index
                readonly property bool onLeft: index >= 6
                readonly property int depth: index % 6
                readonly property real read: reader.spreadCount > 1 ? book.current / (reader.spreadCount - 1) : 0
                readonly property real share: (onLeft !== book.rtl) ? read : 1 - read
                visible: depth < Math.round(share * 6) && (onLeft ? body.restsLeft : body.restsRight)
                x: onLeft ? -(depth + 1) * 1.5 : body.width + depth * 1.5
                y: depth * 0.7
                width: 1.5
                height: book.pageHeight - depth * 1.4
                color: depth % 2 ? "#B9B2A3" : "#DDD6C7"
            }
        }

        component Foldable: Rotation {
            required property bool active
            required property bool leftSide
            origin.x: leftSide ? book.pageWidth : 0
            origin.y: book.pageHeight / 2
            axis { x: 0; y: 1; z: 0 }
            distanceToPlane: book.pageHeight * 4
            angle: {
                if (!active) return 0
                const a = book.progress < 0.5 ? book.progress * 180 : (1 - book.progress) * 180
                return leftSide ? a : -a
            }
        }

        Repeater {
            id: spreads
            model: 3
            Item {
                id: layerItem
                required property int index
                // The spread among previous/current/next that this layer is keyed to.
                readonly property int spread: {
                    const first = book.current - 1
                    return first + (((index - first) % 3) + 3) % 3
                }
                readonly property alias leftFace: leftPage
                readonly property alias rightFace: rightPage

                function shows(left) {
                    if (!book.turning) return spread === book.current
                    if (book.single) return spread === (book.reversed ? book.current : book.target)
                    return spread === (left === book.sheetOnLeft ? book.target : book.current)
                }
                function folding(face) {
                    return book.turning && !book.curling
                        && ((face === book.frontFace && book.progress < 0.5)
                            || (!book.single && face === book.backFace && book.progress >= 0.5))
                }
                readonly property bool leftFolds: folding(leftPage)
                readonly property bool rightFolds: folding(rightPage)
                z: leftFolds || rightFolds ? 2 : 0

                PageFace {
                    id: leftPage
                    onLeft: true
                    width: book.pageWidth; height: book.pageHeight
                    page: reader.revision >= 0 ? reader.pageAt(layerItem.spread, "left") : -1
                    session: reader.session
                    decodeHeight: layerItem.spread === book.current ? book.sharpHeight : book.decodeHeight
                    visible: exists && (layerItem.shows(true) || layerItem.leftFolds)
                    z: layerItem.leftFolds ? 2 : 0
                    layer.enabled: book.curling && (book.turning || !book.zoomed)
                    layer.smooth: true
                    layer.textureSize: book.layerSize
                    shade: layerItem.leftFolds ? book.foldShade : 0
                    transform: Foldable { active: layerItem.leftFolds; leftSide: true }
                }
                PageFace {
                    id: rightPage
                    onLeft: false
                    x: book.pageWidth
                    width: book.pageWidth; height: book.pageHeight
                    page: reader.revision >= 0 ? reader.pageAt(layerItem.spread, "right") : -1
                    session: reader.session
                    decodeHeight: layerItem.spread === book.current ? book.sharpHeight : book.decodeHeight
                    visible: exists && (layerItem.shows(false) || layerItem.rightFolds)
                    z: layerItem.rightFolds ? 2 : 0
                    layer.enabled: book.curling && (book.turning || !book.zoomed)
                    layer.smooth: true
                    layer.textureSize: book.layerSize
                    shade: layerItem.rightFolds ? book.foldShade : 0
                    transform: Foldable { active: layerItem.rightFolds; leftSide: false }
                }
            }
        }

        // ---- curl (GPU) ------------------------------------------------------------
        Loader {
            id: curlLoader
            active: book.gpu && appSettings.pageEffect === "curl"
            z: 3
            readonly property real margin: Math.round(book.pageHeight * 0.4)
            x: -margin; y: -margin
            width: body.width + 2 * margin
            height: body.height + 2 * margin
            sourceComponent: CurlSheet {
                visible: book.turning && status !== ShaderEffect.Error
                frontPage: book.frontFace
                backPage: book.backFace
                sheetWidth: book.pageWidth
                sheetHeight: book.pageHeight
                origin: Qt.point(curlLoader.margin + book.pageWidth, curlLoader.margin)
                corner: book.corner
                lifted: book.lifted
                maxRadius: book.pageWidth * (0.04 + 0.24 * appSettings.curlAmount)
                shadow: appSettings.shadowStrength
                mirror: book.sheetOnLeft
                blank: book.single
                // A single sheet has nowhere to land, so it fades as it leaves.
                opacity: book.single ? Math.min(1, (1 - book.progress) * 5) : 1
            }
        }

        // ---- fold fallback: blank underside and moving shadow ---------------------------
        Rectangle {
            visible: book.turning && !book.curling && book.single && book.progress >= 0.5
            z: 3
            readonly property real reach: book.pageWidth * Math.abs(Math.cos(Math.PI * book.progress))
            width: reach
            height: book.pageHeight
            x: book.sheetOnLeft ? book.pageWidth : book.pageWidth - reach
            color: Theme.paper
            opacity: Math.min(1, (1 - book.progress) * 4)
        }
        Rectangle {
            visible: book.turning && !book.curling
            z: 1
            width: book.pageWidth
            height: book.pageHeight
            x: (book.progress < 0.5) === book.sheetOnLeft ? 0 : book.pageWidth
            color: "black"
            opacity: book.foldShade * 0.5
        }
    }

    // ---- mouse -----------------------------------------------------------------------
    MouseArea {
        id: mouse
        anchors.fill: parent
        hoverEnabled: true
        property point press
        property bool pressedLeft
        property point grab
        property real lastX
        property real lastTime
        property real velocity: 0
        cursorShape: book.dragging || book.panning ? Qt.ClosedHandCursor : book.zoomed ? Qt.OpenHandCursor : Qt.ArrowCursor

        function sheetX(x) {
            const local = x - body.x - book.pageWidth
            return book.sheetOnLeft ? -local : local
        }
        onPressed: event => {
            press = Qt.point(event.x, event.y)
            pressedLeft = event.x < width / 2
            velocity = 0
            if (book.zoomed) { book.panning = true; grab = Qt.point(book.panX, book.panY) }
        }
        onPositionChanged: event => {
            if (!pressed) return
            if (book.panning) {
                book.panTo(grab.x + event.x - press.x, grab.y + event.y - press.y)
                return
            }
            if (!book.dragging) {
                if (book.instant) return
                if (Math.abs(event.x - press.x) < 8) return
                if (!book.begin(pressedLeft === book.rtl ? 1 : -1, press.y > height / 2)) return
                book.dragging = true
                grab = Qt.point(book.lifted.x - sheetX(press.x), book.lifted.y - press.y)
                lastX = event.x
                lastTime = Date.now()
                sounds.play("page_turn")
            }
            const now = Date.now()
            if (now > lastTime) {
                velocity = 0.6 * velocity + 0.4 * (sheetX(event.x) - sheetX(lastX)) / (now - lastTime)
                lastX = event.x
                lastTime = now
            }
            book.lifted = book.constrain(Qt.point(sheetX(event.x) + grab.x, event.y + grab.y))
        }
        onReleased: event => {
            if (book.panning) { book.panning = false; return }
            if (!book.dragging) {
                if (Math.abs(event.x - press.x) < 8) book.turnSide(pressedLeft)
                return
            }
            // A quick flick decides; otherwise whichever side the corner is nearer.
            const flick = Date.now() - lastTime < 80 ? velocity : 0
            const turned = Math.abs(flick) > 0.4 ? flick < 0 : book.progress > 0.5
            const left = turned ? 1 - book.progress : book.progress
            book.animateTo(turned !== book.reversed, Math.max(180, appSettings.animationMs * left), 0)
        }
        onCanceled: { book.panning = false; book.cancelTurn() }
        onWheel: event => {
            if (event.modifiers & Qt.ControlModifier)
                book.zoomTo(book.zoom * Math.pow(1.0015, event.angleDelta.y), event.x, event.y)
            else if (book.zoomed)
                book.panTo(book.panX + event.angleDelta.x, book.panY + event.angleDelta.y)
        }
    }
}
