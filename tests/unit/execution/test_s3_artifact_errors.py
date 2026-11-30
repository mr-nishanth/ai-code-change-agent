"""S3 artifact store error mapping without a network: botocore `Stubber` for service errors Floci
does not produce on demand, and a client that raises botocore's own transport errors."""

import asyncio
import uuid
from typing import Any

import pytest
from botocore.exceptions import (  # type: ignore[import-untyped]
    ClientError,
    EndpointConnectionError,
    ReadTimeoutError,
)
from botocore.stub import Stubber  # type: ignore[import-untyped]

from ai_code_change_agent.application.artifacts.errors import (
    ArtifactIntegrityError,
    ArtifactNotFoundError,
    ArtifactStorageError,
    ArtifactTooLargeError,
)
from ai_code_change_agent.application.artifacts.models import ArtifactKind, ArtifactScope
from ai_code_change_agent.core.config import Settings
from ai_code_change_agent.execution.s3_artifacts import (
    STORAGE_UNAVAILABLE,
    S3ArtifactStore,
    S3StorageError,
)
from ai_code_change_agent.integrations.aws import AwsClients
from ai_code_change_agent.integrations.aws.s3 import S3Unavailable

SCOPE = ArtifactScope(uuid.uuid4(), uuid.uuid4())
ARTIFACT = f"art_{uuid.uuid4().hex}"
SECRET_DETAIL = "arn:aws:iam::123456789012:user/someone RequestId=ABC123 bucket=private-bucket"


@pytest.fixture
def s3() -> Any:
    settings = Settings(
        _env_file=None, app_env="test", ACCA_AWS_ENDPOINT_URL="http://127.0.0.1:4566"
    )
    return AwsClients(settings).s3


def _assert_fixed(error: BaseException, code: str) -> None:
    assert isinstance(error, S3StorageError) and str(error) == STORAGE_UNAVAILABLE
    assert error.aws_code == code
    assert error.__cause__ is None and error.__suppress_context__
    assert "private-bucket" not in repr(error) and "RequestId" not in repr(error)


@pytest.mark.parametrize("code", ["AccessDenied", "SlowDown", "InternalError"])
async def test_service_errors_become_a_fixed_storage_error(s3: Any, code: str) -> None:
    store = S3ArtifactStore(s3, "private-bucket")
    with Stubber(s3) as stub:
        stub.add_client_error("put_object", service_error_code=code, service_message=SECRET_DETAIL)
        stub.add_client_error("get_object", service_error_code=code, service_message=SECRET_DETAIL)
        stub.add_client_error(
            "list_objects_v2", service_error_code=code, service_message=SECRET_DETAIL
        )
        for call in (
            lambda: store.put(SCOPE, ArtifactKind.IMPLEMENTATION_PLAN, b"x"),
            lambda: store.meta(SCOPE, ARTIFACT),
            lambda: store.list(SCOPE),
        ):
            with pytest.raises(ArtifactStorageError) as caught:
                await call()
            _assert_fixed(caught.value, code)


async def test_a_missing_key_is_not_found_and_a_concurrent_conditional_write_is_refused(
    s3: Any,
) -> None:
    store = S3ArtifactStore(s3, "private-bucket")
    with Stubber(s3) as stub:
        stub.add_client_error("get_object", service_error_code="NoSuchKey", http_status_code=404)
        stub.add_client_error(
            "put_object", service_error_code="ConditionalRequestConflict", http_status_code=409
        )
        with pytest.raises(ArtifactNotFoundError):
            await store.meta(SCOPE, ARTIFACT)
        with pytest.raises(ArtifactIntegrityError, match="artifact_already_exists"):
            await store.put(SCOPE, ArtifactKind.IMPLEMENTATION_PLAN, b"x")


async def test_an_object_reported_larger_than_the_limit_is_not_read(s3: Any) -> None:
    class Body:
        read_called = False
        closed = False

        def read(self, _n: int) -> bytes:
            Body.read_called = True
            return b""

        def close(self) -> None:
            Body.closed = True

    class Client:
        def get_object(self, **_: Any) -> dict[str, Any]:
            return {"Body": Body(), "ContentLength": 10**9}

    store = S3ArtifactStore(Client(), "b", max_artifact_bytes=1024)
    with pytest.raises(ArtifactTooLargeError):
        await store.meta(SCOPE, ARTIFACT)
    assert not Body.read_called and Body.closed


