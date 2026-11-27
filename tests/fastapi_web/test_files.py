"""On FastAPI, an endpoint takes an uploaded file from a multipart form, and answers with a file and its headers."""

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from pydantic import ByteSize

from snakeboot.configuration import CorsProperties, ServerProperties
from snakeboot.fastapi_web import rest_api
from snakeboot.rest import DEFAULT_MAX_UPLOAD_SIZE
from tests.rest.files.document_rest_controller import PDF, WORD
from tests.rest.sample_application import FilesApplication, UnadvisedFilesApplication

MINUTES = {"document": ("Notulen.md", b"# Notulen", "text/markdown")}


def client_of(application: type, *, max_upload_size: int | None = None) -> TestClient:
    """A client of the API, served as `[server]` says, with `max_upload_size` when given and without it else."""
    server = ServerProperties(
        host="127.0.0.1",
        port=8000,
        workers=1,
        debug=False,
        allowed_hosts=("*",),
        log_level="INFO",
        max_upload_size=ByteSize(max_upload_size) if max_upload_size is not None else None,
        max_request_size=None,
        max_upload_parts=None,
        banner=None,
        headers=None,
        session=None,
    )
    return TestClient(rest_api(application, lambda component: component(), server=server))


@pytest.fixture
def client() -> TestClient:
    return client_of(FilesApplication)


def openapi_of(client: TestClient) -> dict[str, Any]:
    document: dict[str, Any] = client.get("/api/openapi.json").json()
    return document


def test_an_endpoint_receives_the_uploaded_file_and_the_other_fields_of_its_form(client: TestClient) -> None:
    response = client.post("/api/folders/minutes/documents", files=MINUTES, data={"title": "Board, 12 November"})

    assert response.status_code == 201
    assert response.json() == {
        "folder": "minutes",
        "title": "Board, 12 November",
        "note": "none",
        "filename": "Notulen.md",
        "content_type": "text/markdown",
        "size": 9,
        "text": "# Notulen",
    }


def test_a_field_of_the_form_with_a_default_takes_the_value_sent(client: TestClient) -> None:
    response = client.post("/api/folders/minutes/documents", files=MINUTES, data={"title": "Board", "note": "draft"})

    assert response.json()["note"] == "draft"


def test_a_file_whose_part_names_no_type_is_octet_stream(client: TestClient) -> None:
    body = (
        b"--boundary\r\n"
        b'Content-Disposition: form-data; name="title"\r\n\r\nRaw\r\n'
        b"--boundary\r\n"
        b'Content-Disposition: form-data; name="document"; filename="data"\r\n\r\n\x00\x01\r\n'
        b"--boundary--\r\n"
    )

    response = client.post(
        "/api/folders/raw/documents",
        content=body,
        headers={"Content-Type": "multipart/form-data; boundary=boundary"},
    )

    assert (response.json()["content_type"], response.json()["size"]) == ("application/octet-stream", 2)


def test_a_call_without_the_file_is_an_invalid_request(client: TestClient) -> None:
    response = client.post("/api/folders/minutes/documents", data={"title": "Board"})

    assert (response.status_code, response.json()["detail"]) == (400, "body.document: Field required")


def test_a_file_larger_than_max_upload_size_is_answered_by_the_advice() -> None:
    client = client_of(FilesApplication, max_upload_size=8)

    response = client.post("/api/folders/minutes/documents", files=MINUTES, data={"title": "Board"})

    assert response.status_code == 413
    assert response.json() == {
        "code": "upload_too_large",
        "detail": "The file of `document` holds 9 bytes, more than the 8 the server takes.",
        "max_size": 8,
    }


def test_without_an_advice_a_file_too_large_is_answered_413_in_snakeboot_s_words() -> None:
    client = client_of(UnadvisedFilesApplication, max_upload_size=8)

    response = client.post("/api/folders/minutes/documents", files=MINUTES, data={"title": "Board"})

    assert (response.status_code, response.json()["code"]) == (413, "upload_too_large")


