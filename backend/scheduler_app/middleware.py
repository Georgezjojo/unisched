# backend/scheduler_app/middleware.py
from django.shortcuts import redirect
from django.urls import reverse_lazy
from django.utils.deprecation import MiddlewareMixin

class SecurityHeadersMiddleware:
    """Add security headers to every response."""
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        response['X-Content-Type-Options'] = 'nosniff'
        response['X-Frame-Options'] = 'DENY'
        response['X-XSS-Protection'] = '1; mode=block'
        return response


class LoginRequiredMiddleware(MiddlewareMixin):
    """
    Redirect unauthenticated users to login page for protected URLs.
    This complements the JavaScript check.
    """
    def __init__(self, get_response):
        super().__init__(get_response)
        # Use reverse_lazy to avoid URLconf loading issues at startup
        self.public_paths = [
            reverse_lazy('login'),
            reverse_lazy('register'),
            reverse_lazy('password_reset'),
            '/',
            '/api/auth/login/',
            '/api/auth/register/',
            '/api/auth/refresh/',
            '/api/auth/logout/',   # logout is often GET, but safe to include
            '/api/docs/',
            '/api/redoc/',
            '/static/',
            '/media/',
            '/help/',
            '/privacy/',
            '/terms/',
            '/contact/',
            '/password-reset/',
            '/password-reset/done/',
            '/password-reset/complete/',
        ]

    def process_request(self, request):
        if request.user.is_authenticated:
            return None  # proceed normally

        path = request.path_info
        # Check if the path exactly matches '/' or starts with any public path
        for public in self.public_paths:
            # Convert public to string if it's a lazy object
            public_str = str(public)
            if path == '/' or path.startswith(public_str):
                return None
        return redirect('login')