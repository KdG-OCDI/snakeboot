import inspect
from typing import Any

from fastapi import File, Form, UploadFile

from snakeboot.rest import UNNAMED_CONTENT_TYPE, DeclaredEndpoint, UploadedFile, UploadTooLargeError


def form_parameters_of(endpoint: DeclaredEndpoint) -> list[inspect.Parameter]:
    """Returns the parameters of `endpoint` as FastAPI reads them, from a form when it takes an `UploadedFile`.

    An endpoint without one keeps its parameters: path, query and body. One with an upload reads a `multipart/form-data`
    form, like Spring's `@RequestParam` in a multipart request: each `UploadedFile` is a file part and each
    `list[UploadedFile]` every file part of its name, read by FastAPI as its `UploadFile`, and every other parameter
    outside the path is a field of the same form, a `list[str]` every field of its name. The OpenAPI document then
    shows the form, with a file picker in Swagger UI.
    """
    signature = endpoint.signature
    if not signature.upload_parameters:
        return list(signature.parameters)
    in_path = endpoint.path_parameters
    return [
        parameter if parameter.name in in_path else _form_part(parameter, signature.upload_parameters)
        for parameter in signature.parameters
    ]


def uploaded_files_of(parameter: str, received: UploadFile | list[UploadFile], max_size: int) -> object:
    """Returns what FastAPI received for `parameter` as snakeboot's: an `UploadedFile`, or a list of them."""
    if isinstance(received, list):
        return [uploaded_file_of(parameter, upload, max_size) for upload in received]
    return uploaded_file_of(parameter, received, max_size)


def uploaded_file_of(parameter: str, upload: UploadFile, max_size: int) -> UploadedFile:
    """Returns the file FastAPI received for `parameter` as an `UploadedFile`, or raises `UploadTooLargeError`.

    Starlette kept the part in a temporary file, on disk once it is larger than a few kilobytes, and counted its
    bytes; the `UploadedFile` reads that file, so a large one never fills the memory. The server removes it after the
    call.
    """
    file = UploadedFile(upload.filename or "", upload.content_type or UNNAMED_CONTENT_TYPE, upload.file)
    if file.size > max_size:
        raise UploadTooLargeError(parameter, file.size, max_size)
    return file


def _form_part(parameter: inspect.Parameter, files: tuple[str, ...]) -> inspect.Parameter:
    if parameter.name in files:
        many = parameter.annotation is not UploadedFile
        return parameter.replace(annotation=list[UploadFile] if many else UploadFile, default=File())
    default: Any = Form() if parameter.default is inspect.Parameter.empty else Form(parameter.default)
    return parameter.replace(default=default)
