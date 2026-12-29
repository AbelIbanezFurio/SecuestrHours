from django.db import models
from django.contrib.auth.models import User

class Plataforma(models.Model):
    MARCAS = [
        ('PlayStation', 'PlayStation'),
        ('Xbox', 'Xbox'),
        ('Nintendo', 'Nintendo'),
        ('Sega', 'Sega'),
        ('PC', 'PC'),
    ]

    nombre = models.CharField(max_length=100)
    abreviatura = models.CharField(max_length=20, unique=True)
    marca = models.CharField(max_length=50, choices=MARCAS)
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'plataformas'
        ordering = ['marca', 'nombre']
        verbose_name = 'Plataforma'
        verbose_name_plural = 'Plataformas'

    def __str__(self):
        return f"{self.nombre} ({self.abreviatura})"


class Juego(models.Model):
    perfil = models.ForeignKey('Perfil', on_delete=models.CASCADE, related_name='juegos', null=True, blank=True)
    titulo = models.CharField(max_length=150)
    portada_url = models.CharField(max_length=255, blank=True, null=True)
    anclado = models.BooleanField(default=False)
    anclado_en = models.DateTimeField(null=True, blank=True)
    descripcion = models.TextField(blank=True, default='')
    generos = models.CharField(max_length=255, blank=True, default='')
    desarrolladora = models.CharField(max_length=255, blank=True, default='')
    fecha_lanzamiento = models.CharField(max_length=50, blank=True, default='')
    igdb_id = models.IntegerField(null=True, blank=True)
    steam_app_id = models.IntegerField(null=True, blank=True)
    rawg_id = models.IntegerField(null=True, blank=True)
    metadata_actualizada_en = models.DateTimeField(null=True, blank=True)
    logros_actualizados_en = models.DateTimeField(null=True, blank=True)
    media_excluidas = models.JSONField(default=list, blank=True)
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'juegos'
        ordering = ['titulo']
        verbose_name = 'Juego'
        verbose_name_plural = 'Juegos'
        constraints = [
            models.UniqueConstraint(fields=['perfil', 'titulo'], name='unique_juego_por_perfil')
        ]

    def __str__(self):
        return self.titulo

    @property
    def total_horas(self):
        total = 0.0
        for jp in self.plataformas_asociadas.all():
            total += float(jp.subtotal_horas)
        return round(total, 2)


class JuegoPlataforma(models.Model):
    juego = models.ForeignKey(Juego, on_delete=models.CASCADE, related_name='plataformas_asociadas')
    # Mantenemos plataforma como opcional por compatibilidad
    plataforma = models.ForeignKey(Plataforma, on_delete=models.SET_NULL, null=True, blank=True, related_name='juegos_asociados')
    # Nueva relación muchos a muchos: permite que un mismo tramo de horas pertenezca a varias plataformas
    plataformas = models.ManyToManyField(Plataforma, related_name='bloques_juegos', blank=True)
    # Plataformas en las que el usuario ha completado el 100% / platino de este juego
    plataformas_platinadas = models.ManyToManyField(Plataforma, related_name='platinos_juegos', blank=True)
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'juegos_plataformas'
        verbose_name = 'Tramo de Horas en Plataforma(s)'
        verbose_name_plural = 'Tramos de Horas en Plataforma(s)'

    def __str__(self):
        plats = ", ".join([p.abreviatura for p in self.lista_plataformas]) or "Sin plataforma"
        return f"{self.juego.titulo} - {plats}"

    @property
    def lista_plataformas(self):
        plats = list(self.plataformas.all())
        if not plats and self.plataforma:
            return [self.plataforma]
        return plats

    @property
    def subtotal_horas(self):
        total = sum(d.horas for d in self.desgloses.all())
        return round(float(total), 2)


class GrupoDesglose(models.Model):
    juego_plataforma = models.ForeignKey(JuegoPlataforma, on_delete=models.CASCADE, related_name='grupos')
    nombre = models.CharField(max_length=100)
    colapsado = models.BooleanField(default=True)
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'grupos_desglose'
        ordering = ['creado_en', 'id']
        verbose_name = 'Contenedor de Horas'
        verbose_name_plural = 'Contenedores de Horas'

    def __str__(self):
        return f"{self.juego_plataforma} - {self.nombre}"

    @property
    def total_horas(self):
        total = sum(d.horas for d in self.desgloses.all())
        return round(float(total), 2)


