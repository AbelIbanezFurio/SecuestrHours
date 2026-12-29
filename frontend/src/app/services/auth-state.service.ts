import { Injectable, inject, signal, computed } from '@angular/core';
import { ApiService, Perfil } from './api.service';

@Injectable({ providedIn: 'root' })
export class AuthStateService {
  private readonly api = inject(ApiService);

  readonly perfil = signal<Perfil | null>(null);
  readonly inicializado = signal(false);
  readonly autenticado = computed(() => this.perfil() !== null);

  async asegurarInicializado(): Promise<boolean> {
    if (this.inicializado()) {
      return this.autenticado();
    }
    try {
      const res = await this.api.authStatus();
      this.perfil.set(res.authenticated && res.perfil ? res.perfil : null);
    } catch {
      this.perfil.set(null);
    } finally {
      this.inicializado.set(true);
    }
    return this.autenticado();
  }

  establecerSesion(perfil: Perfil): void {
    this.perfil.set(perfil);
    this.inicializado.set(true);
  }

  async cerrarSesion(): Promise<void> {
    try {
      await this.api.logout();
    } finally {
      this.perfil.set(null);
    }
  }
}
