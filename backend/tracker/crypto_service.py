import base64
import hashlib
from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings


def _obtener_fernet():
    clave_raw = getattr(settings, 'ENCRYPTION_KEY', '') or settings.SECRET_KEY
    digest = hashlib.sha256(clave_raw.encode('utf-8')).digest()
    key_b64 = base64.urlsafe_b64encode(digest)
    return Fernet(key_b64)


def cifrar_texto(texto_plano):
    if not texto_plano:
        return ''
    if isinstance(texto_plano, str) and texto_plano.startswith('enc::'):
        return texto_plano
    token = _obtener_fernet().encrypt(str(texto_plano).encode('utf-8')).decode('ascii')
    return f'enc::{token}'


def descifrar_texto(valor):
    if not valor:
        return ''
    if not isinstance(valor, str) or not valor.startswith('enc::'):
        return valor
    token = valor[5:].encode('ascii')
    try:
        return _obtener_fernet().decrypt(token).decode('utf-8')
    except InvalidToken:
        return ''
