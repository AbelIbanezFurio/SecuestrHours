from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView
from django.db.models import Sum, Q, Max
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.models import User
from django.core.mail import send_mail
from django.conf import settings
from django.utils import timezone
import random
import datetime
import os
import time
from pathlib import Path
from .models import (
    Plataforma, Juego, JuegoPlataforma, DesgloseHoras, GrupoDesglose,
    Perfil, CodigoRecuperacion, SolicitudAmistad,
    JuegoMedia, LogroJuego, LogroUsuario, CuentaVinculada
)
from .serializers import (
    PlataformaSerializer,
    JuegoSerializer,
    JuegoPlataformaSerializer,
    DesgloseHorasSerializer,
    GrupoDesgloseSerializer,
    JuegoMediaSerializer,
    LogroJuegoSerializer,
    PerfilSerializer,
    RegistroSerializer
)
from .avatar_service import asegurar_avatar_perfil, restaurar_avatar_perfil
from .igdb_service import buscar_juegos_igdb, descargar_portada_local
from .catalog_service import buscar_juegos_unificado, sincronizar_metadata_y_media_juego, _leer_variable_env
from .steam_service import (
    obtener_steam_api_key,
    resolver_steam_id,
    sincronizar_logros_catalogo_steam,
    sincronizar_progreso_steam_usuario,
)
from .psn_service import vincular_psn_npsso, sincronizar_trofeos_psn_usuario
from .xbox_service import (
    obtener_credenciales_xbox,
    generar_url_oauth_xbox,
    intercambiar_codigo_xbox,
    sincronizar_logros_xbox_usuario,
)
from .security import verificar_rate_limit


def obtener_o_crear_perfil_activo(request):
    if request.user.is_authenticated:
        perfil, _ = Perfil.objects.get_or_create(
            user=request.user,
            defaults={'nickname': f"@{request.user.username}", 'avatar_seed': request.user.username}
        )
        Perfil.objects.filter(pk=perfil.pk).update(ultima_actividad=timezone.now())
    else:
        perfil = Perfil.objects.filter(nickname='@abel.if').first() or Perfil.objects.first()
        if not perfil:
            user, _ = User.objects.get_or_create(
                username='abel.if',
                defaults={'email': 'abel@secuestrhours.local', 'first_name': 'Abel'}
            )
            user.set_password('secuestrhours123')
            user.save()
            perfil = Perfil.objects.create(
                user=user,
                nickname='@abel.if',
                nombre_real='Abel',
                biografia='',
                avatar_seed='@abel.if'
            )

    asegurar_avatar_perfil(perfil)
    return perfil


class PlataformaViewSet(viewsets.ModelViewSet):
    queryset = Plataforma.objects.all()
    serializer_class = PlataformaSerializer


