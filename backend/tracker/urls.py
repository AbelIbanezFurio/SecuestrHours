from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import (
    PlataformaViewSet,
    JuegoViewSet,
    JuegoPlataformaViewSet,
    DesgloseHorasViewSet,
    GrupoDesgloseViewSet,
    EstadisticasView,
    PerfilView,
    RerollAvatarView,
    RestaurarAvatarView,
    RegistroView,
    LoginView,
    LogoutView,
    AuthStatusView,
    CheckNicknameView,
    SolicitarRecuperacionView,
    ConfirmarRecuperacionView,
    AmigosView,
    SolicitarAmistadView,
    ResponderAmistadView,
    OfflineBeaconView,
    AmigoPerfilView,
    PerfilMediaView,
    IGDBBuscarView,
    CuentasVinculadasView,
    XboxOAuthStartView,
    XboxOAuthCallbackView
)

router = DefaultRouter()
router.register(r'plataformas', PlataformaViewSet)
router.register(r'juegos', JuegoViewSet, basename='juego')
router.register(r'juegos-plataformas', JuegoPlataformaViewSet, basename='juegoplataforma')
router.register(r'desgloses', DesgloseHorasViewSet, basename='desglosehoras')
router.register(r'grupos-desglose', GrupoDesgloseViewSet, basename='grupodesglose')

urlpatterns = [
    path('', include(router.urls)),
    path('estadisticas/', EstadisticasView.as_view(), name='estadisticas'),
    path('perfil/', PerfilView.as_view(), name='perfil'),
    path('perfil/reroll/', RerollAvatarView.as_view(), name='reroll-avatar'),
    path('perfil/restaurar/', RestaurarAvatarView.as_view(), name='restaurar-avatar'),
    path('perfil/media/', PerfilMediaView.as_view(), name='perfil-media'),
    path('perfil/cuentas/', CuentasVinculadasView.as_view(), name='perfil-cuentas'),
    path('xbox/auth/', XboxOAuthStartView.as_view(), name='xbox-auth'),
    path('xbox/callback/', XboxOAuthCallbackView.as_view(), name='xbox-callback'),
    path('igdb/buscar/', IGDBBuscarView.as_view(), name='igdb-buscar'),
    path('registro/', RegistroView.as_view(), name='registro'),
    path('login/', LoginView.as_view(), name='login'),
    path('logout/', LogoutView.as_view(), name='logout'),
    path('auth/status/', AuthStatusView.as_view(), name='auth-status'),
    path('check-nickname/', CheckNicknameView.as_view(), name='check-nickname'),
    path('password-reset/solicitar/', SolicitarRecuperacionView.as_view(), name='pwd-reset-solicitar'),
    path('password-reset/confirmar/', ConfirmarRecuperacionView.as_view(), name='pwd-reset-confirmar'),
    path('amigos/', AmigosView.as_view(), name='amigos'),
    path('amigos/solicitar/', SolicitarAmistadView.as_view(), name='amigos-solicitar'),
    path('amigos/responder/', ResponderAmistadView.as_view(), name='amigos-responder'),
    path('amigos/offline/', OfflineBeaconView.as_view(), name='amigos-offline'),
    path('amigos/<int:perfil_id>/perfil/', AmigoPerfilView.as_view(), name='amigos-perfil'),
]
