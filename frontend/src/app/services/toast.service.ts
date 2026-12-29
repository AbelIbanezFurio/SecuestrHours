import { Injectable, signal } from '@angular/core';

@Injectable({ providedIn: 'root' })
export class ToastService {
  readonly mensaje = signal('');
  readonly visible = signal(false);
  readonly esError = signal(false);
  private timer: ReturnType<typeof setTimeout> | null = null;

  mostrar(texto: string, error = false): void {
    this.mensaje.set(texto);
    this.esError.set(error);
    this.visible.set(true);
    if (this.timer) clearTimeout(this.timer);
    this.timer = setTimeout(() => {
      this.visible.set(false);
    }, 3200);
  }
}
