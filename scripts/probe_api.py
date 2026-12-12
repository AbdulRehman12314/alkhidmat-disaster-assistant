import urllib.request, re, sys, concurrent.futures
sys.stdout.reconfigure(encoding='utf-8')
UA = {'User-Agent': 'Mozilla/5.0'}
html = urllib.request.urlopen(urllib.request.Request(
    'https://alkhidmat.org/about-us/introduction', headers=UA), timeout=30).read().decode('utf-8', 'ignore')
srcs = re.findall(r'<script[^>]+src="([^"]+)"', html)

def grab(s):
    try:
        return urllib.request.urlopen(urllib.request.Request('https://alkhidmat.org' + s, headers=UA), timeout=20).read().decode('utf-8', 'ignore')
    except Exception:
        return ''

eps = set()
with concurrent.futures.ThreadPoolExecutor(8) as ex:
    for js in ex.map(grab, srcs):
        for m in re.findall(r'["\']((?:v\d+/)?[a-zA-Z][a-zA-Z0-9_\-]*(?:/[a-zA-Z0-9_\-{}$.]+)+)["\']', js):
            eps.add(m)

for e in sorted(eps):
    print(e)
