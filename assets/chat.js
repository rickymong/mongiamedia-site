// Mongia Media chat assistant. Answers common questions from the site's own data (window.MM_CHAT,
// written by build.py from site.json) in a relaxed, texting style, and collects quote requests.
(() => {
  const D = window.MM_CHAT; if (!D) return;
  const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const money = n => '$' + Number(n).toLocaleString('en-US');
  const pick = a => a[Math.floor(Math.random() * a.length)];
  const list = a => a.length < 2 ? a.join('') : a.slice(0, -1).join(', ') + ' and ' + a[a.length - 1];
  const lc = s => s.charAt(0).toLowerCase() + s.slice(1);
  const track = (name, props) => { try { window.gtag && gtag('event', name, props); } catch (e) {} try { window.clarity && clarity('event', name); } catch (e) {}
    try { window.amplitude && amplitude.track(name, props); } catch (e) {} try { window.fbq && name === 'chat_lead' && fbq('track', 'Lead'); } catch (e) {} };
  const stamp = window.MM_STAMP;
  const P = D.promo && Date.now() < new Date(D.promo.ends).getTime() ? D.promo : null;
  const salePrice = n => P ? Math.round(n * (100 - P.percent) / 100) : n;

  // ---------- UI ----------
  const root = document.createElement('div');
  root.className = 'mmc';
  root.innerHTML = `
    <button class="mmc-fab" aria-label="Chat with Mongia Media" aria-expanded="false">
      <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 5h16v11H8l-4 4z"/></svg><span>Questions? Chat</span></button>
    <div class="mmc-panel" role="dialog" aria-label="Mongia Media chat" hidden>
      <div class="mmc-head"><div class="mmc-who"><img src="/assets/apple-touch-icon.png" alt="" width="34" height="34"><div><b>Mongia Media</b><span><i></i>Online now</span></div></div>
        <button class="mmc-x" aria-label="Close chat">&times;</button></div>
      <div class="mmc-log" aria-live="polite"></div>
      <div class="mmc-chips"></div>
      <form class="mmc-form"><input type="text" placeholder="Message..." aria-label="Message" autocomplete="off"><button aria-label="Send">Send</button></form>
    </div>`;
  document.body.append(root);
  const fab = root.querySelector('.mmc-fab'), panel = root.querySelector('.mmc-panel'), log = root.querySelector('.mmc-log'),
        chips = root.querySelector('.mmc-chips'), form = root.querySelector('.mmc-form'), input = form.querySelector('input');
  const transcript = [];
  let started = false, mode = null, lead = {}, step = 0, answered = 0, offered = false, first = '', busy = Promise.resolve();

  const scroll = () => { log.scrollTop = log.scrollHeight; };
  const add = (html, who) => { const m = document.createElement('div'); m.className = 'mmc-msg ' + who; m.innerHTML = html; log.append(m);
    transcript.push((who === 'bot' ? 'Assistant: ' : 'Visitor: ') + m.textContent); scroll(); };
  const wait = ms => new Promise(r => setTimeout(r, ms));
  // Sends one or more short messages, each after a "typing..." pause that scales with its length.
  const bot = (...msgs) => (busy = busy.then(async () => {
    for (const html of msgs.flat().filter(Boolean)) {
      const len = html.replace(/<[^>]+>/g, '').length;
      const t = document.createElement('div'); t.className = 'mmc-msg bot typing'; t.innerHTML = '<i></i><i></i><i></i>';
      await wait(250 + Math.random() * 250); log.append(t); scroll();
      await wait(Math.min(2600, 450 + len * 16 + Math.random() * 400));
      t.remove(); add(html, 'bot');
    }
  }));
  const me = text => add(esc(text), 'me');
  const setChips = items => { chips.innerHTML = ''; items.forEach(([label, fn]) => { const b = document.createElement('button'); b.type = 'button'; b.textContent = label;
    b.onclick = () => { me(label); setChips([]); fn(); }; chips.append(b); }); };
  const chipsAfter = items => busy.then(() => setChips(items));
  const menu = () => chipsAfter([['Pricing', pricingMenu], ['Get a quote', startLead], ['What do you shoot?', () => answer('services')],
    ['Where do you work?', () => answer('areas')], ['Any deals?', () => answer('promos')]]);

  const open = () => { panel.hidden = false; fab.setAttribute('aria-expanded', 'true'); root.classList.add('on');
    if (!started) { started = true; track('chat_open', { page: location.pathname });
      const hr = new Date().getHours(), hi = hr >= 5 && hr < 12 ? 'Good morning!' : hr < 18 ? 'Good afternoon!' : 'Hey there!';
      bot(`${hi} Thanks for stopping by Mongia Media.`, `I'm the studio's assistant, so I can help with pricing, what's included and availability, or get Rick to send you a personal quote. What are you planning?`).then(menu); }
    setTimeout(() => input.focus(), 50); };
  const close = () => { panel.hidden = true; fab.setAttribute('aria-expanded', 'false'); root.classList.remove('on'); fab.focus(); };
  fab.onclick = () => panel.hidden ? open() : close();
  root.querySelector('.mmc-x').onclick = close;
  addEventListener('keydown', e => { if (e.key === 'Escape' && !panel.hidden) close(); });

  // ---------- knowledge ----------
  const cats = D.categories;
  const catWords = {
    events: ['event', 'party', 'birthday', 'gala', 'corporate', 'conference', 'diwali', 'festival', 'celebration', 'anniversary', 'sweet 16', 'launch', 'quinceanera', 'bar mitzvah', 'bat mitzvah', 'baby shower', 'holi', 'eid'],
    concerts: ['concert', 'show', 'music', 'band', 'artist', 'dj', 'tour', 'performer', 'singer', 'rapper', 'gig'],
    portraits: ['headshot', 'portrait', 'linkedin', 'profile pic', 'branding', 'team photo', 'actor', 'model'],
    graduation: ['grad', 'graduation', 'senior', 'cap and gown', 'rutgers', 'commencement'],
    'real-estate': ['real estate', 'listing', 'realtor', 'house', 'home', 'property', 'airbnb', 'zillow', 'mls', 'drone', 'aerial', 'luxury', 'sq ft', 'square feet'],
    social: ['social', 'content', 'instagram', 'tiktok', 'reel', 'reels', 'ugc', 'monthly', 'small business'],
    product: ['product', 'food', 'menu', 'restaurant', 'ecommerce', 'shopify', 'amazon', 'etsy', 'catalog'],
    weddings: ['wedding', 'engagement', 'engaged', 'proposal', 'elopement', 'courthouse', 'bride', 'groom', 'mehndi', 'sangeet', 'haldi', 'shaadi', 'reception'],
    family: ['family', 'maternity', 'newborn', 'kids', 'couple', 'pet', 'dog', 'holiday card'],
  };
  const openers = {
    events: ['Love it, events are a lot of fun to shoot.', 'Nice! Events are always a good time.'],
    concerts: ['Oh nice, live music is one of the best things to shoot.', 'Love that. Shows are always a vibe.'],
    portraits: ['Good call, a solid headshot goes a long way.', 'Nice, portraits are a great one.'],
    graduation: ['Congrats to the grad!', 'Congrats! Grad photos are such a good one to have.'],
    'real-estate': ['Got it, listing photos.', 'Nice, happy to help with the listing.'],
    social: ['Love that, consistent content makes a huge difference.', 'Nice, content for the business.'],
    product: ['Got it, product and food work.', 'Nice, good photos really help sell.'],
    weddings: ['Congrats!! Weddings are some of our favorite days to cover.', 'Oh congrats! That\'s exciting.'],
    family: ['Aw, love family sessions.', 'Family photos are always a good idea.'],
  };
  const findCat = t => { let best = null, n = 0; for (const [id, ws] of Object.entries(catWords)) { const k = ws.filter(w => t.includes(w)).length; if (k > n) { n = k; best = id; } } return best && cats.find(c => c.id === best); };
  const pkgLine = p => `the ${p.name} at ${money(salePrice(p.price))}${p.per ? ' ' + p.per : ''}, which gets you ${list(p.features.slice(0, 3).map(lc))}`;
  const catTalk = c => {
    const pk = c.packages, popular = pk.find(p => p.popular) || pk[1] || pk[0], others = pk.filter(p => p !== popular);
    const lower = others.filter(p => p.price < popular.price && !p.per), higher = others.filter(p => p.price > popular.price && !p.per);
    const msgs = [pick(openers[c.id] || ['Got it.'])];
    if (P) msgs.push(`Good timing too. Everything is ${P.percent}% off right now if you book by ${P.endsLabel}, and the shoot can be any date. These prices already include it.`);
    msgs.push(`Most people go with ${pkgLine(popular)}.`);
    const rest = [];
    if (lower.length) rest.push(`If you want something lighter, there's ${pkgLine(lower[0])}.`);
    if (higher.length) rest.push(`And if you want the full experience, there's ${pkgLine(higher[higher.length - 1])}.`);
    if (rest.length) msgs.push(rest.join(' '));
    const per = pk.find(p => p.per && p !== popular); if (per) msgs.push(`There's also ${pkgLine(per)}.`);
    if (c.note) msgs.push(c.note);
    msgs.push(`You can see everything, add-ons included, <a href="/pricing/#${c.id}">on the pricing page</a>.`);
    return msgs;
  };
  const showCat = async c => { answered++; track('chat_answer', { topic: c.id });
    await bot(catTalk(c), pick(['Want me to get you a quote for your date?', 'Should I have Rick put a quote together for you?', 'Want me to check availability for you?']));
    chipsAfter([['Yes, get me a quote', () => { lead.service = c.title; startLead(); }], ['Other services', pricingMenu], ['I have a question', ask]]); };
  const pricingMenu = () => { bot(pick(['Sure! What kind of shoot is it?', 'Happy to help. What are you looking to get shot?'])); chipsAfter(cats.map(c => [c.title, () => showCat(c)])); };
  const ask = () => { bot(pick(['Of course, ask away.', 'Sure, what\'s on your mind?', 'Go for it.'])).then(() => input.focus()); };

  const A = {
    services: () => [`We cover a little bit of everything: ${list(cats.map(c => c.title.toLowerCase()))}.`, 'Photo, video or both, all edited and delivered in a private online gallery. Anything specific you have in mind?'],
    experience: () => [D.experience, 'Want to see some of the work? The galleries are right on the home page.'],
    areas: () => [D.areas, 'Pricing is the same everywhere too. Where\'s your shoot?'],
    turnaround: () => ['Pretty quick! Real estate is next day, headshots take about 3 days, and most portraits, events and grads are about 5.', 'Most event packages also come with sneak peeks within 24 hours, and rush delivery is an option if you\'re on a deadline.'],
    booking: () => ['A 25% retainer locks in your date, and the rest is due the day of the shoot.', 'Usually the easiest first step is a free 30 minute planning call.'],
    book: () => [`For sure. You can grab a time for a free 30 minute call <a href="${esc(D.booking)}" target="_blank" rel="noopener">right here</a>.`, 'Or if it\'s easier, I can take your info and Rick will text or email you directly.'],
    promos: () => D.promotions.length ? ['Yes! A few things right now:', D.promotions.join(' '), 'Want me to see what works best for you?'] : ['Nothing special running right now, but the packages are already priced below most local studios.'],
    video: () => ['Yep, we do video too.', 'Highlight films, recap reels for Instagram and TikTok, listing walkthroughs and concert recaps. The Full Story event package covers photo and video together.'],
    contact: () => [`Sure! Rick's email is <a href="mailto:${esc(D.email)}">${esc(D.email)}</a>, or you can text or WhatsApp <a href="${esc(D.whatsappLink)}" target="_blank" rel="noopener">${esc(D.phone)}</a>.`, 'Or leave your info here and he\'ll reach out.'],
    rights: () => ['Personal packages come with personal-use rights, and business packages include use in your own marketing and ads.', 'Everything is delivered as high-res downloads.'],
    raw: () => ['Everything comes fully edited, so you get the finished shots.', 'If you need raw video footage, that\'s available as an add-on for event and content packages.'],
    gear: () => ['Rick shoots on a full-frame Canon mirrorless setup with prime and zoom lenses, off-camera flash and wireless mics for video.'],
    cancel: () => ['Things come up, totally get it. Just let Rick know as early as you can and he\'ll work with you to reschedule.'],
    price: () => P ? [`Depends on the shoot! And right now everything is ${P.percent}% off if you book by ${P.endsLabel}.`, `With that, headshots, family and grad minis start at ${money(salePrice(149))}, real estate at ${money(salePrice(165))}, concerts at ${money(salePrice(350))} and events at ${money(salePrice(375))}.`]
      : ['Depends on the shoot! Headshots, family and grad minis start at $149, real estate at $165, concerts at $350 and events at $375.'],
    hello: () => [pick(['Hey! How\'s it going?', 'Hi there!', 'Hey!']), 'What are you thinking of getting shot?'],
    thanks: () => [pick(['Of course!', 'Anytime!', 'You got it!']), 'Anything else I can help with?'],
    human: () => ['Totally, I\'ll get you connected with Rick.', 'Let me grab a couple details so he can reach out personally.'],
    who: () => ['I\'m the Mongia Media assistant. I handle the quick questions and pass everything to Rick, who does the shoots and will follow up with you personally.'],
  };
  const answer = async key => { answered++; track('chat_answer', { topic: key }); await bot(A[key]());
    if (key === 'price') return pricingMenu();
    if (answered >= 2 && !offered) { offered = true; await bot('By the way, want Rick to send you a personal quote? Only takes about 30 seconds.'); return chipsAfter([['Sure', startLead], ['Maybe later', menu]]); }
    return menu(); };
  const rules = [
    [/\b(are you (a )?(bot|real|human|ai|person)|who am i (talking|speaking)|is this (a )?(bot|real|rick))\b/, 'who'],
    [/\b(hi|hey|hello|yo|sup|hiya|good (morning|afternoon|evening))\b/, 'hello'],
    [/\b(thank|thanks|thx|ty|appreciate)/, 'thanks'],
    [/(human|real person|talk to (rick|someone)|speak to|call me|text me)/, 'human'],
    [/(deal|discount|promo|coupon|offer|special|sale|student|cheaper|holiday|black friday|christmas)/, 'promos'],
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
    if (c && (!key || ['price', 'video', 'hello', 'book', 'booking'].includes(key))) return showCat(c);
    if (key === 'human') { await bot(A.human()); return startLead(true); }
    if (key) return answer(key);
    track('chat_unanswered', { q: raw.slice(0, 100) });
    await bot(pick(['Hmm, good question.', 'Ooh, good one.', 'That\'s a good question.']), 'I don\'t want to give you the wrong answer, so let me have Rick get back to you on that personally.');
    lead.question = raw; return startLead(true);
  };

  // ---------- lead capture ----------
  const steps = [
    ['name', () => pick(['What\'s your name?', 'First off, what\'s your name?']), v => v.length > 1, 'text'],
    ['email', () => `Nice to meet you${first ? ', ' + esc(first) : ''}! What's the best email to reach you?`, v => /^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(v), 'email'],
    ['phone', () => 'And a phone number? Rick usually sends a quick text. (Or just say "skip".)', v => /^skip$/i.test(v) || v.replace(/\D/g, '').length >= 10, 'tel'],
    ['service', () => 'What kind of shoot is it?', v => v.length > 1, 'text'],
    ['date', () => pick(['When are you thinking? A date or even just a month is fine.', 'Do you have a date in mind? Rough timing works too.']), v => v.length > 1, 'text'],
    ['location', () => 'And where will it be? City or venue is perfect.', v => v.length > 1, 'text'],
    ['notes', () => 'Last one: anything else Rick should know? Guest count, budget, vibe, ideas. (Or "no" if that\'s it.)', v => v.length > 0, 'text'],
  ];
  const acks = { email: ['Perfect.', 'Got it, thanks.', 'Great.'], phone: ['Got it.', 'Awesome.', 'Thanks!'], service: ['Love it.', 'Nice.', 'Sounds good.'],
                 date: ['Okay, noted.', 'Got it.', 'Perfect.'], location: ['Nice spot.', 'Got it.', 'Sounds great.'] };
  const startLead = async (skipIntro) => {
    mode = 'lead'; step = 0; track('chat_lead_start', { page: location.pathname });
    if (skipIntro !== true) await bot(pick(['Awesome, let\'s do it.', 'Sounds good!', 'For sure.']), 'Just a few quick questions so Rick can get back to you with a quote.');
    nextStep();
  };
  const nextStep = async () => {
    while (step < steps.length && lead[steps[step][0]]) step++;
    if (step >= steps.length) return submitLead();
    const [key, q, , type] = steps[step];
    input.type = type; await bot(q());
    if (key === 'service') chipsAfter(cats.map(c => [c.title, () => { lead.service = c.title; step++; ackThen('service'); }]).concat([['Something else', () => { setChips([]); input.focus(); }]]));
    input.focus();
  };
  const ackThen = async key => { if (acks[key] && Math.random() < 0.7) await bot(pick(acks[key])); nextStep(); };
  const takeLead = async v => {
    const [key, , ok] = steps[step];
    if (!ok(v)) return bot(key === 'email' ? 'Hmm, that email doesn\'t look quite right. Mind double-checking it?' : key === 'phone' ? 'Can you send a 10 digit number? Or just "skip" works.' : 'Could you add a little more detail?');
    lead[key] = key === 'phone' && /^skip$/i.test(v) ? '' : v; step++;
    if (key === 'name') { first = v.split(' ')[0]; first = first.charAt(0).toUpperCase() + first.slice(1); return nextStep(); }
    ackThen(key);
  };
  const submitLead = async () => {
    mode = null; input.type = 'text'; setChips([]);
    const L = D.lead, ts = stamp(), payload = { name: lead.name, email: lead.email, phone: lead.phone || '', service: lead.service, date: lead.date, location: lead.location,
      notes: [lead.notes && !/^(no|nope|nah|that'?s it)\.?$/i.test(lead.notes) ? lead.notes : '', lead.question ? 'Question: ' + lead.question : ''].filter(Boolean).join(' | '),
      page: location.href, transcript: transcript.join('\n').slice(-3500), source: P ? `Chat (Holiday ${P.percent}% off)` : 'Chat', submittedLocal: ts.local, timezone: ts.timezone, submittedEastern: ts.eastern };
    let sent = false;
    if (L && L.action) {
      const fd = new FormData(); for (const [k, id] of Object.entries(L.fields)) if (id && payload[k] !== undefined) fd.append(id, payload[k]);
      try { await fetch(L.action, { method: 'POST', mode: 'no-cors', body: fd }); sent = true; } catch (e) {}
    }
    track('chat_lead', { service: payload.service, page: location.pathname });
    if (sent) {
      await bot(`Perfect, thanks ${esc(first || 'so much')}! I just sent everything over to Rick.`, 'He usually gets back within a few hours, by text or email.',
        `If you want to lock in a time to talk, you can also <a href="${esc(D.booking)}" target="_blank" rel="noopener">grab a free planning call here</a>.`);
    } else {
      const body = encodeURIComponent(Object.entries(payload).filter(([k]) => k !== 'transcript').map(([k, v]) => `${k}: ${v}`).join('\n'));
      await bot(`Almost done! <a href="mailto:${esc(D.email)}?subject=${encodeURIComponent('Quote request: ' + payload.service)}&body=${body}">Tap here to send your details to Rick</a>, or <a href="${esc(D.booking)}" target="_blank" rel="noopener">book a free call</a>.`);
    }
    lead = {}; chipsAfter([['Ask another question', ask], ['See pricing', pricingMenu]]);
  };

  form.addEventListener('submit', e => { e.preventDefault(); const v = input.value.trim(); if (!v) return; input.value = ''; me(v); setChips([]);
    if (mode === 'lead') takeLead(v); else route(v); });

  // gentle nudge on pricing and service pages after 25 seconds
  const seen = () => { try { return sessionStorage.getItem('mmc-nudge'); } catch (e) { return null; } };
  if (/\/(pricing|.*-photographer|real-estate-photography|events|portraits|graduation|concerts)\//.test(location.pathname) && !seen()) {
    setTimeout(() => { if (started || !panel.hidden) return; try { sessionStorage.setItem('mmc-nudge', '1'); } catch (e) {}
      const n = document.createElement('div'); n.className = 'mmc-nudge'; n.innerHTML = 'Hey! Any questions about pricing? Happy to help.<button aria-label="Dismiss">&times;</button>';
      n.onclick = e => { n.remove(); if (e.target.tagName !== 'BUTTON') open(); }; root.append(n); }, 25000);
  }
})();
