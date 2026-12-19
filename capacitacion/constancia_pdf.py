"""
Plantilla institucional de constancias (ReportLab).

Genera la constancia en tamaño carta horizontal con:
- marco con el patrón de rombos institucional,
- logotipo y leyendas del COBACH,
- nombre del participante, curso, duración, periodo y modalidad,
- folio único y código QR que lleva a la página pública de verificación.
"""
from io import BytesIO
from xml.sax.saxutils import escape

from django.conf import settings
from django.urls import reverse
from django.utils import timezone
from reportlab.graphics import renderPDF
from reportlab.graphics.barcode.qr import QrCodeWidget
from reportlab.graphics.shapes import Drawing
from reportlab.lib import colors
from reportlab.lib.pagesizes import landscape, letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfgen import canvas as rl_canvas
from reportlab.platypus import Paragraph

AZUL = colors.HexColor("#0E0D71")
AZUL_MEDIO = colors.HexColor("#3E36C8")
AZUL_PATRON = colors.HexColor("#1A1888")
GRIS = colors.HexColor("#4B5563")
LOGO = settings.BASE_DIR / "static" / "img" / "logo-cobach-azul.png"
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"]


def fecha_larga(fecha) -> str:
    return f"{fecha.day} de {MESES[fecha.month - 1]} de {fecha.year}"


def url_verificacion(constancia) -> str:
    return settings.SIGECAP_URL_PUBLICA.rstrip("/") + reverse("verificar_codigo", args=[constancia.codigo_verificacion])


def _marco(c, ancho, alto):
    """Marco azul con patrón de rombos y cruces."""
    c.setFillColor(AZUL)
    c.rect(0, 0, ancho, alto, fill=1, stroke=0)
    c.setStrokeColor(AZUL_PATRON)
    c.setFillColor(AZUL_PATRON)
    c.setLineWidth(5)
    paso = 2.2 * cm
    y = -paso
    while y < alto + paso:
        x = -paso
        while x < ancho + paso:
            p = c.beginPath()
            p.moveTo(x, y + paso / 2 - 0.15 * cm)
            p.lineTo(x + paso / 2 - 0.15 * cm, y)
            p.lineTo(x, y - paso / 2 + 0.15 * cm)
            p.lineTo(x - paso / 2 + 0.15 * cm, y)
            p.close()
            c.drawPath(p, stroke=1, fill=0)
            t = 0.12 * cm
            c.rect(x - t, y - 2.5 * t, 2 * t, 5 * t, fill=1, stroke=0)
            c.rect(x - 2.5 * t, y - t, 5 * t, 2 * t, fill=1, stroke=0)
            x += paso
        y += paso
    margen = 0.9 * cm
    c.setFillColor(colors.white)
    c.roundRect(margen, margen, ancho - 2 * margen, alto - 2 * margen, 8, fill=1, stroke=0)
    c.setStrokeColor(colors.HexColor("#C3C7FD"))
    c.setLineWidth(1.2)
    c.roundRect(margen + 0.3 * cm, margen + 0.3 * cm, ancho - 2 * margen - 0.6 * cm, alto - 2 * margen - 0.6 * cm, 6, fill=0, stroke=1)


def _qr(c, texto, x, y, tam):
    widget = QrCodeWidget(texto)
    x0, y0, x1, y1 = widget.getBounds()
    d = Drawing(tam, tam, transform=[tam / (x1 - x0), 0, 0, tam / (y1 - y0), 0, 0])
    d.add(widget)
    renderPDF.draw(d, c, x, y)


