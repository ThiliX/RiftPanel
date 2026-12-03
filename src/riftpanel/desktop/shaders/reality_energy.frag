#version 440
// Woven strands of energy that curve along the window's edges, with drifting
// particles and an occasional ripple. Drawn once, behind every screen.

layout(location = 0) in vec2 qt_TexCoord0;
layout(location = 0) out vec4 fragColor;

layout(std140, binding = 0) uniform buf {
    mat4 qt_Matrix;
    float qt_Opacity;
    vec2 resolution;
    vec2 parallax;      // small shift that follows the mouse
    vec2 rippleCenter;  // 0..1
    float time;
    float energy;       // overall strength, 0..1
    float activation;   // 0 = dormant, 1 = fully awake
    float spread;       // 0 = hug the edges, 1 = reach further in
    float ripple;       // 1 = just started, 0 = finished
    float glow;
};

const vec3 VOID   = vec3(0.031, 0.043, 0.090);
const vec3 DEEP   = vec3(0.165, 0.060, 0.390);
const vec3 CYAN   = vec3(0.271, 0.867, 0.961);
const vec3 PURPLE = vec3(0.537, 0.341, 1.000);
const vec3 PINK   = vec3(0.902, 0.294, 0.800);
const vec3 BLUE   = vec3(0.200, 0.380, 1.000);
const vec3 GREEN  = vec3(0.714, 1.000, 0.322);

float hash(vec2 p) {
    p = fract(p * vec2(123.34, 456.21));
    p += dot(p, p + 45.32);
    return fract(p.x * p.y);
}

// One bundle: thin strands that cross each other along a curve.
// p.x runs across the bundle, p.y along it.
vec3 bundle(vec2 p, float seed, float width, vec3 first, vec3 second) {
    float t = time * 0.22 + seed * 7.0;
    float middle = 0.050 * sin(p.y * 2.3 + t) + 0.028 * sin(p.y * 4.7 - t * 1.4);
    float across = p.x - middle;
    if (abs(across) > width * 4.5) return vec3(0.0);

    // The bundle tightens and opens along its length.
    float open = width * (0.55 + 0.45 * sin(p.y * 3.1 + t * 0.6 + seed));
    vec3 sum = vec3(0.0);
    for (int i = 0; i < 8; ++i) {
        float k = float(i);
        float lane = open * sin(p.y * (2.1 + 0.23 * k) + k * 0.83 + t * (0.7 + 0.06 * k));
        float d = abs(across - lane);
        float thin = 0.0013 + 0.0014 * hash(vec2(k, seed));
        float core = thin / (d + thin);
        core *= core;
        float soft = exp(-d * 60.0) * 0.16;
        float flow = 0.55 + 0.45 * sin(p.y * 6.0 - time * (0.5 + 0.12 * k) + k * 2.1);
        vec3 tint = mix(first, second, 0.5 + 0.5 * sin(p.y * 2.0 + k * 0.7 + t));
        sum += (tint * tint * (core * 2.4 + soft * glow * 1.6) + vec3(0.8) * core * core * core) * flow;
    }
    // A haze holds the strands together.
    sum += mix(first, second, 0.5) * exp(-abs(across) / (width * 0.9)) * 0.30 * glow;
    return sum;
}

// Show a bundle from one end to the other as the energy wakes up.
float grow(float along, float delay) {
    return smoothstep(0.0, 0.35, activation * 1.7 - delay - along);
}

vec3 particles(vec2 uv, float scale, float speed, float seed) {
    vec2 p = uv * scale + vec2(sin(time * 0.1 + seed) * 0.3, time * speed);
    vec2 cell = floor(p);
    float r = hash(cell + seed);
    if (r < 0.86) return vec3(0.0);
    vec2 at = vec2(hash(cell + seed + 3.1), hash(cell + seed + 7.7)) * 0.6 + 0.2;
    float d = length(fract(p) - at);
    float twinkle = 0.5 + 0.5 * sin(time * (0.6 + r) + r * 40.0);
    vec3 tint = r > 0.975 ? GREEN : (r > 0.93 ? CYAN : PURPLE);
    return tint * smoothstep(0.065, 0.0, d) * twinkle;
}

