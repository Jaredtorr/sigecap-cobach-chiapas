# PyMySQL funciona como el controlador MySQLdb que usa Django: así no hace falta
# compilar mysqlclient (útil en Mac y Windows con XAMPP).
try:
    import pymysql

    pymysql.version_info = (2, 2, 4, "final", 0)
    pymysql.install_as_MySQLdb()
except ImportError:  # pragma: no cover
    pass
