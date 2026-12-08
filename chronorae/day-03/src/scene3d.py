"""Small GPU 3D engine (moderngl): procedural meshes, underwater lighting, fog, light rays, caustics."""
import math

import moderngl
import numpy as np
from PIL import Image

# --------------------------------------------------------------------------- matrices


def perspective(fov, aspect, near, far):
    f = 1.0 / math.tan(math.radians(fov) / 2)
    m = np.zeros((4, 4))
    m[0, 0], m[1, 1] = f / aspect, f
    m[2, 2], m[2, 3] = (far + near) / (near - far), 2 * far * near / (near - far)
    m[3, 2] = -1
    return m


def look_at(eye, target, up=(0, 1, 0)):
    eye, target, up = (np.asarray(v, float) for v in (eye, target, up))
    f = target - eye
    f /= np.linalg.norm(f)
    s = np.cross(f, up)
    s /= np.linalg.norm(s)
    u = np.cross(s, f)
    m = np.eye(4)
    m[0, :3], m[1, :3], m[2, :3] = s, u, -f
    m[:3, 3] = -m[:3, :3] @ eye
    return m


def translate(x, y, z):
    m = np.eye(4)
    m[:3, 3] = (x, y, z)
    return m


def scale(s):
    m = np.eye(4)
    m[0, 0] = m[1, 1] = m[2, 2] = s
    return m


def rot_y(deg):
    a = math.radians(deg)
    c, s = math.cos(a), math.sin(a)
    m = np.eye(4)
    m[0, 0], m[0, 2], m[2, 0], m[2, 2] = c, s, -s, c
    return m


def rot_x(deg):
    a = math.radians(deg)
    c, s = math.cos(a), math.sin(a)
    m = np.eye(4)
    m[1, 1], m[1, 2], m[2, 1], m[2, 2] = c, -s, s, c
    return m


def rot_z(deg):
    a = math.radians(deg)
    c, s = math.cos(a), math.sin(a)
    m = np.eye(4)
    m[0, 0], m[0, 1], m[1, 0], m[1, 1] = c, -s, s, c
    return m


def place(x, y, z, yaw=0, pitch=0, roll=0, size=1.0):
    return translate(x, y, z) @ rot_y(yaw) @ rot_z(pitch) @ rot_x(roll) @ scale(size)


# --------------------------------------------------------------------------- meshes

class Mesh:
    def __init__(self, pos, nrm, tag, idx):
        self.pos, self.nrm, self.tag, self.idx = pos, nrm, tag, idx

    @staticmethod
    def merge(parts):
        pos, nrm, tag, idx, base = [], [], [], [], 0
        for m in parts:
            pos.append(m.pos), nrm.append(m.nrm), tag.append(m.tag), idx.append(m.idx + base)
            base += len(m.pos)
        return Mesh(np.concatenate(pos), np.concatenate(nrm), np.concatenate(tag), np.concatenate(idx))

    def transformed(self, matrix):
        pos = self.pos @ matrix[:3, :3].T + matrix[:3, 3]
        nrm = self.nrm @ np.linalg.inv(matrix[:3, :3])
        nrm /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-9)
        return Mesh(pos, nrm, self.tag, self.idx)

    def buffer(self):
        data = np.concatenate([self.pos, self.nrm, self.tag[:, None]], axis=1).astype("f4")
        return data.tobytes(), self.idx.astype("i4").tobytes()


def grid_mesh(P, tag=0.0, wrap=False):
    """Triangulate a (U, V, 3) grid of points with smooth normals."""
    P = np.asarray(P, float)
    U, V = P.shape[:2]
    pos = P.reshape(-1, 3)
    vr = V if wrap else V - 1
    ii, jj = np.meshgrid(np.arange(U - 1), np.arange(vr), indexing="ij")
    a, b = ii * V + jj, ii * V + (jj + 1) % V
    c, d = (ii + 1) * V + jj, (ii + 1) * V + (jj + 1) % V
    tris = np.concatenate([np.stack([a, c, b], -1).reshape(-1, 3), np.stack([b, c, d], -1).reshape(-1, 3)])
    fn = np.cross(pos[tris[:, 1]] - pos[tris[:, 0]], pos[tris[:, 2]] - pos[tris[:, 0]])
    nrm = np.zeros_like(pos)
    for k in range(3):
        np.add.at(nrm, tris[:, k], fn)
    nrm /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-12)
    tags = np.broadcast_to(np.asarray(tag, float), (U, V)).reshape(-1).copy()
    return Mesh(pos, nrm, tags, tris)


