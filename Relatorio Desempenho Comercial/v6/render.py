import sys, subprocess, os
from PIL import Image

EDGE = r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe'
src, slides = sys.argv[1], [int(x) for x in sys.argv[2].split(',')]
os.makedirs('prev', exist_ok=True)
html = open(src, encoding='utf-8').read()
for s in slides:
    for t in range(1, 5):
        h = html.replace('</body>', f'<script>addEventListener("load",()=>setTimeout(()=>go({s - 1}),{t * 700}))</script></body>')
        hp = os.path.abspath(f'prev/s{s}.html'); pp = os.path.abspath(f'prev/s{s}.png')
        open(hp, 'w', encoding='utf-8').write(h)
        subprocess.run([EDGE, '--headless=new', '--disable-gpu', '--hide-scrollbars', '--window-size=1440,810',
                        f'--virtual-time-budget={10000 + t * 4000}', f'--screenshot={pp}', 'file:///' + hp.replace('\\', '/')],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        px = Image.open(pp).convert('RGB').getpixel((720, 140))
        if sum(px) > 600 or s in (1, len(html.split('<section')) - 1):
            break
    print(s, 'ok' if sum(px) > 600 else 'escuro')
