// Small enhancements on top of pre-rendered pages: photo strip motion, photo viewer, copy buttons.
const $ = s => document.querySelector(s);

// date, time and timezone of a submission, in the visitor's own time and in Eastern time
window.MM_STAMP = () => {
  const d = new Date(); let tz = ''; try { tz = Intl.DateTimeFormat().resolvedOptions().timeZone || ''; } catch (e) {}
  const f = zone => { try { return d.toLocaleString('en-US', { timeZone: zone, weekday: 'short', month: 'short', day: 'numeric', year: 'numeric', hour: 'numeric', minute: '2-digit', timeZoneName: 'short' }); } catch (e) { return d.toString(); } };
  const off = -d.getTimezoneOffset(), sign = off >= 0 ? '+' : '-', h = String(Math.floor(Math.abs(off) / 60)).padStart(2, '0'), m = String(Math.abs(off) % 60).padStart(2, '0');
  return { local: f(tz || undefined), timezone: `${tz || 'Unknown'} (UTC${sign}${h}:${m})`, eastern: f('America/New_York') };
};
const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;

// old #gallery links from the previous version of the site
const oldLink = () => { const h = location.hash.slice(1); const t = h && document.querySelector(`[data-gallery="${h}"]`); if (t && !document.getElementById(h)) location.replace(t.getAttribute('href')); };
oldLink(); addEventListener('hashchange', oldLink);

// curved strip: slow constant drift; cards near the edges turn toward the viewer
(() => {
  const box = $('#strip'), track = $('#track'); if (!box) return;
  [...track.children].forEach(c => { const k = c.cloneNode(true); k.setAttribute('aria-hidden', 'true'); k.querySelector('img').alt = ''; track.append(k); });
  const cards = [...track.children]; let x = 0, half = 0, last = performance.now(), speed = 30, target = 30;
  const measure = () => { half = track.scrollWidth / 2 + 6; }; measure(); addEventListener('resize', measure); addEventListener('load', measure);
  box.addEventListener('mouseenter', () => target = 8); box.addEventListener('mouseleave', () => target = 30);
  (function frame(t) {
    const dt = Math.min(64, t - last) / 1000; last = t; speed += (target - speed) * 0.06;
    if (!reduce) x -= speed * dt; if (half && -x > half) x += half;
    track.style.transform = `translate3d(${x}px,0,0)`;
    const W = box.clientWidth, cx = W / 2;
    for (const c of cards) { const d = Math.max(-1.3, Math.min(1.3, (c.offsetLeft + x + c.offsetWidth / 2 - cx) / (W / 2)));
      c.style.transform = `translateZ(${Math.abs(d) * 70}px) rotateY(${-d * 18}deg)`; }
    requestAnimationFrame(frame);
  })(last);
})();

// photo viewer on gallery pages
(() => {
  const grid = $('#gGrid'), v = $('#viewer'); if (!grid || !v) return;
  const items = [...grid.querySelectorAll('a[data-full]')], title = grid.dataset.title;
  let vi = 0, lastFocus = null;
  const show = i => { vi = (i + items.length) % items.length; const a = items[vi];
    $('#vImg').src = a.dataset.full; $('#vImg').alt = a.querySelector('img').alt;
    $('#vCount').textContent = `${title}  ${vi + 1} / ${items.length}`; new Image().src = items[(vi + 1) % items.length].dataset.full; };
  const open = i => { lastFocus = document.activeElement; v.hidden = false; document.body.style.overflow = 'hidden'; show(i); $('#vClose').focus(); };
  const close = () => { v.hidden = true; document.body.style.overflow = ''; if (lastFocus) lastFocus.focus(); };
  items.forEach((a, i) => a.addEventListener('click', e => { if (e.metaKey || e.ctrlKey) return; e.preventDefault(); open(i); }));
  $('#vClose').onclick = close; $('#vPrev').onclick = () => show(vi - 1); $('#vNext').onclick = () => show(vi + 1);
  $('#vStage').addEventListener('click', e => { if (e.target.id === 'vStage') close(); });
  addEventListener('keydown', e => { if (v.hidden) return; if (e.key === 'Escape') close(); if (e.key === 'ArrowRight') show(vi + 1); if (e.key === 'ArrowLeft') show(vi - 1); });
  let tx = null; v.addEventListener('touchstart', e => tx = e.touches[0].clientX, {passive: true});
  v.addEventListener('touchend', e => { if (tx === null) return; const dx = e.changedTouches[0].clientX - tx; if (Math.abs(dx) > 50) show(vi + (dx < 0 ? 1 : -1)); tx = null; });
})();

// copy buttons in the contact list
document.querySelectorAll('[data-copy]').forEach(b => b.addEventListener('click', () => {
  const v = b.dataset.copy, done = () => { const t = document.createElement('div'); t.className = 'toast'; t.setAttribute('role', 'status'); t.textContent = 'Copied ' + v; document.body.append(t); setTimeout(() => t.remove(), 1800); };
  try { navigator.clipboard.writeText(v).then(done); } catch (e) {}
}));

