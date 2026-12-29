import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { firstValueFrom } from 'rxjs';

export interface InsigniaItem {
  id: string;
  nombre: string;
  descripcion: string;
  categoria: string;
  tier: string;
  desbloqueada: boolean;
  progreso?: string;
}

export interface ExpositorCompletado {
  id: number;
  titulo: string;
  portada_url?: string | null;
  total_horas: number;
  plataformas_platinadas?: { id: number; abreviatura: string; marca: string }[];
}

export interface ExpositorLogro {
  logro_id: number;
  nombre: string;
  juego_titulo: string;
  icono_url?: string | null;
  porcentaje_global?: number | null;
  fecha?: string;
}

export interface ExpositoresDatos {
  estadisticas?: Estadisticas;
  completados?: ExpositorCompletado[];
  logros_obtenidos?: ExpositorLogro[];
  ultimos_logros?: ExpositorLogro[];
  insignias?: InsigniaItem[];
}

export interface ExpositorModulo {
  tipo: 'estadisticas' | 'completados' | 'logros' | 'ultimos_logros';
  cols?: number;
  orden?: string[];
  destacado?: string | null;
  destacado_id?: number | null;
  mostrar_todos?: boolean;
  juegos_ids?: number[];
  logros_ids?: number[];
  cantidad?: number;
}

export interface Perfil {
  id: number;
  username: string;
  email: string;
  nickname: string;
  nombre_real: string;
  biografia: string;
  fecha_nacimiento: string | null;
  direccion: string;
  avatar_seed: string;
  foto_url: string;
  avatar_historial: string[];
  banner_url: string;
  fondo_url: string;
  expositores_json: ExpositorModulo[];
  luces_json: Record<string, unknown>;
  sync_logros_activa: boolean;
  online?: boolean;
  expositores_datos?: ExpositoresDatos;
}

export interface AmigoItem {
  id: number;
  nickname: string;
  nombre_real?: string;
  foto_url?: string;
  online?: boolean;
}

export interface SolicitudAmistadItem {
  id: number;
  de_usuario: AmigoItem;
  creada_en?: string;
}

export interface AmigosResponse {
  amigos: AmigoItem[];
  solicitudes_pendientes: SolicitudAmistadItem[];
}

export interface CuentaVinculadaItem {
  plataforma: 'steam' | 'psn' | 'xbox' | string;
  external_user_id: string;
  display_name?: string;
  ultima_sincronizacion?: string | null;
}

export interface CuentasVinculadasResponse {
  cuentas: CuentaVinculadaItem[];
  steam_api_configurada?: boolean;
  xbox_api_configurada?: boolean;
}

export interface AuthStatusResponse {
  authenticated: boolean;
  perfil?: Perfil;
}

export interface AuthActionResponse {
  success: boolean;
  perfil: Perfil;
}

export interface CheckNicknameResponse {
  disponible: boolean;
  mensaje: string;
}

export interface RecuperacionSolicitarResponse {
  success: boolean;
  mensaje: string;
  email_enmascarado: string;
  identifier: string;
  es_modo_local: boolean;
  codigo_dev?: string;
}

export type MarcaPlataforma = 'PlayStation' | 'PC' | 'Xbox' | 'Nintendo' | 'Sega';

export interface Plataforma {
  id: number;
  nombre: string;
  abreviatura: string;
  marca: MarcaPlataforma | string;
}

export interface Desglose {
  id: number;
  juego_plataforma: number;
  grupo: number | null;
  concepto: string;
  horas: number;
  notas: string;
}

export interface GrupoDesglose {
  id: number;
  juego_plataforma: number;
  nombre: string;
  orden: number;
  colapsado: boolean;
  total_horas: number;
  desgloses: Desglose[];
}

export interface JuegoPlataforma {
  id: number;
  juego: number;
  plataforma: number | null;
  plataforma_detalle?: Plataforma | null;
  plataformas_ids?: number[];
  plataformas_detalle?: Plataforma[];
  plataformas_platinadas?: number[];
  subtotal_horas: number;
  desgloses: Desglose[];
  grupos: GrupoDesglose[];
}

export interface Juego {
  id: number;
  titulo: string;
  portada_url: string | null;
  igdb_id?: number | null;
  steam_app_id?: number | null;
  rawg_id?: number | null;
  anclado: boolean;
  anclado_en: string | null;
  total_horas: number;
  plataformas_asociadas: JuegoPlataforma[];
}

export interface Estadisticas {
  total_horas: number;
  total_juegos: number;
  total_plataformas: number;
  horas_por_marca: Record<string, number>;
  completados_por_marca?: Record<string, number>;
}

