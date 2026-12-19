"""
Exportación de información a Excel (Pandas + OpenPyXL) y PDF (ReportLab).

Todos los listados y reportes del sistema usan estas dos funciones para que
los archivos tengan el mismo formato institucional.
"""
from io import BytesIO
from xml.sax.saxutils import escape

import pandas as pd
from django.conf import settings
from django.http import HttpResponse
from django.utils import timezone
from django.utils.text import slugify
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from reportlab.lib import colors
from reportlab.lib.pagesizes import landscape, letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

AZUL = "0E0D71"
AZUL_CLARO = "DFE2FF"
LOGO = settings.BASE_DIR / "static" / "img" / "logo-cobach-azul.png"


def _nombre_archivo(titulo: str, extension: str) -> str:
    return f"{slugify(titulo)[:60]}_{timezone.localtime():%Y%m%d_%H%M}.{extension}"


def a_excel(titulo: str, columnas: list[str], filas: list[list], descripcion: str = "", hojas_extra: dict | None = None) -> HttpResponse:
    """
    Genera un .xlsx con encabezado institucional.
    `hojas_extra` permite agregar más hojas: {"Nombre": (columnas, filas)}.
    """
    buffer = BytesIO()
    hojas = {titulo[:31]: (columnas, filas), **(hojas_extra or {})}

    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        for nombre_hoja, (cols, datos) in hojas.items():
            df = pd.DataFrame(datos, columns=cols)
            nombre_hoja = nombre_hoja[:31]
            df.to_excel(writer, sheet_name=nombre_hoja, index=False, startrow=4)
            ws = writer.sheets[nombre_hoja]

            ws["A1"] = "COLEGIO DE BACHILLERES DE CHIAPAS"
            ws["A1"].font = Font(bold=True, size=13, color=AZUL)
            ws["A2"] = f"SIGECAP-COBACH · {nombre_hoja}"
            ws["A2"].font = Font(bold=True, size=11)
            ws["A3"] = (descripcion + " · " if descripcion else "") + f"Generado el {timezone.localtime():%d/%m/%Y %H:%M}"
            ws["A3"].font = Font(italic=True, size=9, color="555555")

            borde = Border(*(Side(style="thin", color="C3C7FD"),) * 4)
            relleno = PatternFill("solid", fgColor="F3F4FF")
            for celda in ws[5]:
                celda.font = Font(bold=True, color="FFFFFF")
                celda.fill = PatternFill("solid", fgColor=AZUL)
                celda.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
                celda.border = borde
            for i, fila in enumerate(ws.iter_rows(min_row=6, max_row=ws.max_row), start=0):
                for celda in fila:
                    if celda.data_type == "f":
                        # Inyección de fórmulas: un dato que empieza con «=» se guarda como texto, nunca como fórmula.
                        celda.data_type = "s"
                    celda.border = borde
                    if i % 2:
                        celda.fill = relleno

            for idx, col in enumerate(cols, start=1):
                muestra = df.iloc[:2000, idx - 1].tolist()  # el ancho se calcula con las primeras filas
                largo = max([len(str(col))] + [len(str(v)) for v in muestra])
                ws.column_dimensions[get_column_letter(idx)].width = min(max(12, largo + 2), 60)
            ws.freeze_panes = "A6"
            if len(df):
                ws.auto_filter.ref = f"A5:{get_column_letter(len(cols))}{ws.max_row}"

    response = HttpResponse(buffer.getvalue(), content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    response["Content-Disposition"] = f'attachment; filename="{_nombre_archivo(titulo, "xlsx")}"'
    return response


def _encabezado_pie(canvas, doc, titulo: str):
    canvas.saveState()
    ancho, alto = doc.pagesize
    canvas.setFillColor(colors.HexColor("#" + AZUL))
    canvas.rect(0, alto - 0.35 * cm, ancho, 0.35 * cm, fill=1, stroke=0)
    if LOGO.exists():
        canvas.drawImage(str(LOGO), doc.leftMargin, alto - 2.1 * cm, width=1.25 * cm, height=1.6 * cm, mask="auto", preserveAspectRatio=True)
    canvas.setFont("Helvetica-Bold", 11)
    canvas.drawString(doc.leftMargin + 1.6 * cm, alto - 1.1 * cm, "COLEGIO DE BACHILLERES DE CHIAPAS")
    canvas.setFont("Helvetica", 8.5)
    canvas.setFillColor(colors.HexColor("#444444"))
    canvas.drawString(doc.leftMargin + 1.6 * cm, alto - 1.55 * cm, "Dirección de Tecnologías e Innovación Educativa · Departamento de Tecnologías Educativas y Procesos Digitales")
    canvas.setFont("Helvetica", 7.5)
    canvas.drawString(doc.leftMargin, 0.8 * cm, f"SIGECAP-COBACH · {titulo} · Generado el {timezone.localtime():%d/%m/%Y %H:%M}")
    canvas.drawRightString(ancho - doc.rightMargin, 0.8 * cm, f"Página {doc.page}")
    canvas.restoreState()


FILAS_POR_BLOQUE = 40


def texto_seguro(valor) -> str:
    """Convierte un valor en texto que ReportLab muestra tal cual (sin interpretar etiquetas)."""
    return escape("" if valor is None else str(valor))


def a_pdf(titulo: str, columnas: list[str], filas: list[list], descripcion: str = "", horizontal: bool = True,
          anchos: list[float] | None = None, resumen: list[tuple[str, str]] | None = None) -> HttpResponse:
    """Genera un PDF con tabla y formato institucional."""
    buffer = BytesIO()
    pagina = landscape(letter) if horizontal else letter
    doc = SimpleDocTemplate(buffer, pagesize=pagina, leftMargin=1.4 * cm, rightMargin=1.4 * cm, topMargin=2.6 * cm, bottomMargin=1.5 * cm, title=titulo)

    estilo_titulo = ParagraphStyle("t", fontName="Helvetica-Bold", fontSize=14, textColor=colors.HexColor("#" + AZUL), spaceAfter=4)
    estilo_desc = ParagraphStyle("d", fontName="Helvetica", fontSize=8.5, textColor=colors.HexColor("#555555"), spaceAfter=8)
    estilo_celda = ParagraphStyle("c", fontName="Helvetica", fontSize=7.8, leading=9.5)
    estilo_head = ParagraphStyle("h", fontName="Helvetica-Bold", fontSize=7.8, leading=9.5, textColor=colors.white)

    elementos = [Paragraph(texto_seguro(titulo), estilo_titulo)]
    if descripcion:
        elementos.append(Paragraph(texto_seguro(descripcion), estilo_desc))
    if resumen:
        t = Table([[Paragraph(f"<b>{texto_seguro(k)}</b>", estilo_celda), Paragraph(texto_seguro(v), estilo_celda)] for k, v in resumen], hAlign="LEFT")
        t.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#C3C7FD")), ("INNERGRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#C3C7FD")),
                               ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#" + AZUL_CLARO))]))
        elementos += [t, Spacer(1, 8)]

    # El texto se escapa: ReportLab interpreta <etiquetas>, y un nombre con «<» rompería el PDF o cambiaría su formato.
    ancho_util = pagina[0] - doc.leftMargin - doc.rightMargin
    col_widths = [ancho_util * a for a in anchos] if anchos else [ancho_util / max(len(columnas), 1)] * len(columnas)
    # Caracteres que caben en cada columna sin ajustar línea (aprox. para Helvetica 7.8 pt).
    caben = [max(4, int((w - 6) / (7.8 * 0.52))) for w in col_widths]

    def celda(valor, col):
        texto = "" if valor is None else str(valor)
        # Texto corto: cadena simple (rápida, ReportLab no la interpreta). Largo: párrafo escapado que ajusta línea.
        return texto if len(texto) <= caben[col] else Paragraph(texto_seguro(texto), estilo_celda)

    encabezado = [Paragraph(texto_seguro(c), estilo_head) for c in columnas]
    cuerpo = [[celda(v, i) for i, v in enumerate(fila)] for fila in filas]
    if not filas:
        cuerpo.append([Paragraph("Sin registros con los filtros seleccionados.", estilo_celda)] + [""] * (len(columnas) - 1))

    estilo_tabla = TableStyle([
        ("FONT", (0, 1), (-1, -1), "Helvetica", 7.8),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#" + AZUL)),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F3F4FF")]),
        ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#C3C7FD")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ])
    # Una sola tabla con miles de filas es muy lenta en ReportLab (al partirla en páginas);
    # se arma en bloques que se ven como una sola tabla continua.
    for i in range(0, len(cuerpo), FILAS_POR_BLOQUE):
        tabla = Table([encabezado] + cuerpo[i:i + FILAS_POR_BLOQUE], repeatRows=1, colWidths=col_widths)
        tabla.setStyle(estilo_tabla)
        elementos.append(tabla)
    doc.build(elementos, onFirstPage=lambda c, d: _encabezado_pie(c, d, titulo), onLaterPages=lambda c, d: _encabezado_pie(c, d, titulo))

    response = HttpResponse(buffer.getvalue(), content_type="application/pdf")
    response["Content-Disposition"] = f'attachment; filename="{_nombre_archivo(titulo, "pdf")}"'
    return response


def exportar(request, titulo, columnas, filas, descripcion="", **pdf_kwargs) -> HttpResponse | None:
    """Devuelve Excel o PDF según ?formato=excel|pdf; None si no se pidió exportar."""
    formato = request.GET.get("formato")
    if formato == "excel":
        return a_excel(titulo, columnas, filas, descripcion)
    if formato == "pdf":
        return a_pdf(titulo, columnas, filas, descripcion, **pdf_kwargs)
    return None


