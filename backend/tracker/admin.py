from django.contrib import admin
from .models import Plataforma, Juego, JuegoPlataforma, DesgloseHoras

class DesgloseHorasInline(admin.TabularInline):
    model = DesgloseHoras
    extra = 1
    fields = ('concepto', 'horas', 'notas')


class JuegoPlataformaInline(admin.TabularInline):
    model = JuegoPlataforma
    extra = 1
    fields = ('plataformas',)


@admin.register(Plataforma)
class PlataformaAdmin(admin.ModelAdmin):
    list_display = ('nombre', 'abreviatura', 'marca', 'creado_en')
    list_filter = ('marca',)
    search_fields = ('nombre', 'abreviatura')


@admin.register(Juego)
class JuegoAdmin(admin.ModelAdmin):
    list_display = ('titulo', 'total_horas', 'creado_en')
    search_fields = ('titulo',)


@admin.register(JuegoPlataforma)
class JuegoPlataformaAdmin(admin.ModelAdmin):
    list_display = ('juego', 'get_plataformas_str', 'subtotal_horas')
    filter_horizontal = ('plataformas',)
    search_fields = ('juego__titulo',)
    inlines = [DesgloseHorasInline]

    def get_plataformas_str(self, obj):
        return ", ".join([p.abreviatura for p in obj.lista_plataformas])
    get_plataformas_str.short_description = 'Plataformas'


@admin.register(DesgloseHoras)
class DesgloseHorasAdmin(admin.ModelAdmin):
    list_display = ('juego_plataforma', 'concepto', 'horas', 'actualizado_en')
    list_filter = ('concepto',)
    search_fields = ('juego_plataforma__juego__titulo', 'concepto')
