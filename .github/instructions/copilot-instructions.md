# Shimli Agent – Copilot Instructions

## Project Overview

This project is an AI-based document processing system that analyzes business documents and extracts structured data using specialized agents.

The system follows an **Agent-Based Architecture** with a centralized pipeline.

### Main Goals

* Detect document type automatically
* Route document to the correct agent
* Extract structured information
* Export results into structured outputs (Excel)

---

## Architecture Principles

### 1. Separation of Concerns

Each layer has a single responsibility:

* **pipeline/** → orchestration logic only
* **agents/** → document intelligence and extraction logic
* **services/** → integrations and external operations
* **providers/** → external AI providers implementation
* **models/** → structured data schemas
* **prompts/** → LLM prompts (markdown only)
* **exceptions/** → domain error definitions

Agents MUST NOT directly access files, Excel, or providers.

---

### 2. Agent Design Rules

All agents MUST inherit from `BaseAgent`.

Each agent:

* receives a document (image/PDF as base64) and a tailored prompt
* loads its prompt from `/prompts`
* calls the LLM service
* returns a structured model object

Agents MUST NOT:

* read files
* perform routing
* contain orchestration logic
* call providers directly

Agents are responsible only for document understanding and extraction.

---

### 3. Pipeline Responsibilities

The pipeline is responsible for:

1. Loading files
2. Extracting text (OCR if needed)
3. Running the classifier agent
4. Routing to the correct agent
5. Handling errors and logging
6. Returning structured output

Pipeline MUST NOT contain extraction intelligence.

---

### 4. LLM Usage Rules

LLM access is allowed ONLY through:

```
services/llm_service.py
```

Rules:

* Agents NEVER call providers directly
* Providers are replaceable implementations
* LLM logic must remain abstracted behind services

---

### 5. Prompt Handling

Prompts are stored as `.md` files.

Rules:

* Never hardcode prompts inside Python files
* Always load prompts via `prompt_loader`
* Prompts contain instructions only (no business logic)
* Prompt loading must be centralized

---

### 6. Models

Models represent structured outputs.

Rules:

* Use typed models instead of dictionaries
* Models must define explicit schemas
* Models are the contract between agents and pipeline

Examples:

* InvoiceModel
* CreditNoteModel
* DeliveryNoteModel

---

## Coding Guidelines

* Prefer small focused classes
* Avoid large functions
* Use dependency injection
* Keep agents deterministic
* Add logging for all pipeline steps
* Write readable and maintainable code
* Follow existing architecture strictly

---

### Error Handling

* All significant errors MUST use custom exceptions defined in `exceptions/custom_exceptions.py`.
* DO NOT raise generic `Exception`.
* Agents should raise domain-specific exceptions.
* Pipeline is responsible for catching, logging, and handling errors.
* Errors must be explicit and meaningful.

---

### Pydantic Validation

* All models in `/models` MUST use Pydantic.
* Every field MUST include a `Field(description="...")`.
* Field descriptions must clearly explain semantic meaning for LLM understanding.
* Avoid ambiguous or generic field names.
* Models must validate structured LLM outputs.

Example:

```
total_amount: float = Field(
    description="Final invoice total including VAT"
)
```

---

### Type Hinting

* All functions MUST include full type hints.
* Return types are mandatory.
* Agents must return typed model objects, NOT dictionaries.
* Public methods must always declare input and output types.

Example:

```
def process(self, text: str) -> InvoiceModel:
```

---

## When Generating Code (Copilot Behavior)

Copilot SHOULD:

✅ Follow existing folder structure
✅ Extend architecture instead of bypassing it
✅ Create new agents using BaseAgent
✅ Keep prompts external
✅ Use services instead of direct implementations
✅ Use typed models
✅ Add logging where appropriate

Copilot MUST NOT:

❌ Add business logic to `main.py`
❌ Hardcode prompts
❌ Call LLM providers directly
❌ Mix pipeline and agent responsibilities
❌ Return dictionaries instead of models

---

## Naming Conventions

Files:

* snake_case

Classes:

* PascalCase

Agents:

* `<document_type>_agent.py`

Models:

* `<document_type>_model.py`

Services:

* `<domain>_service.py`

Providers:

* `<provider>_provider.py`

---

## Future Expansion Expectations

The system should support:

* Adding new document agents with minimal changes
* Switching LLM providers without agent modification
* Parallel pipeline execution
* Additional output formats
* Scalable document processing

All generated code must be extensible and architecture-aligned.

### Code Quality Rules

* All code must be modular and reusable.
* Avoid code duplication; extract repeated logic into functions or services.
* Do not write comments that state the obvious or repeat what the code expresses itself.
* Ensure all generated code is clean, concise, and follows architecture patterns.
