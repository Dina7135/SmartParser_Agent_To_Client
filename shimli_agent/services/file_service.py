import shutil
import uuid
from pathlib import Path

from config.settings import (
    INCOMING_DIR,
    MANUAL_REVIEW_DIR,
    OUTPUT_DIR,
    SUPPORTED_INPUT_FORMATS,
    VARIOUS_DOCUMENTS_DIR,
)
from exceptions.custom_exceptions import DocumentParsingError, UnsupportedFileTypeError
from models.document_reference import DocumentReference, ProcessingStatus
from utils.logger import logger


class FileService:

    # ------------------------------------------------------------------ #
    #  קבלת קובץ בודד                                                     #
    # ------------------------------------------------------------------ #

    def load(self, file_path: Path) -> DocumentReference:
        """
        מקבל נתיב לקובץ מקורי, מאמת אותו, מעתיק ל-incoming/
        ומחזיר DocumentReference מוכן לעיבוד.

        Args:
            file_path: נתיב לקובץ המקורי (PDF / JPG / PNG)

        Returns:
            DocumentReference עם UUID חדש ונתיב ב-incoming/

        Raises:
            DocumentParsingError:     קובץ לא קיים או שגיאת העתקה
            UnsupportedFileTypeError: סיומת לא נתמכת
        """
        self._validate_exists(file_path)
        self._validate_is_file(file_path)
        self._validate_format(file_path)

        document_id   = str(uuid.uuid4())
        incoming_path = self._copy_to_incoming(file_path, document_id)

        reference = DocumentReference(
            path=incoming_path,
            original_name=file_path.name.strip(),
            id=document_id,
        )

        logger.info(
            f"[{reference.id}] received: "
            f"{reference.original_name!r} → {incoming_path}"
        )
        return reference

    # ------------------------------------------------------------------ #
    #  סריקת תיקייה                                                       #
    # ------------------------------------------------------------------ #

    def scan_directory(
        self,
        directory: Path | None = None,
    ) -> list[DocumentReference]:
        """
        סורקת תיקייה ומחזירה reference לכל קובץ נתמך.

        Args:
            directory: תיקייה לסריקה. ברירת מחדל: VARIOUS_DOCUMENTS_DIR

        Returns:
            רשימת DocumentReference מוכנים לעיבוד.
            קבצים לא נתמכים או פגומים — מדולגים עם warning.

        Raises:
            DocumentParsingError: תיקיית המקור לא קיימת או אינה תיקייה
        """
        target = directory or VARIOUS_DOCUMENTS_DIR

        if not target.exists():
            raise DocumentParsingError(
                message=f"Source directory not found: {target}",
                file_name=str(target),
            )

        if not target.is_dir():
            raise DocumentParsingError(
                message=f"Source path is not a directory: {target}",
                file_name=str(target),
            )

        candidates = [
            f for f in target.iterdir()
            if f.is_file() and f.suffix.lower() in SUPPORTED_INPUT_FORMATS
        ]

        if not candidates:
            logger.warning(f"No supported files found in {target!s}")
            return []

        logger.info(f"Found {len(candidates)} file(s) in {target!s}")

        references: list[DocumentReference] = []

        for file_path in sorted(candidates, key=lambda p: p.name):
            try:
                reference = self.load(file_path)
                references.append(reference)
            except (DocumentParsingError, UnsupportedFileTypeError) as exc:
                logger.warning(f"Skipping {file_path.name!r} — {exc}")

        logger.info(
            f"scan complete — "
            f"{len(references)} loaded, "
            f"{len(candidates) - len(references)} skipped"
        )
        return references

    # ------------------------------------------------------------------ #
    #  ניהול תוצאות                                                       #
    # ------------------------------------------------------------------ #

    def copy_to_manual_review(
        self,
        reference: DocumentReference,
        reason: str,
    ) -> None:
        """
        מעתיק קובץ ל-for_manual_review/ כשלא ניתן לעבד אותו אוטומטית.
        שומר עותק (לא מעביר) לצורך audit — הקובץ המקורי נשאר ב-incoming/.
        שם הקובץ ביעד כולל את ה-UUID למניעת דריסה.

        Args:
            reference: ה-DocumentReference של הקובץ
            reason:    סיבת ההעברה — נשמרת ב-error_message

        Raises:
            DocumentParsingError: כשל בהעתקה לתיקיית manual review
        """
        source      = reference.normalized_path or reference.path
        destination = MANUAL_REVIEW_DIR / f"{reference.id}_{reference.original_name}"

        self._ensure_dir(MANUAL_REVIEW_DIR)

        try:
            shutil.copy2(source, destination)
        except OSError as exc:
            raise DocumentParsingError(
                message=f"Failed to copy file to manual review: {exc}",
                file_name=reference.original_name,
            ) from exc

        reference.status        = ProcessingStatus.MANUAL_REVIEW
        reference.error_message = reason

        logger.warning(
            f"[{reference.id}] copied to manual review — "
            f"file={reference.original_name!r} "
            f"reason={reason!r}"
        )

    def save_to_output(self, reference: DocumentReference) -> None:
        """
        מעתיק את הקובץ המנורמל ל-output/ לאחר עיבוד מוצלח.
        שם הקובץ ביעד כולל את ה-UUID למניעת דריסה.
        זורק DocumentParsingError אם ההעתקה נכשלת — כשל זה קריטי.

        Args:
            reference: ה-DocumentReference של הקובץ לאחר עיבוד

        Raises:
            DocumentParsingError: כשל בשמירה ל-output — קריטי
        """
        source      = reference.normalized_path or reference.path
        destination = OUTPUT_DIR / f"{reference.id}_{reference.original_name}"

        self._ensure_dir(OUTPUT_DIR)

        try:
            shutil.copy2(source, destination)
        except OSError as exc:
            raise DocumentParsingError(
                message=f"Failed to save file to output: {exc}",
                file_name=reference.original_name,
            ) from exc

        reference.status = ProcessingStatus.DONE

        logger.info(
            f"[{reference.id}] saved to output — "
            f"file={reference.original_name!r}"
        )

    # ------------------------------------------------------------------ #
    #  Validations                                                         #
    # ------------------------------------------------------------------ #

    def _validate_exists(self, file_path: Path) -> None:
        if not file_path.exists():
            raise DocumentParsingError(
                message=f"File not found: {file_path}",
                file_name=str(file_path),
            )

    def _validate_is_file(self, file_path: Path) -> None:
        if not file_path.is_file():
            raise DocumentParsingError(
                message=f"Path is a directory, not a file: {file_path}",
                file_name=str(file_path),
            )

    def _validate_format(self, file_path: Path) -> None:
        if file_path.suffix.lower() not in SUPPORTED_INPUT_FORMATS:
            raise UnsupportedFileTypeError(
                message=(
                    f"Unsupported file type: {file_path.suffix}. "
                    f"Supported: {SUPPORTED_INPUT_FORMATS}"
                ),
                file_name=file_path.name,
            )

    def _copy_to_incoming(self, file_path: Path, document_id: str) -> Path:
        destination = INCOMING_DIR / f"{document_id}{file_path.suffix.lower()}"

        self._ensure_dir(INCOMING_DIR)

        try:
            shutil.copy2(file_path, destination)
        except PermissionError as exc:
            raise DocumentParsingError(
                message=f"Permission denied while copying file: {exc}",
                file_name=file_path.name,
            ) from exc
        except OSError as exc:
            raise DocumentParsingError(
                message=f"Failed to copy file to incoming: {exc}",
                file_name=file_path.name,
            ) from exc

        return destination

    # ------------------------------------------------------------------ #
    #  Helpers                                                             #
    # ------------------------------------------------------------------ #

    @staticmethod
    def _ensure_dir(directory: Path) -> None:
        directory.mkdir(parents=True, exist_ok=True)