def smooth1d(a, k=9):
    kernel = np.hanning(k + 2)[1:-1]
    kernel /= kernel.sum()
    pad = np.pad(a, k, mode="edge")
    return np.convolve(pad, kernel, mode="same")[k:-k]


def lathe(profile, seg=40, tag=0.0):
    """Revolve [(radius, height), ...] about the y axis."""
    prof = np.asarray(profile, float)
    th = np.linspace(0, 2 * np.pi, seg, endpoint=False)
    P = np.stack([prof[:, 0, None] * np.cos(th)[None], np.repeat(prof[:, 1, None], seg, 1),
                  prof[:, 0, None] * np.sin(th)[None]], axis=-1)
    return grid_mesh(P, tag, wrap=True)


def capsule(p0, p1, r0, r1=None, tag=0.0):
    """Tapered capsule between two points."""
    r1 = r0 if r1 is None else r1
    p0, p1 = np.asarray(p0, float), np.asarray(p1, float)
    axis = p1 - p0
    length = np.linalg.norm(axis)
    d = axis / length
    prof = []
    for a in np.linspace(-math.pi / 2, 0, 7):
        prof.append((r0 * math.cos(a), -r0 * math.sin(a) * -1 * 0 + (r0 * math.sin(a))))
    for a in np.linspace(0, math.pi / 2, 7):
        prof.append((r1 * math.cos(a), length + r1 * math.sin(a)))
    mesh = lathe(prof, 20, tag)
    helper = np.array([1.0, 0, 0]) if abs(d[0]) < 0.9 else np.array([0, 0, 1.0])
    s = np.cross(d, helper)
    s /= np.linalg.norm(s)
    t = np.cross(d, s)
    R = np.stack([s, d, t], axis=1)
    m = np.eye(4)
    m[:3, :3], m[:3, 3] = R, p0
    return mesh.transformed(m)


def sphere(center, r, tag=0.0, sx=1.0, sy=1.0, sz=1.0):
    th = np.linspace(0, np.pi, 14)
    ph = np.linspace(0, 2 * np.pi, 20, endpoint=False)
    P = np.stack([sx * r * np.sin(th)[:, None] * np.cos(ph)[None], sy * r * np.cos(th)[:, None] * np.ones_like(ph)[None],
                  sz * r * np.sin(th)[:, None] * np.sin(ph)[None]], axis=-1) + np.asarray(center, float)
    return grid_mesh(P, tag, wrap=True)


def rounded_box(size, power=0.22, seg=40):
    """Superellipsoid with nearly flat faces: a rounded box (size is full width, height, depth)."""
    u = np.linspace(-np.pi / 2, np.pi / 2, seg)
    v = np.linspace(-np.pi, np.pi, seg * 2, endpoint=False)

    def sp(x, e):
        return np.sign(x) * np.abs(x) ** e

    cu, su = sp(np.cos(u), power), sp(np.sin(u), power)
    P = np.stack([size[0] / 2 * cu[:, None] * sp(np.cos(v), power)[None],
                  size[1] / 2 * su[:, None] * np.ones_like(v)[None],
                  size[2] / 2 * cu[:, None] * sp(np.sin(v), power)[None]], axis=-1)
    return grid_mesh(P, 0.0, wrap=True)


def fin_surface(LE, TE, thick, tag=1.0, nc=9):
    """Thin double-sided fin between a leading and trailing edge polyline."""
    LE, TE = np.asarray(LE, float), np.asarray(TE, float)
    c = np.linspace(0, 1, nc)
    base = LE[:, None, :] + (TE - LE)[:, None, :] * c[None, :, None]
    n = np.cross(np.gradient(LE, axis=0), TE - LE)
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
    prof = (c ** 0.45) * ((1 - c) ** 0.9) * 2.0
    th = np.asarray(thick, float)[:, None] * prof[None]
    top = base + n[:, None, :] * th[..., None]
    bot = base - n[:, None, :] * th[..., None]
    P = np.concatenate([top, bot[:, ::-1][:, 1:-1]], axis=1)
    return grid_mesh(P, tag, wrap=True)


