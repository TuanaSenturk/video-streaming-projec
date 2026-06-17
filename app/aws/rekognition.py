"""
AWS Rekognition entegrasyonu.

Bir video karesini (JPEG bytes) alır ve ``detect_labels`` çağrısıyla içindeki
nesneleri/etiketleri döndürür. Bu, projenin "video üzerinden analiz (nesne tanıma,
etiketleme)" çıktısını karşılar.

``MOCK_AWS=true`` ise gerçek AWS çağrısı yapılmaz; demo amaçlı sahte etiketler
üretilir (AWS hesabı / maliyet olmadan arayüzü test etmek için).
"""

from __future__ import annotations

import logging
import random

import boto3
from botocore.exceptions import BotoCoreError, ClientError

from app.config import boto3_client_kwargs, get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

# Demo modunda kullanılan örnek etiket havuzu
_MOCK_LABELS = [
    ("Person", ["Human"]),
    ("Laptop", ["Electronics", "Computer"]),
    ("Cup", ["Tableware"]),
    ("Chair", ["Furniture"]),
    ("Phone", ["Electronics"]),
    ("Book", []),
    ("Plant", ["Nature"]),
    ("Glasses", ["Accessories"]),
    ("Monitor", ["Electronics", "Screen"]),
    ("Keyboard", ["Electronics", "Hardware"]),
]


class RekognitionClient:
    """AWS Rekognition için ince bir sarmalayıcı."""

    def __init__(self) -> None:
        self._mock = settings.mock_aws
        if not self._mock:
            self._client = boto3.client("rekognition", **boto3_client_kwargs())
        else:
            self._client = None
            logger.warning("Rekognition MOCK modunda çalışıyor (gerçek AWS çağrısı yok).")

    def detect_labels(self, image_bytes: bytes) -> list[dict]:
        """
        Bir JPEG karesindeki nesneleri tespit eder.

        Dönen liste elemanları:
            {"label": str, "confidence": float, "parents": [str, ...]}
        """
        if self._mock:
            return self._mock_detect()

        try:
            response = self._client.detect_labels(
                Image={"Bytes": image_bytes},
                MaxLabels=settings.rekognition_max_labels,
                MinConfidence=settings.rekognition_min_confidence,
            )
        except (BotoCoreError, ClientError) as exc:
            logger.error("Rekognition çağrısı başarısız: %s", exc)
            return []

        results: list[dict] = []
        for label in response.get("Labels", []):
            results.append(
                {
                    "label": label["Name"],
                    "confidence": round(float(label["Confidence"]), 2),
                    "parents": [p["Name"] for p in label.get("Parents", [])],
                }
            )
        return results

    def _mock_detect(self) -> list[dict]:
        chosen = random.sample(_MOCK_LABELS, k=random.randint(2, 5))
        return [
            {
                "label": name,
                "confidence": round(random.uniform(70.0, 99.5), 2),
                "parents": parents,
            }
            for name, parents in chosen
        ]


# Tekil (singleton) istemci
_client: RekognitionClient | None = None


def get_rekognition_client() -> RekognitionClient:
    global _client
    if _client is None:
        _client = RekognitionClient()
    return _client
