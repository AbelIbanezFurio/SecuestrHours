import { inject } from '@angular/core';
import { CanActivateFn, Router } from '@angular/router';
import { AuthStateService } from '../services/auth-state.service';

export const authGuard: CanActivateFn = async () => {
  const auth = inject(AuthStateService);
  const router = inject(Router);
  const ok = await auth.asegurarInicializado();
  return ok ? true : router.createUrlTree(['/login']);
};

export const guestGuard: CanActivateFn = async () => {
  const auth = inject(AuthStateService);
  const router = inject(Router);
  const ok = await auth.asegurarInicializado();
  return ok ? router.createUrlTree(['/juegos']) : true;
};
