import os
import re
import json
import hashlib
import datetime
import threading
import concurrent.futures
import urllib.request
import urllib.parse
import urllib.error
from pathlib import Path
from django.conf import settings
from django.utils import timezone
from .igdb_service import _obtener_token_twitch, _cargar_credenciales_igdb, buscar_juegos_igdb
from .sync_utils import leer_variable_env, normalizar_titulo, titulos_coinciden, extraer_titulo_y_anio


def _leer_variable_env(clave):
    return leer_variable_env(clave)


def _normalizar_titulo(titulo):
    return normalizar_titulo(titulo)


def buscar_juegos_steam_store(query, limit=6):
    texto = (query or '').strip()
    if len(texto) < 2:
        return []

    url = (
        'https://store.steampowered.com/api/storesearch/?'
        + urllib.parse.urlencode({'term': texto, 'l': 'spanish', 'cc': 'es'})
    )
    req = urllib.request.Request(url, headers={'User-Agent': 'SecuestrHours/1.0'})
    with urllib.request.urlopen(req, timeout=8) as resp:
        data = json.loads(resp.read().decode('utf-8'))

    salida = []
    for item in (data.get('items') or [])[:limit]:
        app_id = item.get('id')
        if not app_id:
            continue
        salida.append({
            'source': 'steam',
            'external_id': app_id,
            'igdb_id': None,
            'steam_app_id': app_id,
            'rawg_id': None,
            'nombre': item.get('name') or '',
            'anio': None,
            'plataformas': ['PC'],
            'portada_url': f'https://shared.fastly.steamstatic.com/store_item_assets/steam/apps/{app_id}/library_600x900.jpg',
        })
    return salida


def buscar_juegos_rawg(query, limit=6):
    api_key = _leer_variable_env('RAWG_API_KEY')
    texto = (query or '').strip()
    if not api_key or len(texto) < 2:
        return []

    url = (
        'https://api.rawg.io/api/games?'
        + urllib.parse.urlencode({'key': api_key, 'search': texto, 'page_size': limit})
    )
    req = urllib.request.Request(url, headers={'User-Agent': 'SecuestrHours/1.0'})
    with urllib.request.urlopen(req, timeout=8) as resp:
        data = json.loads(resp.read().decode('utf-8'))

    salida = []
    for item in (data.get('results') or [])[:limit]:
        released = item.get('released') or ''
        anio = int(released[:4]) if len(released) >= 4 and released[:4].isdigit() else None
        plats = [
            p.get('platform', {}).get('name')
            for p in (item.get('platforms') or [])
            if isinstance(p, dict) and p.get('platform', {}).get('name')
        ][:4]
        salida.append({
            'source': 'rawg',
            'external_id': item.get('id'),
            'igdb_id': None,
            'steam_app_id': None,
            'rawg_id': item.get('id'),
            'nombre': item.get('name') or '',
            'anio': anio,
            'plataformas': plats,
            'portada_url': item.get('background_image') or '',
        })
    return salida


def buscar_juegos_unificado(query, limit=10):
    """
    Busca juegos en IGDB (prioridad 1), Steam Store API (2) y RAWG.io (3),
    devolviendo una lista unificada, normalizada y deduplicada.
    """
    texto = (query or '').strip()
    if len(texto) < 2:
        return []

    resultados = []
    vistos = set()

    def _agregar(items, fuente_default):
        for it in items:
            nombre = (it.get('nombre') or '').strip()
            if not nombre:
                continue
            clave = _normalizar_titulo(nombre)
            if not clave or clave in vistos:
                continue
            vistos.add(clave)
            resultados.append({
                'source': it.get('source') or fuente_default,
                'external_id': it.get('external_id') or it.get('igdb_id'),
                'igdb_id': it.get('igdb_id'),
                'steam_app_id': it.get('steam_app_id'),
                'rawg_id': it.get('rawg_id'),
                'nombre': nombre,
                'anio': it.get('anio'),
                'plataformas': it.get('plataformas') or [],
                'portada_url': it.get('portada_url') or '',
            })

    # 1. Prioridad máxima: IGDB
    try:
        igdb_items = buscar_juegos_igdb(texto, limit=limit)
        _agregar(igdb_items, 'igdb')
    except Exception:
        pass

    # 2. Respaldo / ampliación: Steam Store API
    try:
        steam_items = buscar_juegos_steam_store(texto, limit=6)
        _agregar(steam_items, 'steam')
    except Exception:
        pass

    # 3. Respaldo / ampliación: RAWG.io (si hay RAWG_API_KEY)
    try:
        rawg_items = buscar_juegos_rawg(texto, limit=6)
        _agregar(rawg_items, 'rawg')
    except Exception:
        pass

    return resultados[:limit]


