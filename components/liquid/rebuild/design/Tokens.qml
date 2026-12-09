pragma Singleton
import QtQuick

QtObject {
    property string scheme: "light"
    property string profile: "solid"
    property bool reducedMotion: false

    readonly property bool dark: scheme === "dark"
    readonly property bool opticsAvailable: profile === "frost" || profile === "liquid"
    readonly property color ink: dark ? "#f4f7fa" : "#17222e"
    readonly property color muted: dark ? "#c1ccd9" : "#445569"
    readonly property color subtle: dark ? "#9baabb" : "#586779"
    readonly property color paper: dark ? "#1c2633" : "#f9fafc"
    readonly property color well: dark ? "#273545" : "#e9edf3"
    readonly property color rule: dark ? "#455263" : "#ccd5e0"
    readonly property color focus: dark ? "#a4d5fb" : "#24618f"
    readonly property color approval: "#ffd139"
    readonly property color hover: dark ? "#50b0c9e5" : "#28556e85"
    readonly property color pressed: dark ? "#70b5cce6" : "#40556982"

    readonly property string fontFamily: Qt.fontFamilies().includes("Inter") ? "Inter" : "sans-serif"
    readonly property string monoFamily: Qt.fontFamilies().includes("IBM Plex Mono") ? "IBM Plex Mono" : "monospace"
    readonly property url wallpaper: Qt.resolvedUrl("../../design/wallpaper.jpg")
    readonly property int bodySize: 14
    readonly property int metadataSize: 12
    readonly property int titleSize: 23
    readonly property int controlHeight: 38
    readonly property int panelRadius: 28
    readonly property int windowRadius: 24
    readonly property int hoverDuration: reducedMotion ? 0 : 110

    function icon(name, tone = dark ? "light" : "dark") {
        return name ? Qt.resolvedUrl("../../design/icons/" + name + "-" + tone + ".svg") : ""
    }

    function surfaceTint(role) {
        if (role === "canvas")
            return paper
        if (!opticsAvailable)
            return dark ? "#2c3b4e" : "#e5eaf2"
        if (role === "chrome")
            return dark ? "#9b213247" : "#94d7e2ee"
        if (role === "dock")
            return dark ? "#9a25364c" : "#a6d7e3f0"
        return dark ? "#dd233143" : "#e1eef4fa"
    }

    function surfaceRim(role) {
        if (role === "canvas")
            return rule
        return dark ? "#7892acc9" : "#c2ffffff"
    }
}
