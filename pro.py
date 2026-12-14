#!/usr/bin/env python3
"""SIGMA CUT Pro catalog: caption styles, grades, effects, hook overlays.

Free plan is unlimited and unchanged. Pro ($29/year) unlocks everything in
this catalog. Styles are real ASS rendering parameters (font, colours, glow,
outline, animation tags) applied by pipeline.build_ass — not mock entries.
"""
# (name, font, base colour BGR, highlight BGR, outline BGR, glow blur, bold)
_FONTS = ['Arial', 'Arial Black', 'Impact', 'Verdana', 'Tahoma', 'Georgia',
          'Trebuchet MS', 'Comic Sans MS', 'Courier New', 'Segoe UI']
_THEMES = [
    ('Neon Red', 'FFFFFF', '2B2BFF', '000000', 6), ('Neon Green', 'FFFFFF', '39FF14', '003300', 6),
    ('Electric Blue', 'FFFFFF', 'FFD500', '1A0D00', 5), ('Hot Pink', 'FFFFFF', 'B537F2', '2A002A', 6),
    ('Gold Rush', 'FFFFFF', '00D7FF', '1A1200', 4), ('Lime Pop', 'FFFFFF', '00FF9D', '002211', 5),
    ('Orange Fire', 'FFFFFF', '1A6AFF', '1A0800', 5), ('Cyan Wave', 'FFFFFF', 'FFEE00', '00222A', 5),
    ('Purple Haze', 'FFFFFF', 'FF00E5', '16002A', 6), ('Mono Bold', 'FFFFFF', 'BFBFBF', '000000', 0),
    ('Sunset', 'E8F4FF', '3D7BFF', '200A00', 4), ('Ice', 'FFF6E8', 'FFB300', '0A1A2A', 4),
]
_ANIMS = ['pop', 'fade', 'slide-up', 'bounce', 'zoom', 'karaoke', 'shake', 'typewriter', 'glow-pulse', 'drop']

def _styles():
    out = []
    i = 0
    for tname, base, hl, outline, glow in _THEMES:
        for anim in _ANIMS:
            i += 1
            font = _FONTS[(i - 1) % len(_FONTS)]
            out.append({'id': f'style-{i:03d}', 'name': f'{tname} · {anim.title()}',
                        'font': font, 'base': base, 'highlight': hl, 'outline': outline,
                        'glow': glow, 'animation': anim, 'size': 60 + (i % 4) * 6,
                        'pro': True})
    return out

STYLES = [{'id':'mrbeast','name':'MrBeast Bold · Pop','font':'Arial Black','base':'FFFFFF','highlight':'00E5FF','outline':'000000','glow':3,'animation':'pop','size':78,'pro':True},
{'id':'mrbeast-urdu','name':'MrBeast Urdu/English · Bounce','font':'Arial Black','base':'FFFFFF','highlight':'00FF6A','outline':'000000','glow':3,'animation':'bounce','size':74,'pro':True}] + _styles()
STYLE_BY_ID = {s['id']: s for s in STYLES}
FREE_STYLE = {'id': 'free', 'name': 'Classic (Free)', 'font': 'Arial', 'base': 'FFFFFF',
              'highlight': '18C5F5', 'outline': '000000', 'glow': 0, 'animation': 'none',
              'size': 64, 'pro': False}

