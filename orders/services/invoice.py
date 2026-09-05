from io import BytesIO
from pathlib import Path

import arabic_reshaper
from bidi.algorithm import get_display

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)
BASE_DIR = Path(__file__).resolve().parent.parent

FONT_PATH = BASE_DIR / "fonts" / "Vazirmatn-Regular.ttf"

pdfmetrics.registerFont(
    TTFont(
        "Vazirmatn",
        str(FONT_PATH),
    )
)

def fa(text: str) -> str:
    reshaped = arabic_reshaper.reshape(str(text))
    return get_display(reshaped)

class InvoiceService:

    @staticmethod
    def generate(order):

        buffer = BytesIO()

        doc = SimpleDocTemplate(
            buffer,
            pagesize=A4,
        )

        styles = getSampleStyleSheet()

        elements = []
        title = styles["Heading1"]

        title.fontName = "Vazirmatn"

        title.alignment = TA_CENTER

        elements.append(
            Paragraph(
                fa("فاکتور خرید"),
                title,
            )
        )

        elements.append(
            Spacer(1, 25)
        )
        normal = styles["BodyText"]

        normal.fontName = "Vazirmatn"

        elements.append(
            Paragraph(
                fa(f"شماره سفارش : {order.id}"),
                normal,
            )
        )

        elements.append(
            Paragraph(
                fa(f"وضعیت سفارش : {order.status}"),
                normal,
            )
        )

        elements.append(
            Spacer(1, 20)
        )
        table_data = [
            [
                fa("محصول"),
                fa("تعداد"),
                fa("قیمت"),
            ]
        ]
        total = 0

        for item in order.items.all():

            total += item.price * item.quantity

            table_data.append(
                [
                    fa(item.product.name),
                    str(item.quantity),
                    f"{item.price:,}",
                ]
            )
        table = Table(
            table_data,
            colWidths=[250, 70, 120],
        )
        table.setStyle(

            TableStyle(

                [

                    ("BACKGROUND", (0, 0), (-1, 0), colors.darkblue),

                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),

                    ("FONTNAME", (0, 0), (-1, -1), "Vazirmatn"),

                    ("BOTTOMPADDING", (0, 0), (-1, 0), 10),

                    ("GRID", (0, 0), (-1, -1), 1, colors.grey),

                    ("BACKGROUND", (0, 1), (-1, -1), colors.whitesmoke),

                    ("ALIGN", (0, 0), (-1, -1), "CENTER"),

                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),

                ]

            )

        )
        elements.append(table)

        elements.append(
            Spacer(1, 30)
        )
        total_style = styles["Heading2"]

        total_style.fontName = "Vazirmatn"

        elements.append(

            Paragraph(

                fa(
                    f"جمع کل : {total:,} تومان"
                ),

                total_style,

            )

        )
        elements.append(
            Spacer(1, 40)
        )

        elements.append(

            Paragraph(

                fa(
                    "از خرید شما سپاسگزاریم."
                ),

                normal,

            )

        )
        doc.build(elements)

        pdf = buffer.getvalue()

        buffer.close()

        return pdf
