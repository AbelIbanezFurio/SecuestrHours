import { Component, inject } from '@angular/core';
import { Router } from '@angular/router';
import { AuthStateService } from '../../services/auth-state.service';

@Component({
  selector: 'app-biblioteca-placeholder',
  standalone: true,
  template: `
    <div class="app-container" style="padding-top: 2rem;">
      <header class="main-header">
        <div class="header-brand">
          <div class="brand-icon">
            <img src="/SecuestrHours-Icon.svg" alt="SecuestrHours Logo" width="30" height="30" />
          </div>
          <div>
            <h1>Secuestr<span class="gradient-text">Hours</span></h1>
          </div>
        </div>
        <div class="header-right" style="display:flex; align-items:center; gap:0.75rem;">
          <span style="color: var(--accent-cyan); font-family: 'JetBrains Mono', monospace; font-weight:700;">
            {{ auth.perfil()?.nickname }}
          </span>
          <button type="button" class="btn btn-secondary btn-sm" (click)="salir()">Cerrar Sesión</button>
        </div>
      </header>

      <div class="card" style="padding: 2rem; text-align: center; background: var(--bg-card); border: 1px solid var(--border); border-radius: var(--radius-lg);">
        <h2 style="margin: 0 0 0.5rem 0;">Fase 1 Angular · Sesión iniciada correctamente</h2>
        <p style="color: var(--text-dim); margin: 0;">
          Base Angular, proxy HTTPS hacia Django, AuthGuard y pantalla de acceso migrados. En la Fase 2 montaremos aquí la Biblioteca completa.
        </p>
      </div>
    </div>
  `,
})
export class BibliotecaPlaceholderComponent {
  readonly auth = inject(AuthStateService);
  private readonly router = inject(Router);

  async salir(): Promise<void> {
    await this.auth.cerrarSesion();
    await this.router.navigateByUrl('/login');
  }
}
