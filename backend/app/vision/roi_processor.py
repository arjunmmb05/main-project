import cv2
import numpy as np
from typing import Dict, List, Tuple, Optional, Any

class ROIProcessor:
    """
    Handles desk polygon definitions, coordinate normalization/denormalization,
    ROI masking, point-in-polygon tests, and desk-to-bounding-box IoU association.
    """
    def __init__(self, roi_config: Optional[Dict[str, List[List[float]]]] = None):
        # Format: {"Desk 01": [[0.1, 0.2], [0.3, 0.2], [0.3, 0.5], [0.1, 0.5]], ...}
        self.roi_config: Dict[str, List[List[float]]] = roi_config or {}

    def update_config(self, roi_config: Dict[str, List[List[float]]]):
        self.roi_config = roi_config or {}

    def get_desk_polygons(self, frame_width: int, frame_height: int) -> Dict[str, np.ndarray]:
        """Convert normalized polygon coordinates [0, 1] to absolute pixel coordinates."""
        denorm_polys = {}
        for desk_id, coords in self.roi_config.items():
            if not coords or len(coords) < 3:
                continue
            pixel_pts = []
            for pt in coords:
                x = int(pt[0] * frame_width)
                y = int(pt[1] * frame_height)
                pixel_pts.append([x, y])
            denorm_polys[desk_id] = np.array(pixel_pts, dtype=np.int32)
        return denorm_polys

    def create_mask(self, frame_width: int, frame_height: int) -> np.ndarray:
        """Create a binary mask where configured desk polygons are 255 and background is 0."""
        mask = np.zeros((frame_height, frame_width), dtype=np.uint8)
        polys = self.get_desk_polygons(frame_width, frame_height)
        if not polys:
            # If no ROIs configured, permit full frame
            return np.ones((frame_height, frame_width), dtype=np.uint8) * 255
        for poly in polys.values():
            cv2.fillPoly(mask, [poly], 255)
        return mask

    def apply_mask(self, frame: np.ndarray) -> np.ndarray:
        """Mask out pixels outside the desk ROIs."""
        h, w = frame.shape[:2]
        mask = self.create_mask(w, h)
        return cv2.bitwise_and(frame, frame, mask=mask)

    def point_in_desk(self, x_norm: float, y_norm: float) -> Optional[str]:
        """Test if a normalized point (x, y) falls inside any desk polygon."""
        pt = (float(x_norm), float(y_norm))
        for desk_id, coords in self.roi_config.items():
            if len(coords) < 3:
                continue
            poly = np.array(coords, dtype=np.float32)
            # cv2.pointPolygonTest requires shape (N, 1, 2) or (N, 2)
            dist = cv2.pointPolygonTest(poly, pt, measureDist=False)
            if dist >= 0:
                return desk_id
        return None

    def find_associated_desk(self, bbox_norm: List[float]) -> Optional[str]:
        """
        bbox_norm: [x1, y1, x2, y2] in normalized coordinates [0, 1].
        Calculates center and bottom center to associate with a desk polygon.
        Also evaluates polygon overlap if points are ambiguous.
        """
        x1, y1, x2, y2 = bbox_norm
        center_x = (x1 + x2) / 2.0
        center_y = (y1 + y2) / 2.0
        bottom_center_y = y1 + (y2 - y1) * 0.75  # Torso / sitting desk level

        # Check center first
        desk = self.point_in_desk(center_x, center_y)
        if desk:
            return desk

        # Check bottom center
        desk = self.point_in_desk(center_x, bottom_center_y)
        if desk:
            return desk

        # Check corners if center is slightly outside
        for px, py in [(x1, y1), (x2, y1), (x1, y2), (x2, y2)]:
            desk = self.point_in_desk(px, py)
            if desk:
                return desk

        return None
