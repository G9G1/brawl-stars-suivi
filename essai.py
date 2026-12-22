import json,classement as c
r=c.analyser(c.telecharger());print('VALIDE',c.valide(r),{m:len(v) for m,v in r.items()});print('JSON'+json.dumps(r,separators=(',',':'),ensure_ascii=False))
