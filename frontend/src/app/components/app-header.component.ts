import { Component, computed, inject } from '@angular/core';
import { Router } from '@angular/router';
import { AuthStateService } from '../services/auth-state.service';

@Component({
  selector: 'app-header',
  standalone: true,
  template: `
    <header class="main-header">
      <div
        class="header-brand"
        style="cursor: pointer;"
        title="Ir al Catálogo de Juegos"
        (click)="irABiblioteca()"
      >
        <div class="brand-icon">
          <img src="/SecuestrHours-Icon.svg" alt="SecuestrHours Logo" width="30" height="30" />
        </div>
        <div>
          <h1>Secuestr<span class="gradient-text">Hours</span></h1>
        </div>
      </div>

      <div class="header-right" style="display: flex; align-items: center; gap: 0.75rem;">
        <button
          type="button"
          class="btn-profile-circular"
          title="Ver mi perfil de usuario"
          aria-label="Perfil de usuario"
          (click)="irAPerfil()"
          style="width: 48px; height: 48px; min-width: 48px; min-height: 48px; max-width: 48px; max-height: 48px; border-radius: 50% !important; overflow: hidden !important; padding: 0 !important; margin: 0; border: 2px solid #818cf8 !important; background: #0f172a !important; display: flex !important; align-items: center !important; justify-content: center !important; cursor: pointer; flex-shrink: 0 !important; box-shadow: 0 0 14px rgba(129, 140, 248, 0.4) !important; outline: none !important;"
        >
          <img
            class="avatar-circle-sm"
            [src]="avatarUrl()"
            alt="Avatar"
            width="48"
            height="48"
            [style.image-rendering]="esUpload() ? 'auto' : 'pixelated'"
            style="width: 48px !important; height: 48px !important; max-width: 48px !important; max-height: 48px !important; border-radius: 50% !important; object-fit: cover !important; display: block !important; border: none !important; outline: none !important;"
          />
        </button>
      </div>
    </header>
  `,
})
export class AppHeaderComponent {
  private readonly auth = inject(AuthStateService);
  private readonly router = inject(Router);

  readonly avatarUrl = computed(() => {
    const p = this.auth.perfil();
    return p?.foto_url || '/static/avatars/avatar_default.png';
  });

  readonly esUpload = computed(() => this.avatarUrl().includes('/static/uploads/'));

  irABiblioteca(): void {
    this.router.navigateByUrl('/juegos');
  }

  irAPerfil(): void {
    this.router.navigateByUrl('/perfil');
  }
}
