import re
import json
import datetime
import urllib.request
import urllib.parse
import urllib.error
from django.utils import timezone
from .sync_utils import leer_variable_env, upsert_logro_y_progreso


def obtener_steam_api_key():
    return leer_variable_env('STEAM_API_KEY')


def _get_json(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'SecuestrHours/1.0'})
    with urllib.request.urlopen(req, timeout=10) as resp:
        return json.loads(resp.read().decode('utf-8'))


def resolver_steam_id(entrada):
    """
    Acepta un SteamID64 (17 dígitos), una URL de perfil de Steam
    (/profiles/<id> o /id/<vanity>) o un nombre personalizado (vanity).
    Devuelve (steam_id64, personaname).
    """
    api_key = obtener_steam_api_key()
    if not api_key:
        raise RuntimeError('Falta STEAM_API_KEY en el servidor para vincular Steam.')

    texto = (entrada or '').strip()
    if not texto:
        raise ValueError('Introduce tu SteamID64 o enlace de perfil de Steam.')

    steam_id = None
    vanity = None

    m_prof = re.search(r'steamcommunity\.com/profiles/(\d{17})', texto, re.IGNORECASE)
    if m_prof:
        steam_id = m_prof.group(1)
    else:
        m_id = re.search(r'steamcommunity\.com/id/([^/?#]+)', texto, re.IGNORECASE)
        if m_id:
            vanity = m_id.group(1)
        elif re.fullmatch(r'\d{17}', texto):
            steam_id = texto
        else:
            vanity = texto.strip('/')

    if vanity and not steam_id:
        url_vanity = (
            'https://api.steampowered.com/ISteamUser/ResolveVanityURL/v1/?'
            + urllib.parse.urlencode({'key': api_key, 'vanityurl': vanity})
        )
        data = _get_json(url_vanity).get('response') or {}
        if data.get('success') == 1 and data.get('steamid'):
            steam_id = data['steamid']
        else:
            raise ValueError(f'No se encontró ningún usuario de Steam con "{vanity}".')

    # Obtener nombre público para confirmar que existe
    url_sum = (
        'https://api.steampowered.com/ISteamUser/GetPlayerSummaries/v2/?'
        + urllib.parse.urlencode({'key': api_key, 'steamids': steam_id})
    )
    players = (_get_json(url_sum).get('response') or {}).get('players') or []
    if not players:
        raise ValueError('No se encontró el perfil de Steam indicado.')

    personaname = players[0].get('personaname') or steam_id
    return steam_id, personaname


def sincronizar_logros_catalogo_steam(juego, forzar=False):
    """
    Rescata la lista oficial de logros, iconos, descripciones y porcentaje global
    desde Steam Web API para cualquier juego con steam_app_id (aprovechable
    aunque el usuario juegue en Epic, EA, PlayStation, etc.).
    """
    from .models import LogroJuego

    api_key = obtener_steam_api_key()
    if not api_key or not juego.steam_app_id:
        return False

    # Si ya tenemos logros de Steam y no se fuerza, respetamos caché de 7 días
    ya_tiene_steam = juego.logros.filter(origen='steam').exists()
    if not forzar and ya_tiene_steam and juego.metadata_actualizada_en:
        if (timezone.now() - juego.metadata_actualizada_en) < datetime.timedelta(days=7):
            return False

    app_id = int(juego.steam_app_id)
    url_schema = (
        'https://api.steampowered.com/ISteamUserStats/GetSchemaForGame/v2/?'
        + urllib.parse.urlencode({'key': api_key, 'appid': app_id, 'l': 'spanish'})
    )
    try:
        schema_data = _get_json(url_schema)
    except Exception:
        return False

    achievements = (
        (schema_data.get('game') or {})
        .get('availableGameStats', {})
        .get('achievements') or []
    )
    if not achievements:
        return False

    # Obtener porcentajes globales
    global_pcts = {}
    try:
        url_global = (
            'https://api.steampowered.com/ISteamUserStats/GetGlobalAchievementPercentagesForApp/v2/?'
            + urllib.parse.urlencode({'gameid': app_id})
        )
        gdata = _get_json(url_global)
        for item in (gdata.get('achievementpercentages') or {}).get('achievements') or []:
            name = item.get('name')
            if name is not None and item.get('percent') is not None:
                try:
                    global_pcts[name] = round(float(item['percent']), 2)
                except (TypeError, ValueError):
                    pass
    except Exception:
        pass

    for ach in achievements:
        ext_id = (ach.get('name') or '').strip()
        if not ext_id:
            continue
        nombre = (ach.get('displayName') or ext_id).strip()
        desc = (ach.get('description') or '').strip()
        icono = (ach.get('icon') or '').strip()
        pct = global_pcts.get(ext_id)

        obj, created = LogroJuego.objects.get_or_create(
            juego=juego,
            external_id=ext_id,
            origen='steam',
            defaults={
                'nombre': nombre,
                'descripcion': desc,
                'icono_url': icono,
                'porcentaje_global': pct,
            },
        )
        if not created:
            obj.nombre = nombre
            if desc:
                obj.descripcion = desc
            if icono:
                obj.icono_url = icono
            if pct is not None:
                obj.porcentaje_global = pct
            obj.save(update_fields=['nombre', 'descripcion', 'icono_url', 'porcentaje_global'])

    return True


