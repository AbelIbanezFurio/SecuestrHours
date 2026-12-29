import os
import re
import datetime
import threading
import concurrent.futures
from pathlib import Path
from django.conf import settings
from django.core.cache import cache
from django.utils import timezone


def leer_variable_env(clave, default=''):
    """Lee una variable desde el entorno o desde los archivos .env del backend."""
    val = os.environ.get(clave, '').strip()
    if val:
        return val

    base_dir = Path(settings.BASE_DIR)
    for filename in ('clientIDyclientSecret.env', '.env'):
        env_path = base_dir / filename
        if not env_path.is_file():
            continue
        try:
            for line in env_path.read_text(encoding='utf-8').splitlines():
                line = line.strip()
                if not line or line.startswith('#') or '=' not in line:
                    continue
                k, v = line.split('=', 1)
                if k.strip() == clave:
                    return v.strip().strip('"').strip("'")
        except OSError:
            pass

    return default


def extraer_titulo_y_anio(titulo):
    """Separa un posible año entre paréntesis al final, ej. 'God of War (2018)' -> ('God of War', 2018)."""
    texto = (titulo or '').strip()
    m = re.search(r'\(\s*((?:19|20)\d{2})\s*\)\s*$', texto)
    if m:
        return texto[:m.start()].strip(), int(m.group(1))
    return texto, None


def normalizar_titulo(titulo):
    """Normaliza un título de videojuego para comparación flexible entre APIs."""
    return re.sub(r'[^a-z0-9]+', '', (titulo or '').lower())


_SUFIJOS_EDICION_PERMITIDOS = (
    'edition', 'remastered', 'remake', 'definitive', 'complete', 'goty',
    'gameoftheyear', 'deluxe', 'standard', 'ultimate', 'enhanced', 'hd',
    'playstation', 'playstation4', 'playstation5', 'ps4', 'ps5',
    'xbox', 'xboxone', 'xboxseries', 'forwindows', 'windows', 'windows10',
    'bedrock', 'java', 'console', 'pc', 'switch',
)


def titulos_coinciden(titulo_a, titulo_b):
    """
    Compara dos títulos permitiendo únicamente coincidencia exacta o sufijos de
    edición/plataforma (ej. 'PlayStation 4 Edition'), o año entre paréntesis al
    final (ej. 'God of War (2018)' vs 'God of War'), evitando falsos positivos
    entre entregas o spin-offs (ej. 'Minecraft' vs 'Minecraft Dungeons/Legends').
    """
    base_a, anio_a = extraer_titulo_y_anio(titulo_a)
    base_b, anio_b = extraer_titulo_y_anio(titulo_b)
    if anio_a and anio_b and anio_a != anio_b:
        return False

    a = normalizar_titulo(base_a)
    b = normalizar_titulo(base_b)
    if not a or not b:
        return False
    if a == b:
        return True

    corto, largo = (a, b) if len(a) < len(b) else (b, a)
    if not largo.startswith(corto):
        return False

    resto = largo[len(corto):]
    for suf in sorted(_SUFIJOS_EDICION_PERMITIDOS, key=len, reverse=True):
        resto = resto.replace(suf, '')
    return resto == ''


def upsert_logro_y_progreso(
    juego,
    perfil,
    plataforma_obj,
    origen,
    external_id,
    nombre,
    descripcion='',
    icono_url='',
    porcentaje_global=None,
    obtenido=False,
    fecha_obtenido=None,
):
    """
    Inserta o actualiza un logro del catálogo (LogroJuego) y el progreso del
    usuario (LogroUsuario) respetando los logros marcados manualmente.
    """
    from .models import LogroJuego, LogroUsuario

    lg, created_lg = LogroJuego.objects.get_or_create(
        juego=juego,
        external_id=external_id,
        origen=origen,
        defaults={
            'nombre': nombre,
            'descripcion': descripcion,
            'icono_url': icono_url,
            'porcentaje_global': porcentaje_global,
        },
    )
    if not created_lg:
        lg.nombre = nombre
        if descripcion:
            lg.descripcion = descripcion
        if icono_url:
            lg.icono_url = icono_url
        if porcentaje_global is not None:
            lg.porcentaje_global = porcentaje_global
        lg.save(update_fields=['nombre', 'descripcion', 'icono_url', 'porcentaje_global'])

    if not plataforma_obj:
        return lg

    prog, created_pr = LogroUsuario.objects.get_or_create(
        logro=lg,
        perfil=perfil,
        plataforma=plataforma_obj,
        defaults={
            'obtenido': obtenido,
            'fecha_obtenido': fecha_obtenido,
            'origen': origen,
        },
    )
    if not created_pr and (obtenido or prog.origen == origen):
        prog.obtenido = obtenido
        prog.fecha_obtenido = fecha_obtenido
        prog.origen = origen
        prog.save(update_fields=['obtenido', 'fecha_obtenido', 'origen'])

    return lg


