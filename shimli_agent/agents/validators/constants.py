from typing import Final

REEXTRACT_TRIGGERS: Final[list[str]] = [
    "קשה לקריאה",
    "לא ברור",
    "הנחתי",
    "מטושטש",
    "חסר",
    "ייתכן",
    "לא הצלחתי",
]

COMPANY_SUFFIXES: Final[list[str]] = [
    r'בע"מ', r"בעמ", r'בע״מ',
    r"ltd\.", r"ltd", r"llc",
    r"inc\.", r"inc",
]

VAT_MATH_TOLERANCE: Final[float]      = 1.5
ITEMS_SUM_TOLERANCE: Final[float]     = 3.0
MAX_DOCUMENT_AGE_YEARS: Final[int]    = 10
MAX_REASONABLE_QUANTITY: Final[float] = 10_000.0
FUZZY_MATCH_THRESHOLD: Final[float]   = 0.80
WARNING_WEIGHT: Final[float]          = 0.05
FAILED_WEIGHT: Final[float]           = 0.20