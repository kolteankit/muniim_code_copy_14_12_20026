from rest_framework.views import exception_handler


def custom_exception_handler(exc, context):
    response = exception_handler(exc, context)

    if response is not None:
        if response.status_code == 400:
            message = "Invalid request data."

        elif response.status_code == 401:
            message = "Authentication credentials are invalid or missing."

        elif response.status_code == 403:
            message = "You do not have permission to perform this action."

        elif response.status_code == 404:
            message = "The requested resource was not found."

        elif response.status_code == 405:
            message = "This HTTP method is not allowed."

        elif response.status_code == 429:
            message = "Too many requests. Please try again later."

        else:
            message = "An error occurred while processing your request."

        response.data = {
            "success": False,
            "message": message,
            "errors": response.data
        }

    return response