def aplicar_catalogo_global_a_juego(juego, forzar=False):
    """
    Si el título ya existe en nuestra caché global (CatalogoJuego), copia al instante
    su metadata, capturas 16:9 y catálogo de logros sin consultar APIs externas.
    """
    if forzar:
        return False
    clave = normalizar_titulo(juego.titulo)
    if not clave:
        return False

    from .models import CatalogoJuego, JuegoMedia, LogroJuego
    cat = CatalogoJuego.objects.filter(titulo_normalizado=clave).first()
    if not cat or (timezone.now() - cat.actualizado_en) >= datetime.timedelta(days=30):
        return False

    campos = []
    for attr in ('igdb_id', 'steam_app_id', 'rawg_id', 'descripcion', 'generos', 'desarrolladora', 'fecha_lanzamiento'):
        val = getattr(cat, attr)
        if val and not getattr(juego, attr):
            setattr(juego, attr, val)
            campos.append(attr)
    if not juego.metadata_actualizada_en:
        juego.metadata_actualizada_en = timezone.now()
        campos.append('metadata_actualizada_en')
    if campos:
        juego.save(update_fields=campos)

    excluidas = set(juego.media_excluidas or [])
    if not juego.media_items.exists() and cat.media_json:
        items_crear = [
            JuegoMedia(
                juego=juego,
                url=m.get('url', ''),
                tipo=m.get('tipo', 'screenshot'),
                origen=m.get('origen', 'igdb'),
                orden=m.get('orden', idx),
            )
            for idx, m in enumerate(cat.media_json)
            if m.get('url') and m.get('url') not in excluidas
        ]
        if items_crear:
            JuegoMedia.objects.bulk_create(items_crear)

    if not juego.logros.exclude(origen='manual').exists() and cat.logros_json:
        LogroJuego.objects.bulk_create([
            LogroJuego(
                juego=juego,
                external_id=l.get('external_id', ''),
                origen=l.get('origen', 'steam'),
                nombre=l.get('nombre', ''),
                descripcion=l.get('descripcion', ''),
                icono_url=l.get('icono_url', ''),
                porcentaje_global=l.get('porcentaje_global'),
            )
            for l in cat.logros_json if l.get('nombre')
        ])

    return True


def guardar_juego_en_catalogo_global(juego):
    """Guarda metadata, media 16:9 y catálogo de logros del juego en CatalogoJuego."""
    clave = normalizar_titulo(juego.titulo)
    if not clave:
        return

    from .models import CatalogoJuego
    media_list = [
        {'url': m.url, 'tipo': m.tipo, 'origen': m.origen, 'orden': m.orden}
        for m in juego.media_items.all()
    ]
    logros_list = [
        {
            'external_id': l.external_id,
            'origen': l.origen,
            'nombre': l.nombre,
            'descripcion': l.descripcion,
            'icono_url': l.icono_url,
            'porcentaje_global': l.porcentaje_global,
        }
        for l in juego.logros.exclude(origen='manual')
    ]
    if not media_list and not logros_list and not juego.descripcion:
        return

    CatalogoJuego.objects.update_or_create(
        titulo_normalizado=clave,
        defaults={
            'titulo': juego.titulo,
            'igdb_id': juego.igdb_id,
            'steam_app_id': juego.steam_app_id,
            'rawg_id': juego.rawg_id,
            'portada_url': juego.portada_url or '',
            'descripcion': juego.descripcion or '',
            'generos': juego.generos or '',
            'desarrolladora': juego.desarrolladora or '',
            'fecha_lanzamiento': juego.fecha_lanzamiento or '',
            'media_json': media_list,
            'logros_json': logros_list,
        },
    )


