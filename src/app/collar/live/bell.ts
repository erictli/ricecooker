// The coach: a matte kettlebell with two eyes (Collar's LabKit/CoachAvatar.swift), here in three dimensions so it can
// turn its head. One fragment shader marches rays into the bell, a flat-bottomed ball and a round handle joined on a
// fillet, measured from the app's outline on its 100-point grid. The eyes are painted on the ball and close to blink.

const VERTEX = `attribute vec2 at; void main() { gl_Position = vec4(at, 0.0, 1.0); }`;

/** What the canvas shows, on the app's grid: its width, its height, and how far below the ball's middle it starts. */
export const VIEW = { width: 104, height: 101, foot: 35.4 };

const FRAGMENT = `
precision highp float;
uniform vec2 size;     // pixels
uniform vec2 turn;     // yaw and pitch, radians
uniform vec2 look;     // where the eyes are off their middle
uniform float open;    // 1 open, 0 closed

const float FAR = 420.0;

float join(float a, float b, float k) { float h = max(k - abs(a - b), 0.0) / k; return min(a, b) - h * h * k * 0.25; }

float bell(vec3 p) {
  vec3 r = vec3(40.7, 37.0, 40.7);
  float a = length(p / r), b = length(p / (r * r));
  float ball = a * (a - 1.0) / max(b, 1e-5);
  // The handle's centre line: across the top, round a corner of 13, down a horn that leans out 6.
  vec2 q = vec2(abs(p.x), p.y);
  float d = length(q - vec2(min(q.x, 8.342), 56.25));
  vec2 c = q - vec2(8.342, 43.25);
  if (c.x > 0.0 && c.y > c.x * 0.1764) d = min(d, abs(length(c) - 13.0));
  vec2 s = q - vec2(21.143, 45.508), along = vec2(5.727, -32.5);
  d = min(d, length(s - along * clamp(dot(s, along) / dot(along, along), 0.0, 1.0)));
  float handle = length(vec2(d, p.z)) - 5.75;
  float whole = join(ball, handle, 7.0);
  return -join(-whole, p.y + 35.0, 7.0);
}

vec3 facing(vec3 p) {
  vec2 e = vec2(0.12, -0.12);
  return normalize(e.xyy * bell(p + e.xyy) + e.yyx * bell(p + e.yyx) + e.yxy * bell(p + e.yxy) + e.xxx * bell(p + e.xxx));
}

float shade(vec3 p, vec3 to) {
  float lit = 1.0, t = 2.0;
  for (int i = 0; i < 18; i++) {
    float d = bell(p + to * t);
    lit = min(lit, 0.5 + 0.5 * d / (0.22 * t));
    if (lit < 0.0) break;
    t += clamp(d, 1.5, 9.0);
    if (t > 90.0) break;
  }
  lit = max(lit, 0.0);
  return lit * lit * (3.0 - 2.0 * lit);
}

float eye(vec2 p, float h) {
  float r = min(5.0, h);
  vec2 q = abs(p) - (vec2(5.0, h) - r);
  return length(max(q, 0.0)) + min(max(q.x, q.y), 0.0) - r;
}

void main() {
  float px = ${VIEW.width.toFixed(1)} / size.x;
  vec2 at = vec2((gl_FragCoord.x / size.x - 0.5) * ${VIEW.width.toFixed(1)}, gl_FragCoord.y / size.y * ${VIEW.height.toFixed(1)} - ${VIEW.foot.toFixed(1)});
  vec3 from = vec3(0.0, 12.0, FAR), to = normalize(vec3(at, 0.0) - from);

  // The bell turns by turning the rays (and the lights) the other way.
  float cy = cos(turn.x), sy = sin(turn.x), cp = cos(turn.y), sp = sin(turn.y);
  mat3 yaw = mat3(cy, 0.0, sy, 0.0, 1.0, 0.0, -sy, 0.0, cy);
  mat3 pitch = mat3(1.0, 0.0, 0.0, 0.0, cp, -sp, 0.0, sp, cp);
  mat3 into = yaw * pitch;
  vec3 o = into * from, d = into * to;

  float t = FAR - 60.0, near = 1e3, best = t;
  for (int i = 0; i < 64; i++) {
    float s = bell(o + d * t);
    if (s < near) { near = s; best = t; }
    if (s < 0.006 || t > FAR + 70.0) break;
    t += s * 0.92;
  }
  float cover = clamp(1.05 - near / px, 0.0, 1.0);
  if (cover <= 0.0) { gl_FragColor = vec4(0.0); return; }

  vec3 p = o + d * best, n = facing(p);
  vec3 key = into * normalize(vec3(-0.55, 0.78, 0.62));
  vec3 fill = into * normalize(vec3(0.9, 0.15, 0.55));
  vec3 rim = into * normalize(vec3(0.75, 0.45, -0.7));
  vec3 up = into * vec3(0.0, 1.0, 0.0);

  float ao = 1.0;
  for (int i = 1; i <= 4; i++) { float h = float(i) * 3.2; ao -= max(0.0, h - bell(p + n * h)) * 0.052 / float(i) * 1.6; }
  ao = clamp(ao, 0.0, 1.0);

  float k = max(0.0, dot(n, key) * 0.8 + 0.2);
  float light = 1.25 * k * k * mix(0.35, 1.0, shade(p + n * 0.6, key));
  light += 0.24 * max(0.0, dot(n, fill) * 0.6 + 0.4);
  light += (0.12 + 0.16 * (0.5 + 0.5 * dot(n, up))) * ao;
  float edge = pow(1.0 - max(0.0, dot(n, -d)), 3.0);
  light += 0.55 * edge * max(0.0, dot(n, rim) * 0.7 + 0.3);
  vec3 colour = vec3(0.335, 0.342, 0.362) * light * mix(0.55, 1.0, ao);
  // Paint, not steel: a wide, faint sheen.
  colour += 0.05 * pow(max(0.0, dot(n, normalize(key - d))), 14.0);

  if (p.z > 0.0) {
    float h = max(0.7, 7.0 * open);
    for (int i = 0; i < 2; i++) {
      vec2 c = p.xy - vec2(i == 0 ? -12.0 : 12.0, -5.6) - look;
      float in_ = 1.0 - smoothstep(-px, px, eye(c, h));
      colour = mix(colour, vec3(0.0075, 0.0082, 0.0098) + 0.02 * edge, in_);
      vec2 g = (c - vec2(1.3, h * 0.46)) / 1.75;
      colour = mix(colour, vec3(0.86), in_ * (1.0 - smoothstep(0.75, 1.1, length(g))) * smoothstep(0.55, 0.8, open));
    }
  }
  colour = pow(clamp(colour, 0.0, 1.0), vec3(1.0 / 2.2));
  gl_FragColor = vec4(colour * cover, cover);
}`;

