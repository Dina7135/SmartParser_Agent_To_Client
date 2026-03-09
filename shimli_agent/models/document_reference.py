from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path
from uuid import uuid4


class ProcessingStatus(str, Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    DONE = "done"
    PENDING_MANUAL_SPLIT = "pending_manual_split"
    MANUAL_REVIEW = "manual_review"
    FAILED = "failed"


@dataclass
class DocumentReference:
    path: Path
    original_name: str
    id: str = field(default_factory=lambda: str(uuid4()))
    received_at: datetime = field(default_factory=datetime.now)
    normalized_path: Path | None = None
    doc_type: str | None = None
    confidence: float | None = None
    error_message: str | None = None
    raw_analysis: dict | None = None
    parent_id: str | None = None
    status: ProcessingStatus = ProcessingStatus.PENDING