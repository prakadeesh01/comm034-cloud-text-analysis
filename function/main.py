import functions_framework


@functions_framework.http
def hello(request):
    """Return a hello-world JSON response.

    Args:
        request: Flask request object.

    Returns:
        dict serialised as JSON by Flask.
    """
    return {"message": "hello from cloud function"}
