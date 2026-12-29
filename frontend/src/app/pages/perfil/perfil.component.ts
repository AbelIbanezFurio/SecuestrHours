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
  AmigoItem,
  ApiService,
  CuentasVinculadasResponse,
  ExpositorCompletado,
  ExpositorLogro,
  ExpositorModulo,
  InsigniaItem,
  Perfil,
  SolicitudAmistadItem,
} from '../../services/api.service';
import { AuthStateService } from '../../services/auth-state.service';
import { ToastService } from '../../services/toast.service';
import { AppFooterComponent } from '../../components/app-footer.component';
import { CustomSelectComponent, SelectOption } from '../../components/custom-select.component';
import {
  LUCES_DEFAULT,
  LucesAnim,
  LucesConfig,
  LucesModo,
  LucesMov,
  LucesPaleta,
  hexToRgbStr,
  normalizarHexColor,
  normalizarLucesConfig,
} from './luces.utils';

const MARCAS_COLORES: Record<string, string> = {
  PC: 'var(--brand-pc)',
  PlayStation: 'var(--brand-playstation)',
  Xbox: 'var(--brand-xbox)',
  Nintendo: 'var(--brand-nintendo)',
  Sega: 'var(--brand-sega)',
};

const DEFAULT_STATS_ORDEN = [
  'horas_totales',
  'juegos_registrados',
  'plataformas_activas',
  'distribucion_marca',
  'completados_marca',
];

const STAT_LABELS: Record<string, string> = {
  horas_totales: 'Horas Totales',
  juegos_registrados: 'Juegos Registrados',
  plataformas_activas: 'Plataformas Activas',
  distribucion_marca: 'Distribución por Marca',
  completados_marca: 'Completados (100%)',
};

