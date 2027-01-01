"""Optional layout and review tools for the local thumbnail runner."""
import html
import math
from PIL import Image, ImageDraw, ImageFont


def grid(project, filename):
    src = project / 'Design' / filename
    if src.parent.resolve() != (project/'Design').resolve():
        raise ValueError('Use a frame filename in Design')
    with Image.open(src) as im:
        img = im.convert('RGB').resize((1000, 560))
    draw = ImageDraw.Draw(img, 'RGBA')
    for i in range(10):
        x, y = 100*i, 56*i
        draw.line((x, 0, x, 560), fill=(255,255,255,115))
        draw.line((0, y, 1000, y), fill=(255,255,255,115))
        for pos in [(x+3,4),(x+3,540),(4,y+3),(975,y+3)]:
            draw.text(pos,str(i*10),fill='white',stroke_width=2,stroke_fill='black')
    path = project/'Review'/('Grid-'+src.stem+'.jpg')
    img.save(path, quality=95)
    print(path)


def axis(size, panel, lo, hi, margin, limit):
    # Offsets that both cover the panel and protect marked content.
    lower = max(panel-size, margin-lo*size)
    upper = min(0, limit-margin-hi*size)
    if lower > upper+0.001:
        raise ValueError('Cannot protect this box. Widen the panel, change zoom or pick another frame.')
    return min(upper,max(lower,limit/2-(lo+hi)*size/2))


def panel_html(project, frame, left, width, limit, diagonal):
    name = frame['file']
    path = project/'Design'/name
    if path.parent.resolve() != (project/'Design').resolve():
        raise ValueError('Use local filenames only')
    with Image.open(path) as im:
        w,h = im.size
    x,y,r,b = [float(v)/100 for v in frame['box']]
    if not (0 <= x < r <= 1 and 0 <= y < b <= 1):
        raise ValueError('box must be [left,top,right,bottom] in percentages')
    zoom = float(frame.get('zoom',1))
    if not 1 <= zoom <= 4:
        raise ValueError('zoom must be between 1 and 4')
    scale = max(width/w,1080/h)*zoom
    iw,ih = math.ceil(w*scale),math.ceil(h*scale)
    dx = axis(iw,width,x,r,140 if diagonal else 32,width)
    dy = axis(ih,1080,y,b,32,limit)
    return (f'<div class="panel" style="left:{left}px;width:{width}px">'
            f'<img src="{html.escape(name,quote=True)}" alt="" '
            f'style="width:{iw}px;height:{ih}px;left:{dx:.2f}px;top:{dy:.2f}px"></div>')


STYLE = """<!doctype html><meta charset="utf-8">
<style>
body{margin:0;background:#170b22}
section{position:relative;overflow:hidden;margin-bottom:12px;width:1920px;height:1080px;background:#ffcc61}
.panel,img,header,footer,h1{position:absolute}
.panel{top:0;height:1080px;overflow:hidden}
img{filter:brightness(1.12) saturate(1.12)}
.split .panel:first-child{clip-path:polygon(0 0,100% 0,calc(100% - 110px) 100%,0 100%)}
.split .panel:nth-child(2){clip-path:polygon(110px 0,100% 0,100% 100%,0 100%)}
header{inset:0 0 60%;background:linear-gradient(#100316d9,transparent)}
footer{inset:57% 0 0;background:linear-gradient(transparent,#100316e6)}
h1{bottom:88px;left:56px;width:1808px;white-space:nowrap;text-align:center;margin:0;
font:900 212px/1 Impact;font-style:normal;color:#fff6e4;paint-order:stroke fill;
-webkit-text-stroke:19px #10051a;text-shadow:0 13px #10051a}
h1.top{top:68px;bottom:auto}
em{font-style:normal;color:#ffcf42}
</style>
"""


def _format_headline(text, accent, key, label='accent'):
    if not accent:
        return html.escape(text)
    if accent not in text:
        raise ValueError(f'{key}: {label} must occur in headline')
    before, after = text.rsplit(accent, 1)
    return html.escape(before) + '<em>' + html.escape(accent) + '</em>' + html.escape(after)


def compose(project, brief):
    output = [STYLE]
    for item in brief['designs']:
        key=item['id']
        frames=item['panels']
        top_headline=item.get('top_headline','').strip()
        headline=item.get('headline', item.get('bottom_headline','')).strip()
        if len(frames) not in (1,2):
            raise ValueError('Use one or two panels per design')
        split=len(frames)==2
        boundary=int(item.get('split_at',50)*19.2)
        if not 768 <= boundary <= 1152:
            raise ValueError('split_at must be between 40 and 60')
        positions=[(0,boundary+48),(boundary-48,1968-boundary)] if split else [(0,1920)]
        limit=740 if headline else 1080
        output.append(f'<section id="{key}" class="{"split" if split else "single"}">')
        for frame,(left,width) in zip(frames,positions):
            try:
                output.append(panel_html(project,frame,left,width,limit,split))
            except ValueError as err:
                raise ValueError(f"{key} {frame['file']}: {err}") from err
        if top_headline:
            top_accent=item.get('top_accent','')
            output.append('<header></header><h1 class="top">'+_format_headline(top_headline,top_accent,key,'top_accent')+'</h1>')
        if headline:
            accent=item.get('accent',headline.split()[-1])
            output.append('<footer></footer><h1>'+_format_headline(headline,accent,key,'accent')+'</h1>')
        output.append('</section>')
    output.append("""<script>
document.querySelectorAll("h1").forEach(h=>{
 let size=212;
 while(h.scrollWidth>h.clientWidth && size>144)h.style.fontSize=(size-=2)+"px";
 if(h.scrollWidth>h.clientWidth)h.dataset.tooLong="true";
});
</script>""")
    return '\n'.join(output)+'\n'


def review(out, ids):
    # Label outside artwork. Conservative badge for long videos.
    board=Image.new('RGB',(680,216*((len(ids)+1)//2)),'#181421')
    draw=ImageDraw.Draw(board)
    font=ImageFont.truetype('arialbd.ttf',14)
    for i,key in enumerate(ids):
        x,y=10+340*(i%2),26+216*(i//2)
        draw.text((x,y-22),key,font=font,fill='white')
        with Image.open(out/(key+'.jpg')) as im:
            board.paste(im.resize((320,180),Image.Resampling.LANCZOS),(x,y))
        draw.rounded_rectangle((x+247,y+153,x+315,y+175),4,fill='#101010')
        draw.text((x+252,y+156),'1:38:32',font=font,fill='white')
    board.save(out/'badge-check.jpg',quality=95)

