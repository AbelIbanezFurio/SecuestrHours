import { Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Router } from '@angular/router';
import { HttpErrorResponse } from '@angular/common/http';
import { ApiService } from '../../services/api.service';
import { AuthStateService } from '../../services/auth-state.service';

type AuthModo = 'login' | 'registro' | 'recuperar-solicitar' | 'recuperar-confirmar';

@Component({
  selector: 'app-auth',
  standalone: true,
  imports: [FormsModule],
  templateUrl: './auth.component.html',
})
export class AuthComponent {
  private readonly api = inject(ApiService);
  private readonly authState = inject(AuthStateService);
  private readonly router = inject(Router);

  readonly modo = signal<AuthModo>('login');
  readonly alerta = signal<{ texto: string; exito: boolean } | null>(null);
  readonly cargando = signal(false);

  // Login
  loginIdentifier = '';
  loginPassword = '';
  loginRecordar = true;
  showLoginPass = false;

  // Registro
  regNickname = '';
  regEmail = '';
  regPassword = '';
  regPasswordConfirm = '';
  regRecordar = true;
  showRegPass = false;
  showRegConfirm = false;
  readonly nickEstado = signal<'idle' | 'checking' | 'ok' | 'taken'>('idle');
  readonly nickHint = signal('');
  private nickTimer: ReturnType<typeof setTimeout> | null = null;

  // Recuperación
  recupIdentifier = '';
  resetCodigo = '';
  resetNewPassword = '';
  resetConfirmPassword = '';
  showResetPass = false;
  showResetConfirm = false;

  cambiarModo(nuevo: AuthModo): void {
    this.modo.set(nuevo);
    this.alerta.set(null);
  }

  private extraerError(err: unknown, fallback: string): string {
    if (err instanceof HttpErrorResponse) {
      const body = err.error;
      if (body && typeof body === 'object') {
        if (typeof body.error === 'string') return body.error;
        if (typeof body.detail === 'string') return body.detail;
      }
    }
    return fallback;
  }

  onNicknameInput(val: string): void {
    this.regNickname = val;
    if (this.nickTimer) clearTimeout(this.nickTimer);
    const clean = val.trim().replace(/^@+/, '');
    if (clean.length < 3) {
      this.nickEstado.set('idle');
      this.nickHint.set(clean.length > 0 ? 'Mínimo 3 caracteres.' : '');
      return;
    }
    this.nickEstado.set('checking');
    this.nickTimer = setTimeout(async () => {
      try {
        const res = await this.api.checkNickname(`@${clean}`);
        this.nickEstado.set(res.disponible ? 'ok' : 'taken');
        this.nickHint.set(res.mensaje);
      } catch {
        this.nickEstado.set('idle');
        this.nickHint.set('');
      }
    }, 320);
  }

  async submitLogin(): Promise<void> {
    this.alerta.set(null);
    this.cargando.set(true);
    try {
      const res = await this.api.login(
        this.loginIdentifier.trim(),
        this.loginPassword,
        this.loginRecordar,
      );
      this.authState.establecerSesion(res.perfil);
      await this.router.navigateByUrl('/juegos');
    } catch (err) {
      this.alerta.set({
        texto: this.extraerError(err, 'Credenciales incorrectas.'),
        exito: false,
      });
    } finally {
      this.cargando.set(false);
    }
  }

  async submitRegistro(): Promise<void> {
    this.alerta.set(null);
    if (this.regPassword !== this.regPasswordConfirm) {
      this.alerta.set({ texto: 'Las contraseñas no coinciden.', exito: false });
      return;
    }
    this.cargando.set(true);
    try {
      const res = await this.api.registro(
        this.regNickname.trim(),
        this.regEmail.trim(),
        this.regPassword,
        this.regRecordar,
      );
      this.authState.establecerSesion(res.perfil);
      await this.router.navigateByUrl('/juegos');
    } catch (err) {
      this.alerta.set({
        texto: this.extraerError(err, 'No se pudo completar el registro.'),
        exito: false,
      });
    } finally {
      this.cargando.set(false);
    }
  }

  async submitSolicitarRecuperacion(): Promise<void> {
    this.alerta.set(null);
    const id = this.recupIdentifier.trim();
    if (!id) return;
    this.cargando.set(true);
    try {
      const res = await this.api.solicitarRecuperacion(id);
      this.resetCodigo = '';
      this.modo.set('recuperar-confirmar');
      if (res.es_modo_local && res.codigo_dev) {
        this.alerta.set({
          texto: `Código de seguridad: ${res.codigo_dev} (Modo local sin SMTP configurado).`,
          exito: true,
        });
      } else {
        this.alerta.set({
          texto: `Se ha enviado un código de 6 dígitos a ${res.email_enmascarado}. Válido durante 15 minutos.`,
          exito: true,
        });
      }
    } catch (err) {
      this.alerta.set({
        texto: this.extraerError(err, 'Error al solicitar el código.'),
        exito: false,
      });
    } finally {
      this.cargando.set(false);
    }
  }

  onCodigoInput(val: string): void {
    this.resetCodigo = val.replace(/[^0-9]/g, '').slice(0, 6);
  }

  async submitConfirmarRecuperacion(): Promise<void> {
    this.alerta.set(null);
    if (this.resetCodigo.length !== 6) {
      this.alerta.set({ texto: 'El código debe tener exactamente 6 dígitos numéricos.', exito: false });
      return;
    }
    if (this.resetNewPassword !== this.resetConfirmPassword) {
      this.alerta.set({ texto: 'Las nuevas contraseñas no coinciden.', exito: false });
      return;
    }
    this.cargando.set(true);
    try {
      const res = await this.api.confirmarRecuperacion(
        this.recupIdentifier.trim(),
        this.resetCodigo,
        this.resetNewPassword,
        this.resetConfirmPassword,
      );
      this.authState.establecerSesion(res.perfil);
      await this.router.navigateByUrl('/juegos');
    } catch (err) {
      this.alerta.set({
        texto: this.extraerError(err, 'Código inválido o caducado.'),
        exito: false,
      });
    } finally {
      this.cargando.set(false);
    }
  }
}
