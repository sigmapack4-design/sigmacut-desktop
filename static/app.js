// SIGMA CUT frontend
(function () {
  const $ = (s) => document.querySelector(s);
  const urlInput = $('#urlInput'), goBtn = $('#goBtn'), errBox = $('#errBox');
  const progressCard = $('#progressCard'), statusMsg = $('#statusMsg'), barFill = $('#barFill');
  const results = $('#results'), clipGrid = $('#clipGrid'), resultsSub = $('#resultsSub');
  let mode = 'link', pickedFile = null, polling = null;

  // marquee
  const words = ['TikTok', 'YouTube', 'Instagram', 'Facebook', 'Reels', 'Shorts', 'Podcasts', 'Vlogs'];
  const chunk = words.map((w) => `<span class="brand">${w}</span>`).join('');
  $('#mqTrack').innerHTML = chunk + chunk;

  // entrance animation (optional)
  if (typeof gsap !== 'undefined') {
    gsap.from('.hero h1', { y: 34, opacity: 0, duration: .8, ease: 'power3.out' });
    gsap.from('.tool', { y: 40, opacity: 0, duration: .8, delay: .15, ease: 'power3.out' });
    gsap.from('.hero .sub', { y: 20, opacity: 0, duration: .7, delay: .1, ease: 'power3.out' });
  }

  // tabs
  const tabLink = $('#tabLink'), tabUpload = $('#tabUpload');
  function setMode(m) {
    mode = m;
    tabLink.classList.toggle('active', m === 'link');
    tabUpload.classList.toggle('active', m === 'upload');
    $('#paneLink').style.display = m === 'link' ? '' : 'none';
    $('#paneUpload').style.display = m === 'upload' ? '' : 'none';
  }
  tabLink.onclick = () => setMode('link');
  tabUpload.onclick = () => setMode('upload');

  // upload picking
  const drop = $('#dropZone'), fileInput = $('#fileInput');
  drop.onclick = () => fileInput.click();
  fileInput.onchange = () => { if (fileInput.files[0]) setFile(fileInput.files[0]); };
  ['dragover', 'dragenter'].forEach(e => drop.addEventListener(e, ev => { ev.preventDefault(); drop.classList.add('over'); }));
  ['dragleave', 'drop'].forEach(e => drop.addEventListener(e, ev => { ev.preventDefault(); drop.classList.remove('over'); }));
  drop.addEventListener('drop', ev => { const f = ev.dataTransfer.files[0]; if (f) setFile(f); });
  function setFile(f) {
    pickedFile = f;
    $('#fileName').textContent = f.name + ' (' + (f.size / 1048576).toFixed(1) + ' MB)';
  }

  function showErr(msg) { errBox.textContent = msg; errBox.style.display = 'block'; }
  function hideErr() { errBox.style.display = 'none'; }

  const STAGE_ORDER = ['downloading', 'transcribing', 'scoring', 'rendering', 'done'];
  function setSteps(stage) {
    const idx = STAGE_ORDER.indexOf(stage);
    document.querySelectorAll('.step').forEach(el => {
      const s = STAGE_ORDER.indexOf(el.dataset.stage);
      el.classList.toggle('active', s === idx);
      el.classList.toggle('done', s < idx || stage === 'done');
    });
  }

  function fmtTime(sec) {
    sec = Math.round(sec || 0);
    return Math.floor(sec / 60) + ':' + String(sec % 60).padStart(2, '0');
  }

  function renderClips(job) {
    clipGrid.innerHTML = '';
    (job.clips || []).forEach((c, i) => {
      const card = document.createElement('div');
      card.className = 'clip';
      card.innerHTML = `
        <video controls preload="metadata" src="/media/${job.id}/${c.file}" poster="/media/${job.id}/${c.thumb}"></video>
        <div class="body">
          <span class="score">Viral Score ${c.score}</span>
          <h4></h4>
          <div class="meta">Clip ${i + 1} • ${fmtTime(c.dur)} • ${fmtTime(c.start)} – ${fmtTime(c.end)}</div>
          <a class="dl" href="/api/download/${job.id}/${c.file}">Download Clip</a>
        </div>`;
      card.querySelector('h4').textContent = c.title;
      clipGrid.appendChild(card);
    });
    resultsSub.textContent = (job.clips || []).length + ' clips • Video language: ' + (job.language || 'auto');
    results.style.display = 'block';
    results.scrollIntoView({ behavior: 'smooth' });
    if (typeof gsap !== 'undefined') gsap.from('.clip', { y: 30, opacity: 0, stagger: .12, duration: .6, ease: 'power3.out' });
  }

  function poll(jobId) {
    clearInterval(polling);
    polling = setInterval(async () => {
      try {
        const r = await fetch('/api/jobs/' + jobId);
        const job = await r.json();
        statusMsg.textContent = job.message || '';
        barFill.style.width = (job.progress || 2) + '%';
        setSteps(job.stage);
        if (job.stage === 'done') {
          clearInterval(polling);
          goBtn.disabled = false; goBtn.textContent = 'Get Viral Clips';
          renderClips(job);
        } else if (job.stage === 'error') {
          clearInterval(polling);
          goBtn.disabled = false; goBtn.textContent = 'Get Viral Clips';
          showErr(job.message || 'Something went wrong.');
        }
      } catch (e) { /* keep polling */ }
    }, 2000);
  }

  goBtn.onclick = async () => {
    hideErr();
    const num = $('#numClips').value, lang = $('#langSel').value;
    goBtn.disabled = true; goBtn.textContent = 'Processing…';
    progressCard.style.display = 'block';
    results.style.display = 'none';
    setSteps('downloading'); barFill.style.width = '4%';
    statusMsg.textContent = 'Starting your job…';
    progressCard.scrollIntoView({ behavior: 'smooth', block: 'center' });
    try {
      let jobId;
      if (mode === 'link') {
        const url = urlInput.value.trim();
        if (!url) throw new Error('Please paste a video link first.');
        const r = await fetch('/api/process-url', {
          method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ url, num_clips: parseInt(num), lang })
        });
        const data = await r.json();
        if (!r.ok) throw new Error(data.detail || 'Server error');
        jobId = data.job_id;
      } else {
        if (!pickedFile) throw new Error('Please select a video file first.');
        statusMsg.textContent = 'Uploading your video…';
        const fd = new FormData();
        fd.append('file', pickedFile); fd.append('num_clips', num); fd.append('lang', lang);
        const r = await fetch('/api/upload', { method: 'POST', body: fd });
        const data = await r.json();
        if (!r.ok) throw new Error(data.detail || 'Upload failed');
        jobId = data.job_id;
      }
      poll(jobId);
    } catch (e) {
      goBtn.disabled = false; goBtn.textContent = 'Get Viral Clips';
      showErr(e.message);
    }
  };

  // ---------- Settings (Groq API keys — unlimited, dynamic list) ----------
  const modal = $('#settingsModal'), savedKeysBox = $('#savedKeys');
  const settingsStatus = $('#settingsStatus');
  const keyFields = $('#keyFields');

  function setSettingsStatus(msg, isErr) {
    settingsStatus.textContent = msg || '';
    settingsStatus.classList.toggle('err', !!isErr);
  }

  // One row per key. Saved keys appear as masked, read-only rows
  // (data-masked holds the "...ab12" placeholder the backend resolves
  // back to the real key on save); new keys are password inputs.
  // Every row has its own remove button.
  function addKeyRow(maskedValue) {
    const row = document.createElement('div');
    row.className = 'key-row';
    const input = document.createElement('input');
    if (maskedValue) {
      input.type = 'text';
      input.value = maskedValue;
      input.readOnly = true;
      input.dataset.masked = maskedValue;
      input.title = 'Saved key (only the last characters are shown)';
    } else {
      input.type = 'password';
      input.placeholder = 'gsk_...';
      input.autocomplete = 'off';
    }
    const rm = document.createElement('button');
    rm.type = 'button';
    rm.className = 'key-rm';
    rm.title = 'Remove this key';
    rm.textContent = '✕';
    rm.onclick = () => row.remove();
    row.appendChild(input);
    row.appendChild(rm);
    keyFields.appendChild(row);
    return input;
  }

  function renderSavedKeys(data) {
    keyFields.innerHTML = '';
    if (!data || !data.count) {
      savedKeysBox.innerHTML = '<div class="sk">No API key saved yet — paste your free Groq key below. You can add as many keys as you like.</div>';
    } else {
      savedKeysBox.innerHTML = '<div class="sk"><b>✓ ' + data.count + ' key(s) saved.</b> Remove any key with its ✕ button, or add more below.</div>';
      data.keys.forEach(k => addKeyRow(k));
    }
    addKeyRow(null); // one empty field ready for the next key
  }

  async function loadSettings() {
    try {
      const r = await fetch('/api/settings');
      renderSavedKeys(await r.json());
    } catch (e) { /* server not ready yet */ }
  }

  function openSettings() {
    modal.classList.add('open');
    setSettingsStatus('');
    loadSettings();
  }
  function closeSettings() { modal.classList.remove('open'); }

  const navSettings = $('#navSettings'), openSettingsBtn = $('#openSettingsBtn');
  if (navSettings) navSettings.onclick = openSettings;
  if (openSettingsBtn) openSettingsBtn.onclick = openSettings;
  $('#settingsClose').onclick = closeSettings;
  modal.addEventListener('click', (e) => { if (e.target === modal) closeSettings(); });
  $('#addKeyBtn').onclick = () => { const i = addKeyRow(null); if (i) i.focus(); };

  $('#saveKeysBtn').onclick = async () => {
    const keys = [];
    keyFields.querySelectorAll('.key-row input').forEach(inp => {
      const v = inp.value.trim();
      if (!v) return;
      // Untouched saved rows send their masked placeholder; the backend
      // resolves it back to the stored key. Edited/new rows send the
      // typed value as a new key.
      keys.push(inp.dataset.masked && v === inp.dataset.masked ? inp.dataset.masked : v);
    });
    if (!keys.length) {
      setSettingsStatus('Paste at least one Groq API key first — or use "Remove All Keys" to clear saved keys.', true);
      return;
    }
    try {
      const r = await fetch('/api/settings', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ keys })
      });
      const data = await r.json();
      if (!r.ok) throw new Error(data.detail || 'Could not save keys.');
      renderSavedKeys(data);
      setSettingsStatus(data.count + ' key(s) saved. You can start clipping now.');
    } catch (e) {
      setSettingsStatus(e.message, true);
    }
  };

  $('#clearKeysBtn').onclick = async () => {
    try {
      const r = await fetch('/api/settings', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ keys: [] })
      });
      renderSavedKeys(await r.json());
      setSettingsStatus('All saved keys removed.');
    } catch (e) {
      setSettingsStatus('Could not remove keys.', true);
    }
  };

  // --- auto-update: prominent modal prompt, checked fresh every launch ---
  const uModal = $('#updateModal'), uText = $('#updateModalText'),
        uNotes = $('#updateModalNotes'), uStatus = $('#updateModalStatus'),
        uBtn = $('#updateApplyBtn');
  async function checkUpdate() {
    try {
      const r = await fetch('/api/update/check');
      const d = await r.json();
      const vEl = $('#appVersion');
      if (vEl && d.current) vEl.textContent = 'v' + d.current;
      if (d.update_available && d.latest) {
        uText.textContent = 'A new version of SIGMA CUT is available: v' + d.latest +
          ' (you have v' + d.current + '). Update now to get the latest fixes and features.';
        if (d.release_notes) {
          uNotes.textContent = d.release_notes.slice(0, 600);
          uNotes.style.display = 'block';
        }
        uModal.classList.add('open');
      }
    } catch (e) { /* offline: stay silent */ }
  }
  $('#updateLaterBtn').onclick = () => {
    uModal.classList.remove('open'); // will prompt again on the next launch
  };
  uBtn.onclick = async () => {
    uBtn.disabled = true;
    uStatus.textContent = 'Downloading the update — SIGMA CUT will restart when it is ready. Do not close the app.';
    try {
      const r = await fetch('/api/update/apply', { method: 'POST' });
      const d = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error(d.detail || 'The update failed. Please try again later.');
      uStatus.textContent = d.message || 'Update downloaded. Restarting…';
    } catch (e) {
      uStatus.textContent = e.message;
      uBtn.disabled = false;
    }
  };
  checkUpdate();

  loadSettings();
})();
