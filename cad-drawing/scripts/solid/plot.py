from pathlib import Path
import sys
import random
# Reproduce ezdxf hatch-origin jitter when independently replotting.
random.seed(12345)
out=Path(sys.argv[1]).resolve()
work=out.parent/"cache"
work.mkdir(exist_ok=True)
import ezdxf
from ezdxf.fonts import fonts
from ezdxf.addons.drawing import Frontend, RenderContext, layout, pymupdf, config
from ezdxf.addons.drawing.properties import LayerProperties
import pymupdf as pdf
from fontTools.ttLib import TTFont
import json
style=json.loads((out/'template.json').read_text())
import os
font=work/'NotoSansCJKsc-Regular.otf'
if not font.exists():
    TTFont(os.getenv("RD_FONT","/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"),fontNumber=2).save(font)
fonts.font_manager.build([str(work)])
doc=ezdxf.readfile(out/'assembly.dxf')
doc.styles.get('CN').dxf.font=font.name
ctx=RenderContext(doc)
ctx.set_current_layout(doc.modelspace())
colors=style['ink']
def override(layers):
    for l in layers:l.color=colors.get(l.layer.upper(),'#112738')
ctx.set_layer_properties_override(override)
backend=pymupdf.PyMuPdfBackend()
cfg=config.Configuration(background_policy=config.BackgroundPolicy.WHITE)
Frontend(ctx,backend,config=cfg).draw_layout(doc.modelspace())
data=backend.get_pdf_bytes(layout.Page(1189,841),settings=layout.Settings(fit_page=False,scale=1))
with pdf.open(stream=data,filetype='pdf') as f:
    page=f[0];width,height=(x*72/25.4 for x in style['sheet'])
    factor=width/page.rect.width
    dy=height-page.rect.height*factor
    page.clean_contents()
    stream=page.get_contents()[0]
    matrix=f'{factor:.10f} 0 0 {factor:.10f} 0 {dy:.10f} cm\n'.encode()
    f.update_stream(stream,matrix+page.read_contents())
    page.set_mediabox(pdf.Rect(0,0,width,height))
    f.save(out/'assembly.pdf',deflate=True)
with pdf.open(out/'assembly.pdf') as f:
    page=f[0]
    page.get_pixmap(dpi=103).save(str(out/'sheet.png'))
