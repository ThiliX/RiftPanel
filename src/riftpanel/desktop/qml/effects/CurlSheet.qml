import QtQuick

// Draws one turning sheet. Geometry comes from the lifted corner's position.
ShaderEffect {
    id: sheet
    // Textures (PageFace items with layers enabled).
    property var frontPage
    property var backPage
    // In sheet space: spine at x = 0, y down.
    property real sheetWidth: 1
    property real sheetHeight: 1
    property point origin
    property point corner      // where the lifted corner rests
    property point lifted      // where it is now
    property real maxRadius: 60
    property real shadow: 0.6
    property bool mirror: false
    property bool blank: false

    readonly property real dx: corner.x - lifted.x
    readonly property real dy: corner.y - lifted.y
    readonly property real span: Math.hypot(dx, dy)
    readonly property real nx: span > 0.01 ? dx / span : 1
    readonly property real ny: span > 0.01 ? dy / span : 0
    // Largest curl that keeps both ends of the spine flat, so paper never tears off.
    readonly property real spineRoom: Math.min(
        2 * (corner.x * nx + corner.y * ny),
        2 * (corner.x * nx + (corner.y - sheetHeight) * ny)) - span

    readonly property vector2d itemSize: Qt.vector2d(width, height)
    readonly property vector2d pageOrigin: Qt.vector2d(origin.x, origin.y)
    readonly property vector2d pageSize: Qt.vector2d(sheetWidth, sheetHeight)
    readonly property real radius: Math.max(0, Math.min(maxRadius, span * 0.3, spineRoom / Math.PI))
    readonly property vector2d foldNormal: Qt.vector2d(nx, ny)
    readonly property vector2d foldPoint: {
        const t = (span + Math.PI * radius) / 2
        return Qt.vector2d(corner.x - nx * t, corner.y - ny * t)
    }
    readonly property real mirrored: mirror ? 1 : 0
    readonly property real blankBack: blank ? 1 : 0
    readonly property real shadowStrength:
        shadow * Math.sqrt(Math.max(0, Math.sin(Math.PI * Math.min(1, span / (2 * sheetWidth)))))

    fragmentShader: Qt.resolvedUrl("../../shaders/page_curl.frag.qsb")
}
