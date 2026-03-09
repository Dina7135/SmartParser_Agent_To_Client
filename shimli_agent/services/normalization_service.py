import shutil
from pathlib import Path
from typing import Callable

import img2pdf

from config.settings import NORMALIZED_DIR, NORMALIZATION_MAX_IMAGE_MB
from exceptions.custom_exceptions import DocumentParsingError
from models.document_reference import DocumentReference
from utils.logger import logger


class NormalizationService:

    def __init__(self) -> None:
        self._converters: dict[str, Callable[[Path, str], Path]] = {
            ".pdf": self._copy_pdf,
            ".jpg": self._convert_image_to_pdf,
            ".jpeg": self._convert_image_to_pdf,
            ".png": self._convert_image_to_pdf,
        }

    def normalize(self, reference: DocumentReference) -> DocumentReference:
        source_path = reference.path
        suffix = source_path.suffix.lower()

        logger.info(f"[{reference.id}] Starting normalization: {reference.original_name}")

        converter = self._converters.get(suffix)
        if not converter:
            raise DocumentParsingError(
                message=f"No converter found for file type: {suffix}",
                file_name=reference.original_name,
            )

        normalized_path = converter(source_path, reference.id)
        self._verify_output(normalized_path, source_path)

        reference.normalized_path = normalized_path
        logger.info(f"[{reference.id}] Normalization complete → {normalized_path}")
        return reference

    def _copy_pdf(self, source_path: Path, document_id: str) -> Path:
        destination = self._build_destination(document_id)
        self._ensure_normalized_dir()

        try:
            shutil.copy2(source_path, destination)
        except PermissionError as e:
            raise DocumentParsingError(
                message=f"Permission denied while copying PDF: {e}",
                file_name=source_path.name,
            )
        except OSError as e:
            raise DocumentParsingError(
                message=f"Failed to copy PDF to normalized: {e}",
                file_name=source_path.name,
            )

        logger.info(f"PDF copied to normalized: {destination}")
        return destination

    def _convert_image_to_pdf(self, source_path: Path, document_id: str) -> Path:
        destination = self._build_destination(document_id)
        self._ensure_normalized_dir()
        self._validate_image_size(source_path)

        try:
            with open(destination, "wb") as output_file:
                img2pdf.convert(str(source_path), outputstream=output_file)
        except img2pdf.ImageOpenError as e:
            raise DocumentParsingError(
                message=f"Failed to open image for conversion: {e}",
                file_name=source_path.name,
            )
        except OSError as e:
            raise DocumentParsingError(
                message=f"Failed to write converted PDF: {e}",
                file_name=source_path.name,
            )

        logger.info(f"Image converted to PDF: {destination}")
        return destination

    def _validate_image_size(self, source_path: Path) -> None:
        size_mb = source_path.stat().st_size / (1024 * 1024)
        if size_mb > NORMALIZATION_MAX_IMAGE_MB:
            raise DocumentParsingError(
                message=f"Image size {size_mb:.1f}MB exceeds limit of {NORMALIZATION_MAX_IMAGE_MB}MB",
                file_name=source_path.name,
            )

    def _verify_output(self, destination: Path, source_path: Path) -> None:
        if not destination.exists() or destination.stat().st_size == 0:
            raise DocumentParsingError(
                message="Normalized PDF is empty or missing after conversion",
                file_name=source_path.name,
            )

    def _ensure_normalized_dir(self) -> None:
        if not NORMALIZED_DIR.exists():
            logger.warning(f"NORMALIZED_DIR was missing, recreating: {NORMALIZED_DIR}")
            NORMALIZED_DIR.mkdir(parents=True, exist_ok=True)

    def _build_destination(self, document_id: str) -> Path:
        return NORMALIZED_DIR / f"{document_id}.pdf"