class JuegoViewSet(viewsets.ModelViewSet):
    serializer_class = JuegoSerializer

    def get_queryset(self):
        perfil = obtener_o_crear_perfil_activo(self.request)
        return Juego.objects.filter(perfil=perfil).prefetch_related(
            'plataformas_asociadas__plataforma',
            'plataformas_asociadas__plataformas',
            'plataformas_asociadas__plataformas_platinadas',
            'plataformas_asociadas__desgloses'
        )

    def get_serializer_context(self):
        ctx = super().get_serializer_context()
        ctx['perfil'] = obtener_o_crear_perfil_activo(self.request)
        return ctx

    def perform_create(self, serializer):
        perfil = obtener_o_crear_perfil_activo(self.request)
        portada = serializer.validated_data.get('portada_url') or ''
        if portada.startswith('https://images.igdb.com/'):
            portada = descargar_portada_local(portada)
        juego = serializer.save(perfil=perfil, portada_url=portada or None)
        from .sync_utils import lanzar_sincronizacion_background
        lanzar_sincronizacion_background(juego, perfil, forzar=False)

    def perform_update(self, serializer):
        portada = serializer.validated_data.get('portada_url')
        if portada and portada.startswith('https://images.igdb.com/'):
            portada = descargar_portada_local(portada)
            serializer.save(portada_url=portada)
        else:
            serializer.save()

    @action(detail=True, methods=['post'], url_path='portada')
    def subir_portada(self, request, pk=None):
        juego = self.get_object()
        archivo = request.FILES.get('archivo')
        if not archivo:
            return Response({'error': 'Debes seleccionar una imagen.'}, status=status.HTTP_400_BAD_REQUEST)
        if archivo.size > 5 * 1024 * 1024:
            return Response({'error': 'La imagen supera el límite de 5 MB.'}, status=status.HTTP_400_BAD_REQUEST)

        ext = os.path.splitext(archivo.name)[1].lower()
        if ext not in {'.png', '.jpg', '.jpeg', '.webp', '.gif'}:
            return Response(
                {'error': 'Formato no soportado. Usa PNG, JPG, WEBP o GIF.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        carpeta = Path(settings.FRONTEND_DIR) / 'uploads' / 'portadas'
        carpeta.mkdir(parents=True, exist_ok=True)
        nombre_archivo = f"custom_{juego.id}_{int(time.time() * 1000)}{ext}"
        ruta_destino = carpeta / nombre_archivo
        with open(ruta_destino, 'wb+') as dest:
            for chunk in archivo.chunks():
                dest.write(chunk)

        juego.portada_url = f"/static/uploads/portadas/{nombre_archivo}"
        juego.save(update_fields=['portada_url'])
        return Response(JuegoSerializer(juego).data)

    @action(detail=True, methods=['post'], url_path='anclar')
    def toggle_anclar(self, request, pk=None):
        juego = self.get_object()
        if juego.anclado:
            juego.anclado = False
            juego.anclado_en = None
            juego.save(update_fields=['anclado', 'anclado_en'])
            return Response(JuegoSerializer(juego).data)

        total_anclados = Juego.objects.filter(perfil=juego.perfil, anclado=True).count()
        if total_anclados >= 6:
            return Response(
                {'error': 'Solo puedes anclar un máximo de 6 juegos al inicio.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        juego.anclado = True
        juego.anclado_en = timezone.now()
        juego.save(update_fields=['anclado', 'anclado_en'])
        return Response(JuegoSerializer(juego).data)

    @action(detail=True, methods=['get'], url_path='detalle')
    def detalle(self, request, pk=None):
        from .sync_utils import (
            aplicar_catalogo_global_a_juego,
            juego_necesita_sincronizacion,
            lanzar_sincronizacion_background,
        )

        juego = self.get_object()
        perfil = obtener_o_crear_perfil_activo(request)

        if not getattr(perfil, 'sync_logros_activa', True):
            return Response(
                {'error': 'Has desactivado la sincronización de logros en tu perfil. Actívala para sincronizar automáticamente.'},
                status=status.HTTP_400_BAD_REQUEST
            )
        forzar = request.query_params.get('refresh') == '1'

        # Si el juego aún no tiene media/logros pero existe en nuestra caché global en BD,
        # copiarlo al instante (<5ms) antes de responder.
        if not forzar and (not juego.media_items.exists() or not juego.logros.exists()):
            aplicar_catalogo_global_a_juego(juego, forzar=False)
            juego.refresh_from_db()

        # Respuesta instantánea desde SQLite; si faltan datos o caducó el TTL,
        # sincroniza en segundo plano sin bloquear la carga de la pantalla.
        sincronizando = False
        if juego_necesita_sincronizacion(juego, perfil, forzar=forzar):
            sincronizando = lanzar_sincronizacion_background(juego, perfil, forzar=forzar)

        base_data = JuegoSerializer(juego).data
        base_data['media_items'] = JuegoMediaSerializer(juego.media_items.all(), many=True).data
        base_data['logros_actualizados_en'] = juego.logros_actualizados_en
        base_data['sincronizando'] = sincronizando
        cuentas_user = set(
            CuentaVinculada.objects.filter(perfil=perfil).values_list('plataforma', flat=True)
        )
        base_data['steam_vinculado'] = 'steam' in cuentas_user
        base_data['psn_vinculado'] = 'psn' in cuentas_user
        base_data['xbox_vinculado'] = 'xbox' in cuentas_user
        base_data['steam_api_configurada'] = bool(obtener_steam_api_key())
        base_data['xbox_api_configurada'] = bool(obtener_credenciales_xbox()[0])
        base_data['rawg_api_configurada'] = bool(_leer_variable_env('RAWG_API_KEY'))
        base_data['sync_logros_activa'] = bool(getattr(perfil, 'sync_logros_activa', True))

        logros_qs = juego.logros.all()
        progresos_qs = LogroUsuario.objects.filter(logro__juego=juego, perfil=perfil)
        prog_map = {}
        for pr in progresos_qs:
            key = (pr.logro_id, pr.plataforma_id or 0)
            prog_map[key] = {
                'obtenido': pr.obtenido,
                'fecha_obtenido': pr.fecha_obtenido,
                'origen': pr.origen,
            }

        logros_data = []
        for lg in logros_qs:
            lg_dict = LogroJuegoSerializer(lg).data
            por_plat = {}
            for (lid, pid), val in prog_map.items():
                if lid == lg.id:
                    por_plat[str(pid)] = val
            lg_dict['progreso_por_plataforma'] = por_plat
            logros_data.append(lg_dict)

        base_data['logros'] = logros_data
        return Response(base_data)

    @action(detail=True, methods=['post'], url_path='media/gestionar')
    def gestionar_media(self, request, pk=None):
        juego = self.get_object()
        accion = (request.data.get('accion') or request.POST.get('accion') or '').strip().lower()

        if accion == 'predefinir':
            media_id = request.data.get('media_id')
            objetivo = juego.media_items.filter(pk=media_id).first()
            if not objetivo:
                return Response({'error': 'Imagen no encontrada en este juego.'}, status=status.HTTP_404_NOT_FOUND)

            objetivo.orden = 0
            objetivo.save(update_fields=['orden'])
            idx = 1
            for item in juego.media_items.exclude(pk=objetivo.pk).order_by('orden', 'id'):
                if item.orden != idx:
                    item.orden = idx
                    item.save(update_fields=['orden'])
                idx += 1

            from .sync_utils import guardar_juego_en_catalogo_global
            guardar_juego_en_catalogo_global(juego)
            return Response({'media_items': JuegoMediaSerializer(juego.media_items.all(), many=True).data})

        if accion == 'eliminar':
            media_id = request.data.get('media_id')
            objetivo = juego.media_items.filter(pk=media_id).first()
            if not objetivo:
                return Response({'error': 'Imagen no encontrada en este juego.'}, status=status.HTTP_404_NOT_FOUND)

            excluidas = list(juego.media_excluidas or [])
            if objetivo.url and objetivo.url not in excluidas:
                excluidas.append(objetivo.url)
            objetivo.delete()

            idx = 0
            for item in juego.media_items.all().order_by('orden', 'id'):
                if item.orden != idx:
                    item.orden = idx
                    item.save(update_fields=['orden'])
                idx += 1

            juego.media_excluidas = excluidas
            if not juego.metadata_actualizada_en:
                juego.metadata_actualizada_en = timezone.now()
            juego.save(update_fields=['media_excluidas', 'metadata_actualizada_en'])

            from .sync_utils import normalizar_titulo
            from .models import CatalogoJuego
            restantes = [
                {'url': m.url, 'tipo': m.tipo, 'origen': m.origen, 'orden': m.orden}
                for m in juego.media_items.all()
            ]
            CatalogoJuego.objects.filter(titulo_normalizado=normalizar_titulo(juego.titulo)).update(
                media_json=restantes
            )
            return Response({'media_items': JuegoMediaSerializer(juego.media_items.all(), many=True).data})

        if accion == 'subir' or request.FILES:
            archivos = request.FILES.getlist('archivos') or (
                [request.FILES['archivo']] if request.FILES.get('archivo') else []
            )
            if not archivos:
                return Response({'error': 'Debes seleccionar al menos una imagen.'}, status=status.HTTP_400_BAD_REQUEST)

            carpeta = Path(settings.FRONTEND_DIR) / 'uploads' / 'media'
            carpeta.mkdir(parents=True, exist_ok=True)

            max_orden = juego.media_items.aggregate(m=Max('orden')).get('m')
            siguiente_orden = (max_orden + 1) if max_orden is not None else 0

            creadas = []
            for idx, archivo in enumerate(archivos):
                if archivo.size > 8 * 1024 * 1024:
                    return Response({'error': f'"{archivo.name}" supera el límite de 8 MB.'}, status=status.HTTP_400_BAD_REQUEST)
                ext = os.path.splitext(archivo.name)[1].lower()
                if ext not in {'.png', '.jpg', '.jpeg', '.webp', '.gif'}:
                    return Response(
                        {'error': 'Formato no soportado. Usa PNG, JPG, WEBP o GIF.'},
                        status=status.HTTP_400_BAD_REQUEST
                    )

                nombre_archivo = f"custom_media_{juego.id}_{int(time.time() * 1000)}_{idx}{ext}"
                ruta_destino = carpeta / nombre_archivo
                with open(ruta_destino, 'wb+') as dest:
                    for chunk in archivo.chunks():
                        dest.write(chunk)

                creadas.append(
                    JuegoMedia.objects.create(
                        juego=juego,
                        url=f"/static/uploads/media/{nombre_archivo}",
                        tipo='screenshot',
                        origen='manual',
                        orden=siguiente_orden + idx,
                    )
                )

            if not juego.metadata_actualizada_en:
                juego.metadata_actualizada_en = timezone.now()
                juego.save(update_fields=['metadata_actualizada_en'])

            from .sync_utils import guardar_juego_en_catalogo_global
            guardar_juego_en_catalogo_global(juego)
            return Response(
                {
                    'media_items': JuegoMediaSerializer(juego.media_items.all(), many=True).data,
                    'añadidas': len(creadas),
                },
                status=status.HTTP_201_CREATED,
            )

        return Response({'error': 'Acción no válida.'}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=True, methods=['post'], url_path='logros/manual')
    def logros_manual(self, request, pk=None):
        juego = self.get_object()
        perfil = obtener_o_crear_perfil_activo(request)

        if not getattr(perfil, 'sync_logros_activa', True):
            return Response(
                {'error': 'Has desactivado la sincronización de logros en tu perfil. Actívala para sincronizar automáticamente.'},
                status=status.HTTP_400_BAD_REQUEST
            )
        accion = (request.data.get('accion') or '').strip().lower()
        plat_id = request.data.get('plataforma_id')
        plat_obj = Plataforma.objects.filter(pk=plat_id).first() if plat_id else None

        if accion == 'crear':
            nombre = (request.data.get('nombre') or '').strip()
            descripcion = (request.data.get('descripcion') or '').strip()
            raw_obtenido = request.data.get('obtenido', False)
            obtenido = str(raw_obtenido).lower() in ('true', '1', 'yes', 'on') if isinstance(raw_obtenido, str) else bool(raw_obtenido)
            if not nombre:
                return Response({'error': 'El nombre del logro es obligatorio.'}, status=status.HTTP_400_BAD_REQUEST)

            icono_url = ''
            archivo = request.FILES.get('icono')
            if archivo:
                if archivo.size > 5 * 1024 * 1024:
                    return Response({'error': 'El icono supera el límite de 5 MB.'}, status=status.HTTP_400_BAD_REQUEST)
                ext = os.path.splitext(archivo.name)[1].lower()
                if ext not in {'.png', '.jpg', '.jpeg', '.webp', '.gif'}:
                    return Response({'error': 'Formato no soportado. Usa PNG, JPG, WEBP o GIF.'}, status=status.HTTP_400_BAD_REQUEST)
                carpeta = Path(settings.FRONTEND_DIR) / 'uploads' / 'logros'
                carpeta.mkdir(parents=True, exist_ok=True)
                nombre_archivo = f"logro_{juego.id}_{int(time.time() * 1000)}{ext}"
                with open(carpeta / nombre_archivo, 'wb+') as dest:
                    for chunk in archivo.chunks():
                        dest.write(chunk)
                icono_url = f"/static/uploads/logros/{nombre_archivo}"

            logro = LogroJuego.objects.create(
                juego=juego,
                nombre=nombre,
                descripcion=descripcion,
                icono_url=icono_url,
                origen='manual',
            )
            if plat_obj or obtenido:
                LogroUsuario.objects.create(
                    logro=logro,
                    perfil=perfil,
                    plataforma=plat_obj,
                    obtenido=obtenido,
                    fecha_obtenido=timezone.now() if obtenido else None,
                    origen='manual',
                )
            return Response(LogroJuegoSerializer(logro).data, status=status.HTTP_201_CREATED)

        if accion == 'marcar_todos':
            raw_obtenido = request.data.get('obtenido', True)
            obtenido = str(raw_obtenido).lower() in ('true', '1', 'yes', 'on') if isinstance(raw_obtenido, str) else bool(raw_obtenido)
            logros = list(LogroJuego.objects.filter(juego=juego))
            ahora = timezone.now() if obtenido else None
            for logro in logros:
                prog, created = LogroUsuario.objects.get_or_create(
                    logro=logro,
                    perfil=perfil,
                    plataforma=plat_obj,
                    defaults={'obtenido': obtenido, 'fecha_obtenido': ahora, 'origen': 'manual'},
                )
                if not created:
                    prog.obtenido = obtenido
                    prog.fecha_obtenido = ahora
                    prog.origen = 'manual'
                    prog.save(update_fields=['obtenido', 'fecha_obtenido', 'origen'])
            return Response({'obtenido': obtenido, 'total': len(logros)})

        if accion == 'toggle':
            logro_id = request.data.get('logro_id')
            logro = LogroJuego.objects.filter(pk=logro_id, juego=juego).first()
            if not logro:
                return Response({'error': 'Logro no encontrado.'}, status=status.HTTP_404_NOT_FOUND)
            prog, created = LogroUsuario.objects.get_or_create(
                logro=logro,
                perfil=perfil,
                plataforma=plat_obj,
                defaults={'obtenido': True, 'fecha_obtenido': timezone.now(), 'origen': 'manual'},
            )
            if not created:
                prog.obtenido = not prog.obtenido
                prog.fecha_obtenido = timezone.now() if prog.obtenido else None
                prog.origen = 'manual'
                prog.save(update_fields=['obtenido', 'fecha_obtenido', 'origen'])
            return Response({'logro_id': logro.id, 'obtenido': prog.obtenido})

        if accion == 'eliminar':
            logro_id = request.data.get('logro_id')
            logro = LogroJuego.objects.filter(pk=logro_id, juego=juego, origen='manual').first()
            if not logro:
                return Response({'error': 'Solo se pueden eliminar logros creados manualmente.'}, status=status.HTTP_400_BAD_REQUEST)
            _eliminar_archivo_upload_si_existe(logro.icono_url)
            logro.delete()
            return Response({'deleted': True})

        return Response({'error': 'Acción no válida.'}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=True, methods=['post'], url_path='sincronizar-logros')
    def sincronizar_logros(self, request, pk=None):
        juego = self.get_object()
        perfil = obtener_o_crear_perfil_activo(request)

        if not getattr(perfil, 'sync_logros_activa', True):
            return Response(
                {'error': 'Has desactivado la sincronización de logros en tu perfil. Actívala para sincronizar automáticamente.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Cooldown de 30 segundos para evitar saturar APIs externas
        if juego.logros_actualizados_en and (timezone.now() - juego.logros_actualizados_en).total_seconds() < 30:
            return Response(
                {'error': 'Espera unos segundos antes de volver a sincronizar.'},
                status=status.HTTP_429_TOO_MANY_REQUESTS
            )

        tiene_steam_key = bool(obtener_steam_api_key())
        tiene_psn = CuentaVinculada.objects.filter(perfil=perfil, plataforma='psn').exists()
        tiene_xbox = CuentaVinculada.objects.filter(perfil=perfil, plataforma='xbox').exists()
        if not tiene_steam_key and not tiene_psn and not tiene_xbox:
            return Response(
                {'error': 'Configura STEAM_API_KEY o vincula tu cuenta de PlayStation / Xbox en tu Perfil.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        cat_ok = False
        prog_ok = False
        try:
            sincronizar_metadata_y_media_juego(juego, forzar=False)
            if tiene_steam_key:
                cat_ok = sincronizar_logros_catalogo_steam(juego, forzar=True)
                prog_ok = sincronizar_progreso_steam_usuario(juego, perfil, forzar=True)
            if tiene_psn:
                psn_ok = sincronizar_trofeos_psn_usuario(juego, perfil, forzar=True)
                prog_ok = prog_ok or psn_ok
            if tiene_xbox:
                xbox_ok = sincronizar_logros_xbox_usuario(juego, perfil, forzar=True)
                prog_ok = prog_ok or xbox_ok
        except Exception as e:
            return Response({'error': f'No se pudo sincronizar: {str(e)}'}, status=status.HTTP_502_BAD_GATEWAY)

        return Response({
            'catalogo_actualizado': cat_ok,
            'progreso_actualizado': prog_ok,
            'logros_actualizados_en': juego.logros_actualizados_en,
        })


class JuegoPlataformaViewSet(viewsets.ModelViewSet):
    serializer_class = JuegoPlataformaSerializer

    def get_queryset(self):
        perfil = obtener_o_crear_perfil_activo(self.request)
        return JuegoPlataforma.objects.filter(juego__perfil=perfil).select_related(
            'juego', 'plataforma'
        ).prefetch_related('plataformas', 'plataformas_platinadas', 'desgloses')


class DesgloseHorasViewSet(viewsets.ModelViewSet):
    serializer_class = DesgloseHorasSerializer

    def get_queryset(self):
        perfil = obtener_o_crear_perfil_activo(self.request)
        return DesgloseHoras.objects.filter(juego_plataforma__juego__perfil=perfil)


class GrupoDesgloseViewSet(viewsets.ModelViewSet):
    serializer_class = GrupoDesgloseSerializer

    def get_queryset(self):
        perfil = obtener_o_crear_perfil_activo(self.request)
        return GrupoDesglose.objects.filter(juego_plataforma__juego__perfil=perfil).prefetch_related('desgloses')


def calcular_estadisticas_perfil(perfil):
    """Calcula estadísticas agregadas de juegos, horas, marcas y completados para un perfil."""
    total_juegos = Juego.objects.filter(perfil=perfil).count()
    total_plataformas = Plataforma.objects.count()

    total_horas_agg = DesgloseHoras.objects.filter(
        juego_plataforma__juego__perfil=perfil
    ).aggregate(total=Sum('horas'))
    total_horas = float(total_horas_agg['total'] or 0.0)

    horas_por_marca = {'PlayStation': 0.0, 'Xbox': 0.0, 'Nintendo': 0.0, 'Sega': 0.0, 'PC': 0.0}
    completados_por_marca = {'PlayStation': 0, 'Xbox': 0, 'Nintendo': 0, 'Sega': 0, 'PC': 0}

    tramos = JuegoPlataforma.objects.filter(juego__perfil=perfil).prefetch_related(
        'plataformas', 'plataformas_platinadas', 'desgloses'
    ).select_related('plataforma')

    for jp in tramos:
        marcas = set()
        for p in jp.lista_plataformas:
            if p.marca in horas_por_marca:
                marcas.add(p.marca)
        if not marcas and jp.plataforma and jp.plataforma.marca in horas_por_marca:
            marcas.add(jp.plataforma.marca)

        subtotal = float(jp.subtotal_horas)
        if marcas and subtotal > 0:
            cuota = subtotal / len(marcas)
            for m in marcas:
                horas_por_marca[m] += cuota

        for p in jp.plataformas_platinadas.all():
            if p.marca in completados_por_marca:
                completados_por_marca[p.marca] += 1

    for m in horas_por_marca:
        horas_por_marca[m] = round(horas_por_marca[m], 1)

    juegos = Juego.objects.filter(perfil=perfil).prefetch_related(
        'plataformas_asociadas__desgloses',
        'plataformas_asociadas__plataformas'
    )
    ranking = sorted(
        [{'id': j.id, 'titulo': j.titulo, 'horas': j.total_horas} for j in juegos],
        key=lambda x: x['horas'],
        reverse=True
    )[:5]

    return {
        'total_juegos': total_juegos,
        'total_plataformas': total_plataformas,
        'total_horas': round(total_horas, 1),
        'horas_por_marca': horas_por_marca,
        'completados_por_marca': completados_por_marca,
        'total_completados': sum(completados_por_marca.values()),
        'top_juegos': ranking,
    }


def construir_datos_expositores(perfil):
    """Construye los datos reales disponibles para los expositores del perfil."""
    stats = calcular_estadisticas_perfil(perfil)

    juegos_qs = Juego.objects.filter(perfil=perfil).prefetch_related(
        'plataformas_asociadas__plataformas_platinadas',
        'plataformas_asociadas__desgloses',
    )
    completados = []
    for j in juegos_qs:
        plats_plat = []
        vistos = set()
        for jp in j.plataformas_asociadas.all():
            for p in jp.plataformas_platinadas.all():
                if p.id not in vistos:
                    vistos.add(p.id)
                    plats_plat.append({'id': p.id, 'abreviatura': p.abreviatura, 'marca': p.marca})
        if plats_plat:
            completados.append({
                'id': j.id,
                'titulo': j.titulo,
                'portada_url': j.portada_url or '',
                'total_horas': j.total_horas,
                'plataformas_platinadas': plats_plat,
            })

    progresos = (
        LogroUsuario.objects.filter(perfil=perfil, obtenido=True)
        .select_related('logro', 'logro__juego', 'plataforma')
        .order_by('logro__porcentaje_global', '-actualizado_en')
    )
    logros_obtenidos = []
    logros_vistos = set()
    for pr in progresos:
        lg = pr.logro
        if lg.id in logros_vistos:
            continue
        logros_vistos.add(lg.id)
        logros_obtenidos.append({
            'logro_id': lg.id,
            'nombre': lg.nombre,
            'descripcion': lg.descripcion or '',
            'icono_url': lg.icono_url or '',
            'porcentaje_global': lg.porcentaje_global,
            'juego_id': lg.juego_id,
            'juego_titulo': lg.juego.titulo,
            'plataforma_abrev': pr.plataforma.abreviatura if pr.plataforma else '',
            'plataforma_marca': pr.plataforma.marca if pr.plataforma else 'PC',
        })

    progresos_recientes = (
        LogroUsuario.objects.filter(perfil=perfil, obtenido=True)
        .select_related('logro', 'logro__juego')
        .order_by('-fecha_obtenido', '-actualizado_en')
    )
    ultimos_logros = []
    rec_vistos = set()
    for pr in progresos_recientes:
        lg = pr.logro
        if lg.id in rec_vistos:
            continue
        rec_vistos.add(lg.id)
        fecha_ref = pr.fecha_obtenido or pr.actualizado_en
        ultimos_logros.append({
            'logro_id': lg.id,
            'nombre': lg.nombre,
            'icono_url': lg.icono_url or '',
            'porcentaje_global': lg.porcentaje_global,
            'juego_id': lg.juego_id,
            'juego_titulo': lg.juego.titulo,
            'fecha': fecha_ref.strftime('%d/%m/%Y') if fecha_ref else '',
        })
        if len(ultimos_logros) >= 12:
            break

    insignias = _calcular_insignias_perfil(perfil, stats, completados, logros_obtenidos)

    return {
        'estadisticas': stats,
        'completados': completados,
        'logros_obtenidos': logros_obtenidos,
        'ultimos_logros': ultimos_logros,
        'insignias': insignias,
    }


def _calcular_insignias_perfil(perfil, stats, completados, logros_obtenidos):
    total_horas = float(stats.get('total_horas') or 0)
    total_juegos = int(stats.get('total_juegos') or 0)
    total_platinos = len(completados)
    total_logros = len(logros_obtenidos)
    ultra_raros = sum(
        1 for l in logros_obtenidos
        if l.get('porcentaje_global') is not None and float(l['porcentaje_global']) < 5.0
    )
    marcas_en_juegos = set()
    tramos_usuario = JuegoPlataforma.objects.filter(juego__perfil=perfil).prefetch_related('plataformas').select_related('plataforma')
    for jp in tramos_usuario:
        for p in jp.lista_plataformas:
            if p.marca:
                marcas_en_juegos.add(p.marca)
        if jp.plataforma and jp.plataforma.marca:
            marcas_en_juegos.add(jp.plataforma.marca)
    num_marcas_juegos = len(marcas_en_juegos)
    num_expositores = len(perfil.expositores_json or [])
    luces = perfil.luces_json or {}
    estetica_propia = bool(
        perfil.fondo_url
        or (luces.get('color_primario') and luces.get('color_primario') != '#38bdf8')
        or (luces.get('color_secundario') and luces.get('color_secundario') != '#818cf8')
        or luces.get('modo_color') in ('uno', 'tres')
        or luces.get('animacion') == 'movimiento'
        or luces.get('tarjeta_cristal')
    )
    num_amigos = SolicitudAmistad.objects.filter(
        Q(de_perfil=perfil) | Q(para_perfil=perfil),
        estado='aceptada'
    ).count()

    definiciones = [
        # Horas
        ('h_50', 'Calentando motores', 'Acumula 50 horas jugadas', 'horas', 'bronze', total_horas >= 50, f'{int(total_horas)} / 50 h'),
        ('h_250', 'Jugador Constante', 'Acumula 250 horas jugadas', 'horas', 'silver', total_horas >= 250, f'{int(total_horas)} / 250 h'),
        ('h_1000', 'Veterano', 'Acumula 1.000 horas jugadas', 'horas', 'gold', total_horas >= 1000, f'{int(total_horas)} / 1.000 h'),
        ('h_3000', 'Leyenda del Mando', 'Acumula 3.000 horas jugadas', 'horas', 'platinum', total_horas >= 3000, f'{int(total_horas)} / 3.000 h'),
        ('h_5000', 'Maestro del Tiempo', 'Acumula 5.000 horas jugadas', 'horas', 'platinum', total_horas >= 5000, f'{int(total_horas)} / 5.000 h'),
        ('h_10000', 'Zilean', 'Acumula 10.000 horas jugadas', 'horas', 'mythic', total_horas >= 10000, f'{int(total_horas)} / 10.000 h'),
        # Biblioteca
        ('j_10', 'Estantería Inicial', 'Registra 10 juegos en tu biblioteca', 'juegos', 'bronze', total_juegos >= 10, f'{total_juegos} / 10'),
        ('j_30', 'Coleccionista', 'Registra 30 juegos en tu biblioteca', 'juegos', 'silver', total_juegos >= 30, f'{total_juegos} / 30'),
        ('j_75', 'Bibliotecario', 'Registra 75 juegos en tu biblioteca', 'juegos', 'gold', total_juegos >= 75, f'{total_juegos} / 75'),
        ('j_150', 'Archivo Histórico', 'Registra 150 juegos en tu biblioteca', 'juegos', 'platinum', total_juegos >= 150, f'{total_juegos} / 150'),
        ('j_300', 'Alejandría', 'Registra 300 juegos en tu biblioteca', 'juegos', 'mythic', total_juegos >= 300, f'{total_juegos} / 300'),
        # Platinos
        ('p_1', 'Primer Platino', 'Completa 1 juego al 100%', 'platinos', 'bronze', total_platinos >= 1, f'{total_platinos} / 1'),
        ('p_5', 'Cazador de Platinos', 'Completa 5 juegos al 100%', 'platinos', 'silver', total_platinos >= 5, f'{total_platinos} / 5'),
        ('p_15', 'Perfeccionista', 'Completa 15 juegos al 100%', 'platinos', 'gold', total_platinos >= 15, f'{total_platinos} / 15'),
        ('p_30', 'Completista Absoluto', 'Completa 30 juegos al 100%', 'platinos', 'platinum', total_platinos >= 30, f'{total_platinos} / 30'),
        ('p_50', 'Rey de Reyes', 'Completa 50 juegos al 100%', 'platinos', 'mythic', total_platinos >= 50, f'{total_platinos} / 50'),
        ('p_100', 'Mr. Midas', 'Completa 100 juegos al 100%', 'platinos', 'mythic', total_platinos >= 100, f'{total_platinos} / 100'),
        # Logros
        ('l_10', 'Primeros Pasos', 'Obtén 10 logros o trofeos', 'logros', 'bronze', total_logros >= 10, f'{total_logros} / 10'),
        ('l_100', 'Cazalogros', 'Obtén 100 logros o trofeos', 'logros', 'silver', total_logros >= 100, f'{total_logros} / 100'),
        ('l_500', 'Vitrinas de acero', 'Obtén más de 500 logros o trofeos', 'logros', 'gold', total_logros >= 500, f'{total_logros} / 500'),
        ('l_1000', 'Mr. Champions', 'Obtén más de 1.000 logros o trofeos', 'logros', 'mythic', total_logros >= 1000, f'{total_logros} / 1.000'),
        ('l_ultra1', 'Élite', 'Consigue 1 logro Ultra raro (< 5%)', 'logros', 'gold', ultra_raros >= 1, f'{ultra_raros} / 1'),
        ('l_ultra5', 'Imposible', 'Consigue 5 logros Ultra raros (< 5%)', 'logros', 'mythic', ultra_raros >= 5, f'{ultra_raros} / 5'),
        # Variedad y social
        ('v_multi', 'Multiplataforma', 'Ten juegos en 2 o más marcas distintas', 'social', 'silver', num_marcas_juegos >= 2, f'{num_marcas_juegos} / 2 marcas'),
        ('v_mares', 'Los siete mares', 'Ten juegos en 4 o más marcas (PC, PlayStation, Xbox, Nintendo...)', 'social', 'gold', num_marcas_juegos >= 4, f'{num_marcas_juegos} / 4 marcas'),
        ('s_expo', 'Escaparate Listo', 'Añade al menos 1 expositor en tu perfil', 'social', 'bronze', num_expositores >= 1, f'{num_expositores} / 1'),
        ('s_estetica', 'Estética Propia', 'Personaliza las luces o el fondo del perfil', 'social', 'silver', estetica_propia, 'Listo' if estetica_propia else 'Pendiente'),
        ('s_amigo', 'Sociable', 'Agrega al menos 1 amigo', 'social', 'bronze', num_amigos >= 1, f'{num_amigos} / 1'),
    ]

    return [
        {
            'id': bid,
            'nombre': nombre,
            'descripcion': desc,
            'categoria': cat,
            'tier': tier,
            'desbloqueada': bool(ok),
            'progreso': prog,
        }
        for bid, nombre, desc, cat, tier, ok, prog in definiciones
    ]


class EstadisticasView(APIView):
    """
    Endpoint que devuelve datos agregados para la barra de estadísticas
    y gráficos del frontend, filtrados por la cuenta activa.
    """
    def get(self, request):
        perfil = obtener_o_crear_perfil_activo(request)
        return Response(calcular_estadisticas_perfil(perfil))


def _serializar_perfil_completo(perfil):
    data = PerfilSerializer(perfil).data
    data['expositores_datos'] = construir_datos_expositores(perfil)
    return data


class PerfilView(APIView):
    def get(self, request):
        perfil = obtener_o_crear_perfil_activo(request)
        return Response(_serializar_perfil_completo(perfil))

    def patch(self, request):
        perfil = obtener_o_crear_perfil_activo(request)
        serializer = PerfilSerializer(perfil, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response(_serializar_perfil_completo(perfil))
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class RerollAvatarView(APIView):
    def post(self, request):
        perfil = obtener_o_crear_perfil_activo(request)
        asegurar_avatar_perfil(perfil, forzar_nuevo=True)
        return Response(_serializar_perfil_completo(perfil))


class RestaurarAvatarView(APIView):
    def post(self, request):
        perfil = obtener_o_crear_perfil_activo(request)
        foto_url = request.data.get('foto_url')
        if not foto_url:
            return Response({'error': 'Debes indicar la foto_url a restaurar.'}, status=status.HTTP_400_BAD_REQUEST)
        try:
            restaurar_avatar_perfil(perfil, foto_url)
            return Response(_serializar_perfil_completo(perfil))
        except ValueError as e:
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)


from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator
from .authentication import CsrfExemptSessionAuthentication


@method_decorator(csrf_exempt, name='dispatch')
class AuthStatusView(APIView):
    authentication_classes = [CsrfExemptSessionAuthentication]
    permission_classes = []

    def get(self, request):
        if request.user.is_authenticated:
            perfil = obtener_o_crear_perfil_activo(request)
            return Response({
                'authenticated': True,
                'perfil': PerfilSerializer(perfil).data
            })
        return Response({'authenticated': False})


@method_decorator(csrf_exempt, name='dispatch')
class RegistroView(APIView):
    authentication_classes = [CsrfExemptSessionAuthentication]
    permission_classes = []

    def post(self, request):
        if not verificar_rate_limit(request, 'registro', max_intentos=6, ventana_seg=60):
            return Response(
                {'error': 'Demasiados intentos de registro. Espera un minuto.'},
                status=status.HTTP_429_TOO_MANY_REQUESTS
            )
        serializer = RegistroSerializer(data=request.data)
        if serializer.is_valid():
            perfil = serializer.save()
            asegurar_avatar_perfil(perfil)
            login(request, perfil.user)

            # Opción de mantener la sesión abierta 15 días mediante cookie
            recordar = request.data.get('recordar', False)
            if recordar:
                request.session.set_expiry(15 * 24 * 60 * 60)  # 15 días en segundos
            else:
                request.session.set_expiry(0)  # Expira al cerrar el navegador

            return Response(PerfilSerializer(perfil).data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@method_decorator(csrf_exempt, name='dispatch')
class LoginView(APIView):
    authentication_classes = [CsrfExemptSessionAuthentication]
    permission_classes = []

    def post(self, request):
        if not verificar_rate_limit(request, 'login', max_intentos=10, ventana_seg=60):
            return Response(
                {'error': 'Demasiados intentos de inicio de sesión. Espera un minuto.'},
                status=status.HTTP_429_TOO_MANY_REQUESTS
            )
        identifier = (
            request.data.get('identifier')
            or request.data.get('email')
            or request.data.get('nickname')
            or request.data.get('username')
            or ''
        ).strip()
        password = request.data.get('password') or ''
        if not identifier or not password:
            return Response({'error': 'Debes introducir usuario/correo y contraseña.'}, status=status.HTTP_400_BAD_REQUEST)

        user_obj = (
            User.objects.filter(email__iexact=identifier).first()
            or User.objects.filter(username__iexact=identifier.lstrip('@')).first()
        )
        if not user_obj:
            perfil_match = Perfil.objects.filter(nickname__iexact=identifier).select_related('user').first()
            if perfil_match:
                user_obj = perfil_match.user

        user = authenticate(request, username=user_obj.username, password=password) if user_obj else None
        if not user:
            return Response({'error': 'Credenciales incorrectas. Comprueba tu usuario/correo y contraseña.'}, status=status.HTTP_401_UNAUTHORIZED)

        login(request, user)

        # Opción de mantener la sesión abierta 15 días mediante cookie
        recordar = request.data.get('recordar', False)
        if recordar:
            request.session.set_expiry(15 * 24 * 60 * 60)  # 15 días en segundos
        else:
            request.session.set_expiry(0)  # Expira al cerrar el navegador

        perfil = obtener_o_crear_perfil_activo(request)
        return Response(PerfilSerializer(perfil).data)


@method_decorator(csrf_exempt, name='dispatch')
class LogoutView(APIView):
    authentication_classes = [CsrfExemptSessionAuthentication]
    permission_classes = []

    def get(self, request):
        if request.user.is_authenticated:
            Perfil.objects.filter(user=request.user).update(ultima_actividad=None)
        logout(request)
        response = Response({'detail': 'Sesión cerrada correctamente.'})
        response.delete_cookie('sessionid')
        response.delete_cookie('secuestrhours_remember')
        return response

    def post(self, request):
        if request.user.is_authenticated:
            Perfil.objects.filter(user=request.user).update(ultima_actividad=None)
        logout(request)
        response = Response({'detail': 'Sesión cerrada correctamente.'})
        response.delete_cookie('sessionid')
        response.delete_cookie('secuestrhours_remember')
        return response


@method_decorator(csrf_exempt, name='dispatch')
class CheckNicknameView(APIView):
    authentication_classes = [CsrfExemptSessionAuthentication]
    permission_classes = []

    def get(self, request):
        nick = (request.query_params.get('nickname') or '').strip()
        if not nick:
            return Response({'available': False, 'message': 'Introduce un nickname.'})
        if not nick.startswith('@'):
            nick = f'@{nick}'
        if len(nick) < 3:
            return Response({'available': False, 'message': 'Mínimo 3 caracteres.'})
        
        existe = Perfil.objects.filter(nickname__iexact=nick).exists()
        if existe:
            return Response({'available': False, 'message': 'Este nickname ya está en uso.'})
        return Response({'available': True, 'nickname': nick, 'message': '¡Nickname disponible!'})


@method_decorator(csrf_exempt, name='dispatch')
class SolicitarRecuperacionView(APIView):
    authentication_classes = [CsrfExemptSessionAuthentication]
    permission_classes = []

    def post(self, request):
        if not verificar_rate_limit(request, 'login', max_intentos=10, ventana_seg=60):
            return Response(
                {'error': 'Demasiados intentos de inicio de sesión. Espera un minuto.'},
                status=status.HTTP_429_TOO_MANY_REQUESTS
            )
        identifier = (
            request.data.get('identifier')
            or request.data.get('email')
            or request.data.get('nickname')
            or ''
        ).strip()
        if not identifier:
            return Response({'error': 'Debes indicar tu correo o tu @nickname.'}, status=status.HTTP_400_BAD_REQUEST)

        user_obj = (
            User.objects.filter(email__iexact=identifier).first()
            or User.objects.filter(username__iexact=identifier.lstrip('@')).first()
        )
        if not user_obj:
            perfil = Perfil.objects.filter(nickname__iexact=identifier).select_related('user').first()
            if perfil:
                user_obj = perfil.user

        if not user_obj:
            return Response({'error': 'No existe ninguna cuenta asociada a este usuario o correo.'}, status=status.HTTP_404_NOT_FOUND)

        # Invalidar automáticamente todos los códigos anteriores de este usuario
        CodigoRecuperacion.objects.filter(user=user_obj, usado=False).update(usado=True)

        # Generar código de 6 dígitos aleatorio
        codigo = f"{random.randint(100000, 999999)}"
        CodigoRecuperacion.objects.create(user=user_obj, codigo=codigo)

        email_destino = user_obj.email or f"{user_obj.username}@secuestrhours.local"
        nombre_usuario = user_obj.perfil.nickname if hasattr(user_obj, 'perfil') and user_obj.perfil.nickname else user_obj.username
        asunto = f"Código de recuperación: {codigo} - SecuestrHours"

        html_body = f"""<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8">
  <style>
    body {{ margin: 0; padding: 0; background-color: #0b0f17; font-family: 'Segoe UI', Arial, sans-serif; color: #f0f6fc; }}
    .container {{ max-width: 540px; margin: 30px auto; background: #161b22; border: 1px solid rgba(255,255,255,0.1); border-radius: 18px; padding: 35px 30px; box-shadow: 0 10px 30px rgba(0,0,0,0.5); }}
    .brand {{ text-align: center; margin-bottom: 25px; }}
    .brand h1 {{ font-size: 26px; margin: 0; color: #f0f6fc; font-weight: 800; }}
    .brand span {{ color: #38bdf8; }}
    .badge {{ display: inline-block; padding: 6px 14px; background: rgba(99, 102, 241, 0.15); border: 1px solid rgba(129, 140, 248, 0.3); border-radius: 30px; color: #818cf8; font-size: 13px; font-weight: 600; margin-bottom: 16px; }}
    .content {{ font-size: 15px; line-height: 1.6; color: #c9d1d9; text-align: center; }}
    .code-box {{ margin: 28px 0; padding: 22px; background: #0d1117; border: 2px dashed #818cf8; border-radius: 14px; text-align: center; }}
    .code-number {{ font-family: 'Courier New', Courier, monospace; font-size: 42px; font-weight: 900; letter-spacing: 12px; color: #38bdf8; margin: 0; text-shadow: 0 0 16px rgba(56, 189, 248, 0.4); }}
    .expiry {{ font-size: 13px; color: #8b949e; margin-top: 10px; font-weight: 500; }}
    .footer {{ margin-top: 30px; padding-top: 20px; border-top: 1px solid rgba(255,255,255,0.08); font-size: 12px; color: #6e7681; text-align: center; }}
  </style>
</head>
<body>
  <div class="container">
    <div class="brand">
      <div class="badge">Seguridad de la cuenta</div>
      <h1>Secuestr<span>Hours</span></h1>
    </div>
    <div class="content">
      <p>Hola <strong>{nombre_usuario}</strong>,</p>
      <p>Has solicitado restablecer la contraseña de tu cuenta. Introduce este código de 6 dígitos en la aplicación:</p>
      <div class="code-box">
        <div class="code-number">{codigo}</div>
        <div class="expiry">⏱️ Válido durante 15 minutos</div>
      </div>
      <p style="font-size: 13px; color: #8b949e;">Si tú no has solicitado este cambio o pides un nuevo código, este código quedará invalidado de inmediato.</p>
    </div>
    <div class="footer">
      SecuestrHours · Gestor de Horas de Videojuegos · Mensaje automático de seguridad
    </div>
  </div>
</body>
</html>"""

        remitente = getattr(settings, 'DEFAULT_FROM_EMAIL', 'soporte@secuestrhours.local')
        es_modo_local = not bool(getattr(settings, 'EMAIL_HOST_USER', ''))

        try:
            send_mail(
                asunto,
                f"Tu código de recuperación de contraseña es: {codigo} (válido durante 15 minutos).",
                remitente,
                [email_destino],
                html_message=html_body,
                fail_silently=False
            )
        except Exception as e:
            es_modo_local = True

        # Imprimir siempre de manera destacada en la terminal para desarrollo
        print("\n" + "="*65)
        print("[SECUESTRHOURS] CÓDIGO DE RECUPERACIÓN GENERADO:")
        print(f"  Cuenta:     {user_obj.username} ({nombre_usuario})")
        print(f"  Destino:    {email_destino}")
        print(f"  CÓDIGO:     >>> {codigo} <<< (Válido 15 min)")
        print(f"  Modo local: {'Sí (sin SMTP configurado)' if es_modo_local else 'No (enviado vía SMTP)'}")
        print("="*65 + "\n")

        # Enmascarar correo para privacidad visual en el formulario
        partes = email_destino.split('@')
        if len(partes) == 2:
            nom, dom = partes
            if len(nom) <= 2:
                enmascarado = nom[0] + "***@" + dom
            else:
                enmascarado = nom[0] + "***" + nom[-1] + "@" + dom
        else:
            enmascarado = email_destino

        payload_resp = {
            'success': True,
            'mensaje': f'Código de 6 dígitos generado para {enmascarado}',
            'email_enmascarado': enmascarado,
            'identifier': identifier,
            'es_modo_local': es_modo_local,
        }
        if es_modo_local:
            payload_resp['codigo_dev'] = codigo
        return Response(payload_resp)


@method_decorator(csrf_exempt, name='dispatch')
class ConfirmarRecuperacionView(APIView):
    authentication_classes = [CsrfExemptSessionAuthentication]
    permission_classes = []

    def post(self, request):
        if not verificar_rate_limit(request, 'login', max_intentos=10, ventana_seg=60):
            return Response(
                {'error': 'Demasiados intentos de inicio de sesión. Espera un minuto.'},
                status=status.HTTP_429_TOO_MANY_REQUESTS
            )
        identifier = (request.data.get('identifier') or '').strip()
        codigo = (request.data.get('codigo') or '').strip()
        new_password = request.data.get('new_password') or ''
        confirm_password = request.data.get('confirm_password') or ''

        if not identifier or not codigo:
            return Response({'error': 'Debes indicar el usuario/correo y el código de 6 dígitos.'}, status=status.HTTP_400_BAD_REQUEST)

        if not new_password or len(new_password) < 6:
            return Response({'error': 'La nueva contraseña debe tener al menos 6 caracteres.'}, status=status.HTTP_400_BAD_REQUEST)

        if new_password != confirm_password:
            return Response({'error': 'Las contraseñas no coinciden.'}, status=status.HTTP_400_BAD_REQUEST)

        user_obj = (
            User.objects.filter(email__iexact=identifier).first()
            or User.objects.filter(username__iexact=identifier.lstrip('@')).first()
        )
        if not user_obj:
            perfil = Perfil.objects.filter(nickname__iexact=identifier).select_related('user').first()
            if perfil:
                user_obj = perfil.user

        if not user_obj:
            return Response({'error': 'Cuenta no encontrada.'}, status=status.HTTP_404_NOT_FOUND)

        codigo_obj = CodigoRecuperacion.objects.filter(
            user=user_obj,
            codigo=codigo,
            usado=False
        ).first()

        if not codigo_obj:
            return Response({'error': 'El código de 6 dígitos es incorrecto o ha quedado invalidado por un reenvío.'}, status=status.HTTP_400_BAD_REQUEST)

        # Comprobar caducidad (15 minutos)
        if timezone.now() - codigo_obj.creado_en > datetime.timedelta(minutes=15):
            codigo_obj.usado = True
            codigo_obj.save()
            return Response({'error': 'El código ha caducado (límite 15 minutos). Solicita uno nuevo.'}, status=status.HTTP_400_BAD_REQUEST)

        # Actualizar contraseña
        user_obj.set_password(new_password)
        user_obj.save()

        # Marcar código como usado
        codigo_obj.usado = True
        codigo_obj.save()

        # Iniciar sesión automáticamente
        login(request, user_obj)
        perfil = obtener_o_crear_perfil_activo(request)

        return Response({
            'success': True,
            'mensaje': '¡Contraseña restablecida con éxito! Has iniciado sesión.',
            'perfil': PerfilSerializer(perfil).data
        })


def _serializar_perfil_amigo(perfil, ahora=None):
    ahora = ahora or timezone.now()
    es_online = bool(
        perfil.ultima_actividad and (ahora - perfil.ultima_actividad).total_seconds() <= 75
    )
    return {
        'id': perfil.id,
        'nickname': perfil.nickname,
        'nombre_real': perfil.nombre_real or '',
        'foto_url': perfil.foto_url or '/static/avatars/avatar_default.png',
        'online': es_online,
    }


class AmigosView(APIView):
    def get(self, request):
        if not request.user.is_authenticated:
            return Response({'error': 'Debes iniciar sesión.'}, status=status.HTTP_401_UNAUTHORIZED)

        perfil = obtener_o_crear_perfil_activo(request)
        ahora = timezone.now()

        aceptadas = SolicitudAmistad.objects.filter(
            Q(de_perfil=perfil) | Q(para_perfil=perfil),
            estado='aceptada'
        ).select_related('de_perfil', 'para_perfil')

        amigos_map = {}
        for sol in aceptadas:
            otro = sol.para_perfil if sol.de_perfil_id == perfil.id else sol.de_perfil
            if otro.id not in amigos_map:
                amigos_map[otro.id] = _serializar_perfil_amigo(otro, ahora)

        amigos_data = sorted(
            amigos_map.values(),
            key=lambda a: (not a['online'], (a['nombre_real'] or a['nickname']).lower())
        )

        pendientes = SolicitudAmistad.objects.filter(
            para_perfil=perfil,
            estado='pendiente'
        ).select_related('de_perfil')

        solicitudes_data = [
            {
                'id': sol.id,
                'de_perfil': _serializar_perfil_amigo(sol.de_perfil, ahora),
                'creado_en': sol.creado_en,
            }
            for sol in pendientes
        ]

        return Response({
            'amigos': amigos_data,
            'solicitudes_recibidas': solicitudes_data,
        })


class SolicitarAmistadView(APIView):
    def post(self, request):
        if not request.user.is_authenticated:
            return Response({'error': 'Debes iniciar sesión.'}, status=status.HTTP_401_UNAUTHORIZED)

        mi_perfil = obtener_o_crear_perfil_activo(request)
        raw_nick = (request.data.get('nickname') or '').strip()
        nick_limpio = raw_nick.lstrip('@').strip()
        if not nick_limpio:
            return Response({'error': 'Introduce un nickname válido.'}, status=status.HTTP_400_BAD_REQUEST)

        nick_con_arroba = f"@{nick_limpio}"
        destino = Perfil.objects.filter(nickname__iexact=nick_con_arroba).first()
        if not destino:
            return Response(
                {'error': f'No existe ningún usuario con el nickname {nick_con_arroba}.'},
                status=status.HTTP_404_NOT_FOUND
            )

        if destino.id == mi_perfil.id:
            return Response(
                {'error': 'No puedes enviarte una solicitud de amistad a ti mismo.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        existente = SolicitudAmistad.objects.filter(
            Q(de_perfil=mi_perfil, para_perfil=destino) | Q(de_perfil=destino, para_perfil=mi_perfil)
        ).first()

        if existente:
            if existente.estado == 'aceptada':
                return Response(
                    {'error': f'Ya eres amigo de {destino.nickname}.'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            if existente.estado == 'pendiente':
                if existente.de_perfil_id == mi_perfil.id:
                    return Response(
                        {'error': f'Ya has enviado una solicitud pendiente a {destino.nickname}.'},
                        status=status.HTTP_400_BAD_REQUEST
                    )
                return Response(
                    {'error': f'{destino.nickname} ya te ha enviado una solicitud. Revísala en la campana.'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            if existente.estado == 'rechazada':
                existente.de_perfil = mi_perfil
                existente.para_perfil = destino
                existente.estado = 'pendiente'
                existente.creado_en = timezone.now()
                existente.save()
                return Response(
                    {'success': True, 'mensaje': f'Solicitud de amistad enviada a {destino.nickname}.'},
                    status=status.HTTP_201_CREATED
                )

        SolicitudAmistad.objects.create(
            de_perfil=mi_perfil,
            para_perfil=destino,
            estado='pendiente'
        )
        return Response(
            {'success': True, 'mensaje': f'Solicitud de amistad enviada a {destino.nickname}.'},
            status=status.HTTP_201_CREATED
        )


class ResponderAmistadView(APIView):
    def post(self, request):
        if not request.user.is_authenticated:
            return Response({'error': 'Debes iniciar sesión.'}, status=status.HTTP_401_UNAUTHORIZED)

        mi_perfil = obtener_o_crear_perfil_activo(request)
        solicitud_id = request.data.get('solicitud_id')
        accion = (request.data.get('accion') or '').strip().lower()

        if accion not in ('aceptar', 'denegar'):
            return Response({'error': 'Acción no válida.'}, status=status.HTTP_400_BAD_REQUEST)

        sol = SolicitudAmistad.objects.filter(
            id=solicitud_id,
            para_perfil=mi_perfil,
            estado='pendiente'
        ).select_related('de_perfil').first()

        if not sol:
            return Response({'error': 'Solicitud no encontrada o ya procesada.'}, status=status.HTTP_404_NOT_FOUND)

        if accion == 'aceptar':
            sol.estado = 'aceptada'
            sol.save()
            return Response({'success': True, 'mensaje': f'Ahora eres amigo de {sol.de_perfil.nickname}.'})

        sol.estado = 'rechazada'
        sol.save()
        return Response({'success': True, 'mensaje': f'Solicitud de {sol.de_perfil.nickname} denegada.'})


@method_decorator(csrf_exempt, name='dispatch')
class OfflineBeaconView(APIView):
    authentication_classes = [CsrfExemptSessionAuthentication]
    permission_classes = []

    def post(self, request):
        if request.user.is_authenticated:
            Perfil.objects.filter(user=request.user).update(ultima_actividad=None)
        return Response({'ok': True})


class AmigoPerfilView(APIView):
    def get(self, request, perfil_id):
        if not request.user.is_authenticated:
            return Response({'error': 'Debes iniciar sesión.'}, status=status.HTTP_401_UNAUTHORIZED)

        mi_perfil = obtener_o_crear_perfil_activo(request)
        if perfil_id != mi_perfil.id:
            es_amigo = SolicitudAmistad.objects.filter(
                Q(de_perfil=mi_perfil, para_perfil_id=perfil_id) |
                Q(de_perfil_id=perfil_id, para_perfil=mi_perfil),
                estado='aceptada'
            ).exists()
            if not es_amigo:
                return Response(
                    {'error': 'No tienes permiso para ver este perfil.'},
                    status=status.HTTP_403_FORBIDDEN
                )

        amigo = Perfil.objects.filter(pk=perfil_id).first()
        if not amigo:
            return Response({'error': 'Perfil no encontrado.'}, status=status.HTTP_404_NOT_FOUND)

        data = _serializar_perfil_amigo(amigo)
        data['biografia'] = amigo.biografia or ''
        data['banner_url'] = amigo.banner_url or ''
        data['fondo_url'] = amigo.fondo_url or ''
        data['expositores_json'] = amigo.expositores_json or []
        data['luces_json'] = amigo.luces_json or {}
        data['expositores_datos'] = construir_datos_expositores(amigo)
        return Response(data)


def _eliminar_archivo_upload_si_existe(url_relativa):
    if not url_relativa or not url_relativa.startswith('/static/uploads/'):
        return
    rel = url_relativa.replace('/static/', '', 1).lstrip('/')
    ruta = Path(settings.FRONTEND_DIR) / rel
    try:
        if ruta.is_file():
            ruta.unlink()
    except OSError:
        pass


class PerfilMediaView(APIView):
    ALLOWED_EXTS = {'.png', '.jpg', '.jpeg', '.webp', '.gif'}
    MAX_SIZE_BYTES = 5 * 1024 * 1024  # 5 MB

    def post(self, request):
        perfil = obtener_o_crear_perfil_activo(request)
        tipo = (request.data.get('tipo') or '').strip().lower()
        archivo = request.FILES.get('archivo')

        if tipo not in ('avatar', 'banner', 'fondo'):
            return Response({'error': 'Tipo de imagen no válido.'}, status=status.HTTP_400_BAD_REQUEST)
        if not archivo:
            return Response({'error': 'Debes seleccionar una imagen.'}, status=status.HTTP_400_BAD_REQUEST)
        if archivo.size > self.MAX_SIZE_BYTES:
            return Response({'error': 'La imagen supera el límite de 5 MB.'}, status=status.HTTP_400_BAD_REQUEST)

        ext = os.path.splitext(archivo.name)[1].lower()
        if ext not in self.ALLOWED_EXTS:
            return Response(
                {'error': 'Formato no soportado. Usa PNG, JPG, WEBP o GIF.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        subcarpeta = 'avatars' if tipo == 'avatar' else ('banners' if tipo == 'banner' else 'fondos')
        carpeta_destino = Path(settings.FRONTEND_DIR) / 'uploads' / subcarpeta
        carpeta_destino.mkdir(parents=True, exist_ok=True)

        nombre_archivo = f"{tipo}_{perfil.id}_{int(time.time() * 1000)}{ext}"
        ruta_destino = carpeta_destino / nombre_archivo
        with open(ruta_destino, 'wb+') as dest:
            for chunk in archivo.chunks():
                dest.write(chunk)

        nueva_url = f"/static/uploads/{subcarpeta}/{nombre_archivo}"

        if tipo == 'avatar':
            _eliminar_archivo_upload_si_existe(perfil.foto_url)
            perfil.foto_url = nueva_url
            perfil.save(update_fields=['foto_url'])
        elif tipo == 'banner':
            _eliminar_archivo_upload_si_existe(perfil.banner_url)
            perfil.banner_url = nueva_url
            perfil.save(update_fields=['banner_url'])
        else:
            _eliminar_archivo_upload_si_existe(perfil.fondo_url)
            perfil.fondo_url = nueva_url
            perfil.save(update_fields=['fondo_url'])

        return Response(_serializar_perfil_completo(perfil))

    def delete(self, request):
        perfil = obtener_o_crear_perfil_activo(request)
        tipo = (request.data.get('tipo') or request.query_params.get('tipo') or '').strip().lower()

        if tipo not in ('avatar', 'banner', 'fondo'):
            return Response({'error': 'Tipo de imagen no válido.'}, status=status.HTTP_400_BAD_REQUEST)

        if tipo == 'avatar':
            _eliminar_archivo_upload_si_existe(perfil.foto_url)
            perfil.foto_url = ''
            perfil.save(update_fields=['foto_url'])
            asegurar_avatar_perfil(perfil)
        elif tipo == 'banner':
            _eliminar_archivo_upload_si_existe(perfil.banner_url)
            perfil.banner_url = ''
            perfil.save(update_fields=['banner_url'])
        else:
            _eliminar_archivo_upload_si_existe(perfil.fondo_url)
            perfil.fondo_url = ''
            perfil.save(update_fields=['fondo_url'])

        return Response(_serializar_perfil_completo(perfil))


class IGDBBuscarView(APIView):
    def get(self, request):
        query = (request.query_params.get('q') or '').strip()
        if len(query) < 2:
            return Response([])
        try:
            resultados = buscar_juegos_unificado(query, limit=10)
            return Response(resultados)
        except Exception as e:
            return Response(
                {'error': f'Error consultando catálogo de juegos: {str(e)}'},
                status=status.HTTP_502_BAD_GATEWAY
            )


class CuentasVinculadasView(APIView):
    def _serializar(self, perfil):
        cuentas = CuentaVinculada.objects.filter(perfil=perfil)
        return {
            'cuentas': [
                {
                    'plataforma': c.plataforma,
                    'external_user_id': c.external_user_id,
                    'display_name': c.display_name,
                    'ultima_sincronizacion': c.ultima_sincronizacion,
                }
                for c in cuentas
            ],
            'steam_api_configurada': bool(obtener_steam_api_key()),
            'rawg_api_configurada': bool(_leer_variable_env('RAWG_API_KEY')),
            'xbox_api_configurada': bool(obtener_credenciales_xbox()[0]),
        }

    def get(self, request):
        perfil = obtener_o_crear_perfil_activo(request)
        return Response(self._serializar(perfil))

    def post(self, request):
        perfil = obtener_o_crear_perfil_activo(request)
        plataforma = (request.data.get('plataforma') or '').strip().lower()
        identificador = (request.data.get('identificador') or '').strip()

        if plataforma == 'steam':
            try:
                steam_id, personaname = resolver_steam_id(identificador)
            except ValueError as e:
                return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)
            except RuntimeError as e:
                return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)
            except Exception as e:
                return Response({'error': f'Error conectando con Steam: {str(e)}'}, status=status.HTTP_502_BAD_GATEWAY)

            CuentaVinculada.objects.update_or_create(
                perfil=perfil,
                plataforma='steam',
                defaults={
                    'external_user_id': steam_id,
                    'display_name': personaname,
                    'ultima_sincronizacion': timezone.now(),
                }
            )
            return Response(self._serializar(perfil))

        if plataforma == 'psn':
            try:
                account_id, online_id, token_limpio = vincular_psn_npsso(identificador)
            except ValueError as e:
                return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)
            except Exception as e:
                return Response({'error': f'Error conectando con PlayStation: {str(e)}'}, status=status.HTTP_502_BAD_GATEWAY)

            CuentaVinculada.objects.update_or_create(
                perfil=perfil,
                plataforma='psn',
                defaults={
                    'external_user_id': account_id,
                    'display_name': online_id,
                    'access_token': token_limpio,
                    'ultima_sincronizacion': timezone.now(),
                }
            )
            return Response(self._serializar(perfil))

        return Response({'error': 'Plataforma no soportada.'}, status=status.HTTP_400_BAD_REQUEST)

    def delete(self, request):
        perfil = obtener_o_crear_perfil_activo(request)
        plataforma = (request.data.get('plataforma') or request.query_params.get('plataforma') or '').strip().lower()
        CuentaVinculada.objects.filter(perfil=perfil, plataforma=plataforma).delete()
        return Response(self._serializar(perfil))


class XboxOAuthStartView(APIView):
    def get(self, request):
        from django.core import signing

        perfil = obtener_o_crear_perfil_activo(request)
        host = request.get_host().split(':')[0].lower()
        origin = f"{request.scheme}://{request.get_host()}"

        # Microsoft solo permite HTTP sin TLS en localhost o 127.0.0.1
        if _leer_variable_env('XBOX_REDIRECT_URI'):
            redirect_uri = _leer_variable_env('XBOX_REDIRECT_URI')
        elif host == 'localhost':
            redirect_uri = request.build_absolute_uri('/api/xbox/callback/')
        else:
            redirect_uri = 'http://localhost:8000/api/xbox/callback/'

        state_token = signing.dumps(
            {'perfil_id': perfil.id, 'origin': origin, 'redirect_uri': redirect_uri},
            salt='xbox-oauth'
        )

        try:
            auth_url = generar_url_oauth_xbox(redirect_uri, state_token)
        except RuntimeError as e:
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)

        return Response({'auth_url': auth_url})


class XboxOAuthCallbackView(APIView):
    permission_classes = []

    def get(self, request):
        from django.shortcuts import redirect
        from django.core import signing

        code = request.query_params.get('code') or ''
        state = request.query_params.get('state') or ''
        if not code or not state:
            return redirect('/?xbox_error=state_invalido')

        try:
            payload = signing.loads(state, salt='xbox-oauth', max_age=600)
            perfil_id = payload['perfil_id']
            origin = payload.get('origin') or ''
            redirect_uri = payload.get('redirect_uri') or request.build_absolute_uri('/api/xbox/callback/')
        except Exception:
            return redirect('/?xbox_error=state_invalido')

        perfil = Perfil.objects.filter(pk=perfil_id).first()
        if not perfil:
            return redirect(f'{origin}/?xbox_error=perfil_no_encontrado')

        try:
            res = intercambiar_codigo_xbox(code, redirect_uri)
            CuentaVinculada.objects.update_or_create(
                perfil=perfil,
                plataforma='xbox',
                defaults={
                    'external_user_id': res['xuid'],
                    'display_name': res['gamertag'],
                    'access_token': res['access_token'],
                    'refresh_token': res['refresh_token'],
                    'token_expira_en': res['token_expira_en'],
                    'ultima_sincronizacion': timezone.now(),
                }
            )
            return redirect(f'{origin}/?xbox_linked=1')
        except Exception as e:
            import urllib.parse
            print('XBOX CALLBACK ERROR:', repr(e))
            if hasattr(e, 'read'):
                try:
                    print('XBOX ERROR BODY:', e.read().decode('utf-8', errors='ignore'))
                except Exception:
                    pass
            msg = urllib.parse.quote(str(e)[:120])
            return redirect(f'{origin}/?xbox_error={msg}')