export interface IGDBItem {
  nombre: string;
  portada_url: string | null;
  anio?: string | number | null;
  plataformas?: string[];
  source?: string;
  igdb_id?: number | null;
  steam_app_id?: number | string | null;
  rawg_id?: number | null;
}

export interface MediaItem {
  id: number;
  url: string;
  tipo?: string;
  orden?: number;
}

export interface ProgresoLogro {
  obtenido?: boolean;
  origen?: string;
}

export interface LogroItem {
  id: number;
  nombre: string;
  descripcion?: string;
  icono_url?: string | null;
  porcentaje_global?: number | null;
  origen?: string;
  progreso_por_plataforma?: Record<string, ProgresoLogro>;
}

export interface JuegoDetalle extends Juego {
  descripcion?: string;
  fecha_lanzamiento?: string | null;
  desarrolladora?: string | null;
  generos?: string | null;
  media_items: MediaItem[];
  logros: LogroItem[];
  sincronizando?: boolean;
  sync_logros_activa?: boolean;
  logros_actualizados_en?: string | null;
  steam_vinculado?: boolean;
  steam_api_configurada?: boolean;
  psn_vinculado?: boolean;
  xbox_vinculado?: boolean;
  xbox_api_configurada?: boolean;
}

@Injectable({ providedIn: 'root' })
export class ApiService {
  private readonly http = inject(HttpClient);
  private readonly base = '/api';

  private get<T>(path: string): Promise<T> {
    return firstValueFrom(
      this.http.get<T>(`${this.base}${path}`, { withCredentials: true }),
    );
  }

  private post<T>(path: string, body: unknown = {}): Promise<T> {
    return firstValueFrom(
      this.http.post<T>(`${this.base}${path}`, body, { withCredentials: true }),
    );
  }

  private patch<T>(path: string, body: unknown = {}): Promise<T> {
    return firstValueFrom(
      this.http.patch<T>(`${this.base}${path}`, body, { withCredentials: true }),
    );
  }

  private delete<T>(path: string): Promise<T> {
    return firstValueFrom(
      this.http.delete<T>(`${this.base}${path}`, { withCredentials: true }),
    );
  }

  // ==========================================================
  // AUTENTICACIÓN
  // ==========================================================
  authStatus(): Promise<AuthStatusResponse> {
    return this.get<AuthStatusResponse>('/auth/status/');
  }

  login(identifier: string, password: string, recordar: boolean): Promise<AuthActionResponse> {
    return this.post<AuthActionResponse>('/login/', { identifier, password, recordar });
  }

  registro(
    nickname: string,
    email: string,
    password: string,
    recordar: boolean,
  ): Promise<AuthActionResponse> {
    return this.post<AuthActionResponse>('/registro/', {
      nickname,
      email,
      password,
      confirm_password: password,
      recordar,
    });
  }

  logout(): Promise<{ success: boolean }> {
    return this.post<{ success: boolean }>('/logout/');
  }

  checkNickname(nickname: string): Promise<CheckNicknameResponse> {
    return this.get<CheckNicknameResponse>(
      `/check-nickname/?nickname=${encodeURIComponent(nickname)}`,
    );
  }

  solicitarRecuperacion(identifier: string): Promise<RecuperacionSolicitarResponse> {
    return this.post<RecuperacionSolicitarResponse>('/password-reset/solicitar/', { identifier });
  }

  confirmarRecuperacion(
    identifier: string,
    codigo: string,
    newPassword: string,
    confirmPassword: string,
  ): Promise<AuthActionResponse> {
    return this.post<AuthActionResponse>('/password-reset/confirmar/', {
      identifier,
      codigo,
      new_password: newPassword,
      confirm_password: confirmPassword,
    });
  }

  // ==========================================================
  // BIBLIOTECA, PLATAFORMAS, TRAMOS Y DESGLOSES
  // ==========================================================
  getJuegos(): Promise<Juego[]> {
    return this.get<Juego[]>('/juegos/');
  }

  getPlataformas(): Promise<Plataforma[]> {
    return this.get<Plataforma[]>('/plataformas/');
  }

  getEstadisticas(): Promise<Estadisticas> {
    return this.get<Estadisticas>('/estadisticas/');
  }

  crearJuego(
    titulo: string,
    portadaUrl = '',
    extraIds: { igdb_id?: number | string; steam_app_id?: number | string; rawg_id?: number | string } = {},
  ): Promise<Juego> {
    const payload: Record<string, unknown> = { titulo, portada_url: portadaUrl };
    if (extraIds.igdb_id) payload['igdb_id'] = Number(extraIds.igdb_id);
    if (extraIds.steam_app_id) payload['steam_app_id'] = Number(extraIds.steam_app_id);
    if (extraIds.rawg_id) payload['rawg_id'] = Number(extraIds.rawg_id);
    return this.post<Juego>('/juegos/', payload);
  }

