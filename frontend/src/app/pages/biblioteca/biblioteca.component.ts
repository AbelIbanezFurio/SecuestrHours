import {
  ChangeDetectionStrategy,
  Component,
  ElementRef,
  HostListener,
  OnInit,
  ViewChild,
  computed,
  inject,
  signal,
} from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Router } from '@angular/router';
import { DomSanitizer, SafeHtml } from '@angular/platform-browser';
import {
  ApiService,
  Desglose,
  Estadisticas,
  GrupoDesglose,
  IGDBItem,
  Juego,
  JuegoPlataforma,
  Plataforma,
} from '../../services/api.service';
import { ToastService } from '../../services/toast.service';
import { AppHeaderComponent } from '../../components/app-header.component';
import { AppFooterComponent } from '../../components/app-footer.component';
import { PlatinumStickerComponent } from '../../components/platinum-sticker.component';
import { CustomSelectComponent, SelectOption } from '../../components/custom-select.component';

type StatId = 'horas' | 'juegos' | 'plataformas' | 'marcas' | 'completados';
type OrdenBiblioteca = 'horas-desc' | 'horas-asc' | 'nombre-asc';

interface ContextMenuItem {
  label: string;
  icon?: SafeHtml;
  danger?: boolean;
  action: () => void;
}

const STORAGE_STATS_ORDER = 'secuestrhours_stats_order';
const STORAGE_STATS_COLS = 'secuestrhours_stats_cols';
const DEFAULT_STATS_ORDER: StatId[] = ['horas', 'juegos', 'plataformas', 'marcas', 'completados'];
const ORDEN_MARCAS = ['PlayStation', 'Xbox', 'Nintendo', 'PC', 'Sega'] as const;

const MARCAS_COLORES: Record<string, string> = {
  PlayStation: 'var(--brand-playstation)',
  PC: 'var(--brand-pc)',
  Xbox: 'var(--brand-xbox)',
  Nintendo: 'var(--brand-nintendo)',
  Sega: 'var(--brand-sega)',
};

const RAW_ICONS = {
  edit: '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7"></path><path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z"></path></svg>',
  trash: '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="3 6 5 6 21 6"></polyline><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"></path></svg>',
  plus: '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><line x1="12" y1="5" x2="12" y2="19"></line><line x1="5" y1="12" x2="19" y2="12"></line></svg>',
  switch: '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="17 1 21 5 17 9"></polyline><path d="M3 11V9a4 4 0 0 1 4-4h14"></path><polyline points="7 23 3 19 7 15"></polyline><path d="M21 13v2a4 4 0 0 1-4 4H3"></path></svg>',
  pin: '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 17v5"></path><path d="M9 10.76a2 2 0 0 1-1.11 1.79l-1.78.9A2 2 0 0 0 5 15.24V16a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1v-.76a2 2 0 0 0-1.11-1.79l-1.78-.9A2 2 0 0 1 15 10.76V7a1 1 0 0 1 1-1 2 2 0 0 0 0-4H8a2 2 0 0 0 0 4 1 1 0 0 1 1 1z"></path></svg>',
};

@Component({
  selector: 'app-biblioteca',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    FormsModule,
    AppHeaderComponent,
    AppFooterComponent,
    PlatinumStickerComponent,
    CustomSelectComponent,
  ],
  templateUrl: './biblioteca.component.html',
})
export class BibliotecaComponent implements OnInit {
  private readonly api = inject(ApiService);
  private readonly toast = inject(ToastService);
  private readonly router = inject(Router);
  private readonly sanitizer = inject(DomSanitizer);

  @ViewChild('customCoverInput') customCoverInput?: ElementRef<HTMLInputElement>;

  readonly icons = {
    edit: this.sanitizer.bypassSecurityTrustHtml(RAW_ICONS.edit),
    trash: this.sanitizer.bypassSecurityTrustHtml(RAW_ICONS.trash),
    plus: this.sanitizer.bypassSecurityTrustHtml(RAW_ICONS.plus),
    switch: this.sanitizer.bypassSecurityTrustHtml(RAW_ICONS.switch),
    pin: this.sanitizer.bypassSecurityTrustHtml(RAW_ICONS.pin),
  };

  readonly statsColsOptions: SelectOption<number>[] = [
    { value: 1, label: '1' },
    { value: 2, label: '2' },
    { value: 3, label: '3' },
    { value: 4, label: '4' },
    { value: 5, label: '5' },
  ];

  readonly ordenOptions: SelectOption<OrdenBiblioteca>[] = [
    { value: 'horas-desc', label: 'Más horas primero' },
    { value: 'horas-asc', label: 'Menos horas primero' },
    { value: 'nombre-asc', label: 'Nombre (A-Z)' },
  ];

  readonly marcaOptions: SelectOption<string>[] = [
    { value: 'PC', label: 'PC' },
    { value: 'PlayStation', label: 'PlayStation' },
    { value: 'Xbox', label: 'Xbox' },
    { value: 'Nintendo', label: 'Nintendo' },
    { value: 'Sega', label: 'Sega' },
  ];

  readonly juegos = signal<Juego[]>([]);
  readonly plataformas = signal<Plataforma[]>([]);
  readonly estadisticas = signal<Estadisticas | null>(null);
  readonly cargando = signal(true);

  // Filtros y ordenación
  readonly filtroTexto = signal('');
  readonly filtroMarca = signal<string>('todas');
  readonly orden = signal<OrdenBiblioteca>('horas-desc');
  readonly cardsShowingHours = signal<Set<number>>(new Set());

  // Personalización de estadísticas
  readonly statsCols = signal<number>(4);
  readonly statsOrder = signal<StatId[]>([...DEFAULT_STATS_ORDER]);
  readonly draggedStatId = signal<StatId | null>(null);
  readonly dropTargetStatId = signal<StatId | null>(null);

