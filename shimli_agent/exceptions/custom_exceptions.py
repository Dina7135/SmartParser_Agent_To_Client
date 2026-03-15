class ShimliBaseException(Exception):

    def __init__(self, message: str, file_name: str = "unknown", code: int = 0):
        self.file_name = file_name
        self.code      = code
        super().__init__(f"[{file_name}] {message}")

    def __repr__(self):
        return f"{self.__class__.__name__}({self.file_name!r}, {self.args[0]!r}, code={self.code})"


class DocumentParsingError(ShimliBaseException):
    """נזרקת כשלא ניתן לקרוא או לפרסר את קובץ הקלט."""

class UnsupportedFileTypeError(ShimliBaseException):
    """נזרקת כשסוג הקובץ אינו PDF או תמונה."""

class ClassificationError(ShimliBaseException):
    """נזרקת כשה-classifier לא הצליח לזהות את סוג המסמך."""

class ExtractionError(ShimliBaseException):
    """נזרקת כשסוכן החילוץ נכשל בהוצאת הנתונים."""

class ValidationError(ShimliBaseException):
    """נזרקת כש-validator מצא אי-התאמה לוגית במסמך."""

class LLMConnectionError(ShimliBaseException):
    """נזרקת כשהחיבור ל-Claude API נכשל."""

class AgentProcessingError(ShimliBaseException):
    pass

class UnroutableDocumentError(Exception):
    """
    Raised when a document cannot be routed to any agent.
    Either confidence is below threshold, or doc_type has no handler.
    The pipeline catches this and moves the file to for_manual_review/.
    """
    def __init__(self, doc_type: "DocumentType", file_name: str) -> None:
        self.doc_type  = doc_type
        self.file_name = file_name
        super().__init__(
            f"No handler for '{doc_type.value}' "
            f"(file: {file_name!r}) — routed to manual review."
        )

    def __repr__(self) -> str:
        return (
            f"UnroutableDocumentError("
            f"doc_type={self.doc_type.value!r}, "
            f"file_name={self.file_name!r})"
        )