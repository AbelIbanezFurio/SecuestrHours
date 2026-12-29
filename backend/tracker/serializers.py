from rest_framework import serializers
from django.contrib.auth.models import User
from .models import (
    Plataforma, Juego, JuegoPlataforma, DesgloseHoras,
    GrupoDesglose, Perfil, JuegoMedia, LogroJuego, LogroUsuario
)

class PlataformaSerializer(serializers.ModelSerializer):
    class Meta:
        model = Plataforma
        fields = ['id', 'nombre', 'abreviatura', 'marca', 'creado_en']


class DesgloseHorasSerializer(serializers.ModelSerializer):
    class Meta:
        model = DesgloseHoras
        fields = ['id', 'juego_plataforma', 'grupo', 'concepto', 'horas', 'notas', 'actualizado_en']


class GrupoDesgloseSerializer(serializers.ModelSerializer):
    desgloses = DesgloseHorasSerializer(many=True, read_only=True)
    total_horas = serializers.ReadOnlyField()

    class Meta:
        model = GrupoDesglose
        fields = ['id', 'juego_plataforma', 'nombre', 'colapsado', 'total_horas', 'desgloses', 'creado_en']


class JuegoPlataformaSerializer(serializers.ModelSerializer):
    # Lista de todas las plataformas asignadas a este tramo de horas
    plataformas_detalle = PlataformaSerializer(source='lista_plataformas', many=True, read_only=True)
    plataforma_detalle = PlataformaSerializer(source='plataforma', read_only=True)
    desgloses = DesgloseHorasSerializer(many=True, read_only=True)
    grupos = GrupoDesgloseSerializer(many=True, read_only=True)
    subtotal_horas = serializers.ReadOnlyField()
    # Permite enviar una lista de IDs de plataformas: plataformas_ids = [4, 5]
    plataformas_ids = serializers.ListField(
        child=serializers.IntegerField(), write_only=True, required=False
    )

    class Meta:
        model = JuegoPlataforma
        fields = [
            'id', 'juego', 'plataforma', 'plataformas', 'plataformas_ids',
            'plataformas_platinadas',
            'plataforma_detalle', 'plataformas_detalle', 'desgloses', 'grupos',
            'subtotal_horas', 'creado_en'
        ]
        extra_kwargs = {
            'plataforma': {'required': False, 'allow_null': True},
            'plataformas': {'required': False},
            'plataformas_platinadas': {'required': False}
        }

    def create(self, validated_data):
        plataformas_ids = validated_data.pop('plataformas_ids', None)
        plataformas = validated_data.pop('plataformas', None)
        jp = super().create(validated_data)
        
        if plataformas_ids is not None:
            jp.plataformas.set(plataformas_ids)
            if plataformas_ids and not jp.plataforma:
                jp.plataforma_id = plataformas_ids[0]
                jp.save(update_fields=['plataforma'])
        elif plataformas is not None:
            jp.plataformas.set(plataformas)
            if plataformas and not jp.plataforma:
                jp.plataforma = plataformas[0]
                jp.save(update_fields=['plataforma'])
        elif jp.plataforma:
            jp.plataformas.add(jp.plataforma)
            
        return jp

    def update(self, instance, validated_data):
        plataformas_ids = validated_data.pop('plataformas_ids', None)
        plataformas = validated_data.pop('plataformas', None)
        jp = super().update(instance, validated_data)
        
        if plataformas_ids is not None:
            jp.plataformas.set(plataformas_ids)
            if plataformas_ids:
                jp.plataforma_id = plataformas_ids[0]
                jp.save(update_fields=['plataforma'])
        elif plataformas is not None:
            jp.plataformas.set(plataformas)
            if plataformas:
                jp.plataforma = plataformas[0]
                jp.save(update_fields=['plataforma'])
                
        return jp


class JuegoMediaSerializer(serializers.ModelSerializer):
    class Meta:
        model = JuegoMedia
        fields = ['id', 'url', 'tipo', 'origen', 'orden']


