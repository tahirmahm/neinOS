// SPDX-License-Identifier: MIT
// Port of the liquid-rust pyramid.wgsl 13-tap downsample. See LICENSE.liquid-rust.
#version 300 es
precision highp float;

uniform sampler2D source;
in vec2 uv;
out vec4 fragment;

void main() {
    vec2 t = 1.0 / vec2(textureSize(source, 0));
    vec4 corners = texture(source, uv + vec2(-2.0, -2.0) * t)
                 + texture(source, uv + vec2( 2.0, -2.0) * t)
                 + texture(source, uv + vec2(-2.0,  2.0) * t)
                 + texture(source, uv + vec2( 2.0,  2.0) * t);
    vec4 edges = texture(source, uv + vec2( 0.0, -2.0) * t)
               + texture(source, uv + vec2(-2.0,  0.0) * t)
               + texture(source, uv + vec2( 2.0,  0.0) * t)
               + texture(source, uv + vec2( 0.0,  2.0) * t);
    vec4 inner = texture(source, uv + vec2(-1.0, -1.0) * t)
               + texture(source, uv + vec2( 1.0, -1.0) * t)
               + texture(source, uv + vec2(-1.0,  1.0) * t)
               + texture(source, uv + vec2( 1.0,  1.0) * t);
    fragment = corners * 0.03125 + edges * 0.0625 + (inner + texture(source, uv)) * 0.125;
}
