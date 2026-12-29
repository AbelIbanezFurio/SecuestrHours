export type LucesModo = 'uno' | 'dos' | 'tres';
export type LucesAnim = 'estatico' | 'movimiento';
export type LucesMov = 'transicion' | 'rotacion';

export interface LucesPaleta {
  modo_color: LucesModo;
  color_primario: string;
  color_secundario: string;
  color_terciario: string;
  animacion: LucesAnim;
  tipo_movimiento: LucesMov;
}

export interface LucesConfig {
  modo_color: LucesModo;
  color_primario: string;
  color_secundario: string;
  color_terciario: string;
  animacion: LucesAnim;
  tipo_movimiento: LucesMov;
  fondo_oscuro: number;
  fondo_blur: number;
  tarjeta_cristal: boolean;
  tarjeta_opacidad: number;
  insignias_visibles: string[];
  paletas: LucesPaleta[];
}

export const LUCES_DEFAULT: LucesConfig = {
  modo_color: 'dos',
  color_primario: '#38bdf8',
  color_secundario: '#818cf8',
  color_terciario: '#a855f7',
  animacion: 'estatico',
  tipo_movimiento: 'transicion',
  fondo_oscuro: 45,
  fondo_blur: 0,
  tarjeta_cristal: false,
  tarjeta_opacidad: 42,
  insignias_visibles: [],
  paletas: [],
};

export function normalizarHexColor(hex: unknown, fallback = '#38bdf8'): string {
  if (typeof hex !== 'string') return fallback;
  const clean = hex.trim();
  return /^#[0-9a-fA-F]{6}$/.test(clean) ? clean.toLowerCase() : fallback;
}

export function hexToRgbStr(hex: string): string {
  const clean = normalizarHexColor(hex, '#38bdf8').slice(1);
  const r = parseInt(clean.slice(0, 2), 16);
  const g = parseInt(clean.slice(2, 4), 16);
  const b = parseInt(clean.slice(4, 6), 16);
  return `${r}, ${g}, ${b}`;
}

export function oscurecerHexColor(hex: string, factor = 0.45): string {
  const clean = normalizarHexColor(hex, '#38bdf8').slice(1);
  const r = Math.max(0, Math.round(parseInt(clean.slice(0, 2), 16) * (1 - factor)));
  const g = Math.max(0, Math.round(parseInt(clean.slice(2, 4), 16) * (1 - factor)));
  const b = Math.max(0, Math.round(parseInt(clean.slice(4, 6), 16) * (1 - factor)));
  const toHex = (n: number) => n.toString(16).padStart(2, '0');
  return `#${toHex(r)}${toHex(g)}${toHex(b)}`;
}

export function normalizarLucesConfig(raw: unknown): LucesConfig {
  const src = raw && typeof raw === 'object' ? (raw as Record<string, unknown>) : {};
  const modo: LucesModo =
    src['modo_color'] === 'uno' ? 'uno' : src['modo_color'] === 'tres' ? 'tres' : 'dos';
  const primario = normalizarHexColor(src['color_primario'], LUCES_DEFAULT.color_primario);
  const secundario =
    modo === 'uno'
      ? oscurecerHexColor(primario, 0.45)
      : normalizarHexColor(src['color_secundario'], LUCES_DEFAULT.color_secundario);
  const terciario =
    modo === 'tres'
      ? normalizarHexColor(src['color_terciario'], LUCES_DEFAULT.color_terciario)
      : secundario;
  const animacion: LucesAnim =
    modo !== 'uno' && src['animacion'] === 'movimiento' ? 'movimiento' : 'estatico';
  const tipoMov: LucesMov = src['tipo_movimiento'] === 'rotacion' ? 'rotacion' : 'transicion';

  const paletasRaw = Array.isArray(src['paletas']) ? src['paletas'] : [];
  const paletas: LucesPaleta[] = paletasRaw.slice(0, 5).map((pRaw) => {
    const p = pRaw && typeof pRaw === 'object' ? (pRaw as Record<string, unknown>) : {};
    const pModo: LucesModo =
      p['modo_color'] === 'uno' ? 'uno' : p['modo_color'] === 'tres' ? 'tres' : 'dos';
    const pPrim = normalizarHexColor(p['color_primario'], '#38bdf8');
    const pSec =
      pModo === 'uno'
        ? oscurecerHexColor(pPrim, 0.45)
        : normalizarHexColor(p['color_secundario'], '#818cf8');
    const pTer =
      pModo === 'tres' ? normalizarHexColor(p['color_terciario'], '#a855f7') : pSec;
    return {
      modo_color: pModo,
      color_primario: pPrim,
      color_secundario: pSec,
      color_terciario: pTer,
      animacion: p['animacion'] === 'movimiento' && pModo !== 'uno' ? 'movimiento' : 'estatico',
      tipo_movimiento: p['tipo_movimiento'] === 'rotacion' ? 'rotacion' : 'transicion',
    };
  });

  const fondoOscuro = Math.max(
    0,
    Math.min(85, Number(src['fondo_oscuro'] ?? LUCES_DEFAULT.fondo_oscuro)),
  );
  const fondoBlur = Math.max(0, Math.min(20, Number(src['fondo_blur'] ?? LUCES_DEFAULT.fondo_blur)));
  const tarjetaCristal = Boolean(src['tarjeta_cristal']);
  const tarjetaOpacidad = Math.max(
    10,
    Math.min(95, Number(src['tarjeta_opacidad'] ?? LUCES_DEFAULT.tarjeta_opacidad)),
  );
  const insigniasVisibles = Array.isArray(src['insignias_visibles'])
    ? (src['insignias_visibles'] as unknown[])
        .filter((x): x is string => typeof x === 'string')
        .slice(0, 6)
    : [];

  return {
    modo_color: modo,
    color_primario: primario,
    color_secundario: secundario,
    color_terciario: terciario,
    animacion,
    tipo_movimiento: tipoMov,
    fondo_oscuro: Number.isFinite(fondoOscuro) ? fondoOscuro : 45,
    fondo_blur: Number.isFinite(fondoBlur) ? fondoBlur : 0,
    tarjeta_cristal: tarjetaCristal,
    tarjeta_opacidad: Number.isFinite(tarjetaOpacidad) ? tarjetaOpacidad : 42,
    insignias_visibles: insigniasVisibles,
    paletas,
  };
}
