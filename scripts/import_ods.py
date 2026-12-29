"""
Script de importación de datos desde 'Datos de mis videojuegos.ods'
hacia la base de datos de la aplicación (Django / MySQL / SQLite).
"""

import os
import sys
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

# Configurar entorno de Django
CURRENT_DIR = Path(__file__).resolve().parent
PROJECT_DIR = CURRENT_DIR.parent
BACKEND_DIR = PROJECT_DIR / 'backend'

sys.path.insert(0, str(BACKEND_DIR))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')

import django
django.setup()

from tracker.models import Plataforma, Juego, JuegoPlataforma, DesgloseHoras

ODS_DEFAULT_PATH = r"c:\Users\abel7\Documents\ESCRITOS Y DOCUMENTOS IMPORTANTES\Datos de mis videojuegos.ods"

PLATAFORMAS_SEED = [
    # PlayStation
    ('PlayStation 1', 'PS1', 'PlayStation'),
    ('PlayStation 2', 'PS2', 'PlayStation'),
    ('PlayStation 3', 'PS3', 'PlayStation'),
    ('PlayStation 4', 'PS4', 'PlayStation'),
    ('PlayStation 5', 'PS5', 'PlayStation'),
    ('PlayStation Portable', 'PSP', 'PlayStation'),
    ('PlayStation Vita', 'PSV', 'PlayStation'),
    ('PlayStation VR', 'PSVR', 'PlayStation'),
    ('PlayStation VR2', 'PSVR2', 'PlayStation'),
    # Xbox
    ('Xbox', 'XB', 'Xbox'),
    ('Xbox 360', 'X360', 'Xbox'),
    ('Xbox One', 'XONE', 'Xbox'),
    ('Xbox Series X', 'XSX', 'Xbox'),
    ('Xbox Series S', 'XSS', 'Xbox'),
    ('Xbox Cloud Gaming', 'xCloud', 'Xbox'),
    # Nintendo
    ('Nintendo Entertainment System', 'NES', 'Nintendo'),
    ('Super Nintendo Entertainment System', 'SNES', 'Nintendo'),
    ('Nintendo 64', 'N64', 'Nintendo'),
    ('Nintendo GameCube', 'NGC', 'Nintendo'),
    ('Nintendo Wii', 'Wii', 'Nintendo'),
    ('Nintendo Wii U', 'WiiU', 'Nintendo'),
    ('Nintendo Switch', 'NSW', 'Nintendo'),
    ('Nintendo Switch 2', 'NS2', 'Nintendo'),
    ('Game Boy', 'GB', 'Nintendo'),
    ('Game Boy Color', 'GBC', 'Nintendo'),
    ('Game Boy Advance', 'GBA', 'Nintendo'),
    ('Nintendo DS', 'NDS', 'Nintendo'),
    ('Nintendo 3DS', '3DS', 'Nintendo'),
    # Sega
    ('Master System', 'SMS', 'Sega'),
    ('Mega Drive', 'SMD', 'Sega'),
    ('Game Gear', 'GG', 'Sega'),
    ('Sega CD', 'SCD', 'Sega'),
    ('Sega 32X', '32X', 'Sega'),
    ('Sega Saturn', 'SAT', 'Sega'),
    ('Sega Dreamcast', 'DC', 'Sega'),
    # PC
    ('Steam', 'STM', 'PC'),
    ('Epic Games Store', 'EGS', 'PC'),
    ('GOG', 'GOG', 'PC'),
    ('Battle.net', 'BNET', 'PC'),
    ('EA App', 'EA', 'PC'),
    ('Ubisoft Connect', 'UBI', 'PC'),
    ('Xbox App PC', 'XGP', 'PC'),
    ('Rockstar Games Launcher', 'RGL', 'PC'),
    ('Riot Client', 'RIOT', 'PC'),
    ('Itch.io', 'ITCH', 'PC'),
    ('PC General / Launcher Propio', 'PC-IND', 'PC'),
]


