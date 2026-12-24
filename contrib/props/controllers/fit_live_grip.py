"""(PICO: tools for app/src/main.cpp kPicoRefHand. Run: python -I contrib/props/controllers/fit_live_grip.py app/assets_open app/assets_pico/hand_pico4u.mdl --start START.npy OUT.npy, START a rough fit's joints, e.g. a kRefHand row set saved as 26x7)
Fits THE LIVE HAND's 26 joints to astrobleem's posed hand (hand_<key>.mdl) in stages, as a hand closes:
1. the palm (wrist pose) from the palm's vertices alone, the fingers straight;
2. each finger: a grid over its curl (its three joints together, the middle one a little faster, the last a little
   slower, as grip_hand.py closes them) and its spread, then refined on its own four turns;
3. the thumb: a grid over its base's three turns and its curl, then refined.
Each stage scores only that part's own vertices (by their strongest joint) against the target's nearest points.

    python -I fit_grip2.py ASSETS_DIR TARGET.mdl --start START.npy OUT.npy"""
import struct
import sys

import numpy as np
from scipy.optimize import least_squares
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation as R

ASSETS, TARGET = sys.argv[1], sys.argv[2]
START = sys.argv[sys.argv.index('--start') + 1]
OUT = sys.argv[-1]
PARENT = [1, -1, 1, 2, 3, 4, 1, 6, 7, 8, 9, 1, 11, 12, 13, 14, 1, 16, 17, 18, 19, 1, 21, 22, 23, 24]


def read_mdl(path):
    b = open(path, 'rb').read()
    ver, nv, ni, ns, nm = struct.unpack_from('<5I', b, 4)
    return np.frombuffer(b, np.dtype([('p', '<f4', 3), ('n', '<f4', 3), ('r', 'u1', 20)]), nv, 24)['p'].astype(float)


rest = read_mdl(ASSETS + '/hand_live_right.mdl')
skw = open(ASSETS + '/hand_live_right.skw', 'rb').read()
nv = len(rest)
JW = np.frombuffer(skw, np.uint8, nv * 8, 12).reshape(nv, 8)
IBM = np.frombuffer(skw, '<f4', 26 * 16, 12 + nv * 8).reshape(26, 4, 4).transpose(0, 2, 1)
W = JW[:, 4:].astype(float) / 255.0
DOM = JW[np.arange(nv), np.argmax(JW[:, 4:], 1)]
REST = np.linalg.inv(IBM)
LOC = np.zeros((26, 3))
LROT = [np.eye(3)] * 26
for j in range(26):
    if PARENT[j] >= 0:
        P = np.linalg.inv(REST[PARENT[j]]) @ REST[j]
        LOC[j], LROT[j] = P[:3, 3], P[:3, :3]
target = read_mdl(TARGET)
tree = cKDTree(target)

# the state: wrist 4x4, and each joint's turn (rotvec in its rest frame)
TURN = np.zeros((26, 3))
WRIST = np.eye(4)


def world():
    T = [None] * 26
    for j in [1, 0] + list(range(2, 26)):
        if PARENT[j] < 0:
            T[j] = WRIST
        else:
            L = np.eye(4)
            L[:3, :3] = LROT[j] @ R.from_rotvec(TURN[j]).as_matrix()
            L[:3, 3] = LOC[j]
            T[j] = T[PARENT[j]] @ L
    return np.array(T)


def skin(T, sel=None):
    K = T @ IBM
    jw, w, rp = (JW, W, rest) if sel is None else (JW[sel], W[sel], rest[sel])
    M = np.einsum('vk,vkij->vij', w, K[jw[:, :4]])
    return np.einsum('vij,vj->vi', M[:, :3, :3], rp) + M[:, :3, 3]


def score(sel):
    d = tree.query(skin(world(), sel))[0]
    return np.sqrt((d ** 2).mean())


# start: the wrist from a previous fit
st = np.load(START)
WRIST[:3, :3] = R.from_quat(st[1][:4]).as_matrix()
WRIST[:3, 3] = st[1][4:]