// home page gallery tiles: crossfade through each gallery's photos every few seconds
(() => {
  const tiles = [...document.querySelectorAll('.tile[data-cycle]')]; if (reduce || !tiles.length) return;
  const visible = new Set();
  const io = new IntersectionObserver(es => es.forEach(en => en.isIntersecting ? visible.add(en.target) : visible.delete(en.target)), { threshold: 0.2 });
  tiles.forEach((tile, n) => {
    let list; try { list = JSON.parse(tile.dataset.cycle); } catch { return; }
    if (!list || list.length < 2) return;
    io.observe(tile);
    let i = 0, busy = false;
    const step = () => {
      if (busy || document.hidden || !visible.has(tile)) return;
      busy = true; i = (i + 1) % list.length;
      const old = tile.querySelector('img'), img = new Image();
      img.alt = old.alt; img.decoding = 'async'; img.className = 'fade';
      img.onload = () => {
        old.after(img);
        requestAnimationFrame(() => requestAnimationFrame(() => img.classList.add('on')));
        setTimeout(() => { old.remove(); img.className = ''; busy = false; }, 1300);
      };
      img.onerror = () => { busy = false; };
      img.src = list[i];
    };
    // stagger tiles so they don't all change at once
    setTimeout(() => setInterval(step, 4500), 1200 + n * 650);
  });
})();

