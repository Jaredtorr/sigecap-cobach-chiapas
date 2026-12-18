"""
Motor MySQL para XAMPP.

Django 5.2 pide MariaDB 10.5 o superior, pero XAMPP 8.2 incluye MariaDB 10.4.
Este motor es idéntico al oficial de Django, solo acepta también MariaDB 10.4.
Django ya desactiva por versión las funciones que 10.4 no tiene.
"""
from django.db.backends.mysql import base, features


class DatabaseFeatures(features.DatabaseFeatures):
    @property
    def minimum_database_version(self):
        return (10, 4) if self.connection.mysql_is_mariadb else (8, 0, 11)


class DatabaseWrapper(base.DatabaseWrapper):
    features_class = DatabaseFeatures
