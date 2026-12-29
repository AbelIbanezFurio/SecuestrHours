from django.apps import AppConfig


def _configurar_sqlite_wal(sender, connection, **kwargs):
    if connection.vendor == 'sqlite':
        with connection.cursor() as cursor:
            cursor.execute('PRAGMA journal_mode=WAL;')
            cursor.execute('PRAGMA synchronous=NORMAL;')


class TrackerConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'tracker'
    verbose_name = 'Seguimiento de Videojuegos'

    def ready(self):
        from django.db.backends.signals import connection_created
        connection_created.connect(_configurar_sqlite_wal)