def shark_mesh(girth=1.0, tail=1.0):
    """Lamnid shark of unit length: nose at +0.5, tail at -0.5, y up, z sideways."""
    keys_x = [0, .005, .02, .05, .10, .20, .33, .50, .65, .75, .80, .84]
    keys_h = [0, .008, .022, .040, .070, .103, .118, .098, .058, .030, .018, .014]
    keys_w = [0, .007, .019, .036, .062, .088, .100, .080, .044, .021, .013, .010]
    xs = np.concatenate([np.linspace(0, 0.12, 40), np.linspace(0.12, 0.84, 90)[1:]])
    dense = np.linspace(0, 0.84, 600)
    h = smooth1d(np.interp(dense, keys_x, keys_h), 25)
    w = smooth1d(np.interp(dense, keys_x, keys_w), 25)
    h, w = np.interp(xs, dense, h) * girth, np.interp(xs, dense, w) * girth
    h[0] = w[0] = 0
    xs = np.append(xs, 0.855)
    h, w = np.append(h, 0), np.append(w, 0)
    th = np.linspace(0, 2 * np.pi, 44, endpoint=False)
    n = 2.5
    sy, sz = np.sin(th), np.cos(th)
    ring_y = np.sign(sy) * np.abs(sy) ** (2 / n)
    ring_z = np.sign(sz) * np.abs(sz) ** (2 / n)
    P = np.stack([np.repeat(xs[:, None], len(th), 1), h[:, None] * ring_y[None] - 0.004, w[:, None] * ring_z[None]], -1)
    parts = [grid_mesh(P, 0.0, wrap=True)]

    s = np.linspace(0, 1, 14)

    def line(f):
        return np.stack([f(s)[0], f(s)[1], f(s)[2]], axis=1)

    z0 = np.zeros_like(s)
    # dorsal fins
    parts.append(fin_surface(line(lambda t: (0.30 + 0.095 * t ** 0.9, 0.095 + 0.12 * t, z0)),
                             line(lambda t: (0.46 - 0.055 * t, 0.085 + 0.13 * t, z0)), 0.009 * (1 - 0.6 * s)))
    parts.append(fin_surface(line(lambda t: (0.60 + 0.015 * t, 0.062 + 0.024 * t, z0)),
                             line(lambda t: (0.64 - 0.015 * t, 0.058 + 0.026 * t, z0)), 0.004 * (1 - s * 0.5)))
    # caudal fin: upper and lower lobes
    for sign, size in ((1, 1.0), (-1, 0.78 * tail)):
        le = line(lambda t: (0.79 + 0.19 * t, sign * size * (0.008 + 0.16 * t ** 1.15), z0))
        te = line(lambda t: (0.84 + 0.145 * t + 0.045 * np.sin(np.pi * t) * (1 - t),
                             sign * size * (0.008 + 0.16 * t ** 1.15 - 0.02 * (1 - t)), z0))
        parts.append(fin_surface(le, te, 0.006 * (1 - 0.7 * s)))
    # anal fin
    parts.append(fin_surface(line(lambda t: (0.65 + 0.02 * t, -0.045 - 0.03 * t, z0)),
                             line(lambda t: (0.69 - 0.015 * t, -0.040 - 0.032 * t, z0)), 0.004 * (1 - s * 0.5)))
    # pectoral and pelvic fins, both sides
    for side in (1, -1):
        zz = side
        parts.append(fin_surface(line(lambda t: (0.235 + 0.115 * t, -0.075 - 0.085 * t, zz * (0.07 + 0.25 * t))),
                                 line(lambda t: (0.335 + 0.055 * t, -0.080 - 0.095 * t, zz * (0.075 + 0.245 * t))),
                                 0.008 * (1 - 0.6 * s)))
        parts.append(fin_surface(line(lambda t: (0.54 + 0.03 * t, -0.08 - 0.03 * t, zz * (0.04 + 0.05 * t))),
                                 line(lambda t: (0.60 - 0.005 * t, -0.085 - 0.03 * t, zz * (0.04 + 0.045 * t))),
                                 0.004 * (1 - s * 0.5)))
        parts.append(sphere((0.075, 0.020, zz * 0.056), 0.0105, tag=2.0))
    mesh = Mesh.merge(parts)
    mesh.pos = mesh.pos.copy()
    mesh.pos[:, 0] = 0.5 - mesh.pos[:, 0]  # nose to +x, centred
    mesh.nrm = mesh.nrm.copy()
    mesh.nrm[:, 0] *= -1
    return mesh