  editarJuego(juegoId: number, titulo: string): Promise<Juego> {
    return this.patch<Juego>(`/juegos/${juegoId}/`, { titulo });
  }

  eliminarJuego(juegoId: number): Promise<void> {
    return this.delete<void>(`/juegos/${juegoId}/`);
  }

  toggleAnclarJuego(juegoId: number): Promise<Juego> {
    return this.post<Juego>(`/juegos/${juegoId}/anclar/`);
  }

  actualizarPortadaJuego(juegoId: number, portadaUrl: string | null): Promise<Juego> {
    return this.patch<Juego>(`/juegos/${juegoId}/`, { portada_url: portadaUrl || null });
  }

  subirPortadaPersonalizada(juegoId: number, archivo: File): Promise<Juego> {
    const formData = new FormData();
    formData.append('archivo', archivo);
    return this.post<Juego>(`/juegos/${juegoId}/portada/`, formData);
  }

  asociarJuegoPlataforma(juegoId: number, plataformasIds: number[]): Promise<JuegoPlataforma> {
    const ids = plataformasIds.map(Number);
    return this.post<JuegoPlataforma>('/juegos-plataformas/', {
      juego: juegoId,
      plataformas_ids: ids,
      plataforma: ids[0] ?? null,
    });
  }

  cambiarPlataformaDeJuego(juegoPlataformaId: number, plataformasIds: number[]): Promise<JuegoPlataforma> {
    const ids = plataformasIds.map(Number);
    return this.patch<JuegoPlataforma>(`/juegos-plataformas/${juegoPlataformaId}/`, {
      plataformas_ids: ids,
      plataforma: ids[0] ?? null,
    });
  }

  eliminarJuegoPlataforma(juegoPlataformaId: number): Promise<void> {
    return this.delete<void>(`/juegos-plataformas/${juegoPlataformaId}/`);
  }

  actualizarPlatinosTramo(juegoPlataformaId: number, plataformasPlatinadasIds: number[]): Promise<JuegoPlataforma> {
    return this.patch<JuegoPlataforma>(`/juegos-plataformas/${juegoPlataformaId}/`, {
      plataformas_platinadas: plataformasPlatinadasIds.map(Number),
    });
  }

  registrarDesglose(
    juegoPlataformaId: number,
    concepto: string,
    horas: number,
    notas = '',
  ): Promise<Desglose> {
    return this.post<Desglose>('/desgloses/', {
      juego_plataforma: juegoPlataformaId,
      concepto,
      horas,
      notas,
    });
  }

  editarDesglose(
    desgloseId: number,
    concepto: string,
    horas: number,
    notas = '',
  ): Promise<Desglose> {
    return this.patch<Desglose>(`/desgloses/${desgloseId}/`, { concepto, horas, notas });
  }

  eliminarDesglose(desgloseId: number): Promise<void> {
    return this.delete<void>(`/desgloses/${desgloseId}/`);
  }

  crearPlataforma(nombre: string, abreviatura: string, marca: string): Promise<Plataforma> {
    return this.post<Plataforma>('/plataformas/', { nombre, abreviatura, marca });
  }

  crearGrupoDesglose(juegoPlataformaId: number, nombre: string): Promise<GrupoDesglose> {
    return this.post<GrupoDesglose>('/grupos-desglose/', {
      juego_plataforma: juegoPlataformaId,
      nombre,
    });
  }

  actualizarGrupoDesglose(
    grupoId: number,
    payload: Partial<Pick<GrupoDesglose, 'nombre' | 'colapsado' | 'orden'>>,
  ): Promise<GrupoDesglose> {
    return this.patch<GrupoDesglose>(`/grupos-desglose/${grupoId}/`, payload);
  }

  eliminarGrupoDesglose(grupoId: number): Promise<void> {
    return this.delete<void>(`/grupos-desglose/${grupoId}/`);
  }

  moverDesgloseAGrupo(desgloseId: number, grupoId: number | null): Promise<Desglose> {
    return this.patch<Desglose>(`/desgloses/${desgloseId}/`, { grupo: grupoId });
  }

  buscarJuegosIGDB(query: string): Promise<IGDBItem[]> {
    return this.get<IGDBItem[]>(`/igdb/buscar/?q=${encodeURIComponent(query)}`);
  }

