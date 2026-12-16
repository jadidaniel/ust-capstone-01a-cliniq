"""Policy PDFs -> ChromaDB. Each search is filtered to one payer the user may see.

The embedding is a local word-hashing one, so nothing is downloaded or sent out.
"""
import chromadb
from chromadb.api.types import EmbeddingFunction
from sklearn.feature_extraction.text import HashingVectorizer

from app.config import VAR, policies
from app.guardrails import rag_rails, sandbox

_vec = HashingVectorizer(n_features=384, alternate_sign=False, stop_words="english")


class LocalEmbedding(EmbeddingFunction):
    def __init__(self):
        pass

    def __call__(self, input):
        return [row.astype("float32") for row in _vec.transform(input).toarray()]

    @staticmethod
    def name():
        return "cliniq-hashing"

    def get_config(self):
        return {}

    @staticmethod
    def build_from_config(config):
        return LocalEmbedding()


def make_pdfs():
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate

    style = getSampleStyleSheet()
    out = []
    for payer, data in policies().items():
        path, story = VAR / f"{payer}_policy.pdf", []
        for cpt, p in data["policies"].items():
            lines = [f"FICTIONAL DEMO POLICY. {data['name']}.", f"{p['title']} (CPT {cpt}).",
                     "Covered diagnosis codes: " + ", ".join(p["codes"]) + ".",
                     "Required documents: " + ", ".join(p["docs"]) + "."]
            if p["min_weeks"]:
                lines.append(f"At least {p['min_weeks']} weeks of non-surgical treatment are required.")
            if "xray_report" in p["docs"]:
                lines.append("The X-ray side must match the side in the diagnosis code.")
            story += [Paragraph(x, style["Normal"]) for x in lines] + [PageBreak()]
        SimpleDocTemplate(str(path)).build(story[:-1])
        out.append((payer, path, list(data["policies"])))
    return out


_collection = None


def collection():
    global _collection
    if _collection is None:
        client = chromadb.EphemeralClient(settings=chromadb.Settings(anonymized_telemetry=False))
        col = client.get_or_create_collection("policies", embedding_function=LocalEmbedding())
        for payer, path, cpts in make_pdfs():
            for page, (cpt, text) in enumerate(zip(cpts, sandbox.parse_pdf(path)), 1):
                col.upsert(ids=[f"{payer}-{page}"], documents=[text],
                           metadatas=[{"payer": payer, "cpt": cpt, "cite": f"[{payer}#{page}]"}])
        _collection = col
    return _collection


def search(user, payer, query, k=2):
    rag_rails.allowed_payer(user, payer)
    got = collection().query(query_texts=[query], n_results=k, where={"payer": payer})
    return [{"cite": m["cite"], "cpt": m["cpt"], "text": d} for d, m in zip(got["documents"][0], got["metadatas"][0])]
