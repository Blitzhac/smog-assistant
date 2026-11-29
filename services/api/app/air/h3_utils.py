"""H3 Resolution 8 (~0.7 km2) location snapping for privacy & shared neighbourhood caching."""

from __future__ import annotations

try:
    import h3  # type: ignore
except ImportError:
    h3 = None

H3_RESOLUTION = 8


def snap_to_h3_cell(lat: float, lng: float, resolution: int = H3_RESOLUTION) -> tuple[str, float, float]:
    """Return (h3_cell_id, cell_center_lat, cell_center_lng)."""
    if h3 is not None:
        # Support h3 v4 API (latlng_to_cell / cell_to_latlng)
        if hasattr(h3, "latlng_to_cell"):
            cell = h3.latlng_to_cell(lat, lng, resolution)
            c_lat, c_lng = h3.cell_to_latlng(cell)
            return str(cell), float(c_lat), float(c_lng)
        # Fallback for h3 v3 if installed
        cell = h3.geo_to_h3(lat, lng, resolution)
        c_lat, c_lng = h3.h3_to_geo(cell)
        return str(cell), float(c_lat), float(c_lng)

    # Lightweight deterministic grid fallback ONLY for minimal test envs without h3 C-ext
    q_lat = round(lat / 0.008) * 0.008
    q_lng = round(lng / 0.008) * 0.008
    pseudo_cell = f"h3r{resolution}_{q_lat:.3f}_{q_lng:.3f}"
    return pseudo_cell, round(q_lat, 4), round(q_lng, 4)