export type Pose = { yaw: number; pitch: number; x: number; y: number; open: number };
export const REST: Pose = { yaw: 0, pitch: 0, x: 0, y: 0, open: 1 };

/** Draws the coach on a canvas, or null when there's no WebGL. */
export function bell(canvas: HTMLCanvasElement): ((pose: Pose) => void) | null {
  const gl = canvas.getContext("webgl", { alpha: true, premultipliedAlpha: true, antialias: false });
  if (!gl) return null;
  const program = gl.createProgram()!;
  for (const [type, source] of [
    [gl.VERTEX_SHADER, VERTEX],
    [gl.FRAGMENT_SHADER, FRAGMENT],
  ] as const) {
    const shader = gl.createShader(type)!;
    gl.shaderSource(shader, source);
    gl.compileShader(shader);
    if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS)) {
      console.warn(gl.getShaderInfoLog(shader));
      return null;
    }
    gl.attachShader(program, shader);
  }
  gl.linkProgram(program);
  if (!gl.getProgramParameter(program, gl.LINK_STATUS)) return null;
  gl.useProgram(program);
  gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
  const at = gl.getAttribLocation(program, "at");
  gl.enableVertexAttribArray(at);
  gl.vertexAttribPointer(at, 2, gl.FLOAT, false, 0, 0);
  const uniform = (name: string) => gl.getUniformLocation(program, name);
  const size = uniform("size"), turn = uniform("turn"), look = uniform("look"), open = uniform("open");
  return (pose) => {
    if (gl.isContextLost()) return;
    // Twice the points at least, so its edges are smooth on any screen.
    const scale = Math.min(3, Math.max(2, window.devicePixelRatio || 1));
    const w = Math.round(canvas.clientWidth * scale);
    const h = Math.round(canvas.clientHeight * scale);
    if (!w || !h) return;
    if (canvas.width !== w || canvas.height !== h) {
      canvas.width = w;
      canvas.height = h;
    }
    gl.viewport(0, 0, w, h);
    gl.uniform2f(size, w, h);
    gl.uniform2f(turn, pose.yaw, pose.pitch);
    gl.uniform2f(look, pose.x, pose.y);
    gl.uniform1f(open, pose.open);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
  };
}
