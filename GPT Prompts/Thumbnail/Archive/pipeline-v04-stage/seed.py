from pathlib import Path
import thumbnail_history as h
import re,json
root=Path('F:/Scratch/thumbnails')
for file in root.glob('*/Design/brief.json'):
    b=h.load(file)
    if (b.get('url') or '').split('/')[-1] not in ['43e_JceHEl0','WLM2jWV7kSo','OuA24E7cI1I']: continue
    verdict,*lines=b['previous_test'].strip().splitlines()
    variants=[]
    for line in lines:
        if not line.startswith('- '):continue
        title,share=line[2:].split(' — watch time share ' if 'watch time share' in line else ' — ',1) if 'watch time share' in line else line[2:].rsplit(' — ',1)
        percent=re.match(r'([\d.]+)%',share)
        variants.append(dict(option=len(variants)+1,title=title,visible_to_all_viewers='Now visible' in share,
                             watch_time_share_percent=float(percent[1]) if percent else None))
    assert len(variants)==3
    data=dict(video_url=b['url'],report_mode='Title and thumbnail',verdict=verdict.rstrip('.'),variants=variants)
    print(data)
    path=Path('report-'+h.video_id(b['url'])+'.json')
    path.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf8')
    h.report(file.parents[1],b,path)
