"""Geometry of the 2026 ABS strike zone.

The ABS zone is a two-dimensional rectangle at the middle of home plate,
17 inches wide, from 27% to 53.5% of the batter's height. From 2026 on,
Statcast's ``sz_top``/``sz_bot`` are the ABS zone and ``plate_x``/``plate_z``
are measured at the middle of the plate, so the zone can be rebuilt exactly.

A pitch is a strike when any part of the ball touches the zone, so the
decision boundary is the rectangle grown by the ball's radius (rounded at
the corners).
"""
from __future__ import annotations

import numpy as np

PLATE_HALF_WIDTH_FT = 17.0 / 2.0 / 12.0
BALL_RADIUS_IN = 2.9 / 2.0  # regulation ball is about 2.9 in across


def strike_margin_in(plate_x, plate_z, sz_top, sz_bot, ball_radius_in: float = BALL_RADIUS_IN):
    """Signed distance in inches from the ABS strike boundary.

    Positive means the pitch is a strike under ABS, negative a ball. The size of
    the number is how far the pitch was from flipping.
    """
    x = np.abs(np.asarray(plate_x, dtype=float))
    z = np.asarray(plate_z, dtype=float)
    top = np.asarray(sz_top, dtype=float)
    bot = np.asarray(sz_bot, dtype=float)

    dx = x - PLATE_HALF_WIDTH_FT
    dz = np.maximum(bot - z, z - top)
    outside = np.hypot(np.maximum(dx, 0.0), np.maximum(dz, 0.0))
    inside = np.minimum(np.maximum(dx, dz), 0.0)
    dist_to_rect_ft = outside + inside  # positive outside the core rectangle
    return ball_radius_in - dist_to_rect_ft * 12.0


def is_abs_strike(plate_x, plate_z, sz_top, sz_bot, ball_radius_in: float = BALL_RADIUS_IN):
    return strike_margin_in(plate_x, plate_z, sz_top, sz_bot, ball_radius_in) > 0
