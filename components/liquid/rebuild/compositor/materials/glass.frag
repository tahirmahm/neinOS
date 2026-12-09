// SPDX-License-Identifier: MIT
// Simplified one-surface port of liquid-rust glass.wgsl. See LICENSE.liquid-rust.
#version 300 es
precision highp float;

uniform sampler2D source;
uniform sampler2D frostFine;
uniform sampler2D frostCoarse;
uniform int mode;
in vec2 uv;
out vec4 fragment;

vec3 roundedField(vec2 p, vec2 halfExtent, float radius, float exponent) {
    vec2 side = mix(vec2(-1.0), vec2(1.0), greaterThanEqual(p, vec2(0.0)));
    vec2 w = abs(p) - (halfExtent - radius);
    float g = max(w.x, w.y);
    if (g > 0.0) {
        vec2 q = max(w, vec2(1.0e-7));
        float distanceFromCenter = pow(dot(pow(q, vec2(exponent)), vec2(1.0)), 1.0 / exponent);
        vec2 gradient = pow(q / distanceFromCenter, vec2(exponent - 1.0));
        float gradientLength = length(gradient);
        return vec3((distanceFromCenter - radius) / gradientLength, side * gradient / gradientLength);
    }
    vec2 softened = exp((w - g) / 8.0);
    return vec3(g - radius, side * normalize(softened));
}

float bevelSlope(float depthFraction) {
    float u = 1.0 - depthFraction;
    float u3 = u * u * u;
    return u3 * pow(max(1.0 - u3 * u, 1.0e-5), -0.75);
}

float refractOffset(float slope) {
    float theta = atan(slope);
    return tan(theta - asin(clamp(sin(theta) / 1.5, -1.0, 1.0)));
}

void main() {
    vec3 clear = texture(source, uv).rgb;
    if (mode == 0) {
        fragment = vec4(clear, 1.0);
        return;
    }

    vec2 size = vec2(textureSize(source, 0));
    vec3 field = roundedField(gl_FragCoord.xy - size / 2.0, vec2(260.0, 140.0), 36.0, 2.79);
    float coverage = clamp(0.5 - field.x, 0.0, 1.0);
    vec2 sampleUv = uv;
    float t = clamp(-field.x / 24.0, 0.0, 1.0);
    if (mode == 2 && coverage > 0.0 && t < 1.0) {
        sampleUv -= field.yz * 16.0 * refractOffset(bevelSlope(t)) / size;
    }

    vec3 glass = mix(texture(frostFine, sampleUv).rgb, texture(frostCoarse, sampleUv).rgb, 0.65);
    glass = mix(glass, vec3(0.79, 0.88, 0.95), 0.13);
    float facing = dot(field.yz, normalize(vec2(-0.49, 0.87)));
    float rim = exp(min(field.x, 0.0) * 0.96) * (0.25 + 0.75 * max(facing, 0.0));
    glass = mix(glass, vec3(0.97, 0.99, 1.0), 0.54 * rim);
    fragment = vec4(mix(clear, glass, coverage), 1.0);
}
