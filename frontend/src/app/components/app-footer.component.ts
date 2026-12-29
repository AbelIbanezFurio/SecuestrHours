import { Component } from '@angular/core';

@Component({
  selector: 'app-footer',
  standalone: true,
  template: `
    <footer class="main-footer">
      <div class="footer-content">
        <div class="footer-brand-col">
          <div class="footer-title-row">
            <img src="/SecuestrHours-Icon.svg" alt="SecuestrHours" width="22" height="22" />
            <span class="footer-app-name">Secuestr<span class="gradient-text">Hours</span></span>
            <span class="footer-version-badge">v1.0</span>
          </div>
          <p class="footer-desc">
            SecuestrHours, proyecto personal de un estudiante de ciclos formativos de grado superior en desarrollo de aplicaciones web.
          </p>
        </div>

        <div class="footer-meta-col">
          <div class="footer-meta-row">
            <span>&copy; 2026 <strong>Abel Ibáñez Furió</strong></span>
            <span class="footer-sep">&middot;</span>
            <a href="mailto:abel.ibanez.furio@gmail.com" class="footer-link">abel.ibanez.furio&#64;gmail.com</a>
          </div>
          <div class="footer-meta-row footer-igdb-note">
            <span>
              Datos, portadas y logros proporcionados por
              <a href="https://www.igdb.com/" target="_blank" rel="noopener noreferrer" class="footer-link">IGDB</a>,
              <a href="https://store.steampowered.com/" target="_blank" rel="noopener noreferrer" class="footer-link">Steam Store &amp; Web API</a>,
              <a href="https://rawg.io/" target="_blank" rel="noopener noreferrer" class="footer-link">RAWG.io</a>,
              PlayStation Network y Xbox Live
            </span>
          </div>
        </div>
      </div>

      <div class="footer-dev-band">
        <div class="footer-dev-logo-col">
          <span class="footer-dev-label">Desarrollado por</span>
          <img src="/AvangardInteractive-Logo.png" alt="Avangard Interactive" class="footer-dev-logo" />
        </div>
        <div class="footer-dev-info-col">
          <div class="footer-dev-info-line">
            <strong>Sede:</strong> C. Profesor Manuel Broseta, 46119 Náquera (Valencia)
          </div>
          <div class="footer-dev-info-line">
            <strong>Fundación:</strong> Octubre de 2026
            <span class="footer-sep">&middot;</span>
            <strong>Tel.:</strong> <a href="tel:+34623043570" class="footer-link">623 043 570</a>
          </div>
          <div class="footer-dev-info-line">
            <strong>Contacto:</strong> <a href="mailto:avangardinteractive@gmail.com" class="footer-link">avangardinteractive&#64;gmail.com</a>
          </div>
        </div>
      </div>
    </footer>
  `,
})
export class AppFooterComponent {}
