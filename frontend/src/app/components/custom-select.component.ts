import {
  ChangeDetectionStrategy,
  Component,
  ElementRef,
  HostListener,
  ViewChild,
  computed,
  inject,
  input,
  output,
  signal,
} from '@angular/core';

export interface SelectOption<T = string | number> {
  value: T;
  label: string;
}

@Component({
  selector: 'app-custom-select',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <div class="sh-select" [class.is-open]="abierto()" [class.is-compact]="compact()">
      <button
        #triggerBtn
        type="button"
        class="sh-select-trigger"
        [attr.id]="inputId() || null"
        [attr.aria-expanded]="abierto()"
        (click)="toggle($event)"
      >
        <span class="sh-select-value">{{ selectedLabel() }}</span>
        <svg
          class="sh-select-chevron"
          width="14"
          height="14"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          stroke-width="2.2"
          stroke-linecap="round"
          stroke-linejoin="round"
        >
          <polyline points="6 9 12 15 18 9"></polyline>
        </svg>
      </button>

      @if (abierto()) {
        <div
          class="sh-select-menu"
          role="listbox"
          [class.open-up]="openUp()"
        >
          @for (opt of options(); track opt.value) {
            <button
              type="button"
              class="sh-select-option"
              role="option"
              [class.is-selected]="opt.value === value()"
              [attr.aria-selected]="opt.value === value()"
              (click)="seleccionar(opt.value, $event)"
            >
              <span>{{ opt.label }}</span>
              @if (opt.value === value()) {
                <svg
                  width="13"
                  height="13"
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  stroke-width="2.5"
                  stroke-linecap="round"
                  stroke-linejoin="round"
                >
                  <polyline points="20 6 9 17 4 12"></polyline>
                </svg>
              }
            </button>
          }
        </div>
      }
    </div>
  `,
})
export class CustomSelectComponent<T = string | number> {
  private readonly host = inject(ElementRef<HTMLElement>);

  @ViewChild('triggerBtn') triggerBtn?: ElementRef<HTMLButtonElement>;

  readonly options = input.required<SelectOption<T>[]>();
  readonly value = input.required<T>();
  readonly inputId = input<string>('');
  readonly compact = input<boolean>(false);
  readonly valueChange = output<T>();

  readonly abierto = signal(false);
  readonly openUp = signal(false);

  readonly selectedLabel = computed(() => {
    const val = this.value();
    const found = this.options().find((o) => o.value === val);
    return found ? found.label : String(val ?? '');
  });

  toggle(event: MouseEvent): void {
    event.stopPropagation();
    const next = !this.abierto();
    if (next) {
      const btn = this.triggerBtn?.nativeElement;
      if (btn) {
        const rect = btn.getBoundingClientRect();
        const estHeight = Math.min(260, this.options().length * 36 + 16);
        const spaceBelow = window.innerHeight - rect.bottom - 12;
        this.openUp.set(spaceBelow < estHeight && rect.top > estHeight);
      }
    }
    this.abierto.set(next);
  }

  seleccionar(val: T, event: MouseEvent): void {
    event.stopPropagation();
    this.abierto.set(false);
    if (val !== this.value()) {
      this.valueChange.emit(val);
    }
  }

  @HostListener('document:click', ['$event'])
  onDocClick(event: MouseEvent): void {
    if (this.abierto() && !this.host.nativeElement.contains(event.target as Node)) {
      this.abierto.set(false);
    }
  }

  @HostListener('document:keydown.escape')
  onEscape(): void {
    if (this.abierto()) this.abierto.set(false);
  }
}
