import { Routes } from '@angular/router';
import { authGuard, guestGuard } from './guards/auth.guard';

export const routes: Routes = [
  {
    path: 'login',
    loadComponent: () => import('./pages/auth/auth.component').then((m) => m.AuthComponent),
    canActivate: [guestGuard],
  },
  {
    path: 'juegos',
    loadComponent: () =>
      import('./pages/biblioteca/biblioteca.component').then((m) => m.BibliotecaComponent),
    canActivate: [authGuard],
  },
  {
    path: 'juegos/:id',
    loadComponent: () =>
      import('./pages/juego-detalle/juego-detalle.component').then((m) => m.JuegoDetalleComponent),
    canActivate: [authGuard],
  },
  {
    path: 'perfil',
    loadComponent: () => import('./pages/perfil/perfil.component').then((m) => m.PerfilComponent),
    canActivate: [authGuard],
  },
  {
    path: 'perfil/:id',
    loadComponent: () => import('./pages/perfil/perfil.component').then((m) => m.PerfilComponent),
    canActivate: [authGuard],
  },
  { path: '', redirectTo: 'juegos', pathMatch: 'full' },
  { path: '**', redirectTo: 'juegos' },
];
