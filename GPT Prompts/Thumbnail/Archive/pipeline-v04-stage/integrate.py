from pathlib import Path
f=Path('thumbnail_pipeline.py')
s=f.read_text()
s=s.replace('    import cv2','''    if a.backend=='powershell':
        from thumbnail_frames import process
        return process(p,a,clean(a.tag))
    import cv2''')
s=s.replace("                el.screenshot",'''                font=next(x for x in b['designs'] if x['id']==k).get('font')
                if font and actual:
                    cdp=page.context.new_cdp_session(page)
                    cdp.send('DOM.enable')
                    cdp.send('CSS.enable')
                    root=cdp.send('DOM.getDocument')['root']['nodeId']
                    node=cdp.send('DOM.querySelector',dict(nodeId=root,selector=f'section[id="{k}"]'))['nodeId']
                    fonts=cdp.send('CSS.getPlatformFontsForNode',dict(nodeId=node))['fonts']
                    cdp.detach()
                    if font.casefold() not in [x['familyName'].casefold() for x in fonts]:
                        raise ValueError(f'{k}: expected {font}, observed {fonts}')
                el.screenshot''')
s=s.replace('    print(final)',"""    try: memory.record(p,b)
    except Exception as e: print('Local export complete. Reindex channel history after fixing:',e)
    print(final)""")
s=s.replace('def main():',"""import thumbnail_history as memory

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
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel='chrome')
        page=browser.new_page()
        for font in a.font:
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

def main():""")
s=s.replace("    for name in ['captions'", """    diag=subs.add_parser('doctor')
    diag.add_argument('video',type=Path)
    diag.add_argument('--seconds',type=float,default=1)
    diag.add_argument('--font',nargs='+',default=['Impact','Anton','Arial'])
    hist=subs.add_parser('history')
    hist.add_argument('query',nargs='?')
    hist.add_argument('--index',action='store_true')
    hist.add_argument('--root',type=Path,default=ROOT)
    for name in ['resume','report','concepts','reject','compare','validate','captions'""")
s=s.replace("        if name=='grid':", """        if name in ('report','concepts','compare'): cmd.add_argument('file',type=Path)
        if name=='reject':
            cmd.add_argument('title')
            cmd.add_argument('reason')
        if name in ('scout','extract','resume'): cmd.add_argument('--timeout',type=int,default=30)
        if name in ('scout','extract'): cmd.add_argument('--backend',choices=['powershell','opencv'],default='powershell')
        if name=='grid':""")
s=s.replace("    p=a.project.resolve()", """    if a.action=='doctor': return doctor(a)
    if a.action=='history': return memory.history(a)
    p=a.project.resolve()""")
s=s.replace("    if a.action=='grid':", """    if a.action=='validate': return validate(p,b)
    if a.action=='compare': return compare(p,b,a.file)
    if a.action=='resume':
        from thumbnail_frames import resume
        return resume(p,a,clean)
    if a.action=='report': return memory.report(p,b,a.file)
    if a.action=='concepts': return memory.concepts(p,b,a.file)
    if a.action=='reject':
        return memory.append(memory.channel(p.parent)/'rejected_concepts.jsonl',
                             dict(url=b['url'],title=a.title,reason=a.reason))
    if a.action=='grid':""")
f.write_text(s)

