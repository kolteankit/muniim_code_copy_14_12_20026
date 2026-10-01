import logging

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError

from rest_framework import status
from rest_framework.exceptions import (
    AuthenticationFailed,
    NotAuthenticated,
    PermissionDenied,
)
from rest_framework.views import exception_handler


logger = logging.getLogger(__name__)


def custom_exception_handler(exc, context):
    """
    Global exception handler for the Mini ERP API.

    Converts DRF/Django exceptions into a consistent response format.
    """

    # Let DRF handle its standard exceptions first
    response = exception_handler(exc, context)

    # -----------------------------
    # Django ValidationError
    # -----------------------------
    if isinstance(exc, DjangoValidationError):
        return _error_response(
            message="Please check the entered data.",
            errors=exc.message_dict if hasattr(exc, "message_dict") else exc.messages,
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    # -----------------------------
    # Database IntegrityError
    # -----------------------------
    if isinstance(exc, IntegrityError):
        logger.exception("Database integrity error")

        return _error_response(
            message="This operation could not be completed because the data already exists or conflicts with existing data.",
            errors=None,
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    # -----------------------------
    # DRF exceptions
    # -----------------------------
    if response is not None:

        if isinstance(exc, AuthenticationFailed):
            message = "Invalid email or password."

        elif isinstance(exc, NotAuthenticated):
            message = "Please log in to continue."

        elif isinstance(exc, PermissionDenied):
            message = "You do not have permission to perform this action."

        elif response.status_code == status.HTTP_400_BAD_REQUEST:
            message = "Please check the entered data."

        elif response.status_code == status.HTTP_404_NOT_FOUND:
            message = "The requested resource was not found."

        elif response.status_code == status.HTTP_405_METHOD_NOT_ALLOWED:
            message = "This HTTP method is not allowed."

        elif response.status_code == status.HTTP_429_TOO_MANY_REQUESTS:
            message = "Too many requests. Please try again later."

        else:
            message = "An error occurred while processing your request."

        response.data = {
            "success": False,
            "message": message,
            "errors": response.data,
        }

        return response

    # -----------------------------
    # Unexpected exception
    # -----------------------------
    logger.exception(
        "Unhandled exception in API",
        exc_info=exc,
    )

    return _error_response(
        message="Something went wrong. Please try again later.",
        errors=None,
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
    )


def _error_response(message, errors, status_code):
    """
    Creates a consistent error response.
    """
    from rest_framework.response import Response

    return Response(
        {
            "success": False,
            "message": message,
            "errors": errors,
        },
        status=status_code,
    )