  // Drag & Drop de desgloses hacia contenedores
  readonly draggedDesglose = signal<{ id: number; jpId: number } | null>(null);
  readonly dropGrupoId = signal<number | 'ungrouped' | null>(null);

  // Menú contextual
  readonly ctxVisible = signal(false);
  readonly ctxX = signal(0);
  readonly ctxY = signal(0);
  readonly ctxHeader = signal('Opciones');
  readonly ctxItems = signal<ContextMenuItem[]>([]);

  // Modal activo
  readonly modalActivo = signal<
    | null
    | 'nuevo-juego'
    | 'crear-plataforma'
    | 'editar-juego'
    | 'agregar-horas'
    | 'editar-desglose'
    | 'asociar-plataforma'
    | 'cambiar-plataforma'
    | 'grupo-desglose'
    | 'buscar-portada'
    | 'platino'
  >(null);

  // Estado formulario: Nuevo Juego + IGDB
  njTitulo = '';
  njPortadaUrl = '';
  njIgdbId = '';
  njSteamAppId = '';
  njRawgId = '';
  njConcepto = 'General';
  njHoras = 0;
  njPlatIds = new Set<number>();
  readonly njDropdownVisible = signal(false);
  readonly njDropdownMsg = signal('');
  readonly njResultados = signal<IGDBItem[]>([]);
  private njDebounce: ReturnType<typeof setTimeout> | null = null;
  private njLastQuery = '';

  // Estado formulario: Crear Plataforma
  cpNombre = '';
  cpAbreviatura = '';
  cpMarca = 'PC';

  // Estado formulario: Editar Juego
  ejJuegoId = 0;
  ejTitulo = '';

  // Estado formulario: Agregar Horas
  ahJpId = 0;
  ahTituloModal = 'Añadir Desglose de Horas';
  ahConcepto = '';
  ahHoras = 0;
  ahNotas = '';

  // Estado formulario: Editar Desglose
  edDesgloseId = 0;
  edConcepto = '';
  edHoras = 0;
  edNotas = '';

  // Estado formulario: Asociar Plataforma
  apJuegoId = 0;
  apTituloModal = 'Asociar Juego a otra Plataforma';
  apPlatIds = new Set<number>();
  apConcepto = 'General';
  apHoras = 0;

  // Estado formulario: Gestionar Plataformas del Tramo
  cpJpId = 0;
  cpTramoTituloModal = 'Gestionar Plataformas del Tramo';
  cpPlatIds = new Set<number>();

  // Estado formulario: Grupo / Contenedor de Horas
  grupoId: number | null = null;
  grupoJpId = 0;
  grupoNombre = '';

  // Estado formulario: Buscar Portada
  bpJuegoId = 0;
  bpTituloModal = 'Buscar Portada en IGDB';
  bpQuery = '';
  readonly bpResultados = signal<IGDBItem[]>([]);
  readonly bpMensaje = signal('');
  readonly bpBuscando = signal(false);

  // Estado formulario: Platino / 100%
  platinoJuegoId = 0;
  platinoTituloModal = '100% / Platino';
  readonly platinoTramos = signal<
    { jpId: number; platId: number; nombre: string; abreviatura: string; marca: string; checked: boolean }[]
  >([]);

  private pendingCoverJuegoId = 0;

  // Grupos de plataformas ordenados por marca para selectores checkbox
  readonly plataformasPorMarca = computed(() => {
    const lista = this.plataformas();
    return ORDEN_MARCAS.map((marca) => ({
      marca,
      plataformas: lista.filter((p) => p.marca === marca),
    })).filter((g) => g.plataformas.length > 0);
  });

  // Barras de horas por marca
  readonly brandHoursBars = computed(() => {
    const s = this.estadisticas();
    if (!s || !s.horas_por_marca) return [];
    const vals = Object.values(s.horas_por_marca);
    const maxHoras = Math.max(...vals, 1);
    return Object.entries(s.horas_por_marca)
      .filter(([, horas]) => horas > 0)
      .map(([marca, horas]) => ({
        marca,
        horas,
        pct: Math.round((horas / maxHoras) * 100),
        color: MARCAS_COLORES[marca] || 'var(--accent-cyan)',
      }));
  });

  // Barras de completados 100% por marca
  readonly brandPlatinumsBars = computed(() => {
    const s = this.estadisticas();
    const comp = s?.completados_por_marca || {};
    const vals = Object.values(comp);
    const maxComp = Math.max(...vals, 1);
    return Object.entries(comp)
      .filter(([, count]) => count > 0)
      .map(([marca, count]) => ({
        marca,
        count,
        pct: Math.round((count / maxComp) * 100),
        color: MARCAS_COLORES[marca] || 'var(--accent-cyan)',
      }));
  });

  // Juegos filtrados y ordenados
  readonly juegosFiltrados = computed(() => {
    const texto = this.filtroTexto().trim().toLowerCase();
    const marca = this.filtroMarca();
    const ord = this.orden();

    let lista = [...this.juegos()];

    if (texto) {
      lista = lista.filter((j) => j.titulo.toLowerCase().includes(texto));
    }

    if (marca === 'mixtos') {
      lista = lista.filter((j) => this.getDistinctPlatformsCount(j) > 1);
    } else if (marca !== 'todas') {
      lista = lista.filter((j) =>
        (j.plataformas_asociadas || []).some((jp) =>
          this.getPlataformasDeTramo(jp).some((p) => p.marca === marca),
        ),
      );
    }

    lista.sort((a, b) => {
      const aPin = Boolean(a.anclado);
      const bPin = Boolean(b.anclado);
      if (aPin !== bPin) return aPin ? -1 : 1;
      if (aPin && bPin) {
        const tA = a.anclado_en ? new Date(a.anclado_en).getTime() : 0;
        const tB = b.anclado_en ? new Date(b.anclado_en).getTime() : 0;
        if (tA !== tB) return tA - tB;
      }
      if (ord === 'horas-desc') return b.total_horas - a.total_horas;
      if (ord === 'horas-asc') return a.total_horas - b.total_horas;
      return a.titulo.localeCompare(b.titulo);
    });

    return lista;
  });

