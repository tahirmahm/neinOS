#version 440

layout(location = 0) in vec2 qt_TexCoord0;
layout(location = 0) out vec4 fragColor;
layout(binding = 1) uniform sampler2D specimen;

layout(std140, binding = 0) uniform buf {
    mat4 qt_Matrix;
    float qt_Opacity;
    float optical;
    float darkSurface;
    float cornerRadius;
    vec2 sampleOrigin;
    vec2 sampleSpan;
    vec2 sampleSize;
    vec2 surfaceSize;
} ubuf;

void main() {
    vec2 uv = qt_TexCoord0;
    vec2 centered = uv - 0.5;
    float radius = max(1.0, min(ubuf.cornerRadius, min(ubuf.surfaceSize.x, ubuf.surfaceSize.y) * 0.5));
    vec2 nearCorner = max(abs(centered) * ubuf.surfaceSize - ubuf.surfaceSize * 0.5 + radius, 0.0) / radius;
    float cornerDistance = dot(nearCorner * nearCorner, nearCorner * nearCorner);
    float mask = 1.0 - smoothstep(0.94, 1.07, cornerDistance);
    vec2 edgeDist = (0.5 - abs(centered)) * ubuf.surfaceSize;
    float edge = 1.0 - smoothstep(0.0, 20.0, min(edgeDist.x, edgeDist.y));
    vec2 displacement = centered * (7.5 * edge * edge - 1.5) * ubuf.optical;
    vec2 origin = ubuf.sampleOrigin + uv * ubuf.sampleSpan + displacement / ubuf.sampleSize;
    vec2 kernel = vec2(mix(4.0, 2.5, ubuf.optical)) / ubuf.sampleSize;
    vec3 blurred = texture(specimen, origin).rgb * 0.24;
    blurred += (texture(specimen, origin + vec2(kernel.x, 0.0)).rgb +
                texture(specimen, origin - vec2(kernel.x, 0.0)).rgb +
                texture(specimen, origin + vec2(0.0, kernel.y)).rgb +
                texture(specimen, origin - vec2(0.0, kernel.y)).rgb) * 0.12;
    blurred += (texture(specimen, origin + kernel).rgb + texture(specimen, origin - kernel).rgb +
                texture(specimen, origin + vec2(kernel.x, -kernel.y)).rgb +
                texture(specimen, origin + vec2(-kernel.x, kernel.y)).rgb) * 0.07;
    vec3 tint = mix(vec3(0.984, 0.980, 0.969), vec3(0.141, 0.169, 0.192), ubuf.darkSurface);
    vec3 glass = mix(blurred, tint, mix(0.72, 0.59, ubuf.optical));
    float rim = (1.0 - smoothstep(0.0, 2.2, min(edgeDist.x, edgeDist.y))) * (1.0 - uv.y);
    glass = mix(glass, vec3(1.0), rim * (0.12 + 0.27 * ubuf.optical));
    float alpha = mask * ubuf.qt_Opacity;
    fragColor = vec4(glass * alpha, alpha);
}