class DesgloseHoras(models.Model):
    juego_plataforma = models.ForeignKey(JuegoPlataforma, on_delete=models.CASCADE, related_name='desgloses')
    grupo = models.ForeignKey(GrupoDesglose, on_delete=models.SET_NULL, null=True, blank=True, related_name='desgloses')
    concepto = models.CharField(max_length=100, default='General')
    horas = models.DecimalField(max_digits=7, decimal_places=2, default=0.00)
    notas = models.TextField(blank=True, null=True)
    actualizado_en = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'desglose_horas'
        ordering = ['-horas']
        verbose_name = 'Desglose de Horas'
        verbose_name_plural = 'Desgloses de Horas'

    def __str__(self):
        return f"{self.juego_plataforma}: {self.concepto} ({self.horas} h)"


class Perfil(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='perfil')
    nickname = models.CharField(max_length=50, unique=True)
    nombre_real = models.CharField(max_length=150, blank=True, default='')
    biografia = models.TextField(blank=True, default='')
    fecha_nacimiento = models.DateField(null=True, blank=True)
    direccion = models.CharField(max_length=255, blank=True, default='')
    avatar_seed = models.CharField(max_length=50, blank=True, default='')
    foto_url = models.CharField(max_length=255, blank=True, default='')
    avatar_historial = models.JSONField(default=list, blank=True)
    banner_url = models.CharField(max_length=255, blank=True, default='')
    fondo_url = models.CharField(max_length=255, blank=True, default='')
    expositores_json = models.JSONField(default=list, blank=True)
    luces_json = models.JSONField(default=dict, blank=True)
    sync_logros_activa = models.BooleanField(default=True)
    ultima_actividad = models.DateTimeField(null=True, blank=True)
    creado_en = models.DateTimeField(auto_now_add=True)
    actualizado_en = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'perfiles'
        verbose_name = 'Perfil de Usuario'
        verbose_name_plural = 'Perfiles de Usuario'

    def __str__(self):
        return f"{self.nickname} ({self.user.email})"


class CodigoRecuperacion(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='codigos_recuperacion')
    codigo = models.CharField(max_length=6)
    creado_en = models.DateTimeField(auto_now_add=True)
    usado = models.BooleanField(default=False)

    class Meta:
        db_table = 'codigos_recuperacion'
        ordering = ['-creado_en']
        verbose_name = 'Código de Recuperación'
        verbose_name_plural = 'Códigos de Recuperación'

    def __str__(self):
        return f"{self.user.username} - {self.codigo} ({'Usado' if self.usado else 'Activo'})"


class SolicitudAmistad(models.Model):
    ESTADOS = [
        ('pendiente', 'Pendiente'),
        ('aceptada', 'Aceptada'),
        ('rechazada', 'Rechazada'),
    ]

    de_perfil = models.ForeignKey(Perfil, on_delete=models.CASCADE, related_name='solicitudes_enviadas')
    para_perfil = models.ForeignKey(Perfil, on_delete=models.CASCADE, related_name='solicitudes_recibidas')
    estado = models.CharField(max_length=20, choices=ESTADOS, default='pendiente')
    creado_en = models.DateTimeField(auto_now_add=True)
    actualizado_en = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'solicitudes_amistad'
        ordering = ['-creado_en']
        verbose_name = 'Solicitud de Amistad'
        verbose_name_plural = 'Solicitudes de Amistad'
        constraints = [
            models.UniqueConstraint(fields=['de_perfil', 'para_perfil'], name='unique_solicitud_amistad')
        ]

    def __str__(self):
        return f"{self.de_perfil.nickname} -> {self.para_perfil.nickname} ({self.estado})"


class JuegoMedia(models.Model):
    juego = models.ForeignKey(Juego, on_delete=models.CASCADE, related_name='media_items')
    url = models.CharField(max_length=500)
    tipo = models.CharField(max_length=20, default='screenshot')
    origen = models.CharField(max_length=20, default='igdb')
    orden = models.PositiveIntegerField(default=0)
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'juego_media'
        ordering = ['orden', 'id']
        verbose_name = 'Multimedia de Juego'
        verbose_name_plural = 'Multimedia de Juegos'

    def __str__(self):
        return f"{self.juego.titulo} ({self.tipo} - {self.origen})"


class LogroJuego(models.Model):
    juego = models.ForeignKey(Juego, on_delete=models.CASCADE, related_name='logros')
    external_id = models.CharField(max_length=120, blank=True, default='')
    nombre = models.CharField(max_length=200)
    descripcion = models.TextField(blank=True, default='')
    icono_url = models.CharField(max_length=500, blank=True, default='')
    porcentaje_global = models.FloatField(null=True, blank=True)
    origen = models.CharField(max_length=20, default='manual')
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'logros_juego'
        ordering = ['id']
        verbose_name = 'Logro de Juego'
        verbose_name_plural = 'Logros de Juegos'

    def __str__(self):
        return f"{self.juego.titulo} - {self.nombre}"