def tooth_mesh(height=0.18, width=0.125, thick=0.026):
    """Serrated triangular tooth, apex at +y, root below y=0."""
    u = np.concatenate([np.linspace(-0.32, 0, 12, endpoint=False), np.linspace(0, 1, 70)])
    v = np.linspace(-1, 1, 25)
    hw = np.where(u >= 0, (1 - np.clip(u, 0, 1)) ** 0.82, 1 - 0.28 * (u / -0.32) ** 2) * width / 2
    serr = 1 + 0.035 * np.sin(u * 150)[:, None] * (np.abs(v)[None] > 0.8) * (u >= 0.02)[:, None]
    x = v[None] * hw[:, None] * serr
    y = np.repeat((u * height)[:, None], len(v), 1)
    taper = np.where(u >= 0, (1 - np.clip(u, 0, 1)) ** 0.55, 0.6 + 0.4 * (1 + u / 0.32))
    lens = (1 - v ** 2)[None] ** 0.8 * taper[:, None] * thick
    bend = 0.10 * height * np.clip(u, 0, 1) ** 2
    front = np.stack([x, y, lens * 0.62 + bend[:, None]], -1)
    back = np.stack([x, y, -lens * 0.32 + bend[:, None]], -1)
    P = np.concatenate([front, back[:, ::-1][:, 1:-1]], axis=1)
    tag = np.where(u < 0, 1.0, 0.0)[:, None] * np.ones(P.shape[1])[None]
    return grid_mesh(P, tag, wrap=True)


def vertebra_mesh(radius=0.09, length=0.07, dish=0.025):
    prof = [(0, length / 2 - dish), (0.25 * radius, length / 2 - dish * 0.8), (0.55 * radius, length / 2 - dish * 0.4),
            (0.82 * radius, length / 2 - dish * 0.1), (0.95 * radius, length / 2 - 0.004), (radius, length / 2 - 0.016),
            (radius * 1.01, length * 0.18), (radius * 0.97, 0), (radius * 1.01, -length * 0.18),
            (radius, -length / 2 + 0.016), (0.95 * radius, -length / 2 + 0.004), (0.82 * radius, -length / 2 + dish * 0.1),
            (0.55 * radius, -length / 2 + dish * 0.4), (0.25 * radius, -length / 2 + dish * 0.8),
            (0, -length / 2 + dish)]
    return lathe(prof, 48)


def terrain_mesh(size=260.0, n=170, seed=3):
    rng = np.random.default_rng(seed)
    xs = np.linspace(-size / 2, size / 2, n)
    X, Z = np.meshgrid(xs, xs, indexing="ij")
    Y = np.zeros_like(X)
    for _ in range(9):
        k = rng.uniform(0.05, 0.25)
        a = rng.uniform(0, 6.28)
        Y += rng.uniform(0.05, 0.35) * np.sin((X * math.cos(a) + Z * math.sin(a)) * k + rng.uniform(0, 6.28))
    return grid_mesh(np.stack([X, Y, Z], -1), 0.0)


def bus_mesh():
    body = rounded_box((11.0, 3.0, 2.45), 0.16).transformed(translate(0, 1.55, 0))
    parts = [body]
    for x in (-3.6, 3.2):
        for z in (-1.15, 1.15):
            wheel = lathe([(0, -0.17), (0.5, -0.17), (0.54, -0.1), (0.54, 0.1), (0.5, 0.17), (0, 0.17)], 28, 1.0)
            parts.append(wheel.transformed(translate(x, 0.55, z) @ rot_x(90)))
    return Mesh.merge(parts)


def diver_mesh():
    """About 1.8 m tall person swimming along +x."""
    tags = {"suit": 0.0, "fin": 1.0, "skin": 2.0, "tank": 3.0}
    return Mesh.merge([
        capsule((-0.1, 0, 0), (0.55, 0.02, 0), 0.19, 0.17, tags["suit"]),
        sphere((0.78, 0.03, 0), 0.12, tags["skin"]),
        capsule((0.72, -0.02, 0.17), (1.28, -0.05, 0.14), 0.05, 0.045, tags["suit"]),
        capsule((0.72, -0.02, -0.17), (1.28, -0.05, -0.14), 0.05, 0.045, tags["suit"]),
        capsule((-0.1, 0, 0.09), (-0.8, -0.1, 0.1), 0.085, 0.06, tags["suit"]),
        capsule((-0.1, 0, -0.09), (-0.78, -0.18, -0.1), 0.085, 0.06, tags["suit"]),
        sphere((-1.0, -0.15, 0.1), 0.2, tags["fin"], sx=1.5, sy=0.18, sz=0.7),
        sphere((-0.98, -0.23, -0.1), 0.2, tags["fin"], sx=1.5, sy=0.18, sz=0.7),
        capsule((0.0, 0.2, 0.0), (0.5, 0.2, 0.0), 0.08, 0.08, tags["tank"]),
    ])


# --------------------------------------------------------------------------- shaders

