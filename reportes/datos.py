"""
Cálculo de los reportes estadísticos.

Cada reporte devuelve un diccionario con título, descripción, columnas y filas,
para mostrarse en pantalla o exportarse a Excel/PDF con el mismo contenido.
Los datos se procesan con Pandas a partir de consultas del ORM de Django.
"""
import pandas as pd
from django.db.models import Count, Q

from capacitacion.models import Constancia, Curso, Inscripcion
from correos.models import SolicitudCorreo
from personal.models import CoordinacionZona, Trabajador

GENEROS = dict(Trabajador.Genero.choices)
TIPOS = dict(Trabajador.TipoPersonal.choices)


def _personal(filtros: dict):
    qs = Trabajador.objects.filter(activo=True)
    if filtros.get("coordinacion"):
        qs = qs.filter(centro__coordinacion=filtros["coordinacion"])
    return qs


def _dataframe_personal(filtros: dict) -> pd.DataFrame:
    """Personal activo con su centro, zona, género, tipo, correo y si está capacitado (se calcula una vez por petición)."""
    if "_df_personal" not in filtros:
        filtros["_df_personal"] = _calcular_dataframe_personal(filtros)
    return filtros["_df_personal"]


def _calcular_dataframe_personal(filtros: dict) -> pd.DataFrame:
    anio = filtros.get("anio")
    capacitados = Constancia.objects.filter(vigente=True)
    if anio:
        capacitados = capacitados.filter(inscripcion__curso__fecha_inicio__year=anio)
    ids_capacitados = set(capacitados.values_list("inscripcion__trabajador_id", flat=True))

    filas = _personal(filtros).values(
        "id", "genero", "tipo_personal", "correo_institucional", "centro__clave", "centro__nombre", "centro__coordinacion__nombre",
    )
    df = pd.DataFrame(list(filas), columns=["id", "genero", "tipo_personal", "correo_institucional", "centro__clave", "centro__nombre", "centro__coordinacion__nombre"])
    if df.empty:
        return df.assign(con_correo=pd.Series(dtype=int), capacitado=pd.Series(dtype=int))
    df["con_correo"] = df["correo_institucional"].fillna("").astype(str).str.len().gt(0).astype(int)
    df["capacitado"] = df["id"].isin(ids_capacitados).astype(int)
    df["hombre"] = (df["genero"] == "H").astype(int)
    df["mujer"] = (df["genero"] == "M").astype(int)
    df["docente"] = (df["tipo_personal"] == "DOCENTE").astype(int)
    df["administrativo"] = (df["tipo_personal"] == "ADMINISTRATIVO").astype(int)
    return df


def _pct(parte, total) -> str:
    return f"{round(parte * 100 / total)} %" if total else "0 %"


def _agrupar(df: pd.DataFrame, por: list[str]) -> pd.DataFrame:
    return df.groupby(por, dropna=False).agg(
        hombres=("hombre", "sum"), mujeres=("mujer", "sum"), docentes=("docente", "sum"), administrativos=("administrativo", "sum"),
        total=("id", "count"), con_correo=("con_correo", "sum"), capacitados=("capacitado", "sum"),
    ).reset_index()


def reporte_general(filtros):
    df = _dataframe_personal(filtros)
    total = len(df)
    con_correo = int(df["con_correo"].sum()) if total else 0
    capacitados = int(df["capacitado"].sum()) if total else 0
    filas = []
    for etiqueta, col in [("Hombres", "hombre"), ("Mujeres", "mujer"), ("Docentes", "docente"), ("Administrativos", "administrativo")]:
        sub = df[df[col] == 1] if total else df
        n = len(sub)
        filas.append([etiqueta, n, _pct(n, total), int(sub["con_correo"].sum()) if n else 0, int(sub["capacitado"].sum()) if n else 0])
    filas.append(["TOTAL", total, "100 %" if total else "0 %", con_correo, capacitados])
    return {
        "clave": "general", "titulo": "Reporte general de personal registrado",
        "columnas": ["Concepto", "Personal", "% del total", "Con correo institucional", "Capacitado"],
        "filas": filas, "anchos": [.3, .15, .15, .2, .2],
        "kpis": {"total": total, "con_correo": con_correo, "sin_correo": total - con_correo, "capacitados": capacitados,
                 "pct_correo": _pct(con_correo, total), "pct_capacitados": _pct(capacitados, total)},
    }


