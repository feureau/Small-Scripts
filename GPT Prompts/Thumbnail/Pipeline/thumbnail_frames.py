"""Sequential, restartable local episode scouting."""
import hashlib, json, math, subprocess, tempfile
from pathlib import Path
from PIL import Image, ImageDraw

def check(path):
    with Image.open(path) as im:
        im.load()
        if im.format!='PNG' or min(im.size)<2: raise ValueError(path)

def decode(video,t,path,timeout):
    subprocess.run(['pwsh','-NoProfile','-NonInteractive','-File',
        str(Path(__file__).with_name('thumbnail_frame.ps1')),str(video),f'{t:.6f}',
        str(path),str(timeout)],check=True,timeout=timeout+30)
    check(path)

def process(p,a,tag):
    v=a.video.resolve(strict=True)
    stat=v.stat()
    scout=a.action=='scout'
    if not 1<=a.timeout<=600: raise ValueError('Timeout must be 1–600 seconds')
    if scout:
        if not 0<=a.start<a.end or a.step<=0: raise ValueError('Invalid range')
        n=math.ceil((a.end-a.start)/a.step)
        if n>240: raise ValueError('Use a narrower range')
        times=[a.start+i*a.step for i in range(n)]
        sheet=Image.new('RGB',(1200,135*math.ceil(n/5)))
    else: times=a.seconds
    if any(t<0 or not math.isfinite(t) for t in times) or len({f'{t:.3f}' for t in times})!=len(times):
        raise ValueError('Use distinct nonnegative millisecond positions')
    job=dict(action=a.action,video=str(v),size=stat.st_size,mtime=stat.st_mtime_ns,tag=tag,times=times)
    if scout: job['range']=[a.start,a.end,a.step]
    state=p/'Notes/frame-job.json'
    if getattr(a,'resuming',False) and job!=json.loads(state.read_text()):
        raise ValueError('Source changed since interruption')
    if state.exists() and job!=json.loads(state.read_text()) and not getattr(a,'new_job',False):
        raise ValueError('Resume the interrupted job or use --new-job to replace its checkpoint')
    target=p/'Review/Scouting'/f'{tag}.jpg'
    if scout and target.exists(): raise FileExistsError(target)
    cache=p/'Review/FrameCache'
    cache.mkdir(exist_ok=True)
    log=p/'Notes/frames.jsonl'
    known={}
    if log.exists():
        for line in log.read_text(encoding='utf-8-sig').splitlines():
            if line.strip():
                row=json.loads(line)
                known[row.get('file')]=row.get('cache')
    state.write_text(json.dumps(job))
    for i,t in enumerate(times):
        key=hashlib.sha256(str((str(v),stat.st_size,stat.st_mtime_ns,t)).encode()).hexdigest()
        frame=cache/(key+'.png')
        try: check(frame)
        except (OSError,ValueError):
            for attempt in range(2):
                try:
                    with tempfile.TemporaryDirectory(dir=cache) as d:
                        tmp=Path(d)/'frame.png'
                        decode(v,t,tmp,a.timeout)
                        tmp.replace(frame)
                    break
                except (OSError,ValueError,subprocess.SubprocessError) as err:
                    with (p/'Notes/frame-errors.log').open('a',encoding='utf8') as out:
                        print(v,t,err,file=out)
                    if attempt: raise
        if scout:
            with Image.open(frame) as im: tile=im.convert('RGB').resize((240,135))
            ImageDraw.Draw(tile).text((4,3),f'{t:g}s',stroke_width=2,stroke_fill='black')
            sheet.paste(tile,(i%5*240,i//5*135))
        else:
            dest=p/'Design'/f'{tag}-{t:.3f}.png'
            if dest.exists():
                if known.get(dest.name)!=key or dest.read_bytes()!=frame.read_bytes(): raise FileExistsError(dest)
                continue
            with dest.open('xb') as out: out.write(frame.read_bytes())
            with log.open('a',encoding='utf8') as out:
                print(json.dumps(dict(file=dest.name,source=str(v),seconds=t,cache=key,method='pwsh-ffmpeg')),file=out)
    if scout:
        with tempfile.TemporaryDirectory(dir=cache) as d:
            tmp=Path(d)/'sheet.jpg'
            sheet.save(tmp,quality=94)
            tmp.rename(target)
        print(target)
    state.unlink()

def resume(p,a,clean):
    from copy import copy
    a=copy(a)
    j=json.loads((p/'Notes/frame-job.json').read_text())
    a.video=Path(j['video'])
    a.action=j['action']
    a.seconds=j['times']
    a.resuming=True
    if a.action=='scout':
        a.start,a.end,a.step=j['range']
    process(p,a,clean(j['tag']))