  // ==========================================================
  // DETALLE DE JUEGO, MULTIMEDIA Y LOGROS
  // ==========================================================
  getJuegoDetalle(juegoId: number, refresh = false): Promise<JuegoDetalle> {
    return this.get<JuegoDetalle>(
      `/juegos/${juegoId}/detalle/${refresh ? '?refresh=1' : ''}`,
    );
  }

  predefinirMediaJuego(juegoId: number, mediaId: number): Promise<{ media_items: MediaItem[] }> {
    return this.post<{ media_items: MediaItem[] }>(`/juegos/${juegoId}/media/gestionar/`, {
      accion: 'predefinir',
      media_id: mediaId,
    });
  }

  subirMediaJuego(
    juegoId: number,
    archivos: FileList | File[],
  ): Promise<{ media_items: MediaItem[]; añadidas?: number }> {
    const formData = new FormData();
    formData.append('accion', 'subir');
    Array.from(archivos).forEach((f) => formData.append('archivos', f));
    return this.post<{ media_items: MediaItem[]; añadidas?: number }>(
      `/juegos/${juegoId}/media/gestionar/`,
      formData,
    );
  }

  eliminarMediaJuego(juegoId: number, mediaId: number): Promise<{ media_items: MediaItem[] }> {
    return this.post<{ media_items: MediaItem[] }>(`/juegos/${juegoId}/media/gestionar/`, {
      accion: 'eliminar',
      media_id: mediaId,
    });
  }

  gestionarLogroManual(juegoId: number, payload: Record<string, unknown> | FormData): Promise<LogroItem> {
    return this.post<LogroItem>(`/juegos/${juegoId}/logros/manual/`, payload);
  }

  sincronizarLogrosJuego(juegoId: number): Promise<{ success?: boolean }> {
    return this.post<{ success?: boolean }>(`/juegos/${juegoId}/sincronizar-logros/`);
  }

  // ==========================================================
  // PERFIL, LUCES, MEDIA, AMIGOS Y CUENTAS VINCULADAS
  // ==========================================================
  getPerfil(): Promise<Perfil> {
    return this.get<Perfil>('/perfil/');
  }

  actualizarPerfil(datos: Partial<Perfil>): Promise<Perfil> {
    return this.patch<Perfil>('/perfil/', datos);
  }

  rerollAvatar(): Promise<Perfil> {
    return this.post<Perfil>('/perfil/reroll/');
  }

  restaurarAvatar(fotoUrl: string): Promise<Perfil> {
    return this.post<Perfil>('/perfil/restaurar/', { foto_url: fotoUrl });
  }

  subirMediaPerfil(tipo: 'avatar' | 'banner' | 'fondo', archivo: File): Promise<Perfil> {
    const fd = new FormData();
    fd.append('tipo', tipo);
    fd.append('archivo', archivo);
    return this.post<Perfil>('/perfil/media/', fd);
  }

  quitarMediaPerfil(tipo: 'avatar' | 'banner' | 'fondo'): Promise<Perfil> {
    return firstValueFrom(
      this.http.request<Perfil>('DELETE', `${this.base}/perfil/media/`, {
        body: { tipo },
        withCredentials: true,
      }),
    );
  }

  getAmigos(): Promise<AmigosResponse> {
    return this.get<AmigosResponse>('/amigos/');
  }

  solicitarAmistad(nickname: string): Promise<{ mensaje?: string }> {
    return this.post<{ mensaje?: string }>('/amigos/solicitar/', { nickname });
  }

  responderAmistad(solicitudId: number, accion: 'aceptar' | 'rechazar'): Promise<{ mensaje?: string }> {
    return this.post<{ mensaje?: string }>('/amigos/responder/', {
      solicitud_id: solicitudId,
      accion,
    });
  }

  getPerfilAmigo(perfilId: number): Promise<Perfil> {
    return this.get<Perfil>(`/amigos/${perfilId}/perfil/`);
  }

  getCuentasVinculadas(): Promise<CuentasVinculadasResponse> {
    return this.get<CuentasVinculadasResponse>('/perfil/cuentas/');
  }

  vincularCuenta(plataforma: string, identificador: string): Promise<CuentasVinculadasResponse> {
    return this.post<CuentasVinculadasResponse>('/perfil/cuentas/', {
      plataforma,
      identificador,
    });
  }

  desvincularCuenta(plataforma: string): Promise<CuentasVinculadasResponse> {
    return firstValueFrom(
      this.http.request<CuentasVinculadasResponse>('DELETE', `${this.base}/perfil/cuentas/`, {
        body: { plataforma },
        withCredentials: true,
      }),
    );
  }

  iniciarOAuthXbox(): Promise<{ auth_url?: string }> {
    return this.get<{ auth_url?: string }>('/xbox/auth/');
  }
}
