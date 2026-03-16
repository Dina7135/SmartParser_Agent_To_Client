<div align="center">

# 🏢 SmartParser Agent

### Intelligent Hebrew Business Document Processing for Israeli Real Estate

[![Python](https://img.shields.io/badge/Python-3.12-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://python.org)
[![Claude AI](https://img.shields.io/badge/Claude-Sonnet_4.6-D4A017?style=for-the-badge&logo=anthropic&logoColor=white)](https://anthropic.com)
[![Anthropic](https://img.shields.io/badge/Powered_by-Anthropic-191919?style=for-the-badge&logo=anthropic)](https://anthropic.com)
[![License: MIT](https://img.shields.io/badge/License-MIT-22c55e?style=for-the-badge)](LICENSE)
[![Made with ❤️](https://img.shields.io/badge/Made_with-❤️-ef4444?style=for-the-badge)](#)
[![Status](https://img.shields.io/badge/Status-Production_Ready-22c55e?style=for-the-badge)](#)

<br/>

> **Replacing a manual secretary workflow with an AI-powered multi-agent pipeline.**  
> Built for **שינפלד נדל״ן** (Shinfeld Real Estate) — processing Hebrew invoices, delivery notes & credit notes automatically.

<br/>

[🚀 Quick Start](#-installation) · [📖 How It Works](#-how-it-works) · [📊 Excel Output](#-excel-output) · [🏗️ Architecture](#️-architecture) · [🗺️ Roadmap](#️-roadmap)

</div>

---

## 🔥 The Problem We Solve

Every Israeli real estate company drowns in paper. Invoices from contractors, delivery notes from suppliers, credit notes — dozens per week, all in Hebrew, many handwritten or photographed on WhatsApp.

**The old workflow looked like this:**

| Step | Who | Time |
|------|-----|------|
| Receive document (email/WhatsApp/fax) | Secretary | — |
| Manually read & classify | Secretary | 2–5 min/doc |
| Type data into Excel | Secretary | 5–10 min/doc |
| Fix typos and re-check | Secretary | 2–3 min/doc |
| **Total per document** | **Human** | **~15 min** |

**That's 15 minutes of human attention for every single document** — prone to errors, impossible to scale, and a waste of a skilled person's time.

SmartParser Agent **eliminates this entirely**. Drop a folder of PDFs and photos → get a polished, validated Hebrew Excel workbook in seconds. 🎯

---

## ✨ Features

| Feature | Description |
|---------|-------------|
| 🤖 **Multi-Agent AI Pipeline** | Dedicated specialist agents per document type |
| 🔍 **Auto Classification** | Claude AI identifies document type with confidence scoring |
| 📄 **OCR Resilience** | Handles low-quality scans, WhatsApp photos & handwritten Hebrew |
| 🔄 **Smart Retry Logic** | Auto-retry with error context on extraction failures |
| ✅ **Validation Engine** | Field-by-field validation with confidence thresholds |
| 🚦 **Manual Review Routing** | Low-confidence docs (< 0.7) saved for human review |
| 📊 **Beautiful Excel Output** | RTL Hebrew workbook with 8 sheets, emoji headers & hyperlinks |
| 🎨 **Conditional Formatting** | Red/yellow highlights for validation failures |
| 🔗 **Source Hyperlinks** | Every Excel row links back to the original PDF |
| 🏆 **Gold Border Highlight** | Last-added row visually marked in every sheet |
| 📁 **Non-Destructive Append** | Adds to existing Excel without overwriting previous data |
| 🖼️ **Image Normalization** | JPEG/PNG auto-converted to PDF before processing |

---

## 🧠 How It Works

```mermaid
flowchart TD
    A[📁 Various_documents/\nPDF · JPEG · PNG] --> B[FileService\nCopy to incoming/]
    B --> C[NormalizationService\nImage → PDF]
    C --> D[ClassifierAgent\n🤖 Claude Sonnet 4.6]
    
    D --> E{Document Type?}
    
    E -->|חשבונית מס| F[InvoiceAgent]
    E -->|תעודת משלוח| G[DeliveryNoteAgent]
    E -->|חשבונית זיכוי| H[CreditNoteAgent]
    E -->|חשבונית מרכזת| I[SplitterService\n+ DeliveryNoteAgent]
    
    F --> J[ValidatorAgent\nConfidence Scoring]
    G --> J
    H --> J
    I --> J
    
    J -->|confidence ≥ 0.7| K[ExcelService\nshimli.xlsx]
    J -->|confidence < 0.7| L[📋 for_manual_review/\nJSON context saved]
    
    K --> M[✅ 8-Sheet Hebrew\nExcel Workbook]

    style A fill:#3b82f6,color:#fff
    style D fill:#d4a017,color:#fff
    style J fill:#8b5cf6,color:#fff
    style K fill:#22c55e,color:#fff
    style L fill:#ef4444,color:#fff
    style M fill:#22c55e,color:#fff
```

### Step-by-Step Breakdown

1. **📥 Ingestion** — `FileService` scans `Various_documents/`, copies all valid files to `storage/incoming/`
2. **🖼️ Normalization** — `NormalizationService` converts JPEG/PNG → PDF using `img2pdf`
3. **🔍 Classification** — `ClassifierAgent` sends the document to Claude with `classify.md` prompt, receives document type + confidence
4. **🔀 Routing** — `AgentRouter` selects the correct specialist agent based on classification
5. **🧾 Extraction** — The specialist agent (Invoice/DeliveryNote/CreditNote) extracts all structured fields
6. **✅ Validation** — `ValidatorAgent` checks every field, calculates confidence score, triggers retry if needed
7. **📊 Export** — `ExcelService` appends the validated data to the Hebrew RTL workbook
8. **🏁 Output** — `output/shimli.xlsx` updated, low-confidence docs saved to `for_manual_review/`

---

## 📋 Supported Document Types

| Hebrew Name | English Name | Agent | Key Fields |
|-------------|--------------|-------|------------|
| חשבונית מס | Tax Invoice | `InvoiceAgent` | Supplier, date, total, VAT, line items |
| תעודת משלוח | Delivery Note | `DeliveryNoteAgent` | Delivery date, items, quantities, supplier |
| חשבונית זיכוי | Credit Note | `CreditNoteAgent` | Credit reference, amounts, reason |
| חשבונית מרכזת | Consolidated Invoice | `SplitterService` → `DeliveryNoteAgent` | Split + process multiple deliveries |

---

## 📊 Excel Output

The output `shimli.xlsx` is a fully formatted Hebrew RTL workbook with **8 specialist sheets**:

| Sheet | Emoji | Description | Key Columns |
|-------|-------|-------------|-------------|
| Summary | 📊 | All documents overview | Type, supplier, date, total, confidence |
| Invoices | 🧾 | Full invoice data | Invoice #, supplier, date, VAT, total |
| Invoice Items | 📦 | Line items per invoice | Description, qty, unit price, total |
| Delivery Notes | 🚛 | Delivery data | Delivery #, supplier, date, items |
| Delivery Items | 📋 | Items per delivery | Item name, qty, unit |
| Credit Notes | ↩️ | Credit note data | Credit #, reference invoice, amount |
| Credit Items | 📋 | Credit line items | Description, credit amount |
| Consolidated | 📑 | Consolidated invoices | Period, supplier, totals |

### Excel Features

```
✓ RTL (Right-to-Left) Hebrew text direction
✓ Emoji column headers
✓ Alternating row colors (white / light blue)
✓ Freeze panes (header row locked)
✓ Auto-filter on all columns
✓ Gold border on last-added row
✓ Red highlighting for failed validation fields
✓ Yellow highlighting for low-confidence fields
✓ Hyperlinks from every row to source PDF
✓ Non-destructive append (never overwrites)
```

---

## 🏗️ Architecture

SmartParser Agent follows a **strict multi-agent pipeline architecture** with clear separation of concerns.

```
shimli_agent/
├── 🤖 agents/              Specialist AI agents
│   ├── base_agent.py       Abstract base — all agents inherit from here
│   ├── classifier_agent.py Detects document type with confidence
│   ├── invoice_agent.py    Extracts חשבונית מס fields
│   ├── delivery_note_agent.py  Extracts תעודת משלוח fields
│   ├── credit_note_agent.py    Extracts חשבונית זיכוי fields
│   └── validator_agent.py  Validates extracted data + confidence scoring
│
├── 🔀 pipeline/            Orchestration layer
│   ├── extraction_pipeline.py  Main pipeline — coordinates all steps
│   └── agent_router.py     Routes document to correct agent
│
├── ⚙️ services/            External integrations
│   ├── file_service.py     File I/O, folder scanning
│   ├── normalization_service.py  Image → PDF conversion
│   ├── llm_service.py      Single entry point for all LLM calls
│   ├── excel_service.py    Excel workbook generation
│   ├── ocr_service.py      OCR text extraction
│   └── splitter_service.py Splits consolidated invoices
│
├── 🧩 models/              Pydantic data models
│   ├── invoice_model.py    InvoiceDocument schema
│   ├── delivery_note_model.py  DeliveryNoteDocument schema
│   ├── credit_note_model.py    CreditNoteDocument schema
│   └── classification_result.py  ClassificationResult schema
│
├── 📝 prompts/             Claude prompt files (Markdown)
│   ├── classify.md         Classification prompt
│   ├── invoice.md          Invoice extraction prompt
│   ├── delivery_note.md    Delivery note extraction prompt
│   └── credit_note.md      Credit note extraction prompt
│
├── 🔌 providers/           AI provider implementations
│   └── claude_provider.py  Anthropic Claude with retry + backoff
│
├── ✅ validators/          Modular validation logic
│   ├── invoice.py          Invoice-specific validation rules
│   ├── delivery_note.py    Delivery note validation rules
│   ├── credit_note.py      Credit note validation rules
│   └── common.py           Shared validation utilities
│
├── ⚙️ config/
│   └── settings.py         Environment config & thresholds
│
├── 📁 storage/
│   ├── incoming/           Raw documents after ingestion
│   └── normalized/         PDFs after normalization
│
├── 📊 output/
│   └── shimli.xlsx         Final Excel workbook
│
├── 🔍 for_manual_review/   Low-confidence documents + JSON context
│
└── 📂 Various_documents/   ← DROP INPUT FILES HERE
```

### Design Principles

- **Agents are pure** — they receive a document + prompt, return a model. No file I/O, no routing.
- **LLM access is centralized** — all Claude calls go through `llm_service.py` only.
- **Pipeline orchestrates** — the pipeline coordinates steps; agents don't know about each other.
- **Validation is modular** — each document type has its own validator, sharing common utilities.
- **Prompts are external** — all Claude prompts live in `/prompts` as Markdown files, not hardcoded.

---

## 🚀 Installation

### Prerequisites

- Python 3.12+
- An [Anthropic API key](https://console.anthropic.com/)

### Step 1 — Clone the repository

```bash
git clone https://github.com/Dina7135/SmartParser_Agent_To_Client.git
cd SmartParser_Agent_To_Client
```

### Step 2 — Create a virtual environment

```bash
python -m venv .venv
.venv\Scripts\activate        # Windows
# source .venv/bin/activate   # macOS/Linux
```

### Step 3 — Install dependencies

```bash
pip install anthropic openpyxl pypdf img2pdf pydantic python-dotenv
```

### Step 4 — Configure environment

Create a `.env` file in `shimli_agent/`:

```env
CLAUDE_API_KEY=sk-ant-your-key-here
DEFAULT_PROVIDER=claude
CONFIDENCE_THRESHOLD=0.7
MAX_RETRIES=2
```

### Step 5 — Add your documents

Drop your PDF, JPEG, or PNG files into:

```
SmartParser_Agent/Various_documents/
```

### Step 6 — Run the pipeline

```bash
cd shimli_agent
set PYTHONPATH=.
python test_pipeline2.py
```

---

## 💻 Usage

### Running the pipeline

```bash
cd shimli_agent
set PYTHONPATH=.
set CLAUDE_API_KEY=sk-ant-your-key-here
python test_pipeline2.py
```

### Example terminal output

```
🚀 SmartParser Agent starting...
📁 Found 3 documents in Various_documents/

[1/3] 📄 invoice_2024_001.pdf
  ✓ Normalized → storage/normalized/
  🔍 Classifying... → חשבונית מס (confidence: 0.94)
  🧾 Extracting invoice fields...
  ✅ Validation passed (confidence: 0.91)
  📊 Written to shimli.xlsx → Sheet: Invoices [row 5]

[2/3] 📸 delivery_whatsapp.jpg
  🖼️  Converting image → PDF...
  ✓ Normalized → storage/normalized/
  🔍 Classifying... → תעודת משלוח (confidence: 0.88)
  🚛 Extracting delivery note fields...
  ✅ Validation passed (confidence: 0.82)
  📊 Written to shimli.xlsx → Sheet: Delivery Notes [row 3]

[3/3] 📄 credit_note_scan.pdf
  ✓ Normalized → storage/normalized/
  🔍 Classifying... → חשבונית זיכוי (confidence: 0.61)
  ⚠️  Low confidence (0.61 < 0.70) → routing to manual review
  📋 Saved: for_manual_review/c408e4eb_context.json

✅ Pipeline complete!
   Processed: 3 documents
   Success:   2 documents
   Review:    1 document
   Output:    output/shimli.xlsx
   Time:      47.3 seconds
```

---

## ⚙️ Configuration

Key settings in `config/settings.py`:

| Setting | Default | Description |
|---------|---------|-------------|
| `CONFIDENCE_THRESHOLD` | `0.7` | Minimum confidence to auto-accept |
| `MAX_RETRIES` | `2` | Max retry attempts per document |
| `DEFAULT_PROVIDER` | `claude` | AI provider selection |
| `CLAUDE_MODEL` | `claude-sonnet-4-5` | Claude model version |
| `INPUT_FOLDER` | `../Various_documents` | Source document folder |
| `OUTPUT_FOLDER` | `output/` | Excel output folder |
| `MANUAL_REVIEW_FOLDER` | `for_manual_review/` | Failed documents folder |
| `EXCEL_FILENAME` | `shimli.xlsx` | Output Excel filename |

---

## 🔌 Provider Architecture

All LLM calls are routed through a single provider interface:

```python
# providers/base_provider.py
class BaseProvider(ABC):
    @abstractmethod
    async def complete(self, prompt: str, document_base64: str) -> str:
        ...

# providers/claude_provider.py  
class ClaudeProvider(BaseProvider):
    # Implements exponential backoff retry
    # Handles rate limits and API errors
    # Returns raw text response
```

This makes it trivial to add OpenAI, Gemini, or a local model without touching agents.

---

## 🗺️ Roadmap

| Feature | Status | Priority |
|---------|--------|----------|
| 🌐 Web UI (Flask/FastAPI) | Planned | High |
| 📧 Email inbox processing | Planned | High |
| 📅 Monday.com integration | Planned | Medium |
| 🔔 WhatsApp Bot (Twilio) | Planned | Medium |
| 📊 Dashboard with analytics | Planned | Medium |
| 🏦 Bank statement parsing | Planned | Low |
| 🔄 Multi-company support | Planned | Low |
| 🐳 Docker containerization | Planned | Medium |
| ☁️ Azure/AWS deployment | Planned | Low |

---

## 🤝 Contributing

Contributions are welcome! Please follow the project's architecture principles:

1. **Fork** the repository
2. **Create** a feature branch (`git checkout -b feature/amazing-feature`)
3. **Follow** the agent design rules in `.github/instructions/copilot-instructions.md`
4. **Agents must** inherit from `BaseAgent` and contain no file I/O
5. **LLM calls** must go through `services/llm_service.py` only
6. **Prompts** must be `.md` files in `/prompts`, not hardcoded strings
7. **Commit** your changes (`git commit -m 'feat: add amazing feature'`)
8. **Push** to the branch (`git push origin feature/amazing-feature`)
9. **Open** a Pull Request

---

## 📄 License

This project is licensed under the MIT License — see the [LICENSE](LICENSE) file for details.

---

## 🙏 Credits

<div align="center">

Built with 🧠 **Claude Sonnet 4.6** by [Anthropic](https://anthropic.com)

Developed for **שינפלד נדל״ן** (Shinfeld Real Estate)

---

*SmartParser Agent — because your secretary deserves better things to do.*

</div>
