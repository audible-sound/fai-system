"""
runtime lane measurement n rule-based traffic obstruction assessment

inputs: time ordered, in-memory tracks and optional lane geometry in same pixel coordinates
"""

from collections import Counter, defaultdict, deque
from statistics import median
from math import dist, isfinite
import numpy as np
from matplotlib.path import Path as PolygonPath
from sklearn.cluster import KMeans

VEHICLES = {"car", "truck", "bus", "motorcycle", "bicycle"}
#retained reference operating point, slow-motion overrides are opt-in.
DEFAULTS = dict(
    duration=1.0,
    occupancy=0.08,
    queue=3,
    slowdown=0.3,
    region_duration=1.0,
    slow_limit=11.0,
    flow_guard=0.0,
)
LEVELS = ["None", "Partial", "Major"]

def anchor(box):
    x, y, r, b = box

    if r<=x or b<=y or not all(map(isfinite, box)):
        raise ValueError("expected finite xyxy boxes of positive size")
    return ((x + r) / 2, b), b - y

def learn_lanes(
        normal_frames, count, axis="y", 
        width=None, min_tracks=3
    ):
    #cluster paths by intercept and travel direction then fit straight line polygons to each lane
    if axis not in ("x", "y") or not isinstance(count, int) or count < 1:
        raise ValueError("supply a positive lane count and axis x or y.")
    if width is not None and (not isfinite(width) or width <= 0):
        raise ValueError("lane width must be positive.")
    k = {"x": 0, "y": 1}[axis]
    paths = defaultdict(list)
    for f in normal_frames:
        for r in f["tracks"]:
            if r["label"] in VEHICLES:
                paths[r["id"]].append(anchor(r["box"])[0])

    tracks = [
        np.array(p) for p in paths.values() if len(p) >= 5 and abs(p[-1][k] - p[0][k]) >= 20
    ]

    if len(tracks) < count * min_tracks:
        raise ValueError(f"too few trajectories for automatic lane estimation")

    lo, hi = np.percentile(np.concatenate(tracks)[:, k], [1, 99])
    if hi <= lo:
        raise ValueError("no longitudinal travel span")
    mid = (lo + hi) / 2

    features = []

    for p in tracks:
        a, b = np.polyfit(p[:, k] - mid, p[:, 1 - k], 1)
        features.append([b, np.sign(p[-1, k] - p[0, k]) * (hi - lo)])

    labels = KMeans(count, random_state=7, n_init=10).fit_predict(features)
    lines = []

    for i in range(count):
        group = [p for p, j in zip(tracks, labels) if j == i]
        if len(group) < min_tracks:
            raise ValueError(
                f"insufficient support for a lane"
            )

        points = np.concatenate(group)
        a, b = np.polyfit(points[:, k] - mid, points[:, 1 - k], 1)
        sign = int(np.sign(median(p[-1, k] - p[0, k] for p in group)))

        if not sign:
            raise ValueError("ambiguous direction")
        lines.append((b, a, sign))

    lines.sort()
    if count == 1 and not width:
        raise ValueError("provide single lane width in pixels")

    lanes = []

    for i, (_, a, sign) in enumerate(lines):
        edges = []

        for s in (lo, hi):
            centers = [b + m * (s - mid) for b, m, _ in lines]

            if any(d <= 0 for d in np.diff(centers)):
                raise ValueError("estimated lane boundaries intersect")

            c = centers[i]
            left = (c - centers[max(0, i - 1)]) if i else (width or centers[1] - c)
            right = centers[i + 1] - c if i + 1 < count else (width or c - centers[-2])
            edges.extend([[s, v][:: (-1 if k else 1)] for v in (c - left / 2, c + right / 2)])

        direction = [sign, sign * a]
        lanes.append(
            dict(
                id=str(i + 1),
                polygon=[edges[j] for j in (0, 1, 3, 2)],
                direction=direction[::-1] if k else direction,
            )
        )
    return lanes

