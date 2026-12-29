import json
import tempfile
from pathlib import Path
from django.test import TestCase, override_settings
from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.cache import cache
from rest_framework.test import APIClient

from .models import (
    Plataforma,
    Juego,
    JuegoPlataforma,
    DesgloseHoras,
    GrupoDesglose,
    Perfil,
    SolicitudAmistad,
    CuentaVinculada,
    LogroJuego,
    LogroUsuario,
)
from .crypto_service import cifrar_texto, descifrar_texto


PNG_1X1 = (
    b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01'
    b'\x08\x06\x00\x00\x00\x1f\x15c4\x00\x00\x00\nIDATx\x9cc\x00\x01\x00'
    b'\x00\x05\x00\x01\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82'
)


class SecuestrHoursSuiteTest(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.user = User.objects.create_user(
            username='tester1',
            email='tester1@secuestrhours.local',
            password='PasswordSeguro123!'
        )
        self.perfil = Perfil.objects.create(
            user=self.user,
            nickname='@tester1',
            nombre_real='Tester Uno',
        )
        self.ps5 = Plataforma.objects.create(nombre='PlayStation 5', abreviatura='PS5', marca='PlayStation')
        self.stm = Plataforma.objects.create(nombre='Steam', abreviatura='STM', marca='PC')

    def test_security_access_control_and_headers(self):
        # Anónimo no puede acceder a datos privados
        self.assertIn(self.client.get('/api/juegos/').status_code, (401, 403))
        self.assertIn(self.client.get('/api/perfil/').status_code, (401, 403))
        self.assertIn(self.client.get('/api/estadisticas/').status_code, (401, 403))

        # Auth status responde 200
        r_status = self.client.get('/api/auth/status/')
        self.assertEqual(r_status.status_code, 200)
        self.assertFalse(r_status.json()['authenticated'])

        # Cabeceras de seguridad presentes
        self.assertEqual(r_status['X-Content-Type-Options'], 'nosniff')
        self.assertEqual(r_status['X-Frame-Options'], 'DENY')
        self.assertIn('Content-Security-Policy', r_status)

    def test_auth_registro_login_logout(self):
        r_nick = self.client.get('/api/check-nickname/?nickname=@nuevo_user')
        self.assertEqual(r_nick.status_code, 200)
        self.assertTrue(r_nick.json()['available'])

        r_reg = self.client.post('/api/registro/', {
            'email': 'nuevo@test.local',
            'password': 'PasswordSeguro123!',
            'confirm_password': 'PasswordSeguro123!',
            'nickname': '@nuevo_user',
            'recordar': True,
        }, format='json')
        self.assertEqual(r_reg.status_code, 201)

        r_out = self.client.post('/api/logout/')
        self.assertEqual(r_out.status_code, 200)

        r_bad = self.client.post('/api/login/', {
            'identifier': '@nuevo_user',
            'password': 'wrong',
        }, format='json')
        self.assertEqual(r_bad.status_code, 401)

        r_ok = self.client.post('/api/login/', {
            'identifier': '@nuevo_user',
            'password': 'PasswordSeguro123!',
        }, format='json')
        self.assertEqual(r_ok.status_code, 200)

    def test_juegos_tramos_desgloses_grupos_y_platinos(self):
        self.client.force_authenticate(user=self.user)

        # Crear juego
        r_j = self.client.post('/api/juegos/', {'titulo': 'Juego Test'}, format='json')
        self.assertEqual(r_j.status_code, 201)
        jid = r_j.json()['id']

        # Crear tramo multiplataforma
        r_jp = self.client.post('/api/juegos-plataformas/', {
            'juego': jid,
            'plataformas_ids': [self.ps5.id, self.stm.id],
        }, format='json')
        self.assertEqual(r_jp.status_code, 201)
        jp_id = r_jp.json()['id']

        # Crear desgloses
        r_d1 = self.client.post('/api/desgloses/', {
            'juego_plataforma': jp_id,
            'concepto': 'Modo Historia',
            'horas': 40,
        }, format='json')
        r_d2 = self.client.post('/api/desgloses/', {
            'juego_plataforma': jp_id,
            'concepto': 'Online',
            'horas': 15,
        }, format='json')
        self.assertEqual(r_d1.status_code, 201)
        self.assertEqual(r_d2.status_code, 201)
        d1_id, d2_id = r_d1.json()['id'], r_d2.json()['id']

        # Crear contenedor y mover desgloses dentro
        r_g = self.client.post('/api/grupos-desglose/', {
            'juego_plataforma': jp_id,
            'nombre': 'Java Edition',
        }, format='json')
        self.assertEqual(r_g.status_code, 201)
        g_id = r_g.json()['id']

        self.assertEqual(self.client.patch(f'/api/desgloses/{d1_id}/', {'grupo': g_id}, format='json').status_code, 200)
        self.assertEqual(self.client.patch(f'/api/desgloses/{d2_id}/', {'grupo': g_id}, format='json').status_code, 200)
        self.assertEqual(self.client.get(f'/api/grupos-desglose/{g_id}/').json()['total_horas'], 55.0)

        # Marcar platino en PS5 y comprobar estadísticas
        r_plat = self.client.patch(f'/api/juegos-plataformas/{jp_id}/', {
            'plataformas_platinadas': [self.ps5.id],
        }, format='json')
        self.assertEqual(r_plat.status_code, 200)
        r_stats = self.client.get('/api/estadisticas/').json()
        self.assertEqual(r_stats['completados_por_marca']['PlayStation'], 1)
        self.assertEqual(r_stats['total_completados'], 1)

        # Eliminar contenedor conserva desgloses
        self.assertEqual(self.client.delete(f'/api/grupos-desglose/{g_id}/').status_code, 204)
        self.assertIsNone(DesgloseHoras.objects.get(pk=d1_id).grupo)

        # Logro manual crear/toggle/eliminar
        r_lc = self.client.post(f'/api/juegos/{jid}/logros/manual/', {
            'accion': 'crear', 'nombre': 'Trofeo Oro', 'plataforma_id': self.ps5.id
        }, format='json')
        self.assertEqual(r_lc.status_code, 201)
        lid = r_lc.json()['id']

        r_lt = self.client.post(f'/api/juegos/{jid}/logros/manual/', {
            'accion': 'toggle', 'logro_id': lid, 'plataforma_id': self.ps5.id
        }, format='json')
        self.assertTrue(r_lt.json()['obtenido'])

        r_ld = self.client.post(f'/api/juegos/{jid}/logros/manual/', {
            'accion': 'eliminar', 'logro_id': lid
        }, format='json')
        self.assertEqual(r_ld.status_code, 200)

    def test_limite_anclar_seis_juegos(self):
        self.client.force_authenticate(user=self.user)
        juegos = [Juego.objects.create(perfil=self.perfil, titulo=f'Pin {i}') for i in range(7)]

        for i in range(6):
            r = self.client.post(f'/api/juegos/{juegos[i].id}/anclar/')
            self.assertEqual(r.status_code, 200)
            self.assertTrue(r.json()['anclado'])

        r7 = self.client.post(f'/api/juegos/{juegos[6].id}/anclar/')
        self.assertEqual(r7.status_code, 400)

        self.assertEqual(self.client.post(f'/api/juegos/{juegos[0].id}/anclar/').status_code, 200)
        self.assertEqual(self.client.post(f'/api/juegos/{juegos[6].id}/anclar/').status_code, 200)

    def test_amigos_y_estado_online(self):
        user2 = User.objects.create_user(username='tester2', email='t2@test.local', password='PasswordSeguro123!')
        perfil2 = Perfil.objects.create(user=user2, nickname='@tester2', nombre_real='Tester Dos')

        c1 = APIClient()
        c1.force_authenticate(user=self.user)
        c2 = APIClient()
        c2.force_authenticate(user=user2)

        # No amigo -> 403 al ver perfil
        self.assertEqual(c1.get(f'/api/amigos/{perfil2.id}/perfil/').status_code, 403)

        # Solicitar amistad sin @
        self.assertEqual(c1.post('/api/amigos/solicitar/', {'nickname': 'tester2'}, format='json').status_code, 201)

        # Aceptar desde tester2
        sols = c2.get('/api/amigos/').json()['solicitudes_recibidas']
        self.assertEqual(len(sols), 1)
        self.assertEqual(
            c2.post('/api/amigos/responder/', {'solicitud_id': sols[0]['id'], 'accion': 'aceptar'}, format='json').status_code,
            200
        )

        # Ver amigo online y su perfil
        amigos = c1.get('/api/amigos/').json()['amigos']
        self.assertEqual(len(amigos), 1)
        self.assertTrue(amigos[0]['online'])
        self.assertEqual(c1.get(f'/api/amigos/{perfil2.id}/perfil/').status_code, 200)

        # Offline beacon marca offline inmediatamente
        self.assertEqual(c2.post('/api/amigos/offline/').status_code, 200)
        amigos_after = c1.get('/api/amigos/').json()['amigos']
        self.assertFalse(amigos_after[0]['online'])

    def test_cifrado_tokens_en_reposo(self):
        raw_token = 'mi_token_secreto_xbox_o_psn_123456'
        cuenta = CuentaVinculada.objects.create(
            perfil=self.perfil,
            plataforma='psn',
            external_user_id='12345',
            display_name='tester_psn',
            access_token=raw_token,
            refresh_token='refresh_abc',
        )
        cuenta.refresh_from_db()
        self.assertTrue(cuenta.access_token.startswith('enc::'))
        self.assertNotIn(raw_token, cuenta.access_token)
        self.assertEqual(cuenta.get_access_token(), raw_token)
        self.assertEqual(cuenta.get_refresh_token(), 'refresh_abc')

        # Comprobar utilidad directa
        c = cifrar_texto('secreto')
        self.assertTrue(c.startswith('enc::'))
        self.assertEqual(descifrar_texto(c), 'secreto')

    def test_subida_media_perfil_y_portada_en_dir_temporal(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            with override_settings(FRONTEND_DIR=Path(tmpdir)):
                self.client.force_authenticate(user=self.user)

                f_av = SimpleUploadedFile('av.png', PNG_1X1, content_type='image/png')
                r_av = self.client.post('/api/perfil/media/', {'tipo': 'avatar', 'archivo': f_av})
                self.assertEqual(r_av.status_code, 200)
                self.assertTrue(r_av.json()['foto_url'].startswith('/static/uploads/avatars/'))

                r_del = self.client.delete('/api/perfil/media/', {'tipo': 'avatar'}, format='json')
                self.assertEqual(r_del.status_code, 200)
                self.assertTrue(r_del.json()['foto_url'].startswith('/static/avatars/'))

                j = Juego.objects.create(perfil=self.perfil, titulo='Juego Portada')
                f_cov = SimpleUploadedFile('cov.png', PNG_1X1, content_type='image/png')
                r_cov = self.client.post(f'/api/juegos/{j.id}/portada/', {'archivo': f_cov})
                self.assertEqual(r_cov.status_code, 200)
                self.assertTrue(r_cov.json()['portada_url'].startswith('/static/uploads/portadas/custom_'))