  readonly sectionTitleLabel = computed(() =>
    this.filtroMarca() === 'mixtos' ? 'Juegos Mixtos' : 'Todos los Juegos',
  );

  ngOnInit(): void {
    this.restaurarPreferenciasStats();
    void this.cargarDatos();
  }

  private restaurarPreferenciasStats(): void {
    const savedCols = parseInt(localStorage.getItem(STORAGE_STATS_COLS) || '4', 10);
    this.statsCols.set(savedCols >= 1 && savedCols <= 5 ? savedCols : 4);

    try {
      const savedOrder = JSON.parse(localStorage.getItem(STORAGE_STATS_ORDER) || 'null');
      if (Array.isArray(savedOrder) && savedOrder.length > 0) {
        const validSet = new Set<StatId>(DEFAULT_STATS_ORDER);
        const ordered: StatId[] = [];
        for (const id of savedOrder) {
          if (validSet.has(id as StatId) && !ordered.includes(id as StatId)) {
            ordered.push(id as StatId);
          }
        }
        for (const id of DEFAULT_STATS_ORDER) {
          if (!ordered.includes(id)) ordered.push(id);
        }
        this.statsOrder.set(ordered);
      }
    } catch {
      this.statsOrder.set([...DEFAULT_STATS_ORDER]);
    }
  }

  async cargarDatos(): Promise<void> {
    try {
      const [juegos, plataformas, stats] = await Promise.all([
        this.api.getJuegos(),
        this.api.getPlataformas(),
        this.api.getEstadisticas(),
      ]);
      this.juegos.set(juegos);
      this.plataformas.set(plataformas);
      this.estadisticas.set(stats);
    } catch {
      this.toast.mostrar('Error al conectar con el servidor', true);
    } finally {
      this.cargando.set(false);
    }
  }

  // ==========================================================
  // HELPERS DE TARJETAS Y PLATAFORMAS
  // ==========================================================
  getPlataformasDeTramo(jp: JuegoPlataforma): Plataforma[] {
    if (jp.plataformas_detalle && jp.plataformas_detalle.length > 0) {
      return jp.plataformas_detalle;
    }
    return jp.plataforma_detalle ? [jp.plataforma_detalle] : [];
  }

  getPlataformaAbrevTramo(jp: JuegoPlataforma): string {
    const plats = this.getPlataformasDeTramo(jp);
    return plats.map((p) => p.abreviatura).join(' / ') || 'PC';
  }

  isPlatPlatinada(jp: JuegoPlataforma, platId: number): boolean {
    return (jp.plataformas_platinadas || []).map(Number).includes(Number(platId));
  }

  getDistinctPlatformsCount(juego: Juego): number {
    const ids = new Set<number>();
    for (const jp of juego.plataformas_asociadas || []) {
      for (const p of this.getPlataformasDeTramo(jp)) {
        ids.add(p.id);
      }
    }
    return ids.size;
  }

  getPlatinosJuegoAbrev(juego: Juego): string[] {
    const result: string[] = [];
    for (const jp of juego.plataformas_asociadas || []) {
      const platinadas = new Set((jp.plataformas_platinadas || []).map(Number));
      for (const p of this.getPlataformasDeTramo(jp)) {
        if (platinadas.has(Number(p.id)) && !result.includes(p.abreviatura)) {
          result.push(p.abreviatura);
        }
      }
    }
    return result;
  }

  getDesglosesSueltos(jp: JuegoPlataforma): Desglose[] {
    return (jp.desgloses || []).filter((d) => !d.grupo);
  }

  formatIGDBMeta(item: IGDBItem): string {
    const parts: string[] = [];
    if (item.anio) parts.push(String(item.anio));
    if (Array.isArray(item.plataformas) && item.plataformas.length > 0) {
      parts.push(item.plataformas.join(', '));
    }
    return parts.join(' · ') || 'Catálogo';
  }

  isShowingHours(juego: Juego): boolean {
    return Boolean(juego.portada_url?.trim()) && this.cardsShowingHours().has(Number(juego.id));
  }

  onCardBodyClick(event: MouseEvent, juego: Juego): void {
    const target = event.target as HTMLElement;
    if (
      target.closest('.btn-dots') ||
      target.closest('button') ||
      target.closest('.desglose-item') ||
      target.closest('.desglose-grupo-header')
    ) {
      return;
    }
    if (!juego.portada_url?.trim()) return;
    const next = new Set(this.cardsShowingHours());
    const id = Number(juego.id);
    if (next.has(id)) next.delete(id);
    else next.add(id);
    this.cardsShowingHours.set(next);
  }

  onCardHeaderClick(event: MouseEvent, juego: Juego): void {
    const target = event.target as HTMLElement;
    if (target.closest('button')) return;
    void this.router.navigate(['/juegos', juego.id]);
  }

  async toggleGrupoColapsado(grupo: GrupoDesglose): Promise<void> {
    const nuevoEstado = !grupo.colapsado;
    grupo.colapsado = nuevoEstado;
    try {
      await this.api.actualizarGrupoDesglose(grupo.id, { colapsado: nuevoEstado });
    } catch {
      grupo.colapsado = !nuevoEstado;
      this.toast.mostrar('No se pudo actualizar el contenedor', true);
    }
  }

