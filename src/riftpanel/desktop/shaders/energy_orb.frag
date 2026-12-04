#version 440
// The rift orb on the home screen. The book's art sits inside a sphere lit from
// above, with a soft coloured rim, wisps of light streaming out of it, faint rays
// behind it, and a glow that breathes. Everything moves slowly, so it never pulls the eye away.
// p runs from -1 to 1 across the item; the sphere's edge is at radius R.

layout(location = 0) in vec2 qt_TexCoord0;
layout(location = 0) out vec4 fragColor;

layout(std140, binding = 0) uniform buf {
    mat4 qt_Matrix;
    float qt_Opacity;
    float time;
    float radius;     // the sphere's edge, in p units
    float hasArt;     // 0 while there is no book to show
};
layout(binding = 1) uniform sampler2D source;

const vec3 DEEP   = vec3(0.045, 0.030, 0.230);
const vec3 CYAN   = vec3(0.420, 0.860, 1.000);
const vec3 ICE    = vec3(0.880, 0.960, 1.000);
const vec3 PURPLE = vec3(0.537, 0.341, 1.000);
const vec3 ORCHID = vec3(0.820, 0.300, 0.960);
const vec3 PINK   = vec3(1.000, 0.330, 0.640);
const float TAU = 6.2831853;

float hash(vec2 p) {
    p = fract(p * vec2(123.34, 456.21));
    p += dot(p, p + 45.32);
    return fract(p.x * p.y);
}
float noise(vec2 p) {
    vec2 i = floor(p), f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    return mix(mix(hash(i), hash(i + vec2(1, 0)), f.x),
               mix(hash(i + vec2(0, 1)), hash(i + vec2(1, 1)), f.x), f.y);
}
float fbm(vec2 p) {
    float sum = 0.0, size = 0.5;
    for (int i = 0; i < 4; ++i) {
        sum += size * noise(p);
        p = mat2(1.6, 1.2, -1.2, 1.6) * p + 3.1;
        size *= 0.5;
    }
    return sum;
}

// How far apart two angles are, the short way round.
float apart(float a, float b) { return abs(mod(a - b + 3.14159265, TAU) - 3.14159265); }

void main() {
    vec2 p = qt_TexCoord0 * 2.0 - 1.0;
    float r = length(p);
    float R = radius;
    float t = time;
    float angle = atan(p.y, p.x);
    float breath = 0.5 + 0.5 * sin(t * 0.85);          // the glow rises and falls every ~7 s

    vec3 color = vec3(0.0);
    float alpha = 0.0;
    float d = r - R;

    // -- behind: faint rays of light fanning out, and a soft haze ----------------------
    if (d > -0.02) {
        float rays = pow(noise(vec2(angle * 7.0, t * 0.05)), 3.0) + 0.5 * pow(noise(vec2(angle * 17.0 + 4.0, -t * 0.04)), 4.0);
        float fall = exp(-max(d, 0.0) / 0.45);
        float shine = rays * fall * (0.10 + 0.06 * breath);
        color += mix(PURPLE, PINK, 0.4) * shine;
        alpha = max(alpha, shine);
        float haze = exp(-max(d, 0.0) / 0.16) * (0.28 + 0.10 * breath);
        color += mix(DEEP, PURPLE, 0.35) * haze;
        alpha = max(alpha, haze);
    }

    // -- wisps of light streaming out, curling as they go ---------------------------------
    if (d > 0.0) {
        float wisp = 0.0;
        for (int i = 0; i < 4; ++i) {
            float k = float(i);
            // Two main plumes flow out left and right, along the background's tendrils,
            // each with a fainter companion beside it.
            float aim = (i == 0 ? 3.0 : i == 1 ? -0.40 : i == 2 ? 2.70 : -0.75) + 0.10 * sin(t * 0.11 + k * 2.0);
            float curl = d * (0.35 + 0.15 * k) * (i % 2 == 0 ? 1.0 : -1.0) * (0.6 + 0.4 * sin(t * 0.07 + k));
            float off = apart(angle - curl, aim);
            float width = 0.16 + d * 0.55;
            float body = exp(-pow(off / width, 2.0));
            float threads = fbm(vec2((angle - curl) * 22.0, d * 3.0 - t * 0.35 + k * 3.0));
            threads = smoothstep(0.35, 0.80, threads);
            float strength = i < 2 ? 1.0 : 0.45;
            wisp += body * (0.25 + 0.95 * threads) * exp(-d / (0.32 + 0.08 * k)) * strength;
        }
        wisp *= smoothstep(0.0, 0.03, d) * (0.75 + 0.25 * breath);
        vec3 wispColor = mix(ICE, mix(ORCHID, PURPLE, smoothstep(0.0, 0.4, d)), smoothstep(0.0, 0.12, d));
        color += wispColor * wisp * 0.9;
        alpha = max(alpha, clamp(wisp * 0.85, 0.0, 1.0));
    }

    // -- the sphere --------------------------------------------------------------------
    if (r < R) {
        vec2 q = p / R;
        float z = sqrt(max(0.0, 1.0 - dot(q, q)));
        vec3 n = vec3(q, z);
        // The art, gently bulged as if seen through glass.
        vec2 uv = 0.5 + q * 0.5 * mix(0.80, 1.0, z);
        vec3 art = hasArt > 0.5 ? texture(source, uv).rgb : mix(DEEP, PURPLE, 0.3);
        // Lit from the upper left; the far edge falls into shadow.
        vec3 light = normalize(vec3(-0.45, -0.55, 0.70));
        float lit = clamp(dot(n, light), 0.0, 1.0);
        vec3 inside = art * (0.88 + 0.16 * lit);
        inside = mix(inside, DEEP, pow(1.0 - z, 2.2) * 0.65);
        // A coloured glow around the edge.
        float fresnel = pow(1.0 - z, 3.0);
        inside += mix(PURPLE, PINK, 0.5 + 0.5 * q.y) * fresnel * (0.75 + 0.25 * breath);
        float inner = smoothstep(R, R - 0.008, r);   // a smooth outline
        color = mix(color, inside, inner);
        alpha = max(alpha, inner);
    }

    // -- the rim: a soft line whose colour drifts round ---------------------------------------
    float rim = exp(-pow(d / 0.009, 2.0));
    float halo = exp(-pow(d / 0.040, 2.0));
    vec3 rimColor = mix(PINK, CYAN, 0.5 + 0.5 * sin(angle + t * 0.25));
    color += mix(rimColor, ICE, 0.45) * rim * (0.75 + 0.25 * breath) + rimColor * halo * 0.35;
    alpha = max(alpha, max(rim * 0.9, halo * 0.6));

    // Nothing reaches the item's edge.
    float fade = 1.0 - smoothstep(0.82, 1.0, r);
    alpha *= fade;
    color *= fade;
    fragColor = vec4(min(color, vec3(1.5)), clamp(alpha, 0.0, 1.0)) * qt_Opacity;
}