def dibujar_constancia(c, constancia):
    ancho, alto = landscape(letter)
    _marco(c, ancho, alto)
    centro = ancho / 2

    # Encabezado
    if LOGO.exists():
        c.drawImage(str(LOGO), 2.2 * cm, alto - 4.3 * cm, width=2.3 * cm, height=2.9 * cm, mask="auto", preserveAspectRatio=True)
    c.setFillColor(AZUL)
    c.setFont("Helvetica", 11)
    c.drawString(4.9 * cm, alto - 2.55 * cm, "COLEGIO DE")
    c.setFont("Helvetica-Bold", 17)
    c.drawString(4.9 * cm, alto - 3.25 * cm, "BACHILLERES DE CHIAPAS")
    c.setFont("Helvetica", 8.5)
    c.setFillColor(GRIS)
    c.drawString(4.9 * cm, alto - 3.8 * cm, "Dirección de Tecnologías e Innovación Educativa")
    c.drawString(4.9 * cm, alto - 4.2 * cm, "Departamento de Tecnologías Educativas y Procesos Digitales")

    c.setFont("Helvetica", 8)
    c.drawRightString(ancho - 2.2 * cm, alto - 2.55 * cm, "FOLIO")
    c.setFont("Helvetica-Bold", 10.5)
    c.setFillColor(AZUL)
    c.drawRightString(ancho - 2.2 * cm, alto - 3.05 * cm, constancia.folio)

    # Cuerpo
    c.setFillColor(AZUL_MEDIO)
    c.setFont("Helvetica-Bold", 10)
    c.drawCentredString(centro, alto - 5.6 * cm, "OTORGA LA PRESENTE")
    c.setFillColor(AZUL)
    c.setFont("Helvetica-Bold", 30)
    titulo = "CONSTANCIA DE ACREDITACIÓN" if constancia.tipo == "ACREDITACION" else "CONSTANCIA DE PARTICIPACIÓN"
    c.drawCentredString(centro, alto - 6.9 * cm, titulo)
    c.setFillColor(GRIS)
    c.setFont("Helvetica", 11)
    c.drawCentredString(centro, alto - 7.9 * cm, "a")

    nombre = constancia.nombre_participante.upper()
    tam = 24 if len(nombre) <= 38 else 19
    c.setFillColor(colors.HexColor("#111827"))
    c.setFont("Helvetica-Bold", tam)
    c.drawCentredString(centro, alto - 9.1 * cm, nombre)
    c.setStrokeColor(colors.HexColor("#C3C7FD"))
    c.setLineWidth(1.5)
    c.line(centro - 9 * cm, alto - 9.5 * cm, centro + 9 * cm, alto - 9.5 * cm)

    verbo = "por haber acreditado satisfactoriamente el curso" if constancia.tipo == "ACREDITACION" else "por su participación en el curso"
    texto = (
        f"{verbo}<br/><font name='Helvetica-Bold' size='15' color='#0E0D71'>«{escape(constancia.nombre_curso)}»</font><br/>"
        f"con una duración de <b>{constancia.duracion_horas} horas</b>, impartido en modalidad <b>{escape(constancia.modalidad.lower())}</b> "
        f"del <b>{escape(constancia.periodo).replace(' al ', '</b> al <b>')}</b>."
    )
    estilo = ParagraphStyle("cuerpo", fontName="Helvetica", fontSize=12, leading=20, alignment=1, textColor=GRIS)
    p = Paragraph(texto, estilo)
    w, h = p.wrap(19 * cm, 6 * cm)
    p.drawOn(c, centro - w / 2, alto - 10.4 * cm - h)

    # Pie: lugar y fecha, firma, QR
    c.setFont("Helvetica", 10)
    c.setFillColor(GRIS)
    c.drawCentredString(centro, 6.0 * cm, f"Tuxtla Gutiérrez, Chiapas, a {fecha_larga(timezone.localtime(constancia.emitida))}.")

    c.setStrokeColor(colors.HexColor("#6B7280"))
    c.setLineWidth(0.8)
    c.line(centro - 4.5 * cm, 3.6 * cm, centro + 4.5 * cm, 3.6 * cm)
    c.setFont("Helvetica-Bold", 9)
    c.setFillColor(colors.HexColor("#111827"))
    c.drawCentredString(centro, 3.15 * cm, "Jefatura del Departamento de Tecnologías")
    c.drawCentredString(centro, 2.75 * cm, "Educativas y Procesos Digitales")

    url = url_verificacion(constancia)
    _qr(c, url, ancho - 4.9 * cm, 1.9 * cm, 2.6 * cm)
    c.setFont("Helvetica", 6.5)
    c.setFillColor(GRIS)
    c.drawCentredString(ancho - 3.6 * cm, 1.6 * cm, "Escanea para verificar")
    if not constancia.vigente:
        c.saveState()
        c.setFillColor(colors.Color(0.85, 0.1, 0.1, alpha=0.25))
        c.setFont("Helvetica-Bold", 90)
        c.translate(centro, alto / 2)
        c.rotate(25)
        c.drawCentredString(0, 0, "CANCELADA")
        c.restoreState()


def generar_pdf(constancias) -> bytes:
    """Un PDF con una página por constancia."""
    buffer = BytesIO()
    c = rl_canvas.Canvas(buffer, pagesize=landscape(letter))
    c.setTitle("Constancias SIGECAP-COBACH")
    c.setAuthor("Colegio de Bachilleres de Chiapas")
    for constancia in constancias:
        dibujar_constancia(c, constancia)
        c.showPage()
    c.save()
    return buffer.getvalue()
