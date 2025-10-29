import os
import sys
import types

# Ensure backend root is on path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from app.infrastructure.storage.blob_storage_manager import BlobStorageManager


class FakeBlobClient:
    def __init__(self, content=b"ok", exists=True):
        self._content = content
        self._exists = exists
        self._deleted = False

    def upload_blob(self, data, overwrite=True):
        pass

    def download_blob(self):
        class S:
            def __init__(self, b):
                self._b = b

            def readall(self):
                return self._b

        return S(self._content)

    def exists(self):
        return self._exists

    def get_blob_properties(self):
        class P:
            size = 1
            last_modified = __import__('datetime').datetime.utcnow()

        return P()

    def delete_blob(self):
        self._deleted = True


class FakeContainerClient:
    def __init__(self):
        self._blobs = [types.SimpleNamespace(name="a", size=1, last_modified=None,
                                             content_settings=types.SimpleNamespace(content_type="application/pdf"))]

    def list_blobs(self, name_starts_with=None):
        return self._blobs


class FakeBlobService:
    def __init__(self):
        self._clients = {}
        self.url = "https://fake"
        self.account_name = "acc"
        self.credential = types.SimpleNamespace(account_key="key")

    def get_blob_client(self, container, blob):
        self._clients[(container, blob)] = self._clients.get((container, blob), FakeBlobClient())
        return self._clients[(container, blob)]

    def get_container_client(self, container):
        return FakeContainerClient()


def test_blob_storage_manager_list_upload_download_delete(tmp_path, monkeypatch):
    # Patch from_connection_string to return our fake client
    monkeypatch.setattr(
        "app.infrastructure.storage.blob_storage_manager.BlobServiceClient",
        types.SimpleNamespace(from_connection_string=lambda *args, **kwargs: FakeBlobService()),
        raising=False,
    )
    mgr = BlobStorageManager("conn", "cont")
    assert mgr.is_available() is True

    # list
    blobs = mgr.list_blobs()
    assert blobs and blobs[0]["name"] == "a"

    # upload
    f = tmp_path / "x.bin"
    f.write_bytes(b"abc")
    assert mgr.upload_blob(str(f), "p") is True

    # download
    path = mgr.download_to_temp("p")
    assert os.path.exists(path)

    # delete
    assert mgr.delete_blob("p") is True


def test_blob_storage_manager_unavailable():
    mgr = BlobStorageManager("", "cont")
    assert mgr.is_available() is False
    assert mgr.list_blobs() == []
    assert mgr.delete_blob("x") is False