def descargar_imagen_media_local(url_externa):
    url = (url_externa or '').strip()
    if not url or not url.startswith('http'):
        return url

    carpeta = Path(settings.FRONTEND_DIR) / 'uploads' / 'media'
    carpeta.mkdir(parents=True, exist_ok=True)

    url_hash = hashlib.sha1(url.encode('utf-8')).hexdigest()[:16]
    nombre_archivo = f'media_{url_hash}.jpg'
    ruta_destino = carpeta / nombre_archivo

    if ruta_destino.is_file() and ruta_destino.stat().st_size > 0:
        return f'/static/uploads/media/{nombre_archivo}'

    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'SecuestrHours/1.0'})
        with urllib.request.urlopen(req, timeout=10) as resp:
            contenido = resp.read()
        if contenido:
            ruta_destino.write_bytes(contenido)
            return f'/static/uploads/media/{nombre_archivo}'
    except Exception:
        pass

    return url


def _extraer_detalle_igdb(juego):
    cid, csec = _cargar_credenciales_igdb()
    if not cid or not csec:
        return None
    token, client_id = _obtener_token_twitch()

    titulo_limpio, anio_buscado = extraer_titulo_y_anio(juego.titulo)

    if juego.igdb_id:
        body = (
            f'fields name, summary, first_release_date, genres.name, '
            f'involved_companies.developer, involved_companies.company.name, '
            f'screenshots.image_id, artworks.image_id; '
            f'where id = {int(juego.igdb_id)}; limit 1;'
        ).encode('utf-8')
    else:
        q = titulo_limpio.replace('\\', '').replace('"', '\\"')
        limite = 8 if anio_buscado else 3
        body = (
            f'fields name, summary, first_release_date, genres.name, '
            f'involved_companies.developer, involved_companies.company.name, '
            f'screenshots.image_id, artworks.image_id; '
            f'where name ~ *"{q}"* & version_parent = null & game_type = (0, 8, 9, 10, 11); '
            f'sort total_rating_count desc; limit {limite};'
        ).encode('utf-8')

    req = urllib.request.Request(
        'https://api.igdb.com/v4/games',
        data=body,
        headers={
            'Client-ID': client_id,
            'Authorization': f'Bearer {token}',
            'Accept': 'application/json',
        },
        method='POST',
    )
    with urllib.request.urlopen(req, timeout=10) as resp:
        items = json.loads(resp.read().decode('utf-8'))

    if not items:
        return None

    # Elegir coincidencia exacta (y por año si el título incluía ej. "(2018)")
    q_low = titulo_limpio.strip().lower()
    exactos = [it for it in items if (it.get('name') or '').strip().lower() == q_low]
    candidatos = exactos or items
    elegido = candidatos[0]
    if anio_buscado:
        for it in candidatos:
            ts_it = it.get('first_release_date')
            if isinstance(ts_it, (int, float)):
                anio_it = datetime.datetime.fromtimestamp(ts_it, tz=datetime.timezone.utc).year
                if anio_it == anio_buscado:
                    elegido = it
                    break

    devs = [
        ic.get('company', {}).get('name')
        for ic in (elegido.get('involved_companies') or [])
        if isinstance(ic, dict) and ic.get('developer') and ic.get('company', {}).get('name')
    ]
    generos = [
        g.get('name')
        for g in (elegido.get('genres') or [])
        if isinstance(g, dict) and g.get('name')
    ]

    fecha_str = ''
    ts = elegido.get('first_release_date')
    if isinstance(ts, (int, float)):
        try:
            fecha_str = datetime.datetime.fromtimestamp(ts, tz=datetime.timezone.utc).strftime('%d/%m/%Y')
        except (ValueError, OSError, OverflowError):
            pass

    media_urls = []
    for s in (elegido.get('screenshots') or [])[:6]:
        if isinstance(s, dict) and s.get('image_id'):
            media_urls.append(('screenshot', f"https://images.igdb.com/igdb/image/upload/t_screenshot_big/{s['image_id']}.jpg"))
    for a in (elegido.get('artworks') or [])[:3]:
        if isinstance(a, dict) and a.get('image_id'):
            media_urls.append(('artwork', f"https://images.igdb.com/igdb/image/upload/t_1080p/{a['image_id']}.jpg"))

    return {
        'igdb_id': elegido.get('id'),
        'descripcion': (elegido.get('summary') or '').strip(),
        'generos': ', '.join(generos[:4]),
        'desarrolladora': ', '.join(devs[:2]),
        'fecha_lanzamiento': fecha_str,
        'media': media_urls,
        'origen': 'igdb',
    }


