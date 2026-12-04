"""The orb: shaders and the animated core.

Part of S.A.I (main.py was split into 10 files; see README).
"""

import math
import random
import traceback
from kivy.app import App
from kivy.clock import Clock
from kivy.graphics import Color, Line, Mesh, Point, PopMatrix, PushMatrix, Rectangle, RenderContext, Rotate
from kivy.metrics import dp
from kivy.uix.widget import Widget
from base import THEMES, aura_layers, hex_color, linear_texture, orb_texture, radial_texture


ANIM = {"phase": 0.0, "clock_t": 0.0, "level": 0.0}


# Orb pulse period per state, in milliseconds (ready = slow, listening = fast).
PULSE_PERIOD_MS = {"idle": 3000, "thinking": 1500, "speaking": 800, "listening": 300}


# GPU shader for the Aura orb: flowing energy veins, voice rings and orbiting sparks, all procedural.
# If the shader cannot be compiled on a device, AnimatedCore falls back to the PNG layers / drawn orb.
AURA_FRAG = r"""
$HEADER$
uniform float u_time;
uniform float u_phase;
uniform float u_level;
uniform float u_think;
uniform float u_gather;
uniform float u_ofac;
uniform float u_flash;
uniform float u_listen;
uniform float u_speak;
uniform float u_cycles;
uniform float u_orbit;
uniform float u_age;
uniform vec4 u_clip;

float hash31(vec3 p) {
    p = fract(p * 0.3183099 + vec3(0.1, 0.2, 0.3));
    p *= 17.0;
    return fract(p.x * p.y * p.z * (p.x + p.y + p.z));
}
float hash21(vec2 p) {
    return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453);
}
float vnoise(vec3 x) {
    vec3 i = floor(x);
    vec3 f = fract(x);
    f = f * f * (3.0 - 2.0 * f);
    float a = hash31(i);
    float b = hash31(i + vec3(1.0, 0.0, 0.0));
    float c = hash31(i + vec3(0.0, 1.0, 0.0));
    float d = hash31(i + vec3(1.0, 1.0, 0.0));
    float e = hash31(i + vec3(0.0, 0.0, 1.0));
    float g = hash31(i + vec3(1.0, 0.0, 1.0));
    float h = hash31(i + vec3(0.0, 1.0, 1.0));
    float k = hash31(i + vec3(1.0, 1.0, 1.0));
    return mix(mix(mix(a, b, f.x), mix(c, d, f.x), f.y),
               mix(mix(e, g, f.x), mix(h, k, f.x), f.y), f.z);
}
float fbm(vec3 p) {
    float v = 0.0;
    float a = 0.5;
    for (int i = 0; i < 3; i++) {
        v += a * vnoise(p);
        p = p * 2.03 + vec3(1.7, 9.2, 3.1);
        a *= 0.5;
    }
    return v;
}
vec3 rotY(vec3 v, float a) {
    float c = cos(a); float s = sin(a);
    return vec3(c * v.x + s * v.z, v.y, -s * v.x + c * v.z);
}
vec3 rotX(vec3 v, float a) {
    float c = cos(a); float s = sin(a);
    return vec3(v.x, c * v.y - s * v.z, s * v.y + c * v.z);
}

void main() {
    vec2 p = (tex_coord0 - 0.5) * 2.0 * 2.32;   // sphere radius 0.58 as before; the quad is 4x larger for the surroundings
    float r = length(p);
    float R = 0.58;
    float lv = clamp(u_level, 0.0, 1.0);
    float ph = u_phase;
    float ofac = max(u_ofac, 0.04);
    vec2 spo = p / R;
    float rso = r / R;
    vec3 cCyan = vec3(0.35, 0.85, 1.0);
    vec3 cBlue = vec3(0.14, 0.38, 1.0);
    vec3 cViol = vec3(0.62, 0.32, 1.0);

    vec3 col = vec3(0.0);
    float alpha = 0.0;

    // ---- outer halo, breathing with the voice
    float hr = max(r - R, 0.0);
    float halo = exp(-hr * (5.2 - 1.6 * lv)) * (0.55 + 0.5 * lv) * smoothstep(0.0, 0.05, r - R * 0.5);
    col += mix(cBlue, cViol, 0.5 + 0.5 * sin(ph * 0.3 + p.x * 2.0)) * halo * 0.55;
    alpha = max(alpha, halo * 0.8);

    // ---- radiating energy rings
    for (int k = 0; k < 3; k++) {
        float u = fract(ph * 0.28 + float(k) / 3.0);
        float rr = R * (1.03 + 0.60 * u);
        float ring = exp(-pow((r - rr) / 0.012, 2.0)) * (1.0 - u) * (0.10 + 0.9 * lv);
        col += cCyan * ring;
        alpha = max(alpha, ring);
    }

    // ---- orbiting particles on a tilted ring (back half is dimmer)
    for (int k = 0; k < 2; k++) {
        float tilt = 0.9 + 0.5 * float(k);
        float speed = (k == 0) ? 0.55 : -0.38;
        float ang = atan(p.y, p.x);
        // inverse of the tilted ellipse: take the point on the ellipse nearest in angle
        float ra = R * (1.35 + 0.18 * float(k)) * ofac;   // the orbiting sparks fly in and burst out with the energy
        float rb = ra * (0.30 + 0.12 * float(k));
        float ca = cos(tilt); float sa = sin(tilt);
        vec2 q = vec2(ca * p.x + sa * p.y, -sa * p.x + ca * p.y);
        float e = length(vec2(q.x / ra, q.y / rb));
        float band = exp(-pow((e - 1.0) / 0.022, 2.0));
        float th = atan(q.y / rb, q.x / ra);
        float cells = 90.0;
        float x = (th + ph * speed) * cells / 6.2831853;
        float id = floor(x);
        float fx = fract(x) - 0.5;
        float rnd = hash21(vec2(id, float(k) * 7.0));
        float dot_ = smoothstep(0.30, 0.0, abs(fx)) * step(0.45, rnd);
        float front = 0.55 + 0.45 * sin(th + ph * speed * 0.0 + 1.5708 * 2.0);
        float tw = 0.5 + 0.5 * sin(u_time * (2.0 + 4.0 * rnd) + rnd * 20.0);
        float behind = (q.y > 0.0 && length(p) < R * 1.0) ? 0.0 : 1.0;
        float pv = band * dot_ * tw * behind * (0.5 + 0.9 * front);
        col += mix(cCyan, vec3(1.0), 0.4) * pv * 1.6;
        alpha = max(alpha, pv);
    }

    // ---- the sphere
    if (r < R) {
        float edge = smoothstep(R, R - 0.008, r);
        vec2 sp = p / R;
        float z = sqrt(max(1.0 - dot(sp, sp), 0.0));
        vec3 n = vec3(sp, z);
        // the energy pattern can shrink to the core and burst outwards ("answer ready")
        vec2 spv = sp / ofac;
        float zv = sqrt(max(1.0 - dot(spv, spv), 0.0));
        vec3 nv = vec3(spv, zv);
        float vm = smoothstep(1.0, 0.90, length(spv));
        vec3 q = rotX(rotY(nv, ph * 0.22 + u_think * 0.9 * sin(ph * 0.9) * nv.y), 0.35);

        // deep glassy body
        float lam = clamp(dot(n, normalize(vec3(-0.4, -0.5, 0.75))), 0.0, 1.0);
        vec3 body = vec3(0.008, 0.02, 0.06) * (0.5 + lam);

        // domain-warped flowing energy
        vec3 w = q * 1.55 + vec3(0.0, ph * 0.10, 0.0);
        float f1 = fbm(w + 1.8 * vec3(fbm(w + ph * 0.11), fbm(w + 3.1 - ph * 0.09), fbm(w + 5.2)));
        // counter-rotating second layer
        vec3 q2 = rotY(rotX(nv, -0.5), -ph * 0.34);
        float f2 = fbm(q2 * 2.1 + 1.3 * vec3(fbm(q2 * 1.2 + ph * 0.15), 0.0, fbm(q2 + 4.0)));

        float wdt = 0.020 + 0.014 * lv;
        float rib1 = exp(-pow((f1 - 0.50) / wdt, 2.0));
        float rib2 = exp(-pow((f1 - 0.64) / (wdt * 1.3), 2.0));
        float rib3 = exp(-pow((f2 - 0.47) / (wdt * 1.1), 2.0));
        float glowF = smoothstep(0.30, 0.75, f1);

        float vis = 0.25 + 1.2 * pow(1.0 - zv, 1.1);
        vec3 e = vec3(0.0);
        e += cCyan * rib1 * 1.1;
        e += cViol * rib2 * 0.95;
        e += cBlue * rib3 * 1.0;
        e += vec3(0.9, 0.95, 1.0) * (rib1 * rib1 * 0.45 + rib3 * rib3 * 0.3);
        e *= vis * (0.58 + 0.55 * lv);
        e += cBlue * glowF * 0.035 * (0.4 + z);   // soft inner plasma

        // sparks inside the sphere
        vec3 sq = q * 16.0;
        float sh = hash31(floor(sq));
        float sparkle = step(0.965, sh) * (0.5 + 0.5 * sin(u_time * 3.0 + sh * 50.0));
        sparkle *= smoothstep(0.5, 0.0, length(fract(sq) - 0.5));
        e += vec3(0.7, 0.9, 1.0) * sparkle * (0.4 + 0.8 * lv);

        e *= vm;
        // bright core while the energy gathers and when it bursts
        e += vec3(0.85, 0.93, 1.0) * exp(-dot(sp, sp) * (12.0 - 8.0 * u_gather)) * (0.9 * u_gather + 0.9 * u_flash + 0.25 * lv * u_speak);
        // Fresnel rim and bright outline
        float fres = pow(1.0 - z, 2.4);
        e += cBlue * fres * 0.75 + cViol * pow(1.0 - z, 5.0) * (0.5 + 0.5 * sin(ph * 0.5 + 3.0 * sp.x)) * 0.8;
        e += vec3(0.55, 0.8, 1.0) * exp(-pow((r / R - 0.985) / 0.012, 2.0)) * 0.9;
        // moving glare
        vec2 gc = vec2(-0.42 + 0.03 * sin(u_time * 0.7), -0.5 + 0.03 * cos(u_time * 0.9));
        e += vec3(0.5, 0.7, 1.0) * exp(-dot(sp - gc, sp - gc) / 0.035) * 0.28;

        vec3 sph = body + e;
        sph = 1.0 - exp(-sph * 1.35);
        col = mix(col, sph, edge);
        alpha = max(alpha, edge);
    }

    // ================= surroundings: soft glowing rings, waves, sparks (all in the shader) =================
    vec3 fx = vec3(0.0);
    float fxa = 0.0;
    // answer burst: a bright shock ring (plane + sphere) and radial sparks
    float fl = u_flash;
    float eq = length(vec2(spo.x, spo.y / 0.22));
    float xs = (eq - (1.1 + 0.9 * (1.0 - fl))) / 0.05;
    float ps = (xs > 0.0) ? exp(-xs * xs * 9.0) : exp(xs * 0.7);
    fx += vec3(1.0, 0.96, 0.9) * ps * fl * 0.9;
    float xr = (rso - (1.1 + 0.9 * (1.0 - fl))) / 0.05;
    float pr = (xr > 0.0) ? exp(-xr * xr * 9.0) : exp(xr * 0.7);
    fx += vec3(0.85, 0.93, 1.0) * pr * fl * 0.7;
    if (u_age >= 0.0) {
        float aang = atan(spo.y, spo.x);
        float cells = 64.0;
        float cf = (aang + 3.14159265) / 6.2831853 * cells;
        float cid = floor(cf);
        float rnd = hash31(vec3(cid, 3.0, 7.0));
        float spd = 0.8 + 0.9 * hash31(vec3(cid, 11.0, 5.0));
        float dcur = 0.2 + spd * 1.4 * (1.0 - exp(-2.5 * u_age));
        float inside = smoothstep(dcur * 0.86, dcur * 0.97, rso) * smoothstep(dcur * 1.03, dcur * 0.97, rso);
        float side = abs(fract(cf) - 0.5) * 6.2831853 / cells * rso;
        float spark = inside * smoothstep(0.008, 0.0, side) * step(0.45, rnd) * max(0.0, 1.0 - u_age / 1.8);
        fx += vec3(0.9, 0.96, 1.0) * spark * 1.6;
    }
    // keep every effect inside the widget so it never paints over neighbouring UI
    float cm = smoothstep(u_clip.x, u_clip.x + 0.15, spo.x) * smoothstep(u_clip.y, u_clip.y - 0.15, spo.x)
             * smoothstep(u_clip.z, u_clip.z + 0.15, spo.y) * smoothstep(u_clip.w, u_clip.w - 0.15, spo.y);
    fx *= cm;
    col += fx;
    alpha = max(alpha, clamp(max(max(fx.r, fx.g), fx.b) * 1.6, 0.0, 1.0));

    col = clamp(col, 0.0, 1.0);
    float cmAll = smoothstep(u_clip.x, u_clip.x + 0.15, spo.x) * smoothstep(u_clip.y, u_clip.y - 0.15, spo.x)
                * smoothstep(u_clip.z, u_clip.z + 0.15, spo.y) * smoothstep(u_clip.w, u_clip.w - 0.15, spo.y);
    gl_FragColor = vec4(col, clamp(alpha, 0.0, 1.0) * cmAll) * frag_color;
}
"""