def sincronizar_progreso_steam_usuario(juego, perfil, forzar=False):
    """
    Protocolo de sincronización de logros del usuario (TTL de 15 minutos).
    Nunca modifica las horas del usuario.
    """
    from .models import CuentaVinculada, Plataforma, LogroJuego, LogroUsuario

    api_key = obtener_steam_api_key()
    if not api_key or not juego.steam_app_id:
        return False

    cuenta = CuentaVinculada.objects.filter(perfil=perfil, plataforma='steam').first()
    if not cuenta or not cuenta.external_user_id:
        return False

    ahora = timezone.now()
    if (
        not forzar
        and juego.logros_actualizados_en
        and (ahora - juego.logros_actualizados_en) < datetime.timedelta(minutes=15)
    ):
        return False

    # Asegurar que el esquema de logros existe primero
    sincronizar_logros_catalogo_steam(juego, forzar=False)

    url_player = (
        'https://api.steampowered.com/ISteamUserStats/GetPlayerAchievements/v1/?'
        + urllib.parse.urlencode({
            'key': api_key,
            'steamid': cuenta.external_user_id,
            'appid': int(juego.steam_app_id),
            'l': 'spanish',
        })
    )
    try:
        pdata = _get_json(url_player).get('playerstats') or {}
    except Exception:
        return False

    if not pdata.get('success'):
        return False

    player_achs = pdata.get('achievements') or []
    plat_steam = (
        Plataforma.objects.filter(abreviatura__iexact='STM').first()
        or Plataforma.objects.filter(nombre__icontains='Steam').first()
    )
    if not plat_steam:
        return False

    logros_map = {
        lg.external_id: lg
        for lg in LogroJuego.objects.filter(juego=juego, origen='steam')
    }

    for pa in player_achs:
        apiname = pa.get('apiname')
        lg = logros_map.get(apiname)
        if not lg:
            continue
        obtenido = bool(pa.get('achieved'))
        unlock_ts = pa.get('unlocktime')
        fecha_obtenido = None
        if obtenido and isinstance(unlock_ts, (int, float)) and unlock_ts > 0:
            fecha_obtenido = datetime.datetime.fromtimestamp(unlock_ts, tz=datetime.timezone.utc)

        upsert_logro_y_progreso(
            juego=juego,
            perfil=perfil,
            plataforma_obj=plat_steam,
            origen='steam',
            external_id=lg.external_id,
            nombre=lg.nombre,
            descripcion=lg.descripcion,
            icono_url=lg.icono_url,
            porcentaje_global=lg.porcentaje_global,
            obtenido=obtenido,
            fecha_obtenido=fecha_obtenido,
        )

    juego.logros_actualizados_en = ahora
    juego.save(update_fields=['logros_actualizados_en'])
    cuenta.ultima_sincronizacion = ahora
    cuenta.save(update_fields=['ultima_sincronizacion'])
    return True