GRADES = [
    {'id': 'none', 'name': 'None', 'filter': '', 'pro': False},
    {'id': 'vivid', 'name': 'Vivid Punch', 'filter': 'eq=saturation=1.45:contrast=1.12', 'pro': True},
    {'id': 'cinematic', 'name': 'Cinematic Teal', 'filter': 'eq=saturation=0.9:contrast=1.15,colorbalance=bs=0.12:rh=0.06', 'pro': True},
    {'id': 'warm', 'name': 'Warm Glow', 'filter': 'eq=saturation=1.2:brightness=0.03,colorbalance=rh=0.12:bh=-0.1', 'pro': True},
    {'id': 'cold', 'name': 'Cold Steel', 'filter': 'eq=saturation=0.85,colorbalance=bs=0.18:rh=-0.08', 'pro': True},
    {'id': 'mono', 'name': 'Black & White', 'filter': 'hue=s=0,eq=contrast=1.2', 'pro': True},
    {'id': 'vintage', 'name': 'Vintage Film', 'filter': 'eq=saturation=0.75:contrast=1.05,colorbalance=rh=0.1:gs=0.05', 'pro': True},
    {'id': 'neon', 'name': 'Neon Nights', 'filter': 'eq=saturation=1.7:contrast=1.2:gamma=1.05', 'pro': True},
    {'id': 'soft', 'name': 'Soft Beauty', 'filter': 'eq=brightness=0.05:saturation=1.1:contrast=0.95', 'pro': True},
    {'id': 'hdr', 'name': 'HDR Look', 'filter': 'eq=contrast=1.25:saturation=1.3:gamma=0.95,unsharp=5:5:0.8', 'pro': True},
]
EFFECTS = [
    {'id': 'none', 'name': 'None', 'filter': '', 'pro': False},
    {'id': 'vignette', 'name': 'Vignette', 'filter': 'vignette=PI/4.5', 'pro': True},
    {'id': 'sharpen', 'name': 'Sharpen Pro', 'filter': 'unsharp=7:7:1.2', 'pro': True},
    {'id': 'grain', 'name': 'Film Grain', 'filter': 'noise=alls=12:allf=t', 'pro': True},
    {'id': 'glow', 'name': 'Dream Glow', 'filter': 'gblur=sigma=2,eq=brightness=0.04', 'pro': True},
    {'id': 'zoom-punch', 'name': 'Slow Zoom Punch', 'filter': "zoompan=z='min(zoom+0.0012,1.18)':d=1:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1080x1920:fps=30", 'pro': True},
    {'id': 'mirror', 'name': 'Mirror Flip', 'filter': 'hflip', 'pro': True},
    {'id': 'speed-ramp', 'name': 'Speed Ramp 1.15x', 'filter': 'setpts=PTS/1.15', 'pro': True},
]
HOOK_PRESETS = ['Wait for the end','Nobody talks about this','Stop scrolling','This changed everything','Watch till the end','The secret nobody tells you','POV: you finally get it','3 seconds that matter','He said WHAT?','This is why you fail','Rich people know this','One mistake to avoid','Listen carefully','The truth about money','Viral for a reason','Save this video','Part 1','Full story inside','Shocking result','Try this today']
HOOK_TEMPLATES = [
    {'id': 'none', 'name': 'None', 'pro': False},
    {'id': 'bold-top', 'name': 'Bold Hook (Top)', 'pro': True},
    {'id': 'banner', 'name': 'Hook Banner', 'pro': True},
    {'id': 'question', 'name': 'Question Hook', 'pro': True},
]
for _i,_p in enumerate(HOOK_PRESETS):
    for _v,_vn in enumerate(['Bold Top','Banner','Question']):
        HOOK_TEMPLATES.append({'id':f'hook-{_i*3+_v+1:02d}','name':f'{_p} · {_vn}','preset':_p,'variant':['bold-top','banner','question'][_v],'pro':True})
ASPECTS=[{'id':'9:16','name':'9:16 Vertical','w':1080,'h':1920,'pro':False},
 {'id':'1:1','name':'1:1 Square','w':1080,'h':1080,'pro':True},
 {'id':'16:9','name':'16:9 Wide','w':1920,'h':1080,'pro':True}]
QUALITIES=[{'id':'1080','name':'1080p','scale':1,'pro':False},{'id':'4k','name':'4K','scale':2,'pro':True}]
MUSIC=[{'id':'none','name':'No music','pro':False}] + [{'id':f'music-{i}','name':n,'pro':True} for i,n in enumerate(['Chill Chords','Energy Pulse','Deep Focus','Happy Ukulele-ish','Cinematic Pad','Lo-fi Loop'],1)]
BROLL=[{'id':'none','name':'No B-roll overlay','pro':False}] + [{'id':f'broll-{i}','name':n,'pro':True} for i,n in enumerate(['Animated Gradient Bars','Neon Frame','Film Border'],1)]
GRADE_BY_ID = {g['id']: g for g in GRADES}
EFFECT_BY_ID = {e['id']: e for e in EFFECTS}

def catalog():
    return {'styles': STYLES, 'free_style': FREE_STYLE, 'grades': GRADES,
            'effects': EFFECTS, 'hooks': HOOK_TEMPLATES, 'aspects': ASPECTS, 'qualities': QUALITIES, 'music': MUSIC, 'broll': BROLL,
            'price_usd_year': 29,
            'feature_count': len(STYLES)+len(GRADES)+len(EFFECTS)+len(HOOK_TEMPLATES)+len(MUSIC)+len(BROLL)}

def is_pro_selection(opts):
    if not opts:
        return False
    if opts.get('style_id') not in (None, '', 'free'):
        return True
    if opts.get('grade_id') not in (None, '', 'none'):
        return True
    if opts.get('effect_id') not in (None, '', 'none'):
        return True
    if opts.get('hook_template') not in (None, '', 'none'):
        return True
    if opts.get('copyright_guard'):
        return True
    if opts.get('aspect') not in (None,'','9:16'): return True
    if opts.get('quality') not in (None,'','1080'): return True
    if opts.get('music') not in (None,'','none'): return True
    if opts.get('broll') not in (None,'','none'): return True
    if opts.get('face_reframe'): return True
    if opts.get('thumbnail'): return True
    return False
