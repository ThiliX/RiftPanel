#version 440
// Deep space crossed by reality tendrils: open ribbons of woven light that
// drift in from one side, fray apart and leave by another. Drawn once, behind
// every screen. Lengths are in window heights.

layout(location = 0) in vec2 qt_TexCoord0;
layout(location = 0) out vec4 fragColor;

layout(std140, binding = 0) uniform buf {
    mat4 qt_Matrix;
    float qt_Opacity;
    vec2 resolution;
    vec2 rippleCenter;  // 0..1
    float time;
    float energy;       // overall strength, 0..1
    float activation;   // 0 = dormant, 1 = fully awake
    float spread;       // 1 = reach across the window, 0 = stay near the corners
    float ripple;       // 1 = just started, 0 = finished
    float glow;
    vec2 anchor;        // the home screen's orb, 0..1 across the window
    float pull;         // 0 = tendrils roam freely, 1 = every tendril runs into the orb
};

const vec3 VOID   = vec3(0.014, 0.016, 0.052);
const vec3 INDIGO = vec3(0.050, 0.018, 0.300);
const vec3 VIOLET = vec3(0.200, 0.030, 0.520);
const vec3 BLUE   = vec3(0.170, 0.330, 1.000);
const vec3 ICE    = vec3(0.500, 0.740, 1.000);
const vec3 PURPLE = vec3(0.537, 0.341, 1.000);
const vec3 PINK   = vec3(1.000, 0.260, 0.560);
const vec3 ORCHID = vec3(0.820, 0.270, 0.960);

float hash(vec2 p) {
    p = fract(p * vec2(123.34, 456.21));
    p += dot(p, p + 45.32);
    return fract(p.x * p.y);
}

float noise(vec2 p) {
    vec2 i = floor(p), f = fract(p);
    f = f * f * f * (f * (f * 6.0 - 15.0) + 10.0);
    return mix(mix(hash(i), hash(i + vec2(1, 0)), f.x),
               mix(hash(i + vec2(0, 1)), hash(i + vec2(1, 1)), f.x), f.y);
}

float cloud(vec2 p) {
    float sum = 0.0, size = 0.5;
    for (int i = 0; i < 5; ++i) {
        sum += size * noise(p);
        p = mat2(1.6, 1.2, -1.2, 1.6) * p + 7.3;
        size *= 0.5;
    }
    return sum;
}

vec3 stars(vec2 p, float scale, float seed) {
    vec2 at = p * scale, cell = floor(at);
    float r = hash(cell + seed);
    if (r < 0.80) return vec3(0.0);
    vec2 spot = vec2(hash(cell + seed + 3.1), hash(cell + seed + 7.7)) * 0.7 + 0.15;
    float d = length(fract(at) - spot);
    float twinkle = 0.55 + 0.45 * sin(time * (0.5 + r) + r * 60.0);
    return mix(ICE, r > 0.95 ? PINK : vec3(1.0), 0.5) * smoothstep(0.055, 0.0, d) * twinkle * (r - 0.76) * 7.0;
}

// One tendril along a curve. d: distance across it, x: distance along it,
// w: how wide it is here. Strands bunch together, cross and fray apart.
vec3 tendril(float d, float x, float w, float seed, vec3 cool, vec3 warm) {
    if (abs(d) > w * 5.0) return vec3(0.0);
    float t = time * 0.30 + seed * 11.0;
    vec3 sum = vec3(0.0);
    for (int i = 0; i < 13; ++i) {
        float k = float(i);
        bool stray = i > 9;   // a few wander well outside the bundle
        float h = hash(vec2(k, seed));
        float lane = w * (0.62 * sin(x * (1.5 + 0.21 * k) + k * 1.7 - t * (0.6 + 0.5 * h))
                        + 0.42 * sin(x * (3.4 - 0.13 * k) - k * 2.3 + t * 0.8));
        if (stray) lane = lane * 2.1 + w * 0.6 * sin(x * 2.0 + k * 3.0);
        float dd = abs(d - lane);
        float thin = 0.0010 + 0.0014 * h;
        float core = thin / (dd + thin);
        core *= core;
        // Light runs along each strand in long pulses.
        float flow = 0.30 + 0.70 * pow(0.5 + 0.5 * sin(x * (2.0 + 2.0 * h) - time * (0.9 + 0.7 * h) + k * 2.4), 1.5);
        vec3 tint = mix(cool, warm, smoothstep(-0.3, 0.9, sin(x * 1.4 + k * 1.9 + t * 0.5)));
        sum += (tint * (core * 2.0 + exp(-dd * 70.0) * 0.16 * glow) + core * core * core * 0.9) * flow * (stray ? 0.55 : 1.0);
    }
    float haze = exp(-abs(d) / (w * 0.9));
    sum += mix(cool, warm, 0.5 + 0.5 * sin(x * 1.1 - t)) * haze * 0.34 * glow;

    // Sparks carried along it.
    float s = x * 9.0 - time * 0.5, id = floor(s);
    float pick = hash(vec2(id, seed + 9.7));
    vec2 spark = vec2((fract(s) - 0.5) / 9.0, d - w * (pick * 4.0 - 2.4));
    float near = length(spark) / 0.0035;
    sum += (pick > 0.75 ? vec3(1.0, 0.65, 0.95) : vec3(0.85, 0.9, 1.0)) * exp(-near * near) * step(0.45, pick) * (0.6 + 0.4 * sin(time * 2.0 + id * 5.0)) * 2.2;
    return sum;
}

