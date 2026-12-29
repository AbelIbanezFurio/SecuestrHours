import re
import json
import datetime
import urllib.request
import urllib.parse
import urllib.error
from django.utils import timezone
from .sync_utils import leer_variable_env, normalizar_titulo, titulos_coinciden, upsert_logro_y_progreso


def obtener_credenciales_xbox():
    return leer_variable_env('XBOX_CLIENT_ID'), leer_variable_env('XBOX_CLIENT_SECRET')


def _normalizar_titulo_xbox(titulo):
    return normalizar_titulo(titulo)


def generar_url_oauth_xbox(redirect_uri, state_token):
    client_id, _ = obtener_credenciales_xbox()
    if not client_id:
        raise RuntimeError('Falta XBOX_CLIENT_ID en clientIDyclientSecret.env.')

    params = urllib.parse.urlencode({
        'client_id': client_id,
        'response_type': 'code',
        'redirect_uri': redirect_uri,
        'scope': 'XboxLive.signin offline_access',
        'state': state_token,
        'prompt': 'select_account',
    })
    return f'https://login.microsoftonline.com/consumers/oauth2/v2.0/authorize?{params}'


def _post_form(url, data_dict):
    body = urllib.parse.urlencode(data_dict).encode('utf-8')
    req = urllib.request.Request(
        url,
        data=body,
        headers={'Content-Type': 'application/x-www-form-urlencoded', 'User-Agent': 'SecuestrHours/1.0'},
        method='POST',
    )
    with urllib.request.urlopen(req, timeout=12) as resp:
        return json.loads(resp.read().decode('utf-8'))


def _post_json(url, payload, extra_headers=None):
    headers = {
        'Content-Type': 'application/json',
        'Accept': 'application/json',
        'User-Agent': 'SecuestrHours/1.0',
    }
    if extra_headers:
        headers.update(extra_headers)
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode('utf-8'),
        headers=headers,
        method='POST',
    )
    with urllib.request.urlopen(req, timeout=12) as resp:
        return json.loads(resp.read().decode('utf-8'))


def _obtener_xsts_desde_ms_token(ms_access_token):
    # Paso 1: Xbox Live User Token
    xbl_resp = _post_json(
        'https://user.auth.xboxlive.com/user/authenticate',
        {
            'Properties': {
                'AuthMethod': 'RPS',
                'SiteName': 'user.auth.xboxlive.com',
                'RpsTicket': f'd={ms_access_token}',
            },
            'RelyingParty': 'http://auth.xboxlive.com',
            'TokenType': 'JWT',
        },
        {'x-xbl-contract-version': '1'},
    )
    xbl_token = xbl_resp.get('Token')
    uhs = xbl_resp.get('DisplayClaims', {}).get('xui', [{}])[0].get('uhs', '')
    if not xbl_token or not uhs:
        raise RuntimeError('No se pudo autenticar con Xbox Live (XBL).')

    # Paso 2: XSTS Token
    xsts_resp = _post_json(
        'https://xsts.auth.xboxlive.com/xsts/authorize',
        {
            'Properties': {
                'SandboxId': 'RETAIL',
                'UserTokens': [xbl_token],
            },
            'RelyingParty': 'http://xboxlive.com',
            'TokenType': 'JWT',
        },
        {'x-xbl-contract-version': '1'},
    )
    xsts_token = xsts_resp.get('Token')
    claim = (xsts_resp.get('DisplayClaims', {}).get('xui') or [{}])[0]
    xuid = str(claim.get('xid') or '')
    gamertag = claim.get('gtg') or xuid
    if not xsts_token or not xuid:
        raise RuntimeError('No se pudo obtener el token XSTS de Xbox.')

    return xsts_token, uhs, xuid, gamertag


def intercambiar_codigo_xbox(code, redirect_uri):
    client_id, client_secret = obtener_credenciales_xbox()
    if not client_id:
        raise RuntimeError('Falta XBOX_CLIENT_ID en clientIDyclientSecret.env.')

    payload = {
        'client_id': client_id,
        'grant_type': 'authorization_code',
        'code': code,
        'redirect_uri': redirect_uri,
        'scope': 'XboxLive.signin offline_access',
    }
    if client_secret:
        payload['client_secret'] = client_secret

    tok = _post_form('https://login.microsoftonline.com/consumers/oauth2/v2.0/token', payload)
    ms_access = tok.get('access_token') or ''
    ms_refresh = tok.get('refresh_token') or ''
    expires_in = int(tok.get('expires_in') or 3600)
    if not ms_access:
        raise RuntimeError('Microsoft no devolvió access_token.')

    _, _, xuid, gamertag = _obtener_xsts_desde_ms_token(ms_access)
    return {
        'xuid': xuid,
        'gamertag': gamertag,
        'access_token': ms_access,
        'refresh_token': ms_refresh,
        'token_expira_en': timezone.now() + datetime.timedelta(seconds=expires_in),
    }


