"""Akış oturumları ve Kinesis Video Streams yönetimi uç noktaları."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.aws.kinesis_video import get_kinesis_video_client
from app.config import get_settings
from app.database import get_db
from app.models import StreamSession
from app.schemas import KVSStreamInfo, StreamSessionOut

router = APIRouter(prefix="/api/streams", tags=["streams"])
settings = get_settings()


@router.get("", response_model=list[StreamSessionOut])
def list_sessions(db: Session = Depends(get_db)) -> list[StreamSession]:
    """Tüm akış oturumlarını (en yeniden eskiye) listeler."""
    stmt = select(StreamSession).order_by(StreamSession.started_at.desc())
    return list(db.scalars(stmt).all())


@router.get("/{session_id}", response_model=StreamSessionOut)
def get_session(session_id: int, db: Session = Depends(get_db)) -> StreamSession:
    """Tek bir oturumun ayrıntılarını döndürür."""
    session = db.get(StreamSession, session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Oturum bulunamadı")
    return session


# ---------- AWS Kinesis Video Streams ----------
@router.get("/kvs/list", response_model=list[KVSStreamInfo])
def list_kvs_streams() -> list[KVSStreamInfo]:
    """AWS hesabındaki Kinesis Video akışlarını listeler."""
    kvs = get_kinesis_video_client()
    return [KVSStreamInfo(**s) for s in kvs.list_streams()]


@router.get("/kvs/describe/{stream_name}", response_model=KVSStreamInfo)
def describe_kvs_stream(stream_name: str) -> KVSStreamInfo:
    """Belirli bir KVS akışının ayrıntılarını döndürür."""
    kvs = get_kinesis_video_client()
    try:
        return KVSStreamInfo(**kvs.describe_stream(stream_name))
    except Exception as exc:
        raise HTTPException(status_code=404, detail=f"KVS akışı bulunamadı: {exc}") from exc
