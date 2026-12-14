#!/usr/bin/env python3
"""SIGMA CUT pipeline: download -> transcribe (Groq API) -> viral moments ->
9:16 captioned clips. Desktop build: runs fully on the user's own PC."""
import os, re, json, subprocess, threading, time, uuid

import groq_transcribe
import settings as settings_mod
import pro as pro_mod
from paths import bin_path, data_dir

BASE = os.path.dirname(os.path.abspath(__file__))
JOBS = os.path.join(data_dir(), 'jobs')
os.makedirs(JOBS, exist_ok=True)

HOOK_WORDS = set('''how why what secret stop never nobody everybody someone money free rich poor
mistake mistakes truth lie lies shocked shocking amazing unbelievable incredible viral hack hacks
trick tricks tip tips learn watch wait listen look imagine remember warning danger success fail
failed win lose love hate fear dream million billion dollar dollars rs rupees paisa muft kaise
kyun sach jhoot ghalti paisa kamai munafa nuksan jeet haar'''.split())
SCRIPT_HOOKS = ['کیسے', 'کیوں', 'راز', 'حقیقت', 'غلطی', 'پیسہ', 'مفت', 'حیران', 'دیکھو', 'سنو',
                'कैसे', 'क्यों', 'सच', 'गलती', 'पैसा', 'मुफ्त']

_jobs = {}
_lock = threading.Lock()


def job_path(jid):
    return os.path.join(JOBS, jid)


def save_job(job):
    with open(os.path.join(job_path(job['id']), 'job.json'), 'w') as f:
        json.dump(job, f, ensure_ascii=False)


def get_job(jid):
    with _lock:
        if jid in _jobs:
            return _jobs[jid]
    p = os.path.join(job_path(jid), 'job.json')
    if os.path.exists(p):
        with open(p) as f:
            return json.load(f)
    return None


def update(job, **kw):
    job.update(kw)
    save_job(job)


def run(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, **kw)


def ffprobe_dur(path):
    r = run([bin_path('ffprobe'), '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', path])
    try:
        return float(r.stdout.strip())
    except Exception:
        return 0.0


# ---------------- moment scoring ----------------

def score_window(words_text, dur, n_words, avg_logprob):
    text = words_text.lower()
    score = 30.0
    hits = sum(1 for w in re.findall(r"[a-z']+", text) if w in HOOK_WORDS)
    hits += sum(2 for h in SCRIPT_HOOKS if h in words_text)
    score += min(hits * 4, 28)
    score += min(text.count('?') * 6, 12)
    score += min(text.count('!') * 3, 6)
    score += min(len(re.findall(r'\d+', text)) * 3, 9)
    if '[' in text and ('laughter' in text or 'applause' in text or 'music' in text):
        score += 6
    wps = n_words / max(dur, 1)
    if 1.8 <= wps <= 3.2:
        score += 10
    elif 1.2 <= wps < 1.8 or 3.2 < wps <= 4.0:
        score += 5
    score += max(0.0, (avg_logprob + 1.2)) * 4  # clearer speech scores a bit higher
    return max(35, min(97, round(score)))


def find_moments(segments, num_clips):
    """Sliding windows of transcript segments, 25-62s, scored; top non-overlapping."""
    candidates = []
    n = len(segments)
    for i in range(n):
        start = segments[i]['start']
        words, logps, j = [], [], i
        while j < n and segments[j]['end'] - start <= 62:
            words.extend(segments[j]['words'])
            logps.append(segments[j]['avg_logprob'])
            dur = segments[j]['end'] - start
            if dur >= 25 and words:
                text = ' '.join(w['word'] for w in words)
                candidates.append({
                    'start': round(start, 2), 'end': round(segments[j]['end'], 2),
                    'dur': round(dur, 2), 'words': words,
                    'score': score_window(text, dur, len(words),
                                          sum(logps) / len(logps) if logps else -0.5),
                })
            j += 1
    candidates.sort(key=lambda c: -c['score'])
    picked = []
    for c in candidates:
        if all(c['end'] <= p['start'] + 2 or c['start'] >= p['end'] - 2 for p in picked):
            picked.append(c)
        if len(picked) >= num_clips:
            break
    picked.sort(key=lambda c: -c['score'])
    for rank, c in enumerate(picked, 1):
        c['rank'] = rank
        c['title'] = make_title(c['words'])
    return picked


