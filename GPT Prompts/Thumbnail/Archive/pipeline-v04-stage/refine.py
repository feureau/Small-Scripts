from pathlib import Path
f=Path('thumbnail_pipeline.py')
s=f.read_text()
s=s.replace("                    fonts=cdp.send('CSS.getPlatformFontsForNode',dict(nodeId=node))['fonts']", """                    children=cdp.send('DOM.querySelectorAll',dict(nodeId=node,selector='*'))['nodeIds']
                    fonts=[font_info for child in [node]+children for font_info in
                           cdp.send('CSS.getPlatformFontsForNode',dict(nodeId=child))['fonts']]
                    print(k,'actual fonts:',sorted({item['familyName'] for item in fonts}))""")
s=s.replace("if font and actual:","if actual:").replace("if font.casefold() not in [x['familyName'].casefold() for x in fonts]:","if font and {font.casefold()}!={x['familyName'].casefold() for x in fonts}:")
s=s.replace("    from playwright.sync_api import sync_playwright\n    with sync_playwright() as pw:", """    subprocess.run([os.sys.executable,'-B',str(HERE/'thumbnail_browser_check.py'),*a.font],check=True,timeout=45)

def check_fonts(fonts):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:""").replace("for font in a.font:","for font in fonts:")
s=s.replace("def check_fonts(fonts):","def check_fonts(fonts):")
s=s.replace("    images=[]\n    for folder in [p,other]:", """    images=[]
    for folder in [p,other]:
        if (folder/'published.json').is_file():
            for k,name in memory.load(folder/'published.json').items():
                if Path(name).name!=name: raise ValueError(name)
                print(len(images)+1,folder.name,k,name)
                images.append(folder/name)
            continue""")
f.write_text(s)
Path('thumbnail_browser_check.py').write_text("import sys\nfrom thumbnail_pipeline import check_fonts\n\nif __name__=='__main__':\n    check_fonts(sys.argv[1:])\n")
f=Path('thumbnail_history.py')
s=f.read_text().replace("    names=load(published)","""    from thumbnail_pipeline import filenames
    names=load(published)
    if names!=filenames(b['designs']):
        print('Skipping unpublished changes',p)
        return""")
f.write_text(s)
f=Path('thumbnail_frames.py')
s=f.read_text().replace("    target=p/", """    if state.exists() and job!=json.loads(state.read_text()) and not getattr(a,'new_job',False):
        raise ValueError('Resume the interrupted job or use --new-job to replace its checkpoint')
    target=p/""")
f.write_text(s)
f=Path('thumbnail_pipeline.py')
s=f.read_text().replace("        if name in ('scout','extract'): cmd.add_argument('--backend'", """        if name in ('scout','extract'): cmd.add_argument('--new-job',action='store_true')
        if name in ('scout','extract'): cmd.add_argument('--backend'""")
f.write_text(s)

