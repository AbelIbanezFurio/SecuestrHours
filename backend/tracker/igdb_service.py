import os
import json
import time
import hashlib
import urllib.request
import urllib.parse
import urllib.error
from pathlib import Path
from django.conf import settings
from .sync_utils import leer_variable_env

_TOKEN_CACHE = {
    'access_token': None,
    'expires_at': 0.0,
}


def _cargar_credenciales_igdb():
    return leer_variable_env('IGDB_CLIENT_ID'), leer_variable_env('IGDB_CLIENT_SECRET')


def _obtener_token_twitch(forzar_renovacion=False):
    ahora = time.time()
    if (
        not forzar_renovacion
        and _TOKEN_CACHE['access_token']
        and ahora < _TOKEN_CACHE['expires_at'] - 60
    ):
        return _TOKEN_CACHE['access_token'], _cargar_credenciales_igdb()[0]

    client_id, client_secret = _cargar_credenciales_igdb()
    if not client_id or not client_secret:
        raise RuntimeError('Faltan IGDB_CLIENT_ID o IGDB_CLIENT_SECRET.')

    params = urllib.parse.urlencode({
        'client_id': client_id,
        'client_secret': client_secret,
        'grant_type': 'client_credentials',
    }).encode('utf-8')

    req = urllib.request.Request(
        'https://id.twitch.tv/oauth2/token',
        data=params,
        method='POST',
    )
    with urllib.request.urlopen(req, timeout=10) as resp:
        data = json.loads(resp.read().decode('utf-8'))

    token = data.get('access_token')
    expires_in = float(data.get('expires_in', 3600))
    if not token:
        raise RuntimeError('No se pudo obtener el token OAuth de Twitch.')

    _TOKEN_CACHE['access_token'] = token
    _TOKEN_CACHE['expires_at'] = ahora + expires_in
    return token, client_id


def buscar_juegos_igdb(query, limit=8):
    texto = (query or '').strip()
    if len(texto) < 2:
        return []

    # Escapar comillas dobles para la sintaxis Apicalypse de IGDB
    texto_limpio = texto.replace('\\', '').replace('"', '\\"')
    fetch_limit = max(int(limit) * 4, 24)
    body = (
        f'fields name, first_release_date, cover.image_id, platforms.abbreviation, platforms.name, game_type, version_parent, total_rating_count; '
        f'where name ~ *"{texto_limpio}"* & cover != null & version_parent = null & game_type = (0, 8, 9, 10, 11); '
        f'sort total_rating_count desc; '
        f'limit {fetch_limit};'
    ).encode('utf-8')

    def _hacer_peticion(token, client_id, payload):
        req = urllib.request.Request(
            'https://api.igdb.com/v4/games',
            data=payload,
            headers={
                'Client-ID': client_id,
                'Authorization': f'Bearer {token}',
                'Accept': 'application/json',
            },
            method='POST',
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            return json.loads(resp.read().decode('utf-8'))

    token, client_id = _obtener_token_twitch()
    try:
        resultados = _hacer_peticion(token, client_id, body)
    except urllib.error.HTTPError as e:
        if e.code == 401:
            token, client_id = _obtener_token_twitch(forzar_renovacion=True)
            resultados = _hacer_peticion(token, client_id, body)
        else:
            raise

    # Respaldo: si no hubo coincidencias exactas de subcadena (ej. palabras desordenadas), usar search
    if not resultados:
        body_fallback = (
            f'search "{texto_limpio}"; '
            f'fields name, first_release_date, cover.image_id, platforms.abbreviation, platforms.name, game_type, total_rating_count; '
            f'where cover != null; '
            f'limit {int(limit)};'
        ).encode('utf-8')
        resultados = _hacer_peticion(token, client_id, body_fallback)

    q_lower = texto.lower()
    resultados.sort(
        key=lambda it: (
            (it.get('name') or '').strip().lower() == q_lower,
            (it.get('name') or '').strip().lower().startswith(q_lower),
            it.get('total_rating_count') or 0,
            it.get('game_type') == 0,
        ),
        reverse=True,
    )
    resultados = resultados[:int(limit)]

    salida = []
    for item in resultados:
        cover = item.get('cover') or {}
        image_id = cover.get('image_id')
        portada_url = (
            f'https://images.igdb.com/igdb/image/upload/t_cover_big_2x/{image_id}.jpg'
            if image_id else ''
        )

        anio = None
        ts = item.get('first_release_date')
        if isinstance(ts, (int, float)):
            try:
                import datetime
                anio = datetime.datetime.fromtimestamp(ts, tz=datetime.timezone.utc).year
            except (ValueError, OSError, OverflowError):
                anio = None

        plats_raw = item.get('platforms') or []
        plats = [
            p.get('abbreviation') or p.get('name')
            for p in plats_raw
            if isinstance(p, dict) and (p.get('abbreviation') or p.get('name'))
        ][:4]

        salida.append({
            'igdb_id': item.get('id'),
            'nombre': item.get('name') or '',
            'anio': anio,
            'plataformas': plats,
            'portada_url': portada_url,
        })

    return salida


def descargar_portada_local(portada_url):
    """
    Si portada_url es una URL externa de IGDB, la descarga localmente en
    frontend/uploads/portadas/ y devuelve su ruta /static/uploads/portadas/...
    para carga instantánea en red LAN.
    """
    url = (portada_url or '').strip()
    if not url or not url.startswith('https://images.igdb.com/'):
        return url

    carpeta = Path(settings.FRONTEND_DIR) / 'uploads' / 'portadas'
    carpeta.mkdir(parents=True, exist_ok=True)

    url_hash = hashlib.sha1(url.encode('utf-8')).hexdigest()[:16]
    nombre_archivo = f'portada_{url_hash}.jpg'
    ruta_destino = carpeta / nombre_archivo

    if ruta_destino.is_file() and ruta_destino.stat().st_size > 0:
        return f'/static/uploads/portadas/{nombre_archivo}'

    try:
        req = urllib.request.Request(
            url,
            headers={'User-Agent': 'SecuestrHours/1.0'}
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            contenido = resp.read()
        if contenido:
            ruta_destino.write_bytes(contenido)
            return f'/static/uploads/portadas/{nombre_archivo}'
    except Exception:
        pass

    return url