class LogroJuegoSerializer(serializers.ModelSerializer):
    class Meta:
        model = LogroJuego
        fields = ['id', 'external_id', 'nombre', 'descripcion', 'icono_url', 'porcentaje_global', 'origen']


class JuegoSerializer(serializers.ModelSerializer):
    plataformas_asociadas = JuegoPlataformaSerializer(many=True, read_only=True)
    total_horas = serializers.ReadOnlyField()

    class Meta:
        model = Juego
        fields = [
            'id', 'perfil', 'titulo', 'portada_url',
            'anclado', 'anclado_en',
            'descripcion', 'generos', 'desarrolladora', 'fecha_lanzamiento',
            'igdb_id', 'steam_app_id', 'rawg_id', 'metadata_actualizada_en',
            'total_horas', 'plataformas_asociadas', 'creado_en'
        ]
        read_only_fields = ['perfil', 'anclado_en', 'metadata_actualizada_en']

    def validate_titulo(self, value):
        titulo = value.strip()
        perfil = self.context.get('perfil')
        if perfil:
            qs = Juego.objects.filter(perfil=perfil, titulo__iexact=titulo)
            if self.instance:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                raise serializers.ValidationError('Ya tienes un juego registrado con este título en tu cuenta.')
        return titulo


class PerfilSerializer(serializers.ModelSerializer):
    email = serializers.EmailField(source='user.email', required=False)
    username = serializers.CharField(source='user.username', read_only=True)

    class Meta:
        model = Perfil
        fields = [
            'id', 'username', 'email', 'nickname', 'nombre_real',
            'biografia', 'fecha_nacimiento', 'direccion', 'avatar_seed',
            'foto_url', 'avatar_historial', 'banner_url', 'fondo_url', 'expositores_json', 'luces_json', 'sync_logros_activa', 'creado_en'
        ]
        read_only_fields = ['avatar_historial']

    def validate_email(self, value):
        val = value.strip().lower()
        user_id = self.instance.user_id if self.instance else None
        qs = User.objects.filter(email__iexact=val)
        if user_id:
            qs = qs.exclude(id=user_id)
        if qs.exists():
            raise serializers.ValidationError('Este correo electrónico ya está en uso por otra cuenta.')
        return val

    def update(self, instance, validated_data):
        user_data = validated_data.pop('user', None)
        if user_data and 'email' in user_data:
            instance.user.email = user_data['email']
            instance.user.save(update_fields=['email'])
        return super().update(instance, validated_data)


class RegistroSerializer(serializers.Serializer):
    email = serializers.EmailField(required=True)
    password = serializers.CharField(write_only=True, required=True, min_length=6)
    confirm_password = serializers.CharField(write_only=True, required=True, min_length=6)
    nickname = serializers.CharField(required=True, max_length=50)

    def validate_nickname(self, value):
        val = value.strip()
        if not val.startswith('@'):
            val = f'@{val}'
        if len(val) < 3:
            raise serializers.ValidationError('El nickname debe tener al menos 3 caracteres.')
        if Perfil.objects.filter(nickname__iexact=val).exists():
            raise serializers.ValidationError('Este nickname ya está en uso. Elige otro.')
        return val

    def validate_email(self, value):
        val = value.strip().lower()
        if User.objects.filter(email__iexact=val).exists():
            raise serializers.ValidationError('Ya existe una cuenta con este correo electrónico.')
        return val

    def validate(self, data):
        if data.get('password') != data.get('confirm_password'):
            raise serializers.ValidationError({'confirm_password': 'Las contraseñas no coinciden.'})
        return data

    def create(self, validated_data):
        email = validated_data['email'].strip().lower()
        password = validated_data['password']
        nickname = validated_data['nickname']
        
        # Generar username a partir del nickname sin @
        base_username = nickname.lstrip('@').lower()
        username = base_username
        counter = 1
        while User.objects.filter(username=username).exists():
            username = f"{base_username}_{counter}"
            counter += 1

        user = User.objects.create_user(
            username=username,
            email=email,
            password=password
        )

        perfil = Perfil.objects.create(
            user=user,
            nickname=nickname,
            avatar_seed=nickname
        )

        return perfil

