from django.core.cache import cache
from django.utils.deprecation import MiddlewareMixin


class SecurityHeadersMiddleware(MiddlewareMixin):
    """
    Añade cabeceras de seguridad HTTP (CSP, X-Frame-Options, nosniff,
    Referrer-Policy, Permissions-Policy) para blindar el muestreo en navegador.
    """
    def process_response(self, request, response):
        response.setdefault('X-Content-Type-Options', 'nosniff')
        response.setdefault('X-Frame-Options', 'DENY')
        response.setdefault('Referrer-Policy', 'strict-origin-when-cross-origin')
        response.setdefault('Permissions-Policy', 'camera=(), microphone=(), geolocation=()')
        response.setdefault(
            'Content-Security-Policy',
            "default-src 'self'; "
            "img-src 'self' data: blob: https://images.igdb.com https://*.steamstatic.com "
            "https://*.akamaihd.net https://*.playstation.com https://*.playstation.net "
            "https://*.xboxlive.com https://*.s-microsoft.com https://media.rawg.io; "
            "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
            "font-src 'self' https://fonts.gstatic.com; "
            "script-src 'self'; "
            "connect-src 'self'; "
            "frame-ancestors 'none';"
        )
        return response


def obtener_ip_cliente(request):
    xff = request.META.get('HTTP_X_FORWARDED_FOR')
    if xff:
        return xff.split(',')[0].strip()
    return request.META.get('REMOTE_ADDR') or 'unknown'


def verificar_rate_limit(request, accion, max_intentos=10, ventana_seg=60):
    """
    Devuelve True si la petición está dentro del límite permitido,
    False si ha superado el máximo de intentos en la ventana de tiempo.
    """
    ip = obtener_ip_cliente(request)
    clave = f'rl:{accion}:{ip}'
    actual = cache.get(clave)
    if actual is None:
        cache.set(clave, 1, timeout=ventana_seg)
        return True
    if actual >= max_intentos:
        return False
    try:
        cache.incr(clave)
    except ValueError:
        cache.set(clave, actual + 1, timeout=ventana_seg)
    return True