@pytest.mark.parametrize(
    "error",
    [
        EndpointConnectionError(endpoint_url="http://private-bucket.example"),
        ReadTimeoutError(endpoint_url="http://private-bucket.example"),
    ],
)
async def test_transport_errors_become_a_fixed_storage_error(error: Exception) -> None:
    class Client:
        def put_object(self, **_: Any) -> None:
            raise error

        def get_object(self, **_: Any) -> None:
            raise error

        def get_paginator(self, _name: str) -> Any:
            raise error

    store = S3ArtifactStore(Client(), "private-bucket")
    for call in (
        lambda: store.put(SCOPE, ArtifactKind.IMPLEMENTATION_PLAN, b"x"),
        lambda: store.get(SCOPE, ARTIFACT),
        lambda: store.list(SCOPE),
    ):
        with pytest.raises(ArtifactStorageError) as caught:
            await call()
        _assert_fixed(caught.value, type(error).__name__)


def test_an_unsafe_error_code_is_not_kept() -> None:
    assert S3Unavailable("Bad Code <script>").aws_code == "unknown"


class _Body:
    def __init__(self, data: bytes) -> None:
        self._data = data
        self.closed = False

    def read(self, n: int) -> bytes:
        return self._data[:n]

    def close(self) -> None:
        self.closed = True


class _Pages:
    def __init__(self, keys: list[str]) -> None:
        self._keys = keys

    def paginate(self, **_: Any) -> list[dict[str, Any]]:
        return [{"Contents": [{"Key": key} for key in self._keys]}]


class MemoryBucket:
    """Deterministic S3 stand-in. Floci does not inject timeouts or flipped bytes on demand."""

    def __init__(self) -> None:
        self.objects: dict[str, bytes] = {}
        self.meta_times_out = False

    def put_object(self, **kw: Any) -> None:
        key = str(kw["Key"])
        if key in self.objects:
            raise ClientError({"Error": {"Code": "PreconditionFailed"}}, "PutObject")
        if self.meta_times_out and key.endswith(".meta.json"):
            raise ReadTimeoutError(endpoint_url="http://127.0.0.1:4566")
        self.objects[key] = bytes(kw["Body"])

    def get_object(self, **kw: Any) -> dict[str, Any]:
        key = str(kw["Key"])
        if key not in self.objects:
            raise ClientError({"Error": {"Code": "NoSuchKey"}}, "GetObject")
        data = self.objects[key]
        return {"Body": _Body(data), "ContentLength": len(data)}

    def get_paginator(self, _name: str) -> _Pages:
        return _Pages(sorted(self.objects))


async def test_a_timed_out_metadata_write_is_not_a_published_artifact() -> None:
    bucket = MemoryBucket()
    bucket.meta_times_out = True
    store = S3ArtifactStore(bucket, "private-bucket")
    with pytest.raises(S3StorageError) as caught:
        await store.put(SCOPE, ArtifactKind.IMPLEMENTATION_PLAN, b"plan-bytes")
    assert caught.value.transient is True
    assert await store.list(SCOPE) == []
    bucket.meta_times_out = False
    meta = await store.put(SCOPE, ArtifactKind.IMPLEMENTATION_PLAN, b"plan-bytes")
    assert await store.get(SCOPE, meta.id) == b"plan-bytes"
    assert len(await store.list(SCOPE)) == 1


async def test_a_connection_drop_during_upload_stores_nothing() -> None:
    class Dropping:
        def put_object(self, **_: Any) -> None:
            raise EndpointConnectionError(endpoint_url="http://127.0.0.1:4566")

    store = S3ArtifactStore(Dropping(), "private-bucket")
    with pytest.raises(S3StorageError) as caught:
        await store.put(SCOPE, ArtifactKind.IMPLEMENTATION_PLAN, b"plan-bytes")
    assert caught.value.transient is True
    assert caught.value.aws_code == "EndpointConnectionError"


async def test_a_flipped_blob_fails_the_hash_check() -> None:
    bucket = MemoryBucket()
    store = S3ArtifactStore(bucket, "private-bucket")
    meta = await store.put(SCOPE, ArtifactKind.IMPLEMENTATION_PLAN, b"plan-bytes")
    blob = next(key for key in bucket.objects if key.endswith(".blob"))
    bucket.objects[blob] = b"X" + bucket.objects[blob][1:]
    with pytest.raises(ArtifactIntegrityError, match="artifact_hash_mismatch"):
        await store.get(SCOPE, meta.id)
    listed = await store.list(SCOPE)
    assert [item.id for item in listed] == [meta.id]  # metadata remains; the bytes are refused


async def test_a_retry_does_not_replace_an_object_already_stored() -> None:
    bucket = MemoryBucket()
    store = S3ArtifactStore(bucket, "private-bucket")
    meta = await store.put(SCOPE, ArtifactKind.IMPLEMENTATION_PLAN, b"plan-bytes")
    blob = next(key for key in bucket.objects if key.endswith(".blob"))
    with pytest.raises(ArtifactIntegrityError, match="artifact_already_exists"):
        await asyncio.to_thread(store._put_new, blob, b"other-bytes")
    assert bucket.objects[blob] == b"plan-bytes"
    assert await store.get(SCOPE, meta.id) == b"plan-bytes"