def test_without_max_upload_size_a_file_of_one_mebibyte_is_taken_and_one_byte_more_refused(client: TestClient) -> None:
    def upload(size: int) -> int:
        files = {"document": ("large.txt", b"x" * size, "text/plain")}
        return client.post("/api/folders/large/documents", files=files, data={"title": "Large"}).status_code

    assert DEFAULT_MAX_UPLOAD_SIZE == 1024 * 1024
    assert (upload(DEFAULT_MAX_UPLOAD_SIZE), upload(DEFAULT_MAX_UPLOAD_SIZE + 1)) == (201, 413)


def test_the_openapi_document_shows_a_form_with_a_binary_file_for_swagger_ui_s_file_picker(client: TestClient) -> None:
    document = openapi_of(client)
    operation = document["paths"]["/api/folders/{folder}/documents"]["post"]

    assert [parameter["name"] for parameter in operation["parameters"]] == ["folder"]
    form = operation["requestBody"]["content"]["multipart/form-data"]["schema"]["$ref"].rpartition("/")[2]
    schema = document["components"]["schemas"][form]
    assert schema["properties"]["document"] == {
        "type": "string",
        "contentMediaType": "application/octet-stream",
        "title": "Document",
    }
    assert schema["properties"]["title"]["type"] == "string"
    assert schema["required"] == ["document", "title"]


def test_a_download_names_a_file_with_accents_in_ascii_and_in_utf_8(client: TestClient) -> None:
    response = client.get("/api/folders/budgets/documents/Begroting café.docx")

    assert response.status_code == 200
    assert response.headers["Content-Type"] == WORD
    assert response.headers["Content-Disposition"] == (
        "attachment; filename=\"Begroting cafe.docx\"; filename*=UTF-8''Begroting%20caf%C3%A9.docx"
    )
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.content == "budgets/Begroting café.docx".encode()


def test_an_inline_download_is_shown_by_the_browser(client: TestClient) -> None:
    response = client.get("/api/folders/posters/documents/Poster.pdf/preview")

    assert response.headers["Content-Type"] == PDF
    assert response.headers["Content-Disposition"] == 'inline; filename="Poster.pdf"'
    assert response.content == b"%PDF-1.7"


def test_the_script_of_a_page_of_an_allowed_origin_may_read_the_file_name() -> None:
    cors = CorsProperties(
        allowed_origins=("https://app.example",), allowed_methods=("GET",), allowed_headers=(), allow_credentials=False
    )
    client = TestClient(rest_api(FilesApplication, lambda component: component(), cors=cors))

    response = client.get("/api/folders/posters/documents/Poster.pdf", headers={"Origin": "https://app.example"})

    assert response.headers["Access-Control-Expose-Headers"] == "Content-Disposition"


def test_the_openapi_document_shows_a_binary_answer_of_the_media_type_the_route_produces(client: TestClient) -> None:
    paths = openapi_of(client)["paths"]
    binary = {"schema": {"type": "string", "format": "binary"}}

    assert paths["/api/folders/{folder}/documents/{name}/preview"]["get"]["responses"]["200"]["content"] == {
        PDF: binary
    }
    assert paths["/api/folders/{folder}/documents/{name}"]["get"]["responses"]["200"]["content"] == {"*/*": binary}


def campaign(count: int, size: int) -> tuple[list[tuple[str, tuple[str, bytes, str]]], dict[str, list[str]]]:
    """A folder of `count` files of `size` bytes, as a browser uploads it: every file with its relative path."""
    paths = [f"penta/diesel/signal_{number}.csv" for number in range(count)]
    files = [("files", (path.rpartition("/")[2], b"x" * size, "text/csv")) for path in paths]
    return files, {"relative_paths": paths}


def limited_client(**limits: Any) -> TestClient:
    server = ServerProperties.model_validate(
        {
            "host": "127.0.0.1",
            "port": 8000,
            "workers": 1,
            "debug": False,
            "allowed_hosts": ["*"],
            "log_level": "INFO",
            **limits,
        }
    )
    return TestClient(rest_api(UnadvisedFilesApplication, lambda component: component(), server=server))


