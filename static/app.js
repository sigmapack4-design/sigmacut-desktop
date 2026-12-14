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

  // hero entrance is CSS-driven (staggered .h-line / heroRise animations)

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
          body: JSON.stringify({ url, num_clips: parseInt(num), lang, options: proOptions() })
        });
        const data = await r.json();
        if (!r.ok) throw new Error(data.detail || 'Server error');
        jobId = data.job_id;
      } else {
        if (!pickedFile) throw new Error('Please select a video file first.');
        statusMsg.textContent = 'Uploading your video…';
        const fd = new FormData();
        fd.append('file', pickedFile); fd.append('num_clips', num); fd.append('lang', lang); fd.append('options', JSON.stringify(proOptions()));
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

  // ---------- motion: scroll reveals, card tilt, hero particles ----------
  const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  // (scroll-triggered reveals are handled by the inline script in index.html)

  // feature-card 3D tilt + cursor glow (fine pointers only, never touch)
  if (!reducedMotion && window.matchMedia('(hover: hover) and (pointer: fine)').matches) {
    document.querySelectorAll('.bcard').forEach((card) => {
      card.addEventListener('mousemove', (e) => {
        const r = card.getBoundingClientRect();
        const px = (e.clientX - r.left) / r.width;
        const py = (e.clientY - r.top) / r.height;
        card.style.setProperty('--mx', (px * 100).toFixed(1) + '%');
        card.style.setProperty('--my', (py * 100).toFixed(1) + '%');
        card.style.transform = 'perspective(850px) rotateX(' + ((0.5 - py) * 7).toFixed(2) + 'deg) rotateY(' + ((px - 0.5) * 7).toFixed(2) + 'deg) translateY(-4px)';
      });
      card.addEventListener('mouseleave', () => { card.style.transform = ''; });
    });
  }

  // Hero particle cloud: a slowly rotating pseudo-3D point sphere rendered
  // on a 2D canvas (lightweight — no WebGL). Pure decoration: it sits
  // behind the hero content with pointer-events:none, reacts gently to
  // the mouse, adapts its particle count to screen size, and pauses when
  // the hero is off-screen or the tab is hidden.
  (function heroParticles() {
    const canvas = document.getElementById('heroCanvas');
    if (!canvas || reducedMotion) return;
    const hero = canvas.parentElement;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;
    const DPR = Math.min(window.devicePixelRatio || 1, 1.5);
    let W = 0, H = 0, parts = [], raf = 0, running = false, inView = true;
    let mx = 0, my = 0, tx = 0, ty = 0, angle = 0;

    function targetCount() {
      if (window.innerWidth < 640) return 130;
      if (window.innerWidth < 1100) return 230;
      return 340;
    }
    function build() {
      parts = [];
      const n = targetCount();
      for (let i = 0; i < n; i++) {
        const y = 1 - (i / Math.max(1, n - 1)) * 2;
        const r = Math.sqrt(Math.max(0, 1 - y * y));
        const th = i * 2.399963; // golden angle -> even sphere distribution
        parts.push({
          x: Math.cos(th) * r, y: y * 0.92, z: Math.sin(th) * r,
          s: 0.6 + Math.random() * 0.9,
          p: Math.random() * 6.2832,
          drift: 0.85 + Math.random() * 0.3
        });
      }
    }
    function resize() {
      const rect = hero.getBoundingClientRect();
      W = rect.width; H = rect.height;
      canvas.width = Math.round(W * DPR);
      canvas.height = Math.round(H * DPR);
      ctx.setTransform(DPR, 0, 0, DPR, 0, 0);
    }
    function frame(now) {
      if (!running) return;
      angle += 0.0016;
      tx += (mx - tx) * 0.035;
      ty += (my - ty) * 0.035;
      ctx.clearRect(0, 0, W, H);
      const cx = W / 2 + tx * 26;
      const cy = Math.min(H * 0.30, 300) + ty * 16;
      const R = Math.min(W * 0.30, 330);
      const cosA = Math.cos(angle), sinA = Math.sin(angle);
      const tiltX = 0.42 + ty * 0.15;
      const cosT = Math.cos(tiltX), sinT = Math.sin(tiltX);
      ctx.globalCompositeOperation = 'lighter';
      for (let i = 0; i < parts.length; i++) {
        const p = parts[i];
        const wob = 1 + 0.045 * Math.sin(now * 0.00055 * p.drift + p.p);
        const x1 = p.x * cosA - p.z * sinA;   // rotate around Y
        const z1 = p.x * sinA + p.z * cosA;
        const y2 = p.y * cosT - z1 * sinT;   // tilt around X
        const z2 = p.y * sinT + z1 * cosT;
        const persp = 1 / (1.65 - z2 * 0.55);
        const sx = cx + x1 * R * wob * persp;
        const sy = cy + y2 * R * wob * persp;
        const depth = (z2 + 1) / 2;          // 0 = back, 1 = front
        const rad = p.s * (0.6 + depth * 1.6);
        const alpha = 0.10 + depth * 0.55;
        ctx.beginPath();
        ctx.fillStyle = 'rgba(255,' + Math.round(104 + depth * 46) + ',26,' + alpha.toFixed(3) + ')';
        ctx.arc(sx, sy, rad, 0, 6.2832);
        ctx.fill();
      }
      ctx.globalCompositeOperation = 'source-over';
      raf = requestAnimationFrame(frame);
    }
    function start() { if (!running) { running = true; raf = requestAnimationFrame(frame); } }
    function stop() { running = false; if (raf) cancelAnimationFrame(raf); }

    hero.addEventListener('mousemove', (e) => {
      const r = hero.getBoundingClientRect();
      mx = ((e.clientX - r.left) / r.width - 0.5) * 2;
      my = ((e.clientY - r.top) / r.height - 0.5) * 2;
    });
    hero.addEventListener('mouseleave', () => { mx = 0; my = 0; });

    if ('IntersectionObserver' in window) {
      new IntersectionObserver((entries) => {
        inView = entries[0].isIntersecting;
        if (inView && !document.hidden) start(); else stop();
      }, { threshold: 0.02 }).observe(hero);
    }
    document.addEventListener('visibilitychange', () => {
      if (document.hidden) stop(); else if (inView) start();
    });
    let rsz = 0;
    window.addEventListener('resize', () => {
      clearTimeout(rsz);
      rsz = setTimeout(() => { resize(); build(); }, 180);
    });

    resize();
    build();
    start();
  })();


  // ---------- Pro studio ----------
  function proOptions() {
    return {
      style_id: $('#styleSel').value, grade_id: $('#gradeSel').value,
      effect_id: $('#effectSel').value, hook_template: $('#hookSel').value,
      hook_text: $('#hookText').value.trim(),
      copyright_guard: $('#copyrightGuard').checked,
      aspect: $('#aspectSel').value, quality: $('#qualitySel').value,
      music: $('#musicSel').value, broll: $('#brollSel').value,
      face_reframe: $('#faceReframe').checked, thumbnail: $('#thumbMaker').checked
    };
  }
  let isPro = false;
  function applyProLock() {
    ['styleSel','gradeSel','effectSel','hookSel','hookText','copyrightGuard','aspectSel','qualitySel','musicSel','brollSel','faceReframe','thumbMaker'].forEach(id => {
      document.getElementById(id).disabled = !isPro;
    });
    $('#proLockNote').textContent = isPro
      ? '— Pro active ✓ All studio features unlocked.'
      : '— 120 caption styles, grades, effects, hooks & copyright guard. Pro $29/year (see Pricing). Free plan stays unlimited.';
  }
  async function loadPro() {
    try {
      const cat = await (await fetch('/api/pro/catalog')).json();
      cat.styles.forEach(st => { const o=document.createElement('option'); o.value=st.id; o.textContent=st.name; $('#styleSel').appendChild(o); });
      cat.grades.filter(g=>g.id!=='none').forEach(g => { const o=document.createElement('option'); o.value=g.id; o.textContent=g.name; $('#gradeSel').appendChild(o); });
      cat.effects.filter(e=>e.id!=='none').forEach(e => { const o=document.createElement('option'); o.value=e.id; o.textContent=e.name; $('#effectSel').appendChild(o); });
      cat.music.filter(m=>m.id!=='none').forEach(m => { const o=document.createElement('option'); o.value=m.id; o.textContent=m.name; $('#musicSel').appendChild(o); });
      cat.broll.filter(b=>b.id!=='none').forEach(b => { const o=document.createElement('option'); o.value=b.id; o.textContent=b.name; $('#brollSel').appendChild(o); });
      cat.hooks.filter(h=>h.id!=='none').forEach(h => { const o=document.createElement('option'); o.value=h.id; o.textContent=h.name; $('#hookSel').appendChild(o); });
      const lic = await (await fetch('/api/license')).json();
      isPro = !!lic.pro;
      if (isPro) $('#licenseStatus').textContent = '✓ Pro active — ' + lic.days_left + ' days left.';
    } catch (e) { /* offline */ }
    applyProLock();
  }
  $('#activateBtn').onclick = async () => {
    const key = $('#licenseKey').value.trim();
    const st = $('#licenseStatus');
    if (!key) { st.textContent = 'Paste your license key first.'; st.classList.add('err'); return; }
    try {
      const r = await fetch('/api/license/activate', { method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({key}) });
      const d = await r.json();
      if (!r.ok) throw new Error(d.detail || 'Activation failed.');
      isPro = true; applyProLock();
      st.classList.remove('err');
      st.textContent = '✓ Pro activated — ' + d.days_left + ' days left. Enjoy the studio!';
    } catch (e) { st.textContent = e.message; st.classList.add('err'); }
  };
  loadPro();

  // ---------- Reviews ----------
  function renderReviews(list) {
    const box = $('#reviewList');
    if (!list || !list.length) { box.innerHTML = '<p style="color:var(--muted)">No reviews yet — be the first.</p>'; return; }
    box.innerHTML = '';
    list.slice().reverse().forEach(rv => {
      const d = document.createElement('div'); d.className = 'review-card';
      const stars = document.createElement('div'); stars.className='stars'; stars.textContent = '★'.repeat(rv.rating) + '☆'.repeat(5-rv.rating);
      const t = document.createElement('p'); t.textContent = rv.text; t.style.margin='6px 0';
      const n = document.createElement('small'); n.textContent = '— ' + rv.name; n.style.color='var(--muted)';
      d.append(stars,t,n); box.appendChild(d);
    });
  }
  fetch('/api/reviews').then(r=>r.json()).then(d=>renderReviews(d.reviews)).catch(()=>{});
  $('#revBtn').onclick = async () => {
    try {
      const r = await fetch('/api/reviews', { method:'POST', headers:{'Content-Type':'application/json'},
        body: JSON.stringify({ name: $('#revName').value, rating: parseInt($('#revRating').value), text: $('#revText').value }) });
      const d = await r.json();
      if (!r.ok) throw new Error(d.detail || 'Could not submit.');
      renderReviews(d.reviews); $('#revText').value='';
      $('#revStatus').textContent = '✓ Thanks for your review!';
    } catch (e) { $('#revStatus').textContent = e.message; $('#revStatus').classList.add('err'); }
  };

  // ---------- Contact ----------
  $('#ctBtn').onclick = async () => {
    try {
      const r = await fetch('/api/contact', { method:'POST', headers:{'Content-Type':'application/json'},
        body: JSON.stringify({ name: $('#ctName').value, email: $('#ctEmail').value, message: $('#ctMsg').value }) });
      const d = await r.json();
      if (!r.ok) throw new Error(d.detail || 'Could not send.');
      $('#ctStatus').textContent = '✓ ' + d.message; $('#ctMsg').value='';
    } catch (e) { $('#ctStatus').textContent = e.message; $('#ctStatus').classList.add('err'); }
  };

  // ---------- Cookie consent ----------
  (function cookies() {
    const banner = $('#cookieBanner');
    if (!localStorage.getItem('sigmacut_cookie_consent')) banner.style.display = 'flex';
    const choose = (v) => { localStorage.setItem('sigmacut_cookie_consent', v); banner.style.display = 'none'; };
    $('#cookieAccept').onclick = () => choose('accepted');
    $('#cookieDecline').onclick = () => choose('declined');
  })();

  loadSettings();
})();