PARTICLE_FRAG = r"""
$HEADER$
uniform float u_time;
uniform float u_phase;
uniform float u_level;

float hash31(vec3 p) {
    p = fract(p * 0.3183099 + vec3(0.1, 0.2, 0.3));
    p *= 17.0;
    return fract(p.x * p.y * p.z * (p.x + p.y + p.z));
}
float hash21(vec2 p) {
    return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453);
}
float vnoise(vec3 x) {
    vec3 i = floor(x);
    vec3 f = fract(x);
    f = f * f * (3.0 - 2.0 * f);
    float a = hash31(i);
    float b = hash31(i + vec3(1.0, 0.0, 0.0));
    float c = hash31(i + vec3(0.0, 1.0, 0.0));
    float d = hash31(i + vec3(1.0, 1.0, 0.0));
    float e = hash31(i + vec3(0.0, 0.0, 1.0));
    float g = hash31(i + vec3(1.0, 0.0, 1.0));
    float h = hash31(i + vec3(0.0, 1.0, 1.0));
    float k = hash31(i + vec3(1.0, 1.0, 1.0));
    return mix(mix(mix(a, b, f.x), mix(c, d, f.x), f.y),
               mix(mix(e, g, f.x), mix(h, k, f.x), f.y), f.z);
}
float fbm(vec3 p) {
    float v = 0.0;
    float a = 0.5;
    for (int i = 0; i < 3; i++) {
        v += a * vnoise(p);
        p = p * 2.03 + vec3(1.7, 9.2, 3.1);
        a *= 0.5;
    }
    return v;
}
vec3 rotY(vec3 v, float a) {
    float c = cos(a); float s = sin(a);
    return vec3(c * v.x + s * v.z, v.y, -s * v.x + c * v.z);
}
vec3 rotX(vec3 v, float a) {
    float c = cos(a); float s = sin(a);
    return vec3(v.x, c * v.y - s * v.z, s * v.y + c * v.z);
}

// one hemisphere of the dotted sphere
vec3 hemi(vec2 sp, float z, float side, float ph, float lv) {
    vec3 n = vec3(sp, side * z);
    vec3 q = rotX(rotY(n, ph * 0.20), 0.45);
    float turb = fbm(q * 1.9 + vec3(0.0, ph * 0.10, 0.0));
    float scale = 24.0;
    vec3 g = q * scale;
    vec3 cell = floor(g);
    vec3 fr = fract(g) - 0.5;
    float rnd = hash31(cell);
    vec3 jit = vec3(hash31(cell + 3.1), hash31(cell + 7.7), hash31(cell + 11.3)) - 0.5;
    float dist = length(fr - jit * 0.35);
    float size = 0.20 + 0.30 * turb + 0.10 * lv;
    float dotv = smoothstep(size, size * 0.25, dist) * step(0.18, rnd);
    float depth = 0.5 + 0.5 * side * z;
    float I = (0.35 + 1.4 * pow(depth, 1.4)) * (0.55 + 1.5 * turb) * (0.9 + 0.5 * lv);
    vec3 teal = vec3(0.38, 0.9, 1.0);
    vec3 deep = vec3(0.08, 0.50, 0.70);
    vec3 c = mix(deep, teal, depth) * dotv * I;
    // soft glow between dots, strongest on dense (turbulent) regions
    c += deep * 0.10 * turb * (0.5 + 0.5 * depth);
    return c;
}

void main() {
    vec2 p = (tex_coord0 - 0.5) * 2.0;
    float r = length(p);
    float R = 0.56;
    float lv = clamp(u_level, 0.0, 1.0);
    float ph = u_phase;
    vec3 col = vec3(0.0);
    float alpha = 0.0;

    // faint teal atmosphere
    float hr = max(r - R, 0.0);
    float halo = exp(-hr * (5.5 - 1.5 * lv)) * (0.30 + 0.40 * lv);
    col += vec3(0.08, 0.55, 0.70) * halo;
    alpha = max(alpha, halo * 0.7);

    // drifting dust that streams slowly outward
    float ang = atan(p.y, p.x);
    float u = fract(r * 5.0 - ph * 0.06);
    float cellA = floor((ang + 3.14159) * 22.0 / 6.2831853 * 3.0);
    float rid = floor(r * 5.0 - ph * 0.06);
    float rnd = hash21(vec2(cellA, rid));
    float fa = fract((ang + 3.14159) * 22.0 / 6.2831853 * 3.0) - 0.5;
    float dd = length(vec2(fa * r * 0.9, u - 0.5) * vec2(1.0, 0.6));
    float dust = smoothstep(0.10, 0.0, dd) * step(0.88, rnd) * smoothstep(R * 1.05, R * 1.4, r) * smoothstep(1.0, 0.7, r);
    dust *= 0.5 + 0.5 * sin(u_time * 2.0 + rnd * 40.0);
    col += vec3(0.4, 0.85, 1.0) * dust * (0.5 + 0.8 * lv);
    alpha = max(alpha, dust);

    if (r < R) {
        vec2 sp = p / R;
        float z = sqrt(max(1.0 - dot(sp, sp), 0.0));
        vec3 c = hemi(sp, z, 1.0, ph, lv) + 0.55 * hemi(sp, z, -1.0, ph, lv);
        c += vec3(0.05, 0.45, 0.60) * pow(1.0 - z, 3.0) * 0.45;
        float edge = smoothstep(R, R - 0.01, r);
        c = 1.0 - exp(-c * 2.3);
        col = mix(col, c, edge);
        alpha = max(alpha, edge * clamp(max(max(c.r, c.g), c.b) * 2.2 + 0.05, 0.0, 1.0));
    }
    gl_FragColor = vec4(clamp(col, 0.0, 1.0), clamp(alpha, 0.0, 1.0)) * frag_color;
}
"""


WATER_FRAG = r"""
$HEADER$
uniform float u_time;
uniform float u_phase;
uniform float u_level;
uniform float u_think;
uniform float u_flash;
uniform float u_speak;
uniform float u_ring;
uniform vec4 u_geo;

float h21(vec2 p) {
    p = fract(p * vec2(123.34, 456.21));
    p += dot(p, p + 45.32);
    return fract(p.x * p.y);
}
float vn(vec2 p) {
    vec2 i = floor(p);
    vec2 f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    return mix(mix(h21(i), h21(i + vec2(1.0, 0.0)), f.x),
               mix(h21(i + vec2(0.0, 1.0)), h21(i + vec2(1.0, 1.0)), f.x), f.y);
}
vec2 wv(vec2 w, vec2 dir, float k, float sp, float amp, float t) {
    return dir * (k * amp * cos(dot(w, dir) * k + t * sp));
}
// drifting luminous motes (one candidate per cell)
float motes(vec2 q, float t) {
    vec2 pq = q * 2.4;
    vec2 id = floor(pq);
    vec2 f = fract(pq);
    float rn = h21(id);
    float y = fract(rn * 3.7 + t * 0.035 * (0.6 + rn));
    vec2 p0 = vec2(0.5 + 0.3 * sin(t * 0.6 + rn * 40.0), y);
    float d = length(f - p0);
    float tw = 0.5 + 0.5 * sin(t * (0.9 + rn * 1.6) + rn * 60.0);
    return smoothstep(0.075, 0.0, d) * tw * step(0.6, rn) * sin(3.14159 * y);
}
vec3 skyc(vec3 r, vec3 L, float orbA, float lv) {
    float elev = max(r.y, 0.0);
    float ang = acos(clamp(dot(r, L), -1.0, 1.0));
    vec3 c = mix(vec3(0.05, 0.20, 0.36), vec3(0.0, 0.02, 0.06), smoothstep(0.0, 0.45, elev)) * 0.55;
    c += vec3(0.10, 0.45, 0.75) * exp(-elev * 14.0) * 0.55;
    float s2 = orbA * 2.6;
    c += vec3(0.20, 0.70, 0.95) * exp(-ang * ang / (2.0 * s2 * s2)) * (0.20 + 0.3 * lv);
    return c;
}
void main(void) {
    vec2 uv = tex_coord0;
    vec2 q = (uv - u_geo.xy) * u_geo.zw;          // units of sphere radius, origin = ring centre on the water
    float t = u_phase;
    float lv = u_level;
    const float S = 0.35;
    const float H0 = 0.80;                         // horizon behind the sphere: we look at the water from the front, with distance
    const float hc = 0.60;                         // camera height above the water
    float zc = hc / (H0 * S);                      // distance to the contact point (screen origin)
    float Rw = S * zc;                             // world radius of the sphere
    vec3 C = vec3(0.0, -hc + Rw, zc);              // centre of the sphere
    vec3 L = normalize(C);
    float orbA = atan(Rw / zc);
    vec3 d = normalize(vec3(q.x * S, (q.y - H0) * S, 1.0));
    vec3 col = vec3(0.0);
    float alpha = 0.0;
    if (q.y > H0) {
        // ---- sky: haze at the horizon, soft light of the sphere
        vec3 c = skyc(d, L, orbA, lv);
        float ha = exp(-(q.y - H0) * 3.2) * 0.45 + exp(-pow((q.y - H0) / 0.02, 2.0)) * 0.5;
        col = c;
        alpha = clamp(ha * (1.0 + 0.6 * lv + u_flash) + length(c) * 0.25, 0.0, 0.9);
    } else {
        // ---- water in perspective
        float tt = hc / max(-d.y, 0.002);
        vec3 w3 = d * tt;
        vec2 w = vec2(w3.x, w3.z);
        float att = 1.0 / (1.0 + tt * 0.07);
        float boost = 1.0 + 1.4 * lv + 0.8 * u_speak;
        vec2 g = vec2(0.0);
        g += wv(w, vec2(0.30, 1.00), 1.7, 0.8, 0.018, t);
        g += wv(w, vec2(-0.50, 1.00), 2.9, -1.1, 0.014, t);
        g += wv(w, vec2(0.90, 0.40), 4.1, 0.9, 0.012, t);
        g += wv(w, vec2(-0.20, 1.00), 7.0, 1.6, 0.010, t);
        g += wv(w, vec2(0.77, -0.40), 11.3, -2.3, 0.007, t);
        g *= att * boost * 0.8;
        // rings spreading from the point under the sphere (spiral while thinking, inward while listening)
        vec2 rc = vec2(0.0, zc);
        vec2 rv = w - rc;
        float r = length(rv) + 0.001;
        float th = atan(rv.x, rv.y);
        float ph = r * 7.0 - u_ring * 6.28318 + u_think * 2.0 * th;
        float env = exp(-r * 0.6) * (0.45 + 0.9 * lv + 0.4 * u_speak) * smoothstep(Rw * 0.8, Rw * 1.25, r);
        g += rv / r * (7.0 * cos(ph) * 0.022 * env);
        float crest = pow(max(sin(ph), 0.0), 5.0) * env;
        float fr = Rw + 8.0 * (1.0 - u_flash);
        float fk = exp(-pow((r - fr) / 0.30, 2.0)) * u_flash;
        g += rv / r * (fk * 0.6);
        vec3 n = normalize(vec3(-g.x, 1.0, -g.y));
        float cosv = clamp(dot(n, -d), 0.0, 1.0);
        float F = 0.22 + 0.78 * pow(1.0 - cosv, 3.0);
        vec3 rf = reflect(d, n);
        vec3 refl = skyc(rf, L, orbA, lv);
        // the sphere itself, mirrored and shattered by every wave facet
        vec3 oc = C - w3;
        float tca = dot(oc, rf);
        float d2 = dot(oc, oc) - tca * tca;
        float fw = step(0.0, tca);
        float hitm = smoothstep(Rw * Rw, Rw * Rw * 0.6, d2) * fw;
        float kk = sqrt(max(1.0 - d2 / (Rw * Rw), 0.0));
        vec3 orbc = mix(vec3(0.80, 0.97, 1.0), vec3(0.25, 0.75, 1.0), kk);
        refl += orbc * hitm * 2.2 * (0.8 + 0.6 * lv);
        refl += vec3(0.20, 0.70, 0.95) * exp(-d2 / (Rw * Rw * 3.0)) * 0.30 * fw;
        // body of the water, lit from the sphere with a drifting caustic net
        float gl = exp(-r * r / (4.5 * Rw * Rw));
        float cau = pow(1.0 - abs(vn(w * 3.0 + vec2(t * 0.35, -t * 0.25)) * 2.0 - 1.0), 7.0)
                  + 0.7 * pow(1.0 - abs(vn(w * 5.3 - vec2(t * 0.3, t * 0.2)) * 2.0 - 1.0), 8.0);
        vec3 body = vec3(0.0, 0.035, 0.075) + vec3(0.02, 0.16, 0.24) * exp(-tt * 0.06);
        body += vec3(0.08, 0.50, 0.75) * gl * (0.08 + 0.55 * cau * cau) * (0.55 + 0.5 * lv);
        col = mix(body, refl, F);
        col += vec3(0.22, 0.88, 1.0) * crest * (0.40 + 0.9 * lv) * (0.5 + 0.5 * att);
        col += vec3(0.8, 0.97, 1.0) * fk * 0.9;
        // reflected motes
        col += vec3(0.3, 0.9, 1.0) * motes(vec2(q.x + g.x * 2.0, -q.y), t) * 0.35 * F * 1.5;
        // sheen along the horizon line
        col += vec3(0.5, 0.9, 1.0) * exp(-pow((q.y - H0) / 0.012, 2.0)) * 0.45 * (0.85 + 0.15 * sin(u_time * 0.9 + q.x * 3.0));
        alpha = 0.95;
    }
    // motes in the air around the sphere
    float orbd = length(q - vec2(0.0, 1.0));
    col += vec3(0.4, 0.95, 1.0) * motes(q, t) * exp(-orbd * 0.30) * 1.3;
    alpha = max(alpha, motes(q, t) * exp(-orbd * 0.30));
    col = 1.0 - exp(-col * 1.35);
    // soft edges: the water fades out before the borders of the widget, so no box is visible
    alpha *= smoothstep(0.0, 0.16, uv.x) * smoothstep(1.0, 0.84, uv.x) * smoothstep(0.0, 0.22, uv.y) * smoothstep(1.0, 0.70, uv.y);
    gl_FragColor = vec4(clamp(col, 0.0, 1.0), clamp(alpha, 0.0, 1.0)) * frag_color;
}
"""