  // ==========================================================
  // DRAG & DROP DE ESTADÍSTICAS
  // ==========================================================
  onStatsColsChange(val: string | number): void {
    const num = Math.max(1, Math.min(5, Number(val) || 4));
    this.statsCols.set(num);
    localStorage.setItem(STORAGE_STATS_COLS, String(num));
  }

  onStatDragStart(event: DragEvent, id: StatId): void {
    this.draggedStatId.set(id);
    if (event.dataTransfer) {
      event.dataTransfer.effectAllowed = 'move';
      event.dataTransfer.setData('text/plain', id);
    }
  }

  onStatDragOver(event: DragEvent, targetId: StatId): void {
    const dragged = this.draggedStatId();
    if (!dragged || dragged === targetId) return;
    event.preventDefault();
    if (event.dataTransfer) event.dataTransfer.dropEffect = 'move';
    this.dropTargetStatId.set(targetId);
  }

  onStatDragLeave(targetId: StatId): void {
    if (this.dropTargetStatId() === targetId) {
      this.dropTargetStatId.set(null);
    }
  }

  onStatDrop(event: DragEvent, targetId: StatId): void {
    const dragged = this.draggedStatId();
    if (!dragged || dragged === targetId) return;
    event.preventDefault();

    const orden = [...this.statsOrder()];
    const fromIdx = orden.indexOf(dragged);
    const toIdx = orden.indexOf(targetId);
    if (fromIdx === -1 || toIdx === -1) return;

    orden.splice(fromIdx, 1);
    orden.splice(toIdx, 0, dragged);
    this.statsOrder.set(orden);
    localStorage.setItem(STORAGE_STATS_ORDER, JSON.stringify(orden));

    this.draggedStatId.set(null);
    this.dropTargetStatId.set(null);
  }

  onStatDragEnd(): void {
    this.draggedStatId.set(null);
    this.dropTargetStatId.set(null);
  }

  // ==========================================================
  // DRAG & DROP DE DESGLOSES A CONTENEDORES
  // ==========================================================
  onDesgloseDragStart(event: DragEvent, desglose: Desglose, jpId: number): void {
    event.stopPropagation();
    this.draggedDesglose.set({ id: desglose.id, jpId });
    if (event.dataTransfer) {
      event.dataTransfer.effectAllowed = 'move';
      event.dataTransfer.setData('text/plain', String(desglose.id));
    }
  }

  onDesgloseDragEnd(): void {
    this.draggedDesglose.set(null);
    this.dropGrupoId.set(null);
  }

  onGrupoDragOver(event: DragEvent, grupoId: number, jpId: number): void {
    const dragged = this.draggedDesglose();
    if (!dragged || dragged.jpId !== jpId) return;
    event.preventDefault();
    this.dropGrupoId.set(grupoId);
  }

  async onGrupoDrop(event: DragEvent, grupoId: number, jpId: number): Promise<void> {
    const dragged = this.draggedDesglose();
    if (!dragged || dragged.jpId !== jpId) return;
    event.preventDefault();
    this.draggedDesglose.set(null);
    this.dropGrupoId.set(null);
    try {
      await this.api.moverDesgloseAGrupo(dragged.id, grupoId);
      await this.cargarDatos();
    } catch (err: unknown) {
      this.toast.mostrar(this.extraerError(err, 'Error al mover desglose'), true);
    }
  }

  onUngroupedDragOver(event: DragEvent, jpId: number): void {
    const dragged = this.draggedDesglose();
    if (!dragged || dragged.jpId !== jpId) return;
    event.preventDefault();
    this.dropGrupoId.set('ungrouped');
  }

  async onUngroupedDrop(event: DragEvent, jpId: number): Promise<void> {
    const dragged = this.draggedDesglose();
    if (!dragged || dragged.jpId !== jpId) return;
    event.preventDefault();
    this.draggedDesglose.set(null);
    this.dropGrupoId.set(null);
    try {
      await this.api.moverDesgloseAGrupo(dragged.id, null);
      await this.cargarDatos();
    } catch (err: unknown) {
      this.toast.mostrar(this.extraerError(err, 'Error al mover desglose'), true);
    }
  }

  // ==========================================================
  // MENÚ CONTEXTUAL (CLIC DERECHO / ···)
  // ==========================================================
  @HostListener('window:click', ['$event'])
  onWindowClick(event: MouseEvent): void {
    const target = event.target as HTMLElement;
    if (!target.closest('#context-menu') && !target.closest('.btn-dots')) {
      this.ctxVisible.set(false);
    }
  }

  @HostListener('window:keydown.escape')
  onEscape(): void {
    this.ctxVisible.set(false);
    if (this.modalActivo()) this.cerrarModal();
  }

  @HostListener('window:scroll')
  onWindowScroll(): void {
    if (this.ctxVisible()) this.ctxVisible.set(false);
  }

  abrirMenuDesglose(event: MouseEvent, desglose: Desglose): void {
    event.preventDefault();
    event.stopPropagation();
    this.mostrarContextMenu(event.clientX, event.clientY, `Desglose: ${desglose.concepto}`, [
      {
        label: 'Editar concepto y horas',
        icon: this.icons.edit,
        action: () => this.abrirModalEditarDesglose(desglose),
      },
      {
        label: 'Eliminar este desglose',
        icon: this.icons.trash,
        danger: true,
        action: () => void this.confirmarEliminarDesglose(desglose),
      },
    ]);
  }

