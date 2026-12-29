import {
  ChangeDetectionStrategy,
  Component,
  ElementRef,
  HostListener,
  OnDestroy,
  OnInit,
  ViewChild,
  computed,
  inject,
  signal,
} from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, Router } from '@angular/router';
import { Subscription } from 'rxjs';
import {
  ApiService,
  JuegoDetalle,
  LogroItem,
  Plataforma,
} from '../../services/api.service';
import { ToastService } from '../../services/toast.service';
import { AppHeaderComponent } from '../../components/app-header.component';
import { AppFooterComponent } from '../../components/app-footer.component';
import { CustomSelectComponent, SelectOption } from '../../components/custom-select.component';

type LogrosFiltro = 'todos' | 'obtenidos' | 'pendientes';
type LogrosOrden =
  | 'default'
  | 'obtenidos_primero'
  | 'pendientes_primero'
  | 'rareza_mas_raros'
  | 'rareza_mas_comunes';

@Component({
  selector: 'app-juego-detalle',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [FormsModule, AppHeaderComponent, AppFooterComponent, CustomSelectComponent],
  templateUrl: './juego-detalle.component.html',
})
export class JuegoDetalleComponent implements OnInit, OnDestroy {
  private readonly api = inject(ApiService);
  private readonly toast = inject(ToastService);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);

  @ViewChild('carouselFileInput') carouselFileInput?: ElementRef<HTMLInputElement>;
  @ViewChild('logroIconoInput') logroIconoInput?: ElementRef<HTMLInputElement>;

  readonly detalle = signal<JuegoDetalle | null>(null);
  readonly cargando = signal(true);
  readonly carouselIdx = signal(0);
  readonly selectedPlatId = signal<number | null>(null);
  readonly filtroEstado = signal<LogrosFiltro>('todos');
  readonly ordenLogros = signal<LogrosOrden>('default');
  readonly syncEnCurso = signal(false);
  readonly marcarTodosEnCurso = signal(false);

  // Formulario nuevo logro manual
  readonly mostrarFormManual = signal(false);
  nuevoLogroNombre = '';
  nuevoLogroDesc = '';
  nuevoLogroIconoFile: File | null = null;
  readonly nuevoLogroIconoLabel = signal('Trofeo genérico');

  // Menú contextual carrusel
  readonly carouselMenuVisible = signal(false);
  readonly carouselMenuX = signal(0);
  readonly carouselMenuY = signal(0);

  // Menú contextual logro manual
  readonly logroMenuVisible = signal(false);
  readonly logroMenuX = signal(0);
  readonly logroMenuY = signal(0);
  readonly logroMenuTargetId = signal<number | null>(null);

  readonly ordenOptions: SelectOption<LogrosOrden>[] = [
    { value: 'default', label: 'Orden original' },
    { value: 'obtenidos_primero', label: 'Obtenidos primero' },
    { value: 'pendientes_primero', label: 'Pendientes primero' },
    { value: 'rareza_mas_raros', label: 'Más raros primero (%)' },
    { value: 'rareza_mas_comunes', label: 'Más comunes primero (%)' },
  ];

  private routeSub?: Subscription;
  private pollTimer: ReturnType<typeof setTimeout> | null = null;
  private currentJuegoId = 0;

  readonly mediaItems = computed(() => this.detalle()?.media_items || []);

  readonly currentMedia = computed(() => {
    const items = this.mediaItems();
    if (items.length === 0) return null;
    const idx = Math.max(0, Math.min(this.carouselIdx(), items.length - 1));
    return items[idx];
  });

  readonly heroBackdropUrl = computed(() => {
    const cur = this.currentMedia();
    if (cur?.url) return cur.url;
    return this.detalle()?.portada_url || '';
  });

  readonly plataformasJuego = computed<Plataforma[]>(() => {
    const j = this.detalle();
    if (!j) return [];
    const map = new Map<number, Plataforma>();
    for (const jp of j.plataformas_asociadas || []) {
      const list =
        jp.plataformas_detalle && jp.plataformas_detalle.length > 0
          ? jp.plataformas_detalle
          : jp.plataforma_detalle
            ? [jp.plataforma_detalle]
            : [];
      for (const p of list) {
        if (p && !map.has(Number(p.id))) {
          map.set(Number(p.id), p);
        }
      }
    }
    return Array.from(map.values());
  });

  readonly metaChips = computed(() => {
    const j = this.detalle();
    if (!j) return [];
    const chips: string[] = [];
    if (j.fecha_lanzamiento) chips.push(`Lanzamiento: ${j.fecha_lanzamiento}`);
    if (j.desarrolladora) chips.push(j.desarrolladora);
    if (j.generos) chips.push(j.generos);
    return chips;
  });

  readonly platActual = computed(() => {
    const id = this.selectedPlatId();
    return this.plataformasJuego().find((p) => Number(p.id) === Number(id)) || null;
  });

  readonly syncStatusInfo = computed(() => {
    const j = this.detalle();
    const plat = this.platActual();
    if (!j) return { syncDesactivada: false, statusText: '', showAviso: false, avisoText: '' };

    const esSteam = Boolean(
      plat &&
        ((plat.abreviatura || '').toUpperCase() === 'STM' ||
          (plat.nombre || '').toLowerCase().includes('steam')),
    );
    const esPsn = Boolean(plat && plat.marca === 'PlayStation');
    const esXbox = Boolean(plat && plat.marca === 'Xbox');
    const syncDesactivada = j.sync_logros_activa === false;

    const steamAuto = Boolean(
      !syncDesactivada && esSteam && j.steam_vinculado && j.steam_api_configurada && j.steam_app_id,
    );
    const psnAuto = Boolean(!syncDesactivada && esPsn && j.psn_vinculado);
    const xboxAuto = Boolean(
      !syncDesactivada && esXbox && j.xbox_vinculado && j.xbox_api_configurada,
    );

    let statusText = 'Seguimiento manual';
    if (syncDesactivada) {
      statusText = 'Modo 100% manual (sincronización desactivada en tu perfil)';
    } else if ((steamAuto || psnAuto || xboxAuto) && j.logros_actualizados_en) {
      const fecha = new Date(j.logros_actualizados_en).toLocaleString('es-ES');
      const fuente = psnAuto ? 'PSN' : xboxAuto ? 'Xbox' : 'Steam';
      statusText = `Última sincronización (${fuente}): ${fecha}`;
    } else if (steamAuto) {
      statusText = 'Sincronización automática con Steam activa';
    } else if (psnAuto) {
      statusText = 'Sincronización automática con PlayStation activa';
    } else if (xboxAuto) {
      statusText = 'Sincronización automática con Xbox Live activa';
    }

    const showAviso = !(steamAuto || psnAuto || xboxAuto);
    let avisoText = '';
    if (showAviso) {
      const nombrePlat = plat ? plat.nombre : 'esta plataforma';
      if (syncDesactivada) {
        avisoText =
          'Has desactivado la sincronización automática de logros en tu perfil. El marcado de logros es completamente manual.';
      } else if (esSteam && !j.steam_vinculado) {
        avisoText =
          'Vincula tu cuenta de Steam en tu Perfil para sincronizar tus logros de Steam automáticamente (o márcalos aquí manualmente).';
      } else if (esPsn && !j.psn_vinculado) {
        avisoText =
          'Vincula tu cuenta de PlayStation en tu Perfil para sincronizar tus trofeos automáticamente (o márcalos aquí manualmente).';
      } else if (esXbox && !j.xbox_vinculado) {
        avisoText =
          'Vincula tu cuenta de Xbox en tu Perfil para sincronizar tus logros automáticamente (o márcalos aquí manualmente).';
      } else {
        avisoText = `Los datos de progreso de ${nombrePlat} no son públicos. Los trofeos/logros deben marcarse manualmente como obtenidos.`;
      }
    }

    return { syncDesactivada, statusText, showAviso, avisoText };
  });

  readonly logrosStats = computed(() => {
    const j = this.detalle();
    const logros = j?.logros || [];
    const keyPlat = String(this.selectedPlatId() || 0);
    const total = logros.length;
    const obtenidos = logros.filter((l) =>
      Boolean(l.progreso_por_plataforma?.[keyPlat]?.obtenido),
    ).length;
    const pct = total > 0 ? Math.round((obtenidos / total) * 100) : 0;
    return {
      total,
      obtenidos,
      pct,
      todosMarcados: total > 0 && obtenidos === total,
    };
  });

  readonly logroDestacado = computed(() => {
    const logros = this.detalle()?.logros || [];
    const keyPlat = String(this.selectedPlatId() || 0);
    const conRareza = logros.filter(
      (l) => l.porcentaje_global !== null && l.porcentaje_global !== undefined,
    );
    const obtenidos = conRareza
      .filter((l) => Boolean(l.progreso_por_plataforma?.[keyPlat]?.obtenido))
      .sort((a, b) => Number(a.porcentaje_global) - Number(b.porcentaje_global));
    const pendientes = conRareza
      .filter((l) => !l.progreso_por_plataforma?.[keyPlat]?.obtenido)
      .sort((a, b) => Number(a.porcentaje_global) - Number(b.porcentaje_global));

    const item = obtenidos[0] || pendientes[0] || null;
    if (!item) return null;
    return {
      item,
      esTuyo: obtenidos.length > 0,
      pct: Number(item.porcentaje_global).toFixed(1),
    };
  });

  readonly logrosVisibles = computed(() => {
    const logros = this.detalle()?.logros || [];
    const keyPlat = String(this.selectedPlatId() || 0);
    const filtro = this.filtroEstado();
    const orden = this.ordenLogros();

    const esObtenido = (l: LogroItem) =>
      Boolean(l.progreso_por_plataforma?.[keyPlat]?.obtenido);

    let lista = logros.filter((l) => {
      if (filtro === 'obtenidos') return esObtenido(l);
      if (filtro === 'pendientes') return !esObtenido(l);
      return true;
    });

    if (orden !== 'default') {
      lista = [...lista].sort((a, b) => {
        if (orden === 'obtenidos_primero') return Number(esObtenido(b)) - Number(esObtenido(a));
        if (orden === 'pendientes_primero') return Number(esObtenido(a)) - Number(esObtenido(b));
        const ra = a.porcentaje_global ?? null;
        const rb = b.porcentaje_global ?? null;
        if (ra === null && rb === null) return 0;
        if (ra === null) return 1;
        if (rb === null) return -1;
        return orden === 'rareza_mas_raros' ? Number(ra) - Number(rb) : Number(rb) - Number(ra);
      });
    }

    return lista;
  });

  ngOnInit(): void {
    this.routeSub = this.route.paramMap.subscribe((params) => {
      const id = Number(params.get('id'));
      if (!id) {
        void this.router.navigateByUrl('/juegos');
        return;
      }
      this.currentJuegoId = id;
      this.carouselIdx.set(0);
      this.selectedPlatId.set(null);
      this.filtroEstado.set('todos');
      this.ordenLogros.set('default');
      this.mostrarFormManual.set(false);
      this.cargando.set(true);
      void this.cargarDetalle(id, false, 0);
    });
  }

  ngOnDestroy(): void {
    this.routeSub?.unsubscribe();
    if (this.pollTimer) clearTimeout(this.pollTimer);
  }

  async cargarDetalle(juegoId: number, refresh = false, pollCount = 0): Promise<void> {
    if (this.pollTimer) {
      clearTimeout(this.pollTimer);
      this.pollTimer = null;
    }
    const esPoll = pollCount > 0;
    try {
      const det = await this.api.getJuegoDetalle(juegoId, refresh);
      if (this.currentJuegoId !== juegoId) return;

      this.detalle.set(det);

      const plats = this.plataformasJuego();
      const actualId = this.selectedPlatId();
      if (plats.length > 0 && !plats.some((p) => Number(p.id) === Number(actualId))) {
        this.selectedPlatId.set(Number(plats[0].id));
      } else if (plats.length === 0) {
        this.selectedPlatId.set(null);
      }

      if (refresh) {
        this.toast.mostrar('Actualizando multimedia e información...');
      }

      if (det.sincronizando && pollCount < 12) {
        this.pollTimer = setTimeout(() => {
          if (this.currentJuegoId === juegoId) {
            void this.cargarDetalle(juegoId, false, pollCount + 1);
          }
        }, 1500);
      }
    } catch (err: unknown) {
      if (!esPoll) {
        this.toast.mostrar(this.extraerError(err, 'Error al cargar el juego'), true);
      }
    } finally {
      if (!esPoll) this.cargando.set(false);
    }
  }

  volverABiblioteca(): void {
    void this.router.navigateByUrl('/juegos');
  }

  refrescarMultimedia(): void {
    if (!this.currentJuegoId) return;
    void this.cargarDetalle(this.currentJuegoId, true, 0);
  }

  // ==========================================================
  // CARRUSEL 16:9
  // ==========================================================
  moverCarrusel(delta: number): void {
    const len = this.mediaItems().length;
    if (len <= 1) return;
    this.carouselIdx.update((idx) => (idx + delta + len) % len);
  }

  abrirMenuCarrusel(event: MouseEvent): void {
    event.preventDefault();
    event.stopPropagation();
    this.logroMenuVisible.set(false);
    const mw = 230;
    const mh = 130;
    this.carouselMenuX.set(Math.max(8, Math.min(event.clientX, window.innerWidth - mw - 10)));
    this.carouselMenuY.set(Math.max(8, Math.min(event.clientY, window.innerHeight - mh - 10)));
    this.carouselMenuVisible.set(true);
  }

  async predefinirMediaActual(): Promise<void> {
    this.carouselMenuVisible.set(false);
    const cur = this.currentMedia();
    if (!cur || !this.currentJuegoId) return;
    try {
      const res = await this.api.predefinirMediaJuego(this.currentJuegoId, cur.id);
      this.detalle.update((j) => (j ? { ...j, media_items: res.media_items || [] } : j));
      this.carouselIdx.set(0);
      this.toast.mostrar('Imagen establecida como predefinida');
    } catch (err: unknown) {
      this.toast.mostrar(this.extraerError(err, 'Error al predefinir imagen'), true);
    }
  }

  async eliminarMediaActual(): Promise<void> {
    this.carouselMenuVisible.set(false);
    const cur = this.currentMedia();
    if (!cur || !this.currentJuegoId) return;
    try {
      const res = await this.api.eliminarMediaJuego(this.currentJuegoId, cur.id);
      const items = res.media_items || [];
      this.detalle.update((j) => (j ? { ...j, media_items: items } : j));
      if (this.carouselIdx() >= items.length) {
        this.carouselIdx.set(Math.max(0, items.length - 1));
      }
      this.toast.mostrar('Imagen eliminada del carrusel');
    } catch (err: unknown) {
      this.toast.mostrar(this.extraerError(err, 'Error al eliminar imagen'), true);
    }
  }

  abrirSelectorMediaCarrusel(): void {
    this.carouselMenuVisible.set(false);
    const input = this.carouselFileInput?.nativeElement;
    if (input) {
      input.value = '';
      input.click();
    }
  }

  async onCarouselFilesSelected(event: Event): Promise<void> {
    const input = event.target as HTMLInputElement;
    if (!input.files || input.files.length === 0 || !this.currentJuegoId) return;
    const prevLen = this.mediaItems().length;
    try {
      const res = await this.api.subirMediaJuego(this.currentJuegoId, input.files);
      const items = res.media_items || [];
      this.detalle.update((j) => (j ? { ...j, media_items: items } : j));
      if (items.length > prevLen) {
        this.carouselIdx.set(prevLen);
      }
      this.toast.mostrar(`Imágenes añadidas al carrusel (${res.añadidas || input.files.length})`);
    } catch (err: unknown) {
      this.toast.mostrar(this.extraerError(err, 'Error al subir imágenes'), true);
    }
  }

  // ==========================================================
  // LOGROS Y TROFEOS
  // ==========================================================
  isLogroObtenido(logro: LogroItem): boolean {
    const keyPlat = String(this.selectedPlatId() || 0);
    return Boolean(logro.progreso_por_plataforma?.[keyPlat]?.obtenido);
  }

  getTierRareza(pct: number | null | undefined): { cls: string; label: string } {
    if (pct === null || pct === undefined) return { cls: 'tier-common', label: 'Manual' };
    const val = Number(pct);
    if (val < 5) return { cls: 'tier-ultra', label: 'Ultra raro' };
    if (val < 20) return { cls: 'tier-rare', label: 'Raro' };
    if (val < 50) return { cls: 'tier-uncommon', label: 'Poco común' };
    return { cls: 'tier-common', label: 'Común' };
  }

  getBarWidth(pct: number | null | undefined): number {
    if (pct === null || pct === undefined) return 0;
    return Math.max(4, Math.min(100, Number(pct)));
  }

  async sincronizarLogros(): Promise<void> {
    if (!this.currentJuegoId) return;
    this.syncEnCurso.set(true);
    try {
      await this.api.sincronizarLogrosJuego(this.currentJuegoId);
      this.toast.mostrar('Logros sincronizados');
      await this.cargarDetalle(this.currentJuegoId, false, 0);
    } catch (err: unknown) {
      this.toast.mostrar(this.extraerError(err, 'Error al sincronizar logros'), true);
    } finally {
      this.syncEnCurso.set(false);
    }
  }

  async marcarTodosLogros(): Promise<void> {
    const j = this.detalle();
    if (!j || !j.logros || j.logros.length === 0) return;
    const keyPlat = String(this.selectedPlatId() || 0);
    const nuevoEstado = !this.logrosStats().todosMarcados;

    this.marcarTodosEnCurso.set(true);
    try {
      await this.api.gestionarLogroManual(j.id, {
        accion: 'marcar_todos',
        plataforma_id: this.selectedPlatId(),
        obtenido: nuevoEstado,
      });

      const logrosActualizados = j.logros.map((l) => ({
        ...l,
        progreso_por_plataforma: {
          ...(l.progreso_por_plataforma || {}),
          [keyPlat]: {
            ...(l.progreso_por_plataforma?.[keyPlat] || {}),
            obtenido: nuevoEstado,
            origen: 'manual',
          },
        },
      }));
      this.detalle.set({ ...j, logros: logrosActualizados });
      this.toast.mostrar(
        nuevoEstado ? 'Todos los logros marcados como obtenidos' : 'Todos los logros desmarcados',
      );
    } catch (err: unknown) {
      this.toast.mostrar(this.extraerError(err, 'Error al actualizar logros'), true);
    } finally {
      this.marcarTodosEnCurso.set(false);
    }
  }

  async toggleLogro(logro: LogroItem): Promise<void> {
    const j = this.detalle();
    if (!j) return;
    const keyPlat = String(this.selectedPlatId() || 0);
    const nuevoEstado = !this.isLogroObtenido(logro);

    // Actualización optimista
    const aplicarEstado = (estado: boolean) => {
      this.detalle.update((curr) => {
        if (!curr) return curr;
        return {
          ...curr,
          logros: curr.logros.map((l) =>
            l.id === logro.id
              ? {
                  ...l,
                  progreso_por_plataforma: {
                    ...(l.progreso_por_plataforma || {}),
                    [keyPlat]: {
                      ...(l.progreso_por_plataforma?.[keyPlat] || {}),
                      obtenido: estado,
                      origen: 'manual',
                    },
                  },
                }
              : l,
          ),
        };
      });
    };

    aplicarEstado(nuevoEstado);

    try {
      await this.api.gestionarLogroManual(j.id, {
        accion: 'toggle',
        logro_id: logro.id,
        plataforma_id: this.selectedPlatId(),
      });
    } catch (err: unknown) {
      aplicarEstado(!nuevoEstado);
      this.toast.mostrar(this.extraerError(err, 'Error al actualizar logro'), true);
    }
  }

  abrirPickerIconoLogro(): void {
    const input = this.logroIconoInput?.nativeElement;
    if (input) {
      input.value = '';
      input.click();
    }
  }

  onLogroIconoSelected(event: Event): void {
    const input = event.target as HTMLInputElement;
    const file = input.files?.[0] || null;
    this.nuevoLogroIconoFile = file;
    this.nuevoLogroIconoLabel.set(file ? file.name : 'Trofeo genérico');
  }

  cancelarNuevoLogro(): void {
    this.mostrarFormManual.set(false);
    this.nuevoLogroNombre = '';
    this.nuevoLogroDesc = '';
    this.nuevoLogroIconoFile = null;
    this.nuevoLogroIconoLabel.set('Trofeo genérico');
  }

  async submitNuevoLogro(): Promise<void> {
    const j = this.detalle();
    const nombre = this.nuevoLogroNombre.trim();
    if (!j || !nombre) return;
    const desc = this.nuevoLogroDesc.trim();

    try {
      let payload: Record<string, unknown> | FormData;
      if (this.nuevoLogroIconoFile) {
        const fd = new FormData();
        fd.append('accion', 'crear');
        fd.append('nombre', nombre);
        fd.append('descripcion', desc);
        if (this.selectedPlatId()) fd.append('plataforma_id', String(this.selectedPlatId()));
        fd.append('obtenido', 'false');
        fd.append('icono', this.nuevoLogroIconoFile);
        payload = fd;
      } else {
        payload = {
          accion: 'crear',
          nombre,
          descripcion: desc,
          plataforma_id: this.selectedPlatId(),
          obtenido: false,
        };
      }
      const creado = await this.api.gestionarLogroManual(j.id, payload);
      creado.progreso_por_plataforma = {};
      this.detalle.update((curr) =>
        curr ? { ...curr, logros: [...(curr.logros || []), creado] } : curr,
      );
      this.cancelarNuevoLogro();
      this.toast.mostrar('Logro añadido');
    } catch (err: unknown) {
      this.toast.mostrar(this.extraerError(err, 'Error al crear logro'), true);
    }
  }

  abrirMenuLogroManual(event: MouseEvent, logro: LogroItem): void {
    if (logro.origen !== 'manual') return;
    event.preventDefault();
    event.stopPropagation();
    this.carouselMenuVisible.set(false);
    this.logroMenuTargetId.set(logro.id);
    const mw = 190;
    const mh = 90;
    this.logroMenuX.set(Math.max(8, Math.min(event.clientX, window.innerWidth - mw - 10)));
    this.logroMenuY.set(Math.max(8, Math.min(event.clientY, window.innerHeight - mh - 10)));
    this.logroMenuVisible.set(true);
  }

  async eliminarLogroManual(logroId: number): Promise<void> {
    this.logroMenuVisible.set(false);
    const j = this.detalle();
    if (!j) return;
    try {
      await this.api.gestionarLogroManual(j.id, {
        accion: 'eliminar',
        logro_id: logroId,
      });
      this.detalle.update((curr) =>
        curr ? { ...curr, logros: curr.logros.filter((l) => l.id !== logroId) } : curr,
      );
      this.toast.mostrar('Logro eliminado');
    } catch (err: unknown) {
      this.toast.mostrar(this.extraerError(err, 'Error al eliminar logro'), true);
    }
  }

  @HostListener('document:click', ['$event'])
  onDocClick(event: MouseEvent): void {
    const target = event.target as HTMLElement;
    if (!target.closest('#carousel-context-menu')) this.carouselMenuVisible.set(false);
    if (!target.closest('#logro-context-menu')) this.logroMenuVisible.set(false);
  }

  @HostListener('window:scroll')
  onScroll(): void {
    this.carouselMenuVisible.set(false);
    this.logroMenuVisible.set(false);
  }

  @HostListener('document:keydown.escape')
  onEscape(): void {
    this.carouselMenuVisible.set(false);
    this.logroMenuVisible.set(false);
  }

  private extraerError(err: unknown, fallback: string): string {
    if (err && typeof err === 'object') {
      const e = err as { error?: { error?: string; detail?: string }; message?: string };
      if (e.error?.error) return e.error.error;
      if (e.error?.detail) return e.error.detail;
      if (e.message) return e.message;
    }
    return fallback;
  }
}
