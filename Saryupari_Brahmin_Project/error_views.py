import logging

from django.shortcuts import render

logger = logging.getLogger(__name__)


def handler404(request, exception, template_name="errors/404.html"):
    """
    Global 404 handler – show a friendly page instead of a blank error.
    """
    logger.warning(f"404 Not Found: path={getattr(request, 'path', '')}")
    try:
        response = render(request, template_name, status=404)
    except Exception:
        # As a last resort, return a very simple response
        from django.http import HttpResponse

        response = HttpResponse(
            "Page not found. Please check the URL or go back to the homepage.",
            status=404,
        )
    return response


def handler500(request, template_name="errors/500.html"):
    """
    Global 500 handler – catch unhandled errors and show a user‑friendly page.
    """
    logger.error("500 Internal Server Error", exc_info=True)
    try:
        response = render(request, template_name, status=500)
    except Exception:
        from django.http import HttpResponse

        response = HttpResponse(
            "Something went wrong on our side. Please refresh the page or try again later.",
            status=500,
        )
    return response


def handler403(request, exception, template_name="errors/403.html"):
    """
    Global 403 handler – permission denied.
    """
    logger.warning(f"403 Forbidden: path={getattr(request, 'path', '')}")
    try:
        response = render(request, template_name, status=403)
    except Exception:
        from django.http import HttpResponse

        response = HttpResponse(
            "You don't have permission to access this page.", status=403
        )
    return response


