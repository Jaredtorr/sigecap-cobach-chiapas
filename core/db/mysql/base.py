"""
Motor MySQL para XAMPP.

Django 5.2 pide MariaDB 10.5 o superior, pero XAMPP 8.2 incluye MariaDB 10.4.
Este motor es el oficial de Django con dos ajustes:
- acepta también MariaDB 10.4;
- en MariaDB anterior a 10.5 no usa «INSERT ... RETURNING» (no existe en 10.4).
El resto de funciones Django ya las activa o desactiva según la versión.
"""
from django.db.backends.mysql import base, features
from django.utils.functional import cached_property

MARIADB_CON_RETURNING = (10, 5)


class DatabaseFeatures(features.DatabaseFeatures):
    @property
    def minimum_database_version(self):
        return (10, 4) if self.connection.mysql_is_mariadb else (8, 0, 11)

    @cached_property
    def can_return_columns_from_insert(self):
        return self.connection.mysql_is_mariadb and self.connection.mysql_version >= MARIADB_CON_RETURNING

    @property
    def can_return_rows_from_bulk_insert(self):
        return self.can_return_columns_from_insert


class DatabaseWrapper(base.DatabaseWrapper):
    features_class = DatabaseFeatures