VERT = """
#version 330
uniform mat4 uVP; uniform mat4 uModel;
uniform int uSwim; uniform float uSwimAmp; uniform float uSwimPhase;
in vec3 in_pos; in vec3 in_nrm; in float in_tag;
out vec3 vWorld; out vec3 vN; out vec3 vObj; out vec3 vObjN; out float vTag;
void main(){
  vec3 p = in_pos;
  if(uSwim == 1){
    float q = clamp(0.5 - p.x, 0.0, 1.0);
    p.z += uSwimAmp * (0.10*q + 1.7*q*q) * sin(6.0*q - uSwimPhase);
  }
  vec4 w = uModel * vec4(p, 1.0);
  vWorld = w.xyz; vN = normalize(mat3(uModel) * in_nrm);
  vObj = in_pos; vObjN = in_nrm; vTag = in_tag;
  gl_Position = uVP * w;
}
"""

FRAG = """
#version 330
uniform vec3 uCam; uniform float uTime; uniform int uMode; uniform vec3 uBase; uniform float uAlpha;
uniform float uFogD; uniform vec3 uFogC; uniform vec3 uLight; uniform float uSun; uniform float uGlow;
in vec3 vWorld; in vec3 vN; in vec3 vObj; in vec3 vObjN; in float vTag;
out vec4 fragColor;

float hash(vec3 p){ p = fract(p*0.3183099 + vec3(0.1,0.2,0.3)); p *= 17.0; return fract(p.x*p.y*p.z*(p.x+p.y+p.z)); }
float vnoise(vec3 x){
  vec3 i = floor(x); vec3 f = fract(x); f = f*f*(3.0-2.0*f);
  return mix(mix(mix(hash(i+vec3(0,0,0)),hash(i+vec3(1,0,0)),f.x), mix(hash(i+vec3(0,1,0)),hash(i+vec3(1,1,0)),f.x),f.y),
             mix(mix(hash(i+vec3(0,0,1)),hash(i+vec3(1,0,1)),f.x), mix(hash(i+vec3(0,1,1)),hash(i+vec3(1,1,1)),f.x),f.y), f.z);
}
float fbm(vec3 p){ float a=0.5, s=0.0; for(int i=0;i<4;i++){ s+=a*vnoise(p); p*=2.03; a*=0.5; } return s; }
float caustic(vec2 uv, float t){
  vec2 p = mod(uv*6.28318, 6.28318) - 250.0;
  vec2 i = p; float c = 1.0; float inten = 0.005;
  for(int n=0;n<4;n++){
    float tt = t*(1.0-(3.5/float(n+1)));
    i = p + vec2(cos(tt-i.x)+sin(tt+i.y), sin(tt-i.y)+cos(tt+i.x));
    c += 1.0/length(vec2(p.x/(sin(i.x+tt)/inten), p.y/(cos(i.y+tt)/inten)));
  }
  c /= 4.0; c = 1.17 - pow(c, 1.4);
  return pow(abs(c), 8.0);
}
vec3 lin(vec3 c){ return pow(c, vec3(2.2)); }

void main(){
  vec3 V = normalize(uCam - vWorld);
  vec3 N = normalize(vN);
  if(dot(N, V) < 0.0) N = -N;
  float NdV = max(dot(N, V), 0.0);
  vec3 L = normalize(uLight);
  float depthFade = exp(-0.035*max(0.0, 6.0 - vWorld.y));
  vec3 base = lin(uBase);
  float spec = 0.35; float gloss = 40.0; float wet = 0.0;
  vec3 on = normalize(vObjN);

  if(uMode == 0){            // shark
    float skin = fbm(vObj*vec3(60.0,90.0,90.0));
    float lat = -0.012 + 0.006*sin(vObj.x*16.0);
    float back = smoothstep(lat-0.006, lat+0.022, vObj.y);
    vec3 dorsal = lin(vec3(0.27,0.32,0.36)) * (0.85 + 0.3*skin);
    vec3 belly  = lin(vec3(0.86,0.87,0.83)) * (0.92 + 0.12*skin);
    base = mix(belly, dorsal, back);
    if(vTag > 0.5 && vTag < 1.5) base = mix(lin(vec3(0.26,0.30,0.33)), lin(vec3(0.17,0.20,0.23)), smoothstep(0.0,1.0,skin)) * (0.9+0.2*skin);
    float xs = 0.5 - vObj.x;
    float sideFace = smoothstep(0.35, 0.85, abs(on.z)) * step(vTag, 0.5);
    float gl = 0.0;
    for(int g=0; g<5; g++){
      float gx = 0.205 + float(g)*0.0215 + 0.006*vObj.y;
      gl += (1.0 - smoothstep(0.0012, 0.0032, abs(xs - gx))) * (1.0 - smoothstep(0.055, 0.075, abs(vObj.y + 0.005 + 0.01*float(g))));
    }
    base *= 1.0 - 0.75*gl*sideFace;
    float mouthX = smoothstep(0.02, 0.05, xs) * (1.0 - smoothstep(0.155, 0.175, xs));
    float mouthY = -0.030 - 0.062*smoothstep(0.03, 0.165, xs);
    float ml = (1.0 - smoothstep(0.0012, 0.0034, abs(vObj.y - mouthY))) * mouthX * sideFace;
    base *= 1.0 - 0.85*ml;
    if(vTag > 1.5){ base = lin(vec3(0.015,0.02,0.025)); spec = 1.0; gloss = 160.0; }
    spec = 0.45; gloss = 55.0; wet = 1.0;
  } else if(uMode == 1){     // sand
    float rip = fbm(vec3(vWorld.x*0.6, 0.0, vWorld.z*0.6));
    base = lin(vec3(0.62,0.55,0.42)) * (0.75 + 0.5*rip);
    spec = 0.05; gloss = 8.0;
  } else if(uMode == 2){     // tooth / bone
    float streak = fbm(vObj*vec3(40.0,18.0,40.0));
    if(vTag < 0.5){
      base = mix(lin(vec3(0.20,0.17,0.15)), lin(vec3(0.56,0.50,0.42)), smoothstep(0.1,0.9,streak));
      base = mix(base, lin(vec3(0.78,0.72,0.62)), smoothstep(0.82, 1.0, abs(vObj.x)/(0.06)) * 0.9);
    } else {
      base = mix(lin(vec3(0.30,0.20,0.12)), lin(vec3(0.52,0.40,0.28)), streak);
    }
    spec = 0.55; gloss = 70.0; wet = 0.7;
  } else if(uMode == 6){     // vertebra / bone
    float streak = fbm(vObj*vec3(30.0,60.0,30.0));
    base = mix(lin(vec3(0.56,0.46,0.34)), lin(vec3(0.86,0.78,0.64)), smoothstep(0.2,0.9,streak));
    spec = 0.25; gloss = 30.0;
  } else if(uMode == 3){     // bus
    base = lin(vec3(0.95,0.68,0.05));
    float side = smoothstep(0.5, 0.8, abs(on.z));
    float band = step(0.35, vObj.y) * step(vObj.y, 2.1);
    float win = step(fract((vObj.x + 5.5)/1.38), 0.72) * band * side * step(abs(vObj.x), 4.9);
    base = mix(base, lin(vec3(0.05,0.08,0.12)), win);
    base = mix(base, lin(vec3(0.03,0.03,0.03)), (1.0 - smoothstep(0.0, 0.05, abs(vObj.y - 1.05))) * side);
    base = mix(base, lin(vec3(0.03,0.03,0.03)), step(vObj.y, 0.4) * step(0.01, 1.0));
    if(vTag > 0.5) base = lin(vec3(0.03,0.03,0.035));
    spec = 0.5; gloss = 60.0;
  } else if(uMode == 4){     // diver
    if(vTag < 0.5) base = lin(vec3(0.07,0.09,0.15));
    else if(vTag < 1.5) base = lin(vec3(0.95,0.75,0.08));
    else if(vTag < 2.5) base = lin(vec3(0.85,0.62,0.50));
    else base = lin(vec3(0.62,0.66,0.70));
    spec = 0.4; gloss = 40.0;
  }

  float diff = max(dot(N, L), 0.0);
  float sun = uSun * depthFade;
  float caus = 0.0;
  if(uMode == 1 || uMode == 0 || uMode == 2 || uMode == 6 || uMode == 3 || uMode == 4){
    caus = caustic(vWorld.xz*0.07 + vWorld.y*0.01, uTime*0.55 + 23.0) * smoothstep(-0.2, 0.9, N.y);
  }
  vec3 amb = mix(lin(vec3(0.02,0.07,0.10)), lin(vec3(0.10,0.30,0.38)), N.y*0.5 + 0.5) * (0.5 + 0.9*depthFade);
  vec3 col = base * (amb + vec3(1.0,0.97,0.86)*sun*(diff*1.15 + caus*1.3*(uMode==1?1.4:0.7)));
  vec3 H = normalize(L + V);
  float sp = pow(max(dot(N, H), 0.0), gloss) * spec * sun * (0.4 + 0.6*diff);
  col += vec3(1.0,0.95,0.85) * sp;
  col += lin(vec3(0.20,0.62,0.74)) * pow(1.0 - NdV, 3.0) * (0.55 + 0.35*wet) * (0.5+0.5*depthFade);
  col += base * uGlow;

  if(uMode == 5){            // ghost hologram
    float scan = 0.55 + 0.45*step(0.5, fract(vObj.x*70.0 - uTime*0.6));
    float edge = pow(1.0 - NdV, 2.0);
    vec3 gc = lin(vec3(0.25,0.85,1.0));
    fragColor = vec4(gc * (0.35 + 1.6*edge) * scan * uAlpha, 1.0);
    return;
  }
  float dist = length(uCam - vWorld);
  float f = 1.0 - exp(-pow(dist*uFogD, 1.35));
  vec3 fogc = uFogC * (0.55 + 0.45*smoothstep(-45.0, 4.0, vWorld.y));
  col = mix(col, fogc, clamp(f, 0.0, 1.0));
  col = (col*(2.51*col + 0.03)) / (col*(2.43*col + 0.59) + 0.14);
  col = pow(clamp(col, 0.0, 1.0), vec3(1.0/2.2));
  fragColor = vec4(col, uAlpha);
}
"""

