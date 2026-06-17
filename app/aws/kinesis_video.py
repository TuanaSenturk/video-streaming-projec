"""
AWS Kinesis Video Streams (KVS) entegrasyonu.

KVS, AWS'nin gerçek zamanlı video akışlarını alıp saklayan ve işleyen yönetilen
servisidir. Bu modül akış (stream) yönetimini yapar: oluşturma, listeleme,
açıklama (describe) ve veri uç noktası (data endpoint) alma.

Projenin "bulut platformları: AWS (Kinesis Video Streams, Rekognition)"
gereksinimini karşılar.

``MOCK_AWS=true`` ise gerçek AWS çağrısı yapılmaz; sahte yanıtlar döndürülür.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone

import boto3
from botocore.exceptions import ClientError

from app.config import boto3_client_kwargs, get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


class KinesisVideoClient:
    """AWS Kinesis Video Streams için yönetim sarmalayıcısı."""

    def __init__(self) -> None:
        self._mock = settings.mock_aws
        if not self._mock:
            self._client = boto3.client("kinesisvideo", **boto3_client_kwargs())
        else:
            self._client = None
            logger.warning("Kinesis Video MOCK modunda çalışıyor (gerçek AWS çağrısı yok).")

    def ensure_stream(self, stream_name: str) -> dict:
        """
        Akış yoksa oluşturur, varsa mevcut bilgilerini döndürür.
        Akış oturumu başlatılırken çağrılır.
        """
        if self._mock:
            return {
                "stream_name": stream_name,
                "stream_arn": f"arn:aws:kinesisvideo:mock:stream/{stream_name}",
                "status": "ACTIVE",
                "data_retention_hours": settings.kvs_data_retention_hours,
                "creation_time": datetime.now(timezone.utc),
            }

        try:
            return self.describe_stream(stream_name)
        except ClientError as exc:
            # akış yoksa oluştur
            if exc.response["Error"]["Code"] == "ResourceNotFoundException":
                logger.info("KVS akışı bulunamadı, oluşturuluyor: %s", stream_name)
                self._client.create_stream(
                    StreamName=stream_name,
                    DataRetentionInHours=settings.kvs_data_retention_hours,
                    MediaType="video/h264",
                )
                return self.describe_stream(stream_name)
            raise

    def describe_stream(self, stream_name: str) -> dict:
        """Bir KVS akışının ayrıntılarını döndürür."""
        if self._mock:
            return {
                "stream_name": stream_name,
                "stream_arn": f"arn:aws:kinesisvideo:mock:stream/{stream_name}",
                "status": "ACTIVE",
                "data_retention_hours": settings.kvs_data_retention_hours,
                "creation_time": datetime.now(timezone.utc),
            }

        info = self._client.describe_stream(StreamName=stream_name)["StreamInfo"]
        return {
            "stream_name": info["StreamName"],
            "stream_arn": info["StreamARN"],
            "status": info["Status"],
            "data_retention_hours": info.get("DataRetentionInHours"),
            "creation_time": info.get("CreationTime"),
        }

    def list_streams(self) -> list[dict]:
        """Hesaptaki tüm KVS akışlarını listeler."""
        if self._mock:
            return [self.describe_stream(settings.kvs_stream_name)]

        streams: list[dict] = []
        paginator = self._client.get_paginator("list_streams")
        for page in paginator.paginate():
            for info in page.get("StreamInfoList", []):
                streams.append(
                    {
                        "stream_name": info["StreamName"],
                        "stream_arn": info["StreamARN"],
                        "status": info["Status"],
                        "data_retention_hours": info.get("DataRetentionInHours"),
                        "creation_time": info.get("CreationTime"),
                    }
                )
        return streams

    def get_data_endpoint(self, stream_name: str, api_name: str = "PUT_MEDIA") -> str | None:
        """
        Belirli bir API için KVS veri uç noktasını döndürür.
        Karelerin gerçekten KVS'e gönderilmesi (PUT_MEDIA) için gerekir.
        """
        if self._mock:
            return f"https://mock-kvs-endpoint.amazonaws.com/{stream_name}"

        resp = self._client.get_data_endpoint(StreamName=stream_name, APIName=api_name)
        return resp.get("DataEndpoint")


_client: KinesisVideoClient | None = None


def get_kinesis_video_client() -> KinesisVideoClient:
    global _client
    if _client is None:
        _client = KinesisVideoClient()
    return _client