def juego_necesita_sincronizacion(juego, perfil, forzar=False):
    """Indica si falta metadata/media o si caducó el TTL (7 días media / 15 min logros)."""
    if forzar:
        return True
    ahora = timezone.now()
    media_vigente = (
        juego.metadata_actualizada_en
        and (juego.media_items.exists() or bool(juego.media_excluidas))
        and (ahora - juego.metadata_actualizada_en) < datetime.timedelta(days=7)
    )
    if not media_vigente:
        return True

    from .models import CuentaVinculada
    if getattr(perfil, 'sync_logros_activa', True):
        tiene_cuentas = CuentaVinculada.objects.filter(perfil=perfil).exists()
        if tiene_cuentas:
            logros_vigentes = (
                juego.logros_actualizados_en
                and (ahora - juego.logros_actualizados_en) < datetime.timedelta(minutes=15)
            )
            if not logros_vigentes:
                return True

    return False


def _ejecutar_sync_background(juego_id, perfil_id, forzar=False):
    lock_key = f'sync_lock:{juego_id}:{perfil_id}'
    try:
        from .models import Juego, Perfil
        from .catalog_service import sincronizar_metadata_y_media_juego
        from .steam_service import sincronizar_logros_catalogo_steam, sincronizar_progreso_steam_usuario
        from .psn_service import sincronizar_trofeos_psn_usuario
        from .xbox_service import sincronizar_logros_xbox_usuario

        juego = Juego.objects.filter(pk=juego_id).first()
        perfil = Perfil.objects.filter(pk=perfil_id).first()
        if not juego or not perfil:
            return

        # 0) Intentar servir al instante desde nuestra caché global en BD (CatalogoJuego)
        try:
            aplicar_catalogo_global_a_juego(juego, forzar=forzar)
            juego.refresh_from_db()
        except Exception:
            pass

        # 1) Metadata y capturas 16:9 primero: así el primer poll ya muestra la galería
        # y los servicios de logros disponen del steam_app_id recién descubierto.
        try:
            sincronizar_metadata_y_media_juego(juego, forzar)
            juego.refresh_from_db()
        except Exception:
            pass

        # 2) Logros/trofeos de Steam, PSN y Xbox en paralelo
        sync_activa = getattr(perfil, 'sync_logros_activa', True)
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            futs = [pool.submit(sincronizar_logros_catalogo_steam, juego, forzar)]
            if sync_activa:
                futs.extend([
                    pool.submit(sincronizar_progreso_steam_usuario, juego, perfil, forzar),
                    pool.submit(sincronizar_trofeos_psn_usuario, juego, perfil, forzar),
                    pool.submit(sincronizar_logros_xbox_usuario, juego, perfil, forzar),
                ])
            for f in futs:
                try:
                    f.result(timeout=15)
                except Exception:
                    pass

        # 3) Guardar en nuestra caché global en BD para futuros accesos/usuarios
        try:
            juego.refresh_from_db()
            guardar_juego_en_catalogo_global(juego)
        except Exception:
            pass

        # Marcar intento de sincronización para respetar TTL de 15 min incluso si no hubo coincidencias
        Juego.objects.filter(pk=juego_id).update(logros_actualizados_en=timezone.now())
    finally:
        cache.delete(lock_key)


def lanzar_sincronizacion_background(juego, perfil, forzar=False):
    """
    Lanza la sincronización paralela en segundo plano sin bloquear la respuesta HTTP.
    Devuelve True si hay una sincronización en curso.
    """
    from django.db import connection
    db_name = str(connection.settings_dict.get('NAME', ''))
    if 'memory' in db_name:
        return False

    lock_key = f'sync_lock:{juego.id}:{perfil.id}'
    if cache.get(lock_key):
        return True
    cache.set(lock_key, True, timeout=30)
    threading.Thread(
        target=_ejecutar_sync_background,
        args=(juego.id, perfil.id, forzar),
        daemon=True,
    ).start()
    return True
