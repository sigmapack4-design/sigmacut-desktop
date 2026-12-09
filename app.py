#!/usr/bin/env python3
"""SIGMA CUT - web server (desktop build: local-only, user's own Groq keys)."""
import os
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
import pipeline
import settings as settings_mod
import groq_transcribe
import updater
from paths import resource_base

app = FastAPI(title='SIGMA CUT')

# Fresh update check on every launch: clear any cached result, then kick
# off a background check. Never blocks, silent on failure.
updater.reset_cache()
updater.start_background_check()


class UrlReq(BaseModel):
    url: str
    num_clips: int = 3
    lang: str = 'auto'


class KeysReq(BaseModel):
    keys: list[str] = []


def require_key():
    if not settings_mod.get_keys():
        raise HTTPException(400, groq_transcribe.NO_KEY_MESSAGE)


@app.get('/api/settings')
def get_settings():
    masked = settings_mod.masked_keys()
    return {'count': len(masked), 'keys': masked}


@app.post('/api/settings')
def save_settings(req: KeysReq):
    # Rows may include masked placeholders ("...ab12") for keys the user
    # kept unchanged in the Settings list; resolve them to the real keys.
    settings_mod.set_keys(settings_mod.resolve_keys(req.keys))
    masked = settings_mod.masked_keys()
    return {'count': len(masked), 'keys': masked}


@app.get('/api/update/check')
def update_check():
    info = updater.check_for_update()
    return {'current': info['current'], 'latest': info['latest'],
            'update_available': info['update_available'],
            'release_notes': info['release_notes']}


@app.post('/api/update/apply')
def update_apply():
    ok, message = updater.apply_update()
    if not ok:
        raise HTTPException(400, message)
    return {'ok': True, 'message': message}


@app.post('/api/process-url')
def process_url(req: UrlReq):
    if not req.url.startswith(('http://', 'https://')):
        raise HTTPException(400, 'Please provide a valid video link (http/https).')
    require_key()
    job = pipeline.start_job('url', url=req.url,
                             num_clips=max(1, min(5, req.num_clips)), lang=req.lang or 'auto')
    pipeline.launch(job)
    return {'job_id': job['id']}


@app.post('/api/upload')
async def upload(file: UploadFile = File(...), num_clips: int = Form(3), lang: str = Form('auto')):
    require_key()
    job = pipeline.start_job('upload', num_clips=max(1, min(5, num_clips)), lang=lang or 'auto')
    ext = os.path.splitext(file.filename or '')[1].lower() or '.mp4'
    if ext not in ('.mp4', '.mkv', '.webm', '.mov', '.m4v', '.avi'):
        ext = '.mp4'
    dest = os.path.join(pipeline.job_path(job['id']), 'source' + ext)
    job['src_name'] = 'source' + ext
    pipeline.save_job(job)
    total = 0
    with open(dest, 'wb') as f:
        while True:
            chunk = await file.read(1024 * 1024)
            if not chunk:
                break
            total += len(chunk)
            if total > 600 * 1024 * 1024:
                f.close(); os.unlink(dest)
                raise HTTPException(400, 'File is larger than 600 MB.')
            f.write(chunk)
    pipeline.launch(job)
    return {'job_id': job['id']}


@app.get('/api/jobs/{jid}')
def job_status(jid: str):
    job = pipeline.get_job(jid)
    if not job:
        raise HTTPException(404, 'Job not found.')
    keys = ('id', 'stage', 'progress', 'message', 'clips', 'duration', 'language')
    return {k: job.get(k) for k in keys}


@app.get('/api/download/{jid}/{fname}')
def download(jid: str, fname: str):
    p = os.path.join(pipeline.job_path(jid), os.path.basename(fname))
    if not os.path.exists(p):
        raise HTTPException(404, 'File not found.')
    return FileResponse(p, filename=f'sigmacut-{fname}', media_type='video/mp4')


app.mount('/media', StaticFiles(directory=pipeline.JOBS), name='media')
app.mount('/', StaticFiles(directory=os.path.join(resource_base(), 'static'), html=True), name='static')

if __name__ == '__main__':
    import uvicorn
    uvicorn.run(app, host='127.0.0.1', port=8900)
