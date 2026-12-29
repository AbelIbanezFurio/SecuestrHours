from rest_framework.authentication import SessionAuthentication


class CsrfExemptSessionAuthentication(SessionAuthentication):
    """
    Autenticación por sesión de Django sin exigir token CSRF en peticiones
    fetch/AJAX de la SPA local.
    """
    def enforce_csrf(self, request):
        return
