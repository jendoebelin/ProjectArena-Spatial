"""PICO: the knuckle glass for each PICO grip (main.cpp makeKnuckleShields), placed as the Touch Plus's.
    python -I contrib/props/controllers/pico_shield.py app/assets_open app/src/main.cpp JOINTS.npy ..."""
import re, struct, sys
import numpy as np
from scipy.spatial.transform import Rotation as R
A, SRC = sys.argv[1], sys.argv[2]
def rd(p):
    b = open(p, 'rb').read(); v, nv, ni, ns, nm = struct.unpack_from('<5I', b, 4)
    return np.frombuffer(b, np.dtype([('p', '<f4', 3), ('n', '<f4', 3), ('r', 'u1', 20)]), nv, 24)['p'].astype(float)
rest = rd(A + '/hand_live_right.mdl'); skw = open(A + '/hand_live_right.skw', 'rb').read(); nv = len(rest)
JW = np.frombuffer(skw, np.uint8, nv * 8, 12).reshape(nv, 8)
IBM = np.frombuffer(skw, '<f4', 26 * 16, 12 + nv * 8).reshape(26, 4, 4).transpose(0, 2, 1)
W = JW[:, 4:].astype(float) / 255.0
DOM = JW[np.arange(nv), np.argmax(JW[:, 4:], 1)]
def pose(jt):
    K = np.zeros((26, 4, 4))
    for j in range(26):
        M = np.eye(4); M[:3, :3] = R.from_quat(jt[j][:4]).as_matrix(); M[:3, 3] = jt[j][4:]; K[j] = M @ IBM[j]
    M = np.einsum('vk,vkij->vij', W, K[JW[:, :4]]); return np.einsum('vij,vj->vi', M[:, :3, :3], rest) + M[:, :3, 3]
fing = np.isin(DOM, [7, 8, 9, 12, 13, 14, 17, 18, 19, 22, 23, 24])
def front(P, d, a1, a2, u0, v0, U, V):
    # the fingers' front along d, under the glass's footprint (within its half length / width about its middle)
    F = P[fing]; u = F @ a1 - u0; v = F @ a2 - v0
    m = (np.abs(u) < U) & (np.abs(v) < V)
    return (F[m] @ d).max(), m.sum()
src = open(SRC, encoding='utf-8').read()
blk = src[src.index('{   // [1] right'):]
ref = np.array([[float(v) for v in re.findall(r'-?\d+\.\d+', l)] for l in blk.split('\n')[1:27]])
d0 = np.array([0.226, -0.884, -0.410]); a10 = np.array([-0.170, 0.378, -0.910]); d0 /= np.linalg.norm(d0); a10 /= np.linalg.norm(a10)
a20 = np.cross(d0, a10); inner0, u00, v00, U, V = 0.090, 0.0, 0.008, 0.046, 0.044
dchk = ref[12, 4:] - ref[1, 4:]; print('touch d check', np.round(dchk / np.linalg.norm(dchk), 3))
f0, n0 = front(pose(ref), d0, a10, a20, u00, v00, U, V)
gap = inner0 - f0
print('touch plus: fingers front %.4f under the glass (%d verts): the glass %.1f mm in front' % (f0, n0, 1e3 * gap))
idx = [7, 12, 17, 22, 8, 13, 18, 23]
for f in sys.argv[3:]:
    jt = np.load(f)
    Aa, Bb = ref[idx, 4:], jt[idx, 4:]
    ca, cb = Aa.mean(0), Bb.mean(0)
    U_, S_, Vt = np.linalg.svd((Aa - ca).T @ (Bb - cb))
    Rm = Vt.T @ np.diag([1, 1, np.sign(np.linalg.det(Vt.T @ U_.T))]) @ U_.T
    t = cb - Rm @ ca
    d = jt[12, 4:] - jt[1, 4:]; d /= np.linalg.norm(d)   # (as the Touch Plus's: the wrist to the middle knuckle)
    a1 = Rm @ a10; a1 -= d * (a1 @ d); a1 /= np.linalg.norm(a1); a2 = np.cross(d, a1)
    u0, v0 = u00 + t @ a1, v00 + t @ a2
    fr, n = front(pose(jt), d, a1, a2, u0, v0, U, V)
    print('%s: turn %.1f deg; d {%.3ff, %.3ff, %.3ff} a1 {%.3ff, %.3ff, %.3ff} inner %.4ff u0 %.4ff v0 %.4ff (fingers front %.4f, %d verts; carried inner was %.4f)' % (
        f.split('/')[-1], np.degrees(np.arccos(np.clip((np.trace(Rm) - 1) / 2, -1, 1))), *d, *a1, fr + gap, u0, v0, fr, n, inner0 + t @ d))
