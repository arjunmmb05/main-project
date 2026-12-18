from typing import Dict, List
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.permissions import require_admin, require_staff_or_above
from app.database.database import get_db
from app.database.models import Camera
from app.services.camera_service import camera_service
from app.utils.logger import record_system_log

router = APIRouter(prefix="/cameras/{camera_id}/roi", tags=["Desk ROI Configuration"])

class ROIConfigRequest(BaseModel):
    # Dict mapping desk_id to list of [x, y] normalized coordinates, e.g.
    # {"Desk 01": [[0.1, 0.2], [0.3, 0.2], [0.3, 0.5], [0.1, 0.5]]}
    rois: Dict[str, List[List[float]]]

@router.get("")
def get_camera_roi(camera_id: int, user=Depends(require_staff_or_above), db: Session = Depends(get_db)):
    cam = db.query(Camera).filter(Camera.camera_id == camera_id).first()
    if not cam:
        raise HTTPException(status_code=404, detail="Camera not found")
    return {"camera_id": camera_id, "roi_config": cam.roi_config or {}}

@router.put("")
def update_camera_roi(camera_id: int, data: ROIConfigRequest, admin=Depends(require_admin), db: Session = Depends(get_db)):
    cam = db.query(Camera).filter(Camera.camera_id == camera_id).first()
    if not cam:
        raise HTTPException(status_code=404, detail="Camera not found")

    # Validate coordinate normalization [0.0, 1.0]
    for desk_id, coords in data.rois.items():
        if len(coords) < 3:
            raise HTTPException(
                status_code=400,
                detail=f"Desk '{desk_id}' polygon must contain at least 3 coordinate points"
            )
        for pt in coords:
            if len(pt) != 2 or not (0.0 <= pt[0] <= 1.0) or not (0.0 <= pt[1] <= 1.0):
                raise HTTPException(
                    status_code=400,
                    detail=f"Coordinates for desk '{desk_id}' must be normalized numbers between 0.0 and 1.0"
                )

    cam.roi_config = data.rois
    db.commit()
    db.refresh(cam)

    # Immediately propagate new ROI to live camera worker in memory
    worker = camera_service.camera_workers.get(camera_id)
    if worker:
        worker.update_roi_config(data.rois)

    record_system_log("ROI", "INFO", f"Updated ROI configuration for camera #{camera_id} ({len(data.rois)} desks configured)")
    return {"message": "Desk ROI configuration successfully saved", "roi_config": cam.roi_config}
