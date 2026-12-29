import os
import zlib
import struct
import hashlib
from pathlib import Path

# Directorio donde se guardan los avatares estáticos
BASE_DIR = Path(__file__).resolve().parent.parent.parent
AVATARS_DIR = BASE_DIR / 'frontend' / 'media' / 'avatars'

def hex_to_rgb(hex_str):
    hex_str = hex_str.lstrip('#')
    return tuple(int(hex_str[i:i+2], 16) for i in (0, 2, 4))

def save_png_rgba(filepath, width, height, rgba_data):
    png = b'\x89PNG\r\n\x1a\n'
    ihdr_data = struct.pack('>IIBBBBB', width, height, 8, 6, 0, 0, 0)
    ihdr_crc = zlib.crc32(b'IHDR' + ihdr_data)
    png += struct.pack('>I', len(ihdr_data)) + b'IHDR' + ihdr_data + struct.pack('>I', ihdr_crc)

    raw = bytearray()
    for y in range(height):
        raw.append(0)
        start = y * width * 4
        raw.extend(rgba_data[start : start + width * 4])

    compressed = zlib.compress(bytes(raw), level=9)
    idat_crc = zlib.crc32(b'IDAT' + compressed)
    png += struct.pack('>I', len(compressed)) + b'IDAT' + compressed + struct.pack('>I', idat_crc)

    iend_crc = zlib.crc32(b'IEND')
    png += struct.pack('>I', 0) + b'IEND' + struct.pack('>I', iend_crc)

    os.makedirs(os.path.dirname(os.path.abspath(filepath)), exist_ok=True)
    with open(filepath, 'wb') as f:
        f.write(png)

PALETTES = [
    {
        'name': 'Violeta / Cian Cyber',
        'bg': '#0f172a',
        'face': '#818cf8',
        'accent': '#38bdf8',
        'eye': '#ffffff',
        'pupil': '#1e1b4b',
        'mouth': '#312e81',
        'blush': '#f43f5e'
    },
    {
        'name': 'Cian / Púrpura Neón',
        'bg': '#0a192f',
        'face': '#38bdf8',
        'accent': '#a855f7',
        'eye': '#ffffff',
        'pupil': '#082f49',
        'mouth': '#0369a1',
        'blush': '#fb7185'
    },
    {
        'name': 'Púrpura / Magenta Eléctrico',
        'bg': '#180828',
        'face': '#a855f7',
        'accent': '#f43f5e',
        'eye': '#ffffff',
        'pupil': '#3b0764',
        'mouth': '#581c87',
        'blush': '#fbbf24'
    },
    {
        'name': 'Verde Cyber / Menta',
        'bg': '#052018',
        'face': '#34d399',
        'accent': '#38bdf8',
        'eye': '#ffffff',
        'pupil': '#022c22',
        'mouth': '#064e3b',
        'blush': '#f43f5e'
    },
    {
        'name': 'Oro Arcade / Fuego',
        'bg': '#1f1305',
        'face': '#fbbf24',
        'accent': '#f97316',
        'eye': '#ffffff',
        'pupil': '#451a03',
        'mouth': '#78350f',
        'blush': '#f43f5e'
    },
    {
        'name': 'Rosa Neón / Ámbar',
        'bg': '#1e0b18',
        'face': '#f43f5e',
        'accent': '#fbbf24',
        'eye': '#ffffff',
        'pupil': '#4c0519',
        'mouth': '#881337',
        'blush': '#fbcfe8'
    }
]