GLASS_FRAG = r"""
$HEADER$
uniform float u_time;
uniform float u_phase;
uniform float u_level;
uniform float u_think;
uniform float u_gather;
uniform float u_ofac;
uniform float u_flash;
uniform float u_listen;
uniform float u_speak;
uniform float u_cycles;
uniform float u_orbit;
uniform float u_age;
uniform vec4 u_clip;


float hash31(vec3 p) {
    p = fract(p * 0.3183099 + vec3(0.1, 0.2, 0.3));
    p *= 17.0;
    return fract(p.x * p.y * p.z * (p.x + p.y + p.z));
}
float vnoise(vec3 x) {
    vec3 i = floor(x);
    vec3 f = fract(x);
    f = f * f * (3.0 - 2.0 * f);
    float a = hash31(i);
    float b = hash31(i + vec3(1.0, 0.0, 0.0));
    float c = hash31(i + vec3(0.0, 1.0, 0.0));
    float d = hash31(i + vec3(1.0, 1.0, 0.0));
    float e = hash31(i + vec3(0.0, 0.0, 1.0));
    float g = hash31(i + vec3(1.0, 0.0, 1.0));
    float h = hash31(i + vec3(0.0, 1.0, 1.0));
    float k = hash31(i + vec3(1.0, 1.0, 1.0));
    return mix(mix(mix(a, b, f.x), mix(c, d, f.x), f.y),
               mix(mix(e, g, f.x), mix(h, k, f.x), f.y), f.z);
}
float fbm2(vec3 p) {
    return 0.62 * vnoise(p) + 0.38 * vnoise(p * 2.07 + vec3(1.7, 9.2, 3.1));
}
vec3 rotY(vec3 v, float a) {
    float c = cos(a); float s = sin(a);
    return vec3(c * v.x + s * v.z, v.y, -s * v.x + c * v.z);
}
vec3 rotX(vec3 v, float a) {
    float c = cos(a); float s = sin(a);
    return vec3(v.x, c * v.y - s * v.z, s * v.y + c * v.z);
}

// studio environment seen in the glass: soft light pillars and a horizon glow
vec3 env(vec3 d, float ph) {
    float az = atan(d.x, d.z) + ph * 0.05;
    float st = pow(max(0.0, cos(az * 3.0 + 1.0)), 24.0) * 0.9 + pow(max(0.0, cos(az * 5.0 - 0.6)), 50.0) * 0.6;
    st *= 0.4 + 0.6 * smoothstep(-0.3, 0.7, d.y);
    float hor = exp(-pow(d.y / 0.22, 2.0)) * 0.16;
    return vec3(0.25, 0.75, 1.0) * st + vec3(0.08, 0.30, 0.50) * hor + vec3(0.01, 0.03, 0.06);
}

void main() {
    vec2 uv = (tex_coord0 - 0.5) * 2.0;
    float Rs = 0.25;
    vec2 sp = uv / Rs;
    float r = length(sp);
    float lv = clamp(u_level, 0.0, 1.0);
    float ph = u_phase;
    float ofac = max(u_ofac, 0.04);
    vec3 col = vec3(0.0);
    float alpha = 0.0;

    float streak = exp(-pow(sp.y / 0.020, 2.0)) * exp(-abs(sp.x) * 1.2) * (0.08 + 0.35 * lv + 0.9 * u_flash);
    col += vec3(0.75, 0.88, 1.0) * streak;
    alpha = max(alpha, streak);
    float hr = max(r - 1.0, 0.0);
    float halo = exp(-hr * 3.4) * (0.18 + 0.22 * lv + 0.35 * u_flash) * smoothstep(0.0, 0.3, r);
    col += vec3(0.20, 0.38, 0.60) * halo;
    alpha = max(alpha, halo * 0.9);

    if (r < 1.0) {
        float z0 = sqrt(max(1.0 - r * r, 0.0));
        vec3 n = vec3(sp, z0);
        vec3 I = vec3(0.0, 0.0, -1.0);
        vec3 rf = refract(I, n, 0.72 + 0.02 * sin(ph * 0.5));
        float tmax = max(-2.0 * dot(n, rf), 0.0);

        // ---- volumetric energy inside the glass (6 samples along the refracted ray)
        vec3 acc = vec3(0.0);
        float flow = ph * 0.10;
        for (int i = 0; i < 6; i++) {
            float t = (float(i) + 0.5) / 6.0 * tmax;
            vec3 pos = (n + rf * t) / ofac;
            float rr = length(pos);
            if (rr < 1.0) {
                float tw = u_think * 1.4 * sin(ph * 0.8) + 0.5 * sin(ph * 0.2);
                vec3 q = rotY(pos, tw * pos.y + ph * 0.12);
                q = rotX(q, 0.35);
                // listening pulls the flow inward, otherwise it rises slowly
                vec3 fl = vec3(0.0, flow, 0.0) - u_listen * q * ph * 0.05;
                float d1 = fbm2(q * 2.3 + fl);
                float d2 = fbm2(q * 4.0 - fl * 1.6 + 5.0);
                float neb = smoothstep(0.38, 0.85, d1);
                float fil = exp(-pow((d1 - 0.52) / (0.035 + 0.02 * lv), 2.0));
                float fil2 = exp(-pow((d2 - 0.50) / 0.03, 2.0));
                float core = exp(-rr * rr * (14.0 - 9.0 * u_gather));
                // spiral arms turning around the core (faster while thinking)
                float sang = atan(q.z, q.x);
                float spiral = pow(0.5 + 0.5 * sin(3.0 * sang + 7.0 * log(rr + 0.05) - ph * (0.8 + u_think * 2.4)), 6.0)
                               * smoothstep(0.9, 0.12, rr) * smoothstep(0.03, 0.18, rr);
                // radial energy bolts from the core to the glass
                vec3 bdir = pos / max(rr, 0.001);
                float bn = vnoise(bdir * 4.5 + vec3(0.0, 0.0, u_time * 1.6));
                float bolt = pow(smoothstep(0.66, 0.92, bn), 2.0) * smoothstep(0.95, 0.25, rr) * smoothstep(0.05, 0.25, rr);
                float fade = smoothstep(1.0, 0.75, rr);
                vec3 c = vec3(0.02, 0.10, 0.20) * neb * neb * 0.8;
                c += mix(vec3(0.80, 0.93, 1.0), vec3(0.40, 0.60, 1.0), smoothstep(0.2, 0.9, rr)) * fil * (0.9 + 1.1 * lv + 1.2 * u_think);
                c += vec3(0.85, 0.92, 1.0) * fil2 * 0.30 * (0.4 + lv + u_think);
                c += mix(vec3(0.88, 0.94, 1.0), vec3(0.45, 0.65, 1.0), rr) * spiral * (0.20 + 0.65 * u_think + 0.35 * lv);
                c += vec3(0.85, 0.92, 1.0) * bolt * (0.15 + 1.2 * lv + 0.9 * u_think + 0.7 * u_flash);
                c *= fade;
                c += vec3(1.0, 0.92, 0.80) * core * (0.55 + 1.1 * lv + 1.6 * u_gather + 1.4 * u_flash);
                // floating motes
                vec3 mq = pos * 9.0 + vec3(0.0, ph * 0.3, 0.0);
                float mh = hash31(floor(mq));
                float mote = step(0.982, mh) * smoothstep(0.42, 0.0, length(fract(mq) - 0.5)) * fade;
                c += vec3(0.7, 0.95, 1.0) * mote * (0.6 + 0.5 * sin(u_time * 2.5 + mh * 60.0));
                acc += c;
            }
        }
        acc *= (tmax * 0.55 + 0.05) * 0.26;

        // ---- glass surface: reflections, rim, dispersion, highlights
        vec3 Rv = reflect(I, n);
        float F = 0.06 + 0.94 * pow(1.0 - z0, 4.0);
        vec3 refl = env(Rv, ph) * vec3(0.8, 0.9, 1.0) * (0.6 + 1.3 * F);
        float rim = pow(1.0 - z0, 2.6);
        vec3 disp = mix(vec3(0.25, 0.55, 0.9), vec3(1.0, 0.72, 0.45), smoothstep(0.82, 1.0, r));
        vec3 c = acc + refl * (0.35 + F * 1.2) + disp * rim * 0.55;
        c += vec3(0.75, 0.88, 1.0) * exp(-pow((r - 0.985) / 0.008, 2.0)) * 0.9;
        // softbox highlights
        vec2 h1 = (sp - vec2(-0.42, 0.50)) * vec2(1.0, 2.2);
        c += vec3(0.85, 0.95, 1.0) * exp(-dot(h1, h1) / 0.045) * 0.55;
        vec2 h2 = (sp - vec2(0.50, -0.45)) * vec2(2.4, 1.0);
        c += vec3(0.5, 0.8, 1.0) * exp(-dot(h2, h2) / 0.03) * 0.25;
        float ang = atan(sp.y, sp.x);
        float arcW = exp(-pow((r - 0.90) / 0.014, 2.0));
        float a1 = smoothstep(0.0, 0.08, ang - 2.05) * smoothstep(0.0, 0.08, 2.55 - ang);
        float a2 = smoothstep(0.0, 0.08, ang + 1.05) * smoothstep(0.0, 0.08, -0.55 - ang);
        c += vec3(1.0) * arcW * (a1 + a2) * 0.7;
        // shock-wave when the answer bursts out
        float sw = exp(-pow((r - (0.25 + 0.95 * (1.0 - u_flash))) / 0.05, 2.0)) * u_flash;
        c += vec3(0.8, 0.95, 1.0) * sw * 1.3;
        c = 1.0 - exp(-c * 1.35);
        // tiny colour grade: deeper teal shadows
        c = pow(c, vec3(0.95, 0.92, 0.88));
        float edge = smoothstep(1.0, 0.99, r);
        col = mix(col, c, edge);
        alpha = max(alpha, edge);
    }

    // ================= surroundings: soft glowing rings, waves, sparks (all in the shader) =================
    vec3 fx = vec3(0.0);
    float fxa = 0.0;
    // gyroscope rings (3D rings seen in perspective; the far half is hidden behind the glass)
    for (int i = 0; i < 3; i++) {
        float fi = float(i);
        float ga = u_orbit * 0.3 * (fi + 1.0) * (mod(fi, 2.0) < 0.5 ? 1.0 : -1.0) + fi * 1.1;
        float gt = 1.0 + 0.5 * fi + 0.4 * sin(ph * 0.5 + fi * 1.7);
        float A = (1.42 + 0.12 * fi) * ofac;
        float B = A * abs(cos(gt)) + 0.015;
        float cg = cos(ga); float sg = sin(ga);
        vec2 p2 = vec2(cg * sp.x + sg * sp.y, -sg * sp.x + cg * sp.y);
        float e = length(vec2(p2.x / A, p2.y / B));
        float dd = (e - 1.0) * min(A, B);
        float line = exp(-pow(dd / 0.012, 2.0)) + 0.22 * exp(-pow(dd / 0.05, 2.0));
        float tl = atan(p2.y / B, p2.x / A);
        float front = step(0.0, -sin(tl));            // near half passes in front of the glass
        float vis = (r > 1.0) ? (0.45 + 0.55 * front) : front;
        float tn = u_orbit * (1.3 + 0.5 * fi) + fi * 2.0;
        float da = abs(mod(tl - tn + 3.14159265, 6.2831853) - 3.14159265);
        float tail = exp(-pow(da / (0.25 + 0.6 * u_think), 2.0));
        float node = exp(-pow(length(p2 - vec2(cos(tn) * A, sin(tn) * B)) / 0.035, 2.0));
        float amp = 0.10 + 0.16 * lv + 0.20 * u_think;
        fx += vec3(0.75, 0.88, 1.0) * (line * (amp + 0.35 * tail * (0.3 + u_think)) + node * 0.9) * vis * smoothstep(0.0, 0.3, ofac);
    }
    // outgoing waves in the equator plane while reading aloud (sharp front, soft trailing glow)
    float eq = length(vec2(sp.x, sp.y / 0.22));
    for (int k = 0; k < 3; k++) {
        float u = fract(u_cycles * 0.5 + float(k) / 3.0);
        float x = (eq - (1.1 + 0.8 * u)) / 0.06;
        float prof = (x > 0.0) ? exp(-x * x * 9.0) : exp(x * 0.9) * (0.75 + 0.25 * sin(x * 7.0));
        fx += vec3(0.6, 0.82, 1.0) * prof * (1.0 - u) * (0.10 + 0.55 * lv) * u_speak;
    }
    // listening: soft rings drawn in towards the sphere
    float rc = r;
    for (int k = 0; k < 3; k++) {
        float u = fract(u_cycles * 0.25 + float(k) / 3.0);
        float x = (rc - (2.0 - 0.7 * u)) / 0.05;
        float prof = (x < 0.0) ? exp(-x * x * 9.0) : exp(-x * 0.9) * (0.75 + 0.25 * sin(x * 7.0));
        fx += vec3(0.8, 0.95, 0.9) * prof * u * (0.10 + 0.45 * lv) * u_listen;
    }
    // answer burst: a bright shock ring (plane + sphere) and radial sparks
    float fl = u_flash;
    float xs = (eq - (1.1 + 0.9 * (1.0 - fl))) / 0.05;
    float ps = (xs > 0.0) ? exp(-xs * xs * 9.0) : exp(xs * 0.7);
    fx += vec3(1.0, 0.96, 0.9) * ps * fl * 0.9;
    float xr = (r - (1.1 + 0.9 * (1.0 - fl))) / 0.05;
    float pr = (xr > 0.0) ? exp(-xr * xr * 9.0) : exp(xr * 0.7);
    fx += vec3(0.85, 0.93, 1.0) * pr * fl * 0.7;
    if (u_age >= 0.0) {
        float aang = atan(sp.y, sp.x);
        float cells = 64.0;
        float cf = (aang + 3.14159265) / 6.2831853 * cells;
        float cid = floor(cf);
        float rnd = hash31(vec3(cid, 3.0, 7.0));
        float spd = 0.8 + 0.9 * hash31(vec3(cid, 11.0, 5.0));
        float dcur = 0.2 + spd * 1.4 * (1.0 - exp(-2.5 * u_age));
        float inside = smoothstep(dcur * 0.86, dcur * 0.97, r) * smoothstep(dcur * 1.03, dcur * 0.97, r);
        float side = abs(fract(cf) - 0.5) * 6.2831853 / cells * r;
        float spark = inside * smoothstep(0.008, 0.0, side) * step(0.45, rnd) * max(0.0, 1.0 - u_age / 1.8);
        fx += vec3(0.9, 0.96, 1.0) * spark * 1.6;
    }
    // ripples on the floor under the sphere
    float fe = length(vec2(sp.x, (sp.y + 1.02) / 0.16));
    float energy = max(fl, lv * max(u_speak, u_listen));
    for (int k = 0; k < 3; k++) {
        float u = fract(u_cycles * 0.4 + float(k) / 3.0);
        float x = (fe - (0.7 + 2.4 * u)) / 0.10;
        float prof = (x > 0.0) ? exp(-x * x * 6.0) : exp(x * 0.7);
        fx += vec3(0.55, 0.8, 1.0) * prof * (1.0 - u) * 0.22 * min(1.0, energy * 1.6) * smoothstep(-1.02, -1.4, -abs(sp.y + 0.2));
    }
    // keep every effect inside the widget so it never paints over neighbouring UI
    float cm = smoothstep(u_clip.x, u_clip.x + 0.15, sp.x) * smoothstep(u_clip.y, u_clip.y - 0.15, sp.x)
             * smoothstep(u_clip.z, u_clip.z + 0.15, sp.y) * smoothstep(u_clip.w, u_clip.w - 0.15, sp.y);
    fx *= cm;
    col += fx;
    alpha = max(alpha, clamp(max(max(fx.r, fx.g), fx.b) * 1.6, 0.0, 1.0));
    gl_FragColor = vec4(clamp(col, 0.0, 1.0), clamp(alpha, 0.0, 1.0)) * frag_color;
}
"""


