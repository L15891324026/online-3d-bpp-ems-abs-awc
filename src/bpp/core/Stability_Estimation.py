"""稳定性估计。

通过底面投影质心是否落在支撑接触面的凸包内部来判断稳定性。

性能说明：旧实现对每个候选都调用一次 ``scipy.spatial.ConvexHull``，
是 E1 的主要瓶颈。 新实现先收集支撑矩形；只有一个支撑矩形时直接做
矩形包含判定（最常见），多个矩形时用 Andrew monotone chain 手写
凸包。 语义与旧实现一致：质心在边界上视为不稳定，支撑面积为各重叠
矩形面积之和（裁剪到底面积）。
"""

import numpy as np


def _rectangles(candidate_placement, bin):
    """Collect XY support rectangles under the candidate item."""
    position = candidate_placement[0]
    orientation = candidate_placement[1]
    x, y, z = position.x, position.y, position.z
    dl, dw, dh = orientation

    rectangles = []
    for item in bin.placed_items:
        if item.z_max != z:
            continue
        overlap_x_min = max(x, item.x)
        overlap_x_max = min(x + dl, item.x_max)
        overlap_y_min = max(y, item.y)
        overlap_y_max = min(y + dw, item.y_max)
        if overlap_x_max > overlap_x_min and overlap_y_max > overlap_y_min:
            rectangles.append(
                (overlap_x_min, overlap_y_min, overlap_x_max, overlap_y_max)
            )
    return rectangles


def _convex_hull(points):
    """Andrew monotone chain; returns vertices in counter-clockwise order."""
    points = sorted(set(points))
    if len(points) <= 1:
        return points

    def cross(origin, a, b):
        return (a[0] - origin[0]) * (b[1] - origin[1]) - (
            a[1] - origin[1]
        ) * (b[0] - origin[0])

    lower = []
    for point in points:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], point) <= 0:
            lower.pop()
        lower.append(point)
    upper = []
    for point in reversed(points):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], point) <= 0:
            upper.pop()
        upper.append(point)
    return lower[:-1] + upper[:-1]


def _point_in_convex_polygon(point, polygon, tol=1e-9):
    """Strict interior test; points on an edge are treated as outside."""
    if len(polygon) < 3:
        return False
    for index in range(len(polygon)):
        start = polygon[index]
        end = polygon[(index + 1) % len(polygon)]
        cross = (end[0] - start[0]) * (point[1] - start[1]) - (
            end[1] - start[1]
        ) * (point[0] - start[0])
        if cross < -tol:
            return False
        if abs(cross) <= tol:
            return False
    return True


def stability_estimation(candidate_placement, bin):
    """Return (is_stable, stability_score); lower score means more support."""
    position = candidate_placement[0]
    orientation = candidate_placement[1]
    x, y, z = position.x, position.y, position.z
    dl, dw, dh = orientation

    if z == 0:
        return True, 0

    centroid = (x + dl / 2, y + dw / 2)
    bottom_area = dl * dw
    rectangles = _rectangles(candidate_placement, bin)
    if not rectangles:
        return False, 1

    support_area = sum(
        (x_max - x_min) * (y_max - y_min)
        for x_min, y_min, x_max, y_max in rectangles
    )
    support_ratio = min(1.0, support_area / bottom_area)

    if len(rectangles) == 1:
        x_min, y_min, x_max, y_max = rectangles[0]
        inside = (
            x_min < centroid[0] < x_max and y_min < centroid[1] < y_max
        )
    else:
        points = []
        for x_min, y_min, x_max, y_max in rectangles:
            points.extend(
                [
                    (x_min, y_min),
                    (x_max, y_min),
                    (x_min, y_max),
                    (x_max, y_max),
                ]
            )
        hull = _convex_hull(points)
        inside = _point_in_convex_polygon(centroid, hull)

    if not inside:
        return False, 1
    return True, max(0.0, 1.0 - support_ratio)


def is_point_in_convex_hull(point, hull_points):
    """Backward-compatible helper used by older code/tests."""
    hull = _convex_hull([tuple(value) for value in hull_points])
    return _point_in_convex_polygon(tuple(point), hull)