def generate_avatar_image(seed_str, filename, img_size=240, grid_dim=12):
    """
    Genera un archivo PNG de 240x240 con cuadrícula nítida de pixel art
    simulando expresiones faciales y accesorios gaming.
    """
    digest = hashlib.sha256(str(seed_str).encode('utf-8')).digest()
    pal = PALETTES[digest[0] % len(PALETTES)]
    expr = digest[1] % 6
    hair = digest[2] % 5
    has_headphones = (digest[3] % 2) == 0

    grid = [[pal['bg'] for _ in range(grid_dim)] for _ in range(grid_dim)]

    def set_cell(x, y, color):
        if 0 <= x < grid_dim and 0 <= y < grid_dim:
            grid[y][x] = color

    # 1. Base de la cabeza (centrada con redondeo de esquinas)
    for y in range(3, 10):
        for x in range(2, 10):
            if (y == 3 and (x in (2, 9))) or (y == 9 and (x in (2, 9))):
                continue
            set_cell(x, y, pal['face'])

    # 2. Pelo / Gorro / Casco superior
    if hair == 0:
        # Pelo spiky
        for x in range(3, 9): set_cell(x, 2, pal['accent'])
        set_cell(4, 1, pal['accent'])
        set_cell(7, 1, pal['accent'])
    elif hair == 1:
        # Visera gamer
        for x in range(2, 10): set_cell(x, 2, pal['accent'])
        for x in range(1, 11): set_cell(x, 3, pal['accent'])
    elif hair == 2:
        # Flequillo lateral
        for x in range(2, 8): set_cell(x, 2, pal['accent'])
        set_cell(2, 3, pal['accent'])
        set_cell(3, 3, pal['accent'])
        set_cell(2, 4, pal['accent'])
    elif hair == 3:
        # Corona arcade / cuernos pixel
        set_cell(2, 1, pal['accent'])
        set_cell(5, 2, pal['accent'])
        set_cell(6, 2, pal['accent'])
        set_cell(9, 1, pal['accent'])
        for x in range(3, 9): set_cell(x, 2, pal['accent'])
    else:
        # Gorro Beanie
        for x in range(3, 9): set_cell(x, 1, pal['accent'])
        for x in range(2, 10): set_cell(x, 2, pal['accent'])

    # 3. Auriculares Gaming
    if has_headphones:
        for y in range(4, 8):
            set_cell(1, y, pal['accent'])
            set_cell(10, y, pal['accent'])
        set_cell(1, 3, pal['accent'])
        set_cell(10, 3, pal['accent'])
        set_cell(2, 2, pal['accent'])
        set_cell(9, 2, pal['accent'])
        set_cell(10, 8, pal['accent'])
        set_cell(9, 8, pal['accent'])

    # 4. Expresiones faciales
    if expr == 0:
        # Feliz: ojos grandes + sonrisa + blush
        set_cell(3, 5, pal['eye']); set_cell(4, 5, pal['pupil'])
        set_cell(3, 6, pal['pupil']); set_cell(4, 6, pal['eye'])
        set_cell(7, 5, pal['eye']); set_cell(8, 5, pal['pupil'])
        set_cell(7, 6, pal['pupil']); set_cell(8, 6, pal['eye'])
        for x in range(4, 8): set_cell(x, 8, pal['mouth'])
        set_cell(2, 7, pal['blush']); set_cell(9, 7, pal['blush'])
    elif expr == 1:
        # Visor Cyber / Gafas de sol con reflejo de luz
        for x in range(2, 10): set_cell(x, 5, pal['accent'])
        set_cell(3, 5, '#ffffff'); set_cell(4, 5, '#ffffff')
        set_cell(6, 8, pal['mouth']); set_cell(7, 8, pal['mouth']); set_cell(8, 7, pal['mouth'])
    elif expr == 2:
        # Guiño pícaro: ojo izquierdo guiñado, derecho abierto
        set_cell(3, 5, pal['pupil']); set_cell(4, 5, pal['pupil'])
        set_cell(7, 5, pal['eye']); set_cell(8, 5, pal['pupil'])
        set_cell(7, 6, pal['pupil']); set_cell(8, 6, pal['pupil'])
        set_cell(5, 8, pal['mouth']); set_cell(6, 8, pal['mouth'])
        set_cell(2, 7, pal['blush']); set_cell(9, 7, pal['blush'])
    elif expr == 3:
        # Pro-Gamer concentrado: cejas inclinadas + mirada fija
        set_cell(3, 4, pal['pupil']); set_cell(4, 5, pal['pupil'])
        set_cell(8, 4, pal['pupil']); set_cell(7, 5, pal['pupil'])
        set_cell(3, 6, pal['eye']); set_cell(4, 6, pal['pupil'])
        set_cell(7, 6, pal['pupil']); set_cell(8, 6, pal['eye'])
        set_cell(5, 8, pal['mouth']); set_cell(6, 8, pal['mouth'])
    elif expr == 4:
        # Risa abierta / Dientes (^ ^)
        set_cell(3, 5, pal['pupil']); set_cell(4, 4, pal['pupil']); set_cell(5, 5, pal['pupil'])
        set_cell(6, 5, pal['pupil']); set_cell(7, 4, pal['pupil']); set_cell(8, 5, pal['pupil'])
        for x in range(4, 8): set_cell(x, 7, '#ffffff')
        for x in range(4, 8): set_cell(x, 8, pal['mouth'])
        set_cell(2, 7, pal['blush']); set_cell(9, 7, pal['blush'])
    else:
        # Retro Arcade / Sorpresa :O
        set_cell(3, 5, pal['eye']); set_cell(4, 5, pal['eye'])
        set_cell(7, 5, pal['eye']); set_cell(8, 5, pal['eye'])
        set_cell(5, 7, pal['mouth']); set_cell(6, 7, pal['mouth'])
        set_cell(5, 8, pal['mouth']); set_cell(6, 8, pal['mouth'])
        set_cell(2, 7, pal['blush']); set_cell(9, 7, pal['blush'])

    # Escalar a imagen de 240x240 px (bloques de 20x20)
    block_size = img_size // grid_dim
    rgba_bytes = bytearray(img_size * img_size * 4)

    for gy in range(grid_dim):
        for gx in range(grid_dim):
            color_hex = grid[gy][gx]
            r, g, b = hex_to_rgb(color_hex)
            for py in range(gy * block_size, (gy + 1) * block_size):
                for px in range(gx * block_size, (gx + 1) * block_size):
                    idx = (py * img_size + px) * 4
                    rgba_bytes[idx] = r
                    rgba_bytes[idx + 1] = g
                    rgba_bytes[idx + 2] = b
                    rgba_bytes[idx + 3] = 255

    filepath = AVATARS_DIR / filename
    save_png_rgba(str(filepath), img_size, img_size, rgba_bytes)
    return f"/static/avatars/{filename}"

