# Optional browser regression: Python playwright, Pillow, NumPy; install Chromium with playwright.
import io,json
import numpy as np
from PIL import Image,ImageDraw
from playwright.sync_api import sync_playwright
from pathlib import Path
from sys import argv
from os import environ
root=Path(__file__).resolve().parents[1]
doc=Path(argv[1] if len(argv)>1 else root/'image-to-pattern.html').read_text(encoding='utf-8')
shapes={'rectangle':[(80,80,620,620)],'u-notch':[(80,80,200,620),(500,80,620,620),(200,520,500,620)],'e-notch':[(80,80,180,620),(180,80,620,180),(180,301,620,400),(180,520,620,620)]}
with sync_playwright() as p:
 b=p.chromium.launch(executable_path=environ.get('CHROMIUM_EXECUTABLE'),args=['--no-sandbox'])
 for label in ['outline']:
  for name,rects in shapes.items():
   page=b.new_page(accept_downloads=True); page.set_default_timeout(5000);page.set_content(doc)
   im=Image.new('RGB',(700,700),'white'); d=ImageDraw.Draw(im)
   for x,y,X,Y in rects:d.rectangle((x,y,X-1,Y-1),fill='black')
   out=io.BytesIO(); im.save(out,format='PNG')
   page.locator('#file').set_input_files({'name':name+'.png','mimeType':'image/png','buffer':out.getvalue()})
   page.wait_for_function("document.querySelector('#view').getContext('2d').getImageData(100,100,1,1).data[0]===0")
   page.locator('#extract').click()
   def download(sel):
    with page.expect_download() as v:page.locator(sel).click()
    return open(v.value.path()).read()
   s=json.loads(download('#json'));pts=s['points']; svg=download('#svg')
   assert s['schema']=='fashiondesigner.shape.v1' and (s['width'],s['height'],s['units'])==(700,700,'px')
   assert '<path d="'+' '.join(('L' if i else 'M')+' '.join(map(str,xy)) for i,xy in enumerate(pts))+' Z"' in svg
   pred=Image.new('1',(1400,1400));ImageDraw.Draw(pred).polygon([(2*x,2*y) for x,y in pts],fill=1)
   pred=np.asarray(pred)[1::2,1::2];target=np.asarray(im)[:,:,0]==0
   score=(pred&target).sum()/(pred|target).sum();print(label,name,len(pts),round(score,6),flush=True)
   assert score==1.0
   page.locator('#view').click(position={'x':1,'y':1})
   assert len(json.loads(download('#json'))['points'])==len(pts)+1
   page.close()
