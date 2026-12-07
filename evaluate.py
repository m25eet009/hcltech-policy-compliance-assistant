import json
from pathlib import Path
from ingest import ingest_directory
from retriever import PolicyRetriever
from generator import generate_grounded_answer

def run_evaluation():
    chunks = ingest_directory(Path("sample_policies"))
    retriever = PolicyRetriever()
    retriever.reset_and_index(chunks)

    questions = json.loads(Path("test_questions.json").read_text(encoding="utf-8-sig"))
    details = []
    answerable_total = retrieval_hits = citation_hits = grounded_hits = 0
    unanswerable_total = abstention_hits = 0

    for item in questions:
        ret = retriever.retrieve(query=item["question"], user_role=item["role"], top_k=4, similarity_threshold=0.35, include_superseded=False)
        ans = generate_grounded_answer(item["question"], ret)

        if item["should_abstain"]:
            unanswerable_total += 1
            passed = ans["abstained"] is True
            if passed:
                abstention_hits += 1
            details.append({"id": item["id"], "role": item["role"], "question": item["question"], "type": "Unanswerable / Restricted", "abstained": ans["abstained"], "passed": passed})
        else:
            answerable_total += 1
            top_docs = [c["metadata"]["doc_title"] for c in ret["chunks"]]
            top_vers = [c["metadata"]["version"] for c in ret["chunks"]]
            ret_ok = (item["expected_doc"] in top_docs) and (item["expected_version"] in top_vers)
            cit_ok = len(ans["citations"]) > 0 and any(item["expected_doc"] in c["label"] for c in ans["citations"])
            grd_ok = (not ans["abstained"]) and (item["expected_keyword"].lower() in ans["answer"].lower())
            if ret_ok: retrieval_hits += 1
            if cit_ok: citation_hits += 1
            if grd_ok: grounded_hits += 1
            details.append({"id": item["id"], "role": item["role"], "question": item["question"], "type": "Answerable", "retrieval_ok": ret_ok, "citation_ok": cit_ok, "grounded_ok": grd_ok, "passed": ret_ok and cit_ok and grd_ok})

    report = {
        "total_questions": len(questions),
        "retrieval_hit_rate": round(100 * retrieval_hits / max(1, answerable_total), 1),
        "citation_correctness": round(100 * citation_hits / max(1, answerable_total), 1),
        "grounded_accuracy": round(100 * grounded_hits / max(1, answerable_total), 1),
        "abstention_accuracy": round(100 * abstention_hits / max(1, unanswerable_total), 1),
        "details": details,
    }
    Path("evaluation_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8-sig")
    print(json.dumps({k: v for k, v in report.items() if k != "details"}, indent=2))

if __name__ == "__main__":
    run_evaluation()
