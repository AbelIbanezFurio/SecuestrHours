import re
import json
import datetime
from django.utils import timezone
from .sync_utils import normalizar_titulo, titulos_coinciden, upsert_logro_y_progreso


def _extraer_token_npsso(entrada):
    texto = (entrada or '').strip()
    if not texto:
        return ''
    if texto.startswith('{'):
        try:
            data = json.loads(texto)
            if isinstance(data, dict) and data.get('npsso'):
                return str(data['npsso']).strip()
        except Exception:
            pass
    m = re.search(r'"npsso"\s*:\s*"([A-Za-z0-9_-]{32,128})"', texto)
    if m:
        return m.group(1)
    return texto


def _normalizar_titulo_psn(titulo):
    return normalizar_titulo(titulo)


def vincular_psn_npsso(entrada_npsso):
    """
    Valida un token NPSSO de PlayStation usando PSNAWP (soporta tanto
    el token directo como el JSON completo devuelto por Sony ssocookie).
    Devuelve (account_id, online_id, token_limpio).
    """
    from psnawp_api import PSNAWP

    token = _extraer_token_npsso(entrada_npsso)
    if len(token) < 32:
        raise ValueError('El código NPSSO no es válido. Debe tener al menos 32 caracteres.')

    try:
        psnawp = PSNAWP(token)
        me = psnawp.me()
        online_id = getattr(me, 'online_id', '') or ''
        account_id = str(getattr(me, 'account_id', '') or online_id)
        if not online_id:
            raise ValueError('No se pudo leer el perfil de PlayStation con ese NPSSO.')
        return account_id, online_id, token
    except ValueError:
        raise
    except Exception as e:
        raise ValueError(f'El código NPSSO no es válido o ha caducado ({e}).')


def sincronizar_trofeos_psn_usuario(juego, perfil, forzar=False):
    """
    Sincroniza los trofeos de PS4/PS5/PS3 del juego para el usuario usando
    el token NPSSO guardado en CuentaVinculada(plataforma='psn').
    Respeta el TTL de 15 minutos y nunca modifica las horas del usuario.
    """
    from psnawp_api import PSNAWP
    from .models import CuentaVinculada, Plataforma, LogroJuego, LogroUsuario

    cuenta = CuentaVinculada.objects.filter(perfil=perfil, plataforma='psn').first()
    npsso_token = cuenta.get_access_token() if cuenta else ''
    if not cuenta or not npsso_token:
        return False

    ahora = timezone.now()
    if (
        not forzar
        and juego.logros_actualizados_en
        and (ahora - juego.logros_actualizados_en) < datetime.timedelta(minutes=15)
    ):
        return False

    # Solo consultar PSN si el juego tiene alguna plataforma de PlayStation asignada
    plats_ps = []
    for jp in juego.plataformas_asociadas.all():
        for p in jp.lista_plataformas:
            if p.marca == 'PlayStation' and p not in plats_ps:
                plats_ps.append(p)
    if not plats_ps:
        return False

    try:
        from django.core.cache import cache
        cache_key = f'psn_titles:{perfil.id}'
        titulos = cache.get(cache_key)
        psnawp = PSNAWP(npsso_token)
        me = psnawp.me()
        if titulos is None or forzar:
            titulos = list(me.trophy_titles(limit=250))
            cache.set(cache_key, titulos, timeout=900)  # 15 min caché de títulos PSN
    except Exception:
        return False

    objetivo = _normalizar_titulo_psn(juego.titulo)
    coincidencias = [
        tt for tt in titulos
        if _normalizar_titulo_psn(getattr(tt, 'title_name', '')) == objetivo
    ]
    if not coincidencias:
        coincidencias = [
            tt for tt in titulos
            if titulos_coinciden(juego.titulo, getattr(tt, 'title_name', ''))
        ]
    if not coincidencias:
        return False

    actualizado = False
    for tt in coincidencias:
        tt_plats = list(getattr(tt, 'title_platform', []) or [])
        for plat_enum in tt_plats:
            abrev = getattr(plat_enum, 'value', str(plat_enum)).upper()
            plat_obj = (
                Plataforma.objects.filter(abreviatura__iexact=abrev).first()
                or next((p for p in plats_ps if p.abreviatura.upper() == abrev), None)
            )
            if not plat_obj:
                continue

            try:
                trofeos = list(me.trophies(
                    np_communication_id=tt.np_communication_id,
                    platform=plat_enum,
                    include_progress=True,
                    trophy_group_id='default',
                ))
            except Exception:
                continue

            from django.db import transaction
            with transaction.atomic():
                for t in trofeos:
                    ext_id = f"{tt.np_communication_id}:{t.trophy_id}"
                    nombre = (getattr(t, 'trophy_name', '') or f'Trofeo #{t.trophy_id}').strip()
                    desc = (getattr(t, 'trophy_detail', '') or '').strip()
                    icono = (getattr(t, 'trophy_icon_url', '') or '').strip()
                    pct = None
                    earn_rate = getattr(t, 'trophy_earn_rate', None)
                    if earn_rate is not None:
                        try:
                            pct = round(float(earn_rate), 2)
                        except (TypeError, ValueError):
                            pct = None

                    obtenido = bool(getattr(t, 'earned', False))
                    fecha_obtenido = getattr(t, 'earned_date_time', None) if obtenido else None

                    upsert_logro_y_progreso(
                        juego=juego,
                        perfil=perfil,
                        plataforma_obj=plat_obj,
                        origen='psn',
                        external_id=ext_id,
                        nombre=nombre,
                        descripcion=desc,
                        icono_url=icono,
                        porcentaje_global=pct,
                        obtenido=obtenido,
                        fecha_obtenido=fecha_obtenido,
                    )
                    actualizado = True

    if actualizado:
        juego.logros_actualizados_en = ahora
        juego.save(update_fields=['logros_actualizados_en'])
        cuenta.ultima_sincronizacion = ahora
        cuenta.save(update_fields=['ultima_sincronizacion'])

    return actualizado
