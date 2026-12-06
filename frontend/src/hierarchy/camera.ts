/** Orbit camera and perspective projection for the layered view (no 3D library needed). */

export interface Camera {
  yaw: number
  pitch: number
  dist: number
  tx: number
  ty: number
  tz: number
}
export interface Screen {
  x: number
  y: number
  depth: number
  scale: number
}

export const FOV = Math.PI / 4
const PITCH_MAX = Math.PI / 2 - 0.001

export const clampCamera = (c: Camera): Camera => ({
  ...c,
  pitch: Math.max(-PITCH_MAX, Math.min(PITCH_MAX, c.pitch)),
  dist: Math.max(2, Math.min(400, c.dist)),
})

export function project(c: Camera, p: readonly [number, number, number], w: number, h: number): Screen | null {
  const x = p[0] - c.tx, y = p[1] - c.ty, z = p[2] - c.tz
  const cy = Math.cos(c.yaw), sy = Math.sin(c.yaw)
  const x1 = x * cy - z * sy
  const z1 = x * sy + z * cy
  const cp = Math.cos(c.pitch), sp = Math.sin(c.pitch)
  const y2 = y * cp - z1 * sp
  const z2 = y * sp + z1 * cp
  const depth = c.dist - z2
  if (depth < 0.3) return null
  const f = (0.5 * h) / Math.tan(FOV / 2)
  return { x: w / 2 + (f * x1) / depth, y: h / 2 - (f * y2) / depth, depth, scale: f / depth }
}

/** Pan along the screen plane, so dragging moves the model with the pointer. */
export function pan(c: Camera, dx: number, dy: number, h: number): Camera {
  const k = (2 * c.dist * Math.tan(FOV / 2)) / h
  const cy = Math.cos(c.yaw), sy = Math.sin(c.yaw)
  const cp = Math.cos(c.pitch), sp = Math.sin(c.pitch)
  const rx = -dx * k, ry = dy * k // screen right and up, in world units
  return clampCamera({
    ...c,
    tx: c.tx + rx * cy + ry * sp * sy * -1,
    ty: c.ty + ry * cp,
    tz: c.tz + -rx * sy + ry * sp * cy * -1,
  })
}

export const ease = (t: number) => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2)

export const lerpCamera = (a: Camera, b: Camera, t: number): Camera => {
  let dy = b.yaw - a.yaw
  dy = Math.atan2(Math.sin(dy), Math.cos(dy)) // shortest way round
  const m = (p: number, q: number) => p + (q - p) * t
  return { yaw: a.yaw + dy * t, pitch: m(a.pitch, b.pitch), dist: m(a.dist, b.dist), tx: m(a.tx, b.tx), ty: m(a.ty, b.ty), tz: m(a.tz, b.tz) }
}

/** Distance that makes a w x d footprint fit a viewport of the given aspect ratio. */
export const fitDistance = (w: number, d: number, aspect: number) =>
  Math.max(8, (Math.max(w / aspect, d) * 0.62) / Math.tan(FOV / 2) + 4)
