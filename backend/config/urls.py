from django.contrib import admin
from django.urls import path, include, re_path
from django.views.generic import TemplateView
from django.views.static import serve
from django.conf import settings
from django.contrib.staticfiles.urls import staticfiles_urlpatterns

_spa_view = TemplateView.as_view(template_name='index.html')

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/', include('tracker.urls')),
]

# Servir assets públicos de Angular en raíz cuando se ejecuta desde Django
if getattr(settings, 'ANGULAR_DIST_DIR', None) and settings.ANGULAR_DIST_DIR.is_dir():
    urlpatterns += [
        re_path(
            r'^(?P<path>(?:badges/.*|SecuestrHours-Icon\.svg|AvangardInteractive-Logo\.png|trophy_default\.svg|favicon\.ico))$',
            serve,
            {'document_root': settings.ANGULAR_DIST_DIR},
        ),
    ]

# Rutas SPA (Angular Router): todas sirven index.html para que F5 o enlaces directos funcionen
urlpatterns += [
    path('', _spa_view, name='home'),
    path('login', _spa_view, name='auth'),
    path('login/', _spa_view, name='auth_slash'),
    path('juegos', _spa_view, name='juegos'),
    path('juegos/', _spa_view, name='juegos_slash'),
    path('juegos/<int:juego_id>', _spa_view, name='juego_detalle'),
    path('juegos/<int:juego_id>/', _spa_view, name='juego_detalle_slash'),
    path('perfil', _spa_view, name='perfil'),
    path('perfil/', _spa_view, name='perfil_slash'),
    path('perfil/<int:perfil_id>', _spa_view, name='perfil_amigo'),
    path('perfil/<int:perfil_id>/', _spa_view, name='perfil_amigo_slash'),
    re_path(r'^(?!api/|admin/|static/).*$', _spa_view),
]

# Servir archivos estáticos en desarrollo
urlpatterns += staticfiles_urlpatterns()
