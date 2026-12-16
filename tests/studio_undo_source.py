import argparse, io
from pathlib import Path
from PIL import Image, ImageDraw, ImageChops
from playwright.sync_api import sync_playwright, expect, TimeoutError

def image(color):
    im=Image.new("RGB",(640,640),"white")
    ImageDraw.Draw(im).rectangle((120,120,520,520),fill=color)
    b=io.BytesIO(); im.save(b,format="PNG")
    return b.getvalue()

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("studio",type=Path)
    ap.add_argument("--expect-bug",action="store_true")
    a=ap.parse_args()
    with sync_playwright() as p:
        b=p.chromium.launch()
        page=b.new_page(accept_downloads=True)
        page.goto(a.studio.resolve().as_uri())
        def load(payload):
            page.locator("#upload").set_input_files(dict(name="source.png",mimeType="image/png",buffer=payload))
            expect(page.locator("#status")).to_contain_text("画像を読み込みました")
        def export():
            with page.expect_download(timeout=5000) as event:
                page.locator("#png-export").click()
            d=event.value
            assert d.suggested_filename=="fashion-source.png", d.suggested_filename
            return Image.open(d.path()).convert("RGB")
        def identical(im,payload):
            src=Image.open(io.BytesIO(payload)).convert("RGB")
            assert im.size==src.size
            assert ImageChops.difference(im,src).getbbox() is None
        src=image("purple")
        load(src)
        page.locator("#trace").click()
        expect(page.locator("#status")).to_contain_text("閉じた輪郭を抽出しました")
        identical(export(),src)
        page.locator("#import").set_input_files(dict(name="shape.json",mimeType="application/json",buffer=b'{"schema":"fashiondesigner.shape.v2","unit":"mm","points":[[0,0],[30,0],[30,15],[0,15]]}'))
        expect(page.locator("#status")).to_contain_text("形状JSONを読み込みました")
        page.locator("#png-export").click()
        expect(page.locator("#status")).to_contain_text("画像を先に読み込んでください")
        page.locator("#undo").click()
        if a.expect_bug:
            page.locator("#png-export").click()
            expect(page.locator("#status")).to_contain_text("画像を先に読み込んでください")
        else:
            identical(export(),src)
        other=image("teal")
        load(other)
        page.locator("#undo").click()
        identical(export(),other)
        print("verified", "baseline refuses PNG after Undo" if a.expect_bug else "candidate restores exact PNG pixels")
        b.close()
if __name__=="__main__":
    main()