  abrirMenuGrupo(event: MouseEvent, grupo: GrupoDesglose, jpId: number, desdeBoton = false): void {
    event.preventDefault();
    event.stopPropagation();
    const pos = this.calcularPosicionBoton(event, desdeBoton);
    this.mostrarContextMenu(pos.x, pos.y, `Contenedor: ${grupo.nombre}`, [
      {
        label: 'Renombrar contenedor',
        icon: this.icons.edit,
        action: () => this.abrirModalGrupoDesglose(jpId, grupo),
      },
      {
        label: 'Eliminar contenedor (mantiene las horas)',
        icon: this.icons.trash,
        danger: true,
        action: () => void this.confirmarEliminarGrupoDesglose(grupo),
      },
    ]);
  }

  abrirMenuPlataforma(
    event: MouseEvent,
    juego: Juego,
    jp: JuegoPlataforma,
    desdeBoton = false,
  ): void {
    event.preventDefault();
    event.stopPropagation();
    const pos = this.calcularPosicionBoton(event, desdeBoton);
    const platAbrev = this.getPlataformaAbrevTramo(jp);
    const plats = this.getPlataformasDeTramo(jp);
    const platinadas = new Set((jp.plataformas_platinadas || []).map(Number));

    const items: ContextMenuItem[] = [
      {
        label: 'Añadir horas / desglose',
        icon: this.icons.plus,
        action: () => this.abrirModalAgregarHoras(jp.id, juego.titulo, platAbrev),
      },
      {
        label: 'Crear contenedor de horas',
        icon: this.icons.plus,
        action: () => this.abrirModalGrupoDesglose(jp.id),
      },
      {
        label: 'Gestionar plataformas del tramo (PS4, PS5...)',
        icon: this.icons.switch,
        action: () => this.abrirModalCambiarPlataforma(jp, juego.titulo),
      },
    ];

    for (const plat of plats) {
      const ya = platinadas.has(Number(plat.id));
      items.push({
        label: ya ? `Quitar 100% en ${plat.abreviatura}` : `Marcar 100% en ${plat.abreviatura}`,
        icon: this.icons.edit,
        action: () => void this.togglePlatinoEnTramo(jp, plat.id),
      });
    }

    items.push({
      label: 'Eliminar este tramo de horas',
      icon: this.icons.trash,
      danger: true,
      action: () => void this.confirmarEliminarPlataforma(jp.id, juego.titulo, platAbrev),
    });

    this.mostrarContextMenu(pos.x, pos.y, `Tramo: ${platAbrev}`, items);
  }

  abrirMenuJuego(event: MouseEvent, juego: Juego): void {
    event.preventDefault();
    event.stopPropagation();
    const estaAnclado = Boolean(juego.anclado);

    this.mostrarContextMenu(event.clientX, event.clientY, `Juego: ${juego.titulo}`, [
      {
        label: estaAnclado ? 'Desanclar juego' : 'Anclar al inicio (máx. 6)',
        icon: this.icons.pin,
        action: () => void this.toggleAnclarJuego(juego.id),
      },
      {
        label: 'Renombrar juego',
        icon: this.icons.edit,
        action: () => this.abrirModalEditarJuego(juego),
      },
      {
        label: 'Buscar / cambiar portada (IGDB)',
        icon: this.icons.plus,
        action: () => this.abrirModalBuscarPortada(juego),
      },
      {
        label: 'Subir portada personalizada',
        icon: this.icons.edit,
        action: () => this.abrirSelectorPortadaPersonalizada(juego.id),
      },
      {
        label: 'Platino / 100% logros',
        icon: this.icons.edit,
        action: () => this.abrirModalPlatino(juego),
      },
      {
        label: 'Asociar a otra plataforma',
        icon: this.icons.plus,
        action: () => this.abrirModalAsociarPlataforma(juego),
      },
      {
        label: 'Eliminar juego completo',
        icon: this.icons.trash,
        danger: true,
        action: () => void this.confirmarEliminarJuego(juego),
      },
    ]);
  }

  private calcularPosicionBoton(event: MouseEvent, desdeBoton: boolean): { x: number; y: number } {
    if (!desdeBoton) return { x: event.clientX, y: event.clientY };
    const el = (event.currentTarget as HTMLElement) || (event.target as HTMLElement);
    const rect = el.getBoundingClientRect();
    return { x: rect.left, y: rect.bottom + 4 };
  }

  private mostrarContextMenu(x: number, y: number, header: string, items: ContextMenuItem[]): void {
    this.ctxHeader.set(header);
    this.ctxItems.set(items);
    const menuW = 245;
    const menuH = Math.min(380, items.length * 38 + 44);
    const left = x + menuW > window.innerWidth - 10 ? window.innerWidth - menuW - 12 : x;
    const top = y + menuH > window.innerHeight - 10 ? window.innerHeight - menuH - 12 : y;
    this.ctxX.set(Math.max(10, left));
    this.ctxY.set(Math.max(10, top));
    this.ctxVisible.set(true);
  }

  ejecutarCtxItem(item: ContextMenuItem): void {
    this.ctxVisible.set(false);
    item.action();
  }

  // ==========================================================
  // ACCIONES DIRECTAS DE JUEGO / PORTADA / PLATINO
  // ==========================================================
  async toggleAnclarJuego(juegoId: number): Promise<void> {
    try {
      const actualizado = await this.api.toggleAnclarJuego(juegoId);
      this.toast.mostrar(actualizado.anclado ? 'Juego anclado al inicio' : 'Juego desanclado');
      await this.cargarDatos();
    } catch (err: unknown) {
      this.toast.mostrar(this.extraerError(err, 'No se pudo anclar/desanclar'), true);
    }
  }

  abrirSelectorPortadaPersonalizada(juegoId: number): void {
    this.pendingCoverJuegoId = juegoId;
    const input = this.customCoverInput?.nativeElement;
    if (input) {
      input.value = '';
      input.click();
    }
  }