def es_avatar_procedural(url):
    return bool(url and url.startswith('/static/avatars/avatar_'))


def asegurar_avatar_perfil(perfil, forzar_nuevo=False):
    """
    Garantiza que el perfil tenga un archivo PNG generado y su ruta guardada en la base de datos.
    Al regenerar, guarda el avatar procedural anterior en el histórico (máx 5).
    """
    import time
    clean_name = perfil.nickname.replace('@', '').strip().lower() or f"user_{perfil.id}"
    seed = perfil.avatar_seed or clean_name

    if forzar_nuevo:
        # Guardar la imagen actual en el histórico si es procedural (no contarán las del usuario)
        historial = list(perfil.avatar_historial or [])
        if es_avatar_procedural(perfil.foto_url):
            if perfil.foto_url in historial:
                historial.remove(perfil.foto_url)
            historial.insert(0, perfil.foto_url)
            # Mantener máximo 5 hacia atrás
            perfil.avatar_historial = historial[:5]

        ts = int(time.time() * 1000)
        seed = f"{clean_name}_{ts}"
        perfil.avatar_seed = seed
        filename = f"avatar_{clean_name}_{ts}.png"
        relative_url = generate_avatar_image(seed, filename)
        perfil.foto_url = relative_url
        perfil.save(update_fields=['foto_url', 'avatar_seed', 'avatar_historial'])
        return relative_url

    # Si no se fuerza uno nuevo, verificar si ya tiene foto_url válida
    if perfil.foto_url:
        if es_avatar_procedural(perfil.foto_url):
            existing_filename = perfil.foto_url.split('/')[-1]
            if (AVATARS_DIR / existing_filename).exists():
                return perfil.foto_url
        else:
            # Es una foto puesta por el usuario
            return perfil.foto_url

    # Generar avatar inicial
    ts = int(time.time() * 1000)
    filename = f"avatar_{clean_name}_{ts}.png"
    relative_url = generate_avatar_image(seed, filename)
    perfil.foto_url = relative_url
    perfil.save(update_fields=['foto_url', 'avatar_seed'])
    return relative_url


def restaurar_avatar_perfil(perfil, target_url):
    """
    Restaura una imagen procedural del histórico (hasta 5 hacia atrás) como foto activa.
    """
    historial = list(perfil.avatar_historial or [])
    if target_url not in historial:
        raise ValueError('La imagen seleccionada no pertenece al histórico de este perfil.')

    historial.remove(target_url)
    # Si la foto actual también es procedural, pasa al histórico
    if es_avatar_procedural(perfil.foto_url) and perfil.foto_url != target_url:
        if perfil.foto_url in historial:
            historial.remove(perfil.foto_url)
        historial.insert(0, perfil.foto_url)

    perfil.avatar_historial = historial[:5]
    perfil.foto_url = target_url
    perfil.save(update_fields=['foto_url', 'avatar_historial'])
    return perfil
