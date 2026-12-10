# -*- coding: utf-8 -*-
"""Generalizable sentence patterns & swap-in drills for all 203 scene choices."""
from __future__ import annotations

from scene_data.patterns_part1 import TIP_PATTERNS_PART1
from scene_data.patterns_part2 import TIP_PATTERNS_PART2

TIP_PATTERNS: dict[tuple[str, str], dict] = {
    **TIP_PATTERNS_PART1,
    **TIP_PATTERNS_PART2,
}
