"""Tespit (detection) sonuçlarını sorgulama uç noktaları."""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import DetectionResult, StreamSession
from app.schemas import DetectionOut, LabelSummary

router = APIRouter(prefix="/api/detections", tags=["detections"])


@router.get("/session/{session_id}", response_model=list[DetectionOut])
def detections_for_session(
    session_id: int,
    limit: int = Query(default=100, le=1000),
    db: Session = Depends(get_db),
) -> list[DetectionResult]:
    """Bir oturumda üretilen tespitleri (en yeniden eskiye) döndürür."""
    if db.get(StreamSession, session_id) is None:
        raise HTTPException(status_code=404, detail="Oturum bulunamadı")
    stmt = (
        select(DetectionResult)
        .where(DetectionResult.session_id == session_id)
        .order_by(desc(DetectionResult.detected_at))
        .limit(limit)
    )
    return list(db.scalars(stmt).all())


@router.get("/session/{session_id}/summary", response_model=list[LabelSummary])
def summary_for_session(
    session_id: int,
    db: Session = Depends(get_db),
) -> list[LabelSummary]:
    """
    Bir oturumdaki etiketleri özetler: her etiketin kaç kez görüldüğü, ortalama
    ve en yüksek güven skoru. En sık görülenden başlar.
    """
    if db.get(StreamSession, session_id) is None:
        raise HTTPException(status_code=404, detail="Oturum bulunamadı")

    stmt = (
        select(
            DetectionResult.label,
            func.count(DetectionResult.id).label("count"),
            func.avg(DetectionResult.confidence).label("avg_confidence"),
            func.max(DetectionResult.confidence).label("max_confidence"),
        )
        .where(DetectionResult.session_id == session_id)
        .group_by(DetectionResult.label)
        .order_by(desc("count"))
    )
    rows = db.execute(stmt).all()
    return [
        LabelSummary(
            label=row.label,
            count=row.count,
            avg_confidence=round(float(row.avg_confidence), 2),
            max_confidence=round(float(row.max_confidence), 2),
        )
        for row in rows
    ]
