import urllib.request,re
u="https://seemeta.com/fr/brawl-stars/maps"
try:
    r=urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"brawl-stars-suivi (+https://github.com/G9G1/brawl-stars-suivi)","Accept-Language":"fr"}),timeout=40)
    h=r.read().decode('utf-8','replace');print(r.status,r.url,len(h))
except Exception as e: print(repr(e));raise SystemExit
print('tables',h.count('<table'),'h2',h.count('<h2'),'h3',h.count('<h3'))
i=h.find('<table');print(h[max(0,i-2500):i+3500])
print('=====H');print([re.sub('<[^>]+>','',x)[:80] for x in re.findall(r'<h[23][^>]*>.*?</h[23]>',h,re.S)][:200])
print('=====DATA');print(sorted(set(re.findall(r'["\'(]([^"\'() ]*?/data/[^"\'() ]+)',h)))[:40])
print('=====SCR');print(re.findall(r'<script[^>]*>',h)[:40])
