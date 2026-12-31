"""Append-only channel memory and editorial checks."""
import json, re, hashlib
from pathlib import Path
from difflib import SequenceMatcher

PREFS=dict(titles=dict(prefer_single_sentence=True,preferred_character_range=[45,65],
    avoid_colons=True,avoid_em_dashes=True,preserve_character_spelling=True),
    thumbnails=dict(genuine_frames_only=True,allow_custom_fonts=True,prefer_emotional_expression=True,
    allow_text_free=True,maximum_default_words=4),export=dict(width=3840,height=2160,red_border=True,format='jpg'))
WEIGHTS=dict(curiosity=25,emotion=20,audience=15,specificity=15,clarity=10,originality=10,visual=5)
FILES=['packaging_history','experiments','rejected_concepts']

def load(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))

def rows(path):
    if path.exists():
        for s in path.read_text(encoding='utf-8-sig').splitlines():
            if s.strip(): yield json.loads(s)

def append(path,record):
    key=hashlib.sha256(json.dumps(record,sort_keys=True).encode()).hexdigest()
    if any(r.get('_key')==key for r in rows(path)): return
    with path.open('a',encoding='utf8') as f:
        print(json.dumps(dict(record,_key=key),ensure_ascii=False),file=f)

def channel(root):
    d=root/'_Channel'
    d.mkdir(exist_ok=True)
    for name in FILES: (d/(name+'.jsonl')).touch(exist_ok=True)
    for name,content in [('preferences.json',json.dumps(PREFS,indent=2)),
                         ('creative_lessons.md','# Channel lessons\n\nSeparate observations from hypotheses. Cite video IDs and dates.')]:
        if not (d/name).exists(): (d/name).write_text(content+'\n',encoding='utf8')
    return d

def record(p,b):
    published=p/'Notes/published.json'
    if not published.exists(): return
    from thumbnail_pipeline import filenames
    names=load(published)
    if names!=filenames(b['designs']):
        print('Skipping unpublished changes',p)
        return
    path=channel(p.parent)/'packaging_history.jsonl'
    for x in b['designs']:
        k=x['id']
        if k not in names or not (p/'Final Thumbnails'/names[k]).is_file(): continue
        append(path,dict(project=p.name,url=b.get('url'),file=names[k],status='local export',
            shortlisted=k in b.get('ranked_ids',[]),**{f:x.get(f) for f in
            ('id','title','headline','hook','frames','characters','emotion','composition','font')}))

def video_id(url):
    m=re.search(r'(?:youtu\.be/|[?&]v=)([\w-]{11})(?:[?&#/]|$)',url or '')
    if not m: raise ValueError('Supply a valid video URL')
    return m[1]

def report(p,b,file):
    data=load(file)
    if video_id(data['video_url'])!=video_id(b['url']): raise ValueError('Wrong video')
    if not data['verdict'].strip() or not data['variants']: raise ValueError('Missing results')
    for v in data['variants']:
        share=v['watch_time_share_percent']
        if not v['title'].strip() or (share is not None and (type(share) not in (int,float) or not 0<=share<=100)):
            raise ValueError('Use exact titles and numeric percentages or null')
    append(channel(p.parent)/'experiments.jsonl',data)
    print(data['verdict'])

def similar(root,query):
    def tokens(s): return re.findall(r'\w+',s.casefold())
    def score(s):
        a,b=tokens(query),tokens(s)
        overlap=len(set(a)&set(b))/max(1,len(set(a)|set(b)))
        return max(overlap,SequenceMatcher(None,a,b).ratio())
    found=[]
    for name in FILES:
        for row in rows(root/'_Channel'/(name+'.jsonl')):
            for x in row.get('variants',[row]):
                fields=[x.get(k) or '' for k in ['title','headline','hook','frames']]
                rank=max(map(score,fields))
                found.append((rank,name,row.get('url') or row.get('video_url'),fields[:2],
                              row.get('verdict') or row.get('reason'),x.get('watch_time_share_percent')))
    return sorted(found,key=lambda x:-x[0])[:10]

def concepts(p,b,file):
    data=load(file)
    candidates=data['candidates']
    picks=data['selected']
    if not 15<=len(candidates)<=20 or len({x['title'].strip().casefold() for x in candidates})!=len(candidates):
        raise ValueError('Supply 15–20 distinct candidates')
    if len(set(picks))!=3 or len(picks)!=3: raise ValueError('Select three distinct IDs')
    if len({x['id'] for x in candidates})!=len(candidates) or not set(picks)<={x['id'] for x in candidates}:
        raise ValueError('Check candidate IDs')
    for k in ('belief','challenge','character','stakes','curiosity','payoff'):
        if not data['audience'][k].strip(): raise ValueError(k)
    for x in candidates:
        if not x['title'].strip() or not x['evidence'].strip() or not x['payoff'].strip():
            raise ValueError('Missing source support')
        scores=x['scores']
        if set(scores)!=set(WEIGHTS) or any(type(scores[k])!=int or not 0<=scores[k]<=v for k,v in WEIGHTS.items()):
            raise ValueError(WEIGHTS)
        x['editorial_total']=sum(scores.values())
        if x['id'] in picks:
            for k in ('question','visual','difference'):
                if not x[k].strip(): raise ValueError(k)
            print(x['id'],x['editorial_total'],x['title'],similar(p.parent,x['title'])[:2])
    append(p/'Notes/concepts.jsonl',dict(data,video_url=b['url']))

def history(a):
    if a.index:
        channel(a.root)
        for f in a.root.glob('*/Design/brief.json'):
            p=f.parents[1]
            b=load(f)
            if (p/'Notes/published.json').exists(): record(p,b)
    if a.query:
        for result in similar(a.root,a.query): print(*result)
    else:
        for name in FILES: print(name,sum(1 for _ in rows(a.root/'_Channel'/(name+'.jsonl'))))