BG_VERT = """
#version 330
in vec2 in_pos; uniform mat4 uInvVP; uniform vec3 uCam; out vec3 vRay;
void main(){ vec4 w = uInvVP * vec4(in_pos, 1.0, 1.0); vRay = w.xyz/w.w - uCam; gl_Position = vec4(in_pos, 0.9999, 1.0); }
"""

BG_FRAG = """
#version 330
in vec3 vRay; uniform float uTime; uniform vec3 uFogC; uniform float uRays;
out vec4 fragColor;
void main(){
  vec3 d = normalize(vRay);
  float u = d.y;
  vec3 deep = uFogC * 0.25;
  vec3 mid = uFogC * 0.8;
  vec3 top = uFogC * vec3(1.9, 2.2, 2.0) + vec3(0.02, 0.10, 0.12);
  vec3 col = mix(deep, mid, smoothstep(-0.7, 0.05, u));
  col = mix(col, top, smoothstep(0.0, 0.85, u));
  float a = d.x / (abs(d.y) + 0.55);
  float r = sin(a*9.0 + uTime*0.18) * 0.5 + 0.5;
  r *= sin(a*23.0 - uTime*0.11 + 1.7) * 0.5 + 0.5;
  r = pow(r, 1.6) * smoothstep(-0.1, 0.7, u) * uRays;
  col += vec3(0.30, 0.62, 0.66) * r * 0.55;
  col = col / (1.0 + col);
  col = pow(col * 1.55, vec3(1.0/2.0));
  fragColor = vec4(col, 1.0);
}
"""

