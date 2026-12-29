-- ==========================================================
-- SECUESTRHOURS - ESQUEMA DE BASE DE DATOS (MySQL)
-- Proyecto para DAW (Desarrollo de Aplicaciones Web)
-- Soporta tramos de horas asignados a una o varias plataformas
-- ==========================================================

DROP DATABASE IF EXISTS tracker_videojuegos;
CREATE DATABASE tracker_videojuegos 
    CHARACTER SET utf8mb4 
    COLLATE utf8mb4_unicode_ci;

USE tracker_videojuegos;

-- ----------------------------------------------------------
-- 1. TABLA: plataformas
-- Almacena las consolas y tiendas digitales (Steam, PS5, etc.)
-- ----------------------------------------------------------
CREATE TABLE plataformas (
    id INT AUTO_INCREMENT PRIMARY KEY,
    nombre VARCHAR(100) NOT NULL,
    abreviatura VARCHAR(20) NOT NULL,
    marca ENUM('PlayStation', 'Xbox', 'Nintendo', 'Sega', 'PC') NOT NULL,
    creado_en TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_plataforma_abrev UNIQUE (abreviatura)
) ENGINE=InnoDB;

-- ----------------------------------------------------------
-- 2. TABLA: juegos
-- Catálogo de videojuegos
-- ----------------------------------------------------------
CREATE TABLE juegos (
    id INT AUTO_INCREMENT PRIMARY KEY,
    titulo VARCHAR(150) NOT NULL,
    portada_url VARCHAR(255) NULL,
    creado_en TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_juego_titulo UNIQUE (titulo)
) ENGINE=InnoDB;

-- ----------------------------------------------------------
-- 3. TABLA: juegos_plataformas (Tramos de horas del juego)
-- Representa un tramo o bloque de horas asociado a un juego
-- ----------------------------------------------------------
CREATE TABLE juegos_plataformas (
    id INT AUTO_INCREMENT PRIMARY KEY,
    juego_id INT NOT NULL,
    creado_en TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_jp_juego FOREIGN KEY (juego_id) 
        REFERENCES juegos(id) ON DELETE CASCADE
) ENGINE=InnoDB;

-- ----------------------------------------------------------
-- 3b. TABLA INTERMEDIA: tramos_plataformas
-- Relación muchos a muchos: un tramo de horas puede pertenecer
-- a múltiples plataformas simultáneamente (ej: PS4 y PS5 compartidas)
-- ----------------------------------------------------------
CREATE TABLE tramos_plataformas (
    id INT AUTO_INCREMENT PRIMARY KEY,
    juego_plataforma_id INT NOT NULL,
    plataforma_id INT NOT NULL,
    CONSTRAINT fk_tp_juego_plataforma FOREIGN KEY (juego_plataforma_id)
        REFERENCES juegos_plataformas(id) ON DELETE CASCADE,
    CONSTRAINT fk_tp_plataforma FOREIGN KEY (plataforma_id)
        REFERENCES plataformas(id) ON DELETE CASCADE,
    CONSTRAINT uq_tramo_plataforma UNIQUE (juego_plataforma_id, plataforma_id)
) ENGINE=InnoDB;

-- ----------------------------------------------------------
-- 4. TABLA: desglose_horas
-- Registra horas por tramo (mundos, campañas, partidas, etc.)
-- ----------------------------------------------------------
CREATE TABLE desglose_horas (
    id INT AUTO_INCREMENT PRIMARY KEY,
    juego_plataforma_id INT NOT NULL,
    concepto VARCHAR(100) NOT NULL DEFAULT 'General',
    horas DECIMAL(7, 2) NOT NULL DEFAULT 0.00,
    notas TEXT NULL,
    actualizado_en TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_dh_juego_plataforma FOREIGN KEY (juego_plataforma_id) 
        REFERENCES juegos_plataformas(id) ON DELETE CASCADE
) ENGINE=InnoDB;

-- ----------------------------------------------------------
-- 5. VISTA: v_resumen_horas
-- Cálculo de horas acumuladas por juego y plataforma
-- ----------------------------------------------------------
CREATE OR REPLACE VIEW v_resumen_horas AS
SELECT 
    j.id AS juego_id,
    j.titulo AS juego,
    p.id AS plataforma_id,
    p.nombre AS plataforma,
    p.abreviatura,
    p.marca,
    COALESCE(SUM(dh.horas), 0) AS total_horas
FROM juegos j
JOIN juegos_plataformas jp ON j.id = jp.juego_id
JOIN tramos_plataformas tp ON jp.id = tp.juego_plataforma_id
JOIN plataformas p ON tp.plataforma_id = p.id
LEFT JOIN desglose_horas dh ON jp.id = dh.juego_plataforma_id
GROUP BY j.id, j.titulo, p.id, p.nombre, p.abreviatura, p.marca;
