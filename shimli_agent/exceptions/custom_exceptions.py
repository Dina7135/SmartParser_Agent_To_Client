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