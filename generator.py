import os
import re
from typing import List, Dict, Any, Optional

SYSTEM_PROMPT = """You are a strict Enterprise Policy & Compliance Evidence Assistant.
Rules you MUST follow without exception:
1. Answer ONLY using facts explicitly stated in the PROVIDED CONTEXT CHUNKS below.
2. Do NOT use outside knowledge, assumptions, or extrapolations.
3. Attach an exact citation in square brackets at the end of every factual claim using the exact chunk_id provided, e.g. [travel_expense_policy_v2_section_4_4].
4. If the provided context does not directly answer the question, reply ONLY with:
   ABSTAIN: The supplied policy documents do not contain sufficient evidence to answer this question.
5. Never invent policy rules, timelines, exceptions, or citations.
"""

def _format_context(chunks: List[Dict[str, Any]]) -> str:
    blocks = []
    for c in chunks:
        m = c["metadata"]
        blocks.append(
            f"--- CHUNK_ID: {c['chunk_id']} ---\n"
            f"Document: {m.get('doc_title')} | Version: {m.get('version')} | Status: {m.get('status')} | Effective: {m.get('effective_date')} | Section: {m.get('section')}\n"
            f"Content: {c['text']}"
        )
    return "\n\n".join(blocks)

def _call_llm(prompt: str, system_prompt: str = SYSTEM_PROMPT) -> Optional[str]:
    groq_key = os.getenv("GROQ_API_KEY")
    if groq_key:
        try:
            from groq import Groq
            client = Groq(api_key=groq_key)
            resp = client.chat.completions.create(
                model="llama-3.1-8b-instant",
                temperature=0.0,
                messages=[{"role": "system", "content": system_prompt}, {"role": "user", "content": prompt}],
            )
            return resp.choices[0].message.content.strip()
        except Exception:
            pass

    gemini_key = os.getenv("GEMINI_API_KEY")
    if gemini_key:
        try:
            from google import genai
            client = genai.Client(api_key=gemini_key)
            resp = client.models.generate_content(model="gemini-2.5-flash", contents=f"{system_prompt}\n\n{prompt}")
            return resp.text.strip()
        except Exception:
            pass
    return None

def _extractive_fallback(question: str, chunks: List[Dict[str, Any]]) -> str:
    q_words = {w.lower() for w in re.findall(r"[a-zA-Z0-9]{3,}", question)} - {
        "what", "when", "where", "which", "does", "have", "from", "with", "that", "this", "are", "the", "for", "and"
    }
    top = chunks[0]
    c_words = {w.lower() for w in re.findall(r"[a-zA-Z0-9]{3,}", top["text"])}
    overlap = q_words & c_words

    if len(overlap) < 2 and top["score"] < 0.55:
        return "ABSTAIN: The supplied policy documents do not establish this requirement."

    sentences = re.split(r"(?<=[.!?])\s+", top["text"])
    selected = []
    for s in sentences:
        s_words = {w.lower() for w in re.findall(r"[a-zA-Z0-9]{3,}", s)}
        if len(q_words & s_words) >= 1:
            selected.append(f"{s} [{top['chunk_id']}]")
    if not selected:
        selected = [f"{sentences[0]} [{top['chunk_id']}]"]
    return " ".join(selected)

def verify_citations(answer: str, retrieved_chunks: List[Dict[str, Any]]) -> tuple[bool, List[Dict[str, str]]]:
    valid_map = {c["chunk_id"]: c for c in retrieved_chunks}
    cited_ids = re.findall(r"\[([a-zA-Z0-9_\-]+)\]", answer)
    if not cited_ids:
        return False, []
    resolved: List[Dict[str, str]] = []
    seen = set()
    for cid in cited_ids:
        if cid not in valid_map:
            return False, []
        if cid not in seen:
            seen.add(cid)
            m = valid_map[cid]["metadata"]
            resolved.append({"chunk_id": cid, "label": f"{m.get('doc_title')} ({m.get('version')}) — {m.get('section')}"})
    return True, resolved

def generate_grounded_answer(question: str, retrieval_result: Dict[str, Any]) -> Dict[str, Any]:
    chunks = retrieval_result.get("chunks", [])
    warnings = list(retrieval_result.get("warnings", []))
    if not retrieval_result.get("has_evidence") or not chunks:
        return {"answer": "Abstained: No supporting evidence was found in the policy documents accessible to your role.", "citations": [], "abstained": True, "warnings": warnings}

    context_str = _format_context(chunks)
    prompt = f"PROVIDED CONTEXT CHUNKS:\n{context_str}\n\nUSER QUESTION: {question}\n\nGROUNDED ANSWER WITH CITATIONS:"
    raw_answer = _call_llm(prompt) or _extractive_fallback(question, chunks)

    if raw_answer.upper().startswith("ABSTAIN"):
        return {"answer": raw_answer, "citations": [], "abstained": True, "warnings": warnings}

    is_valid, resolved_citations = verify_citations(raw_answer, chunks)
    if not is_valid:
        warnings.append("Guardrail triggered: Generated response failed citation verification and was blocked.")
        return {"answer": "Abstained: The generated response could not be strictly verified against retrieved policy citations.", "citations": [], "abstained": True, "warnings": warnings}

    readable_answer = raw_answer
    for cit in resolved_citations:
        readable_answer = readable_answer.replace(f"[{cit['chunk_id']}]", f"[{cit['label']}]")
    return {"answer": readable_answer, "citations": resolved_citations, "abstained": False, "warnings": warnings}

def compare_policy_clauses(topic: str, chunks: List[Dict[str, Any]]) -> Dict[str, Any]:
    if len(chunks) < 2:
        return {"answer": "Abstained: At least two matching policy clauses or versions are required for comparison.", "citations": [], "abstained": True, "warnings": ["Insufficient multi-version passages found for comparison."]}

    compare_sys = "You are a Policy Comparison Assistant. Compare ONLY the provided policy excerpts side-by-side. Highlight exact changes in numbers, deadlines, or obligations. Cite every claim using [chunk_id]."
    context_str = _format_context(chunks)
    prompt = f"POLICY EXCERPTS TO COMPARE:\n{context_str}\n\nCOMPARISON TOPIC: {topic}\n\nSTRUCTURED COMPARISON:"
    raw_llm = _call_llm(prompt, system_prompt=compare_sys)
    if raw_llm:
        is_valid, resolved = verify_citations(raw_llm, chunks)
        if is_valid:
            readable = raw_llm
            for cit in resolved:
                readable = readable.replace(f"[{cit['chunk_id']}]", f"[{cit['label']}]")
            return {"answer": readable, "citations": resolved, "abstained": False, "warnings": []}

    lines = [f"### Side-by-Side Policy Comparison for: *{topic}*\n"]
    resolved = []
    for c in chunks[:4]:
        m = c["metadata"]
        label = f"{m.get('doc_title')} ({m.get('version')}, {m.get('status')}) — {m.get('section')}"
        lines.append(f"- **{label}**: {c['text']} [{label}]")
        resolved.append({"chunk_id": c["chunk_id"], "label": label})
    return {"answer": "\n".join(lines), "citations": resolved, "abstained": False, "warnings": []}