def _extraer_detalle_steam_store(juego):
    app_id = juego.steam_app_id
    if not app_id:
        titulo_limpio, _ = extraer_titulo_y_anio(juego.titulo)
        encontrados = buscar_juegos_steam_store(juego.titulo, limit=6)
        pick = next((x for x in encontrados if titulos_coinciden(juego.titulo, x.get('nombre'))), None)
        if not pick and titulo_limpio != juego.titulo.strip():
            encontrados = buscar_juegos_steam_store(titulo_limpio, limit=6)
            pick = next((x for x in encontrados if titulos_coinciden(juego.titulo, x.get('nombre'))), None)
        if pick:
            app_id = pick.get('steam_app_id')

    if not app_id:
        return None

    url = f'https://store.steampowered.com/api/appdetails?appids={int(app_id)}&l=spanish'
    req = urllib.request.Request(url, headers={'User-Agent': 'SecuestrHours/1.0'})
    with urllib.request.urlopen(req, timeout=10) as resp:
        raw = json.loads(resp.read().decode('utf-8'))

    entry = raw.get(str(app_id)) or {}
    if not entry.get('success') or not entry.get('data'):
        return None

    data = entry['data']
    generos = [g.get('description') for g in (data.get('genres') or []) if g.get('description')]
    devs = data.get('developers') or []
    fecha = (data.get('release_date') or {}).get('date') or ''
    desc = (data.get('short_description') or '').strip()

    media_urls = []
    if data.get('header_image'):
        media_urls.append(('artwork', data['header_image']))
    for sc in (data.get('screenshots') or [])[:6]:
        if sc.get('path_full'):
            media_urls.append(('screenshot', sc['path_full']))

    return {
        'steam_app_id': int(app_id),
        'descripcion': desc,
        'generos': ', '.join(generos[:4]),
        'desarrolladora': ', '.join(devs[:2]),
        'fecha_lanzamiento': fecha,
        'media': media_urls,
        'origen': 'steam',
    }


def _cachear_media_en_segundo_plano(juego_id):
    from .models import JuegoMedia
    items = list(JuegoMedia.objects.filter(juego_id=juego_id))
    if not items:
        return

    def _descargar_uno(media_obj):
        if media_obj.url.startswith('http'):
            local_url = descargar_imagen_media_local(media_obj.url)
            if local_url != media_obj.url:
                JuegoMedia.objects.filter(pk=media_obj.pk).update(url=local_url)

    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(_descargar_uno, items))


