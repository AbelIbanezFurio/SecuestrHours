import { Component } from '@angular/core';

let nextUid = 0;

@Component({
  selector: 'app-platinum-sticker',
  standalone: true,
  template: `
    <svg viewBox="0 0 72 84" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
      <defs>
        <linearGradient [attr.id]="borderGrad" x1="0%" y1="0%" x2="100%" y2="100%">
          <stop offset="0%" stop-color="#22d3ee" />
          <stop offset="50%" stop-color="#818cf8" />
          <stop offset="100%" stop-color="#e879f9" />
        </linearGradient>
        <linearGradient [attr.id]="fillGrad" x1="0%" y1="0%" x2="100%" y2="100%">
          <stop offset="0%" stop-color="#164e63" />
          <stop offset="55%" stop-color="#2e2a72" />
          <stop offset="100%" stop-color="#4c1d95" />
        </linearGradient>
        <linearGradient [attr.id]="ribbonFillGrad" x1="0%" y1="0%" x2="0%" y2="100%">
          <stop offset="0%" stop-color="#252360" />
          <stop offset="100%" stop-color="#15435e" />
        </linearGradient>
        <linearGradient [attr.id]="silverGrad" x1="0%" y1="0%" x2="0%" y2="100%">
          <stop offset="0%" stop-color="#ffffff" />
          <stop offset="30%" stop-color="#e2e8f0" />
          <stop offset="52%" stop-color="#94a3b8" />
          <stop offset="72%" stop-color="#f8fafc" />
          <stop offset="100%" stop-color="#64748b" />
        </linearGradient>
        <linearGradient [attr.id]="innerShine" x1="0%" y1="0%" x2="0%" y2="100%">
          <stop offset="0%" stop-color="rgba(255,255,255,0.22)" />
          <stop offset="50%" stop-color="rgba(255,255,255,0)" />
        </linearGradient>
      </defs>

      <g [attr.stroke]="'url(#' + borderGrad + ')'" stroke-width="6.5" stroke-linejoin="round" stroke-linecap="round" fill="none">
        <path d="M26 48 L12 78 L23 70 L31 79 L36 52 Z" />
        <path d="M46 48 L60 78 L49 70 L41 79 L36 52 Z" />
        <circle cx="36" cy="31" r="24" />
      </g>

      <path d="M26 48 L12 78 L23 70 L31 79 L36 52 Z" [attr.fill]="'url(#' + ribbonFillGrad + ')'" />
      <path d="M46 48 L60 78 L49 70 L41 79 L36 52 Z" [attr.fill]="'url(#' + ribbonFillGrad + ')'" />
      <circle cx="36" cy="31" r="24" [attr.fill]="'url(#' + fillGrad + ')'" />

      <circle cx="36" cy="31" r="22.5" [attr.fill]="'url(#' + innerShine + ')'" />
      <circle cx="36" cy="31" r="19.5" fill="none" stroke="rgba(255,255,255,0.14)" stroke-width="1" />

      <text x="36" y="36.5" text-anchor="middle" fill="rgba(0,0,0,0.55)" font-family="Plus Jakarta Sans, sans-serif" font-weight="800" font-size="14.8" letter-spacing="-0.4" dx="0" dy="1">100%</text>
      <text x="36" y="36.5" text-anchor="middle" [attr.fill]="'url(#' + silverGrad + ')'" font-family="Plus Jakarta Sans, sans-serif" font-weight="800" font-size="14.8" letter-spacing="-0.4">100%</text>
    </svg>
  `,
})
export class PlatinumStickerComponent {
  private readonly uid = ++nextUid;
  readonly borderGrad = `platBorder_${this.uid}`;
  readonly fillGrad = `platFill_${this.uid}`;
  readonly ribbonFillGrad = `platRibFill_${this.uid}`;
  readonly silverGrad = `platSilver_${this.uid}`;
  readonly innerShine = `platShine_${this.uid}`;
}
