import json
from pathlib import Path
import pandas as pd
import streamlit as st

from ingest import ingest_directory, ingest_file
from retriever import PolicyRetriever
from generator import generate_grounded_answer, compare_policy_clauses
from audit import log_interaction, record_feedback, load_audit_logs

st.set_page_config(page_title="Policy Compliance Evidence Assistant", layout="wide")

@st.cache_resource
def get_retriever() -> PolicyRetriever:
    retriever = PolicyRetriever()
    if retriever.collection.count() == 0 and Path("sample_policies").exists():
        chunks = ingest_directory(Path("sample_policies"))
        retriever.reset_and_index(chunks)
    return retriever

retriever = get_retriever()

with st.sidebar:
    st.header("Governance & Access Control")
    user_role = st.selectbox("Active User Role (FR-07)", options=["Employee", "HR", "Auditor"], index=0)
    sim_threshold = st.slider("Evidence Similarity Threshold (FR-06)", 0.15, 0.75, 0.35, 0.05)
    st.divider()
    st.subheader("Upload Policy Document (FR-01)")
    uploaded = st.file_uploader("PDF, DOCX, or TXT", type=["pdf", "docx", "txt"])
    if uploaded is not None:
        save_path = Path("sample_policies") / uploaded.name
        save_path.parent.mkdir(parents=True, exist_ok=True)
        save_path.write_bytes(uploaded.getvalue())
        new_chunks = ingest_file(save_path)
        count = retriever.add_chunks(new_chunks)
        st.success(f"Indexed {count} section chunks from {uploaded.name}")
    st.caption(f"Total Indexed Chunks: {retriever.collection.count()}")

st.title("AI-Powered Policy Document Q&A & Compliance Evidence Assistant")

tab_ask, tab_compare, tab_audit, tab_metrics = st.tabs(["Ask Policy Q&A", "Compare Clauses / Versions", "Audit Log & Feedback", "Evaluation Metrics"])

with tab_ask:
    st.subheader("Document-Grounded Policy Q&A (FR-03, FR-04, FR-06)")
    sample_qs = [
        "When must travel expense claims be submitted?",
        "What is the daily meal reimbursement cap for metro cities?",
        "Are travel expense exceptions automatically approved?",
        "What is the severance calculation for involuntary separation?",
        "What are the vendor onboarding requirements?",
    ]
    chosen_sample = st.selectbox("Quick Sample Questions:", ["(Custom Question)"] + sample_qs)
    question = st.text_input("Enter compliance or policy question:", value="" if chosen_sample == "(Custom Question)" else chosen_sample)

    if st.button("Get Grounded Answer", type="primary") and question.strip():
        ret_res = retriever.retrieve(query=question, user_role=user_role, top_k=4, similarity_threshold=sim_threshold, include_superseded=False)
        ans_res = generate_grounded_answer(question, ret_res)
        event_id = log_interaction(user_role, "Ask", question, ret_res["chunks"], ans_res)
        st.session_state["last_ask"] = (event_id, ret_res, ans_res)

    if "last_ask" in st.session_state:
        event_id, ret_res, ans_res = st.session_state["last_ask"]
        for w in ans_res.get("warnings", []):
            st.warning(w)
        if ans_res["abstained"]:
            st.error(ans_res["answer"])
        else:
            st.success(ans_res["answer"])
        if ans_res["citations"]:
            st.markdown("**Verified Citations:**")
            for c in ans_res["citations"]:
                st.markdown(f"- `{c['chunk_id']}` — **{c['label']}**")
        with st.expander("View Retrieved Evidence Passages"):
            if not ret_res["chunks"]:
                st.info("No passages passed the role and similarity filter.")
            for ch in ret_res["chunks"]:
                st.markdown(f"**{ch['metadata']['doc_title']} ({ch['metadata']['version']}, {ch['metadata']['status']}) — {ch['metadata']['section']}** | Similarity: `{ch['score']}`")
                st.write(ch["text"])
                st.divider()
        col1, col2, _ = st.columns([1, 1, 6])
        if col1.button("👍 Accurate", key=f"up_{event_id}"):
            record_feedback(event_id, "thumbs_up")
            st.toast("Recorded positive reviewer feedback.")
        if col2.button("👎 Needs Review", key=f"dn_{event_id}"):
            record_feedback(event_id, "thumbs_down")
            st.toast("Flagged for compliance review.")

with tab_compare:
    st.subheader("Cross-Version & Cross-Policy Clause Comparison (FR-05)")
    comp_topic = st.text_input("Enter clause or policy topic to compare across versions:", value="Travel expense claim submission timeline and meal per diem")
    if st.button("Compare Clauses"):
        comp_ret = retriever.retrieve(query=comp_topic, user_role=user_role, top_k=6, similarity_threshold=0.25, include_superseded=True)
        comp_res = compare_policy_clauses(comp_topic, comp_ret["chunks"])
        log_interaction(user_role, "Compare", comp_topic, comp_ret["chunks"], comp_res)
        st.markdown(comp_res["answer"])

with tab_audit:
    st.subheader("Compliance Audit Trail (FR-08)")
    logs = load_audit_logs(viewer_role=user_role)
    if not logs:
        st.info("No audit entries recorded yet.")
    else:
        for item in logs[:25]:
            with st.expander(f"[{item['timestamp'][:19]}] ({item['user_role']}) {item['mode']}: {item['question']} | Abstained={item['abstained']}"):
                st.write("**Answer:**", item["answer"])
                st.write("**Citations:**", item["citations"])
                st.write("**Warnings:**", item["warnings"])
                st.write("**Reviewer Feedback:**", item["feedback"])
                st.json(item["retrieved_chunks"])

with tab_metrics:
    st.subheader("Automated Benchmark Evaluation Report (FR-09)")
    report_path = Path("evaluation_report.json")
    if report_path.exists():
        report = json.loads(report_path.read_text(encoding="utf-8-sig"))
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Retrieval Hit Rate", f"{report['retrieval_hit_rate']}%")
        m2.metric("Citation Correctness", f"{report['citation_correctness']}%")
        m3.metric("Grounded Accuracy", f"{report['grounded_accuracy']}%")
        m4.metric("Abstention Accuracy", f"{report['abstention_accuracy']}%")
        st.dataframe(pd.DataFrame(report["details"]), use_container_width=True)
    else:
        st.info("Run `python evaluate.py` to generate `evaluation_report.json` and view metrics here.")
