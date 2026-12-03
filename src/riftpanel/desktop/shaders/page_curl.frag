#version 440
// Page curl: the sheet is flat up to a fold line, wraps around a cylinder, then
// lies flat again upside down. Each pixel is traced back to the paper above it.
// Works in "sheet space": spine at x = 0, sheet spans 0..pageSize.x, y down.

layout(location = 0) in vec2 qt_TexCoord0;
layout(location = 0) out vec4 fragColor;

layout(std140, binding = 0) uniform buf {
    mat4 qt_Matrix;
    float qt_Opacity;
    vec2 itemSize;
    vec2 pageOrigin;   // top of the spine inside the item
    vec2 pageSize;
    vec2 foldPoint;
    vec2 foldNormal;   // unit vector towards the lifted corner
    float radius;
    float mirrored;    // 1 when the sheet starts on the left
    float shadowStrength;
    float blankBack;   // 1 when the underside has no page
};
layout(binding = 1) uniform sampler2D frontPage;
layout(binding = 2) uniform sampler2D backPage;

const float PI = 3.14159265;
const vec3 PAPER = vec3(0.945, 0.925, 0.885);

float rectDistance(vec2 q) {
    vec2 d = abs(q - pageSize * 0.5) - pageSize * 0.5;
    return length(max(d, 0.0)) + min(max(d.x, d.y), 0.0);
}

float coverage(float distance) { return 1.0 - smoothstep(-0.75, 0.75, distance); }

vec3 frontColor(vec2 q) {
    vec2 uv = clamp(q / pageSize, 0.0, 1.0);
    if (mirrored > 0.5) uv.x = 1.0 - uv.x;
    return texture(frontPage, uv).rgb;
}

vec3 backColor(vec2 q) {
    vec2 uv = clamp(q / pageSize, 0.0, 1.0);
    if (blankBack > 0.5) {
        // Bare paper with a faint ghost of the printed side showing through.
        return mix(PAPER, frontColor(q), 0.07);
    }
    if (mirrored < 0.5) uv.x = 1.0 - uv.x;
    return texture(backPage, uv).rgb;
}

vec4 over(vec4 top, vec4 bottom) { return top + bottom * (1.0 - top.a); }

void main() {
    vec2 p = qt_TexCoord0 * itemSize - pageOrigin;
    if (mirrored > 0.5) p.x = -p.x;

    float r = max(radius, 0.5);
    vec2 n = foldNormal;
    float s = dot(p - foldPoint, n);
    float reach = r * 1.2 + pageSize.x * 0.05;
    vec4 color = vec4(0.0);

    // Shadow thrown onto the page being revealed.
    if (s > 0.0) {
        float foot = rectDistance(p - s * n);
        float spread = smoothstep(reach * 0.6, -reach * 0.2, foot);
        float a = shadowStrength * 0.75 * exp(-max(s - r, 0.0) / reach) * spread;
        color = vec4(0.0, 0.0, 0.0, a * coverage(rectDistance(p)));
    }

    // Printed side: flat part and the rising half of the curl.
    if (s < r) {
        float x = clamp(s / r, 0.0, 1.0);
        float t = s > 0.0 ? r * asin(x) : s;
        float bend = s > 0.0 ? 1.0 - sqrt(1.0 - x * x) : 0.0;
        vec2 q = p + (t - s) * n;
        float a = min(coverage(rectDistance(q)), smoothstep(0.0, 2.5, r - s));
        vec3 c = frontColor(q) * (1.0 - 0.5 * bend);
        color = over(vec4(c * a, a), color);
    }

    // Underside: the falling half of the curl, then the flat flap.
    if (s < r) {
        float x = clamp(s / r, 0.0, 1.0);
        float angle = s > 0.0 ? PI - asin(x) : PI;
        float t = s > 0.0 ? r * angle : PI * r - s;
        vec2 q = p + (t - s) * n;
        float d = rectDistance(q);

        // Soft shadow the flap drops on whatever lies beneath it.
        float lift = min(r, pageSize.x * 0.08) + 4.0;
        float a = shadowStrength * 0.55 * exp(-max(d, 0.0) / lift);
        color = over(vec4(0.0, 0.0, 0.0, a), color);

        float edge = min(coverage(d), smoothstep(0.0, 2.0, r - s));
        // Dark where paper turns away, bright along its crest, gently graded on the flap.
        float light;
        if (s > 0.0) {
            light = 0.62 + 0.42 * smoothstep(0.0, 1.0, sqrt(1.0 - x * x));
        } else {
            light = 1.04 - 0.16 * smoothstep(0.0, pageSize.x * 0.30, -s)
                         + 0.12 * smoothstep(pageSize.x * 0.25, pageSize.x * 0.9, -s);
        }
        // Lighting fades to neutral as the sheet settles flat.
        float strength = smoothstep(0.0, pageSize.x * 0.06, radius);
        vec3 c = backColor(q) * mix(1.0, light, strength);
        color = over(vec4(min(c, 1.0) * edge, edge), color);
    }
    fragColor = color * qt_Opacity;
}
