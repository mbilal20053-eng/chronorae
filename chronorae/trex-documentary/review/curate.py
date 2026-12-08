import json,shutil,collections
from pathlib import Path
BS=chr(92)
keys=json.load(open('review/order.json')); m=json.load(open('assets/manifest.json',encoding='utf-8'))
T={
"skeleton_full":[6,28,27,61,62,74,77,78,79,80,81,87,228,231,230],
"skull_trex":[7,8,9,26,66,70,71,73,76,82,83,84,85,86,88,89,229,232,96],
"teeth":[5,72,105,106],
"relatives":[1,2,10,11,12,13,14,15,16,17,18,19,20,21,30],
"hell_creek_fauna":[3,4,50,38,39,147,148,168,169],
"seaway":[53,44,59],
"badlands":[47,48,49,156,234,235,236,237,64,65],
"flora":[40,56],
"reptiles":[34,35,90,91,93,94,107,111,175,191,192,131,132,140,150],
"birds_senses":[113,114,116,117,118,119,120,121,130,139,137],
"mammals":[136,143,144,146,151,153,154,155,159,160,128,122,133,134],
"history":[0,67],
"field":[158,212,213,217,223,224,225,226],
"trackway":[123],
"eggs":[164,166],
"feather_skin":[173,174,176,178,179,180,181,182],
"histology":[170,171,189],
"anatomy_other":[63,69,68],
"extinction":[194,195,196,197,198,199,200,201,202,203,204,206,207,210,211],
"night_sky":[242,243,244],
}
out=Path('assets/library')
if out.exists(): shutil.rmtree(out)
lib={}
for topic,idx in T.items():
    (out/topic).mkdir(parents=True)
    for i in idx:
        k=keys[i]; v=m[k]
        dst=out/topic/(k+'.jpg'); shutil.copy(v['file'],dst)
        lib[k]=dict(v, topic=topic, file=str(dst).replace(BS,'/'))
print(len(lib),'kept of',len(keys))
json.dump(lib,open('assets/library_manifest.json','w',encoding='utf-8'),indent=1,ensure_ascii=False)
lines=["IMAGE CREDITS (all CC0, public domain, or CC BY; sourced via Openverse)",""]
for k,v in sorted(lib.items(), key=lambda kv:(kv[1]['topic'],kv[0])):
    lines.append('- "%s" by %s | %s %s | %s'%(v['title'],v['creator'] or 'unknown',v['license'].upper(),v['license_version'],v['page']))
Path('credits.txt').write_text(chr(10).join(lines),encoding='utf-8')
print(collections.Counter(v['license'] for v in lib.values()))