def make_title(words):
    text = ' '.join(w['word'] for w in words).strip()
    text = re.split(r'(?<=[.?!])\s+', text)[0]
    parts = text.split()
    title = ' '.join(parts[:8]).strip(' ,')
    if not title:
        title = 'Viral Moment'
    if re.fullmatch(r"[\x00-\x7F\s'’]+", title):
        title = title.title()
    return title


# ---------------- captions (ASS, word-by-word highlight) ----------------

def ass_time(t):
    t = max(0.0, t)
    h = int(t // 3600); m = int((t % 3600) // 60); s = t % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def _anim_tags(style):
    a=style.get('animation','none'); glow=style.get('glow',0)
    tags=''
    if glow: tags+=r'{\blur%d}'%glow
    if a=='pop': tags+=r'{\fscx60\fscy60\t(0,140,\fscx100\fscy100)}'
    elif a=='fade': tags+=r'{\fad(160,60)}'
    elif a=='slide-up': tags+=r'{\move(540,1680,540,1590,0,180)\fad(120,40)}'
    elif a=='bounce': tags+=r'{\fscx70\fscy70\t(0,120,\fscx115\fscy115)\t(120,220,\fscx100\fscy100)}'
    elif a=='zoom': tags+=r'{\fscx130\fscy130\t(0,200,\fscx100\fscy100)}'
    elif a=='shake': tags+=r'{\frz-2\t(0,90,\frz2)\t(90,180,\frz0)}'
    elif a=='glow-pulse': tags+=r'{\blur2\t(0,220,\blur8)}'
    elif a=='drop': tags+=r'{\move(540,1400,540,1590,0,200)}'
    return tags

def build_ass(words, clip_start, out_path, style=None, hook_text='', hook_template='none', play_w=1080, play_h=1920):
    style=style or pro_mod.FREE_STYLE
    lines, cur, last_end = [], [], None
    for w in words:
        if cur and (len(cur) >= 4 or (last_end is not None and w['start'] - last_end > 0.7)):
            lines.append(cur); cur = []
        cur.append(w); last_end = w['end']
    if cur: lines.append(cur)
    events=[]; anim=_anim_tags(style)
    for line in lines:
        texts=[w['word'].strip().upper() for w in line]
        for k,w in enumerate(line):
            start=w['start']-clip_start; end=max(w['end']-clip_start,start+0.18)
            if style.get('animation')=='typewriter':
                texts_k=texts[:k+1]
            else:
                texts_k=texts
            parts=[]
            for m,t in enumerate(texts_k):
                if m==k: parts.append(r'{\c&H00%s&}'%style['highlight']+t+r'{\c&H00%s&}'%style['base'])
                else: parts.append(t)
            events.append((start,end,anim+' '.join(parts)))
    header=f"""[Script Info]
ScriptType: v4.00+
PlayResX: {play_w}
PlayResY: {play_h}
WrapStyle: 2

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,{style['font']},{style['size']},&H00{style['base']},&H00{style['highlight']},&H00{style['outline']},&H64000000,-1,0,0,0,100,100,0,0,1,5,2,2,50,50,330,1
Style: Hook,{style['font']},72,&H00FFFFFF,&H00{style['highlight']},&H00000000,&H96000000,-1,0,0,0,100,100,0,0,3,4,0,8,60,60,180,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    with open(out_path,'w') as f:
        f.write(header)
        if hook_text and hook_template not in (None,'','none'):
            ht=hook_text.strip().upper()[:80]
            if hook_template=='question' and not ht.endswith('?'): ht+='?'
            f.write(f"Dialogue: 1,{ass_time(0)},{ass_time(3)},Hook,,0,0,0,,{{\\fad(200,200)\\fscx80\\fscy80\\t(0,200,\\fscx100\\fscy100)}}{ht}\n")
        for s_,e,t in events:
            f.write(f"Dialogue: 0,{ass_time(s_)},{ass_time(e)},Default,,0,0,0,,{t}\n")
    return len(events)

# ---------------- clip rendering ----------------
def detect_face_crop(src, at, W, H):
    """Face-centred crop using OpenCV Haar cascade if available.
    Static per clip (sampled at clip start), not per-frame tracking."""
    try:
        import cv2
        from paths import resource_base
        frame='/tmp/_sc_face.jpg'
        run([bin_path('ffmpeg'),'-y','-v','error','-ss',str(at+1),'-i',src,'-frames:v','1',frame])
        img=cv2.imread(frame)
        if img is None: return ''
        gray=cv2.cvtColor(img,cv2.COLOR_BGR2GRAY)
        cascade=cv2.CascadeClassifier(os.path.join(resource_base(),'assets','haarcascade_frontalface_default.xml'))
        faces=cascade.detectMultiScale(gray,1.1,5)
        if len(faces)==0: return ''
        x,y,w,h=max(faces,key=lambda f:f[2]*f[3])
        ih,iw=img.shape[:2]; target=W/H
        cw=int(ih*target)
        if cw>=iw: return ''
        cx=int(x+w/2); x0=max(0,min(iw-cw,cx-cw//2))
        return f'crop={cw}:{ih}:{x0}:0'
    except Exception:
        return ''


def render_clip(job_dir, src, moment, idx, opts=None, mute_ranges=None):
    opts=opts or {}
    start, dur = moment['start'], moment['dur']
    ass = os.path.join(job_dir, f'clip{idx}.ass')
    style=pro_mod.STYLE_BY_ID.get(opts.get('style_id'), pro_mod.FREE_STYLE)
    _hook=[h for h in pro_mod.HOOK_TEMPLATES if h['id']==opts.get('hook_template')]
    _ht=opts.get('hook_text','') or (_hook[0].get('preset','') if _hook else '')
    _hv=_hook[0].get('variant',opts.get('hook_template','none')) if _hook else opts.get('hook_template','none')
    _asp=[a for a in pro_mod.ASPECTS if a['id']==opts.get('aspect','9:16')][0]
    _scale=2 if opts.get('quality')=='4k' else 1
    W,H=_asp['w']*_scale,_asp['h']*_scale
    build_ass(moment['words'], start, ass, style=style, hook_text=_ht, hook_template=_hv, play_w=W, play_h=H)
    out = os.path.join(job_dir, f'clip{idx}.mp4')
    # Escape the ASS path for ffmpeg's filter parser (Windows paths contain
    # backslashes and a drive-letter colon, which the parser would mangle).
    ass_esc = ass.replace('\\', '\\\\').replace(':', '\\:').replace("'", "\\'")
    grade=pro_mod.GRADE_BY_ID.get(opts.get('grade_id'),{}).get('filter','')
    effect=pro_mod.EFFECT_BY_ID.get(opts.get('effect_id'),{}).get('filter','')
    extra=','.join(x for x in [grade,effect] if x)
    guard=''
    if opts.get('copyright_guard'):
        # Blur common logo/watermark corners (top-left + top-right).
        guard=(",split=3[main][c1][c2];[c1]crop=300:170:0:0,boxblur=18:3[bl];"
               "[c2]crop=300:170:iw-300:0,boxblur=18:3[br];"
               "[main][bl]overlay=0:0[tmp];[tmp][br]overlay=W-w:0")
    face_crop=''
    if opts.get('face_reframe'):
        face_crop=detect_face_crop(src,start,W,H)
    if face_crop:
        fc=(f"[0:v]{face_crop},scale={W}:{H}" + (f",{extra}" if extra else "") + f"{guard},subtitles='{ass_esc}'[v]")
    else:
        fc = ("[0:v]split[a][b];"
          f"[a]scale=270:480,boxblur=22:4,scale={W}:{H},eq=brightness=-0.14[bg];"
          f"[b]scale={W}:-2[fg];"
          f"[bg][fg]overlay=(W-w)/2:(H-h)/2{','+extra if extra else ''}{guard},subtitles='{ass_esc}'[v]")
    audio_map=['-map','0:a']
    audio_filter=[]
    if opts.get('copyright_guard') and mute_ranges:
        expr='+'.join(f"between(t,{a:.2f},{b:.2f})" for a,b in mute_ranges)
        audio_filter=['-af',f"volume=0:enable='{expr}'"]
    inputs=['-ss',str(start),'-i',src,'-t',str(dur)]
    if opts.get('music') not in (None,'','none'):
        # royalty-free generated chord loop, mixed low under speech
        freq={'music-1':220,'music-2':330,'music-3':196,'music-4':262,'music-5':174,'music-6':247}.get(opts['music'],220)
        inputs+=['-f','lavfi','-i',f"sine=frequency={freq}:duration={dur}"]
        fc=fc.replace('[v]','[vout]')
        fc+=f";[1:a]volume=0.06[mus];[0:a][mus]amix=inputs=2:duration=first[aout]"
        audio_map=['-map','[aout]']
        fc=fc.replace('[vout]','[v]')
    if opts.get('broll') not in (None,'','none'):
        fc=fc.replace(",subtitles=",",drawbox=x=0:y=0:w=iw:h=14:color=0xff6a1a@0.9:t=fill,drawbox=x=0:y=ih-14:w=iw:h=14:color=0xff6a1a@0.9:t=fill,subtitles=")
    r = run([bin_path('ffmpeg'), '-y', '-v', 'error'] + inputs + [
             '-filter_complex', fc, '-map', '[v]'] + audio_map + audio_filter + [
             '-c:v', 'libx264', '-profile:v', 'high', '-pix_fmt', 'yuv420p',
             '-crf', '20', '-preset', 'veryfast',
             '-c:a', 'aac', '-ar', '48000', '-ac', '2', out])
    if r.returncode != 0 or not os.path.exists(out):
        raise RuntimeError('Clip render failed: ' + (r.stderr or '')[-400:])
    thumb = os.path.join(job_dir, f'clip{idx}.jpg')
    if opts.get('thumbnail'):
        tass=os.path.join(job_dir,f'thumb{idx}.ass')
        build_ass([],0,tass,style=style,hook_text=moment['title'],hook_template='banner',play_w=W,play_h=H)
        te=tass.replace('\\','\\\\').replace(':','\\:')
        run([bin_path('ffmpeg'),'-y','-v','error','-ss','1','-i',out,'-frames:v','1','-vf',f"subtitles='{te}'",'-q:v','3',thumb])
    else:
        run([bin_path('ffmpeg'), '-y', '-v', 'error', '-ss', '1', '-i', out, '-frames:v', '1', '-q:v', '4', thumb])
    return {'file': f'clip{idx}.mp4', 'thumb': f'clip{idx}.jpg', 'title': moment['title'],
            'score': moment['score'], 'start': moment['start'], 'end': moment['end'],
            'dur': moment['dur']}


# ---------------- main job ----------------

def download_url(job, jd, src):
    """Download a video URL with yt-dlp (Python API, so it also works inside
    the frozen exe). Returns the path of the downloaded file."""
    import yt_dlp
    opts = {'format': 'bv*[height<=720]+ba/b[height<=720]/b',
            'merge_output_format': 'mp4', 'noplaylist': True,
            'outtmpl': os.path.join(jd, 'source.%(ext)s'),
            'quiet': True, 'no_warnings': True}
    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            ydl.download([job['url']])
    except Exception as e:
        raise RuntimeError('Download failed - please check the link. ' + str(e)[:300])
    if os.path.exists(src):
        return src
    for f in sorted(os.listdir(jd)):
        if f.startswith('source.') and not f.endswith('.json'):
            job['src_name'] = f
            save_job(job)
            return os.path.join(jd, f)
    raise RuntimeError('Download failed - please check the link.')


def process(job):
    jid = job['id']
    jd = job_path(jid)
    try:
        if not settings_mod.get_keys():
            raise groq_transcribe.NoGroqKeyError(groq_transcribe.NO_KEY_MESSAGE)
        src = os.path.join(jd, job.get('src_name', 'source.mp4'))
        if job['source_type'] == 'url':
            update(job, stage='downloading', progress=8, message='Downloading the video...')
            src = download_url(job, jd, src)
        dur = ffprobe_dur(src)
        if dur <= 0:
            raise RuntimeError('Could not read the video file.')
        if dur > 1800:
            raise RuntimeError('This video is longer than 30 minutes - the maximum supported length is 30 minutes.')
        update(job, stage='transcribing', progress=25, duration=round(dur, 1),
               message='Transcribing audio (Groq Whisper AI)...')

        def _cb(frac):
            update(job, progress=25 + int(28 * frac),
                   message='Transcribing audio (Groq Whisper AI)...')

        transcript = groq_transcribe.transcribe(src, jd, job.get('lang', 'auto'),
                                                progress_cb=_cb)
        with open(os.path.join(jd, 'transcript.json'), 'w') as f:
            json.dump(transcript, f, ensure_ascii=False)
        segs = [s for s in transcript['segments'] if s['words']]
        if len(segs) < 2:
            raise RuntimeError('No clear speech was found in this video - clips could not be created.')
        update(job, stage='scoring', progress=55, language=transcript['language'],
               message='AI is finding viral moments...')
        moments = find_moments(segs, job.get('num_clips', 3))
        if not moments:
            raise RuntimeError('No suitable moment was found (is the video too short?).')
        update(job, stage='rendering', progress=65, message='Rendering clips...', clips=[])
        clips = []
        for i, m in enumerate(moments):
            mute=[]
            if (job.get('options') or {}).get('copyright_guard'):
                for seg in transcript['segments']:
                    txt=(seg.get('text') or '').lower()
                    if any(x in txt for x in ('[music]','[applause]','[laughter]','(music)')):
                        a=max(0,seg['start']-m['start']); b=seg['end']-m['start']
                        if b>0 and a<m['dur']: mute.append((a,min(b,m['dur'])))
            clip = render_clip(jd, src, m, i + 1, opts=job.get('options') or {}, mute_ranges=mute)
            clips.append(clip)
            update(job, clips=clips, progress=65 + int(33 * (i + 1) / len(moments)),
                   message=f'Clip {i + 1}/{len(moments)} ready...')
        update(job, stage='done', progress=100, message='Your clips are ready!', clips=clips)
    except Exception as e:
        update(job, stage='error', message=str(e)[:500])


def start_job(source_type, url=None, num_clips=3, lang='auto', options=None):
    jid = uuid.uuid4().hex[:12]
    os.makedirs(job_path(jid), exist_ok=True)
    job = {'id': jid, 'source_type': source_type, 'url': url, 'num_clips': num_clips,
           'lang': lang, 'options': options or {}, 'stage': 'queued', 'progress': 2, 'message': 'Starting your job...',
           'clips': [], 'created': time.time()}
    with _lock:
        _jobs[jid] = job
    save_job(job)
    return job


def launch(job):
    t = threading.Thread(target=process, args=(job,), daemon=True)
    t.start()