// Distance to the curve y = f(x), corrected for its slope.
#define ACROSS(F, X) ((p.y - F(X)) / sqrt(1.0 + pow((F((X) + 0.01) - F(X)) * 100.0, 2.0)))

// How strongly a tendril at x bends towards the orb: most near it, little far away.
float near_orb(float x) {
    float ax = anchor.x * (resolution.x / resolution.y);
    return pull * exp(-pow((x - ax) / 0.55, 2.0));
}
// Bends a curve so it runs through the orb's centre.
#define TO_ORB(F0, X) (F0(X) + (anchor.y - F0(anchor.x * (resolution.x / resolution.y))) * near_orb(X))

// The main sweep: low on the left, climbing away on the right.
float sweep0(float x) {
    float u = x / (resolution.x / resolution.y);
    return 1.02 - 0.13 * sin(u * 3.6 + 0.4) + (1.0 - spread) * 0.15 - 0.95 * pow(smoothstep(0.42, 1.12, u), 1.5)
         + 0.030 * sin(x * 2.2 - time * 0.16) + 0.014 * sin(x * 5.1 + time * 0.22);
}
float sweep(float x) { return TO_ORB(sweep0, x); }
// An answering one: enters on the left and leaves through the top.
float answer0(float x) {
    float u = x / (resolution.x / resolution.y);
    return 0.48 - (1.0 - spread) * 0.22 - 0.80 * smoothstep(-0.12, 0.60, u)
         + 0.030 * sin(x * 2.6 + time * 0.18) + 0.012 * sin(x * 6.0 - time * 0.25);
}
float answer(float x) { return TO_ORB(answer0, x); }
// A thin branch that splits off the sweep and wanders out on the right.
float branch0(float x) {
    float u = x / (resolution.x / resolution.y);
    return 0.97 + (1.0 - spread) * 0.13 - 0.34 * pow(smoothstep(0.40, 1.2, u), 2.0)
         + 0.034 * sin(x * 3.1 - time * 0.21 + 1.0);
}

float branch(float x) { return TO_ORB(branch0, x); }

float grow(float u, float delay) {
    return smoothstep(0.0, 0.35, activation * 1.8 - delay - u);
}

