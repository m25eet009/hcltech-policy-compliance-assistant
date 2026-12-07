import re
from pathlib import Path
from typing import List, Dict, Any
from pypdf import PdfReader
from docx import Document

def extract_raw_text(file_path: Path) -> str:
    ext = file_path.suffix.lower()
    if ext == ".txt":
        return file_path.read_text(encoding="utf-8", errors="ignore")
    elif ext == ".pdf":
        reader = PdfReader(str(file_path))
        return "\n".join(page.extract_text() or "" for page in reader.pages)
    elif ext == ".docx":
        doc = Document(str(file_path))
        parts = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
        for table in doc.tables:
            for row in table.rows:
                row_text = " | ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
                if row_text:
                    parts.append(row_text)
        return "\n".join(parts)
    raise ValueError(f"Unsupported file format: {ext}")

def parse_header_metadata(raw_text: str, fallback_name: str) -> Dict[str, str]:
    def find_field(pattern: str, default: str) -> str:
        match = re.search(pattern, raw_text, flags=re.IGNORECASE | re.MULTILINE)
        return match.group(1).strip() if match else default

    title = find_field(r"^Title:\s*(.+)$", fallback_name)
    version = find_field(r"^Version:\s*(.+)$", "unknown")
    status = find_field(r"^Status:\s*(.+)$", "Approved" if version != "unknown" else "Unknown")
    effective_date = find_field(r"^Effective Date:\s*(.+)$", "Unknown")
    access_role = find_field(r"^Access Role:\s*(.+)$", "Employee")
    return {
        "doc_title": title,
        "version": version,
        "status": status,
        "effective_date": effective_date,
        "access_role": access_role,
    }

def chunk_by_section(raw_text: str, base_meta: Dict[str, str], source_file: str) -> List[Dict[str, Any]]:
    section_pattern = re.compile(r"(?=^Section\s+\d+[:.\s].*$)", flags=re.IGNORECASE | re.MULTILINE)
    parts = section_pattern.split(raw_text)
    chunks: List[Dict[str, Any]] = []
    slug = re.sub(r"[^a-zA-Z0-9]+", "_", f"{base_meta['doc_title']}_{base_meta['version']}").strip("_").lower()

    sec_counter = 0
    for part in parts:
        lines = [ln.strip() for ln in part.strip().splitlines() if ln.strip()]
        if not lines:
            continue
        if re.match(r"^Section\s+\d+", lines[0], flags=re.IGNORECASE):
            sec_header = lines[0]
            body = " ".join(lines[1:]).strip()
            if not body:
                continue
            sec_counter += 1
            sec_tag = re.sub(r"[^a-zA-Z0-9]+", "_", sec_header.split(":")[0]).lower()
            chunks.append({
                "chunk_id": f"{slug}_{sec_tag}_{sec_counter}",
                "text": f"{sec_header} — {body}",
                "metadata": {**base_meta, "section": sec_header, "source_file": source_file},
            })

    if not chunks:
        cleaned = re.sub(r"^(Title|Version|Status|Effective Date|Access Role):.*$", "", raw_text, flags=re.MULTILINE).strip()
        words = cleaned.split()
        step, size = 70, 90
        for idx, start in enumerate(range(0, max(1, len(words)), step), start=1):
            window = " ".join(words[start:start + size]).strip()
            if window:
                chunks.append({
                    "chunk_id": f"{slug}_part_{idx}",
                    "text": window,
                    "metadata": {**base_meta, "section": f"Part {idx}", "source_file": source_file},
                })
    return chunks

def ingest_file(file_path: Path) -> List[Dict[str, Any]]:
    raw_text = extract_raw_text(file_path)
    meta = parse_header_metadata(raw_text, fallback_name=file_path.stem)
    return chunk_by_section(raw_text, meta, source_file=file_path.name)

def ingest_directory(directory: Path = Path("sample_policies")) -> List[Dict[str, Any]]:
    all_chunks: List[Dict[str, Any]] = []
    for fpath in sorted(directory.iterdir()):
        if fpath.suffix.lower() in {".pdf", ".docx", ".txt"}:
            all_chunks.extend(ingest_file(fpath))
    return all_chunks
