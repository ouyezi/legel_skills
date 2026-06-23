from docx import Document
from docx.shared import Inches
from PIL import Image
from pathlib import Path

out = Path(__file__).parent / "sample_tender.docx"
img = Path(__file__).parent / "sample.png"
Image.new("RGB", (100, 50), color="white").save(img)

doc = Document()
doc.add_paragraph("投标有效期：90天")
doc.add_paragraph("投标保证金：50000元")
doc.add_paragraph("售后服务：签收后7天内可申请退换货")
doc.add_picture(str(img), width=Inches(1.5))
doc.save(out)