#estimate geometry when a clip has no supplied lane map.
def provisional_lanes(frames, site=None):
    #estimate lane count from moving paths
    # reject sparse or ambiguous geometry
    paths = defaultdict(list)
    widths = []
    for frame in frames:
        for obj in frame["tracks"]:
            if obj["label"] in VEHICLES:
                point, _ = anchor(obj["box"])
                paths[obj["id"]].append(point)
                widths.append(obj["box"][2] - obj["box"][0])
    moving = [np.asarray(p) for p in paths.values() if len(p) >= 5 and dist(p[0], p[-1]) >= 20]
    if len(moving) < 3:
        raise ValueError("fewer than three moving tracks")
    travel = np.array([p[-1] - p[0] for p in moving])
    k = int(np.argmax(np.median(np.abs(travel), axis=0)))
    moving = [p for p in moving if abs(p[-1, k] - p[0, k]) >= 20]
    if len(moving) < 3:
        raise ValueError("too few paths along a common axis")
    centre = np.median(np.concatenate(moving), axis=0)
    width = max(12.0, 1.8 * float(np.median(widths)))
    #group paths by direction and intercept at a common cross-section.
    groups = []
    intercepts = []
    for p in moving:
        _, b = np.polyfit(p[:, k] - centre[k], p[:, 1 - k], 1)
        intercepts.append((int(np.sign(p[-1, k] - p[0, k])), float(b)))
    for direction, b in sorted(intercepts):
        if not groups or direction != groups[-1][0] or b - median(groups[-1][1]) > 0.7 * width:
            groups.append((direction, [b]))
        else:
            groups[-1][1].append(b)
    if any(len(v) < 3 for _, v in groups):
        raise ValueError("sparse lane cluster")
    lanes = learn_lanes(
        frames, len(groups), axis="xy"[k], width=width if len(groups) == 1 else None
    )
    if site is None:
        #use a middle point only when estimating geometry without an event.
        site = np.mean(lanes[len(lanes) // 2]["polygon"], axis=0).tolist()
    if not any(PolygonPath(l["polygon"]).contains_point(site, radius=1e-6) for l in lanes):
        raise ValueError("reference site outside fitted lanes. review geometry.")
    return lanes, site

#endpoint sampling and local evidence
def endpoint_tolerance(frames):
    #allow 1.5 median sampling steps plus 10 ms, capped at 350 ms
    steps = [b["t"] - a["t"] for a, b in zip(frames, frames[1:]) if 0 < b["t"] - a["t"] <= 0.5]
    return min(0.35, max(0.15, (1.5 * median(steps) if steps else 0.14) + 0.01))

def _overlap(box, region):
    #fraction of the smaller box covered by the intersection
    x, y, r, b = box
    X, Y, R, B = region
    inter = max(0, min(r, R) - max(x, X)) * max(0, min(b, B) - max(y, Y))
    return inter / min((r - x) * (b - y), (R - X) * (B - Y))


def _region_features(frames, road, start, finish, region, sparse):
    #match the same occupied location across short ID changes, without interpreting the crash annotation itself as a stationary wreck.
    dwell = {k: 0.0 for k in road}
    active = {k: [] for k in road}
    motion = defaultdict(list)
    if region is not None:
        anchor(region)
    for f in frames:
        t = f["t"]
        if not start <= t < finish:
            continue
        for obj in f["tracks"]:
            if obj["label"] not in VEHICLES:
                continue
            box = obj["box"]
            point, h = anchor(box)
            motion[str(obj["id"])].append((t, point, h))
            if region is None or _overlap(box, region) < 0.15:
                continue
            key = next((k for k, l in road.items() if l.path.contains_point(point)), None)
            if key is None:
                continue
            # Compare against a fixed anchor to prevent slow drift accumulating.
            active[key] = [a for a in active[key] if t - a[1] <= 0.45]
            matches = [
                a
                for a in active[key]
                if a[1] < t
                and dist(a[2], point) <= max(2.0, 0.30 * min(h, a[3]))
                and _overlap(box, a[4]) >= 0.45
            ]
            if matches:
                a = min(matches, key=lambda v: dist(v[2], point))
                a[1] = t
                a[5] += 1
                if a[5] >= 4:
                    dwell[key] = max(dwell[key], t - a[0])
            else:
                active[key].append([t, t, point, h, box, 1])
    #a neighbouring through path can be missed when only one lane was fitted
    #require a continuous track on both sides of the site in the same direction
    bypass = set()
    if sparse and region is not None:
        lane = next(iter(road.values()))
        origin = np.asarray(anchor(region)[0])
        for identity, obs in motion.items():
            if len(obs) < 4:
                continue
            prev = None
            for t, point, h in obs:
                p = np.asarray(point) - origin
                offset = float(p @ lane.unit)
                lateral = abs(float(p[0] * lane.unit[1] - p[1] * lane.unit[0]))
                if lateral > max(2.5 * h, region[2] - region[0]) or (prev and t - prev[2] > 0.45):
                    prev = None
                    if lateral > max(2.5 * h, region[2] - region[0]):
                        continue
                margin = max(4, 0.25 * h)
                if offset <= -margin:
                    prev = (p, offset, t)
                elif prev:
                    if offset >= margin:
                        if offset - prev[1] >= 0.8 * np.linalg.norm(p - prev[0]):
                            bypass.add(identity)
                        break
                    prev = (prev[0], prev[1], t)
    return dwell, len(bypass)


class Lane: 
    def __init__(self, spec, site):
        vertices = np.asarray(spec["polygon"], dtype=float)
        v = np.asarray(spec["direction"], dtype=float)

        if (
            vertices.ndim != 2
            or vertices.shape[0] < 3
            or vertices.shape[1] != 2
        ):
            raise ValueError("invalid lane polygon")

        norm = float(np.linalg.norm(v))

        if v.shape != (2,) or norm == 0:
            raise ValueError("invalid travel direction")
        self.path = PolygonPath(vertices)
        self.unit = v / norm
        self.site = float(
            np.dot(np.asarray(site, dtype=float), self.unit)
        )
        self.span = float(np.ptp(vertices @ self.unit))

        if self.span <= 0:
            raise ValueError("empty lane")

    def offset(self, point):
        return float(
            np.dot(point, self.unit) - self.site
        )

#temporal evidence is measured independently from whole-window medians.
def _local_motion(frames, road, start, finish, region, sparse):
    #return per-lane slow-footprint persistence and upstream wait time
    result = {
        k: dict(
            slow_seconds=0.0,
            slow_run_s=0.0,
            observed_s=0.0,
            upstream_wait_s=0.0,
        )
        for k in road
    }
    if region is None:
        return result
    origin = np.array(anchor(region)[0])
    scale = max(10.0, region[3] - region[1])
    recent = defaultdict(deque)
    last_slow, run_start = {}, {}
    prev = None
    for frame in frames:
        t = frame["t"]
        if t < start or t >= finish:
            continue
        dt = 0.0 if prev is None else min(0.35, t - prev)
        prev = t
        seen, slow, waiting = set(), set(), set()
        for obj in frame["tracks"]:
            if obj["label"] not in VEHICLES:
                continue
            xy, h = anchor(obj["box"])
            point = np.array(xy)
            history = recent[str(obj["id"])]
            if history and t - history[-1][0] > 0.5:
                history.clear()
            while history and t - history[0][0] > 1.2:
                history.popleft()
            history.append((t, point))
            elapsed = t - history[0][0]
            delta = point - history[0][1]
            distance = float(np.linalg.norm(delta))
            for key, lane in road.items():
                offset = lane.offset(point)
                unit = lane.unit
                lateral = abs((point - origin) @ np.array([-unit[1], unit[0]]))
                inside = lane.path.contains_point(point)
                radius = max(scale, h)
                if inside and abs(offset) <= 2.5 * radius:
                    seen.add(key)
                    if elapsed >= 0.55 and distance <= max(2.0, 0.45 * h * elapsed):
                        if -2.5 * radius <= offset < -0.5 * radius:
                            waiting.add(key)
                        if abs(offset) <= 1.5 * radius and lateral <= max(h, region[2] - region[0]):
                            slow.add(key)
        for key in seen:
            result[key]["observed_s"] += dt
        for key in waiting:
            result[key]["upstream_wait_s"] += dt
        for key in slow:
            if t - last_slow.get(key, -float("inf")) > 0.4:
                run_start[key] = t
            last_slow[key] = t
            result[key]["slow_seconds"] += dt
            result[key]["slow_run_s"] = max(result[key]["slow_run_s"], t - run_start[key])
    return result

def measure(
    frames,
    lanes,
    crash,
    site,
    wreck_ids=(),
    links=None,
    resting_boxes=(),
    line_px=10,
    shot_end=None,
    window_end=10,
    incident_box=None,
    sparse=False,
):
    #measure 10 second window ending at window_end seconds after crash

    if not 10<=window_end<=20:
        raise ValueError("window_end must be between 10 and 20 seconds after impact")

    window_start = crash + window_end - 10
    finish = crash + window_end

    road = {str(s["id"]): Lane(s, site) for s in lanes}

    if not road or len(road) != len(lanes):
        raise ValueError("provide distinct camera lane IDs")

    #a ten second recording typically ends one sampling interval b4 +10
    #only explicitly supplied shot_end can extend the assessment window beyond the last frame
    end = finish if shot_end is None else shot_end
    limit = crash + 20 if end >= crash + 20 else finish
    frames = [f for f in frames if crash - 30 <= f["t"] <= limit]

    if (
        not frames
        or not isfinite(end)
        or end < finish
        or frames[-1]["t"] < finish - endpoint_tolerance(frames)
        or frames[0]["t"] > crash + 0.15
    ):
        raise ValueError("need the complete 10 second assessment window in one shot")

    if any(not 0 < b["t"] - a["t"] <= 1 for a, b in zip(frames, frames[1:])):
        raise ValueError("split at gaps over 1 second and keep frames in time order")

    movement = _local_motion(frames, road, window_start, finish, incident_box, sparse)
    dwell, bypass = _region_features(frames, road, window_start, finish, incident_box, sparse)
    aliases = {str(k): str(v) for k, v in (links or {}).items()}

    def root(i):
        i = str(i)
        seen = set()

        while i in aliases:
            if i in seen:
                raise ValueError(f"circular link {i} -> {aliases[i]}")
            seen.add(i)
            i = aliases[i]
        return i

    wrecks = {root(i) for i in wreck_ids}
    fixed = {
        key
        for key, lane in road.items()
        for box in resting_boxes
        if lane.path.contains_point(anchor(box)[0])
    }

    states = {}
    baseline = defaultdict(list)
    samples = defaultdict(list)
    passes = defaultdict(set)
    changes = Counter()
    seen_after = False

    for frame in frames:
        t = frame["t"]
        w = -1 if t < window_start else int(t >= finish)
        if t >= crash + 20:
            break

        rows = frame["tracks"]
        present = {root(r["id"]) for r in rows}
        groups = defaultdict(list)
        people = Counter()
        used = set()

        for r in rows:
            point, h = anchor(r["box"])
            hit = next(
                (k for k, l in road.items() if l.path.contains_point(point)),None
            )

            if r["label"] == "person":
                if hit and not r.get("rider"):
                    people[hit] += 1
                continue

            if r["label"] not in VEHICLES:
                continue

            i = root(r["id"])

            #accident module links take precedence over proximity matching
            if (
                i not in states
                and i not in wrecks
                and str(r["id"]) not in aliases
            ):
                #only missing IDs can be matched, keep active vehicles distinct
                matches = [
                    (dist(point, s["p"]), j)
                    for j, s in states.items()
                    if j not in wrecks and j not in present
                    and s["stop"] is not None
                    and 0 < t - s["t"] <=3
                    and dist(point, s["p"]) <= 2 * s["h"]
                ]

                if matches:
                    aliases[i] = min(matches)[1]
                    i = aliases[i]
                    present.add(i)

            if i in used:
                continue

            used.add(i)
            s = states.setdefault(
                i,
                dict(
                    votes = deque(),
                    history = deque(),
                    stop = None,
                    last_slow = None,
                    lane = None
                ),
            )

            if "t" in s and t - s["t"] > 3:
                s.update(stop=None, last_slow=None, lane=None)

            votes, history = s["votes"], s["history"]
            votes.append((t, hit))

            while t-votes[0][0] >= 1:
                votes.popleft()

            key = Counter(v for _, v in votes).most_common(1)[0][0]

            while history and t - history[0][0] > 0.5:
                history.popleft()

            speed = r.get("speed")
            if speed is None and history:
                start, old = history[0]
                speed = dist(point, old) / h / (t - start)
            history.append((t, point))
            if speed is not None and (not isfinite(speed) or speed < 0):
                raise ValueError(
                    "expected non-negative speed in box heights per second"
                )
            if speed is not None and speed < 0.1:
                if s["stop"] is None:
                    s["stop"] = t
                s["last_slow"] = t
            elif s["stop"] is not None and t - s["last_slow"] > 1:
                s["stop"] = None
            if key:
                lane = road[key]
                d = lane.offset(point)
                if t < crash and speed is not None and d < 0:
                    baseline[key].append(speed)
                if w >= 0:
                    seen_after |= w == 0
                    if (
                        s["lane"] == key
                        and t - s["t"] <= 1
                        and lane.offset(s["p"]) < line_px <= d
                    ):
                        passes[w, key].add(i)
                    if s["lane"] and s["lane"] != key and abs(d) <= 3 * h:
                        changes[w, s["lane"]] += 1
                    duration = None if s["stop"] is None else t - s["stop"]
                    groups[key].append((d, h, duration, speed, i in wrecks))
            s.update(t=t, p=point, h=h, lane=key)
        if w < 0:
            continue
        for key, lane in road.items():
            cars = groups[key]
            stopped = [(d, h, a, b) for d, h, a, _, b in cars if a is not None]
            near = [(a, b) for d, h, a, b in stopped if abs(d) <= 2 * h]
            speeds = [v for d, _, _, v, _ in cars if d < 0 and v is not None]
            q = 0
            prev = 0
            for distance, h in sorted(
                (-d, h) for d, h, _, b in stopped if d < 0 and not b
            ):
                if distance - prev >= 1.5 * h:
                    break
                q += 1
                prev = distance
            samples[w, key].append(
                dict(
                    stopped=len(stopped),
                    queue=q,
                    persons=people[key],
                    occupancy=min(1.0, sum(h for _, h, _, _ in stopped) / lane.span),
                    duration=max((a for a, _ in near), default=0),
                    wreck=int(key in fixed or any(b for _, b in near)),
                    speed=median(speeds) if speeds else None,
                )
            )
    if not seen_after:
        raise ValueError(
            "no vehicle evidence in the selected window. request human review."
        )

    result = {}
    for key in road:
        rows = samples[0, key]
        out = {
            name: median(r[name] for r in rows) for name in rows[0] if name != "speed"
        }

        #compute growth once, only for complete second window
        growth = None
        later_samples = samples[1, key]

        if (
            window_end == 10
            and end >= crash + 20
            and frames[-1]["t"] >= crash + 20 - 0.15
            and later_samples
        ):
            growth = (median(r["queue"] for r in later_samples) - out["queue"]) / 10

        before = median(baseline[key]) if baseline[key] else None
        after = [r["speed"] for r in rows if r["speed"] is not None]
        out.update(
            relative_speed=median(after) / before if before and after else None,
            crossings=len(passes[0, key]),
            flow_per_s=len(passes[0, key]) / 10,
            changes_per_s=changes[0, key] / 10,
            growth_per_s=growth,
            region_dwell_s=dwell[key],
            region_checked=incident_box is not None,
            nearby_passage=bool(bypass),
        )
        out.update(movement[key])
        result[key] = out
    return result

def classify(features, thresholds=None):
    #classify blocked lanes and passage using supplied rule thresholds
    if not features:
        raise ValueError("no lane features available for classification.")
    
    #zero flow alone is insufficient evidence on an empty road
    p = {**DEFAULTS, **(thresholds or {})}

    #slow movement is supporting evidence for "Partial" only
    passage = any(f.get("nearby_passage") or f["crossings"] for f in features.values())
    blocked = {}
    for key, f in features.items():
        evidence = []
        if f["wreck"] >= 0.5:
            evidence.append("resting wreck")
        if f["duration"] >= p["duration"]:
            if f["occupancy"] >= p["occupancy"]:
                evidence.append("persistent stop and occupancy")
            if f["queue"] >= p["queue"]:
                evidence.append("persistent stop and queue")
            if f["relative_speed"] is not None and f["relative_speed"] <= p["slowdown"]:
                evidence.append("persistent stop and slowdown")
        if f.get("region_dwell_s", 0) >= p.get("region_duration", 2.0):
            evidence.append("persistent vehicle footprint in incident region")
        slow_limit = p.get("slow_limit", 1.0)
        if passage and f.get("slow_seconds", 0.0) >= slow_limit and f.get("slow_run_s", 0.0) >= 0.4:
            evidence.append("sustained low movement near the site")

        #reject weak stop evidence in an actively flowing lane. Keep a confirmed wreck.
        if (
            f["crossings"] >= 2
            and f["wreck"] < 0.5
            and f.get("region_dwell_s", 0.0) < p.get("flow_guard", 1.0)
            and "region_dwell_s" in f
            and f.get("region_checked", False)
        ):
            evidence.clear()
        if evidence:
            blocked[key] = evidence
    passing = sum(f["crossings"] for f in features.values())
    nearby = any(f.get("nearby_passage", False) for f in features.values())
    if not blocked:
        level, rule = "None", "NO_BLOCKED_LANES"
        justification = "No assessed lane met the blockage criteria."
    elif passing or nearby:
        level, rule = "Partial", "BLOCKED_WITH_PASSAGE"
        justification = (
            f"Blocked lanes: {', '.join(map(str, blocked))}. "
            f"Vehicles passing the site in 10 seconds: {passing}."
        )
        if not passing:
            rule = "BLOCKED_WITH_NEARBY_PASSAGE"
            justification = "Blockage with a nearby same-direction crossing."
    else:
        level, rule = "Major", "BLOCKED_NO_PASSAGE"
        justification = (
            f"Blocked lanes: {', '.join(map(str, blocked))}. "
            "No passage was observed during the 10-second window."
        )
    return dict(
        level=level,
        blocked_lanes=list(blocked),
        passage_evidence=(
            "lane crossing" if passing else "nearby path" if nearby else "unobserved"
        ),
        limited_observation=bool(
            any(f.get("region_checked") for f in features.values())
            and max(f.get("observed_s", 0.0) for f in features.values()) < 2
        ),
        low_demand_warning=bool(
            level == "Major"
            and not any(f["queue"] or f.get("upstream_wait_s", 0.0) >= 1 for f in features.values())
        ),
        evidence=blocked,
        rule=rule,
        justification=justification,
        obstruction_ratio=len(blocked) / len(features),
        lanes=features,
        queue_length=sum(f["queue"] for f in features.values()),
    )

#optional local geometry for short approach histories.
def sparse_corridors(frames, site=None, *, short_segments=False):
    #estimate local travel corridors from straight moving tracks, not painted lane boundaries
    paths = defaultdict(list)
    for f in frames:
        for obj in f["tracks"]:
            if obj["label"] not in VEHICLES:
                continue
            box = obj["box"]
            identity = obj["id"]
            paths[identity].append((f["t"], anchor(box)[0], box[2] - box[0]))
    candidates = []
    segments = []
    for path in paths.values():
        segment = []
        for point in path:
            if segment and point[0] - segment[-1][0] > 0.6:
                segments.append(segment)
                segment = []
            segment.append(point)
        segments.append(segment)
    if short_segments:
        #keep a single site-local segment per continuous path. Curved or stopped tails should not cancel real movement earlier in the same track.
        if site is None:
            raise ValueError("A reference point is required for short paths")
        chosen = []
        for path in segments:
            windows = []
            for j in range(len(path) - 3):
                part = path[j : j + 8]
                if part[-1][0] - part[0][0] < 0.35:
                    continue
                length = dist(part[0][1], part[-1][1])
                travel = sum(dist(a[1], b[1]) for a, b in zip(part, part[1:]))
                width = median(o[2] for o in part)
                if length < max(6.0, 0.35 * width) or length < 0.8 * travel:
                    continue
                windows.append((min(dist(site, v[1]) for v in part), part))
            if windows:
                chosen.append(min(windows, key=lambda x: x[0])[1])
        segments = chosen
    for track in segments:
        if len(track) < 4:
            continue
        p = np.asarray([v[1] for v in track], dtype=float)
        width = float(median(v[2] for v in track))
        delta = p[-1] - p[0]
        span = float(np.linalg.norm(delta))
        distance = float(np.linalg.norm(np.diff(p, axis=0), axis=1).sum())
        if not short_segments and (span < max(9.0, 0.5 * width) or span < 0.70 * distance):
            continue
        candidates.append((span, p, delta / span, width))
    if not candidates:
        raise ValueError("No stable moving trajectory for a local direction")
    if site is None:
        path = max(candidates, key=lambda row: row[0])[1]
        site = path[len(path) // 2].tolist()
    origin = np.asarray(site, dtype=float)

    def separation(row):
        span, p, u, w = row
        return np.linalg.norm(p - origin, axis=1).min() / max(8.0, w)

    seed = min(candidates, key=separation)
    if separation(seed) > 4:
        raise ValueError("No trajectory near the incident site")
    u = seed[2]
    cross = np.array([-u[1], u[0]])
    nearby = [row for row in candidates if row[2] @ u >= 0.90 and separation(row) <= 6]
    width = max(14.0, 1.8 * median(row[3] for row in nearby))
    offsets = sorted(float(np.median((p - origin) @ cross)) for _, p, _, _ in nearby)
    groups = []
    for value in offsets:
        if not groups or value - median(groups[-1]) > 0.7 * width:
            groups.append([])
        groups[-1].append(value)
    #refine lateral centres with K-Means on the projected paths
    from sklearn.cluster import KMeans

    points = np.asarray(offsets).reshape(-1, 1)
    model = KMeans(n_clusters=len(groups), n_init=5, random_state=7).fit(points)
    centres = sorted(map(float, model.cluster_centers_[:, 0]))
    if min(map(abs, centres)) > width / 2:
        raise ValueError("Incident site outside supported travel corridors")
    reach = max(40.0, 3 * width)
    lanes = []
    for i, c in enumerate(centres):
        left = max(c - width / 2, (centres[i - 1] + c) / 2) if i else c - width / 2
        right = (
            min(c + width / 2, (centres[i + 1] + c) / 2) if i + 1 < len(centres) else c + width / 2
        )
        polygon = [
            (origin + s * u + v * cross).tolist()
            for s, v in [(-reach, left), (-reach, right), (reach, right), (reach, left)]
        ]
        lanes.append(dict(id=str(i + 1), polygon=polygon, direction=u.tolist()))
    return lanes, list(map(float, site))

def curved_fit(frames):
    #fit K-Means paths and quadratic boundaries for predominantly vertical, single-direction camera views

    tracks = {}
    for f in frames:
        for o in f["tracks"]:
            if o["label"] in VEHICLES:
                a, b, c, d = o["box"]
                tracks.setdefault(o["id"], []).append((d, (a + c) / 2, c - a))
    paths = []
    for points in tracks.values():
        p = np.array(points)
        if len(p) < 5 or abs(p[-1, 0] - p[0, 0]) < 30:
            continue
        sign = int(np.sign(p[-1, 0] - p[0, 0]))
        p = p[np.argsort(p[:, 0])]
        paths.append((p, sign))
    if len(paths) < 4 or len({s for p, s in paths}) != 1:
        raise ValueError("Insufficient or mixed directions")
    ys = np.concatenate([p[:, 0] for p, s in paths])
    mid = float(np.median(ys))

    def crossing(y):
        return [p for p, s in paths if p[0, 0] <= y <= p[-1, 0]]

    ref = max(
        np.linspace(
            float(np.percentile(ys, 20)),
            float(np.percentile(ys, 80)),
            31,
        ),
        key=lambda y: (len(crossing(y)), -abs(y - mid)),
    )
    curves = crossing(ref)
    xs = np.array([np.interp(ref, p[:, 0], p[:, 1]) for p in curves])
    width = np.median([np.interp(ref, p[:, 0], p[:, 2]) for p in curves])
    count = 1 + int(np.sum(np.diff(np.sort(xs)) > 0.65 * width))
    if not 2 <= count <= 6:
        raise ValueError("Ambiguous corridor count")
    model = KMeans(n_clusters=count, n_init=10, random_state=7).fit(xs[:, None])
    sets = [
        [p for p, k in zip(curves, model.labels_) if k == j]
        for j in np.argsort(model.cluster_centers_.ravel())
    ]
    if min(map(len, sets)) < 3:
        raise ValueError("Sparse trajectory group")
    low = max(sorted(p[0, 0] for p in ps)[1] for ps in sets)
    high = min(sorted(p[-1, 0] for p in ps)[-2] for ps in sets)
    if high - low < 60:
        raise ValueError("Short shared span")
    y = np.linspace(low, high, 32)
    center = []
    for ps in sets:
        values = [
            np.median(
                [np.interp(v, p[:, 0], p[:, 1]) for p in ps if p[0, 0] <= v <= p[-1, 0]]
            )
            for v in y
        ]
        if not np.isfinite(values).all():
            raise ValueError("Missing paths")
        center.append(np.polyval(np.polyfit(y, values, 2), y))
    centers = np.array(center)
    gaps = np.diff(centers, axis=0)
    if np.min(gaps) < 8 or np.max(gaps / np.median(gaps, axis=0)) > 1.7:
        raise ValueError("Unstable spacing")
    edges = [
        centers[0] - gaps[0] / 2,
        *((centers[1:] + centers[:-1]) / 2),
        centers[-1] + gaps[-1] / 2,
    ]
    lanes = []
    for i, line in enumerate(centers):
        poly = np.vstack([np.c_[edges[i], y], np.c_[edges[i + 1], y][::-1]])
        lanes.append(
            dict(
                id=str(i + 1),
                polygon=poly.tolist(),
                direction=(
                    paths[0][1] * np.array([np.gradient(line, y)[16], 1])
                ).tolist(),
            )
        )
    return lanes, [float(centers[count // 2, 16]), float(y[16])]


def _travel_groups(frames, site):
    #choose the closest coherent direction using moving tracklets near the site
    paths = defaultdict(list)
    for f in frames:
        for o in f["tracks"]:
            if o["label"] in VEHICLES:
                b = o["box"]
                paths[o["id"]].append((f["t"], anchor(b)[0], b[2] - b[0]))
    moving = {}
    for key, pts in paths.items():
        # Work locally so distant turns do not set the direction of travel.
        near = min(range(len(pts)), key=lambda i: dist(pts[i][1], site))
        section = [p for p in pts if abs(p[0] - pts[near][0]) <= 1.5]
        if len(section) < 4 or any(
            b[0] - a[0] > 0.60 for a, b in zip(section, section[1:])
        ):
            continue
        width = max(6.0, median(p[2] for p in section))
        delta = np.subtract(section[-1][1], section[0][1])
        length = float(np.linalg.norm(delta))
        if length < max(10.0, 0.5 * width) or length < 0.65 * sum(
            dist(a[1], b[1]) for a, b in zip(section, section[1:])
        ):
            continue
        moving[key] = (dist(pts[near][1], site) / width, delta / length)
    local = sorted((d, k) for k, (d, u) in moving.items() if d <= 4)
    if not local:
        return frames, None, 0
    seed = moving[local[0][1]][1]
    aligned = [moving[k][1] for d, k in local if moving[k][1] @ seed > 0.7]
    if len(aligned) < 2:
        return frames, None, 0
    u = np.median(aligned, axis=0)
    u = u / np.linalg.norm(u)
    if any(d < local[0][0] + 0.4 and moving[k][1] @ u < -0.5 for d, k in local):
        raise ValueError("Ambiguous traffic direction at the incident site")
    reject = {key for key, (d, v) in moving.items() if v @ u < 0.35}
    return (
        [
            dict(f, tracks=[o for o in f["tracks"] if o["id"] not in reject])
            for f in frames
        ],
        u,
        len(aligned),
    )


def _stationary_region(frames, t, site):
    #require repeat detections at the incident point, never treat a click as a wreck
    candidates = defaultdict(list)
    for f in frames:
        if not t <= f["t"] < t + 10:
            continue
        for o in f["tracks"]:
            if o["label"] not in VEHICLES:
                continue
            b = o["box"]
            point, h = anchor(b)
            if dist(point, site) > 0.4 * min(h, b[2] - b[0]):
                continue
            history = candidates[o["id"]]
            if history and (
                f["t"] - history[-1][0] > 0.45
                or dist(point, anchor(history[0][1])[0]) > 0.2 * h
            ):
                history.clear()
            history.append((f["t"], b))
            if len(history) >= 6 and history[-1][0] - history[0][0] >= 3:
                return np.median([v for _, v in history], axis=0).tolist()
    return None


def _site_review(frames, t, site, box, u, thresholds, reason):
    #screen a stopped vehicle beside passing traffic without inventing a lane
    origin = np.array(anchor(box)[0])
    width = box[2] - box[0]
    # A small measurement area for the stationary footprint only. No lane is inferred.
    cross = np.array([-u[1], u[0]])
    area = [
        origin + width * (a * u + b * cross)
        for a, b in [(-1, -0.5), (-1, 0.5), (1, 0.5), (1, -0.5)]
    ]
    zone = Lane(dict(polygon=area, direction=u), site)
    dwell, passed = _region_features(frames, {"site": zone}, t, t + 10, box, True)
    if (
        dwell["site"]
        < max(
            3.0, (thresholds or {}).get("region_duration", DEFAULTS["region_duration"])
        )
        or not passed
    ):
        raise ValueError(reason)
    return dict(
        level="Partial",
        rule="SITE_STOP_WITH_NEARBY_PASSAGE",
        justification="Persistent stop at the selected site with nearby passage. Verify lane blockage.",
        geometry_method="site evidence only",
        geometry_review_required=True,
        geometry_reason=reason,
        site=list(map(float, site)),
        lane_geometry=[],
        lanes={},
        blocked_lanes=None,
        total_lanes=None,
        queue_length=None,
        obstruction_ratio=None,
        passage_evidence="nearby path",
        evidence={
            "stationary_box": box,
            "dwell_s": float(dwell["site"]),
            "nearby_crossings": int(passed),
        },
    )
    
def resolve_lanes(
    frames,
    accident_time,
    site,
    *,
    lane_count=None,
    axis=None,
    lane_width=None,
    allow_sparse=False,
    prefer_curved=True,
):
    # estimate lanes from approach tracks. Sparse mode also permits event-window estimates
    if site is None or np.shape(site) != (2,) or not np.isfinite(site).all():
        raise ValueError("provide a finite site point in tracking coordinates.")

    before = [f for f in frames if accident_time - 30 <= f["t"] < accident_time]
    if any(not 0 < b["t"] - a["t"] <= 1 for a, b in zip(before, before[1:])):
        raise ValueError("pre-event trajectories must come from one continuous shot.")
    if lane_count is None:
        try:
            try:
                if not prefer_curved:
                    raise ValueError("Straight geometry requested")
                fitted, _ = curved_fit(before)
                if not any(
                    PolygonPath(l["polygon"]).contains_point(site) for l in fitted
                ):
                    raise ValueError("Site outside curved fit")
                method = "curved K-Means"
            except ValueError:
                fitted, _ = provisional_lanes(before, site)
                method = "automatic estimate"
        except ValueError:
            if not allow_sparse:
                raise
            try:
                fitted, _ = sparse_corridors(before, site)
                method = "sparse approach"
            except ValueError:
                # explicitly opt-in, retrospective geometry only. Never use a later window.
                after = [
                    f for f in frames if accident_time <= f["t"] < accident_time + 10
                ]
                try:
                    fitted, _ = sparse_corridors(after, site)
                    method = "sparse event window"
                except ValueError:
                    try:
                        fitted, _ = sparse_corridors(before, site, short_segments=True)
                        method = "sparse short approach"
                    except ValueError:
                        fitted, _ = sparse_corridors(after, site, short_segments=True)
                        method = "sparse short event"
    else:
        fitted = learn_lanes(before, lane_count, axis=axis or "y", width=lane_width)
        method = "K-Means with specified count"
    hits = [l for l in fitted if PolygonPath(l["polygon"]).contains_point(site, radius=1e-6)]
    if not hits:
        raise ValueError("site outside fitted lanes.")
    direction = np.asarray(hits[0]["direction"])
    if any(np.dot(l["direction"], direction) <= 0 for l in hits):
        raise ValueError("ambiguous carriageway at the impact point.")
    return [l for l in fitted if np.dot(l["direction"], direction) > 0], method

def assess_obstruction(
    tracks,
    accident_time,
    *,
    site=None,
    thresholds=None,
    alert_track=None,
    lane_count=None,
    axis=None,
    lane_width=None,
    allow_sparse=False,
    incident_box=None,
    **options,
):
    #assess one shot using prepared frames in seconds and pixel coordinates

    #prefer a supplied incident point, otherwise use the bottom centre of the alerted vehicle at the trigger. a track alert alone does not prove a wreck

    if not isinstance(tracks, (tuple, list)):
        raise TypeError("expected timestamped track frames.")
    if not tracks or not isfinite(accident_time):
        raise ValueError("supply frames and a finite event time.")
    finish = accident_time + options.get("window_end", 10)
    end = options.get("shot_end")
    if (end is not None and end < finish) or tracks[-1]["t"] < finish - endpoint_tolerance(tracks):
        raise ValueError("need a complete 10-second assessment window after the trigger.")
    site_source = "provided"

    if incident_box is not None:
        box_site = anchor(incident_box)[0]
        if site is None:
            site, site_source = box_site, "incident box"
    if site is None and alert_track is not None:
        candidates = [
            (abs(f["t"] - accident_time), obj["box"])
            for f in tracks
            if abs(f["t"] - accident_time) <= 0.15
            for obj in f["tracks"]
            if str(obj["id"]) == str(alert_track) and obj["label"] in VEHICLES
        ]
        if not candidates:
            raise ValueError("No matching vehicle at the alert time. Supply the site.")
        incident_box = min(candidates, key=lambda x: x[0])[1]
        site = anchor(incident_box)[0]
        site_source = "alert track bottom centre"

    if site is None:
        raise ValueError("supply an accident site or a valid alert_track")

    if np.shape(site) != (2,) or not np.isfinite(site).all():
        raise ValueError("Invalid incident site")
    # Never use later footage to rescue a truncated or discontinuous observation.
    if tracks[0]["t"] > accident_time + 0.15 or any(
        not 0 < b["t"] - a["t"] <= 1 for a, b in zip(tracks, tracks[1:])
    ):
        raise ValueError("Need continuous observations around the trigger")
    tracks, u, support = _travel_groups(tracks, site)
    stationary = _stationary_region(tracks, accident_time, site)
    if incident_box is None and stationary is not None:
        incident_box = stationary
    try:
        geometry, method = resolve_lanes(
            tracks,
            accident_time,
            site,
            lane_count=lane_count,
            axis=axis,
            lane_width=lane_width,
            allow_sparse=allow_sparse,
        )
    except ValueError as err:
        if (
            allow_sparse
            and lane_count is None
            and stationary is not None
            and u is not None
        ):
            return _site_review(
                tracks, accident_time, site, stationary, u, thresholds, str(err)
            )
        raise
    if u is not None:
        geometry = [l for l in geometry if np.dot(l["direction"], u) > 0]
        if not any(
            PolygonPath(l["polygon"]).contains_point(site, radius=1e-6)
            for l in geometry
        ):
            raise ValueError("Incident site lacks same-direction lane support")
    features = measure(
        tracks,
        geometry,
        accident_time,
        site,
        incident_box=incident_box,
        sparse=method.startswith("sparse"),
        **options,
    )
    result = classify(features, thresholds)
    result.update(
        total_lanes=len(geometry),
        geometry_method=method,
        geometry_review_required=method.startswith("sparse") or support < 2,
        direction_support=support,
        site=list(map(float, site)),
        site_source=site_source,
        lane_geometry=geometry,
    )
    return result

def _track_window(tracks, frames, trigger):
    #group the API's flat observations and retain empty sampling times
    start, finish = trigger - 30, trigger + 10
    times = defaultdict(list)
    for frame in frames:
        t = float(frame["timestamp"])
        if start <= t <= finish:
            times[t] = []
    seen = set()
    for row in tracks:
        t = float(row["timestamp"])
        if not start <= t <= finish:
            continue
        times.setdefault(t, [])
        if row.get("id") is None:
            continue
        identity = str(row["id"])
        if (t, identity) in seen:
            raise ValueError("Duplicate track ID at one sampling time.")
        seen.add((t, identity))
        box = list(map(float, row["box"]))
        anchor(box)
        times[t].append({"id": identity, "label": str(row["class"]).lower(), "box": box})
    samples = [{"t": t, "tracks": times[t]} for t in sorted(times)]
    #discard history before the last break. A break after impact invalidates the window.
    first = 0
    for i in range(1, len(samples)):
        t = samples[i]["t"]
        if t - samples[i-1]["t"] > 1:
            if t > trigger:
                raise ValueError("Tracking gap in the ten-second assessment window.")
            first = i
    return samples[first:]


def obstruction(tracks: list[dict], incident: dict, camera: dict, *,
                frames=(), moving_camera=False) -> dict:
    #adapt pipeline inputs to the production rules. Missing evidence stays unknown
    try:
        if moving_camera or camera.get("moving_camera"):
            raise ValueError("Lane estimation requires a fixed camera.")
        trigger = float(incident["timestamp"])
        if not isfinite(trigger):
            raise ValueError("Invalid video timestamp.")
        samples = _track_window(tracks, frames, trigger)
        site = incident.get("site")
        box = incident.get("accident_box")
        #the current accident module puts the same xyxy rectangle in both fields
        if site is not None and len(site) == 4:
            if box is None:
                box = site
            site = None
        if box is not None:
            box = list(map(float, box))
        if site is not None:
            site = list(map(float, site))
        involved = incident.get("involved_vehicles") or []
        track_id = incident.get("track_id")
        if track_id is None and len(involved) == 1:
            track_id = involved[0]
        result = assess_obstruction(
            samples, trigger, site=site, incident_box=box, alert_track=track_id,
            shot_end=trigger+10, allow_sparse=True,
            links=incident.get("track_links"), wreck_ids=incident.get("wreck_ids") or (),
            resting_boxes=incident.get("resting_boxes") or (),
        )
    except (KeyError, TypeError, ValueError, OverflowError, np.linalg.LinAlgError) as exc:
        return {"level": None, "lanes": {}, "blocked_lanes": None,
                "queue_length": None, "obstruction_ratio": None,
                "rule": "INSUFFICIENT_DATA", "justification": str(exc),
                "geometry_review_required": True}
    #a provisional class needs human verification before use in the report
    result["provisional"] = bool(result.get("geometry_review_required"))
    result["level"] = result["level"].lower()
    return result