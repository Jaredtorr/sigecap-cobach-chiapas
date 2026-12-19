"""Prepara el sistema: crea los roles y la primera cuenta de administrador."""
import getpass

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError

from core.models import Perfil
from core.roles import ADMINISTRADOR, ROLES, asignar_rol


class Command(BaseCommand):
    help = "Crea los roles (Administrador, Operador, Consulta) y, si no existe, la primera cuenta de administrador."

    def add_arguments(self, parser):
        parser.add_argument("--usuario", default="admin", help="Nombre de usuario del administrador (por defecto: admin)")
        parser.add_argument("--correo", default="", help="Correo del administrador")
        parser.add_argument("--password", help="Contraseña inicial. Si se omite se pide en la terminal.")

    def handle(self, *args, **opts):
        for rol in ROLES:
            _, creado = Group.objects.get_or_create(name=rol)
            self.stdout.write(f"  Rol {rol}: {'creado' if creado else 'ya existía'}")

        User = get_user_model()
        if User.objects.filter(groups__name=ADMINISTRADOR).exists() or User.objects.filter(is_superuser=True).exists():
            self.stdout.write(self.style.SUCCESS("Ya existe al menos un administrador. No se creó otra cuenta."))
            return

        usuario = opts["usuario"].strip().lower()
        password = opts["password"]
        if not password:
            password = getpass.getpass(f"Contraseña inicial para «{usuario}»: ")
            if password != getpass.getpass("Repite la contraseña: "):
                raise CommandError("Las contraseñas no coinciden.")
        try:
            validate_password(password)
        except ValidationError as e:
            raise CommandError(" ".join(e.messages))

        user = User.objects.create_superuser(username=usuario, email=opts["correo"], password=password, first_name="Administrador", last_name="SIGECAP")
        asignar_rol(user, ADMINISTRADOR)
        Perfil.objects.update_or_create(usuario=user, defaults={"area": "Departamento de Tecnologías Educativas y Procesos Digitales", "debe_cambiar_password": True})
        self.stdout.write(self.style.SUCCESS(f"Administrador «{usuario}» creado. Deberá cambiar la contraseña en su primer acceso."))
