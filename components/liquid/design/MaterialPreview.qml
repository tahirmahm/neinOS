import QtQuick

Item {
    id: preview
    property string profile: "Solid"
    readonly property bool effectsAvailable: GraphicsInfo.api === GraphicsInfo.OpenGL ||
        GraphicsInfo.api === GraphicsInfo.Vulkan || GraphicsInfo.api === GraphicsInfo.Metal ||
        GraphicsInfo.api === GraphicsInfo.Direct3D11
    readonly property bool isOptical: effectsAvailable && profile === "Liquid"
    readonly property bool isSampled: effectsAvailable && (profile === "Frost" || isOptical)
    implicitWidth: 400
    implicitHeight: 196
    clip: true

    Item {
        id: samplePixels
        anchors.fill: parent
        Rectangle { anchors.fill: parent; color: "#31465b" }
        Image {
            anchors.fill: parent
            source: "wallpaper.jpg"
            fillMode: Image.PreserveAspectCrop
        }
        Column {
            anchors.fill: parent
            Repeater {
                model: 6
                delegate: Row {
                    id: strip
                    required property int index
                    readonly property int rowNumber: index
                    width: samplePixels.width
                    height: samplePixels.height / 6
                    Repeater {
                        model: 9
                        delegate: Rectangle {
                            required property int index
                            width: samplePixels.width / 9
                            height: strip.height
                            color: (index + strip.rowNumber) % 2 ? "#b0e7e5df" : "#b025343f"
                        }
                    }
                }
            }
        }
    }

    ShaderEffectSource {
        id: sampleTexture
        sourceItem: preview.isSampled ? samplePixels : null
        visible: false
        live: false
        onSourceItemChanged: if (sourceItem) scheduleUpdate()
    }
    onWidthChanged: if (isSampled) sampleTexture.scheduleUpdate()
    onHeightChanged: if (isSampled) sampleTexture.scheduleUpdate()

    Item {
        id: patch
        width: Math.min(preview.width * 0.72, 360)
        height: 96
        anchors.centerIn: parent

        ContinuousSurface {
            anchors.fill: parent
            visible: !preview.isSampled
            radius: Tokens.panelRadius
        }
        Loader {
            anchors.fill: parent
            active: preview.isSampled
            sourceComponent: ShaderEffect {
                property variant specimen: sampleTexture
                property real optical: preview.isOptical ? 1 : 0
                property real darkSurface: Tokens.dark ? 1 : 0
                property real cornerRadius: Tokens.panelRadius
                property vector2d sampleOrigin: Qt.vector2d(patch.x / preview.width, patch.y / preview.height)
                property vector2d sampleSpan: Qt.vector2d(patch.width / preview.width, patch.height / preview.height)
                property vector2d sampleSize: Qt.vector2d(preview.width, preview.height)
                property vector2d surfaceSize: Qt.vector2d(patch.width, patch.height)
                fragmentShader: "material.frag.qsb"
            }
        }
        Row {
            anchors.centerIn: parent
            spacing: 12
            Image {
                source: Tokens.icon("mark")
                width: 31
                height: 28
                fillMode: Image.PreserveAspectFit
                anchors.verticalCenter: parent.verticalCenter
            }
            Text {
                text: preview.isSampled ? preview.profile : qsTr("Solid")
                font.family: Tokens.fontFamily
                font.pixelSize: Tokens.headingSize
                font.weight: Font.DemiBold
                color: Tokens.text
                anchors.verticalCenter: parent.verticalCenter
            }
        }
    }
}