def _asegurar_ms_token_valido(cuenta):
    ahora = timezone.now()
    access_actual = cuenta.get_access_token()
    refresh_actual = cuenta.get_refresh_token()
    if access_actual and cuenta.token_expira_en and ahora < cuenta.token_expira_en - datetime.timedelta(minutes=2):
        return access_actual

    if not refresh_actual:
        return access_actual

    client_id, client_secret = obtener_credenciales_xbox()
    if not client_id:
        return access_actual

    payload = {
        'client_id': client_id,
        'grant_type': 'refresh_token',
        'refresh_token': refresh_actual,
        'scope': 'XboxLive.signin offline_access',
    }
    if client_secret:
        payload['client_secret'] = client_secret

    tok = _post_form('https://login.microsoftonline.com/consumers/oauth2/v2.0/token', payload)
    if tok.get('access_token'):
        cuenta.access_token = tok['access_token']
        if tok.get('refresh_token'):
            cuenta.refresh_token = tok['refresh_token']
        cuenta.token_expira_en = ahora + datetime.timedelta(seconds=int(tok.get('expires_in') or 3600))
        cuenta.save(update_fields=['access_token', 'refresh_token', 'token_expira_en'])
        return tok['access_token']
    return access_actual


def sincronizar_logros_xbox_usuario(juego, perfil, forzar=False):
    """
    Sincroniza logros de Xbox Live directamente con Microsoft OAuth + XSTS.
    Respeta el TTL de 15 minutos y nunca modifica las horas del usuario.
    """
    from .models import CuentaVinculada, Plataforma, LogroJuego, LogroUsuario

    client_id, _ = obtener_credenciales_xbox()
    if not client_id:
        return False

    cuenta = CuentaVinculada.objects.filter(perfil=perfil, plataforma='xbox').first()
    if not cuenta or not cuenta.get_access_token() or not cuenta.external_user_id:
        return False

    ahora = timezone.now()
    if (
        not forzar
        and juego.logros_actualizados_en
        and (ahora - juego.logros_actualizados_en) < datetime.timedelta(minutes=15)
    ):
        return False

    plats_xbox = []
    for jp in juego.plataformas_asociadas.all():
        for p in jp.lista_plataformas:
            if p.marca == 'Xbox' and p not in plats_xbox:
                plats_xbox.append(p)
    if not plats_xbox:
        return False

    try:
        ms_token = _asegurar_ms_token_valido(cuenta)
        xsts_token, uhs, xuid, _ = _obtener_xsts_desde_ms_token(ms_token)
        auth_header = f'XBL3.0 x={uhs};{xsts_token}'

        # Obtener historial de títulos del usuario (cacheado 15 min) para encontrar titleId
        from django.core.cache import cache
        cache_key = f'xbox_titles:{perfil.id}'
        titles = None if forzar else cache.get(cache_key)
        if titles is None:
            req_titles = urllib.request.Request(
                f'https://titlehub.xboxlive.com/users/xuid({xuid})/titles/titlehistory/decoration/achievement',
                headers={
                    'Authorization': auth_header,
                    'x-xbl-contract-version': '2',
                    'Accept-Language': 'es-ES',
                    'Accept': 'application/json',
                },
            )
            with urllib.request.urlopen(req_titles, timeout=12) as resp:
                titles_data = json.loads(resp.read().decode('utf-8'))
            titles = titles_data.get('titles') or []
            cache.set(cache_key, titles, timeout=900)

        objetivo = _normalizar_titulo_xbox(juego.titulo)
        match = next((t for t in titles if _normalizar_titulo_xbox(t.get('name')) == objetivo), None)
        if not match:
            match = next((t for t in titles if titulos_coinciden(juego.titulo, t.get('name'))), None)
        if not match or not match.get('titleId'):
            return False

        title_id = match['titleId']
        req_ach = urllib.request.Request(
            f'https://achievements.xboxlive.com/users/xuid({xuid})/achievements?titleId={title_id}&maxItems=200',
            headers={
                'Authorization': auth_header,
                'x-xbl-contract-version': '2',
                'Accept-Language': 'es-ES',
                'Accept': 'application/json',
            },
        )
        with urllib.request.urlopen(req_ach, timeout=12) as resp:
            ach_data = json.loads(resp.read().decode('utf-8'))
    except Exception:
        return False

    achievements = ach_data.get('achievements') or []
    if not achievements:
        return False

    from django.db import transaction
    plat_xbox = plats_xbox[0]
    with transaction.atomic():
        for a in achievements:
            ext_id = f"{title_id}:{a.get('id')}"
            nombre = (a.get('name') or f"Logro #{a.get('id')}").strip()
            desc = (a.get('description') or a.get('lockedDescription') or '').strip()
            media_assets = a.get('mediaAssets') or []
            icono = media_assets[0].get('url', '') if media_assets and isinstance(media_assets[0], dict) else ''

            pct = None
            rarity = a.get('rarity') or {}
            if isinstance(rarity, dict) and rarity.get('currentPercentage') is not None:
                try:
                    pct = round(float(rarity['currentPercentage']), 2)
                except (TypeError, ValueError):
                    pct = None

            obtenido = (a.get('progressState') == 'Achieved')
            fecha_obtenido = None
            if obtenido:
                unlock_str = (a.get('progression') or {}).get('timeUnlocked')
                if unlock_str:
                    try:
                        fecha_obtenido = datetime.datetime.fromisoformat(unlock_str.replace('Z', '+00:00'))
                    except Exception:
                        fecha_obtenido = None

            upsert_logro_y_progreso(
                juego=juego,
                perfil=perfil,
                plataforma_obj=plat_xbox,
                origen='xbox',
                external_id=ext_id,
                nombre=nombre,
                descripcion=desc,
                icono_url=icono,
                porcentaje_global=pct,
                obtenido=obtenido,
                fecha_obtenido=fecha_obtenido,
            )

    juego.logros_actualizados_en = ahora
    juego.save(update_fields=['logros_actualizados_en'])
    cuenta.ultima_sincronizacion = ahora
    cuenta.save(update_fields=['ultima_sincronizacion'])
    return True
