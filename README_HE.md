<div align="right" dir="rtl">

# 🏢 SmartParser Agent

### עיבוד חכם של מסמכים עסקיים בעברית לחברות נדל״ן ישראליות

</div>

<div align="center">

[![Python](https://img.shields.io/badge/Python-3.12-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://python.org)
[![Claude AI](https://img.shields.io/badge/Claude-Sonnet_4.6-D4A017?style=for-the-badge&logo=anthropic&logoColor=white)](https://anthropic.com)
[![Anthropic](https://img.shields.io/badge/מופעל_על_ידי-Anthropic-191919?style=for-the-badge&logo=anthropic)](https://anthropic.com)
[![License: MIT](https://img.shields.io/badge/רישיון-MIT-22c55e?style=for-the-badge)](LICENSE)
[![Made with ❤️](https://img.shields.io/badge/נבנה_עם-❤️-ef4444?style=for-the-badge)](#)
[![Status](https://img.shields.io/badge/סטטוס-מוכן_לייצור-22c55e?style=for-the-badge)](#)

<br/>

> **מחליף תהליך ידני של מזכירה בצינור עיבוד חכם מבוסס סוכנים.**  
> נבנה עבור **שינפלד נדל״ן** — מעבד חשבוניות, תעודות משלוח ושטרי זיכוי בעברית אוטומטית.

<br/>

[🚀 התקנה מהירה](#-התקנה) · [📖 איך זה עובד](#-איך-זה-עובד) · [📊 פלט אקסל](#-פלט-אקסל) · [🏗️ ארכיטקטורה](#️-ארכיטקטורה) · [🗺️ מפת-דרכים](#️-מפת-דרכים)

</div>

---

<div dir="rtl">

## 🔥 הבעיה שאנחנו פותרים

כל חברת נדל״ן ישראלית טובעת בנייר. חשבוניות מקבלנים, תעודות משלוח מספקים, חשבוניות זיכוי — עשרות בשבוע, כולן בעברית, רבות בכתב יד או מצולמות בוואטסאפ.

**כך נראה התהליך הישן:**

| שלב | מבצע | זמן |
|-----|-------|-----|
| קבלת מסמך (מייל / וואטסאפ / פקס) | מזכירה | — |
| קריאה ידנית וסיווג | מזכירה | 2–5 דק׳ למסמך |
| הקלדת נתונים לאקסל | מזכירה | 5–10 דק׳ למסמך |
| בדיקה חוזרת ותיקון שגיאות | מזכירה | 2–3 דק׳ למסמך |
| **סה״כ למסמך** | **אדם** | **~15 דקות** |

**15 דקות של קשב אנושי לכל מסמך יחיד** — שגיאות בלתי נמנעות, בלתי ניתן לגדילה, ובזבוז של זמן אדם יקר.

SmartParser Agent **מבטל את כל זה**. זרוק תיקייה עם PDFs ותמונות ← קבל חוברת אקסל עברית מעוצבת ומאומתת תוך שניות. 🎯

---

## ✨ יכולות המערכת

| יכולת | תיאור |
|-------|--------|
| 🤖 **צינור סוכנים מרובים** | סוכן מומחה ייעודי לכל סוג מסמך |
| 🔍 **סיווג אוטומטי** | Claude AI מזהה סוג מסמך עם ציון ביטחון |
| 📄 **עמידות OCR** | מטפל בסריקות נמוכות, תמונות וואטסאפ ועברית בכתב יד |
| 🔄 **לוגיקת ניסיון חוזר חכמה** | ניסיון חוזר אוטומטי עם הקשר שגיאה בכישלון חילוץ |
| ✅ **מנוע אימות** | אימות שדה-שדה עם סף ביטחון |
| 🚦 **ניתוב לסקירה ידנית** | מסמכים עם ביטחון נמוך (< 0.7) נשמרים לסקירת אדם |
| 📊 **פלט אקסל מרשים** | חוברת עברית RTL עם 8 גיליונות, כותרות אמוג׳י והיפר-קישורים |
| 🎨 **עיצוב מותנה** | הדגשות אדום/צהוב לכשלי אימות |
| 🔗 **היפר-קישורי מקור** | כל שורת אקסל מקושרת חזרה ל-PDF המקורי |
| 🏆 **הדגשת שורה אחרונה** | גבול זהב על השורה שנוספה לאחרונה בכל גיליון |
| 📁 **הוספה לא הרסנית** | מוסיף לאקסל קיים מבלי לאבד נתונים קודמים |
| 🖼️ **נרמול תמונות** | JPEG/PNG מומרים אוטומטית ל-PDF לפני עיבוד |

---

## 🧠 איך זה עובד

```mermaid
flowchart TD
    A[📁 Various_documents/\nPDF · JPEG · PNG] --> B[FileService\nהעתקה לתיקיית incoming]
    B --> C[NormalizationService\nתמונה → PDF]
    C --> D[ClassifierAgent\n🤖 Claude Sonnet 4.6\nסיווג מסמך]
    
    D --> E{סוג המסמך?}
    
    E -->|חשבונית מס| F[InvoiceAgent\nחילוץ חשבונית]
    E -->|תעודת משלוח| G[DeliveryNoteAgent\nחילוץ תעודת משלוח]
    E -->|חשבונית זיכוי| H[CreditNoteAgent\nחילוץ זיכוי]
    E -->|חשבונית מרכזת| I[SplitterService\nפיצול + DeliveryNoteAgent]
    
    F --> J[ValidatorAgent\nציון ביטחון]
    G --> J
    H --> J
    I --> J
    
    J -->|ביטחון ≥ 0.7| K[ExcelService\nshimli.xlsx]
    J -->|ביטחון < 0.7| L[📋 for_manual_review/\nהקשר JSON נשמר]
    
    K --> M[✅ חוברת אקסל עברית\n8 גיליונות]

    style A fill:#3b82f6,color:#fff
    style D fill:#d4a017,color:#fff
    style J fill:#8b5cf6,color:#fff
    style K fill:#22c55e,color:#fff
    style L fill:#ef4444,color:#fff
    style M fill:#22c55e,color:#fff
```

### פירוט שלב-אחרי-שלב

1. **📥 קליטה** — `FileService` סורק את `Various_documents/`, מעתיק קבצים תקינים ל-`storage/incoming/`
2. **🖼️ נרמול** — `NormalizationService` ממיר JPEG/PNG ל-PDF באמצעות `img2pdf`
3. **🔍 סיווג** — `ClassifierAgent` שולח את המסמך ל-Claude עם פרומפט `classify.md`, מקבל סוג + ביטחון
4. **🔀 ניתוב** — `AgentRouter` בוחר את הסוכן המתאים על פי התוצאה
5. **🧾 חילוץ נתונים** — הסוכן המומחה (חשבונית / תעודת משלוח / זיכוי) מחלץ את כל השדות
6. **✅ אימות** — `ValidatorAgent` בודק כל שדה, מחשב ציון ביטחון, מפעיל ניסיון חוזר במידת הצורך
7. **📊 יצוא** — `ExcelService` מוסיף את הנתונים המאומתים לחוברת RTL העברית
8. **🏁 פלט** — `output/shimli.xlsx` מעודכן; מסמכים חלשים נשמרים ב-`for_manual_review/`

---

## 📋 סוגי מסמכים נתמכים

| שם עברי | שם אנגלי | סוכן | שדות מרכזיים |
|----------|----------|-------|--------------|
| חשבונית מס | Tax Invoice | `InvoiceAgent` | ספק, תאריך, סכום, מע״מ, פריטים |
| תעודת משלוח | Delivery Note | `DeliveryNoteAgent` | תאריך משלוח, פריטים, כמויות, ספק |
| חשבונית זיכוי | Credit Note | `CreditNoteAgent` | הפניה, סכומים, סיבת הזיכוי |
| חשבונית מרכזת | Consolidated Invoice | `SplitterService` → `DeliveryNoteAgent` | פיצול ועיבוד משלוחים מרובים |

---

## 📊 פלט האקסל

הפלט `shimli.xlsx` הוא חוברת עברית RTL מעוצבת עם **8 גיליונות מומחים**:

| גיליון | אמוג׳י | תיאור | עמודות מרכזיות |
|--------|--------|--------|----------------|
| סיכום | 📊 | סקירת כל המסמכים | סוג, ספק, תאריך, סכום, ביטחון |
| חשבוניות | 🧾 | נתוני חשבוניות מלאים | מס׳ חשבונית, ספק, תאריך, מע״מ, סה״כ |
| פריטי חשבונית | 📦 | שורות פריט לחשבונית | תיאור, כמות, מחיר יחידה, סה״כ |
| תעודות משלוח | 🚛 | נתוני משלוח | מס׳ תעודה, ספק, תאריך, פריטים |
| פריטי משלוח | 📋 | פריטים לתעודה | שם פריט, כמות, יחידה |
| חשבוניות זיכוי | ↩️ | נתוני זיכוי | מס׳ זיכוי, הפניה לחשבונית, סכום |
| פריטי זיכוי | 📋 | שורות פריט לזיכוי | תיאור, סכום זיכוי |
| מרוכזות | 📑 | חשבוניות מרכזות | תקופה, ספק, סה״כ |

### יכולות האקסל

```
✓ RTL — כיוון טקסט עברי מימין לשמאל
✓ כותרות עמודה עם אמוג׳י
✓ צבעי שורות מתחלפים (לבן / כחול בהיר)
✓ הקפאת חלוניות (שורת כותרת נעולה)
✓ סינון אוטומטי על כל העמודות
✓ גבול זהב על השורה שנוספה לאחרונה
✓ הדגשה אדומה לשדות שכשלו באימות
✓ הדגשה צהובה לשדות בביטחון נמוך
✓ היפר-קישורים מכל שורה ל-PDF המקור
✓ הוספה לא הרסנית (לא מדרסת נתונים קודמים)
```

---

## 🏗️ ארכיטקטורה

SmartParser Agent עוקב אחרי **ארכיטקטורת צינור סוכנים מרובים** עם הפרדת אחריות קפדנית.

```
shimli_agent/
├── 🤖 agents/              סוכני AI מומחים
│   ├── base_agent.py       בסיס מופשט — כל הסוכנים יורשים מכאן
│   ├── classifier_agent.py מזהה סוג מסמך עם ציון ביטחון
│   ├── invoice_agent.py    מחלץ שדות חשבונית מס
│   ├── delivery_note_agent.py  מחלץ שדות תעודת משלוח
│   ├── credit_note_agent.py    מחלץ שדות חשבונית זיכוי
│   └── validator_agent.py  מאמת נתונים + ציון ביטחון
│
├── 🔀 pipeline/            שכבת תיאום
│   ├── extraction_pipeline.py  הצינור הראשי — מתאם את כל השלבים
│   └── agent_router.py     מנתב מסמך לסוכן הנכון
│
├── ⚙️ services/            אינטגרציות חיצוניות
│   ├── file_service.py     קלט/פלט קבצים, סריקת תיקיות
│   ├── normalization_service.py  המרת תמונה ל-PDF
│   ├── llm_service.py      נקודת כניסה יחידה לכל קריאות LLM
│   ├── excel_service.py    יצירת חוברת אקסל
│   ├── ocr_service.py      חילוץ טקסט OCR
│   └── splitter_service.py פיצול חשבוניות מרכזות
│
├── 🧩 models/              מודלי נתונים Pydantic
│   ├── invoice_model.py    סכמת InvoiceDocument
│   ├── delivery_note_model.py  סכמת DeliveryNoteDocument
│   ├── credit_note_model.py    סכמת CreditNoteDocument
│   └── classification_result.py  סכמת ClassificationResult
│
├── 📝 prompts/             קבצי פרומפט Claude (Markdown)
│   ├── classify.md         פרומפט סיווג
│   ├── invoice.md          פרומפט חילוץ חשבונית
│   ├── delivery_note.md    פרומפט חילוץ תעודת משלוח
│   └── credit_note.md      פרומפט חילוץ חשבונית זיכוי
│
├── 🔌 providers/           ממשקי ספקי AI
│   └── claude_provider.py  Anthropic Claude עם ניסיון חוזר + backoff
│
├── ✅ validators/          לוגיקת אימות מודולרית
│   ├── invoice.py          כללי אימות לחשבוניות
│   ├── delivery_note.py    כללי אימות לתעודות משלוח
│   ├── credit_note.py      כללי אימות לחשבוניות זיכוי
│   └── common.py           כלי אימות משותפים
│
├── ⚙️ config/
│   └── settings.py         הגדרות סביבה וסף ביטחון
│
├── 📁 storage/
│   ├── incoming/           מסמכים גולמיים אחרי קליטה
│   └── normalized/         PDF לאחר נרמול
│
├── 📊 output/
│   └── shimli.xlsx         חוברת האקסל הסופית
│
├── 🔍 for_manual_review/   מסמכים בביטחון נמוך + הקשר JSON
│
└── 📂 Various_documents/   ← כאן מניחים את קבצי הקלט
```

### עקרונות עיצוב

- **סוכנים טהורים** — מקבלים מסמך + פרומפט, מחזירים מודל. ללא קלט/פלט קבצים, ללא ניתוב.
- **גישה ל-LLM מרוכזת** — כל קריאות Claude עוברות דרך `llm_service.py` בלבד.
- **הצינור מתאם** — הצינור מתאם שלבים; הסוכנים אינם מכירים אחד את השני.
- **אימות מודולרי** — לכל סוג מסמך מאמת משלו, עם שיתוף כלים משותפים.
- **פרומפטים חיצוניים** — כל פרומפטי Claude נמצאים ב-`/prompts` כקבצי Markdown, לא מוטמעים בקוד.

---

## 🚀 התקנה

### דרישות מקדימות

- Python 3.12+
- [מפתח API של Anthropic](https://console.anthropic.com/)

### שלב 1 — שכפול המאגר

```bash
git clone https://github.com/Dina7135/SmartParser_Agent_To_Client.git
cd SmartParser_Agent_To_Client
```

### שלב 2 — יצירת סביבה וירטואלית

```bash
python -m venv .venv
.venv\Scripts\activate        # Windows
# source .venv/bin/activate   # macOS/Linux
```

### שלב 3 — התקנת תלויות

```bash
pip install anthropic openpyxl pypdf img2pdf pydantic python-dotenv
```

### שלב 4 — הגדרת סביבה

צור קובץ `.env` בתוך `shimli_agent/`:

```env
CLAUDE_API_KEY=sk-ant-your-key-here
DEFAULT_PROVIDER=claude
CONFIDENCE_THRESHOLD=0.7
MAX_RETRIES=2
```

### שלב 5 — הוספת מסמכים

הנח את קבצי ה-PDF, JPEG או PNG שלך בתוך:

```
SmartParser_Agent/Various_documents/
```

### שלב 6 — הרצת הצינור

```bash
cd shimli_agent
set PYTHONPATH=.
python test_pipeline2.py
```

---

## 💻 שימוש

### הרצת הצינור

```bash
cd shimli_agent
set PYTHONPATH=.
set CLAUDE_API_KEY=sk-ant-your-key-here
python test_pipeline2.py
```

### דוגמת פלט מסוף

```
🚀 SmartParser Agent מתחיל...
📁 נמצאו 3 מסמכים ב-Various_documents/

[1/3] 📄 invoice_2024_001.pdf
  ✓ נורמל → storage/normalized/
  🔍 מסווג... → חשבונית מס (ביטחון: 0.94)
  🧾 מחלץ שדות חשבונית...
  ✅ אימות עבר (ביטחון: 0.91)
  📊 נכתב ל-shimli.xlsx ← גיליון: חשבוניות [שורה 5]

[2/3] 📸 delivery_whatsapp.jpg
  🖼️  ממיר תמונה → PDF...
  ✓ נורמל → storage/normalized/
  🔍 מסווג... → תעודת משלוח (ביטחון: 0.88)
  🚛 מחלץ שדות תעודת משלוח...
  ✅ אימות עבר (ביטחון: 0.82)
  📊 נכתב ל-shimli.xlsx ← גיליון: תעודות משלוח [שורה 3]

[3/3] 📄 credit_note_scan.pdf
  ✓ נורמל → storage/normalized/
  🔍 מסווג... → חשבונית זיכוי (ביטחון: 0.61)
  ⚠️  ביטחון נמוך (0.61 < 0.70) → מנותב לסקירה ידנית
  📋 נשמר: for_manual_review/c408e4eb_context.json

✅ הצינור הסתיים!
   עובדו:   3 מסמכים
   הצלחה:  2 מסמכים
   לסקירה: 1 מסמך
   פלט:    output/shimli.xlsx
   זמן:    47.3 שניות
```

---

## ⚙️ הגדרות

הגדרות מרכזיות ב-`config/settings.py`:

| הגדרה | ברירת מחדל | תיאור |
|-------|-----------|--------|
| `CONFIDENCE_THRESHOLD` | `0.7` | סף ביטחון מינימלי לאישור אוטומטי |
| `MAX_RETRIES` | `2` | מקסימום ניסיונות חוזרים למסמך |
| `DEFAULT_PROVIDER` | `claude` | בחירת ספק AI |
| `CLAUDE_MODEL` | `claude-sonnet-4-5` | גרסת מודל Claude |
| `INPUT_FOLDER` | `../Various_documents` | תיקיית מסמכי קלט |
| `OUTPUT_FOLDER` | `output/` | תיקיית פלט אקסל |
| `MANUAL_REVIEW_FOLDER` | `for_manual_review/` | תיקיית מסמכים שנכשלו |
| `EXCEL_FILENAME` | `shimli.xlsx` | שם קובץ האקסל הפלט |

---

## 🔌 ארכיטקטורת הספק

כל קריאות ה-LLM מנותבות דרך ממשק ספק יחיד:

```python
# providers/base_provider.py
class BaseProvider(ABC):
    @abstractmethod
    async def complete(self, prompt: str, document_base64: str) -> str:
        ...

# providers/claude_provider.py
class ClaudeProvider(BaseProvider):
    # מממש ניסיון חוזר עם exponential backoff
    # מטפל בהגבלות קצב ושגיאות API
    # מחזיר תגובה כטקסט גולמי
```

זה מאפשר להוסיף OpenAI, Gemini או מודל מקומי בקלות — ללא נגיעה בסוכנים.

---

## 🗺️ מפת דרכים

| תכונה | סטטוס | עדיפות |
|-------|--------|--------|
| 🌐 ממשק Web (Flask/FastAPI) | מתוכנן | גבוהה |
| 📧 עיבוד תיבת דואר נכנס | מתוכנן | גבוהה |
| 📅 אינטגרציה עם Monday.com | מתוכנן | בינונית |
| 🔔 בוט וואטסאפ (Twilio) | מתוכנן | בינונית |
| 📊 לוח בקרה עם אנליטיקה | מתוכנן | בינונית |
| 🏦 פרסור דפי חשבון בנק | מתוכנן | נמוכה |
| 🔄 תמיכה מרובת חברות | מתוכנן | נמוכה |
| 🐳 קונטיינריזציה עם Docker | מתוכנן | בינונית |
| ☁️ פריסה ב-Azure/AWS | מתוכנן | נמוכה |

---

## 🤝 תרומה לפרויקט

תרומות מתקבלות בברכה! אנא עקוב אחרי עקרונות ארכיטקטורת הפרויקט:

1. **Fork** את המאגר
2. **צור** ענף תכונה (`git checkout -b feature/amazing-feature`)
3. **עקוב** אחרי כללי עיצוב הסוכנים ב-`.github/instructions/copilot-instructions.md`
4. **סוכנים חייבים** לרשת מ-`BaseAgent` וללא קלט/פלט קבצים
5. **קריאות LLM** חייבות לעבור דרך `services/llm_service.py` בלבד
6. **פרומפטים** חייבים להיות קבצי `.md` ב-`/prompts`, לא מחרוזות מוטמעות
7. **Commit** את השינויים שלך (`git commit -m 'feat: הוספת תכונה מדהימה'`)
8. **Push** לענף (`git push origin feature/amazing-feature`)
9. **פתח** Pull Request

---

## 📄 רישיון

פרויקט זה מורשה תחת רישיון MIT — ראה קובץ [LICENSE](LICENSE) לפרטים.

---

## 🙏 קרדיטים

<div align="center">

נבנה עם 🧠 **Claude Sonnet 4.6** מאת [Anthropic](https://anthropic.com)

פותח עבור **שינפלד נדל״ן**

---

*SmartParser Agent — כי למזכירה שלך מגיע לעשות דברים חשובים יותר.*

</div>

</div>
