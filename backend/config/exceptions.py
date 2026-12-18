from collections.abc import Mapping

from rest_framework.response import Response
from rest_framework.views import exception_handler

VALIDATION_DETAIL = "Invalid input."


def error_shape_handler(exc: Exception, context: Mapping[str, object]) -> Response | None:
    response = exception_handler(exc, context)
    if response is None or has_string_detail(response.data):
        return response
    response.data = {"detail": VALIDATION_DETAIL, "errors": as_field_errors(response.data)}
    return response


def has_string_detail(data: object) -> bool:
    return isinstance(data, dict) and isinstance(data.get("detail"), str)


def as_field_errors(data: object) -> dict[str, object]:
    if isinstance(data, dict):
        return data
    return {"non_field_errors": data}
