from pathlib import Path
from playwright.sync_api import sync_playwright
from PIL import Image
import sys,io
with sync_playwright() as pw:
    browser=pw.chromium.launch(channel='chrome',headless=True)
    page=browser.new_page()
    page.on('pageerror',lambda e: print('PAGE ERROR',e,flush=True))
    page.on('response',lambda r: print(r.url,r.status,r.headers.get('x-result'),flush=True) if '/lab/' in r.url else None)
    page.goto('http://127.0.0.1:3003/app',wait_until='domcontentloaded')
    buf=io.BytesIO()
    Image.open(Path(sys.prefix)/'Lib/site-packages/skimage/data/astronaut.png').crop((160,30,288,158)).save(buf,'PNG')
    page.locator('input[type=file]').set_input_files(dict(name='portrait.png',mimeType='image/png',buffer=buf.getvalue()))
    page.get_by_text('Photo Print',exact=True).click()
    page.locator('#print-width').fill('30')
    page.locator('#print-height').fill('10')
    page.locator('#target-ppi').fill('150')
    assert '54,000' in page.get_by_test_id('output-size').inner_text()
    page.get_by_test_id('print-unit-select').click()
    page.get_by_test_id('unit-mm').click()
    page.locator('#print-width').fill('254')
    page.locator('#print-height').fill('127')
    page.locator('#target-ppi').fill('75')
    page.get_by_text('Crop to fill',exact=True).click()
    page.get_by_role('button',name='Compare finishes').click()
    page.locator("a[download]").nth(5).wait_for(timeout=360000)
    text = page.locator('body').inner_text().lower()
    assert not any(t in text for t in ['comfy','pillow','esrgan','esrnet','model','vulkan','pytorch','cpu'])
    assert page.locator('select').last.input_value()=='pillow'
    print("Six previews loaded",flush=True)
    assert page.locator('a[download]').count()==6
    page.locator('input[type=range]').last.fill('3')
    assert page.locator('img[alt="Natural"]').evaluate("el=>el.style.transform")=='scale(3)'
    page.locator('select').last.select_option('light')
    page.get_by_text('Prepare print PNG').click()
    link=page.locator('a[href^="/download/"]')
    link.wait_for(timeout=90000)
    url=link.get_attribute('href')
    with page.expect_download() as dl:
        link.click()
    with Image.open(dl.value.path()) as img:
        img.load()
        print(img.size,img.info,flush=True)
        assert img.size==(750,375) and abs(img.info['dpi'][0]-75)<.1
    dl.value.delete()
    assert page.request.get('http://127.0.0.1:3003'+url).status==410
    print('PASS')
    browser.close()
