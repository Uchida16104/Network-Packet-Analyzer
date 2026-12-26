import hmac
from django.conf import settings
from django.http import JsonResponse, HttpResponse

class ApiCorsMiddleware:
    """Small exact-origin CORS allowlist for the separate Vercel frontend."""
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        origin = request.headers.get("Origin", "").rstrip("/")
        allowed = origin in settings.CORS_ALLOWED_ORIGINS

        if request.method == "OPTIONS" and request.path.startswith("/api/"):
            response = HttpResponse(status=204)
        else:
            response = self.get_response(request)

        if allowed:
            response["Access-Control-Allow-Origin"] = origin
            response["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
            response["Access-Control-Allow-Headers"] = "Content-Type, X-API-Key"
            response["Access-Control-Max-Age"] = "600"
            response["Vary"] = "Origin"
        return response


class ApiKeyMiddleware:
    """Protect API endpoints with a shared secret supplied by the operator."""
    EXEMPT_PREFIXES = ("/api/health/",)

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.path.startswith(self.EXEMPT_PREFIXES):
            return self.get_response(request)

        if request.path.startswith("/api/"):
            configured = settings.API_KEY
            supplied = request.headers.get("X-API-Key", "")
            if not configured:
                return JsonResponse(
                    {"error": "Server API_KEY is not configured."}, status=503
                )
            if not hmac.compare_digest(supplied, configured):
                return JsonResponse({"error": "Unauthorized."}, status=401)

        return self.get_response(request)
