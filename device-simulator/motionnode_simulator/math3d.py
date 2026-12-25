"""Pure-Python 3D vector and quaternion math helpers."""

from __future__ import annotations

import math

Vec3 = tuple[float, float, float]
Quat = tuple[float, float, float, float]  # (w, x, y, z)


def quat_normalize(q: Quat) -> Quat:
    w, x, y, z = q
    norm = math.sqrt(w * w + x * x + y * y + z * z)
    if norm == 0.0:
        return (1.0, 0.0, 0.0, 0.0)
    inv = 1.0 / norm
    return (w * inv, x * inv, y * inv, z * inv)


def quat_conjugate(q: Quat) -> Quat:
    w, x, y, z = q
    return (w, -x, -y, -z)


def quat_multiply(a: Quat, b: Quat) -> Quat:
    aw, ax, ay, az = a
    bw, bx, by, bz = b
    return (
        aw * bw - ax * bx - ay * by - az * bz,
        aw * bx + ax * bw + ay * bz - az * by,
        aw * by - ax * bz + ay * bw + az * bx,
        aw * bz + ax * by - ay * bx + az * bw,
    )


def quat_from_omega_dt(omega: Vec3, dt_s: float) -> Quat:
    """Compute incremental rotation quaternion exp(0.5 * omega * dt)."""
    wx, wy, wz = omega
    speed = math.sqrt(wx * wx + wy * wy + wz * wz)
    theta = speed * dt_s
    if theta < 1e-12:
        return quat_normalize((1.0, 0.5 * wx * dt_s, 0.5 * wy * dt_s, 0.5 * wz * dt_s))
    half = 0.5 * theta
    s = math.sin(half) / speed
    return quat_normalize((math.cos(half), wx * s, wy * s, wz * s))


def rotate_vector(q: Quat, v: Vec3) -> Vec3:
    """Rotate vector v by unit quaternion q: q * (0, v) * q^-1."""
    vq: Quat = (0.0, v[0], v[1], v[2])
    rq = quat_multiply(quat_multiply(q, vq), quat_conjugate(q))
    return (rq[1], rq[2], rq[3])


def rotate_world_to_body(q_body_to_world: Quat, world_vec: Vec3) -> Vec3:
    """Project a world-frame vector into the body frame defined by q_body_to_world."""
    return rotate_vector(quat_conjugate(q_body_to_world), world_vec)