def sincronizar_metadata_y_media_juego(juego, forzar=False):
    """
    Protocolo de actualización (TTL de 7 días):
    Consulta IGDB y Steam Store API en paralelo, guarda metadatos y URLs 16:9
    al instante, y cachea las imágenes en disco en segundo plano.
    Nunca modifica las horas del usuario.
    """
    from .models import JuegoMedia

    ahora = timezone.now()
    tiene_media = juego.media_items.exists()
    vigente = (
        not forzar
        and juego.metadata_actualizada_en
        and (tiene_media or bool(juego.media_excluidas))
        and (ahora - juego.metadata_actualizada_en) < datetime.timedelta(days=7)
    )
    if vigente:
        return False

    igdb_data = None
    steam_data = None

    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        fut_igdb = pool.submit(_extraer_detalle_igdb, juego)
        fut_steam = pool.submit(_extraer_detalle_steam_store, juego)
        try:
            igdb_data = fut_igdb.result(timeout=6)
        except Exception:
            igdb_data = None
        try:
            steam_data = fut_steam.result(timeout=6)
        except Exception:
            steam_data = None

    if not igdb_data and not steam_data:
        return False

    # Aplicar campos priorizando IGDB y completando con Steam Store
    if igdb_data:
        if igdb_data.get('igdb_id') and not juego.igdb_id:
            juego.igdb_id = igdb_data['igdb_id']
        if igdb_data.get('descripcion'):
            juego.descripcion = igdb_data['descripcion']
        if igdb_data.get('generos'):
            juego.generos = igdb_data['generos']
        if igdb_data.get('desarrolladora'):
            juego.desarrolladora = igdb_data['desarrolladora']
        if igdb_data.get('fecha_lanzamiento'):
            juego.fecha_lanzamiento = igdb_data['fecha_lanzamiento']

    if steam_data:
        if steam_data.get('steam_app_id') and not juego.steam_app_id:
            juego.steam_app_id = steam_data['steam_app_id']
        if not juego.descripcion and steam_data.get('descripcion'):
            juego.descripcion = steam_data['descripcion']
        if not juego.generos and steam_data.get('generos'):
            juego.generos = steam_data['generos']
        if not juego.desarrolladora and steam_data.get('desarrolladora'):
            juego.desarrolladora = steam_data['desarrolladora']
        if not juego.fecha_lanzamiento and steam_data.get('fecha_lanzamiento'):
            juego.fecha_lanzamiento = steam_data['fecha_lanzamiento']

    juego.metadata_actualizada_en = ahora
    juego.save(update_fields=[
        'igdb_id', 'steam_app_id', 'descripcion', 'generos',
        'desarrolladora', 'fecha_lanzamiento', 'metadata_actualizada_en'
    ])

    media_elegida = []
    origen_media = 'igdb'
    if igdb_data and igdb_data.get('media'):
        media_elegida = igdb_data['media']
        origen_media = 'igdb'
    elif steam_data and steam_data.get('media'):
        media_elegida = steam_data['media']
        origen_media = 'steam'

    if media_elegida:
        excluidas = set(juego.media_excluidas or [])
        filtrada = []
        for tipo, ext_url in media_elegida:
            url_hash = hashlib.sha1((ext_url or '').encode('utf-8')).hexdigest()[:16]
            local_equivalente = f'/static/uploads/media/media_{url_hash}.jpg'
            if ext_url in excluidas or local_equivalente in excluidas:
                continue
            filtrada.append((tipo, ext_url))

        manuales = list(juego.media_items.filter(origen='manual'))
        juego.media_items.exclude(origen='manual').delete()
        offset = len(manuales)
        for idx, (tipo, ext_url) in enumerate(filtrada[:8]):
            JuegoMedia.objects.create(
                juego=juego,
                url=ext_url,
                tipo=tipo,
                origen=origen_media,
                orden=offset + idx,
            )
        threading.Thread(
            target=_cachear_media_en_segundo_plano,
            args=(juego.id,),
            daemon=True,
        ).start()

    return True