// conversion tracking: sends the same event to every analytics tool that is loaded
(() => {
  const send = (name, props) => {
    try { window.gtag && gtag('event', name, props); } catch (e) {}
    try { window.dataLayer && dataLayer.push(Object.assign({ event: name }, props)); } catch (e) {}
    try { window.clarity && clarity('event', name); } catch (e) {}
    try { window.amplitude && amplitude.track(name, props); } catch (e) {}
    try { window.fbq && fbq('trackCustom', name, props); } catch (e) {}
  };
  const rules = [
    [a => /calendar\.google\.com|appointments/.test(a.href), 'book_call_click'],
    [a => /wa\.me/.test(a.href), 'whatsapp_click'],
    [a => a.href.startsWith('mailto:'), 'email_click'],
    [a => a.href.startsWith('tel:'), 'phone_click'],
    [a => /instagram\.com/.test(a.href), 'instagram_click'],
    [a => /\/pricing\//.test(a.getAttribute('href') || ''), 'pricing_click'],
  ];
  document.addEventListener('click', e => {
    const a = e.target.closest('a'); if (!a || !a.href) return;
    for (const [test, name] of rules) if (test(a)) { send(name, { link_text: (a.textContent || '').trim().slice(0, 60), page: location.pathname }); break; }
  });
  const c = document.querySelector('[data-copy]') && document.querySelectorAll('[data-copy]');
  c && c.forEach(b => b.addEventListener('click', () => send('contact_copy', { value_type: b.dataset.copy.includes('@') ? 'email' : 'phone', page: location.pathname })));
})();

// contact form: validates, then sends to the Mongia Media leads Google Form (Sheet + email alert)
(() => {
  document.querySelectorAll('form.cform').forEach(form => {
    const status = form.querySelector('.cf-status'), btn = form.querySelector('button[type=submit]');
    let F = {}; try { F = JSON.parse(form.dataset.f); } catch (e) {}
    const val = n => (form.elements[n] && form.elements[n].value || '').trim();
    const mark = (el, bad) => { const l = el.closest('label'); l && l.classList.toggle('bad', bad); };
    form.addEventListener('input', e => mark(e.target, false));
    form.addEventListener('change', e => mark(e.target, false));
    form.addEventListener('submit', async e => {
      e.preventDefault();
      if (val('website')) return; // bot filled the hidden field
      let first = null;
      for (const el of form.querySelectorAll('[required]')) {
        let bad = !el.value.trim();
        if (!bad && el.type === 'email') bad = !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(el.value.trim());
        if (!bad && el.type === 'tel') bad = el.value.replace(/\D/g, '').length < 10;
        mark(el, bad); if (bad && !first) first = el;
      }
      if (first) { status.textContent = 'Please fill in the highlighted fields.'; status.className = 'cf-status err'; first.focus(); return; }
      btn.disabled = true; btn.textContent = 'Sending...'; status.textContent = ''; status.className = 'cf-status';
      const data = { name: val('name'), email: val('email'), phone: val('phone'), service: val('service'), budget: val('budget'),
        location: val('location'), date: val('date'), contactMethod: val('contactMethod'), heardFrom: val('heardFrom'),
        message: val('message'), page: location.href, source: 'Contact form' + (form.dataset.promo && !document.documentElement.classList.contains('promo-over') ? ' (' + form.dataset.promo + ')' : '') };
      const ts = window.MM_STAMP(); data.submittedLocal = ts.local; data.timezone = ts.timezone; data.submittedEastern = ts.eastern;
      const fd = new FormData(); for (const [k, id] of Object.entries(F)) if (id && data[k] !== undefined) fd.append(id, data[k]);
      try {
        await fetch(form.action, { method: 'POST', mode: 'no-cors', body: fd });
        const props = { service: data.service, budget: data.budget, page: location.pathname };
        try { window.gtag && gtag('event', 'generate_lead', props); } catch (x) {}
        try { window.clarity && clarity('event', 'contact_form_submit'); } catch (x) {}
        try { window.amplitude && amplitude.track('contact_form_submit', props); } catch (x) {}
        try { window.fbq && fbq('track', 'Lead'); } catch (x) {}
        form.reset(); form.classList.add('sent');
        status.innerHTML = `Thanks ${data.name.split(' ')[0].replace(/[<>&"]/g, '')}! Your inquiry is in. You'll hear back within a few hours.`;
        status.className = 'cf-status ok';
        btn.textContent = 'Sent';
      } catch (x) {
        status.innerHTML = 'Something went wrong. Please email <a href="mailto:rick@mongiamedia.com">rick@mongiamedia.com</a> or text +1 425 312 3935.';
        status.className = 'cf-status err'; btn.disabled = false; btn.textContent = 'Send inquiry';
      }
    });
  });
})();

// ---------- holiday promo: countdowns, pop-up, contact form tag ----------
(() => {
  const html = document.documentElement;
  const modal = document.getElementById('promo-modal');
  const endsAt = el => new Date(el.dataset.ends).getTime();
  const anyEnd = document.querySelector('[data-ends]');
  if (!anyEnd) return;
  const ends = endsAt(anyEnd);
  const over = () => Date.now() > ends;
  if (over()) { html.classList.add('promo-over'); return; }
  const parts = () => { let s = Math.max(0, Math.floor((ends - Date.now()) / 1000)); const d = Math.floor(s / 86400); s -= d * 86400;
    const h = Math.floor(s / 3600); s -= h * 3600; const m = Math.floor(s / 60); return { d, h, m, s: s - m * 60 }; };
  const tick = () => {
    if (over()) { html.classList.add('promo-over'); if (modal) modal.hidden = true; return; }
    const t = parts();
    document.querySelectorAll('.pb-cd').forEach(el => { el.textContent = `Ends in ${t.d}d ${t.h}h ${t.m}m`; });
    document.querySelectorAll('.pm-cd').forEach(el => { el.innerHTML = `Ends in <b>${t.d}</b>days <b>${t.h}</b>hrs <b>${t.m}</b>min`; });
  };
  tick(); setInterval(tick, 30000);
  const track = (n, p) => { try { window.gtag && gtag('event', n, p); } catch (e) {} try { window.clarity && clarity('event', n); } catch (e) {} try { window.amplitude && amplitude.track(n, p); } catch (e) {} };

  // tag contact form inquiries during the sale so they show up in the Sheet
  const cf = document.getElementById('contact-form');
  if (cf) {
    cf.dataset.promo = 'Holiday 20% off';
    if (/promo=/.test(location.search)) { const msg = cf.querySelector('[name=message]'); if (msg && !msg.value) msg.placeholder = 'Tell me about the shoot and the date you have in mind. Your holiday 20% off is already noted.'; }
  }

  // pop-up: once every 3 days per visitor, not on the contact page
  if (!modal || /^\/contact\//.test(location.pathname)) return;
  const key = 'mm-promo-' + modal.dataset.id;
  let last = 0; try { last = +localStorage.getItem(key) || 0; } catch (e) {}
  if (Date.now() - last < 3 * 864e5) return;
  let prev = null;
  const close = how => { modal.hidden = true; document.body.style.overflow = ''; try { localStorage.setItem(key, String(Date.now())); } catch (e) {}
    track('promo_popup_close', { how }); if (prev) prev.focus(); };
  const show = () => {
    if (over() || document.querySelector('.mmc.on')) return;
    prev = document.activeElement; modal.hidden = false; document.body.style.overflow = 'hidden';
    modal.querySelector('.pm-card').focus({ preventScroll: true }); track('promo_popup_view', { page: location.pathname });
  };
  modal.addEventListener('click', ev => { if (ev.target === modal) close('backdrop'); });
  modal.querySelector('.pm-x').addEventListener('click', () => close('x'));
  modal.querySelectorAll('a').forEach(a => a.addEventListener('click', () => { try { localStorage.setItem(key, String(Date.now())); } catch (e) {} track('promo_popup_click', { to: a.getAttribute('href') }); }));
  addEventListener('keydown', ev => { if (ev.key === 'Escape' && !modal.hidden) close('esc');
    if (ev.key === 'Tab' && !modal.hidden) { const f = [...modal.querySelectorAll('a,button')]; const i = f.indexOf(document.activeElement);
      if (ev.shiftKey && i <= 0) { ev.preventDefault(); f[f.length - 1].focus(); } else if (!ev.shiftKey && i === f.length - 1) { ev.preventDefault(); f[0].focus(); } } });
  setTimeout(show, 3500);
})();