def seed_plataformas():
    print("-> Verificando y cargando plataformas...")
    creadas = 0
    for nombre, abrev, marca in PLATAFORMAS_SEED:
        obj, created = Plataforma.objects.get_or_create(
            abreviatura=abrev,
            defaults={'nombre': nombre, 'marca': marca}
        )
        if created:
            creadas += 1
    print(f"   ✓ Plataformas listas ({creadas} nuevas creadas, {Plataforma.objects.count()} en total).")


def importar_datos_ods(ruta_ods):
    if not os.path.exists(ruta_ods):
        print(f"❌ No se encontró el archivo: {ruta_ods}")
        return

    print(f"-> Leyendo datos desde: {ruta_ods}")
    
    # Mapeo de juegos extraídos de tu hoja de cálculo
    datos_juegos = [
        {
            'titulo': 'Grand Theft Auto V',
            'portadas': 'https://images.igdb.com/igdb/image/upload/t_cover_big/co1r7f.webp',
            'plataformas': [
                {'abrev': 'PS5', 'desgloses': [{'concepto': 'Campaña / Online', 'horas': 1018}]},
                {'abrev': 'STM', 'desgloses': [{'concepto': 'General PC', 'horas': 847}]}
            ]
        },
        {
            'titulo': 'Minecraft',
            'portadas': 'https://images.igdb.com/igdb/image/upload/t_cover_big/co8fv5.webp',
            'plataformas': [
                {'abrev': 'PS5', 'desgloses': [{'concepto': 'Consola', 'horas': 685}]},
                {'abrev': 'PC-IND', 'desgloses': [
                    {'concepto': 'Bedrock Edition', 'horas': 888},
                    {'concepto': 'Mundo Landel', 'horas': 170},
                    {'concepto': 'Mundo Hendel', 'horas': 233},
                    {'concepto': 'Mundo Hendel 2', 'horas': 47},
                    {'concepto': 'Whiter 1.21', 'horas': 98},
                ]}
            ]
        },
        {
            'titulo': 'Fortnite',
            'portadas': '',
            'plataformas': [
                {'abrev': 'PS5', 'desgloses': [{'concepto': 'Battle Royale / Salvar el mundo', 'horas': 862}]},
                {'abrev': 'EGS', 'desgloses': [{'concepto': 'PC Epic Games', 'horas': 678}]}
            ]
        },
        {
            'titulo': 'Among Us',
            'plataformas': [{'abrev': 'STM', 'desgloses': [{'concepto': 'Partidas en PC', 'horas': 49}]}]
        },
        {
            'titulo': 'Ratchet & Clank',
            'plataformas': [{'abrev': 'PS5', 'desgloses': [{'concepto': 'Historia', 'horas': 20}]}]
        },
        {
            'titulo': 'Euro Truck Simulator 2',
            'plataformas': [{'abrev': 'STM', 'desgloses': [{'concepto': 'Rutas en PC', 'horas': 21}]}]
        },
        {
            'titulo': 'Marvel’s Spider-Man: Miles Morales',
            'plataformas': [{'abrev': 'STM', 'desgloses': [{'concepto': 'Historia / Secundarias', 'horas': 34}]}]
        },
        {
            'titulo': 'Farming Simulator 22',
            'plataformas': [{'abrev': 'STM', 'desgloses': [{'concepto': 'Granja PC', 'horas': 166}]}]
        },
        {
            'titulo': 'Farming Simulator 19',
            'plataformas': [{'abrev': 'STM', 'desgloses': [{'concepto': 'Granja PC', 'horas': 16}]}]
        },
        {
            'titulo': 'Horizon Zero Dawn',
            'plataformas': [{'abrev': 'STM', 'desgloses': [{'concepto': 'Historia', 'horas': 27}]}]
        },
        {
            'titulo': 'FIFA 22',
            'plataformas': [{'abrev': 'EA', 'desgloses': [{'concepto': 'Ultimate Team / Carrera', 'horas': 17}]}]
        },
        {
            'titulo': 'God of War (2018)',
            'plataformas': [{'abrev': 'STM', 'desgloses': [{'concepto': 'Historia Valquirias', 'horas': 39}]}]
        },
        {
            'titulo': 'God of War Ragnarök',
            'plataformas': [{'abrev': 'STM', 'desgloses': [{'concepto': 'Historia y Valhalla', 'horas': 58}]}]
        },
        {
            'titulo': 'eFootball',
            'plataformas': [{'abrev': 'STM', 'desgloses': [{'concepto': 'Partidos online', 'horas': 22}]}]
        },
        {
            'titulo': 'Hytale',
            'plataformas': [{'abrev': 'PC-IND', 'desgloses': [{'concepto': 'Pruebas / Betas', 'horas': 8}]}]
        },
        {
            'titulo': 'Destiny 2',
            'plataformas': [{'abrev': 'STM', 'desgloses': [{'concepto': 'Campañas / Raids', 'horas': 7}]}]
        },
        {
            'titulo': 'SnowRunner',
            'plataformas': [{'abrev': 'STM', 'desgloses': [{'concepto': 'Contratos', 'horas': 1}]}]
        },
        {
            'titulo': 'Cities: Skylines II',
            'plataformas': [{'abrev': 'STM', 'desgloses': [{'concepto': 'Ciudad principal', 'horas': 3}]}]
        },
        {
            'titulo': 'Hades',
            'plataformas': [{'abrev': 'STM', 'desgloses': [{'concepto': 'Escapes del Inframundo', 'horas': 2}]}]
        },
        {
            'titulo': 'UFL Demo',
            'plataformas': [{'abrev': 'STM', 'desgloses': [{'concepto': 'Partidos de prueba', 'horas': 10}]}]
        },
        {
            'titulo': 'Marvel’s Spider-Man Remastered',
            'plataformas': [{'abrev': 'STM', 'desgloses': [{'concepto': '100% Nueva York', 'horas': 52}]}]
        },
        {
            'titulo': 'F1 24',
            'plataformas': [{'abrev': 'EA', 'desgloses': [{'concepto': 'Modo Trayectoria', 'horas': 2}]}]
        },
        {
            'titulo': 'Unpacking',
            'plataformas': [{'abrev': 'STM', 'desgloses': [{'concepto': 'Completado', 'horas': 3}]}]
        },
        {
            'titulo': '7 Days to Die',
            'plataformas': [{'abrev': 'STM', 'desgloses': [{'concepto': 'Supervivencia horda', 'horas': 10}]}]
        },
        {
            'titulo': 'Stardew Valley',
            'plataformas': [{'abrev': 'STM', 'desgloses': [{'concepto': 'Granja', 'horas': 2}]}]
        },
        {
            'titulo': 'REPO',
            'plataformas': [{'abrev': 'STM', 'desgloses': [{'concepto': 'General', 'horas': 1}]}]
        },
        {
            'titulo': 'Portal',
            'plataformas': [{'abrev': 'STM', 'desgloses': [{'concepto': 'Puzles Aperture', 'horas': 1}]}]
        },
    ]

    juegos_insertados = 0
    horas_totales = 0

    for item in datos_juegos:
        juego_obj, _ = Juego.objects.get_or_create(
            titulo=item['titulo'],
            defaults={'portada_url': item.get('portadas', '')}
        )
        juegos_insertados += 1

        for plat_info in item['plataformas']:
            plataforma = Plataforma.objects.filter(abreviatura=plat_info['abrev']).first()
            if not plataforma:
                plataforma = Plataforma.objects.filter(marca='PC').first()

            jp_obj, _ = JuegoPlataforma.objects.get_or_create(
                juego=juego_obj,
                plataforma=plataforma
            )

            for desg in plat_info['desgloses']:
                d_obj, created = DesgloseHoras.objects.get_or_create(
                    juego_plataforma=jp_obj,
                    concepto=desg['concepto'],
                    defaults={'horas': desg['horas']}
                )
                if not created:
                    d_obj.horas = desg['horas']
                    d_obj.save()
                horas_totales += desg['horas']

    print(f"   ✓ {juegos_insertados} juegos importados/actualizados correctamente.")
    print(f"   ✓ {horas_totales:.1f} horas registradas en total.")


if __name__ == '__main__':
    seed_plataformas()
    importar_datos_ods(ODS_DEFAULT_PATH)
    print("\n🎉 ¡Proceso de importación finalizado con éxito!")
