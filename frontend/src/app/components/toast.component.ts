import { Component, inject } from '@angular/core';
import { ToastService } from '../services/toast.service';

@Component({
  selector: 'app-toast',
  standalone: true,
  template: `
    <div
      class="toast"
      [class.show]="toast.visible()"
      [style.border-color]="toast.esError() ? '#f43f5e' : 'var(--accent-cyan)'"
    >
      {{ toast.mensaje() }}
    </div>
  `,
})
export class ToastComponent {
  readonly toast = inject(ToastService);
}