void main() {
    vec2 uv = qt_TexCoord0;
    float aspect = resolution.x / resolution.y;
    vec2 p = vec2(uv.x * aspect, uv.y);

    // A far galaxy: a tilted band of violet cloud with a rose heart, fading to
    // near black at the edges. Kept dim, so it never competes with the page.
    float drift = time * 0.006;
    vec2 c = uv - 0.5;
    vec2 g = p - vec2(aspect * 0.5, 0.5);
    g = mat2(0.974, 0.225, -0.225, 0.974) * g;   // tilt
    vec2 flat2 = g * vec2(1.5, 3.1);
    float big = cloud(flat2 * 1.1 + vec2(drift, 4.0));
    float fine = cloud(flat2 * 2.3 + big * 1.8 + vec2(9.0 - drift, 1.5));
    float body = exp(-dot(g * vec2(0.95, 1.75), g * vec2(0.95, 1.75)) * 1.5);
    float heart = exp(-dot((g - vec2(0.05, 0.0)) * vec2(2.1, 7.0), (g - vec2(0.05, 0.0)) * vec2(2.1, 7.0)));
    float lanes = smoothstep(0.30, 0.60, fine);   // dark dust between the clouds
    float power = 0.40 + 0.60 * energy;

    vec3 color = VOID + INDIGO * (0.10 + 0.85 * body * smoothstep(0.20, 0.75, big)) * power;
    color += vec3(0.030, 0.020, 0.420) * body * smoothstep(0.35, 0.75, fine) * power;
    color += VIOLET * body * smoothstep(0.45, 0.75, big) * lanes * 0.42 * power;
    color += vec3(0.130, 0.010, 0.150) * smoothstep(0.48, 0.80, cloud(p * 1.3 + 17.0)) * 0.55 * power;
    vec3 rose = mix(vec3(0.32, 0.10, 0.85), vec3(0.95, 0.16, 0.62), smoothstep(-0.10, 0.30, g.x + (fine - 0.5) * 0.5));
    color += rose * heart * lanes * (0.25 + 0.75 * big) * 0.62 * energy;

    float crowd = 0.45 + 1.1 * body + 1.2 * heart;
    color += (stars(p, 24.0, 1.7) + stars(p + 0.3, 46.0, 5.3) * 0.8 + stars(p + 0.7, 74.0, 8.1) * 0.6 * body)
           * crowd * (0.20 + 0.80 * energy);
    color *= 1.0 - 0.45 * smoothstep(0.35, 0.85, length(c));   // vignette

    vec3 light = vec3(0.0);
    // Each opens from a tight cord into a loose fan.
    light += tendril(ACROSS(sweep, p.x), p.x * 1.2, 0.024 + 0.040 * smoothstep(0.25, 1.0, uv.x), 0.13, BLUE, ORCHID) * grow(uv.x, 0.0) * 0.9;
    light += tendril(ACROSS(answer, p.x), p.x * 1.2 + 4.0, 0.052 - 0.036 * smoothstep(0.0, 0.5, uv.x), 0.57, BLUE, ORCHID) * grow(uv.x, 0.25) * 0.9;
    light += tendril(ACROSS(branch, p.x), p.x * 1.2 + 9.0, 0.016 + 0.026 * smoothstep(0.4, 1.0, uv.x), 0.79, BLUE, ORCHID)
           * grow(uv.x, 0.5) * smoothstep(0.30, 0.60, uv.x) * 0.8;

    // Keep the middle calm so text and covers stay readable.
    float calm = smoothstep(0.14, 0.40, max(abs(c.x), abs(c.y) * 0.95));
    // ...except where they run into the orb, which should shine.
    vec2 toOrb = (uv - anchor) * vec2(aspect, 1.0);
    calm = max(calm, pull * exp(-dot(toOrb, toOrb) / 0.06));
    color += light * 1.25 * energy * (0.92 + 0.08 * sin(time * 0.7)) * mix(0.15, 1.0, calm);

    if (ripple > 0.001) {
        // A soft bloom that swells and fades, sending out one thin pulse.
        vec2 from = (uv - rippleCenter) * vec2(aspect, 1.0);
        float r = length(from), age = 1.0 - ripple;
        float swell = smoothstep(0.0, 0.13, age) * smoothstep(0.62, 0.16, age);
        float size = 0.055 + 0.10 * age;
        float core = exp(-r * r / (size * size));
        float halo = exp(-r / (size * 3.2));
        // The pulse slows as it travels, and bends slightly like something alive.
        float a = atan(from.y, from.x);
        float reach = 0.05 + 1.15 * (1.0 - pow(ripple, 2.5));
        float d = r - reach - 0.008 * sin(a * 3.0 + time) * age;
        float line = 0.0035 + 0.006 * age;
        float pulse = exp(-d * d / (line * line)) + 0.35 * exp(-abs(d) / 0.05) * step(d, 0.0) + 0.35 * exp(-abs(d) / 0.015) * step(0.0, d);
        vec3 tint = mix(BLUE, ORCHID, 0.5 + 0.5 * sin(a * 2.0 - age * 2.0));
        color += (vec3(0.75, 0.80, 1.0) * core * 0.95 + mix(PURPLE, BLUE, smoothstep(0.0, 0.4, r)) * halo * 0.55) * swell * energy;
        color += tint * pulse * smoothstep(0.0, 0.12, age) * ripple * ripple * 0.60 * energy;
    }

    color = 1.0 - exp(-color * 1.2);
    color += (fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(0.06711056, 0.00583715)))) - 0.5) / 255.0;  // hides banding in dark gradients
    fragColor = vec4(color, 1.0) * qt_Opacity;
}
