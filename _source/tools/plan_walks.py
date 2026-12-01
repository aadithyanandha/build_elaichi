"""Plan smooth walking routes through the café (Blender coords) and write _source/walks.json."""
import numpy as np, json, math, heapq
from scipy import ndimage
from PIL import Image, ImageDraw
occ = np.load("occ.npy"); G = json.load(open("grid.json"))
X0, Y1, R = G["X0"], G["Y1"], G["R"]
H, W = occ.shape
# the walk game's invisible fence along the front of the counter (one mesh face spanning the room): not a real object
ys = int(round((Y1 - 3.62) / R))
band = occ[ys-2:ys+3].copy()
rows = [r for r in range(ys-3, ys+4) if occ[r].mean() > 0.8]
for r in rows: occ[r] = False
counter_rows = occ.copy()
def cell(x, y): return int(round((Y1 - y) / R)), int(round((x - X0) / R))
def pos(r, c): return X0 + c * R, Y1 - r * R
dist = ndimage.distance_transform_edt(~occ) * R          # metres to the nearest obstacle
def astar(a, b, clear=0.30):
    ok = dist >= clear
    sa, sb = cell(*a), cell(*b)
    ok[max(0,sa[0]-8):sa[0]+9, max(0,sa[1]-8):sa[1]+9] |= dist[max(0,sa[0]-8):sa[0]+9, max(0,sa[1]-8):sa[1]+9] > 0.08
    ok[max(0,sb[0]-8):sb[0]+9, max(0,sb[1]-8):sb[1]+9] |= dist[max(0,sb[0]-8):sb[0]+9, max(0,sb[1]-8):sb[1]+9] > 0.08
    nb = [(-1,0,1),(1,0,1),(0,-1,1),(0,1,1),(-1,-1,1.414),(-1,1,1.414),(1,-1,1.414),(1,1,1.414)]
    g = {sa: 0}; came = {}; pq = [(0, sa)]
    while pq:
        _, u = heapq.heappop(pq)
        if u == sb: break
        for dr, dc, w in nb:
            v = (u[0]+dr, u[1]+dc)
            if not (0 <= v[0] < H and 0 <= v[1] < W) or not ok[v]: continue
            # prefer the middle of aisles: a small cost for being near things
            ng = g[u] + w * (1 + 0.6 * max(0, 0.6 - dist[v]))
            if ng < g.get(v, 1e9):
                g[v] = ng; came[v] = u
                heapq.heappush(pq, (ng + math.hypot(v[0]-sb[0], v[1]-sb[1]), v))
    if sb not in came: raise SystemExit("no path %s -> %s" % (a, b))
    p = [sb]
    while p[-1] != sa: p.append(came[p[-1]])
    return [pos(*q) for q in p[::-1]]
def line_ok(a, b, clear):
    n = int(math.hypot(b[0]-a[0], b[1]-a[1]) / (R/2)) + 2
    for t in np.linspace(0, 1, n):
        r, c = cell(a[0]+(b[0]-a[0])*t, a[1]+(b[1]-a[1])*t)
        if dist[r, c] < clear: return False
    return True
def simplify(p, clear):
    out = [p[0]]; i = 0
    while i < len(p) - 1:
        j = len(p) - 1
        while j > i + 1 and not line_ok(p[i], p[j], clear): j -= 1
        out.append(p[j]); i = j
    return out
def smooth(p, it=3):
    p = [np.array(q, float) for q in p]
    for _ in range(it):
        q = [p[0]]
        for a, b in zip(p[:-1], p[1:]): q += [0.75*a+0.25*b, 0.25*a+0.75*b]
        q.append(p[-1]); p = q
    return [tuple(map(float, x)) for x in p]

PTS = {"entrance": (0.0, -1.55), "tables": (0.1, 1.0), "lamp": (-2.05, 3.05), "counter": (0.78, 4.78)}
routes = {}
for a, b in [("entrance", "tables"), ("tables", "lamp"), ("lamp", "counter")]:
    raw = astar(PTS[a], PTS[b], 0.32)
    routes[a + "-" + b] = smooth(simplify(raw, 0.30))

seats = json.load(open("/home/claude/e360/_source/seats.json"))["seats"]
GAPS_R = [2.58, 1.48, 0.41, -0.69]     # aisles between the tables along the green wall
GAPS_B = [2.2, 0.97, -0.25, -1.45]     # aisles between the tables along the window bench
sit = {}
for s in seats:
    sx, sy, _ = s["location"]
    right = sx > 0
    gaps = GAPS_R if right else GAPS_B
    gy = min(gaps, key=lambda g: abs(g - sy) + 0.35 * abs(g - PTS["tables"][1]))
    entry = (1.05 if right else -0.95, gy)
    beside = (sx - 0.02 if right else sx + 0.12, gy)
    raw = astar(PTS["tables"], entry, 0.30)
    walk = smooth(simplify(raw, 0.28) + [beside])
    sit[s["id"]] = {"walk": walk, "seat": [sx, sy], "aisle": gy}

json.dump({"routes": routes, "sit": sit}, open("routes.json", "w"), indent=1)
img = Image.fromarray(np.where(occ, 70, 238).astype(np.uint8)).convert("RGB").resize((W*3, H*3), Image.NEAREST); d = ImageDraw.Draw(img)
P = lambda x, y: ((x - X0) / R * 3, (Y1 - y) / R * 3)
for k, p in routes.items(): d.line([P(*q) for q in p], fill=(220, 60, 40), width=3)
for k, v in sit.items(): d.line([P(*q) for q in v["walk"]] + [P(*v["seat"])], fill=(40, 110, 220), width=2)
for k, (x, y) in PTS.items(): a, b = P(x, y); d.ellipse([a-6, b-6, a+6, b+6], fill=(200, 30, 30)); d.text((a+8, b-6), k, fill=(150, 0, 0))
img.save("routes.png")
for k, p in routes.items(): print(k, "%.2f m" % sum(math.dist(a, b) for a, b in zip(p[:-1], p[1:])))