void main() {
    vec2 uv = qt_TexCoord0;
    float aspect = resolution.x / resolution.y;
    vec2 p = vec2(uv.x * aspect, uv.y) + parallax * 0.02;

    // Cosmic base: dark in the middle, violet drifting in from the sides.
    vec2 c = uv - 0.5;
    float side = smoothstep(0.10, 0.75, length(c * vec2(1.15, 0.85)));
    float cloud = 0.5 + 0.25 * sin(p.x * 2.1 + p.y * 1.3 + time * 0.05)
                      + 0.25 * sin(p.x * 1.1 - p.y * 2.7 - time * 0.04);
    vec3 color = mix(VOID, DEEP, side * cloud * (0.35 + 0.65 * energy));
    color += BLUE * 0.05 * energy * side * (1.0 - cloud);

    vec3 light = vec3(0.0);
    float inset = 0.05 + spread * 0.10;
    vec2 q;

    // Right edge: a tall violet and cyan bundle leaning inward, and its partner.
    q = vec2(p.x - aspect + inset + 0.16 * (uv.y - 0.4) * (uv.y - 0.4) * 4.0 - 0.05, uv.y);
    light += bundle(q, 0.13, 0.075, PURPLE, CYAN) * grow(1.0 - uv.y, 0.0);
    q = vec2(p.x - aspect + inset * 0.3 + 0.20 * (1.0 - uv.y) - 0.10, uv.y * 0.9 + 0.4);
    light += bundle(q, 0.57, 0.050, PINK, PURPLE) * grow(uv.y, 0.2) * 0.75;

    // Left edge: blue and cyan, curving the other way.
    q = vec2(p.x - inset * 0.6 - 0.14 * (uv.y - 0.6) * (uv.y - 0.6) * 4.0 + 0.04, uv.y + 0.7);
    light += bundle(q, 0.31, 0.065, CYAN, PURPLE) * grow(uv.y, 0.1);

    // Green streaks sweep through two opposite corners.
    vec2 corner = vec2(p.x - aspect, uv.y - 1.0);
    float ring = length(corner * vec2(0.8, 1.0));
    q = vec2(ring - 0.30 - spread * 0.08, atan(corner.y, corner.x));
    light += bundle(q, 0.79, 0.034, GREEN, CYAN) * grow(1.0 - uv.y, 0.45) * 0.85;
    corner = vec2(p.x, uv.y);
    ring = length(corner * vec2(0.8, 1.0));
    q = vec2(ring - 0.17 - spread * 0.06, atan(corner.y, corner.x) + 2.0);
    light += bundle(q, 0.91, 0.026, GREEN, PURPLE) * grow(uv.y, 0.55) * 0.75;

    // Keep the middle calm so text and covers stay readable.
    float calm = smoothstep(0.12, 0.46, max(abs(c.x), abs(c.y) * 0.92));
    float pulse = 0.88 + 0.12 * sin(time * 0.7);
    color += light * 1.35 * energy * pulse * mix(0.12, 1.0, calm);

    vec3 dust = particles(p, 9.0, 0.10, 1.7) + particles(p, 15.0, 0.06, 5.3) * 0.7;
    color += dust * energy * activation * 0.55;

    if (ripple > 0.001) {
        vec2 from = (uv - rippleCenter) * vec2(aspect, 1.0);
        float wave = length(from) - (1.0 - ripple) * 1.5;
        color += mix(CYAN, PURPLE, 0.5 + 0.5 * sin(from.x * 5.0)) * exp(-wave * wave * 90.0) * ripple * 0.35 * energy;
    }

    color = 1.0 - exp(-color * 1.15);
    color += (fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(0.06711056, 0.00583715)))) - 0.5) / 255.0;  // hides banding in dark gradients
    fragColor = vec4(color, 1.0) * qt_Opacity;
}