@Component({
  selector: 'app-perfil',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [FormsModule, AppFooterComponent, CustomSelectComponent],
  templateUrl: './perfil.component.html',
})
export class PerfilComponent implements OnInit, OnDestroy {
  private readonly api = inject(ApiService);
  private readonly auth = inject(AuthStateService);
  private readonly toast = inject(ToastService);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);

  @ViewChild('avatarFileInput') avatarFileInput?: ElementRef<HTMLInputElement>;
  @ViewChild('bannerFileInput') bannerFileInput?: ElementRef<HTMLInputElement>;
  @ViewChild('fondoFileInput') fondoFileInput?: ElementRef<HTMLInputElement>;
  @ViewChild('gearBtn') gearBtn?: ElementRef<HTMLButtonElement>;
  @ViewChild('drawerEl') drawerEl?: ElementRef<HTMLElement>;

  readonly perfilPropio = signal<Perfil | null>(null);
  readonly amigoPerfil = signal<Perfil | null>(null);
  readonly cargando = signal(true);

  readonly esAmigo = computed(() => Boolean(this.amigoPerfil()));
  readonly perfilActivo = computed(() => this.amigoPerfil() ?? this.perfilPropio());

  // Edición inline
  readonly editandoNombre = signal(false);
  nombreDraft = '';
  readonly editandoBio = signal(false);
  bioDraft = '';
  readonly editandoEmail = signal(false);
  emailDraft = '';
  readonly editandoFnac = signal(false);
  fnacDraft = '';
  readonly editandoDir = signal(false);
  dirDraft = '';

  // Drawer de ajustes
  readonly drawerAbierto = signal(false);
  readonly drawerClosing = signal(false);
  private gearSpinTimer: ReturnType<typeof setTimeout> | null = null;
  private drawerCloseTimer: ReturnType<typeof setTimeout> | null = null;
  private lucesSaveTimer: ReturnType<typeof setTimeout> | null = null;

  // Luces
  readonly lucesConfig = computed<LucesConfig>(() =>
    normalizarLucesConfig(this.perfilActivo()?.luces_json),
  );
  readonly primaryRgb = computed(() => hexToRgbStr(this.lucesConfig().color_primario));
  readonly secondaryRgb = computed(() => hexToRgbStr(this.lucesConfig().color_secundario));
  readonly tertiaryRgb = computed(() => hexToRgbStr(this.lucesConfig().color_terciario));

  // Avatar / Banner / Fondo
  readonly avatarUrl = computed(
    () => this.perfilActivo()?.foto_url || '/static/avatars/avatar_default.png',
  );
  readonly avatarEsUpload = computed(() => this.avatarUrl().includes('/static/uploads/'));
  readonly tieneAvatarPersonal = computed(
    () => Boolean(this.perfilPropio()?.foto_url?.startsWith('/static/uploads/')),
  );
  readonly tieneBannerPersonal = computed(
    () => Boolean(this.perfilPropio()?.banner_url?.startsWith('/static/uploads/')),
  );
  readonly tieneFondoPersonal = computed(
    () => Boolean(this.perfilPropio()?.fondo_url?.startsWith('/static/uploads/')),
  );

  // Insignias
  readonly todasInsignias = computed<InsigniaItem[]>(
    () => this.perfilActivo()?.expositores_datos?.insignias || [],
  );
  readonly insigniasDesbloqueadas = computed(() =>
    this.todasInsignias().filter((i) => i.desbloqueada),
  );
  readonly insigniasElegidasIds = computed(() => {
    const desb = this.insigniasDesbloqueadas();
    const mapDesb = new Map(desb.map((i) => [i.id, i]));
    const raw = this.lucesConfig().insignias_visibles;
    const elegidas = raw.filter((id) => mapDesb.has(id)).slice(0, 6);
    return elegidas.length > 0 ? elegidas : desb.slice(0, 6).map((i) => i.id);
  });
  readonly insigniasVisibles = computed(() => {
    const mapDesb = new Map(this.insigniasDesbloqueadas().map((i) => [i.id, i]));
    return this.insigniasElegidasIds()
      .map((id) => mapDesb.get(id))
      .filter((x): x is InsigniaItem => Boolean(x));
  });
  readonly modalInsigniasAbierto = signal(false);

  // Expositores
  readonly expositores = computed<ExpositorModulo[]>(
    () => this.perfilActivo()?.expositores_json || [],
  );
  readonly addExpMenuVisible = signal(false);
  readonly expItemMenuVisible = signal(false);
  readonly expItemMenuIdx = signal<number | null>(null);
  readonly expItemMenuX = signal(0);
  readonly expItemMenuY = signal(0);

  // Drag & drop directo en expositores
  private expDragInfo: { modIdx: number; itemId: string } | null = null;

  // Modal Configurar Expositor
  readonly modalConfigExpAbierto = signal(false);
  configExpIdx = -1;
  configExpDraft: ExpositorModulo = { tipo: 'estadisticas' };
  readonly configExpColsOptions: SelectOption<number>[] = [
    { value: 2, label: '2 bloques por fila' },
    { value: 3, label: '3 bloques por fila' },
    { value: 4, label: '4 bloques por fila' },
    { value: 5, label: '5 bloques por fila' },
  ];
  readonly configExp3a5Options: SelectOption<number>[] = [
    { value: 3, label: '3 por fila' },
    { value: 4, label: '4 por fila' },
    { value: 5, label: '5 por fila' },
  ];
  readonly configExpCantOptions: SelectOption<number>[] = [
    { value: 3, label: '3 últimos' },
    { value: 6, label: '6 últimos' },
    { value: 9, label: '9 últimos' },
    { value: 12, label: '12 últimos' },
  ];
  private cfgDragIdx: number | null = null;

  // Amigos
  readonly amigos = signal<AmigoItem[]>([]);
  readonly solicitudesPendientes = signal<SolicitudAmistadItem[]>([]);
  readonly campanaAbierta = signal(false);
  amigoNicknameInput = '';

  // Cuentas vinculadas
  readonly cuentasData = signal<CuentasVinculadasResponse | null>(null);
  steamIdentificador = '';
  psnAceptaTerminos = false;
  psnNpsso = '';

  // Modal recorte avatar
  readonly modalRecorteAbierto = signal(false);
  cropObjectUrl = '';
  cropZoom = 1;
  cropOffsetX = 0;
  cropOffsetY = 0;
  cropDispW = 280;
  cropDispH = 280;
  private cropNatW = 0;
  private cropNatH = 0;
  private cropMinScale = 1;
  private cropDragging = false;
  private cropStartX = 0;
  private cropStartY = 0;
  private cropStartOffX = 0;
  private cropStartOffY = 0;
  private readonly cropViewSize = 280;
  private readonly cropOutSize = 400;

  private routeSub?: Subscription;
  private pollAmigosTimer: ReturnType<typeof setInterval> | null = null;

  ngOnInit(): void {
    this.routeSub = this.route.paramMap.subscribe((params) => {
      const amigoId = params.get('id');
      if (amigoId) {
        void this.cargarPerfilAmigo(Number(amigoId));
      } else {
        this.amigoPerfil.set(null);
        void this.cargarPerfilPropio();
      }
    });

    this.pollAmigosTimer = setInterval(() => {
      if (!this.esAmigo()) {
        void this.cargarAmigos(true);
      }
    }, 20000);
  }

  ngOnDestroy(): void {
    this.routeSub?.unsubscribe();
    if (this.pollAmigosTimer) clearInterval(this.pollAmigosTimer);
    if (this.gearSpinTimer) clearTimeout(this.gearSpinTimer);
    if (this.drawerCloseTimer) clearTimeout(this.drawerCloseTimer);
    if (this.lucesSaveTimer) clearTimeout(this.lucesSaveTimer);
    if (this.cropObjectUrl) URL.revokeObjectURL(this.cropObjectUrl);
  }

  async cargarPerfilPropio(): Promise<void> {
    this.cargando.set(true);
    try {
      const [perfil, , cuentas] = await Promise.all([
        this.api.getPerfil(),
        this.cargarAmigos(true),
        this.api.getCuentasVinculadas().catch(() => null),
      ]);
      this.perfilPropio.set(perfil);
      this.auth.establecerSesion(perfil);
      if (cuentas) this.cuentasData.set(cuentas);
    } catch (err: unknown) {
      this.toast.mostrar(this.extraerError(err, 'Error al cargar el perfil'), true);
    } finally {
      this.cargando.set(false);
    }
  }

  async cargarPerfilAmigo(amigoId: number): Promise<void> {
    this.cargando.set(true);
    this.drawerAbierto.set(false);
    try {
      const amigo = await this.api.getPerfilAmigo(amigoId);
      this.amigoPerfil.set(amigo);
    } catch (err: unknown) {
      this.toast.mostrar(this.extraerError(err, 'No se pudo cargar el perfil del amigo'), true);
      void this.router.navigateByUrl('/perfil');
    } finally {
      this.cargando.set(false);
    }
  }

  volverABiblioteca(): void {
    void this.router.navigateByUrl('/juegos');
  }

  volverAMiPerfil(): void {
    void this.router.navigateByUrl('/perfil');
  }

  async cerrarSesion(): Promise<void> {
    await this.auth.cerrarSesion();
    await this.router.navigateByUrl('/login');
  }

  // ==========================================================
  // DRAWER DE AJUSTES (réplica exacta de v1.0)
  // ==========================================================
  private dispararGiroEngranaje(clase: 'is-spinning-in' | 'is-spinning-out'): void {
    const btn = this.gearBtn?.nativeElement;
    if (!btn) return;
    btn.classList.remove('is-spinning-in', 'is-spinning-out');
    void btn.offsetWidth;
    btn.classList.add(clase);
    if (this.gearSpinTimer) clearTimeout(this.gearSpinTimer);
    this.gearSpinTimer = setTimeout(() => {
      btn.classList.remove('is-spinning-in', 'is-spinning-out');
    }, 280);
  }

  toggleDrawer(): void {
    if (this.drawerAbierto()) {
      this.cerrarDrawer();
    } else {
      const drawer = this.drawerEl?.nativeElement;
      if (this.drawerCloseTimer) clearTimeout(this.drawerCloseTimer);
      this.drawerClosing.set(false);
      if (drawer) {
        drawer.style.transition = '';
        void drawer.offsetWidth;
      }
      this.drawerAbierto.set(true);
      this.dispararGiroEngranaje('is-spinning-in');
    }
  }

  cerrarDrawer(): void {
    if (!this.drawerAbierto()) return;
    const drawer = this.drawerEl?.nativeElement;
    this.drawerAbierto.set(false);
    this.drawerClosing.set(true);
    this.dispararGiroEngranaje('is-spinning-out');
    if (this.drawerCloseTimer) clearTimeout(this.drawerCloseTimer);
    this.drawerCloseTimer = setTimeout(() => {
      if (drawer) drawer.style.transition = 'none';
      this.drawerClosing.set(false);
      if (drawer) {
        void drawer.offsetWidth;
        drawer.style.transition = '';
      }
    }, 230);
  }

  // ==========================================================
  // EDICIÓN INLINE DE DATOS PERSONALES
  // ==========================================================
  abrirEditNombre(): void {
    if (this.esAmigo()) return;
    this.nombreDraft = this.perfilPropio()?.nombre_real || '';
    this.editandoNombre.set(true);
  }

  async guardarNombre(): Promise<void> {
    try {
      const p = await this.api.actualizarPerfil({ nombre_real: this.nombreDraft.trim() });
      this.perfilPropio.set(p);
      this.auth.establecerSesion(p);
      this.editandoNombre.set(false);
      this.toast.mostrar('Nombre actualizado');
    } catch (err: unknown) {
      this.toast.mostrar(this.extraerError(err, 'Error al guardar nombre'), true);
    }
  }

  abrirEditBio(): void {
    if (this.esAmigo()) return;
    this.bioDraft = this.perfilPropio()?.biografia || '';
    this.editandoBio.set(true);
  }

  async guardarBio(): Promise<void> {
    try {
      const p = await this.api.actualizarPerfil({ biografia: this.bioDraft.trim() });
      this.perfilPropio.set(p);
      this.editandoBio.set(false);
      this.toast.mostrar('Biografía actualizada');
    } catch (err: unknown) {
      this.toast.mostrar(this.extraerError(err, 'Error al guardar biografía'), true);
    }
  }

  abrirEditEmail(): void {
    this.emailDraft = this.perfilPropio()?.email || '';
    this.editandoEmail.set(true);
  }

  async guardarEmail(): Promise<void> {
    try {
      const p = await this.api.actualizarPerfil({ email: this.emailDraft.trim() });
      this.perfilPropio.set(p);
      this.editandoEmail.set(false);
      this.toast.mostrar('Correo actualizado');
    } catch (err: unknown) {
      this.toast.mostrar(this.extraerError(err, 'Error al guardar correo'), true);
    }
  }

  abrirEditFnac(): void {
    this.fnacDraft = this.perfilPropio()?.fecha_nacimiento || '';
    this.editandoFnac.set(true);
  }

  async guardarFnac(): Promise<void> {
    try {
      const p = await this.api.actualizarPerfil({ fecha_nacimiento: this.fnacDraft || null });
      this.perfilPropio.set(p);
      this.editandoFnac.set(false);
      this.toast.mostrar('Fecha de nacimiento actualizada');
    } catch (err: unknown) {
      this.toast.mostrar(this.extraerError(err, 'Error al guardar fecha'), true);
    }
  }

  abrirEditDir(): void {
    this.dirDraft = this.perfilPropio()?.direccion || '';
    this.editandoDir.set(true);
  }

  async guardarDir(): Promise<void> {
    try {
      const p = await this.api.actualizarPerfil({ direccion: this.dirDraft.trim() });
      this.perfilPropio.set(p);
      this.editandoDir.set(false);
      this.toast.mostrar('Dirección actualizada');
    } catch (err: unknown) {
      this.toast.mostrar(this.extraerError(err, 'Error al guardar dirección'), true);
    }
  }

  // ==========================================================
  // AVATAR, REROLL, RECORTE, BANNER Y FONDO
  // ==========================================================
  async rerollAvatar(): Promise<void> {
    try {
      const p = await this.api.rerollAvatar();
      this.perfilPropio.set(p);
      this.auth.establecerSesion(p);
      this.toast.mostrar('Nuevo avatar generado');
    } catch (err: unknown) {
      this.toast.mostrar(this.extraerError(err, 'Error al regenerar avatar'), true);
    }
  }

  async restaurarAvatar(url: string): Promise<void> {
    try {
      const p = await this.api.restaurarAvatar(url);
      this.perfilPropio.set(p);
      this.auth.establecerSesion(p);
      this.toast.mostrar('Avatar restaurado');
    } catch (err: unknown) {
      this.toast.mostrar(this.extraerError(err, 'Error al restaurar avatar'), true);
    }
  }

  triggerFileInput(kind: 'avatar' | 'banner' | 'fondo'): void {
    const ref =
      kind === 'avatar'
        ? this.avatarFileInput
        : kind === 'banner'
          ? this.bannerFileInput
          : this.fondoFileInput;
    const el = ref?.nativeElement;
    if (el) {
      el.value = '';
      el.click();
    }
  }

  onAvatarFileSelected(event: Event): void {
    const file = (event.target as HTMLInputElement).files?.[0];
    if (!file) return;
    if (this.cropObjectUrl) URL.revokeObjectURL(this.cropObjectUrl);
    this.cropObjectUrl = URL.createObjectURL(file);
    this.cropZoom = 1;
    this.cropOffsetX = 0;
    this.cropOffsetY = 0;
    this.modalRecorteAbierto.set(true);
  }

  onCropImgLoad(event: Event): void {
    const img = event.target as HTMLImageElement;
    this.cropNatW = img.naturalWidth || 400;
    this.cropNatH = img.naturalHeight || 400;
    this.cropMinScale = Math.max(
      this.cropViewSize / this.cropNatW,
      this.cropViewSize / this.cropNatH,
    );
    this.actualizarCropTransform();
  }

  onCropZoomChange(val: number): void {
    this.cropZoom = Number(val) || 1;
    this.actualizarCropTransform();
  }

  onCropPointerDown(event: PointerEvent): void {
    event.preventDefault();
    this.cropDragging = true;
    this.cropStartX = event.clientX;
    this.cropStartY = event.clientY;
    this.cropStartOffX = this.cropOffsetX;
    this.cropStartOffY = this.cropOffsetY;
  }

  @HostListener('window:pointermove', ['$event'])
  onCropPointerMove(event: PointerEvent): void {
    if (!this.cropDragging) return;
    this.cropOffsetX = this.cropStartOffX + (event.clientX - this.cropStartX);
    this.cropOffsetY = this.cropStartOffY + (event.clientY - this.cropStartY);
    this.actualizarCropTransform();
  }

  @HostListener('window:pointerup')
  onCropPointerUp(): void {
    this.cropDragging = false;
  }

  private actualizarCropTransform(): void {
    if (!this.cropNatW || !this.cropNatH) return;
    const scale = this.cropMinScale * this.cropZoom;
    const dispW = this.cropNatW * scale;
    const dispH = this.cropNatH * scale;
    const maxOffX = Math.max(0, (dispW - this.cropViewSize) / 2);
    const maxOffY = Math.max(0, (dispH - this.cropViewSize) / 2);
    this.cropOffsetX = Math.max(-maxOffX, Math.min(maxOffX, this.cropOffsetX));
    this.cropOffsetY = Math.max(-maxOffY, Math.min(maxOffY, this.cropOffsetY));
    this.cropDispW = dispW;
    this.cropDispH = dispH;
  }

  async confirmarRecorteAvatar(): Promise<void> {
    if (!this.cropObjectUrl || !this.cropNatW || !this.cropNatH) return;
    const img = new Image();
    img.src = this.cropObjectUrl;
    await new Promise<void>((res) => {
      if (img.complete) res();
      else img.onload = () => res();
    });

    const canvas = document.createElement('canvas');
    canvas.width = this.cropOutSize;
    canvas.height = this.cropOutSize;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    const ratio = this.cropOutSize / this.cropViewSize;
    const scale = this.cropMinScale * this.cropZoom * ratio;
    const drawW = this.cropNatW * scale;
    const drawH = this.cropNatH * scale;
    const drawX = (this.cropOutSize - drawW) / 2 + this.cropOffsetX * ratio;
    const drawY = (this.cropOutSize - drawH) / 2 + this.cropOffsetY * ratio;

    ctx.drawImage(img, drawX, drawY, drawW, drawH);

    const blob = await new Promise<Blob | null>((res) =>
      canvas.toBlob((b) => res(b), 'image/png', 0.92),
    );
    if (!blob) return;

    const file = new File([blob], 'avatar_crop.png', { type: 'image/png' });
    try {
      const p = await this.api.subirMediaPerfil('avatar', file);
      this.perfilPropio.set(p);
      this.auth.establecerSesion(p);
      this.modalRecorteAbierto.set(false);
      this.toast.mostrar('Foto de perfil actualizada');
    } catch (err: unknown) {
      this.toast.mostrar(this.extraerError(err, 'Error al subir foto'), true);
    }
  }

  async onMediaPerfilSelected(event: Event, tipo: 'banner' | 'fondo'): Promise<void> {
    const file = (event.target as HTMLInputElement).files?.[0];
    if (!file) return;
    try {
      const p = await this.api.subirMediaPerfil(tipo, file);
      this.perfilPropio.set(p);
      this.toast.mostrar(tipo === 'banner' ? 'Banner actualizado' : 'Fondo actualizado');
    } catch (err: unknown) {
      this.toast.mostrar(this.extraerError(err, 'Error al subir imagen'), true);
    }
  }

  async quitarMediaPerfil(tipo: 'avatar' | 'banner' | 'fondo'): Promise<void> {
    try {
      const p = await this.api.quitarMediaPerfil(tipo);
      this.perfilPropio.set(p);
      if (tipo === 'avatar') this.auth.establecerSesion(p);
      this.toast.mostrar('Imagen eliminada');
    } catch (err: unknown) {
      this.toast.mostrar(this.extraerError(err, 'Error al quitar imagen'), true);
    }
  }

  // ==========================================================
  // LUCES DEL PERFIL
  // ==========================================================
  private async guardarLuces(cfg: LucesConfig, msg?: string, debounce = false): Promise<void> {
    const norm = normalizarLucesConfig(cfg);
    // Actualización optimista inmediata
    this.perfilPropio.update((p) => (p ? { ...p, luces_json: norm as unknown as Record<string, unknown> } : p));

    const persistir = async () => {
      try {
        const p = await this.api.actualizarPerfil({
          luces_json: norm as unknown as Record<string, unknown>,
        });
        this.perfilPropio.set(p);
        if (msg) this.toast.mostrar(msg);
      } catch (err: unknown) {
        this.toast.mostrar(this.extraerError(err, 'Error al guardar luces'), true);
      }
    };

    if (this.lucesSaveTimer) clearTimeout(this.lucesSaveTimer);
    if (debounce) {
      this.lucesSaveTimer = setTimeout(() => void persistir(), 180);
    } else {
      await persistir();
    }
  }

  setLucesModo(modo: LucesModo): void {
    const cfg = { ...this.lucesConfig(), modo_color: modo };
    void this.guardarLuces(cfg);
  }

  setLuzColor(campo: 'color_primario' | 'color_secundario' | 'color_terciario', val: string): void {
    const cfg = { ...this.lucesConfig(), [campo]: normalizarHexColor(val) };
    void this.guardarLuces(cfg, undefined, true);
  }

  setLucesAnim(animacion: LucesAnim): void {
    const cfg = { ...this.lucesConfig(), animacion };
    void this.guardarLuces(cfg);
  }

  setLucesMov(tipo_movimiento: LucesMov): void {
    const cfg = { ...this.lucesConfig(), tipo_movimiento };
    void this.guardarLuces(cfg);
  }

  setFondoSlider(campo: 'fondo_oscuro' | 'fondo_blur' | 'tarjeta_opacidad', val: number): void {
    const cfg = { ...this.lucesConfig(), [campo]: Number(val) };
    void this.guardarLuces(cfg, undefined, true);
  }

  setTarjetaCristal(checked: boolean): void {
    const cfg = { ...this.lucesConfig(), tarjeta_cristal: checked };
    void this.guardarLuces(cfg);
  }

  guardarPaletaActual(): void {
    const cfg = this.lucesConfig();
    if (cfg.paletas.length >= 5) {
      this.toast.mostrar('Máximo 5 paletas guardadas', true);
      return;
    }
    const nueva: LucesPaleta = {
      modo_color: cfg.modo_color,
      color_primario: cfg.color_primario,
      color_secundario: cfg.color_secundario,
      color_terciario: cfg.color_terciario,
      animacion: cfg.animacion,
      tipo_movimiento: cfg.tipo_movimiento,
    };
    void this.guardarLuces({ ...cfg, paletas: [...cfg.paletas, nueva] }, 'Paleta guardada');
  }

  aplicarPaleta(pal: LucesPaleta): void {
    const cfg = this.lucesConfig();
    void this.guardarLuces({ ...cfg, ...pal }, 'Paleta aplicada');
  }

  eliminarPaleta(idx: number, event: MouseEvent): void {
    event.stopPropagation();
    const cfg = this.lucesConfig();
    const paletas = cfg.paletas.filter((_, i) => i !== idx);
    void this.guardarLuces({ ...cfg, paletas }, 'Paleta eliminada');
  }

  isPaletaActiva(pal: LucesPaleta): boolean {
    const cfg = this.lucesConfig();
    return (
      pal.modo_color === cfg.modo_color &&
      pal.color_primario === cfg.color_primario &&
      pal.color_secundario === cfg.color_secundario &&
      pal.color_terciario === cfg.color_terciario &&
      pal.animacion === cfg.animacion &&
      pal.tipo_movimiento === cfg.tipo_movimiento
    );
  }

  restablecerLuces(): void {
    const cfg = this.lucesConfig();
    void this.guardarLuces(
      { ...LUCES_DEFAULT, paletas: cfg.paletas, insignias_visibles: cfg.insignias_visibles },
      'Luces restablecidas',
    );
  }

  // ==========================================================
  // INSIGNIAS
  // ==========================================================
  async toggleInsigniaVisible(insigniaId: string): Promise<void> {
    if (this.esAmigo()) return;
    const nextList = [...this.insigniasElegidasIds()];
    const pos = nextList.indexOf(insigniaId);
    if (pos !== -1) {
      nextList.splice(pos, 1);
    } else {
      if (nextList.length >= 6) {
        this.toast.mostrar('Máximo 6 insignias visibles (3×2). Quita una primero.', true);
        return;
      }
      nextList.push(insigniaId);
    }
    const cfg = { ...this.lucesConfig(), insignias_visibles: nextList };
    await this.guardarLuces(cfg);
  }

  // ==========================================================
  // EXPOSITORES
  // ==========================================================
  private async guardarExpositores(lista: ExpositorModulo[], msg?: string): Promise<void> {
    try {
      const p = await this.api.actualizarPerfil({ expositores_json: lista });
      this.perfilPropio.set(p);
      if (msg) this.toast.mostrar(msg);
    } catch (err: unknown) {
      this.toast.mostrar(this.extraerError(err, 'Error al guardar expositores'), true);
    }
  }

  anadirExpositor(tipo: ExpositorModulo['tipo']): void {
    this.addExpMenuVisible.set(false);
    const lista = [...this.expositores()];
    if (tipo === 'estadisticas') {
      lista.push({ tipo: 'estadisticas', cols: 4, orden: [...DEFAULT_STATS_ORDEN], destacado: null });
    } else if (tipo === 'completados') {
      lista.push({ tipo: 'completados', cols: 4, mostrar_todos: true, juegos_ids: [], destacado_id: null });
    } else if (tipo === 'logros') {
      const primeros = (this.perfilActivo()?.expositores_datos?.logros_obtenidos || [])
        .slice(0, 6)
        .map((l) => l.logro_id);
      lista.push({ tipo: 'logros', cols: 3, logros_ids: primeros, destacado_id: null });
    } else {
      lista.push({ tipo: 'ultimos_logros', cols: 3, cantidad: 6 });
    }
    void this.guardarExpositores(lista, 'Expositor añadido');
  }

  abrirMenuExpositor(event: MouseEvent, idx: number): void {
    event.stopPropagation();
    const btn = event.currentTarget as HTMLElement;
    const rect = btn.getBoundingClientRect();
    const mw = 210;
    this.expItemMenuIdx.set(idx);
    this.expItemMenuX.set(Math.max(8, Math.min(rect.right - mw, window.innerWidth - mw - 10)));
    this.expItemMenuY.set(Math.max(8, Math.min(rect.bottom + 4, window.innerHeight - 170)));
    this.expItemMenuVisible.set(true);
  }

  moverExpositor(idx: number, delta: number): void {
    this.expItemMenuVisible.set(false);
    const lista = [...this.expositores()];
    const nuevo = idx + delta;
    if (nuevo < 0 || nuevo >= lista.length) return;
    const [item] = lista.splice(idx, 1);
    lista.splice(nuevo, 0, item);
    void this.guardarExpositores(lista);
  }

  eliminarExpositor(idx: number): void {
    this.expItemMenuVisible.set(false);
    const lista = this.expositores().filter((_, i) => i !== idx);
    void this.guardarExpositores(lista, 'Expositor eliminado');
  }

  // Helpers de renderizado de expositores
  getStatsOrden(mod: ExpositorModulo): string[] {
    return mod.orden && mod.orden.length > 0 ? mod.orden : DEFAULT_STATS_ORDEN;
  }

  getStatLabel(key: string): string {
    return STAT_LABELS[key] || key;
  }

  getBrandBars(dic: Record<string, number> | undefined): { marca: string; val: number; pct: number; color: string }[] {
    if (!dic) return [];
    const entries = Object.entries(dic).filter(([, v]) => Number(v) > 0);
    const maxVal = Math.max(1, ...entries.map(([, v]) => Number(v)));
    return entries.map(([marca, val]) => ({
      marca,
      val: Number(val),
      pct: Math.min(100, Math.round((Number(val) / maxVal) * 100)),
      color: MARCAS_COLORES[marca] || 'var(--accent-cyan)',
    }));
  }

  getCompletadosExpositor(mod: ExpositorModulo): ExpositorCompletado[] {
    const comp = this.perfilActivo()?.expositores_datos?.completados || [];
    const mapComp = new Map(comp.map((j) => [Number(j.id), j]));
    if (mod.mostrar_todos !== false) {
      const ordenIds = (mod.juegos_ids || []).map(Number);
      const primero = ordenIds.map((id) => mapComp.get(id)).filter((x): x is ExpositorCompletado => Boolean(x));
      const resto = comp.filter((j) => !ordenIds.includes(Number(j.id)));
      return [...primero, ...resto];
    }
    return (mod.juegos_ids || []).map((id) => mapComp.get(Number(id))).filter((x): x is ExpositorCompletado => Boolean(x));
  }

  getLogrosExpositor(mod: ExpositorModulo): ExpositorLogro[] {
    const all = this.perfilActivo()?.expositores_datos?.logros_obtenidos || [];
    const mapL = new Map(all.map((l) => [Number(l.logro_id), l]));
    return (mod.logros_ids || []).map((id) => mapL.get(Number(id))).filter((x): x is ExpositorLogro => Boolean(x));
  }

  getUltimosLogrosExpositor(mod: ExpositorModulo): ExpositorLogro[] {
    const ult = this.perfilActivo()?.expositores_datos?.ultimos_logros || [];
    const cant = Math.max(3, Math.min(12, Number(mod.cantidad || 6)));
    return ult.slice(0, cant);
  }

  // Drag & Drop directo en expositores
  onExpItemDragStart(event: DragEvent, modIdx: number, itemId: string | number): void {
    if (this.esAmigo()) return;
    this.expDragInfo = { modIdx, itemId: String(itemId) };
    if (event.dataTransfer) {
      event.dataTransfer.effectAllowed = 'move';
      event.dataTransfer.setData('text/plain', String(itemId));
    }
  }

  onExpItemDragOver(event: DragEvent, modIdx: number, itemId: string | number): void {
    if (!this.expDragInfo || this.expDragInfo.modIdx !== modIdx) return;
    if (this.expDragInfo.itemId === String(itemId)) return;
    event.preventDefault();
  }

  onExpItemDrop(event: DragEvent, modIdx: number, targetId: string | number): void {
    event.preventDefault();
    if (!this.expDragInfo || this.expDragInfo.modIdx !== modIdx) return;
    const fromId = this.expDragInfo.itemId;
    const toId = String(targetId);
    this.expDragInfo = null;
    if (fromId === toId) return;

    const lista = JSON.parse(JSON.stringify(this.expositores())) as ExpositorModulo[];
    const mod = lista[modIdx];
    if (!mod) return;

    const reorder = <T>(arr: T[], a: T, b: T): boolean => {
      const i1 = arr.indexOf(a);
      const i2 = arr.indexOf(b);
      if (i1 === -1 || i2 === -1 || i1 === i2) return false;
      const [m] = arr.splice(i1, 1);
      arr.splice(i2, 0, m);
      return true;
    };

    let changed = false;
    if (mod.tipo === 'estadisticas') {
      if (!mod.orden || mod.orden.length === 0) mod.orden = [...DEFAULT_STATS_ORDEN];
      changed = reorder(mod.orden, fromId, toId);
    } else if (mod.tipo === 'completados') {
      const arr = this.getCompletadosExpositor(mod).map((j) => Number(j.id));
      changed = reorder(arr, Number(fromId), Number(toId));
      if (changed) mod.juegos_ids = arr;
    } else if (mod.tipo === 'logros') {
      const arr = (mod.logros_ids || []).map(Number);
      changed = reorder(arr, Number(fromId), Number(toId));
      if (changed) mod.logros_ids = arr;
    }

    if (changed) void this.guardarExpositores(lista);
  }

  // Modal Configurar Expositor
  abrirModalConfigExpositor(idx: number): void {
    this.expItemMenuVisible.set(false);
    const mod = this.expositores()[idx];
    if (!mod) return;
    this.configExpIdx = idx;
    this.configExpDraft = JSON.parse(JSON.stringify(mod)) as ExpositorModulo;
    if (this.configExpDraft.tipo === 'estadisticas') {
      this.configExpDraft.cols = this.configExpDraft.cols || 4;
      if (!this.configExpDraft.orden?.length) {
        this.configExpDraft.orden = [...DEFAULT_STATS_ORDEN];
      }
    } else if (this.configExpDraft.tipo === 'completados') {
      this.configExpDraft.cols = this.configExpDraft.cols || 4;
      this.configExpDraft.mostrar_todos = this.configExpDraft.mostrar_todos !== false;
      this.configExpDraft.juegos_ids = this.configExpDraft.juegos_ids || [];
    } else if (this.configExpDraft.tipo === 'logros') {
      this.configExpDraft.cols = this.configExpDraft.cols || 3;
      this.configExpDraft.logros_ids = this.configExpDraft.logros_ids || [];
    } else {
      this.configExpDraft.cols = this.configExpDraft.cols || 3;
      this.configExpDraft.cantidad = this.configExpDraft.cantidad || 6;
    }
    this.modalConfigExpAbierto.set(true);
  }

  toggleIdEnArray(arr: number[] | undefined, id: number): number[] {
    const list = [...(arr || [])];
    const pos = list.indexOf(id);
    if (pos === -1) list.push(id);
    else list.splice(pos, 1);
    return list;
  }

  onCfgDragStart(idx: number): void {
    this.cfgDragIdx = idx;
  }

  onCfgDrop(targetIdx: number, tipo: 'stats' | 'juegos' | 'logros'): void {
    if (this.cfgDragIdx === null || this.cfgDragIdx === targetIdx) return;
    const from = this.cfgDragIdx;
    this.cfgDragIdx = null;
    if (tipo === 'stats' && this.configExpDraft.orden) {
      const [m] = this.configExpDraft.orden.splice(from, 1);
      this.configExpDraft.orden.splice(targetIdx, 0, m);
    } else if (tipo === 'juegos' && this.configExpDraft.juegos_ids) {
      const [m] = this.configExpDraft.juegos_ids.splice(from, 1);
      this.configExpDraft.juegos_ids.splice(targetIdx, 0, m);
    } else if (tipo === 'logros' && this.configExpDraft.logros_ids) {
      const [m] = this.configExpDraft.logros_ids.splice(from, 1);
      this.configExpDraft.logros_ids.splice(targetIdx, 0, m);
    }
  }

  async guardarConfigExpositor(): Promise<void> {
    const lista = [...this.expositores()];
    if (this.configExpIdx < 0 || this.configExpIdx >= lista.length) return;
    lista[this.configExpIdx] = this.configExpDraft;
    this.modalConfigExpAbierto.set(false);
    await this.guardarExpositores(lista, 'Expositor actualizado');
  }

  // ==========================================================
  // AMIGOS Y SOLICITUDES
  // ==========================================================
  async cargarAmigos(silencioso = false): Promise<void> {
    try {
      const res = await this.api.getAmigos();
      this.amigos.set(res.amigos || []);
      this.solicitudesPendientes.set(res.solicitudes_pendientes || []);
    } catch (err: unknown) {
      if (!silencioso) {
        this.toast.mostrar(this.extraerError(err, 'Error al cargar amigos'), true);
      }
    }
  }

  async enviarSolicitudAmistad(): Promise<void> {
    const nick = this.amigoNicknameInput.trim().replace(/^@+/, '');
    if (!nick) return;
    try {
      const res = await this.api.solicitarAmistad(`@${nick}`);
      this.amigoNicknameInput = '';
      this.toast.mostrar(res.mensaje || 'Solicitud enviada');
      await this.cargarAmigos(true);
    } catch (err: unknown) {
      this.toast.mostrar(this.extraerError(err, 'No se pudo enviar la solicitud'), true);
    }
  }

  async responderSolicitud(solicitudId: number, accion: 'aceptar' | 'rechazar'): Promise<void> {
    try {
      const res = await this.api.responderAmistad(solicitudId, accion);
      this.toast.mostrar(res.mensaje || 'Solicitud procesada');
      await this.cargarAmigos(true);
    } catch (err: unknown) {
      this.toast.mostrar(this.extraerError(err, 'Error al responder solicitud'), true);
    }
  }

  abrirPerfilAmigo(amigoId: number): void {
    void this.router.navigate(['/perfil', amigoId]);
  }

  // ==========================================================
  // CUENTAS VINCULADAS
  // ==========================================================
  getCuenta(plat: string) {
    return this.cuentasData()?.cuentas.find((c) => c.plataforma === plat) || null;
  }

  async toggleSyncLogros(activa: boolean): Promise<void> {
    try {
      const p = await this.api.actualizarPerfil({ sync_logros_activa: activa });
      this.perfilPropio.set(p);
      this.toast.mostrar(
        activa
          ? 'Sincronización automática de logros activada'
          : 'Modo manual activado: sincronización de logros desactivada',
      );
    } catch (err: unknown) {
      this.toast.mostrar(this.extraerError(err, 'Error al cambiar sincronización'), true);
    }
  }

  async vincularSteam(): Promise<void> {
    if (!this.steamIdentificador.trim()) return;
    try {
      const data = await this.api.vincularCuenta('steam', this.steamIdentificador.trim());
      this.cuentasData.set(data);
      this.steamIdentificador = '';
      this.toast.mostrar('Cuenta de Steam vinculada');
    } catch (err: unknown) {
      this.toast.mostrar(this.extraerError(err, 'Error al vincular Steam'), true);
    }
  }

  async vincularPsn(): Promise<void> {
    if (!this.psnAceptaTerminos || !this.psnNpsso.trim()) return;
    try {
      const data = await this.api.vincularCuenta('psn', this.psnNpsso.trim());
      this.cuentasData.set(data);
      this.psnNpsso = '';
      this.psnAceptaTerminos = false;
      this.toast.mostrar('PlayStation Network vinculada');
    } catch (err: unknown) {
      this.toast.mostrar(this.extraerError(err, 'Error al vincular PSN'), true);
    }
  }

  async vincularXbox(): Promise<void> {
    try {
      const res = await this.api.iniciarOAuthXbox();
      if (res.auth_url) {
        window.location.href = res.auth_url;
      }
    } catch (err: unknown) {
      this.toast.mostrar(this.extraerError(err, 'Error al iniciar OAuth Xbox'), true);
    }
  }

  async desvincularCuenta(plat: string): Promise<void> {
    try {
      const data = await this.api.desvincularCuenta(plat);
      this.cuentasData.set(data);
      this.toast.mostrar(`Cuenta de ${plat.toUpperCase()} desvinculada`);
    } catch (err: unknown) {
      this.toast.mostrar(this.extraerError(err, 'Error al desvincular'), true);
    }
  }

  formatFecha(iso: string | null | undefined): string {
    if (!iso) return 'Pendiente';
    return new Date(iso).toLocaleString('es-ES');
  }

  @HostListener('document:click', ['$event'])
  onDocClick(event: MouseEvent): void {
    const target = event.target as HTMLElement;
    if (
      this.drawerAbierto() &&
      !target.closest('#profile-settings-drawer') &&
      !target.closest('#btn-perfil-ajustes')
    ) {
      this.cerrarDrawer();
    }
    if (!target.closest('#expositores-add-wrap')) {
      this.addExpMenuVisible.set(false);
    }
    if (!target.closest('#expositor-item-menu') && !target.closest('.btn-expositor-dots')) {
      this.expItemMenuVisible.set(false);
    }
    if (!target.closest('.friends-bell-wrapper')) {
      this.campanaAbierta.set(false);
    }
  }

  @HostListener('document:keydown.escape')
  onEscape(): void {
    this.cerrarDrawer();
    this.addExpMenuVisible.set(false);
    this.expItemMenuVisible.set(false);
    this.campanaAbierta.set(false);
    this.modalInsigniasAbierto.set(false);
    this.modalConfigExpAbierto.set(false);
    this.modalRecorteAbierto.set(false);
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