  async onCustomCoverSelected(event: Event): Promise<void> {
    const input = event.target as HTMLInputElement;
    const file = input.files?.[0];
    if (!file || !this.pendingCoverJuegoId) return;
    const juegoId = this.pendingCoverJuegoId;
    try {
      await this.api.subirPortadaPersonalizada(juegoId, file);
      const next = new Set(this.cardsShowingHours());
      next.delete(juegoId);
      this.cardsShowingHours.set(next);
      this.toast.mostrar('Portada personalizada aplicada');
      await this.cargarDatos();
    } catch (err: unknown) {
      this.toast.mostrar(this.extraerError(err, 'Error al subir la portada'), true);
    }
  }

  async togglePlatinoEnTramo(jp: JuegoPlataforma, platId: number): Promise<void> {
    const actuales = new Set((jp.plataformas_platinadas || []).map(Number));
    const idNum = Number(platId);
    if (actuales.has(idNum)) actuales.delete(idNum);
    else actuales.add(idNum);

    try {
      await this.api.actualizarPlatinosTramo(jp.id, Array.from(actuales));
      this.toast.mostrar('Estado de 100% / Platino actualizado');
      await this.cargarDatos();
    } catch (err: unknown) {
      this.toast.mostrar(this.extraerError(err, 'Error al actualizar 100%'), true);
    }
  }

  async confirmarEliminarJuego(juego: Juego): Promise<void> {
    if (!confirm(`¿Eliminar "${juego.titulo}" y todas sus horas registradas?`)) return;
    try {
      await this.api.eliminarJuego(juego.id);
      this.toast.mostrar(`"${juego.titulo}" eliminado`);
      await this.cargarDatos();
    } catch (err: unknown) {
      this.toast.mostrar(this.extraerError(err, 'Error al eliminar juego'), true);
    }
  }

  async confirmarEliminarPlataforma(jpId: number, titulo: string, platAbrev: string): Promise<void> {
    if (!confirm(`¿Eliminar el tramo "${platAbrev}" de "${titulo}" y sus desgloses?`)) return;
    try {
      await this.api.eliminarJuegoPlataforma(jpId);
      this.toast.mostrar('Tramo eliminado');
      await this.cargarDatos();
    } catch (err: unknown) {
      this.toast.mostrar(this.extraerError(err, 'Error al eliminar tramo'), true);
    }
  }

  async confirmarEliminarDesglose(desglose: Desglose): Promise<void> {
    if (!confirm(`¿Eliminar el desglose "${desglose.concepto}"?`)) return;
    try {
      await this.api.eliminarDesglose(desglose.id);
      this.toast.mostrar('Desglose eliminado');
      await this.cargarDatos();
    } catch (err: unknown) {
      this.toast.mostrar(this.extraerError(err, 'Error al eliminar desglose'), true);
    }
  }

  async confirmarEliminarGrupoDesglose(grupo: GrupoDesglose): Promise<void> {
    if (!confirm(`¿Eliminar el contenedor "${grupo.nombre}"? Las horas pasarán a estar sueltas.`)) return;
    try {
      await this.api.eliminarGrupoDesglose(grupo.id);
      this.toast.mostrar('Contenedor eliminado');
      await this.cargarDatos();
    } catch (err: unknown) {
      this.toast.mostrar(this.extraerError(err, 'Error al eliminar contenedor'), true);
    }
  }

  // ==========================================================
  // MODALES Y FORMULARIOS
  // ==========================================================
  cerrarModal(): void {
    this.modalActivo.set(null);
    this.njDropdownVisible.set(false);
  }

  toggleSetId(set: Set<number>, id: number): void {
    if (set.has(id)) set.delete(id);
    else set.add(id);
  }

  // 1. Nuevo Juego + IGDB
  abrirModalNuevoJuego(): void {
    this.njTitulo = '';
    this.njPortadaUrl = '';
    this.njIgdbId = '';
    this.njSteamAppId = '';
    this.njRawgId = '';
    this.njConcepto = 'General';
    this.njHoras = 0;
    this.njPlatIds = new Set<number>();
    this.njResultados.set([]);
    this.njDropdownVisible.set(false);
    this.modalActivo.set('nuevo-juego');
  }

  onNjTituloInput(val: string): void {
    this.njTitulo = val;
    const q = val.trim();
    if (this.njDebounce) clearTimeout(this.njDebounce);
    if (q.length < 2) {
      this.njDropdownVisible.set(false);
      this.njResultados.set([]);
      return;
    }
    this.njDebounce = setTimeout(async () => {
      this.njLastQuery = q;
      this.njDropdownVisible.set(true);
      this.njDropdownMsg.set('Buscando en IGDB...');
      this.njResultados.set([]);
      try {
        const res = await this.api.buscarJuegosIGDB(q);
        if (this.njTitulo.trim() !== this.njLastQuery) return;
        if (!res || res.length === 0) {
          this.njDropdownMsg.set('Sin coincidencias en IGDB. Puedes añadirlo con tu propio título.');
          return;
        }
        this.njDropdownMsg.set('');
        this.njResultados.set(res);
      } catch {
        this.njDropdownMsg.set('No se pudo consultar IGDB. Puedes añadir el juego manualmente.');
      }
    }, 320);
  }

  seleccionarIGDBItem(item: IGDBItem): void {
    this.njTitulo = item.nombre;
    this.njPortadaUrl = item.portada_url || '';
    this.njIgdbId = item.igdb_id ? String(item.igdb_id) : '';
    this.njSteamAppId = item.steam_app_id ? String(item.steam_app_id) : '';
    this.njRawgId = item.rawg_id ? String(item.rawg_id) : '';
    this.njDropdownVisible.set(false);
  }

  limpiarNjPortada(): void {
    this.njPortadaUrl = '';
  }

