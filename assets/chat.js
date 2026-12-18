// Mongia Media chat assistant. Answers common questions from the site's own data (window.MM_CHAT,
// written by build.py from site.json) and collects quote requests. No outside AI service, no cost.
(() => {
  const D = window.MM_CHAT; if (!D) return;
  const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const money = n => '$' + Number(n).toLocaleString('en-US');
  const track = (name, props) => { try { window.gtag && gtag('event', name, props); } catch (e) {} try { window.clarity && clarity('event', name); } catch (e) {}
    try { window.amplitude && amplitude.track(name, props); } catch (e) {} try { window.fbq && fbq('track', name === 'chat_lead' ? 'Lead' : 'Contact'); } catch (e) {} };

  // ---------- UI ----------
  const root = document.createElement('div');
  root.className = 'mmc';
  root.innerHTML = `
    <button class="mmc-fab" aria-label="Chat with Mongia Media" aria-expanded="false">
      <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 5h16v11H8l-4 4z"/></svg><span>Questions? Chat</span></button>
    <div class="mmc-panel" role="dialog" aria-label="Mongia Media chat" hidden>
      <div class="mmc-head"><div><b>Mongia Media</b><span>Usually replies in a few hours</span></div>
        <button class="mmc-x" aria-label="Close chat">&times;</button></div>
      <div class="mmc-log" aria-live="polite"></div>
      <div class="mmc-chips"></div>
      <form class="mmc-form"><input type="text" placeholder="Type a question..." aria-label="Message" autocomplete="off"><button aria-label="Send">Send</button></form>
    </div>`;
  document.body.append(root);
  const fab = root.querySelector('.mmc-fab'), panel = root.querySelector('.mmc-panel'), log = root.querySelector('.mmc-log'),
        chips = root.querySelector('.mmc-chips'), form = root.querySelector('.mmc-form'), input = form.querySelector('input');
  const transcript = [];
  let started = false, mode = null, lead = {}, step = 0, answered = 0, offered = false;

  const scroll = () => { log.scrollTop = log.scrollHeight; };
  const say = (html, who = 'bot') => {
    const m = document.createElement('div'); m.className = 'mmc-msg ' + who; m.innerHTML = html; log.append(m);
    transcript.push((who === 'bot' ? 'Bot: ' : 'Visitor: ') + m.textContent); scroll();
  };
  const botSay = (html, delay = 350) => new Promise(r => { const t = document.createElement('div'); t.className = 'mmc-msg bot typing'; t.innerHTML = '<i></i><i></i><i></i>'; log.append(t); scroll();
    setTimeout(() => { t.remove(); say(html); r(); }, delay); });
  const setChips = list => { chips.innerHTML = ''; list.forEach(([label, fn]) => { const b = document.createElement('button'); b.type = 'button'; b.textContent = label;
    b.onclick = () => { say(esc(label), 'me'); setChips([]); fn(); }; chips.append(b); }); };
  const menu = () => setChips([['See pricing', pricingMenu], ['Get a quote', startLead], ['What do you shoot?', () => answer('services')],
    ['Areas you cover', () => answer('areas')], ['Current deals', () => answer('promos')], ['Book a call', () => answer('book')]]);

  const open = () => { panel.hidden = false; fab.setAttribute('aria-expanded', 'true'); root.classList.add('on');
    if (!started) { started = true; track('chat_open', { page: location.pathname });
      botSay(`Hi! I'm the Mongia Media assistant. I can answer questions about pricing, packages, availability and what's included, or set you up with a quote from Rick. What can I help with?`, 200).then(menu); }
    setTimeout(() => input.focus(), 50); };
  const close = () => { panel.hidden = true; fab.setAttribute('aria-expanded', 'false'); root.classList.remove('on'); fab.focus(); };
  fab.onclick = () => panel.hidden ? open() : close();
  root.querySelector('.mmc-x').onclick = close;
  addEventListener('keydown', e => { if (e.key === 'Escape' && !panel.hidden) close(); });
  document.addEventListener('click', e => { const a = e.target.closest('[data-chat]'); if (a) { e.preventDefault(); open(); if (a.dataset.chat === 'quote') { say('Get a quote', 'me'); startLead(); } } });

  // ---------- knowledge ----------
  const cats = D.categories;
  const catWords = {
    events: ['event', 'party', 'birthday', 'gala', 'corporate', 'conference', 'diwali', 'festival', 'celebration', 'anniversary', 'sweet 16', 'launch', 'quinceanera', 'bar mitzvah', 'baby shower'],
    concerts: ['concert', 'show', 'music', 'band', 'artist', 'dj', 'tour', 'performer', 'singer', 'rapper', 'gig'],
    portraits: ['headshot', 'portrait', 'linkedin', 'profile pic', 'branding', 'team photo', 'corporate headshot', 'actor', 'model'],
    graduation: ['grad', 'graduation', 'senior', 'cap and gown', 'rutgers', 'commencement'],
    'real-estate': ['real estate', 'listing', 'realtor', 'house', 'home', 'property', 'airbnb', 'zillow', 'mls', 'drone', 'aerial', 'luxury', 'sq ft', 'square feet'],
    social: ['social', 'content', 'instagram', 'tiktok', 'reel', 'reels', 'ugc', 'monthly', 'brand content', 'small business'],
    product: ['product', 'food', 'menu', 'restaurant', 'ecommerce', 'e-commerce', 'shopify', 'amazon', 'etsy', 'catalog'],
    weddings: ['wedding', 'engagement', 'proposal', 'elopement', 'courthouse', 'bride', 'groom', 'mehndi', 'sangeet', 'haldi', 'shaadi', 'reception'],
    family: ['family', 'maternity', 'newborn', 'kids', 'couple', 'pet', 'dog', 'holiday card'],
  };
  const findCat = t => { let best = null, n = 0; for (const [id, ws] of Object.entries(catWords)) { const k = ws.filter(w => t.includes(w)).length; if (k > n) { n = k; best = id; } } return best && cats.find(c => c.id === best); };
  const catCard = c => {
    const pk = c.packages.map(p => `<li><b>${esc(p.name)}</b> ${money(p.price)}${p.per ? ' ' + esc(p.per) : ''}<br><span>${esc(p.features.slice(0, 3).join(' · '))}</span></li>`).join('');
    const ad = c.addons.slice(0, 4).map(a => `${esc(a[0])} (${esc(a[1])})`).join(', ');
    return `<b>${esc(c.title)}</b><ul>${pk}</ul>${ad ? `<p class="mmc-sm">Popular add-ons: ${ad}.</p>` : ''}${c.note ? `<p class="mmc-sm">${esc(c.note)}</p>` : ''}<p class="mmc-sm"><a href="/pricing/#${c.id}">Full details</a></p>`;
  };
  const showCat = async c => { await botSay(catCard(c), 500); answered++; track('chat_answer', { topic: c.id });
    setChips([['Get a quote for this', () => { lead.service = c.title; startLead(); }], ['Other services', pricingMenu], ['Ask something else', ask]]); };
  const pricingMenu = () => botSay('Which kind of shoot?').then(() => setChips(cats.map(c => [`${c.title} (from ${money(c.from)})`, () => showCat(c)])));
  const ask = () => botSay('Sure, type your question below.').then(() => { setChips([]); input.focus(); });

  const A = {
    services: () => `Rick shoots ${cats.map(c => c.title.toLowerCase()).join(', ')}. Photo, video or both, edited and delivered in a private online gallery.`,
    experience: () => `${esc(D.experience)}`,
    areas: () => `${esc(D.areas)} Prices are the same everywhere.`,
    turnaround: () => `Real estate photos arrive the next day. Headshots take about 3 days, and portraits, events and graduations about 5. Most event packages include previews within 24 hours, and rush delivery is available.`,
    booking: () => `A 25% retainer holds your date, and the rest is due on the shoot day. The easiest first step is a free 30 minute planning call, or I can take your details and Rick will reach out.`,
    book: () => `You can <a href="${esc(D.booking)}" target="_blank" rel="noopener">pick a time for a free 30 minute call here</a>. Or I can grab your details and Rick will text or email you.`,
    promos: () => D.promotions.length ? 'Current deals:<ul>' + D.promotions.map(p => `<li>${esc(p)}</li>`).join('') + '</ul>' : 'No special deals running right now, but the packages are already priced below most local studios.',
    video: () => `Yes. Rick shoots video too: highlight films, recap reels for Instagram and TikTok, walkthrough videos for listings and concert recaps. The Full Story event package covers photo and video together.`,
    contact: () => `You can reach Rick at <a href="mailto:${esc(D.email)}">${esc(D.email)}</a> or <a href="${esc(D.whatsappLink)}" target="_blank" rel="noopener">WhatsApp ${esc(D.phone)}</a>. Or leave your details here and he'll reach out.`,
    rights: () => `Personal packages include personal-use rights, and business packages include use in your own marketing and ads. You get high-resolution downloads in a private online gallery.`,
    raw: () => `Every package comes fully edited. Raw video footage is available as an add-on on event and social packages.`,
    gear: () => `Rick shoots on a Canon full-frame mirrorless setup with prime and zoom lenses, flash and wireless audio for video.`,
    cancel: () => `If plans change, let Rick know as early as possible and he'll work with you to reschedule. Details are covered on your planning call.`,
    price: () => `Packages start at $149 for headshots, family and grad minis, $165 for real estate, $350 for concerts and $375 for events. Which kind of shoot are you planning?`,
    hello: () => `Hi! What are you planning? I can share pricing for any kind of shoot or set you up with a quote.`,
    thanks: () => `Anytime! Anything else I can help with?`,
    human: () => `I'll pass you to Rick directly. Let me grab your details so he can reach out personally.`,
  };
  const rules = [
    [/\b(hi|hey|hello|yo|sup|good (morning|afternoon|evening))\b/, 'hello'],
    [/\b(thank|thanks|thx|ty|appreciate)/, 'thanks'],
    [/(human|real person|talk to (rick|someone)|speak to|call me|text me)/, 'human'],
    [/(deal|discount|promo|coupon|offer|special|sale|student|cheaper)/, 'promos'],
    [/(where|area|location|travel|come to|nyc|new york|jersey|seattle|washington|brooklyn|manhattan|bellevue|everett)/, 'areas'],
    [/(how long|turnaround|when will i get|deliver|delivery|how fast|rush|ready by)/, 'turnaround'],
    [/(deposit|retainer|pay|payment|venmo|zelle|cash app|card)/, 'booking'],
    [/(book|schedule|availab|open date|free on|consult|call)/, 'book'],
    [/(experience|portfolio|how long have you|years|past work|clients|who have you|madison square|msg|njpac|worked with)/, 'experience'],
    [/(video|film|reel|videograph|highlight)/, 'video'],
    [/(raw|unedited|all the photos|every photo)/, 'raw'],
    [/(rights|license|commercial use|usage|print)/, 'rights'],
    [/(camera|gear|equipment|lens)/, 'gear'],
    [/(cancel|refund|reschedul|rain)/, 'cancel'],
    [/(contact|email|phone|number|whatsapp|reach)/, 'contact'],
    [/(what do you (shoot|do|offer)|services|types of)/, 'services'],
    [/(price|pricing|cost|how much|rate|charge|package|\$|budget|quote|afford)/, 'price'],
  ];

  const route = async raw => {
    const t = ' ' + raw.toLowerCase().replace(/[^\w$ ]+/g, ' ') + ' ';
    const wantsQuote = /(quote|interested|want to book|book you|hire|reserve|lock in|sign me up)/.test(t);
    const c = findCat(t);
    if (wantsQuote) { if (c) lead.service = c.title; return startLead(); }
    let key = null; for (const [re, k] of rules) if (re.test(t)) { key = k; break; }
    if (c && (!key || ['price', 'video', 'hello', 'book', 'booking'].includes(key))) {
      if (key === 'video' && !['events', 'concerts', 'weddings'].includes(c.id)) { await botSay(A.video()); }
      return showCat(c);
    }
    if (key === 'human') { await botSay(A.human()); return startLead(); }
    if (key) { await botSay(A[key]()); answered++; track('chat_answer', { topic: key });
      if (key === 'price') return pricingMenu();
      if (answered >= 2 && !offered) { offered = true; await botSay('Want Rick to send you a personal quote? It takes about 30 seconds.'); return setChips([['Yes, get a quote', startLead], ['Not yet', menu]]); }
      return menu(); }
    track('chat_unanswered', { q: raw.slice(0, 100) });
    await botSay(`Good question. I don't want to guess on that one, so let me pass it to Rick and he'll answer you personally.`);
    lead.question = raw; return startLead();
  };

  // ---------- lead capture ----------
  const steps = [
    ['name', 'What\'s your name?', v => v.length > 1, 'text'],
    ['email', 'What\'s the best email to reach you?', v => /^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(v), 'email'],
    ['phone', 'And a phone number for a quick text? (Type "skip" if you\'d rather not.)', v => v.toLowerCase() === 'skip' || v.replace(/\D/g, '').length >= 10, 'tel'],
    ['service', 'What kind of shoot is it?', v => v.length > 1, 'text'],
    ['date', 'When is it? A date or rough timeframe is fine.', v => v.length > 1, 'text'],
    ['location', 'Where will it be? City or venue.', v => v.length > 1, 'text'],
    ['notes', 'Anything else Rick should know? Guest count, budget, ideas. (Or type "no".)', v => v.length > 0, 'text'],
  ];
  const startLead = async () => {
    mode = 'lead'; step = 0; track('chat_lead_start', { page: location.pathname });
    await botSay('Great, a few quick questions and Rick will reach out personally.'); nextStep();
  };
  const nextStep = async () => {
    while (step < steps.length && lead[steps[step][0]]) step++;
    if (step >= steps.length) return submitLead();
    const [key, q, , type] = steps[step];
    input.type = type; await botSay(q);
    if (key === 'service') setChips(cats.map(c => [c.title, () => { lead.service = c.title; step++; nextStep(); }]).concat([['Something else', () => { setChips([]); input.focus(); }]]));
    else setChips([]);
    input.focus();
  };
  const takeLead = async v => {
    const [key, , ok] = steps[step];
    if (!ok(v)) return botSay(key === 'email' ? 'Hmm, that email doesn\'t look right. Mind checking it?' : key === 'phone' ? 'Please enter a 10 digit number, or type "skip".' : 'Could you add a little more detail?');
    lead[key] = key === 'phone' && v.toLowerCase() === 'skip' ? '' : v; step++; nextStep();
  };
  const submitLead = async () => {
    mode = null; input.type = 'text'; setChips([]);
    const L = D.lead, payload = { name: lead.name, email: lead.email, phone: lead.phone || '', service: lead.service, date: lead.date, location: lead.location,
      notes: [lead.notes && !/^no\.?$/i.test(lead.notes) ? lead.notes : '', lead.question ? 'Question: ' + lead.question : ''].filter(Boolean).join(' | '),
      page: location.href, transcript: transcript.join('\n').slice(-3500) };
    let sent = false;
    if (L && L.action) {
      const fd = new FormData(); for (const [k, id] of Object.entries(L.fields)) if (id) fd.append(id, payload[k] || '');
      try { await fetch(L.action, { method: 'POST', mode: 'no-cors', body: fd }); sent = true; } catch (e) {}
    }
    track('chat_lead', { service: payload.service, page: location.pathname });
    if (sent) {
      await botSay(`Thanks ${esc(lead.name.split(' ')[0])}! Rick has your details and will reach out within a few hours. Want to lock in a time now? <a href="${esc(D.booking)}" target="_blank" rel="noopener">Pick a free planning call</a>.`);
    } else {
      const body = encodeURIComponent(Object.entries(payload).filter(([k]) => k !== 'transcript').map(([k, v]) => `${k}: ${v}`).join('\n'));
      await botSay(`Almost done. <a href="mailto:${esc(D.email)}?subject=${encodeURIComponent('Quote request: ' + payload.service)}&body=${body}">Tap here to send your details to Rick</a>, or <a href="${esc(D.booking)}" target="_blank" rel="noopener">book a free call</a>.`);
    }
    lead = {}; setChips([['Ask another question', ask], ['See pricing', pricingMenu]]);
  };

  form.addEventListener('submit', e => { e.preventDefault(); const v = input.value.trim(); if (!v) return; input.value = ''; say(esc(v), 'me'); setChips([]);
    if (mode === 'lead') takeLead(v); else route(v); });

  // gentle nudge on pricing and service pages after 25 seconds
  if (/\/(pricing|.*-photographer|real-estate-photography|events|portraits|graduation|concerts)\//.test(location.pathname) && !(() => { try { return sessionStorage.getItem('mmc-nudge'); } catch (e) { return null; } })()) {
    setTimeout(() => { if (started || !panel.hidden) return; try { sessionStorage.setItem('mmc-nudge', '1'); } catch (e) {} root.classList.add('nudge');
      const n = document.createElement('div'); n.className = 'mmc-nudge'; n.innerHTML = 'Want a quick quote? Ask me anything.<button aria-label="Dismiss">&times;</button>';
      n.onclick = e => { n.remove(); if (e.target.tagName !== 'BUTTON') open(); }; root.append(n); }, 25000);
  }
})();
