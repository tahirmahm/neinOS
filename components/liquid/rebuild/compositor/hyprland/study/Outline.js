.pragma library

// Continuous outline adapted from MacShell GlassShape.js, revision a4144b3.
function svg(width, height, radius) {
    const r = Math.max(0.5, Math.min(radius * 1.12, width / 2, height / 2))
    const handle = r * 0.66
    const right = width - r
    const bottom = height - r
    return `M ${r} 0 L ${right} 0 C ${right + handle} 0 ${width} ${r - handle} ${width} ${r}
            L ${width} ${bottom} C ${width} ${bottom + handle} ${right + handle} ${height} ${right} ${height}
            L ${r} ${height} C ${r - handle} ${height} 0 ${bottom + handle} 0 ${bottom}
            L 0 ${r} C 0 ${r - handle} ${r - handle} 0 ${r} 0 Z`
}
