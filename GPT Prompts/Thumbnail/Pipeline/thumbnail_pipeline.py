"""Local long-form thumbnail workflow. See Thumbnail_Pipeline.md."""
import argparse, datetime, html, json, math, os, re, shutil, subprocess, tempfile
from pathlib import Path
from urllib.parse import quote
from PIL import Image, ImageDraw

ROOT = Path("F:/Scratch/thumbnails")
CROP = Path("F:/GitHub/Small-Scripts/Programming/crop.py")
HERE = Path(__file__).resolve().parent

def clean(s):
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', '', s).strip(' .')
    if not name or re.match(r'(?i)^(con|nul|aux|prn|com\d|lpt\d)(\.|$)', name):
        raise ValueError(f"Invalid Windows name: {s}")
    return name

def save(p, data):
    p.write_text(json.dumps(data, ensure_ascii=False, indent=2)+'\n', encoding='utf8')

def run(*args):
    subprocess.run(list(map(str,args)), check=True)

def init(a):
    p = a.root / clean(a.title)
    p.mkdir(parents=True, exist_ok=False)
    for sub in ['Source/Captions','Design','Review/Scouting','Notes','Final Thumbnails']:
        (p/sub).mkdir(parents=True, exist_ok=True)
    shutil.copyfile(HERE/'Thumbnail_Layouts.html', p/'Design/layouts.html')
    save(p/'Design/brief.json', dict(title=a.title,url=a.url,previous_test='',recommendation='',ranked_ids=[],
        designs=[dict(id='A1',title='',headline='',hook='',evidence='',frames='',qa='')]))
    (p/'Notes/Production.md').write_text('# Production log\n',encoding='utf8')
    print(p)

def transcript(p,srt):
    blocks = re.split(r'\n\s*\n',srt.read_text(encoding='utf-8-sig').strip())
    lines,para,prev = [],'',None
    for block in blocks:
        m = re.search(r'(\d\d:\d\d:\d\d)[,.]\d+ --> .*\n([\s\S]+)',block)
        if not m: continue
        body = html.unescape(re.sub('<[^>]*>','',m[2])).splitlines()
        body = [x.strip() for x in body if x.strip()]
        if not body: continue
        words = body[1:] if prev==body[0] and len(body)>1 else body
        prev = body[-1]
        if not para: para = '['+m[1]+']'
        para += ' '+' '.join(words)
        if len(para)>320 and (para.endswith(('.', '?','!')) or len(para)>650):
            lines.append(para)
            para=''
    if para: lines.append(para)
    if not lines: raise ValueError('No usable SRT cues')
    out=p/'Source/script.txt'
    with out.open('x',encoding='utf8') as f: f.write('\n\n'.join(lines)+'\n')
    print(out, lines[-1][-100:])

def captions(p,a,b):
    dest=p/'Source/Captions'
    if (p/'Source/script.txt').exists(): raise FileExistsError('Preserve or archive the current transcript first')
    if a.srt:
        target=dest/a.srt.name
        if a.srt.resolve()!=target.resolve():
            if target.exists(): raise FileExistsError(target)
            shutil.copy2(a.srt,target)
        return transcript(p,target)
    if not b['url'].startswith(('https://youtu.be/','https://www.youtube.com/','https://youtube.com/')):
        raise ValueError('Set the YouTube URL in brief.json or supply --srt')
    with tempfile.TemporaryDirectory() as tmp:
        for flag in ['--write-subs','--write-auto-subs']:
            run('yt-dlp','--ignore-config','--no-playlist','--skip-download',flag,
                '--sub-langs','en,en-en,en-US,en-GB,en-orig','--sub-format','vtt',
                '-o',Path(tmp)/'%(id)s.%(ext)s',b['url'])
            files=list(Path(tmp).glob('*.vtt'))
            if files:
                for f in files:
                    if (dest/f.name).exists(): raise FileExistsError(dest/f.name)
                    shutil.copy2(f,dest)
                src=min(files,key=lambda f: (not f.name.endswith('.en-orig.vtt'),len(f.name)))
                srt=dest/src.with_suffix('.srt').name
                run('ffmpeg','-nostdin','-v','error','-n','-i',src,srt)
                print(flag,src.name)
                return transcript(p,srt)
    raise SystemExit('No English captions. Transcribe authorized audio and use captions --srt.')