def reporte_por_centro(filtros):
    df = _dataframe_personal(filtros)
    filas = []
    if not df.empty:
        g = _agrupar(df, ["centro__clave", "centro__nombre", "centro__coordinacion__nombre"]).sort_values("centro__clave")
        filas = [[r.centro__clave, r.centro__nombre, r.centro__coordinacion__nombre, r.hombres, r.mujeres, r.docentes, r.administrativos,
                  r.total, r.con_correo, _pct(r.con_correo, r.total), r.capacitados] for r in g.itertuples()]
    return {
        "clave": "centros", "titulo": "Personal por centro educativo",
        "columnas": ["Clave", "Centro educativo", "Coordinación de zona", "Hombres", "Mujeres", "Docentes", "Administrativos", "Total", "Con correo", "% con correo", "Capacitados"],
        "filas": filas, "anchos": [.06, .2, .15, .07, .07, .07, .09, .06, .08, .08, .07],
    }


def reporte_por_zona(filtros):
    df = _dataframe_personal(filtros)
    filas = []
    if not df.empty:
        centros = df.groupby("centro__coordinacion__nombre")["centro__clave"].nunique()
        g = _agrupar(df, ["centro__coordinacion__nombre"]).sort_values("centro__coordinacion__nombre")
        filas = [[r.centro__coordinacion__nombre, int(centros[r.centro__coordinacion__nombre]), r.hombres, r.mujeres, r.docentes, r.administrativos,
                  r.total, r.con_correo, _pct(r.con_correo, r.total), r.capacitados, _pct(r.capacitados, r.total)] for r in g.itertuples()]
    # Zonas sin personal también aparecen
    nombres = {f[0] for f in filas}
    for z in CoordinacionZona.objects.filter(activo=True):
        if z.nombre not in nombres and (not filtros.get("coordinacion") or z == filtros["coordinacion"]):
            filas.append([z.nombre, z.centros.count(), 0, 0, 0, 0, 0, 0, "0 %", 0, "0 %"])
    return {
        "clave": "zonas", "titulo": "Personal por coordinación de zona",
        "columnas": ["Coordinación de zona", "Centros", "Hombres", "Mujeres", "Docentes", "Administrativos", "Total", "Con correo", "% con correo", "Capacitados", "% capacitado"],
        "filas": sorted(filas, key=lambda f: f[0]), "anchos": [.18, .07, .08, .08, .08, .1, .07, .08, .09, .08, .09],
    }


def reporte_por_genero(filtros):
    df = _dataframe_personal(filtros)
    total = len(df)
    filas = []
    for clave, etiqueta in GENEROS.items():
        sub = df[df["genero"] == clave] if total else df
        n = len(sub)
        filas.append([etiqueta, int(sub["docente"].sum()) if n else 0, int(sub["administrativo"].sum()) if n else 0, n, _pct(n, total),
                      int(sub["con_correo"].sum()) if n else 0, int(sub["capacitado"].sum()) if n else 0])
    return {
        "clave": "genero", "titulo": "Estadísticas por género",
        "columnas": ["Género", "Docentes", "Administrativos", "Total", "% del total", "Con correo", "Capacitados"],
        "filas": filas, "anchos": [.2, .13, .15, .12, .13, .13, .14],
    }


def reporte_por_tipo(filtros):
    df = _dataframe_personal(filtros)
    total = len(df)
    filas = []
    for clave, etiqueta in TIPOS.items():
        sub = df[df["tipo_personal"] == clave] if total else df
        n = len(sub)
        filas.append([etiqueta, int(sub["hombre"].sum()) if n else 0, int(sub["mujer"].sum()) if n else 0, n, _pct(n, total),
                      int(sub["con_correo"].sum()) if n else 0, int(sub["capacitado"].sum()) if n else 0])
    return {
        "clave": "tipo", "titulo": "Personal por tipo",
        "columnas": ["Tipo de personal", "Hombres", "Mujeres", "Total", "% del total", "Con correo", "Capacitados"],
        "filas": filas, "anchos": [.22, .13, .13, .12, .13, .13, .14],
    }