  async submitNuevoJuego(): Promise<void> {
    const titulo = this.njTitulo.trim();
    if (!titulo) return;
    if (this.njPlatIds.size === 0) {
      this.toast.mostrar('Selecciona al menos una plataforma para el juego', true);
      return;
    }
    try {
      const nuevoJuego = await this.api.crearJuego(titulo, this.njPortadaUrl.trim(), {
        igdb_id: this.njIgdbId,
        steam_app_id: this.njSteamAppId,
        rawg_id: this.njRawgId,
      });
      const asociacion = await this.api.asociarJuegoPlataforma(
        nuevoJuego.id,
        Array.from(this.njPlatIds),
      );
      const concepto = this.njConcepto.trim() || 'General';
      const horas = Number(this.njHoras) || 0;
      if (horas > 0 || concepto) {
        await this.api.registrarDesglose(asociacion.id, concepto, horas);
      }
      this.cerrarModal();
      this.toast.mostrar(`"${titulo}" añadido`);
      await this.cargarDatos();
    } catch (err: unknown) {
      this.toast.mostrar(this.extraerError(err, 'Error al crear juego'), true);
    }
  }

  // 2. Nueva Plataforma
  abrirModalCrearPlataforma(): void {
    this.cpNombre = '';
    this.cpAbreviatura = '';
    this.cpMarca = 'PC';
    this.modalActivo.set('crear-plataforma');
  }

  async submitCrearPlataforma(): Promise<void> {
    try {
      await this.api.crearPlataforma(
        this.cpNombre.trim(),
        this.cpAbreviatura.trim(),
        this.cpMarca,
      );
      this.cerrarModal();
      this.toast.mostrar('Plataforma creada');
      await this.cargarDatos();
    } catch (err: unknown) {
      this.toast.mostrar(this.extraerError(err, 'Error al crear plataforma'), true);
    }
  }

  // 3. Editar Juego
  abrirModalEditarJuego(juego: Juego): void {
    this.ejJuegoId = juego.id;
    this.ejTitulo = juego.titulo;
    this.modalActivo.set('editar-juego');
  }

  async submitEditarJuego(): Promise<void> {
    try {
      await this.api.editarJuego(this.ejJuegoId, this.ejTitulo.trim());
      this.cerrarModal();
      this.toast.mostrar('Título del juego actualizado');
      await this.cargarDatos();
    } catch (err: unknown) {
      this.toast.mostrar(this.extraerError(err, 'Error al renombrar juego'), true);
    }
  }

  // 4. Agregar Horas
  abrirModalAgregarHoras(jpId: number, titulo: string, platAbrev: string): void {
    this.ahJpId = jpId;
    this.ahTituloModal = `Añadir horas · ${titulo} (${platAbrev})`;
    this.ahConcepto = '';
    this.ahHoras = 0;
    this.ahNotas = '';
    this.modalActivo.set('agregar-horas');
  }

  async submitAgregarHoras(): Promise<void> {
    try {
      await this.api.registrarDesglose(
        this.ahJpId,
        this.ahConcepto.trim(),
        Number(this.ahHoras) || 0,
        this.ahNotas.trim(),
      );
      this.cerrarModal();
      this.toast.mostrar('Horas registradas');
      await this.cargarDatos();
    } catch (err: unknown) {
      this.toast.mostrar(this.extraerError(err, 'Error al registrar horas'), true);
    }
  }

  // 5. Editar Desglose
  abrirModalEditarDesglose(desglose: Desglose): void {
    this.edDesgloseId = desglose.id;
    this.edConcepto = desglose.concepto;
    this.edHoras = Number(desglose.horas);
    this.edNotas = desglose.notas || '';
    this.modalActivo.set('editar-desglose');
  }

  async submitEditarDesglose(): Promise<void> {
    try {
      await this.api.editarDesglose(
        this.edDesgloseId,
        this.edConcepto.trim(),
        Number(this.edHoras) || 0,
        this.edNotas.trim(),
      );
      this.cerrarModal();
      this.toast.mostrar('Desglose actualizado');
      await this.cargarDatos();
    } catch (err: unknown) {
      this.toast.mostrar(this.extraerError(err, 'Error al editar desglose'), true);
    }
  }

  // 6. Asociar Plataforma
  abrirModalAsociarPlataforma(juego: Juego): void {
    this.apJuegoId = juego.id;
    this.apTituloModal = `Asociar "${juego.titulo}" a otra plataforma`;
    this.apPlatIds = new Set<number>();
    this.apConcepto = 'General';
    this.apHoras = 0;
    this.modalActivo.set('asociar-plataforma');
  }

  async submitAsociarPlataforma(): Promise<void> {
    if (this.apPlatIds.size === 0) {
      this.toast.mostrar('Selecciona al menos una plataforma', true);
      return;
    }
    try {
      const asociacion = await this.api.asociarJuegoPlataforma(
        this.apJuegoId,
        Array.from(this.apPlatIds),
      );
      await this.api.registrarDesglose(
        asociacion.id,
        this.apConcepto.trim() || 'General',
        Number(this.apHoras) || 0,
      );
      this.cerrarModal();
      this.toast.mostrar('Plataforma(s) asociadas al juego');
      await this.cargarDatos();
    } catch (err: unknown) {
      this.toast.mostrar(this.extraerError(err, 'Error al asociar plataforma'), true);
    }
  }

  // 7. Cambiar Plataformas del Tramo
  abrirModalCambiarPlataforma(jp: JuegoPlataforma, titulo: string): void {
    this.cpJpId = jp.id;
    this.cpTramoTituloModal = `Plataformas de "${titulo}"`;
    this.cpPlatIds = new Set(this.getPlataformasDeTramo(jp).map((p) => p.id));
    this.modalActivo.set('cambiar-plataforma');
  }

