-- ==========================================================
-- GESTOR DE VIDEOJUEGOS - DATOS INICIALES (SEED DATA)
-- Consolas y tiendas digitales por marca
-- ==========================================================

USE tracker_videojuegos;

INSERT INTO plataformas (nombre, abreviatura, marca) VALUES
-- PlayStation (Sony)
('PlayStation 1', 'PS1', 'PlayStation'),
('PlayStation 2', 'PS2', 'PlayStation'),
('PlayStation 3', 'PS3', 'PlayStation'),
('PlayStation 4', 'PS4', 'PlayStation'),
('PlayStation 5', 'PS5', 'PlayStation'),
('PlayStation Portable', 'PSP', 'PlayStation'),
('PlayStation Vita', 'PSV', 'PlayStation'),
('PlayStation VR', 'PSVR', 'PlayStation'),
('PlayStation VR2', 'PSVR2', 'PlayStation'),

-- Xbox (Microsoft)
('Xbox', 'XB', 'Xbox'),
('Xbox 360', 'X360', 'Xbox'),
('Xbox One', 'XONE', 'Xbox'),
('Xbox Series X', 'XSX', 'Xbox'),
('Xbox Series S', 'XSS', 'Xbox'),
('Xbox Cloud Gaming', 'xCloud', 'Xbox'),

-- Nintendo
('Nintendo Entertainment System', 'NES', 'Nintendo'),
('Super Nintendo Entertainment System', 'SNES', 'Nintendo'),
('Nintendo 64', 'N64', 'Nintendo'),
('Nintendo GameCube', 'NGC', 'Nintendo'),
('Nintendo Wii', 'Wii', 'Nintendo'),
('Nintendo Wii U', 'WiiU', 'Nintendo'),
('Nintendo Switch', 'NSW', 'Nintendo'),
('Nintendo Switch 2', 'NS2', 'Nintendo'),
('Game Boy', 'GB', 'Nintendo'),
('Game Boy Color', 'GBC', 'Nintendo'),
('Game Boy Advance', 'GBA', 'Nintendo'),
('Nintendo DS', 'NDS', 'Nintendo'),
('Nintendo 3DS', '3DS', 'Nintendo'),

-- Sega
('Master System', 'SMS', 'Sega'),
('Mega Drive', 'SMD', 'Sega'),
('Game Gear', 'GG', 'Sega'),
('Sega CD', 'SCD', 'Sega'),
('Sega 32X', '32X', 'Sega'),
('Sega Saturn', 'SAT', 'Sega'),
('Sega Dreamcast', 'DC', 'Sega'),

-- PC (Tiendas digitales y lanzadores)
('Steam', 'STM', 'PC'),
('Epic Games Store', 'EGS', 'PC'),
('GOG', 'GOG', 'PC'),
('Battle.net', 'BNET', 'PC'),
('EA App', 'EA', 'PC'),
('Ubisoft Connect', 'UBI', 'PC'),
('Xbox App PC', 'XGP', 'PC'),
('Rockstar Games Launcher', 'RGL', 'PC'),
('Riot Client', 'RIOT', 'PC'),
('Itch.io', 'ITCH', 'PC'),
('Launcher Propio / Emuladores', 'PC-IND', 'PC');
