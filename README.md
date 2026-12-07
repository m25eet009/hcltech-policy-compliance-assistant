# AI-Powered Policy Document Q&A & Compliance Evidence Assistant

Enterprise compliance and policy evidence assistant built for **Use Case 2**, supporting multi-format ingestion (`PDF`, `DOCX`, `TXT`), metadata-aware semantic retrieval, role-based access control (`Employee`, `HR`, `Auditor`), strict citation verification, abstention guardrails, clause comparison, JSONL audit trails, and automated evaluation (`FR-01` through `FR-09`).

## Architecture & Module Division

| Module | Owner | Functional Requirements | Responsibility |
| :--- | :--- | :--- | :--- |
| `scripts/make_sample_docs.py` & `ingest.py` | **P1** (Data & Ingestion) | `FR-01`, `FR-02` | Generates synthetic multi-version policies (`PDF`, `DOCX`, `TXT`), extracts metadata (`doc_title`, `version`, `status`, `effective_date`, `access_role`), and chunks by section with a sliding-window fallback for unstructured documents. |
| `retriever.py` | **P2** (Retrieval & Index) | `FR-02`, `FR-03`, `FR-07` | Manages persistent ChromaDB cosine vector index (`all-MiniLM-L6-v2` ONNX embeddings), hierarchical role filtering (`Employee` $\subset$ `HR` $\subset$ `Auditor`), similarity thresholding, and superseded-version conflict detection. |
| `generator.py` | **P3** (Generation & Guardrails) | `FR-04`, `FR-05`, `FR-06` | Enforces strict context-only prompting (Groq/Gemini LLM with deterministic extractive fallback), regex bracket-citation verification (`verify_citations`), abstention on weak/missing evidence, and side-by-side clause comparison. |
| `audit.py`, `app.py`, `evaluate.py` | **P4** (UI, Audit & Eval) | `FR-06`, `FR-08`, `FR-09` | Logs tamper-evident JSONL audit trails with role-scoped visibility and reviewer feedback, powers the 4-tab Streamlit UI, and runs the 12-question automated evaluation suite (`test_questions.json`). |

## Quickstart Setup

```bash
# 1. Create and activate virtual environment
python -m venv venv
# Windows PowerShell:
.\venv\Scripts\Activate.ps1

# 2. Install dependencies
pip install -r requirements.txt

# 3. Generate synthetic policy corpus & run benchmark evaluation
python scripts/make_sample_docs.py
python evaluate.py

# 4. Launch Streamlit application
streamlit run app.py