  async submitCambiarPlataforma(): Promise<void> {
    if (this.cpPlatIds.size === 0) {
      this.toast.mostrar('Selecciona al menos una plataforma', true);
      return;
    }
    try {
      await this.api.cambiarPlataformaDeJuego(this.cpJpId, Array.from(this.cpPlatIds));
      this.cerrarModal();
      this.toast.mostrar('Plataformas del tramo actualizadas');
      await this.cargarDatos();
    } catch (err: unknown) {
      this.toast.mostrar(this.extraerError(err, 'Error al actualizar plataformas'), true);
    }
  }

  // 8. Grupo / Contenedor de Horas
  abrirModalGrupoDesglose(jpId: number, grupo?: GrupoDesglose): void {
    this.grupoId = grupo ? grupo.id : null;
    this.grupoJpId = jpId;
    this.grupoNombre = grupo ? grupo.nombre : '';
    this.modalActivo.set('grupo-desglose');
  }

  async submitGrupoDesglose(): Promise<void> {
    const nombre = this.grupoNombre.trim();
    if (!nombre) return;
    try {
      if (this.grupoId) {
        await this.api.actualizarGrupoDesglose(this.grupoId, { nombre });
        this.toast.mostrar('Contenedor renombrado');
      } else {
        await this.api.crearGrupoDesglose(this.grupoJpId, nombre);
        this.toast.mostrar('Contenedor creado');
      }
      this.cerrarModal();
      await this.cargarDatos();
    } catch (err: unknown) {
      this.toast.mostrar(this.extraerError(err, 'Error al guardar contenedor'), true);
    }
  }

  // 9. Buscar Portada IGDB
  abrirModalBuscarPortada(juego: Juego): void {
    this.bpJuegoId = juego.id;
    this.bpTituloModal = `Portada de "${juego.titulo}"`;
    this.bpQuery = juego.titulo;
    this.bpResultados.set([]);
    this.bpMensaje.set('');
    this.modalActivo.set('buscar-portada');
    void this.buscarPortadaIGDB();
  }

  async buscarPortadaIGDB(): Promise<void> {
    const q = this.bpQuery.trim();
    if (q.length < 2) {
      this.bpMensaje.set('Escribe al menos 2 caracteres para buscar.');
      return;
    }
    this.bpBuscando.set(true);
    this.bpMensaje.set('Buscando en IGDB...');
    this.bpResultados.set([]);
    try {
      const res = await this.api.buscarJuegosIGDB(q);
      const conPortada = (res || []).filter((item) => Boolean(item.portada_url));
      if (conPortada.length === 0) {
        this.bpMensaje.set('No se encontraron portadas para esa búsqueda.');
      } else {
        this.bpMensaje.set('');
        this.bpResultados.set(conPortada);
      }
    } catch {
      this.bpMensaje.set('Error al consultar IGDB.');
    } finally {
      this.bpBuscando.set(false);
    }
  }

  async seleccionarPortadaIGDB(item: IGDBItem): Promise<void> {
    if (!item.portada_url) return;
    try {
      await this.api.actualizarPortadaJuego(this.bpJuegoId, item.portada_url);
      const next = new Set(this.cardsShowingHours());
      next.delete(this.bpJuegoId);
      this.cardsShowingHours.set(next);
      this.cerrarModal();
      this.toast.mostrar('Portada actualizada');
      await this.cargarDatos();
    } catch (err: unknown) {
      this.toast.mostrar(this.extraerError(err, 'Error al actualizar portada'), true);
    }
  }

  async quitarPortadaJuego(): Promise<void> {
    try {
      await this.api.actualizarPortadaJuego(this.bpJuegoId, null);
      const next = new Set(this.cardsShowingHours());
      next.delete(this.bpJuegoId);
      this.cardsShowingHours.set(next);
      this.cerrarModal();
      this.toast.mostrar('Portada eliminada');
      await this.cargarDatos();
    } catch (err: unknown) {
      this.toast.mostrar(this.extraerError(err, 'Error al quitar portada'), true);
    }
  }

  // 10. Platino / 100%
  abrirModalPlatino(juego: Juego): void {
    this.platinoJuegoId = juego.id;
    this.platinoTituloModal = `100% / Platino · ${juego.titulo}`;
    const lista: {
      jpId: number;
      platId: number;
      nombre: string;
      abreviatura: string;
      marca: string;
      checked: boolean;
    }[] = [];
    for (const jp of juego.plataformas_asociadas || []) {
      const platinadas = new Set((jp.plataformas_platinadas || []).map(Number));
      for (const p of this.getPlataformasDeTramo(jp)) {
        lista.push({
          jpId: jp.id,
          platId: p.id,
          nombre: p.nombre,
          abreviatura: p.abreviatura,
          marca: p.marca,
          checked: platinadas.has(Number(p.id)),
        });
      }
    }
    this.platinoTramos.set(lista);
    this.modalActivo.set('platino');
  }

  async submitPlatino(): Promise<void> {
    const porTramo = new Map<number, number[]>();
    for (const item of this.platinoTramos()) {
      if (!porTramo.has(item.jpId)) porTramo.set(item.jpId, []);
      if (item.checked) porTramo.get(item.jpId)!.push(item.platId);
    }
    try {
      await Promise.all(
        Array.from(porTramo.entries()).map(([jpId, ids]) =>
          this.api.actualizarPlatinosTramo(jpId, ids),
        ),
      );
      this.cerrarModal();
      this.toast.mostrar('100% / Platino guardado');
      await this.cargarDatos();
    } catch (err: unknown) {
      this.toast.mostrar(this.extraerError(err, 'Error al guardar 100%'), true);
    }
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