class LogroUsuario(models.Model):
    logro = models.ForeignKey(LogroJuego, on_delete=models.CASCADE, related_name='progresos')
    perfil = models.ForeignKey(Perfil, on_delete=models.CASCADE, related_name='logros_usuario')
    plataforma = models.ForeignKey(Plataforma, on_delete=models.SET_NULL, null=True, blank=True)
    obtenido = models.BooleanField(default=False)
    fecha_obtenido = models.DateTimeField(null=True, blank=True)
    origen = models.CharField(max_length=20, default='manual')
    actualizado_en = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'logros_usuario'
        verbose_name = 'Progreso de Logro'
        verbose_name_plural = 'Progresos de Logros'
        constraints = [
            models.UniqueConstraint(fields=['logro', 'perfil', 'plataforma'], name='unique_logro_perfil_plat')
        ]

    def __str__(self):
        return f"{self.perfil.nickname} - {self.logro.nombre} ({'OK' if self.obtenido else 'Pendiente'})"


class CuentaVinculada(models.Model):
    PLATAFORMAS_SYNC = [
        ('steam', 'Steam'),
        ('psn', 'PlayStation Network'),
        ('xbox', 'Xbox Live'),
    ]

    perfil = models.ForeignKey(Perfil, on_delete=models.CASCADE, related_name='cuentas_vinculadas')
    plataforma = models.CharField(max_length=30, choices=PLATAFORMAS_SYNC)
    external_user_id = models.CharField(max_length=255, blank=True, default='')
    display_name = models.CharField(max_length=150, blank=True, default='')
    access_token = models.TextField(blank=True, default='')
    refresh_token = models.TextField(blank=True, default='')
    token_expira_en = models.DateTimeField(null=True, blank=True)
    ultima_sincronizacion = models.DateTimeField(null=True, blank=True)
    creado_en = models.DateTimeField(auto_now_add=True)
    actualizado_en = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'cuentas_vinculadas'
        verbose_name = 'Cuenta Vinculada'
        verbose_name_plural = 'Cuentas Vinculadas'
        constraints = [
            models.UniqueConstraint(fields=['perfil', 'plataforma'], name='unique_cuenta_por_perfil_plataforma')
        ]

    def __str__(self):
        return f"{self.perfil.nickname} - {self.plataforma} ({self.display_name or self.external_user_id})"

    def get_access_token(self):
        from .crypto_service import descifrar_texto
        return descifrar_texto(self.access_token)

    def get_refresh_token(self):
        from .crypto_service import descifrar_texto
        return descifrar_texto(self.refresh_token)

    def save(self, *args, **kwargs):
        from .crypto_service import cifrar_texto
        if self.access_token and not self.access_token.startswith('enc::'):
            self.access_token = cifrar_texto(self.access_token)
        if self.refresh_token and not self.refresh_token.startswith('enc::'):
            self.refresh_token = cifrar_texto(self.refresh_token)
        super().save(*args, **kwargs)


class CatalogoJuego(models.Model):
    """
    Caché global compartida en BD: guarda metadata, capturas 16:9 y catálogo de logros
    por título normalizado para que cualquier usuario consulte al instante sin repetir APIs.
    """
    titulo_normalizado = models.CharField(max_length=255, unique=True, db_index=True)
    titulo = models.CharField(max_length=200)
    igdb_id = models.BigIntegerField(null=True, blank=True)
    steam_app_id = models.BigIntegerField(null=True, blank=True)
    rawg_id = models.BigIntegerField(null=True, blank=True)
    portada_url = models.CharField(max_length=500, blank=True, default='')
    descripcion = models.TextField(blank=True, default='')
    generos = models.CharField(max_length=255, blank=True, default='')
    desarrolladora = models.CharField(max_length=255, blank=True, default='')
    fecha_lanzamiento = models.CharField(max_length=50, blank=True, default='')
    media_json = models.JSONField(default=list, blank=True)
    logros_json = models.JSONField(default=list, blank=True)
    actualizado_en = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'catalogo_juegos_cache'
        verbose_name = 'Caché Global de Juego'
        verbose_name_plural = 'Caché Global de Juegos'

    def __str__(self):
        return f"{self.titulo} ({self.titulo_normalizado})"