class AuraShaderView(Widget):
    """A quad drawn with AURA_FRAG; `ok` is False when the shader failed to compile."""

    def __init__(self, frag=None, **kwargs):
        self.canvas = RenderContext(use_parent_projection=True, use_parent_modelview=True,
                                    use_parent_frag_modelview=True)
        super().__init__(**kwargs)
        self.ok = False
        try:
            self.src = frag or AURA_FRAG
            self.canvas.shader.fs = self.src
            self.ok = bool(getattr(self.canvas.shader, "success", True))
        except Exception:
            self.ok = False
        if self.ok:
            with self.canvas:
                Color(1, 1, 1, 1)
                self.quad = Rectangle(pos=self.pos, size=self.size)

    def place(self, cx, cy, side):
        self.quad.pos = (cx - side / 2, cy - side / 2)
        self.quad.size = (side, side)

    def use_mesh(self):
        """Replace the Rectangle by a Mesh with explicit texture coordinates: v = 0 at the bottom edge and
        1 at the top edge on every device (a Rectangle's default coordinates can come out upside down)."""
        self.canvas.remove(self.quad)
        with self.canvas:
            self.mesh = Mesh(vertices=[0, 0, 0, 0, 1, 0, 1, 0, 1, 1, 1, 1, 0, 1, 0, 1],
                             indices=[0, 1, 2, 0, 2, 3], mode="triangles")

    def place_rect(self, x, y, w, h):
        self.mesh.vertices = [x, y, 0.0, 0.0, x + w, y, 1.0, 0.0, x + w, y + h, 1.0, 1.0, x, y + h, 0.0, 1.0]

    def update(self, t, phase, level, **extra):
        self.canvas["u_time"] = float(t % 1000.0)
        self.canvas["u_phase"] = float(phase)
        self.canvas["u_level"] = float(level)
        for key, value in extra.items():
            # only set uniforms the shader really declares (the compiler drops unused ones)
            if ("uniform float " + key + ";") in getattr(self, "src", ""):
                self.canvas[key] = float(value)