PT_VERT = """
#version 330
uniform mat4 uVP; uniform vec3 uCam; uniform float uTime; uniform float uBox;
in vec3 in_pos; out float vA; out float vD;
void main(){
  vec3 q = fract(in_pos + vec3(0.003, -0.011, 0.002) * uTime + 0.01*vec3(sin(uTime*0.4+in_pos.y*30.0), 0.0, cos(uTime*0.3+in_pos.x*30.0)));
  vec3 w = uCam + (q - 0.5) * uBox;
  vec4 c = uVP * vec4(w, 1.0);
  float d = length(w - uCam);
  gl_Position = c; gl_PointSize = clamp(70.0/(d*0.5+1.0), 1.5, 5.0);
  vA = smoothstep(uBox*0.5, uBox*0.15, d); vD = d;
}
"""

PT_FRAG = """
#version 330
in float vA; in float vD; out vec4 fragColor;
void main(){
  vec2 p = gl_PointCoord*2.0 - 1.0; float r = dot(p,p); if(r > 1.0) discard;
  float a = (1.0 - r) * vA * 0.55;
  fragColor = vec4(vec3(0.72, 0.92, 1.0) * a, a);
}
"""


class Renderer:
    def __init__(self, size=(1080, 1920), samples=4):
        self.size = size
        self.ctx = moderngl.create_standalone_context()
        ctx = self.ctx
        self.prog = ctx.program(vertex_shader=VERT, fragment_shader=FRAG)
        self.bg = ctx.program(vertex_shader=BG_VERT, fragment_shader=BG_FRAG)
        self.pt = ctx.program(vertex_shader=PT_VERT, fragment_shader=PT_FRAG)
        self.quad = ctx.vertex_array(self.bg, [(ctx.buffer(np.array([-1, -1, 1, -1, -1, 1, 1, 1], "f4").tobytes()), "2f", "in_pos")])
        pts = np.random.default_rng(5).random((2600, 3)).astype("f4")
        self.pts = ctx.vertex_array(self.pt, [(ctx.buffer(pts.tobytes()), "3f", "in_pos")])
        self.meshes = {}
        try:
            self.cb = ctx.renderbuffer(size, samples=samples)
            self.db = ctx.depth_renderbuffer(size, samples=samples)
            self.fbo = ctx.framebuffer([self.cb], self.db)
        except Exception:
            self.cb = ctx.renderbuffer(size)
            self.db = ctx.depth_renderbuffer(size)
            self.fbo = ctx.framebuffer([self.cb], self.db)
        self.rcb = ctx.renderbuffer(size)
        self.rfbo = ctx.framebuffer([self.rcb])

    def add_mesh(self, name, mesh):
        vbo, ibo = mesh.buffer()
        ctx = self.ctx
        self.meshes[name] = ctx.vertex_array(
            self.prog, [(ctx.buffer(vbo), "3f 3f 1f", "in_pos", "in_nrm", "in_tag")], ctx.buffer(ibo))

    def camera(self, eye, target, fov):
        aspect = self.size[0] / self.size[1]
        view = look_at(eye, target)
        proj = perspective(fov, aspect, 0.05, 400)
        return proj @ view

    def project(self, vp, point):
        p = vp @ np.array([*point, 1.0])
        return ((p[0] / p[3] * 0.5 + 0.5) * self.size[0], (1 - (p[1] / p[3] * 0.5 + 0.5)) * self.size[1])

    def render(self, eye, target, fov, objects, time, fog=0.012, fog_color=(0.03, 0.17, 0.24), rays=1.0,
               light=(0.25, 0.92, 0.3), sun=1.0, particles=True, particle_box=60.0):
        ctx, W, H = self.ctx, *self.size
        vp = self.camera(eye, target, fov)
        self.fbo.use()
        ctx.viewport = (0, 0, W, H)
        ctx.disable(moderngl.BLEND)
        ctx.enable(moderngl.DEPTH_TEST)
        ctx.clear(0.0, 0.0, 0.0, 1.0, depth=1.0)
        ctx.disable(moderngl.DEPTH_TEST)
        self.bg["uInvVP"].write(np.linalg.inv(vp).T.astype("f4").tobytes())
        self.bg["uCam"].value = tuple(map(float, eye))
        self.bg["uTime"].value = time
        self.bg["uFogC"].value = fog_color
        self.bg["uRays"].value = rays
        self.quad.render(moderngl.TRIANGLE_STRIP)
        ctx.enable(moderngl.DEPTH_TEST)
        prog = self.prog
        prog["uVP"].write(vp.T.astype("f4").tobytes())
        prog["uCam"].value = tuple(map(float, eye))
        prog["uTime"].value = time
        prog["uFogD"].value = fog
        prog["uFogC"].value = fog_color
        prog["uLight"].value = light
        ghosts = []
        for o in sorted(objects, key=lambda o: o.get("mode", 0) == 5):
            if o.get("mode", 0) == 5:
                ghosts.append(o)
                continue
            self._draw(o, time, additive=False)
        if particles:
            ctx.enable(moderngl.BLEND | moderngl.PROGRAM_POINT_SIZE)
            ctx.blend_func = moderngl.ONE, moderngl.ONE
            self.pt["uVP"].write(vp.T.astype("f4").tobytes())
            self.pt["uCam"].value = tuple(map(float, eye))
            self.pt["uTime"].value = time
            self.pt["uBox"].value = particle_box
            self.pts.render(moderngl.POINTS)
            ctx.disable(moderngl.BLEND)
        for o in ghosts:
            self._draw(o, time, additive=True)
        ctx.copy_framebuffer(self.rfbo, self.fbo)
        raw = self.rfbo.read(components=3)
        arr = np.frombuffer(raw, np.uint8).reshape(H, W, 3)[::-1]
        return Image.fromarray(np.ascontiguousarray(arr))

    def _draw(self, o, time, additive):
        ctx, prog = self.ctx, self.prog
        prog["uModel"].write(np.asarray(o["M"]).T.astype("f4").tobytes())
        prog["uMode"].value = o.get("mode", 0)
        prog["uBase"].value = tuple(o.get("base", (0.5, 0.5, 0.5)))
        prog["uAlpha"].value = o.get("alpha", 1.0)
        prog["uSwim"].value = 1 if o.get("swim") is not None else 0
        prog["uSwimAmp"].value = o.get("swim") or 0.0
        prog["uSwimPhase"].value = o.get("phase", 0.0)
        prog["uSun"].value = o.get("sun", 1.0)
        prog["uGlow"].value = o.get("glow", 0.0)
        if additive:
            ctx.enable(moderngl.BLEND)
            ctx.blend_func = moderngl.ONE, moderngl.ONE
            ctx.depth_mask = False
        self.meshes[o["mesh"]].render()
        if additive:
            ctx.depth_mask = True
            ctx.disable(moderngl.BLEND)