def frames(p,a):
    if a.backend=='powershell':
        from thumbnail_frames import process
        return process(p,a,clean(a.tag))
    import cv2
    cap=cv2.VideoCapture(str(a.video.resolve()))
    if not cap.isOpened(): raise ValueError(a.video)
    tag=clean(a.tag)
    if a.action=='scout':
        if a.step<=0 or not 0<=a.start<a.end: raise ValueError('Invalid range')
        count=math.ceil((a.end-a.start)/a.step)
        if count>240: raise ValueError('Use narrower ranges or a larger step')
        times=[a.start+i*a.step for i in range(count)]
        sheet=Image.new('RGB',(1200,135*math.ceil(count/5)))
        target=p/'Review/Scouting'/f'{tag}.jpg'
        if target.exists(): raise FileExistsError(target)
    else:
        times=a.seconds
    for i,t in enumerate(times):
        if t<0: raise ValueError(t)
        cap.set(cv2.CAP_PROP_POS_MSEC,t*1000)
        ok,frame=cap.read()
        if not ok: raise ValueError(f'No frame at {t}s')
        if a.action=='scout':
            tile=Image.fromarray(cv2.resize(frame,(240,135))[:,:,::-1])
            ImageDraw.Draw(tile).text((4,3),f'{t:g}s',stroke_width=2,stroke_fill='black')
            sheet.paste(tile,(i%5*240,i//5*135))
        else:
            f=p/'Design'/f'{tag}-{t:.3f}.png'
            with f.open('xb') as out: out.write(cv2.imencode('.png',frame)[1])
            with (p/'Notes/frames.jsonl').open('a',encoding='utf8') as log:
                print(json.dumps(dict(file=f.name,source=str(a.video.resolve()),seconds=t)),file=log)
    cap.release()
    if a.action=='scout': sheet.save(target,quality=94)

def filenames(items):
    result={}
    stems=[clean(x['title']) for x in items]
    for x,s in zip(items,stems):
        key=x['id']
        if not re.fullmatch('[A-Za-z0-9_-]+',key) or key in result: raise ValueError(key)
        if sum(v.casefold()==s.casefold() for v in stems)>1: s+=' - '+key
        result[key]=s+'.jpg'
    if not result or len(set(n.casefold() for n in result.values()))!=len(result):
        raise ValueError('Missing or conflicting output names')
    return result

def sheets(paths,folder):
    for w in [480,320,160]:
        h=w*9//16
        cols=min(2,len(paths))
        canvas=Image.new('RGB',((w+6)*cols,(h+6)*math.ceil(len(paths)/cols)),'#181421')
        for i,path in enumerate(paths):
            with Image.open(path) as im:
                if im.size!=(3840,2160) or im.format!='JPEG': raise ValueError(path)
                canvas.paste(im.resize((w,h),Image.Resampling.LANCZOS),(i%cols*(w+6)+3,i//cols*(h+6)+3))
        canvas.save(folder/f'{w}.jpg',quality=95)

def select_ids(names, only):
    ids = only or list(names)
    if len(set(ids)) != len(ids) or any(k not in names for k in ids):
        raise ValueError(f'Use distinct design IDs from {list(names)}')
    return ids


def render(p,a,b):
    from playwright.sync_api import sync_playwright
    names=filenames(b['designs'])
    ids=select_ids(names,a.only)
    pair_markdown(b,names)
    out=p/'Review'/datetime.datetime.now().strftime('Draft-%Y%m%d-%H%M%S-%f')
    out.mkdir()
    with tempfile.TemporaryDirectory(dir=out) as temp:
        d=Path(temp)
        with sync_playwright() as pw:
            browser=pw.chromium.launch(channel='chrome')
            page=browser.new_page(viewport={'width':1920,'height':1080},device_scale_factor=2)
            page.route('**/*',lambda r:r.continue_() if r.request.url.startswith('file:') else r.abort())
            page.goto((p/'Design/layouts.html').as_uri())
            page.evaluate('document.fonts.ready.then(()=>true)')
            if not page.evaluate('Array.from(document.images).every(i=>i.naturalWidth>0)'):
                raise ValueError('Missing frame')
            keys=page.locator('section').evaluate_all('els=>els.map(e=>e.id)')
            if sorted(keys)!=sorted(names): raise ValueError(f'HTML IDs {keys} must match brief IDs')
            for k in ids:
                el=page.locator(f'section[id="{k}"]')
                if el.evaluate('e=>e.offsetWidth!==1920 || e.offsetHeight!==1080'):
                    raise ValueError('Check layout dimensions: '+k)
                if el.locator('[data-too-long]').count():
                    raise ValueError(f'{k}: shorten headline for mobile')
                actual=' '.join(el.inner_text().split())
                expected=' '.join(next(x for x in b['designs'] if x['id']==k).get('headline','').split())
                if actual!=expected:
                    raise ValueError(f'{k}: rendered text {actual!r} differs from brief {expected!r}')
                font=next(x for x in b['designs'] if x['id']==k).get('font')
                if actual:
                    cdp=page.context.new_cdp_session(page)
                    cdp.send('DOM.enable')
                    cdp.send('CSS.enable')
                    root=cdp.send('DOM.getDocument')['root']['nodeId']
                    node=cdp.send('DOM.querySelector',dict(nodeId=root,selector=f'section[id="{k}"]'))['nodeId']
                    children=cdp.send('DOM.querySelectorAll',dict(nodeId=node,selector='*'))['nodeIds']
                    fonts=[font_info for child in [node]+children for font_info in
                           cdp.send('CSS.getPlatformFontsForNode',dict(nodeId=child))['fonts']]
                    print(k,'actual fonts:',sorted({item['familyName'] for item in fonts}))
                    cdp.detach()
                    if font and {font.casefold()}!={x['familyName'].casefold() for x in fonts}:
                        raise ValueError(f'{k}: expected {font}, observed {fonts}')
                el.screenshot(path=d/(k+'.png'))
            browser.close()
        run(os.sys.executable,a.crop,*[d/(k+'.png') for k in ids],'-q','95','--output-format','jpg','-b')
        for k in ids: shutil.copyfile(d/(k+'_processed.jpg'),out/(k+'.jpg'))
    sheets([out/(k+'.jpg') for k in ids],out)
    from thumbnail_layouts import review
    review(out,ids)
    save(out/'snapshot.json',dict(ids=ids,brief=b,layout=(p/'Design/layouts.html').read_text(encoding='utf8')))
    print(out)

def pair_markdown(b, names, project=None):
    items={x['id']:x for x in b['designs']}
    picks=b.get('ranked_ids',[])
    if (not isinstance(picks,list) or len(picks)>3 or
            any(not isinstance(k,str) or k not in items for k in picks)
            or len(set(picks))!=len(picks)):
        raise ValueError('ranked_ids must contain up to three distinct design IDs')
    base='Final%20Thumbnails/'
    if project is not None:
        base=quote((project/'Final Thumbnails').resolve().as_posix(),safe='/:')+'/'
    lines=['## Recommended A/B/C test' if picks else '## Thumbnail and title pairs']
    for i,k in enumerate(picks+[k for k in items if k not in picks]):
        item=items[k]
        if picks and i==len(picks):
            lines.append('## Reserve candidates')
        label=['🥇','🥈','🥉'][i]+' ' if i<len(picks) else ''
        title=html.escape(item['title'],quote=False)
        alt=(item.get('headline') or 'Text-free').replace('[','(').replace(']',')')
        lines.extend([f"### {label}{k} — {title}", f"![{k} · {alt}]({base}{quote(names[k])})"])
    if b.get('recommendation'):
        lines.append(b['recommendation'])
    return '\n\n'.join(lines)


def show_pairs(p,b):
    names=filenames(b['designs'])
    published=json.loads((p/'Notes/published.json').read_text(encoding='utf8'))
    if names!=published or any(not (p/'Final Thumbnails'/n).is_file() for n in names.values()):
        raise ValueError('Check published titles and JPGs before showing recommendations')
    print(pair_markdown(b,names,p))


def publish(p,a,b):
    items=b['designs']
    names=filenames(items)
    pairs=pair_markdown(b,names)
    draft=a.draft.resolve()
    if draft.parent!=p/'Review' or not draft.name.startswith('Draft-'): raise ValueError('Select a project draft')
    snap=json.loads((draft/'snapshot.json').read_text(encoding='utf8'))
    ids=snap['ids']
    old=snap['brief']['designs']
    if snap['layout']!=(p/'Design/layouts.html').read_text(encoding='utf8') or \
        [(x['id'],x['title']) for x in old]!=[(x['id'],x['title']) for x in items]:
        raise ValueError('Layout or titles changed. Render a fresh draft.')
    if any(x.get('headline','')!=y.get('headline','') for x,y in zip(old,items)):
        raise ValueError('Headline changed. Render a fresh draft.')
    final=p/'Final Thumbnails'
    state=p/'Notes/published.json'
    previous=json.loads(state.read_text(encoding='utf8')) if state.exists() else {}
    if any(clean(n)!=n or not n.endswith('.jpg') for n in previous.values()): raise ValueError('Invalid publication record')
    if not ids or any(k not in names for k in ids): raise ValueError('Invalid draft IDs')
    if not (p/'Source/script.txt').is_file(): raise ValueError('Missing transcript')
    for x in items:
        k=x['id']
        if not all(x.get(f,'').strip() for f in ('hook','evidence','frames','qa')): raise ValueError('Complete notes and visual QA for '+k)
        if k not in ids and previous.get(k)!=names[k]: raise ValueError('Run a full render for new titles or IDs')
    if set(f.name for f in final.glob('*.jpg'))!=set(previous.values()):
        raise ValueError('Final folder differs from the publication record. Reconcile manually.')
    if not previous and (p/'README.md').exists(): raise FileExistsError('Existing README')
    inputs=[draft/(k+'.jpg') if k in ids else final/n for k,n in names.items()]
    sheets(inputs,draft)
    archive=p/'Archive'/draft.name
    archive.mkdir(parents=True)
    for f in [p/'README.md',state,*[final/n for k,n in previous.items() if k in ids or k not in names]]:
        if f.exists(): shutil.copy2(f,archive/f.name)
    for k,n in previous.items():
        if n not in names.values(): (final/n).unlink()
    for k in ids: shutil.copy2(draft/(k+'.jpg'),final/names[k])
    for w in [480,320,160]: shutil.copy2(draft/f'{w}.jpg',p/'Review'/f'{w}.jpg')
    save(state,names)
    lines=['# '+b['title'],b['url'],'[Transcript](Source/script.txt) · [Production log](Notes/Production.md) · [Mobile](Review/160.jpg)',
           pairs,'## All designs in brief order','![All designs](Review/480.jpg)',
           '## Previous results',b['previous_test'] or 'No report supplied.']
    (p/'README.md').write_text('\n\n'.join(lines)+'\n',encoding='utf8')
    with (p/'Notes/Production.md').open('a',encoding='utf8') as log:
        print('\n##',draft.name,'·',a.note,file=log)
        for x in items:
            if x['id'] in ids:
                print('\n###',x['id'],x['title'],file=log)
                for field in ('headline','hook','evidence','frames','qa'): print('-',field,'—',x[field],file=log)
    try: memory.record(p,b)
    except Exception as e: print('Local export complete. Reindex channel history after fixing:',e)
    print(final)

import thumbnail_history as memory

def doctor(a):
    from thumbnail_frames import decode
    for tool in ['pwsh','ffmpeg','ffprobe','yt-dlp']:
        path=shutil.which(tool)
        if not path: raise FileNotFoundError(tool)
        print(tool,path)
    for path in [CROP,HERE/'thumbnail_frame.ps1',a.video]:
        if not path.is_file(): raise FileNotFoundError(path)
    subprocess.run(['ffprobe','-v','error','-select_streams','v:0','-show_entries',
        'stream=width,height:stream_side_data=rotation',str(a.video)],check=True,timeout=20)
    with tempfile.TemporaryDirectory() as d:
        decode(a.video.resolve(),a.seconds,Path(d)/'probe.png',30)
    subprocess.run([os.sys.executable,'-B',str(HERE/'thumbnail_browser_check.py'),*a.font],check=True,timeout=45)

def check_fonts(fonts):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel='chrome')
        page=browser.new_page()
        for font in fonts:
            available=page.evaluate('async f=>{try{await new FontFace("Probe", "local("+JSON.stringify(f)+")").load();return true}catch{return false}}',font)
            print(font,'available' if available else 'missing')
        browser.close()
    print('Chrome and frame probe OK')

def validate(p,b):
    names=filenames(b['designs'])
    pair_markdown(b,names)
    final=p/'Final Thumbnails'
    if names!=memory.load(p/'Notes/published.json') or set(names.values())!={f.name for f in final.iterdir()}:
        raise ValueError('Export names differ')
    if not (p/'Source/script.txt').is_file(): raise ValueError('Missing transcript')
    for x in b['designs']:
        if not all(x.get(k,'').strip() for k in ['hook','evidence','frames','qa']): raise ValueError(x['id'])
        path=final/names[x['id']]
        with Image.open(path) as im:
            im.load()
            if im.format!='JPEG' or im.size!=(3840,2160) or path.stat().st_size>=2000000: raise ValueError(path)
            for point in [(20,20),(3820,20),(20,2140),(3820,2140),(1920,60),(100,1080),(3740,1080),(1920,2100)]:
                r,g,blue=im.getpixel(point)
                if r<200 or max(g,blue)>60: raise ValueError(f'Check border {path}')
    print('Verified',len(names),'exports. Visually confirm a single border and layout.')

def compare(p,b,other):
    images=[]
    for folder in [p,other]:
        if (folder/'published.json').is_file():
            for k,name in memory.load(folder/'published.json').items():
                if Path(name).name!=name: raise ValueError(name)
                print(len(images)+1,folder.name,k,name)
                images.append(folder/name)
            continue
        ref=memory.load(folder/'Design/brief.json')
        names=filenames(ref['designs'])
        if names!=memory.load(folder/'Notes/published.json'): raise ValueError('Unpublished changes')
        for k in ref.get('ranked_ids') or list(names):
            print(len(images)+1,folder.name,k,names[k])
            images.append(folder/'Final Thumbnails'/names[k])
    out=p/'Review'/datetime.datetime.now().strftime('Compare-%Y%m%d-%H%M%S-%f')
    out.mkdir()
    sheets(images,out)
    print(out)

def main():
    cli=argparse.ArgumentParser(description=__doc__)
    subs=cli.add_subparsers(dest='action',required=True)
    init_cmd=subs.add_parser('init')
    init_cmd.add_argument('title')
    init_cmd.add_argument('--url',required=True)
    init_cmd.add_argument('--root',type=Path,default=ROOT)
    diag=subs.add_parser('doctor')
    diag.add_argument('video',type=Path)
    diag.add_argument('--seconds',type=float,default=1)
    diag.add_argument('--font',nargs='+',default=['Impact','Anton','Arial'])
    hist=subs.add_parser('history')
    hist.add_argument('query',nargs='?')
    hist.add_argument('--index',action='store_true')
    hist.add_argument('--root',type=Path,default=ROOT)
    for name in ['resume','report','concepts','reject','compare','validate','captions','scout','extract','render','publish','pairs','grid','compose']:
        cmd=subs.add_parser(name)
        cmd.add_argument('project',type=Path)
        if name in ('report','concepts','compare'): cmd.add_argument('file',type=Path)
        if name=='reject':
            cmd.add_argument('title')
            cmd.add_argument('reason')
        if name in ('scout','extract','resume'): cmd.add_argument('--timeout',type=int,default=30)
        if name in ('scout','extract'): cmd.add_argument('--new-job',action='store_true')
        if name in ('scout','extract'): cmd.add_argument('--backend',choices=['powershell','opencv'],default='powershell')
        if name=='grid': cmd.add_argument('files',nargs='+')
        if name=='compose': cmd.add_argument('--apply',action='store_true')
        if name=='captions': cmd.add_argument('--srt',type=Path)
        if name in ['scout','extract']:
            cmd.add_argument('video',type=Path)
            cmd.add_argument('tag')
            if name=='scout':
                for f in ['start','end','step']: cmd.add_argument(f,type=float)
            else: cmd.add_argument('seconds',nargs='+',type=float)
        if name=='render':
            cmd.add_argument('--only',nargs='+')
            cmd.add_argument('--crop',type=Path,default=CROP)
        if name=='publish':
            cmd.add_argument('draft',type=Path)
            cmd.add_argument('--note',required=True)
    a=cli.parse_args()
    if a.action=='init':return init(a)
    if a.action=='doctor': return doctor(a)
    if a.action=='history': return memory.history(a)
    p=a.project.resolve()
    b=json.loads((p/'Design/brief.json').read_text(encoding='utf-8-sig'))
    if a.action=='validate': return validate(p,b)
    if a.action=='compare': return compare(p,b,a.file)
    if a.action=='resume':
        from thumbnail_frames import resume
        return resume(p,a,clean)
    if a.action=='report': return memory.report(p,b,a.file)
    if a.action=='concepts': return memory.concepts(p,b,a.file)
    if a.action=='reject':
        return memory.append(memory.channel(p.parent)/'rejected_concepts.jsonl',
                             dict(url=b['url'],title=a.title,reason=a.reason))
    if a.action=='grid':
        from thumbnail_layouts import grid
        for f in a.files: grid(p,f)
        return
    if a.action=='compose':
        from thumbnail_layouts import compose
        pair_markdown(b,filenames(b['designs']))
        layout=compose(p,b)
        target=p/'Design/layouts.html'
        if a.apply:
            backup=p/'Archive'/datetime.datetime.now().strftime('Layout-%Y%m%d-%H%M%S-%f')
            backup.mkdir(parents=True)
            shutil.copy2(target,backup/target.name)
        else:
            target=p/'Design/layouts.preview.html'
        target.write_text(layout,encoding='utf8')
        print(target)
        return
    if a.action=='pairs': return show_pairs(p,b)
    if a.action in ['scout','extract']:return frames(p,a)
    return {'captions':captions,'render':render,'publish':publish}[a.action](p,a,b)

if __name__=='__main__':main()