def reporte_solicitudes(filtros):
    qs = SolicitudCorreo.objects.all()
    if filtros.get("coordinacion"):
        qs = qs.filter(trabajador__centro__coordinacion=filtros["coordinacion"])
    if filtros.get("anio"):
        qs = qs.filter(fecha_solicitud__year=filtros["anio"])
    estados = list(SolicitudCorreo.Estado)
    conteo = qs.values("tipo").annotate(total=Count("id"), **{e.value: Count("id", filter=Q(estado=e.value)) for e in estados})
    por_tipo = {c["tipo"]: c for c in conteo}
    filas = []
    for clave, etiqueta in SolicitudCorreo.Tipo.choices:
        c = por_tipo.get(clave, {})
        filas.append([etiqueta] + [c.get(e.value, 0) for e in estados] + [c.get("total", 0)])
    filas.append(["TOTAL"] + [sum(f[i + 1] for f in filas) for i in range(len(estados) + 1)])
    return {
        "clave": "solicitudes", "titulo": "Solicitudes de correo institucional por estado",
        "columnas": ["Tipo de solicitud"] + [e.label for e in estados] + ["Total"],
        "filas": filas, "anchos": [.3, .14, .14, .14, .14, .14],
    }


def reporte_cursos(filtros):
    """Participación por curso con 3 consultas en total (sin importar cuántos cursos haya)."""
    cursos = list(Curso.objects.exclude(estado=Curso.Estado.CANCELADO).order_by("fecha_inicio"))
    if filtros.get("anio"):
        cursos = [c for c in cursos if c.fecha_inicio.year == filtros["anio"]]
    ids = [c.pk for c in cursos]
    sesiones = dict(Curso.objects.filter(pk__in=ids).annotate(n=Count("sesiones")).values_list("pk", "n"))
    inscritos = Inscripcion.objects.filter(curso_id__in=ids, estado=Inscripcion.Estado.INSCRITO)
    if filtros.get("coordinacion"):
        inscritos = inscritos.filter(trabajador__centro__coordinacion=filtros["coordinacion"])
    por_curso = {}
    for curso_id, genero, presentes in inscritos.annotate(presentes=Count("asistencias", filter=Q(asistencias__presente=True))).values_list("curso_id", "trabajador__genero", "presentes"):
        por_curso.setdefault(curso_id, []).append((genero, presentes))
    constancias = dict(Constancia.objects.filter(inscripcion__in=inscritos, vigente=True).values("inscripcion__curso_id").annotate(n=Count("id")).values_list("inscripcion__curso_id", "n"))

    filas = []
    for curso in cursos:
        datos = por_curso.get(curso.pk, [])
        total_sesiones = sesiones.get(curso.pk, 0)
        n = len(datos)
        asistentes = sum(1 for _, p in datos if p > 0)
        acreditados = sum(1 for _, p in datos if total_sesiones and p * 100 / total_sesiones >= curso.asistencia_minima)
        filas.append([curso.clave, curso.nombre, curso.get_modalidad_display(), curso.periodo, curso.duracion_horas,
                      sum(1 for g, _ in datos if g == "H"), sum(1 for g, _ in datos if g == "M"),
                      n, asistentes, acreditados, _pct(acreditados, n), constancias.get(curso.pk, 0)])
    if filas:
        filas.append(["", "TOTAL", "", "", sum(f[4] for f in filas), sum(f[5] for f in filas), sum(f[6] for f in filas), sum(f[7] for f in filas),
                      sum(f[8] for f in filas), sum(f[9] for f in filas), _pct(sum(f[9] for f in filas), sum(f[7] for f in filas)), sum(f[11] for f in filas)])
    return {
        "clave": "cursos", "titulo": "Participación en cursos de capacitación",
        "columnas": ["Clave", "Curso", "Modalidad", "Periodo", "Horas", "Hombres", "Mujeres", "Inscritos", "Asistentes", "Acreditados", "% acreditación", "Constancias"],
        "filas": filas, "anchos": [.07, .2, .07, .12, .05, .07, .07, .07, .08, .08, .07, .07],
    }


REPORTES = {
    "general": reporte_general,
    "centros": reporte_por_centro,
    "zonas": reporte_por_zona,
    "genero": reporte_por_genero,
    "tipo": reporte_por_tipo,
    "solicitudes": reporte_solicitudes,
    "cursos": reporte_cursos,
}