class AnimatedCore(Widget):
    def __init__(self, theme_index=0, **kwargs):
        super().__init__(**kwargs)
        self.theme_index = theme_index
        self.phase = ANIM["phase"]
        self.level = ANIM["level"]
        self.clock_t = ANIM["clock_t"]
        self.fib, self.dashes, self.reds = [], [], []
        if theme_index == 1:
            n = 1300
            for k in range(n):
                y = 1 - 2 * (k + 0.5) / n
                rr = math.sqrt(1 - y * y)
                t = k * 2.39996
                self.fib.append((math.cos(t) * rr, y, math.sin(t) * rr))
            # per-particle constants for the "answer ready" sequence: stagger, burst speed, swirl side, angle
            seq_rnd = random.Random(5)
            self.pd = [seq_rnd.random() for _ in range(n)]
            self.pk = [seq_rnd.uniform(1.3, 2.7) for _ in range(n)]
            self.psgn = [1.0 if seq_rnd.random() < 0.5 else -1.0 for _ in range(n)]
            self.pa = [seq_rnd.uniform(0.0, math.pi * 2) for _ in range(n)]
            # orbiting dust on three tilted rings: (ring, start angle, speed, size)
            orb_rnd = random.Random(21)
            self.orbit = []
            for ring in range(3):
                for _ in range(150):
                    # belt-like cloud: angle, speed, size, plus radial and vertical scatter (thickness of the belt)
                    self.orbit.append((ring, orb_rnd.uniform(0, math.pi * 2),
                                       orb_rnd.uniform(0.85, 1.15), orb_rnd.uniform(0.3, 1.0),
                                       orb_rnd.gauss(0, 0.07), orb_rnd.gauss(0, 0.06)))
        if theme_index == 2:
            rnd = random.Random(7)
            self.dashes = [(rnd.uniform(0, math.pi * 2), rnd.uniform(-1.5, 1.5)) for _ in range(300)]
            self.reds = [(rnd.uniform(0, math.pi * 2), rnd.uniform(-1.2, 1.2)) for _ in range(6)]
        self.bind(pos=self.redraw, size=self.redraw)
        self._event = Clock.schedule_interval(self.animate, 1 / 20 if theme_index == 1 else 1 / 24)
        self.redraw()

    def on_parent(self, widget, parent):
        if parent is None and getattr(self, "_event", None):
            self._event.cancel()
            self._event = None

    def animate(self, dt):
        app = App.get_running_app()
        if app is not None and getattr(app, "animation_paused", False):
            return
        state = getattr(app, "orb_state", "idle") if app is not None else "idle"
        dt = min(dt, 0.1)
        self.clock_t += dt
        t = self.clock_t
        if state == "listening":
            target = 0.35 + 0.45 * abs(math.sin(t * 3.1) * math.sin(t * 1.3 + 1.0))
            boost = 1.9
        elif state == "speaking":
            target = 0.30 + 0.50 * abs(math.sin(t * 6.2) * (0.6 + 0.4 * math.sin(t * 1.7)))
            boost = 1.4
        else:
            target, boost = 0.0, 1.0
        self.level += (target - self.level) * min(1.0, dt * 8.0)
        # Pulse period by state (ms): ready 3000, answering 800, listening 300.
        period = PULSE_PERIOD_MS.get(state, 1500) / 1000.0
        self.pulse_cycles = getattr(self, "pulse_cycles", 0.0) + dt / period
        self.pulse = 0.5 + 0.5 * math.sin(self.pulse_cycles * 2 * math.pi)
        # Particle orb: smooth rotation speed per state and a one-shot "answer ready" flash
        rk_target = {"idle": 0.5, "thinking": 2.4, "speaking": 1.3, "listening": 1.0}.get(state, 0.8)
        self.rotk = getattr(self, "rotk", 0.5)
        self.rotk += (rk_target - self.rotk) * min(1.0, dt * 3.0)
        self.rot = getattr(self, "rot", 0.0) + dt * 0.4 * self.rotk
        osp = {"idle": 0.5, "thinking": 2.2, "speaking": 1.2, "listening": -1.4}.get(state, 0.8)
        self.orbit_ang = getattr(self, "orbit_ang", 0.0) + dt * 0.5 * osp
        # "Answer ready" sequence (thinking -> speaking): the orbiting dust runs to the centre for 2 s,
        # bursts outward fast, then flows back to its working orbit over ~1.6 s.
        if getattr(self, "state_now", "idle") == "thinking" and state == "speaking":
            self.ready_t = 0.0
            self.ready_burst = False
        rt = getattr(self, "ready_t", None)
        if rt is not None:
            rt += dt
            if rt >= 2.0 and not getattr(self, "ready_burst", False):
                self.ready_burst = True
                self.flash = 1.0
            self.ready_t = rt if rt < 4.0 else None
        self.flash = max(0.0, getattr(self, "flash", 0.0) - dt / 0.9)
        tw_target = 1.0 if state == "thinking" else 0.0
        self.think_w = getattr(self, "think_w", 0.0)
        self.think_w += (tw_target - self.think_w) * min(1.0, dt * 4.0)
        self.state_now = state
        self.phase += dt * 0.8 * boost
        ANIM["phase"], ANIM["clock_t"], ANIM["level"] = self.phase, self.clock_t, self.level
        self.redraw()

    def draw_aura(self, cx, cy, R, accent, accent2):
        lv = self.level
        R = R * (1 + 0.10 * lv)
        p = self.phase
        halo = radial_texture("aura_halo", ((0, (50, 100, 255, 115)), (0.5, (30, 70, 220, 44)),
                                            (1, (20, 40, 160, 0))))
        hs = min(R * (4.4 + 1.4 * lv), min(self.width, self.height))
        Color(1, 1, 1, 0.8 + 0.2 * lv)
        Rectangle(texture=halo, pos=(cx - hs / 2, cy - hs / 2), size=(hs, hs))
        body = radial_texture("aura_body", ((0, (1, 3, 10, 255)), (0.7, (3, 9, 30, 255)),
                                            (1, (8, 34, 100, 255))))
        Color(1, 1, 1, 1)
        Rectangle(texture=body, pos=(cx - R, cy - R), size=(2 * R, 2 * R))
        core = radial_texture("aura_core", ((0, (40, 110, 255, 95)), (1, (40, 110, 255, 0))))
        cs = R * 1.5
        Color(1, 1, 1, 0.7 + 0.3 * lv)
        Rectangle(texture=core, pos=(cx + R * 0.28 - cs / 2, cy - R * 0.32 - cs / 2), size=(cs, cs))
        colors = (
            accent,
            accent2,
            ((accent[0] + accent2[0]) / 2, (accent[1] + accent2[1]) / 2, (accent[2] + accent2[2]) / 2)
        )
        fades = (0.35, 0.8, 0.8, 0.35)
        for j in range(3):
            b_axis = R * (0.30 + 0.22 * j + 0.05 * math.sin(p * 1.1 + j * 2)
                          + 0.05 * lv * math.sin(p * 4 + j))
            rot = p * (0.35 + 0.10 * j) * (1 if j % 2 == 0 else -1) + j * 1.9
            t0 = p * (0.8 + 0.2 * j) + j * 2.1
            cr, sr = math.cos(rot), math.sin(rot)
            pts = []
            for n in range(61):
                t = t0 + n / 60.0 * 4.2
                ex, ey = R * 0.96 * math.cos(t), b_axis * math.sin(t)
                pts.append((cx + ex * cr - ey * sr, cy + ex * sr + ey * cr))
            r, g, b = colors[j]
            for chunk in range(4):
                flat = []
                for px, py in pts[chunk * 15: chunk * 15 + 16]:
                    flat.extend((px, py))
                f = fades[chunk]
                Color(r, g, b, (0.10 + 0.10 * lv) * f)
                Line(points=flat, width=R * 0.16)
                Color(r, g, b, 0.22 * f)
                Line(points=flat, width=R * 0.08)
                Color(0.8, 0.92, 1, 0.95 * f)
                Line(points=flat, width=R * 0.03)
        inner = radial_texture("aura_inner", ((0, (40, 90, 255, 0)), (0.55, (40, 90, 255, 0)),
                                              (1, (60, 120, 255, 90))))
        Color(1, 1, 1, 1)
        Rectangle(texture=inner, pos=(cx - R, cy - R), size=(2 * R, 2 * R))
        Color(*accent2, 0.10)
        Line(circle=(cx, cy, R), width=R * 0.12)
        Color(*accent2, 0.30)
        Line(circle=(cx, cy, R), width=R * 0.05)
        Color(*accent2, 0.9)
        Line(circle=(cx, cy, R), width=dp(1.4))
        start = (p * 40) % 360
        Color(0.75, 0.88, 1, 0.18)
        Line(circle=(cx, cy, R, start, start + 100), width=R * 0.08)
        Color(0.85, 0.94, 1, 0.95)
        Line(circle=(cx, cy, R, start, start + 100), width=dp(2.6) * (1 + lv), cap="round")

    def draw_particles(self, cx, cy, R, accent, accent2):
        """Dotted particle sphere: 1300 fine points, bright wave crests over a cyan glow, faint links, surface waves, a scan band and
        orbiting dust. Calm when ready, twisting while thinking, a flash when the answer is ready,
        outward waves while reading aloud, inward ripples while the microphone listens."""
        lv = self.level
        state = getattr(self, "state_now", "idle")
        pulse = getattr(self, "pulse", 0.0)
        flash = getattr(self, "flash", 0.0)
        cycles = getattr(self, "pulse_cycles", 0.0)
        rot = getattr(self, "rot", 0.0)
        R = R * (1 + 0.10 * lv + 0.02 * pulse + 0.04 * flash)
        # no backing disc / outline ring: the particles float free
        # cyan light filling the whole orb, brighter towards a soft rim, then fading into the dark
        fill = radial_texture("p_fill", ((0, (30, 150, 220, 70)), (0.55, (40, 185, 245, 95)),
                                         (0.82, (70, 215, 255, 140)), (0.93, (110, 232, 255, 110)),
                                         (1, (40, 200, 255, 0))))
        fs = R * 2.5 * (1 + 0.05 * lv + 0.04 * flash)
        Color(1, 1, 1, min(1.0, 0.85 + 0.3 * lv + 0.4 * flash))
        Rectangle(texture=fill, pos=(cx - fs / 2, cy - fs / 2), size=(fs, fs))
        glow = radial_texture("p_glow", ((0, (40, 200, 255, 0)), (0.55, (40, 200, 255, 0)),
                                         (0.8, (40, 200, 255, 40)), (1, (40, 200, 255, 0))))
        gs = min(R * 3 * (1 + 0.3 * lv + 0.25 * flash), min(self.width, self.height))
        Color(1, 1, 1, min(1.0, 0.8 + 0.5 * flash))
        Rectangle(texture=glow, pos=(cx - gs / 2, cy - gs / 2), size=(gs, gs))
        p = self.phase
        cs, sn = math.cos(rot), math.sin(rot)
        tc, ts = 0.9004, 0.4350
        base = {"idle": 0.085, "thinking": 0.13, "speaking": 0.15, "listening": 0.12}.get(state, 0.09)
        amp = base * (1 + (0.6 * pulse if state == "thinking" else 2.4 * lv)) * (1 + 0.8 * flash)
        squeeze = (1.0 - 0.05 * pulse * (0.4 + lv)) if state == "listening" else 1.0
        # twist (spiral) of the whole shell and a travelling surface wave
        twist = {"idle": 0.15 * math.sin(p * 0.3), "thinking": 1.1 * math.sin(p * 0.9),
                 "speaking": 0.35 * lv * math.sin(p * 1.3),
                 "listening": -0.25 * math.sin(p * 1.1)}.get(state, 0.0)
        wave_k = {"idle": 0.12, "thinking": 0.30, "speaking": 0.25 + 0.6 * lv,
                  "listening": 0.22 + 0.4 * lv}.get(state, 0.12)
        wave_dir = 3.0 if state != "listening" else -4.0
        tw_c, tw_s = {}, {}

        def shell(x, y, z):
            ta = twist * y
            tcx, tsx = math.cos(ta), math.sin(ta)
            x, z = x * tcx + z * tsx, -x * tsx + z * tcx
            n = (math.sin(x * 2.3 + p * 1.2) * math.sin(y * 2.9 - p * 0.9)
                 + 0.6 * math.sin(z * 3.3 + p * 1.5) + 0.4 * math.sin((x + y + z) * 5 + p * 2)
                 + wave_k * math.sin(7.0 * y - p * wave_dir)
                 + 0.7 * math.sin(x * 6.0 + z * 4.0 + p * 1.1) * math.sin(y * 5.0 - p * 0.7))
            rr = (1 + amp * n) * squeeze
            X, Y, Z = x * rr, y * rr, z * rr
            x1 = X * cs + Z * sn
            z1 = -X * sn + Z * cs
            y1 = Y * tc - z1 * ts
            z2 = Y * ts + z1 * tc
            return cx + x1 * R, cy + y1 * R, z2, n

        rt = getattr(self, "ready_t", None)
        seq = rt is not None
        line_k = 1.0
        if seq:                              # the wire grid dissolves while the particles gather, then returns
            line_k = (1.0 - rt / 2.0) if rt < 2.0 else (0.0 if rt < 3.0 else min(1.0, (rt - 3.0) / 0.95))
        if line_k > 0.02:
            Color(*accent, (0.06 + 0.08 * lv + 0.25 * flash) * line_k)
            for k in range(1, 13):
                y = -1 + 2 * k / 13.0
                r0 = math.sqrt(1 - y * y)
                pts = []
                for n in range(37):
                    t = n / 36.0 * math.pi * 2
                    px, py, _z, _n = shell(math.cos(t) * r0, y, math.sin(t) * r0)
                    pts.extend((px, py))
                Line(points=pts, width=dp(0.5))
        proj = []
        near, mid, far, hot, crest = [], [], [], [], []
        scan = math.sin(p * (0.6 if state == "idle" else 1.6))
        for idx, (x, y, z) in enumerate(self.fib):
            px, py, z2, wn = shell(x, y, z)
            if seq:
                d, kk, sg = self.pd[idx], self.pk[idx], self.psgn[idx]
                vx, vy = px - cx, py - cy
                if rt < 2.0:
                    # 1) every particle spirals into the centre, each with its own small delay
                    u = min(1.0, max(0.0, (rt - 0.5 * d) / 1.5))
                    f = 1.0 - 0.97 * u * u
                    ang = u * u * 2.4 * sg
                    ca, sa = math.cos(ang), math.sin(ang)
                    px, py = cx + (vx * ca - vy * sa) * f, cy + (vx * sa + vy * ca) * f
                else:
                    vlen = math.hypot(vx, vy)
                    if vlen < 0.08 * R:
                        dx, dy = math.cos(self.pa[idx]), math.sin(self.pa[idx])
                    else:
                        dx, dy = vx / vlen, vy / vlen
                    if rt < 2.35:
                        # 2) burst: each particle flies out along its own direction
                        ub = (rt - 2.0) / 0.35
                        dist = R * (0.03 + kk * (1.0 - (1.0 - ub) ** 3))
                        px, py = cx + dx * dist, cy + dy * dist
                    else:
                        # 3) each particle curves back to its own place; the last one lands exactly at 4.0 s
                        ur = min(1.0, max(0.0, (rt - 2.35 - 0.4 * d) / 1.2))
                        sm = ur * ur * (3 - 2 * ur)
                        ex, ey = cx + dx * R * (0.03 + kk), cy + dy * R * (0.03 + kk)
                        bend = R * 0.30 * sg * math.sin(math.pi * sm)
                        px = ex + (px - ex) * sm - dy * bend
                        py = ey + (py - ey) * sm + dx * bend
            proj.append((px, py, z2))
            if not seq and abs(y - scan) < 0.045:
                if z2 > -0.2:
                    hot.extend((px, py))
            if z2 > -0.1 and wn > 0.9:
                crest.extend((px, py))      # wave crests catch the light
            elif z2 > 0.35:
                near.extend((px, py))
            elif z2 > -0.3:
                mid.extend((px, py))
            else:
                far.extend((px, py))
        # web of links between neighbouring points on the near side
        Color(*accent, (0.05 + 0.08 * lv + 0.22 * flash) * line_k)
        n_pts = len(proj)
        for i in range(0, n_pts, 5):
            if line_k <= 0.02:
                break
            a = proj[i]
            b = proj[(i + 34) % n_pts]
            if a[2] > 0.25 and b[2] > 0.25:
                Line(points=[a[0], a[1], b[0], b[1]], width=dp(0.4))
        mid_col = (*accent2, 0.85) if state == "thinking" else (0.38, 0.90, 1, 0.8)
        if far:
            Color(0.10, 0.56, 0.69, 0.50)
            Point(points=far, pointsize=dp(0.42))
        if mid:
            Color(*mid_col)
            Point(points=mid, pointsize=dp(0.55))
        if near:
            Color(0.85, 0.98, 1, 1)
            Point(points=near, pointsize=dp(0.70 + 0.3 * flash))
        if crest:
            Color(1, 1, 1, 0.95)
            Point(points=crest, pointsize=dp(0.95 + 0.3 * flash))
        if hot:
            Color(1, 1, 1, 0.9 if state != "idle" else 0.55)
            Point(points=hot, pointsize=dp(1.1))
        # orbiting dust on three tilted rings (dimmer behind the sphere)
        speed_k = {"idle": 0.5, "thinking": 2.2, "speaking": 1.2, "listening": -1.4}.get(state, 0.8)
        orb_ang = getattr(self, "orbit_ang", 0.0)
        tw = getattr(self, "think_w", 0.0)
        rt = getattr(self, "ready_t", None)
        gather = 0.0
        if rt is None:
            ofac, burst = 1.0, False
        elif rt < 2.0:                      # 1) run to the centre (ease-in)
            u = rt / 2.0
            ofac, burst, gather = 1.0 - 0.97 * u * u, False, u
        elif rt < 2.3:                      # 2) fast burst outward
            u = (rt - 2.0) / 0.3
            ofac, burst = 0.03 + 2.2 * (1 - (1 - u) ** 3), True
        else:                               # 3) flow back to the working orbit
            u = min(1.0, (rt - 2.3) / 1.6)
            sm = u * u * (3 - 2 * u)
            ofac, burst = 2.23 + (1.0 - 2.23) * sm, True
        if gather > 0:                      # the centre glows while the dust gathers
            core = radial_texture("p_core", ((0, (200, 250, 255, 255)), (0.4, (60, 200, 255, 120)),
                                             (1, (40, 200, 255, 0))))
            cr = R * (0.15 + 0.55 * gather)
            Color(1, 1, 1, min(1.0, 0.25 + 0.75 * gather))
            Rectangle(texture=core, pos=(cx - cr, cy - cr), size=(2 * cr, 2 * cr))
        tilts = (0.55, -0.95, 1.35)
        radii = (1.28, 1.46, 1.64)
        fr = ([], [], [])
        bk = ([], [], [])
        haze = []
        ca_y, sa_y = math.cos(rot * 0.5), math.sin(rot * 0.5)
        if rt is None:
            dust_scatter = 0.0
        elif rt < 2.3:
            dust_scatter = 1.0
        else:
            _u = min(1.0, (rt - 2.3) / 1.6)
            dust_scatter = 1.0 - _u * _u * (3 - 2 * _u)   # fades to 0, so nothing jumps when the sequence ends
        for oi, (ring, a0, sp, sz, rj, hz) in enumerate(self.orbit):
            # thinking: every dot wobbles, so each ring twists like a rope
            a = a0 + orb_ang * sp * (1.0 + 0.35 * ring) + tw * 0.9 * math.sin(a0 * 3 + p * 2.6)
            tilt = tilts[ring] + tw * 0.55 * math.sin(p * 1.4 + ring * 2.0 + a0)
            f = ofac * (1.0 + ((0.75 + 0.5 * sz) - 1.0) * dust_scatter)
            if rt is not None and rt < 2.0:
                a += gather * 4.0 * sp          # spiral inward while gathering
            # slow breathing drift of each grain so the belt looks like drifting dust, not a rigid ring
            drift = 0.03 * math.sin(a0 * 7 + p * 0.5)
            rad = (radii[ring] + rj + drift) * f * (1 + 0.10 * tw * math.sin(a0 * 5 + p * 3.1))
            rx, rz = math.cos(a) * rad, math.sin(a) * rad
            ct, st = math.cos(tilt), math.sin(tilt)
            y1, z1 = -rz * st + hz * f, rz * ct
            x2, z2 = rx * ca_y + z1 * sa_y, -rx * sa_y + z1 * ca_y
            pt = (cx + x2 * R, cy + y1 * R)
            cls = 0 if sz < 0.55 else (1 if sz < 0.8 else 2)
            if z2 > 0 or rad < 0.5:
                fr[cls].extend(pt)
            else:
                bk[cls].extend(pt)
            if oi % 5 == 0:
                haze.append((pt[0], pt[1], z2 > 0 or rad < 0.5, sz))
        # soft translucent puffs first (the "cloud" body), then the grains on top
        hz_tex = radial_texture("p_haze", ((0, (150, 230, 255, 70)), (0.5, (80, 200, 255, 30)),
                                           (1, (40, 170, 255, 0))))
        for hx, hy, hfront, hsz in haze:
            hs = R * (0.10 + 0.16 * hsz) * (0.6 + 0.4 * ofac)
            Color(1, 1, 1, (0.55 if hfront else 0.22) * (1.0 if not burst else 1.3))
            Rectangle(texture=hz_tex, pos=(hx - hs, hy - hs), size=(2 * hs, 2 * hs))
        for cls, (psz, alpha) in enumerate(((0.45, 0.30), (0.65, 0.40), (0.95, 0.50))):
            if bk[cls]:
                Color(0.15, 0.6, 0.75, alpha)
                Point(points=bk[cls], pointsize=dp(psz * 0.8))
        for cls, (psz, alpha) in enumerate(((0.55, 0.55), (0.85, 0.80), (1.25, 0.95))):
            if fr[cls]:
                Color(0.6, 0.95, 1, 1.0 if burst else alpha)
                Point(points=fr[cls], pointsize=dp(psz * (1.25 if burst else 1.0)))
        # ---- state effects around the sphere
        if state == "thinking":
            a0 = rot * 57.3 * 1.6
            Color(*accent2, 0.85)
            Line(circle=(cx, cy, R * 1.42, a0, a0 + 75), width=dp(1.4), cap="round")
            Color(*accent, 0.6)
            Line(circle=(cx, cy, R * 1.52, a0 + 180, a0 + 225), width=dp(1.0), cap="round")
        elif state == "speaking":
            for k in range(3):
                u = (cycles * 0.5 + k / 3.0) % 1.0
                Color(*accent, (1 - u) * (0.15 + 0.6 * lv))
                Line(circle=(cx, cy, R * (1.3 + 0.7 * u)), width=dp(1.0))
        elif state == "listening":
            for k in range(3):
                u = (cycles * 0.25 + k / 3.0) % 1.0
                Color(0.7, 1, 0.9, u * (0.20 + 0.55 * lv))
                Line(circle=(cx, cy, R * (2.0 - 0.7 * u)), width=dp(1.0))
        if flash > 0:
            u = 1.0 - flash
            Color(1, 1, 1, flash * 0.85)
            Line(circle=(cx, cy, R * (1.25 + 0.9 * u)), width=dp(1.8))

    def ready_factor(self):
        """(radius factor, gather 0..1, burst?) of the "answer ready" sequence: gather, burst, return."""
        rt = getattr(self, "ready_t", None)
        if rt is None:
            return 1.0, 0.0, False
        if rt < 2.0:
            u = rt / 2.0
            return 1.0 - 0.97 * u * u, u, False
        if rt < 2.3:
            u = (rt - 2.0) / 0.3
            return 0.03 + 1.6 * (1 - (1 - u) ** 3), 0.0, True
        u = min(1.0, (rt - 2.3) / 1.6)
        return 1.63 + (1.0 - 1.63) * (u * u * (3 - 2 * u)), 0.0, True

    def glass_geometry(self):
        size = min(self.width, self.height)
        # the sphere bobs gently on the water
        return self.center_x, self.y + self.height * 0.56 + size * 0.34 * 0.03 * math.sin(self.phase * 0.8), size * 0.34

    def update_glass_shader(self):
        """GPU glass sphere (shader child) + drawn floor/pillars (canvas.before). False if unavailable."""
        if getattr(self, "_shader_failed", False):
            return False
        try:
            wview = getattr(self, "_water_view", None)
            if wview is None and not getattr(self, "_water_failed", False):
                wview = AuraShaderView(frag=WATER_FRAG)
                if wview.ok:
                    wview.use_mesh()
                    self._water_view = wview
                    self.add_widget(wview)        # added first, so it is drawn behind the glass sphere
                else:
                    self._water_failed = True
                    wview = None
            view = getattr(self, "_shader_view", None)
            if view is None:
                view = AuraShaderView(frag=GLASS_FRAG)
                if not view.ok:
                    self._shader_failed = True
                    self.canvas.before.clear()
                    return False
                self._shader_view = view
                self.add_widget(view)
            cx, cy, R = self.glass_geometry()
            self.canvas.before.clear()
            if wview is not None:
                state_w = getattr(self, "state_now", "idle")
                rs = {"idle": 0.10, "thinking": 0.25, "speaking": 0.40 + 0.3 * self.level,
                      "listening": -0.22}.get(state_w, 0.12)
                self._ring_t = getattr(self, "_ring_t", 0.0) + 0.016 * rs
                size_w = min(self.width, self.height)
                Rw = size_w * 0.34
                wl = self.y + self.height * 0.56 - Rw * 1.02   # fixed waterline: the sphere bobs above it
                wview.place_rect(self.x, self.y, self.width, self.height)
                wview.canvas["u_geo"] = ((cx - self.x) / max(self.width, 1.0), (wl - self.y) / max(self.height, 1.0),
                                         self.width / Rw, self.height / Rw)
                wview.update(self.clock_t, self.phase, min(1.0, self.level),
                             u_think=getattr(self, "think_w", 0.0), u_flash=getattr(self, "flash", 0.0),
                             u_speak=getattr(self, "_speak_w", 0.0), u_ring=self._ring_t)
            else:
                with self.canvas.before:
                    self.draw_glass_scene(cx, cy, R)
            view.place(cx, cy, R * 8.0)  # the shader sphere has radius 0.25 of the half quad; rings need room
            ofac, gather, _burst = self.ready_factor()
            state = getattr(self, "state_now", "idle")
            lv = self.level
            self._listen_w = getattr(self, "_listen_w", 0.0)
            self._listen_w += ((1.0 if state == "listening" else 0.0) - self._listen_w) * 0.15
            if state == "listening":
                ofac *= 1.0 - 0.06 * getattr(self, "pulse", 0.0) * (0.4 + lv)
            self._speak_w = getattr(self, "_speak_w", 0.0)
            self._speak_w += ((1.0 if state == "speaking" else 0.0) - self._speak_w) * 0.15
            rt = getattr(self, "ready_t", None)
            age = (rt - 2.0) if (rt is not None and 2.0 <= rt < 3.8) else -1.0
            clip = (-(cx - self.x) / R, (self.right - cx) / R, -(cy - self.y) / R, (self.top - cy) / R)
            if "uniform vec4 u_clip;" in getattr(view, "src", ""):
                view.canvas["u_clip"] = tuple(float(v) for v in clip)
            view.update(self.clock_t, self.phase, min(1.0, lv + 0.08 * getattr(self, "pulse", 0.0)),
                        u_think=getattr(self, "think_w", 0.0), u_gather=gather, u_ofac=ofac,
                        u_flash=getattr(self, "flash", 0.0), u_listen=self._listen_w,
                        u_speak=self._speak_w, u_cycles=getattr(self, "pulse_cycles", 0.0),
                        u_orbit=getattr(self, "orbit_ang", 0.0), u_age=age)
            return True
        except Exception:
            self._shader_failed = True
            try:
                self.canvas.before.clear()
                if getattr(self, "_shader_view", None) is not None:
                    self.remove_widget(self._shader_view)
                if getattr(self, "_water_view", None) is not None:
                    self.remove_widget(self._water_view)
                    self._water_view = None
                    self._water_failed = True
            except Exception:
                pass
            return False

    def draw_glass_scene(self, cx, cy, R):
        """The sphere floats on top of dark water: a waterline with haze, wavy perspective ripples, rings
        spreading from where the sphere touches the surface, a broken reflection column, glints and
        splash drops when the answer bursts."""
        lv = self.level
        flash = getattr(self, "flash", 0.0)
        state = getattr(self, "state_now", "idle")
        p = self.phase
        cycles = getattr(self, "pulse_cycles", 0.0)
        w, x0, y0 = self.width, self.x, self.y
        wl = self.y + self.height * 0.56 - R * 1.02     # fixed waterline (the sphere bobs a little above it)
        wh = max(wl - y0, 1)
        boost = min(1.8, 1 + 0.5 * lv + 0.8 * flash)
        # --- water body: glossy dark teal at the horizon, black in the foreground
        body = linear_texture("s_body", ((0, (0, 4, 12, 220)), (0.55, (3, 22, 40, 190)), (1, (14, 70, 100, 190))))
        Color(1, 1, 1, 1)
        Rectangle(texture=body, pos=(x0, y0), size=(w, wh))
        # --- haze hanging just above the horizon, and a bright waterline
        haze = linear_texture("s_haze", ((0, (60, 170, 230, 70)), (1, (30, 120, 200, 0))))
        Color(1, 1, 1, min(1.0, 0.8 * boost))
        Rectangle(texture=haze, pos=(x0, wl), size=(w, R * 0.7))
        glowl = radial_texture("s_line", ((0, (120, 220, 255, 150)), (1, (60, 170, 255, 0))))
        Color(1, 1, 1, min(1.0, 0.55 * boost))
        Rectangle(texture=glowl, pos=(x0 - w * 0.1, wl - dp(7)), size=(w * 1.2, dp(14)))
        # --- slow mist banks drifting along the horizon
        for k in range(3):
            mx = x0 + w * ((0.2 + 0.3 * k + p * 0.01 * (1 + k)) % 1.2 - 0.1)
            Color(1, 1, 1, 0.16)
            Rectangle(texture=glowl, pos=(mx - w * 0.3, wl - dp(4)), size=(w * 0.6, R * 0.5))
        # --- wavy ripple lines in perspective, gliding towards the viewer
        for k in range(10):
            t = (k / 10.0 + p * 0.02) % 1.0
            y = wl - wh * t ** 1.7
            amp = dp(1.0 + 3.0 * t) * (1 + 0.8 * lv)
            pts = []
            for n in range(21):
                u = n / 20.0
                pts.extend((x0 + w * u, y + amp * math.sin(u * 15 + p * 1.2 + k * 1.7)))
            Color(0.45, 0.85, 1, (0.04 + 0.13 * t) * (1 - 0.3 * t) * min(1.6, boost))
            Line(points=pts, width=dp(0.7 + 0.5 * t))
        # --- reflection column under the sphere, broken into streaks by the ripples
        nstreak = 16
        for k in range(nstreak):
            d = k / float(nstreak)
            y = wl - R * (0.03 + 0.09 * k ** 1.08) * 0.9
            if y < y0:
                break
            half = R * 0.95 * (1.0 - d) ** 0.6
            off = R * 0.07 * d * math.sin(p * 2.0 + k * 0.9) * (1 + 1.5 * lv)
            Color(0.5, 0.92, 1, min(1.0, (0.42 * (1 - d) + 0.04) * boost))
            Line(points=[cx - half + off, y, cx + half + off, y], width=dp(2.4 - 1.2 * d))
        refl = radial_texture("g_refl", ((0, (70, 190, 255, 140)), (1, (70, 190, 255, 0))))
        Color(1, 1, 1, min(1.0, 0.8 * boost))
        Rectangle(texture=refl, pos=(cx - R * 1.9, wl - R * 0.38), size=(R * 3.8, R * 0.76))
        Color(1, 1, 1, min(1.0, 0.35 * boost))
        Rectangle(texture=refl, pos=(cx - R * 0.9, wl - R * 1.5), size=(R * 1.8, R * 1.5))
        # --- rings spreading from the contact point: slow when calm, faster while talking
        speed = {"idle": 0.12, "thinking": 0.30, "speaking": 0.45 + 0.3 * lv, "listening": 0.22}.get(state, 0.15)
        self._ring_t = getattr(self, "_ring_t", 0.0) + 0.016 * speed
        for k in range(4):
            u = (self._ring_t + k * 0.25) % 1.0
            rr = R * (0.8 + 2.6 * u)
            Color(0.55, 0.92, 1, (1 - u) ** 1.6 * (0.35 + 0.35 * lv) * min(1.5, boost))
            Line(ellipse=(cx - rr, wl - rr * 0.17, rr * 2, rr * 0.34), width=dp(1.1), segments=48)
        if flash > 0:
            u = 1.0 - flash
            rr = R * (0.9 + 3.2 * u)
            Color(1, 1, 1, flash * 0.8)
            Line(ellipse=(cx - rr, wl - rr * 0.17, rr * 2, rr * 0.34), width=dp(2), segments=48)
            # splash drops thrown up from the contact point
            for i in range(14):
                f = (i - 6.5) / 6.5
                hgt = R * (1.5 * u - 2.2 * u * u) * (0.5 + (i % 3) / 3.0)
                if hgt > 0:
                    Color(0.8, 0.97, 1, flash * 0.9)
                    Point(points=[cx + f * R * 1.3 * (0.3 + u), wl + hgt], pointsize=dp(1.8))
        # --- glints on the waves, strongest in the light column under the sphere
        if not hasattr(self, "_glints"):
            rnd = random.Random(52)
            self._glints = [(rnd.random(), rnd.random(), rnd.uniform(0, 6.3), rnd.uniform(1.0, 2.2)) for _ in range(70)]
        for rx, rt, ph, spd in self._glints:
            t = 0.04 + 0.96 * rt
            y = wl - wh * t ** 1.7
            x = x0 + w * rx
            near = math.exp(-((x - cx) / (R * 1.4)) ** 2)
            tw_ = max(0.0, math.sin(p * spd + ph)) ** 6
            a = tw_ * (0.25 + 0.75 * near) * (0.4 + 0.6 * t) * boost
            if a > 0.03:
                Color(0.85, 0.98, 1, min(1.0, a))
                Point(points=[x, y], pointsize=dp(0.8 + 1.6 * t))

    def draw_glass_overlay(self):
        """Scanning rings, orbiting comets and state rings drawn above the shader sphere."""
        cx, cy, R = self.glass_geometry()
        p, lv = self.phase, self.level
        state = getattr(self, "state_now", "idle")
        tw = getattr(self, "think_w", 0.0)
        flash = getattr(self, "flash", 0.0)
        cycles = getattr(self, "pulse_cycles", 0.0)
        accent = hex_color(THEMES[self.theme_index]["accent"])[:3]
        accent2 = hex_color(THEMES[self.theme_index]["accent2"])[:3]
        ofac, _g, _b = self.ready_factor()
        rt = getattr(self, "ready_t", None)
        with self.canvas.after:
            if tw > 0.02:
                for i in range(2):
                    tilt = 0.30 + 0.28 * math.sin(p * 1.1 + i * 2.4)
                    pts = []
                    for n in range(49):
                        t = n / 48.0 * math.pi * 2 + p * (1.3 if i == 0 else -1.0)
                        pts.extend((cx + math.cos(t) * R * 1.04, cy + math.sin(t) * R * 1.04 * tilt))
                    Color(*(accent if i == 0 else accent2), 0.7 * tw)
                    Line(points=pts, width=dp(1.1))
            oa = getattr(self, "orbit_ang", 0.0)
            for ring in range(2):
                tilt = 0.32 + 0.22 * ring + tw * 0.2 * math.sin(p * 1.6 + ring)
                rad = R * (1.22 + 0.2 * ring) * (ofac if rt is not None else 1.0)
                head = oa * (1.0 + 0.4 * ring) * (1 if ring == 0 else -1) + ring * 2.0
                for k in range(14):
                    t = head - k * 0.09
                    px = cx + math.cos(t) * rad
                    py = cy + math.sin(t) * rad * tilt
                    Color(0.6, 0.95, 1, (1 - k / 14.0) * (0.55 + 0.4 * lv) * (1.0 if math.sin(t) < 0 else 0.5))
                    Point(points=[px, py], pointsize=dp(1.0 - 0.04 * k))
            # three thin gyroscope rings that tumble slowly around the sphere, each with a bright node
            for i in range(3):
                ga = oa * 0.3 * (i + 1) * (1 if i % 2 == 0 else -1) + i * 1.1
                gt = 1.0 + 0.5 * i + 0.4 * math.sin(p * 0.5 + i * 1.7)
                semi_a = R * (1.42 + 0.12 * i) * (ofac if rt is not None else 1.0)
                semi_b = semi_a * abs(math.cos(gt)) + dp(1.5)
                cg, sg = math.cos(ga), math.sin(ga)
                pts = []
                for n in range(49):
                    t = n / 48.0 * math.pi * 2
                    ex, ey = math.cos(t) * semi_a, math.sin(t) * semi_b
                    pts.extend((cx + ex * cg - ey * sg, cy + ex * sg + ey * cg))
                Color(0.75, 0.88, 1.0, 0.12 + 0.18 * lv + 0.25 * tw)
                Line(points=pts, width=dp(0.7))
                tn = oa * (1.3 + 0.5 * i) + i * 2.0
                ex, ey = math.cos(tn) * semi_a, math.sin(tn) * semi_b
                Color(1, 1, 1, 0.8)
                Point(points=[cx + ex * cg - ey * sg, cy + ex * sg + ey * cg], pointsize=dp(1.5))
            # sparks fly out of the centre when the answer bursts
            if rt is not None and 2.0 <= rt < 3.8:
                age = rt - 2.0
                fade = max(0.0, 1.0 - age / 1.8)
                for i in range(48):
                    ang = i * 2.39996
                    spd = 0.8 + 0.9 * ((i * 0.618) % 1.0)
                    d = R * (0.2 + spd * 1.4 * (1 - math.exp(-2.5 * age)))
                    ca, sa = math.cos(ang), math.sin(ang)
                    Color(0.85, 0.95, 1.0, fade)
                    Line(points=[cx + ca * d * 0.82, cy + sa * d * 0.82, cx + ca * d, cy + sa * d], width=dp(0.8))
            if state == "speaking":
                for k in range(3):
                    u = (cycles * 0.5 + k / 3.0) % 1.0
                    rr = R * (1.1 + 0.7 * u)
                    Color(*accent, (1 - u) * (0.15 + 0.6 * lv))
                    Line(ellipse=(cx - rr, cy - rr * 0.22, rr * 2, rr * 0.44, 0, 360, 60), width=dp(1.0))
            elif state == "listening":
                for k in range(3):
                    u = (cycles * 0.25 + k / 3.0) % 1.0
                    Color(0.7, 1, 0.9, u * (0.20 + 0.55 * lv))
                    Line(circle=(cx, cy, R * (2.0 - 0.7 * u)), width=dp(1.0))
            if flash > 0:
                u = 1.0 - flash
                rr = R * (1.1 + 0.9 * u)
                Color(1, 1, 1, flash * 0.85)
                Line(ellipse=(cx - rr, cy - rr * 0.22, rr * 2, rr * 0.44, 0, 360, 60), width=dp(1.8))
                Line(circle=(cx, cy, rr), width=dp(1.4))

    def draw_glass(self, cx, cy, R, accent, accent2):
        """Glass orb. Calm when ready, twisting meridians and scanning rings while thinking, dust that
        gathers, bursts and returns when the answer is ready, waves while reading aloud, ripples
        converging while the microphone listens."""
        p = self.phase
        lv = self.level
        state = getattr(self, "state_now", "idle")
        pulse = getattr(self, "pulse", 0.0)
        flash = getattr(self, "flash", 0.0)
        cycles = getattr(self, "pulse_cycles", 0.0)
        rot = getattr(self, "rot", 0.0)
        tw = getattr(self, "think_w", 0.0)
        rt = getattr(self, "ready_t", None)
        fy = cy - R * 1.02
        w = self.width
        floor = linear_texture("g_floor", ((0, (0, 0, 0, 0)), (1, (10, 40, 70, 140))))
        Color(1, 1, 1, 1)
        Rectangle(texture=floor, pos=(self.x, self.y), size=(w, max(fy - self.y, 1)))
        pillar = linear_texture("g_pillar", ((0, (60, 180, 255, 255)), (0.4, (50, 170, 255, 255)),
                                             (1, (40, 160, 255, 0))))
        refl = radial_texture("g_refl", ((0, (70, 190, 255, 130)), (1, (70, 190, 255, 0))))
        for fx, a in ((0.10, 0.5), (0.90, 0.5), (0.03, 0.25), (0.97, 0.25)):
            x = self.x + w * fx
            Color(1, 1, 1, min(1.0, a * (1 + 0.6 * lv + 0.8 * flash)))
            Rectangle(texture=pillar, pos=(x - dp(2.5), fy), size=(dp(5), max(self.top - fy - dp(6), 1)))
            rw = w * 0.32
            Rectangle(texture=refl, pos=(x - rw / 2, fy - rw * 0.125), size=(rw, rw * 0.25))
        Color(1, 1, 1, min(1.0, 0.8 + 0.5 * lv + 0.4 * flash))
        Rectangle(texture=refl, pos=(cx - R * 1.1, fy - R * 0.22), size=(R * 2.2, R * 0.44))
        Color(0.22, 0.78, 1, 0.2)
        for k in range(-6, 7):
            x = cx + k * R * 0.13
            Line(points=[x, fy, x + k * 2, fy - R * 0.5], width=dp(0.6))
        body = radial_texture("g_body", ((0, (10, 24, 34, 255)), (0.8, (3, 9, 15, 255)),
                                         (1, (11, 42, 60, 255))))
        Color(1, 1, 1, 1)
        Rectangle(texture=body, pos=(cx - R, cy - R), size=(2 * R, 2 * R))
        spin = rot * 1.4
        for k in range(14):
            a = k / 14.0 * math.pi + spin + tw * 0.6 * math.sin(p * 1.2 + k * 0.7)
            rx = max(R * abs(math.cos(a)), dp(0.4))
            Color(0.22, 0.78, 1, 0.07 + 0.2 * abs(math.sin(a)) + 0.25 * flash)
            Line(ellipse=(cx - rx, cy - R * 0.995, 2 * rx, 2 * R * 0.995, 0, 360, 40), width=dp(0.6))
        # ---- "answer ready" sequence for the surface dust: gather 2 s, burst, flow back
        gather = 0.0
        burst = False
        if rt is None:
            ofac = 1.0
        elif rt < 2.0:
            u = rt / 2.0
            ofac, gather = 1.0 - 0.97 * u * u, u
        elif rt < 2.3:
            u = (rt - 2.0) / 0.3
            ofac, burst = 0.03 + 1.6 * (1 - (1 - u) ** 3), True
        else:
            u = min(1.0, (rt - 2.3) / 1.6)
            ofac, burst = 1.63 + (1.0 - 1.63) * (u * u * (3 - 2 * u)), True
        front, back, red = [], [], []
        pull = 0.06 * pulse * (0.4 + lv) if state == "listening" else 0.0
        for lon, lat in self.dashes:
            lo = lon + spin + tw * 0.8 * math.sin(lat * 3 + p * 1.5)
            if gather > 0:
                lo += gather * 3.0
            x = math.cos(lat) * math.sin(lo)
            z = math.cos(lat) * math.cos(lo)
            y = math.sin(lat)
            f = 0.97 * ofac * (1 - pull) * ((0.8 + 0.4 * ((lon * 7) % 1.0)) if burst else 1.0)
            (front if z > 0.1 or ofac < 0.6 else back).extend((cx + x * R * f, cy + y * R * f))
        for lon, lat in self.reds:
            lo = lon + spin
            if math.cos(lat) * math.cos(lo) > 0:
                red.extend((cx + math.cos(lat) * math.sin(lo) * R * 0.97 * ofac,
                            cy + math.sin(lat) * R * 0.97 * ofac))
        if back:
            Color(0.37, 0.85, 1, 0.35)
            Point(points=back, pointsize=dp(0.5))
        if front:
            Color(0.45, 0.90, 1, 0.9)
            Point(points=front, pointsize=dp(0.65 if not burst else 0.9))
        if red:
            Color(1, 0.35, 0.29, 0.9)
            Point(points=red, pointsize=dp(0.9))
        inner = radial_texture("g_inner", ((0, (40, 160, 230, 0)), (0.7, (40, 160, 230, 0)),
                                           (1, (40, 170, 240, 70))))
        Color(1, 1, 1, 1)
        Rectangle(texture=inner, pos=(cx - R, cy - R), size=(2 * R, 2 * R))
        pl = min(1.0, 0.7 + 0.3 * math.sin(p * 2) + 0.5 * lv + 0.3 * pulse * (0.0 if state == "idle" else 1.0))

        def equator(span):
            pts = []
            for i in range(41):
                u = i / 40.0 * 2 - 1
                yy = cy + math.sin(u * 9 + p * 7) * lv * R * 0.07 * (1 - u * u)
                pts.extend((cx + u * R * span, yy))
            return pts

        Color(0.22, 0.78, 1, 0.25 * pl)
        Line(points=equator(1.0), width=dp(4))
        Color(0.55, 0.92, 1, 0.95 * pl)
        Line(points=equator(0.97), width=dp(1.4) * (1 + lv))
        Color(0.91, 0.98, 1, 0.8 * pl)
        Line(points=[cx, cy - R * 0.18, cx, cy + R * 0.18], width=dp(1))
        flare = radial_texture("g_flare", ((0, (220, 250, 255, 240)), (1, (56, 200, 255, 0))))
        fs = R * 0.22 * (1 + 0.8 * lv + 2.4 * gather + 1.5 * flash)
        Color(1, 1, 1, min(1.0, pl + gather))
        Rectangle(texture=flare, pos=(cx - fs, cy - fs), size=(fs * 2, fs * 2))
        # thinking: two scanning rings sweep over the sphere (tilt oscillates)
        if tw > 0.02:
            for i in range(2):
                tilt = 0.30 + 0.28 * math.sin(p * 1.1 + i * 2.4)
                pts = []
                for n in range(49):
                    t = n / 48.0 * math.pi * 2 + p * (1.3 if i == 0 else -1.0)
                    pts.extend((cx + math.cos(t) * R * 1.04, cy + math.sin(t) * R * 1.04 * tilt))
                Color(*(accent if i == 0 else accent2), 0.7 * tw)
                Line(points=pts, width=dp(1.1))
        Color(0.35, 0.82, 1, 0.85)
        Line(circle=(cx, cy, R), width=dp(1.3))
        Color(1, 1, 1, 0.92)
        Line(circle=(cx, cy, R * 0.9, 303, 327), width=R * 0.035, cap="round")
        Line(circle=(cx, cy, R * 0.9, 33, 57), width=R * 0.035, cap="round")
        # orbiting comets on two tilted rings; they follow the same gather/burst/return sequence
        osp = {"idle": 0.5, "thinking": 2.2, "speaking": 1.2, "listening": -1.4}.get(state, 0.8)
        oa = getattr(self, "orbit_ang", 0.0)
        for ring in range(2):
            tilt = 0.32 + 0.22 * ring + tw * 0.2 * math.sin(p * 1.6 + ring)
            rad = R * (1.22 + 0.2 * ring) * (ofac if rt is not None else 1.0)
            head = oa * (1.0 + 0.4 * ring) * (1 if ring == 0 else -1) + ring * 2.0
            for k in range(14):
                t = head - k * 0.09
                px = cx + math.cos(t) * rad
                py = cy + math.sin(t) * rad * tilt
                Color(0.6, 0.95, 1, (1 - k / 14.0) * (0.55 + 0.4 * lv) * (1.0 if math.sin(t) < 0 else 0.5))
                Point(points=[px, py], pointsize=dp(1.0 - 0.04 * k))
        # state rings
        if state == "speaking":
            for k in range(3):
                u = (cycles * 0.5 + k / 3.0) % 1.0
                rr = R * (1.1 + 0.7 * u)
                Color(*accent, (1 - u) * (0.15 + 0.6 * lv))
                Line(ellipse=(cx - rr, cy - rr * 0.22, rr * 2, rr * 0.44, 0, 360, 60), width=dp(1.0))
        elif state == "listening":
            for k in range(3):
                u = (cycles * 0.25 + k / 3.0) % 1.0
                Color(0.7, 1, 0.9, u * (0.20 + 0.55 * lv))
                Line(circle=(cx, cy, R * (2.0 - 0.7 * u)), width=dp(1.0))
        if flash > 0:
            u = 1.0 - flash
            rr = R * (1.1 + 0.9 * u)
            Color(1, 1, 1, flash * 0.85)
            Line(ellipse=(cx - rr, cy - rr * 0.22, rr * 2, rr * 0.44, 0, 360, 60), width=dp(1.8))
            Line(circle=(cx, cy, rr), width=dp(1.4))

    def _note_missing_orb(self):
        """PNG orb images are optional; the procedural orb is the normal fallback."""
        return

    def draw_photo(self, tex, size):
        """Draw the realistic orb image with a slow breathing motion that follows the voice level."""
        lv, t = self.level, self.clock_t
        breathe = 1 + 0.025 * math.sin(t * 0.9) + 0.07 * lv
        if self.theme_index == 2:
            w = size * 0.95 * breathe
            h = w * tex.height / tex.width
            sphere_y = self.y + self.height * 0.56 + 0.012 * size * math.sin(t * 0.8)
            Color(1, 1, 1, 0.92 + 0.08 * lv)
            # the sphere centre sits 500/1280 of the way down the image
            Rectangle(texture=tex, pos=(self.center_x - w / 2, sphere_y - 0.609 * h), size=(w, h))
            return
        if self.theme_index == 0:
            layers = aura_layers()
            if layers is not None:
                self.draw_aura_layers(layers, size)
                return
        side = size * 1.3 * breathe
        cx, cy = self.center
        angle = 7 * math.sin(t * 0.35) if self.theme_index == 0 else (t * 8) % 360
        PushMatrix()
        Rotate(angle=angle, origin=(cx, cy))
        Color(1, 1, 1, 0.9 + 0.1 * lv)
        Rectangle(texture=tex, pos=(cx - side / 2, cy - side / 2), size=(side, side))
        PopMatrix()

    def shader_extras(self, view, cx, cy, R):
        """Per-frame uniforms shared by the state-aware shader orbs (think/listen/speak/ready)."""
        state = getattr(self, "state_now", "idle")
        ofac, gather, _burst = self.ready_factor()
        lv = self.level
        self._listen_w = getattr(self, "_listen_w", 0.0)
        self._listen_w += ((1.0 if state == "listening" else 0.0) - self._listen_w) * 0.15
        self._speak_w = getattr(self, "_speak_w", 0.0)
        self._speak_w += ((1.0 if state == "speaking" else 0.0) - self._speak_w) * 0.15
        if state == "listening":
            ofac *= 1.0 - 0.06 * getattr(self, "pulse", 0.0) * (0.4 + lv)
        rt = getattr(self, "ready_t", None)
        age = (rt - 2.0) if (rt is not None and 2.0 <= rt < 3.8) else -1.0
        clip = (-(cx - self.x) / R, (self.right - cx) / R, -(cy - self.y) / R, (self.top - cy) / R)
        if "uniform vec4 u_clip;" in getattr(view, "src", ""):
            view.canvas["u_clip"] = tuple(float(v) for v in clip)
        self._ofac_now = ofac
        view.update(self.clock_t, self.phase, min(1.0, lv + 0.10 * getattr(self, "pulse", 0.0)),
                    u_think=getattr(self, "think_w", 0.0), u_gather=gather, u_ofac=ofac,
                    u_flash=getattr(self, "flash", 0.0), u_listen=self._listen_w,
                    u_speak=self._speak_w, u_cycles=getattr(self, "pulse_cycles", 0.0),
                    u_orbit=getattr(self, "orbit_ang", 0.0), u_age=age)

    def update_aura_shader(self, size):
        """Run the GPU Aura orb. Returns False (once and for all) if the shader is unavailable."""
        if getattr(self, "_shader_failed", False):
            return False
        try:
            view = getattr(self, "_shader_view", None)
            if view is None:
                view = AuraShaderView(frag=AURA_FRAG)
                if not view.ok:
                    self._shader_failed = True
                    return False
                self._shader_view = view
                self.add_widget(view)
            cx, cy = self.center
            R = size * 1.34 * 0.58 / 2.0      # sphere radius in pixels
            view.place(cx, cy, R * 8.0)        # sphere = 0.25 of the half quad; rings need room
            self.shader_extras(view, cx, cy, R)
            return True
        except Exception:
            self._shader_failed = True
            try:
                if getattr(self, "_shader_view", None) is not None:
                    self.remove_widget(self._shader_view)
            except Exception:
                pass
            return False

    def draw_ribbon_overlay(self, cx, cy, size):
        """PNG ribbons spinning over the shader orb (drawn in canvas.after, i.e. above the child)."""
        layers = aura_layers()
        if layers is None:
            return
        lv, p, t = self.level, self.phase, self.clock_t
        # shader sphere diameter = 0.58 of its quad (size*1.34); PNG sphere = 0.60 of its image
        side = size * 1.34 * 0.58 / 0.60
        spec = (("aura_ribbon1", 13.0, 0.0, 1.0, 1.0), ("aura_ribbon2", -19.0, 2.1, 0.96, 1.0),
                ("aura_ribbon3", 27.0, 4.2, 1.04, 1.0))
        with self.canvas.after:
            for name, speed, ph, scale, alpha in spec * 2:  # drawn twice: PNG ribbons glow brighter than the shader veins
                angle = p * speed + 6 * math.sin(t * 0.5 + ph)
                s2 = side * (scale + 0.03 * math.sin(t * 1.3 + ph) + 0.06 * lv * math.sin(t * 5 + ph)) * max(getattr(self, "_ofac_now", 1.0), 0.05)
                Color(1, 1, 1, min(1.0, alpha * (0.75 + 0.2 * math.sin(t * 1.1 + ph) + 0.3 * lv)))
                PushMatrix()
                Rotate(angle=angle, origin=(cx, cy))
                Rectangle(texture=layers[name], pos=(cx - s2 / 2, cy - s2 / 2), size=(s2, s2))
                PopMatrix()

    def draw_aura_layers(self, layers, size):
        """Multi-layer Aura: three ribbons spin at different speeds/directions, the body breathes,
        the glare drifts, and energy rings radiate while JARVIS listens or speaks."""
        lv, p, t = self.level, self.phase, self.clock_t
        app = App.get_running_app()
        state = getattr(app, "orb_state", "idle") if app is not None else "idle"
        cx, cy = self.center
        breathe = 1 + 0.022 * math.sin(t * 0.9) + 0.07 * lv
        side = size * 1.3 * breathe
        R = side * 0.30  # sphere radius inside the image
        # radiating rings (only when active)
        if state in ("listening", "speaking") or lv > 0.05:
            for k in range(3):
                u = ((p * 0.55) + k / 3.0) % 1.0
                Color(0.45, 0.7, 1.0, (1 - u) ** 1.6 * min(0.55, 0.15 + lv))
                rad = R * (1.02 + 0.55 * u)
                Line(circle=(cx, cy, rad), width=dp(1.3))
        Color(1, 1, 1, 0.95 + 0.05 * lv)
        Rectangle(texture=layers["aura_body"], pos=(cx - side / 2, cy - side / 2), size=(side, side))
        spec = (("aura_ribbon1", 13.0, 0.0, 1.0), ("aura_ribbon2", -19.0, 2.1, 0.96),
                ("aura_ribbon3", 27.0, 4.2, 1.04))
        for name, speed, ph, scale in spec:
            angle = p * speed + 6 * math.sin(t * 0.5 + ph)
            s2 = side * (scale + 0.03 * math.sin(t * 1.3 + ph) + 0.06 * lv * math.sin(t * 5 + ph))
            Color(1, 1, 1, min(1.0, 0.72 + 0.2 * math.sin(t * 1.1 + ph) + 0.3 * lv))
            PushMatrix()
            Rotate(angle=angle, origin=(cx, cy))
            Rectangle(texture=layers[name], pos=(cx - s2 / 2, cy - s2 / 2), size=(s2, s2))
            PopMatrix()
        gx, gy = 0.012 * side * math.sin(t * 0.7), 0.012 * side * math.cos(t * 0.9)
        Color(1, 1, 1, 0.75 + 0.25 * math.sin(t * 1.6))
        Rectangle(texture=layers["aura_glare"], pos=(cx - side / 2 + gx, cy - side / 2 + gy), size=(side, side))

    def draw_overlay(self):
        self.canvas.after.clear()
        if self.width <= 0 or self.height <= 0:
            return
        if self.theme_index == 0 and getattr(self, "_shader_view", None) is not None \
                and not getattr(self, "_shader_failed", False):
            cx, cy = self.center
            self.draw_ribbon_overlay(cx, cy, min(self.width, self.height))

    def redraw(self, *_):
        try:
            self._redraw_impl()
            self.draw_overlay()
        except Exception:
            if getattr(self, "_event", None):
                self._event.cancel()
                self._event = None
            try:
                self.canvas.clear()
            except Exception:
                pass
            app = App.get_running_app()
            if app is not None:
                app.report_error(traceback.format_exc())

    def _redraw_impl(self):
        if self.width <= 0 or self.height <= 0:
            self.canvas.clear()
            return
        # The shader orb is a child widget: do not clear the canvas (that would drop it).
        if self.theme_index == 0 and self.update_aura_shader(min(self.width, self.height)):
            return
        if self.theme_index == 2 and self.update_glass_shader():
            return
        self.canvas.clear()
        theme = THEMES[self.theme_index]
        accent = hex_color(theme["accent"])[:3]
        accent2 = hex_color(theme["accent2"])[:3]
        cx, cy = self.center
        size = min(self.width, self.height)
        with self.canvas:
            if self.theme_index == 0:
                layers = aura_layers()
                if layers is not None:
                    self.draw_aura_layers(layers, size)
                    return
            photo = orb_texture(self.theme_index) if self.theme_index == 0 else None
            if photo is not None:
                self.draw_photo(photo, size)
                return
            self._note_missing_orb()
            if self.theme_index == 0:
                self.draw_aura(cx, cy, size * 0.30, accent, accent2)
            elif self.theme_index == 1:
                self.draw_particles(cx, cy, size * 0.33, accent, accent2)
            else:
                self.draw_glass(self.center_x, self.y + self.height * 0.56,
                                size * 0.34, accent, accent2)
