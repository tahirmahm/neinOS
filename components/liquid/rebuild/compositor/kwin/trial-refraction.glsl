/* SPDX-License-Identifier: GPL-3.0-or-later */

uniform int trialRefraction;
uniform vec2 trialLensSize;

vec4 trialRefract(vec2 at, out float weight)
{
    vec2 halfSize = trialLensSize * 0.5;
    float cornerRadius = min(23.0, min(halfSize.x, halfSize.y) * 0.5);
    vec2 position = at * trialLensSize - halfSize;
    vec2 corner = abs(position) - halfSize + vec2(cornerRadius);
    vec2 rounded = max(corner, vec2(0.0));
    float roundedLength = length(rounded);
    float distance = roundedLength + min(max(corner.x, corner.y), 0.0) - cornerRadius;
    vec2 normal = roundedLength > 0.001
        ? rounded / roundedLength * sign(position)
        : (corner.x > corner.y ? vec2(sign(position.x), 0.0) : vec2(0.0, sign(position.y)));
    float bevel = 1.0 - clamp(max(-distance, 0.0) / 28.0, 0.0, 1.0);
    float profile = 1.0 - sqrt(max(1.0 - bevel * bevel, 0.0));
    weight = smoothstep(0.0, 0.65, bevel);
    vec3 surface = normalize(vec3(normal * profile, 1.0));
    float magnitude = 24.0 * profile;
    vec2 lensShift = -normal * (30.0 * profile) / trialLensSize;
    return processSample(texUnit, at, surface, 1.42, 0.08, magnitude,
                         1.0 / trialLensSize, lensShift);
}
