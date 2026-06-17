"""API istek/yanıt şemaları (Pydantic)."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict


# ---------- WebRTC ----------
class WebRTCOffer(BaseModel):
    """Tarayıcıdan gelen WebRTC teklifi (SDP)."""

    sdp: str
    type: str
    session_name: str = "İsimsiz Oturum"


class WebRTCAnswer(BaseModel):
    """Sunucunun WebRTC cevabı (SDP) ve oluşturulan oturum kimliği."""

    sdp: str
    type: str
    session_id: int


# ---------- Detection ----------
class DetectionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    session_id: int
    label: str
    confidence: float
    parents: str | None
    frame_index: int
    detected_at: datetime


# ---------- Stream session ----------
class StreamSessionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    source: str
    status: str
    kvs_stream_name: str | None
    started_at: datetime
    ended_at: datetime | None
    frames_processed: int
    labels_detected: int


class LabelSummary(BaseModel):
    """Bir oturumdaki etiketlerin özeti (en sık görülenler)."""

    label: str
    count: int
    avg_confidence: float
    max_confidence: float


# ---------- Kinesis Video Streams ----------
class KVSStreamInfo(BaseModel):
    stream_name: str
    stream_arn: str | None = None
    status: str
    data_retention_hours: int | None = None
    creation_time: datetime | None = None