def test_an_endpoint_takes_every_file_and_every_field_of_one_name(client: TestClient, tmp_path: Path) -> None:
    files, fields = campaign(3, 10)

    response = client.post(
        "/api/folders/penta/documents/campaigns", files=files, data={**fields, "spool": str(tmp_path)}
    )

    assert response.status_code == 201
    assert response.json() == {
        "files": {f"penta/diesel/signal_{number}.csv": 10 for number in range(3)},
        "on_disk": 3,
    }


def test_a_thousand_files_with_their_paths_reach_the_endpoint_in_temporary_files(tmp_path: Path) -> None:
    files, fields = campaign(1000, 100 * 1024)

    response = limited_client(max_upload_parts=2001).post(
        "/api/folders/penta/documents/campaigns", files=files, data={**fields, "spool": str(tmp_path)}
    )

    assert (response.status_code, response.json()["on_disk"]) == (201, 1000)


def test_the_openapi_document_shows_a_list_of_files(client: TestClient) -> None:
    document = openapi_of(client)
    operation = document["paths"]["/api/folders/{folder}/documents/campaigns"]["post"]
    form = operation["requestBody"]["content"]["multipart/form-data"]["schema"]["$ref"].rpartition("/")[2]

    assert document["components"]["schemas"][form]["properties"]["files"]["type"] == "array"


def test_a_call_larger_than_max_request_size_is_refused_before_it_is_read(tmp_path: Path) -> None:
    files, fields = campaign(4, 1000)

    response = limited_client(max_request_size=2000).post(
        "/api/folders/penta/documents/campaigns", files=files, data={**fields, "spool": str(tmp_path)}
    )

    assert (response.status_code, response.json()["code"]) == (413, "upload_too_large")
    assert response.json()["detail"].startswith("The call holds ")
    assert list(tmp_path.iterdir()) == []


def test_a_call_that_hides_its_size_is_refused_once_it_sent_too_much(tmp_path: Path) -> None:
    files, fields = campaign(4, 1000)
    request = limited_client().build_request(
        "POST", "/api/folders/penta/documents/campaigns", files=files, data={**fields, "spool": str(tmp_path)}
    )
    body = request.read()

    def chunks() -> Iterator[bytes]:
        yield from (body[start : start + 512] for start in range(0, len(body), 512))

    headers = {"Content-Type": request.headers["Content-Type"]}
    response = limited_client(max_request_size=2000).post(
        "/api/folders/penta/documents/campaigns", content=chunks(), headers=headers
    )

    assert (response.status_code, response.json()["code"]) == (413, "upload_too_large")


def test_a_call_within_max_request_size_is_taken(tmp_path: Path) -> None:
    files, fields = campaign(2, 10)

    response = limited_client(max_request_size="1MB").post(
        "/api/folders/penta/documents/campaigns", files=files, data={**fields, "spool": str(tmp_path)}
    )

    assert response.status_code == 201


def test_a_json_call_knows_no_max_request_size() -> None:
    response = limited_client(max_request_size=10).post(
        "/api/folders/minutes/documents", json={"title": "x" * 100}, headers={"Content-Type": "application/json"}
    )

    assert response.status_code == 400, "an invalid request, not a call too large: the limit is that of a form"


def test_a_form_of_more_parts_than_max_upload_parts_is_an_invalid_request(tmp_path: Path) -> None:
    files, fields = campaign(3, 10)

    response = limited_client(max_upload_parts=6).post(
        "/api/folders/penta/documents/campaigns", files=files, data={**fields, "spool": str(tmp_path)}
    )

    assert (response.status_code, response.json()["code"]) == (400, "invalid_request")
    assert response.json()["detail"] == "body: Too many parts. Maximum number of parts is 6."


def test_a_form_of_as_many_parts_as_max_upload_parts_is_taken(tmp_path: Path) -> None:
    files, fields = campaign(3, 10)

    response = limited_client(max_upload_parts=7).post(
        "/api/folders/penta/documents/campaigns", files=files, data={**fields, "spool": str(tmp_path)}
    )

    assert response.status_code == 201
