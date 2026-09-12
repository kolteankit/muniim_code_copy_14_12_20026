import uuid
from django.http import JsonResponse


class CurrentBusinessResolver:
    """
    Middleware to resolve the current requested business ID from the X-Business-Id HTTP header.

    Workflow:
    1. Reads the X-Business-Id header from the request.
    2. If missing, sets request.business_id = None and passes the request through.
    3. If present:
       a. Validates that the identifier is a valid UUID string format.
       b. If valid, sets request.business_id = str(business_uuid).
       c. If invalid, returns a 400 Bad Request response.
    4. Does NOT perform authorization or database checks (authorization is handled by permissions).
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request.business_id = None

        business_header = request.headers.get("X-Business-Id") or request.META.get("HTTP_X_BUSINESS_ID")

        if not business_header:
            return self.get_response(request)

        # Validate UUID format
        try:
            business_uuid = uuid.UUID(str(business_header).strip())
            request.business_id = str(business_uuid)
        except (ValueError, TypeError, AttributeError):
            return JsonResponse(
                {
                    "success": False,
                    "message": "Invalid X-Business-Id format. Must be a valid UUID.",
                    "errors": {"business_id": ["Invalid UUID format."]},
                },
                status=400,
            )

        return self.get_response(request)


# Alias for compatibility with configuration/docs
CurrentBusinessMiddleware = CurrentBusinessResolver
