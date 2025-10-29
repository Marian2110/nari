import os
import sys

# Ensure backend root is on path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from app.application.services.document_processing_service import DocumentProcessingService


def _svc_with_fakes():
    svc = object.__new__(DocumentProcessingService)
    return svc


def test_add_document_to_vector_store_happy(monkeypatch, tmp_path):
    svc = _svc_with_fakes()

    # fake process_document
    monkeypatch.setattr(svc, 'process_document', lambda p: [
        {"page_content": "A",
         "metadata": {"source": os.path.basename(p), "content_type": "text", "has_tables": False, "has_formulas": False,
                      "pages": [1]}},
        {"page_content": "B",
         "metadata": {"source": os.path.basename(p), "content_type": "text", "has_tables": False, "has_formulas": False,
                      "pages": [2]}}
    ])

    # fake embeddings
    class Emb:
        def embed_documents(self, texts):
            return [[0.1, 0.2] for _ in texts]

    svc._embeddings = Emb()

    # fake vector store
    added = {}

    class VS:
        def add_documents(self, docs, embs):
            added['docs'] = docs;
            added['embs'] = embs

    svc._vector_store = VS()

    f = tmp_path / "doc.pdf"
    f.write_bytes(b"x")

    stats = svc.add_document_to_vector_store(str(f))
    assert stats['chunks_created'] == 2
    assert 'docs' in added and len(added['docs']) == 2


def test_process_blob_happy(monkeypatch, tmp_path):
    svc = _svc_with_fakes()

    # Patch BlobStorageManager used inside module
    import app.application.services.document_processing_service as mod
    class BM:
        def __init__(self, conn, cont):
            self.conn = conn;
            self.cont = cont

        def is_available(self): return True

        def download_to_temp(self, blob):
            p = tmp_path / "blob.pdf"
            p.write_bytes(b"z")
            return str(p)

    monkeypatch.setattr(mod, 'BlobStorageManager', BM)

    # patch add_document_to_vector_store to avoid heavy logic
    monkeypatch.setattr(svc, 'add_document_to_vector_store',
                        lambda p: {"file_name": os.path.basename(p), "chunks_created": 1})

    out = svc.process_blob("originals/a.pdf")
    assert out['blob_name'] == "originals/a.pdf" and out['chunks_created'] == 1
