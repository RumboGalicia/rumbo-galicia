"""Genera iconos, splash y perfil de redes a partir de store/logo-rumbo-galicia.svg. Ejecutar desde la raíz del proyecto: python3 scripts/make_icon.py (requiere playwright)."""
import asyncio,re
from playwright.async_api import async_playwright
src=open('store/logo-rumbo-galicia.svg').read()
inner=re.sub(r'^<svg[^>]*>|</svg>$','',src.strip())
inner=re.sub(r'<rect width="512" height="512" rx="112" fill="#0E6B78"/>','',inner,1)
T='#0E6B78'
def svg(size,bg,scale):
    r=f'<rect width="512" height="512" fill="{bg}"/>' if bg else ''
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" viewBox="0 0 512 512">{r}<g transform="translate(256 256) scale({scale}) translate(-256 -256)">{inner}</g></svg>'
JOBS=[('assets/icon-only.png',1024,T,1.0,False),('assets/icon-foreground.png',1024,None,0.70,True),('assets/icon-background.png',1024,T,0,False),
('assets/splash.png',2732,T,0.30,False),('assets/splash-dark.png',2732,T,0.30,False),('www/icon.png',512,T,1.0,False),('store/perfil-redes.png',1024,T,0.80,False)]
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch()
        for path,size,bg,sc,tr in JOBS:
            pg=await b.new_page(viewport={'width':size,'height':size})
            s=svg(size,bg,sc) if sc else f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}"><rect width="{size}" height="{size}" fill="{bg}"/></svg>'
            await pg.set_content(f'<body style="margin:0;background:transparent">{s}</body>')
            await pg.screenshot(path=path,omit_background=tr);await pg.close()
        await b.close()
asyncio.run(main())