# 1. the palm: wrist pose from palm, wrist and metacarpal vertices
palm = np.isin(DOM, [0, 1, 6, 11, 16, 21])


def set_wrist(x):
    WRIST[:3, :3] = R.from_rotvec(x[:3]).as_matrix()
    WRIST[:3, 3] = x[3:]


x = np.concatenate([R.from_matrix(WRIST[:3, :3]).as_rotvec(), WRIST[:3, 3]])
for it in range(12):
    set_wrist(x)
    A = target[tree.query(skin(world(), palm))[1]]

    def res(xx):
        set_wrist(xx)
        return (skin(world(), palm) - A).ravel()

    x = least_squares(res, x, max_nfev=30).x
set_wrist(x)
print('palm: %.1f mm rms' % (1e3 * score(palm)), file=sys.stderr)

# 2. the fingers (index, middle, ring, little: metacarpal m, then m+1..m+3 bend)
CURL = (1.0, 1.15, 0.85)
for m in (6, 11, 16, 21):
    sel = np.isin(DOM, [m + 1, m + 2, m + 3, m + 4])
    best = (1e9, None)
    for c in np.arange(-0.2, 1.45, 0.05):
        for s in np.arange(-0.35, 0.36, 0.05):
            for sgn in (-1, 1):
                TURN[m + 1] = [sgn * c * CURL[0], s, 0]
                TURN[m + 2] = [sgn * c * CURL[1], 0, 0]
                TURN[m + 3] = [sgn * c * CURL[2], 0, 0]
                v = score(sel)
                if v < best[0]:
                    best = (v, (c, s, sgn))
    c, s, sgn = best[1]
    x = np.array([sgn * c * CURL[0], s, sgn * c * CURL[1], sgn * c * CURL[2]])

    def put(xx):
        TURN[m + 1] = [xx[0], xx[1], 0]
        TURN[m + 2] = [xx[2], 0, 0]
        TURN[m + 3] = [xx[3], 0, 0]

    for it in range(6):
        put(x)
        A = target[tree.query(skin(world(), sel))[1]]

        def res(xx):
            put(xx)
            return np.concatenate([(skin(world(), sel) - A).ravel(), 0.002 * (xx[2:] - xx[0] * np.array(CURL[1:]) / CURL[0]), 0.05 * np.maximum(0, np.abs(xx[[0, 2, 3]]) - 1.75)])

        x = least_squares(res, x, max_nfev=30).x
    put(x)
    print('finger %d: grid curl %.2f spread %.2f sign %d -> %.1f mm rms; turns %s' % (
        m, c, s, sgn, 1e3 * score(sel), np.round(np.degrees(x), 1)), file=sys.stderr)

# 3. the thumb: base 3 turns, proximal flex + spread, distal flex
sel = np.isin(DOM, [2, 3, 4, 5])
best = (1e9, None)
g = np.radians(np.arange(-60, 61, 15))
for a in g:
    for b in g:
        for cc in g:
            for f in np.radians(np.arange(-60, 61, 20)):
                TURN[2] = [a, b, cc]
                TURN[3] = [f, 0, 0]
                TURN[4] = [f, 0, 0]
                v = score(sel)
                if v < best[0]:
                    best = (v, (a, b, cc, f))
a, b, cc, f = best[1]
x = np.array([a, b, cc, f, 0, f])


def putt(xx):
    TURN[2] = xx[0:3]
    TURN[3] = [xx[3], xx[4], 0]
    TURN[4] = [xx[5], 0, 0]


for it in range(8):
    putt(x)
    A = target[tree.query(skin(world(), sel))[1]]

    def res(xx):
        putt(xx)
        return (skin(world(), sel) - A).ravel()

    x = least_squares(res, x, max_nfev=30).x
putt(x)
print('thumb: %.1f mm rms; turns %s' % (1e3 * score(sel), np.round(np.degrees(x), 1)), file=sys.stderr)
print('whole hand: %.1f mm rms' % (1e3 * score(None)), file=sys.stderr)
T = world()
np.save(OUT, np.array([np.concatenate([R.from_matrix(T[j][:3, :3]).as_quat(), T[j][:3, 3]]) for j in range(26)]))
