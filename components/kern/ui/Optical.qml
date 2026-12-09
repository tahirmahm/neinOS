pragma Singleton
import QtQuick

QtObject {
    readonly property bool dark: Qt.styleHints.colorScheme === Qt.ColorScheme.Dark
    readonly property color ink: dark ? "#f8f8f9" : "#101114"
    readonly property color secondary: dark ? "#c8c9cd" : "#545966"
    readonly property color paper: dark ? "#292a2c" : "#fbfbfc"
    readonly property color divider: dark ? "#58595c" : "#c8c9cf"
    readonly property color highlight: "#ffd200"
    readonly property color rim: dark ? "#80aaaab0" : "#d9ffffff"
    readonly property string fontFamily: Qt.fontFamilies().includes("Inter") ? "Inter" : "sans-serif"
    readonly property string mono: Qt.fontFamilies().includes("IBM Plex Mono") ? "IBM Plex Mono" : "monospace"
    function icon(name) { return kern.iconPath + name + (dark ? "-light.svg" : "-dark.svg") }
}
