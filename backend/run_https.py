import os
import sys
import socket
import datetime
import ipaddress
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
CERTS_DIR = BASE_DIR / 'certs'
CERT_PATH = CERTS_DIR / 'cert.pem'
KEY_PATH = CERTS_DIR / 'key.pem'


def _obtener_ips_locales():
    ips = {'127.0.0.1'}
    try:
        hostname = socket.gethostname()
        for info in socket.getaddrinfo(hostname, None, socket.AF_INET):
            ip = info[4][0]
            if ip:
                ips.add(ip)
    except Exception:
        pass
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(('8.8.8.8', 80))
        ips.add(s.getsockname()[0])
        s.close()
    except Exception:
        pass
    return sorted(ips)


def asegurar_certificado_ssl():
    if CERT_PATH.is_file() and KEY_PATH.is_file():
        return

    from cryptography import x509
    from cryptography.x509.oid import NameOID
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import rsa

    CERTS_DIR.mkdir(parents=True, exist_ok=True)
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)

    subject = issuer = x509.Name([
        x509.NameAttribute(NameOID.COMMON_NAME, 'SecuestrHours Local HTTPS'),
        x509.NameAttribute(NameOID.ORGANIZATION_NAME, 'SecuestrHours'),
    ])

    san_list = [x509.DNSName('localhost')]
    for ip_str in _obtener_ips_locales():
        try:
            san_list.append(x509.IPAddress(ipaddress.ip_address(ip_str)))
        except ValueError:
            pass

    now = datetime.datetime.now(datetime.timezone.utc)
    cert = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(issuer)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - datetime.timedelta(minutes=5))
        .not_valid_after(now + datetime.timedelta(days=825))
        .add_extension(x509.SubjectAlternativeName(san_list), critical=False)
        .sign(key, hashes.SHA256())
    )

    KEY_PATH.write_bytes(
        key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.TraditionalOpenSSL,
            encryption_algorithm=serialization.NoEncryption(),
        )
    )
    CERT_PATH.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    print(f'[HTTPS] Certificado autofirmado generado en {CERTS_DIR}')


def main():
    asegurar_certificado_ssl()
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
    os.environ['SECUESTRHOURS_HTTPS'] = '1'

    import django
    django.setup()

    from django.core.wsgi import get_wsgi_application
    from django.contrib.staticfiles.handlers import StaticFilesHandler
    from cheroot.wsgi import Server as WSGIServer
    from cheroot.ssl.builtin import BuiltinSSLAdapter

    app = StaticFilesHandler(get_wsgi_application())
    port = int(os.environ.get('SECUESTRHOURS_HTTPS_PORT', '8443'))
    server = WSGIServer(('0.0.0.0', port), app)
    server.ssl_adapter = BuiltinSSLAdapter(str(CERT_PATH), str(KEY_PATH))

    ips = _obtener_ips_locales()
    print('========================================================')
    print(f' SecuestrHours HTTPS activo en https://127.0.0.1:{port}/')
    for ip in ips:
        if ip != '127.0.0.1':
            print(f' Accesible en LAN segura:    https://{ip}:{port}/')
    print(' Pulsa Ctrl + C para detener el servidor.')
    print('========================================================')

    try:
        server.start()
    except KeyboardInterrupt:
        server.stop()


if __name__ == '__main__':
    main()
