from typing import List, Dict, Any
import chromadb
from chromadb.utils import embedding_functions

ROLE_HIERARCHY = {
    "Employee": ["Employee"],
    "HR": ["Employee", "HR"],
    "Auditor": ["Employee", "HR", "Auditor"],
}

class PolicyRetriever:
    def __init__(self, persist_dir: str = ".chroma_db", collection_name: str = "policy_chunks"):
        self.client = chromadb.PersistentClient(path=persist_dir)
        self.embed_fn = embedding_functions.DefaultEmbeddingFunction()
        self.collection = self.client.get_or_create_collection(
            name=collection_name,
            embedding_function=self.embed_fn,
            metadata={"hnsw:space": "cosine"},
        )

    def reset_and_index(self, chunks: List[Dict[str, Any]]) -> int:
        try:
            self.client.delete_collection(self.collection.name)
        except Exception:
            pass
        self.collection = self.client.get_or_create_collection(
            name=self.collection.name,
            embedding_function=self.embed_fn,
            metadata={"hnsw:space": "cosine"},
        )
        if not chunks:
            return 0
        self.collection.upsert(
            ids=[c["chunk_id"] for c in chunks],
            documents=[c["text"] for c in chunks],
            metadatas=[c["metadata"] for c in chunks],
        )
        return len(chunks)

    def add_chunks(self, chunks: List[Dict[str, Any]]) -> int:
        if not chunks:
            return 0
        self.collection.upsert(
            ids=[c["chunk_id"] for c in chunks],
            documents=[c["text"] for c in chunks],
            metadatas=[c["metadata"] for c in chunks],
        )
        return len(chunks)

    def retrieve(self, query: str, user_role: str = "Employee", top_k: int = 5, similarity_threshold: float = 0.35, include_superseded: bool = False) -> Dict[str, Any]:
        allowed_roles = ROLE_HIERARCHY.get(user_role, ["Employee"])
        total = self.collection.count()
        if total == 0:
            return {"chunks": [], "warnings": ["Index is empty."], "has_evidence": False}

        results = self.collection.query(
            query_texts=[query],
            n_results=min(top_k * 2, total),
            where={"access_role": {"$in": allowed_roles}},
            include=["documents", "metadatas", "distances"],
        )

        raw_matches: List[Dict[str, Any]] = []
        if results and results.get("ids") and results["ids"][0]:
            for cid, doc, meta, dist in zip(results["ids"][0], results["documents"][0], results["metadatas"][0], results["distances"][0]):
                similarity = round(1.0 - float(dist), 4)
                if similarity >= similarity_threshold:
                    raw_matches.append({"chunk_id": cid, "text": doc, "metadata": meta, "score": similarity})

        if not raw_matches:
            return {"chunks": [], "warnings": ["No policy passages exceeded the minimum evidence similarity threshold."], "has_evidence": False}

        warnings: List[str] = []
        titles_with_approved = {m["metadata"]["doc_title"] for m in raw_matches if m["metadata"].get("status", "").lower() == "approved"}

        filtered_chunks: List[Dict[str, Any]] = []
        for match in raw_matches:
            meta = match["metadata"]
            title = meta.get("doc_title", "Unknown")
            version = meta.get("version", "unknown")
            status = meta.get("status", "Unknown")

            if version.lower() == "unknown":
                msg = f"Version warning: '{title}' has an unknown version/effective date."
                if msg not in warnings:
                    warnings.append(msg)

            if status.lower() == "superseded":
                if include_superseded:
                    filtered_chunks.append(match)
                else:
                    if title in titles_with_approved:
                        msg = f"Version conflict handled: Superseded '{title}' ({version}) matched alongside Approved version; prioritizing Approved version."
                        if msg not in warnings:
                            warnings.append(msg)
                    else:
                        msg = f"Caution: Only a Superseded version ({version}) of '{title}' matched."
                        if msg not in warnings:
                            warnings.append(msg)
                        filtered_chunks.append(match)
            else:
                filtered_chunks.append(match)

        final_chunks = filtered_chunks[:top_k]
        return {"chunks": final_chunks, "warnings": warnings, "has_evidence": len(final_chunks) > 0}
