"""Build the Mongia Media site into _site/.

You never need to edit this file. It:
  - reads the text in site.json
  - finds every folder inside photos/ (each folder = one gallery, sorted by folder name)
  - makes web-sized copies of every photo (a large one for the viewer, a small one for grids)
  - writes a fully rendered HTML page for the home page and for every gallery,
    plus sitemap.xml, robots.txt, a 404 page and share images, so search engines can read everything

Run locally with:  python scripts/build.py
"""
import datetime, hashlib, html, json, os, re, shutil, sys
from PIL import Image, ImageFilter, ImageOps
try:  # lets you drop iPhone .HEIC photos straight in
    import pillow_heif
    pillow_heif.register_heif_opener()
except ImportError:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, sys.argv[1] if len(sys.argv) > 1 else '_site')
PHOTOS = os.path.join(ROOT, 'photos')
EXT = ('.jpg', '.jpeg', '.png', '.webp', '.heic')
FULL, MID, THUMB = 2400, 1400, 760
NEWTAB = ' target="_blank" rel="noopener"'
e = lambda s: html.escape(str(s), quote=True)


def slug(text):
    text = re.sub(r'^\d+[-_ ]*', '', text).strip().lower()
    return re.sub(r'[^a-z0-9]+', '-', text).strip('-')


def nice_title(folder):
    return re.sub(r'^\d+[-_ ]*', '', folder).replace('-', ' ').replace('_', ' ').strip().title()


def srcset(p):
    return e(f'/{p["thumb"]} {p["tw"]}w, /{p["mid"]} {p["mw"]}w, /{p["full"]} {p["w"]}w')


def resize(src, dst, edge, quality):
    """Write a resized JPEG; skip if it is already up to date."""
    if os.path.exists(dst) and os.path.getmtime(dst) >= os.path.getmtime(src):
        with Image.open(dst) as im:
            return im.size
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    with Image.open(src) as im:
        im = ImageOps.exif_transpose(im).convert('RGB')
        before = im.size
        im.thumbnail((edge, edge), Image.LANCZOS)
        if im.size != before:
            # light output sharpening for screen, like Lightroom's export setting
            im = im.filter(ImageFilter.UnsharpMask(radius=0.6, percent=70, threshold=2))
        # subsampling=0 keeps full color detail (reds and pinks go soft without it)
        im.save(dst, 'JPEG', quality=quality, optimize=True, progressive=True, subsampling=0)
        return im.size


def share_image(src, dst, pos='50% 50%'):
    """1200x630 crop used when the page is shared on iMessage, Instagram, LinkedIn, etc."""
    if os.path.exists(dst) and os.path.getmtime(dst) >= os.path.getmtime(src):
        return
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    try:
        y = float(pos.split()[1].rstrip('%')) / 100
    except Exception:
        y = .5
    with Image.open(src) as im:
        im = ImageOps.exif_transpose(im).convert('RGB')
        ImageOps.fit(im, (1200, 630), Image.LANCZOS, centering=(.5, y)).save(dst, 'JPEG', quality=84, optimize=True)


# ---------- shared page pieces ----------

ICONS = {
    'Instagram': '<rect x="3" y="3" width="18" height="18" rx="5"/><circle cx="12" cy="12" r="4"/><path d="M17.5 6.5h.01"/>',
    'WhatsApp': '<path d="M3.5 20.5l1.3-4.3A8.5 8.5 0 1 1 8 19.3z"/><path d="M9.2 8.6c-.3.9 0 2.3 1.4 3.9 1.5 1.6 3 2.2 4 1.9l.6-1.2-1.6-.9-.8.7c-.8-.3-1.6-1.1-2-2l.7-.8-.8-1.6z"/>',
    'LinkedIn': '<rect x="3" y="3" width="18" height="18" rx="3"/><path d="M8 10.5V16M8 7.6v.01M11.5 16v-5.5M11.5 13c0-1.6 1-2.6 2.3-2.6s2.2.9 2.2 2.5V16"/>',
    'Facebook': '<path d="M14.5 21v-7.5h2.6l.4-3h-3V8.6c0-.9.3-1.5 1.5-1.5h1.6V4.4c-.3 0-1.2-.1-2.3-.1-2.3 0-3.8 1.4-3.8 3.9v2.3H9v3h2.5V21"/>',
}


def social_links(c):
    return [('Instagram', 'https://www.instagram.com/' + c['instagram']), ('WhatsApp', c.get('whatsappLink')),
            ('LinkedIn', 'https://www.linkedin.com/in/' + c['linkedin']), ('Facebook', c.get('facebook'))]


def social_html(c):
    out = ''.join(f'<a href="{e(h)}" target="_blank" rel="noopener me" aria-label="Mongia Media on {n}" title="{n}">'
                  f'<svg viewBox="0 0 24 24" aria-hidden="true">{ICONS[n]}</svg></a>' for n, h in social_links(c) if h)
    return f'<span class="social">{out}</span>'


def tracking_head(site):
    """Analytics and verification tags. Each one only loads once its ID is filled in under "analytics" in site.json."""
    a = site.get('analytics', {})
    out = []
    if a.get('googleSiteVerification'):
        out.append(f'<meta name="google-site-verification" content="{e(a["googleSiteVerification"])}">')
    if a.get('bingSiteVerification'):
        out.append(f'<meta name="msvalidate.01" content="{e(a["bingSiteVerification"])}">')
    if a.get('googleTagManager'):
        out.append("<script>(function(w,d,s,l,i){w[l]=w[l]||[];w[l].push({'gtm.start':new Date().getTime(),event:'gtm.js'});"
                   "var f=d.getElementsByTagName(s)[0],j=d.createElement(s),dl=l!='dataLayer'?'&l='+l:'';j.async=true;"
                   "j.src='https://www.googletagmanager.com/gtm.js?id='+i+dl;f.parentNode.insertBefore(j,f);})"
                   f"(window,document,'script','dataLayer','{e(a['googleTagManager'])}');</script>")
    if a.get('googleAnalytics'):
        ga = e(a['googleAnalytics'])
        out.append(f'<script async src="https://www.googletagmanager.com/gtag/js?id={ga}"></script>'
                   f"<script>window.dataLayer=window.dataLayer||[];function gtag(){{dataLayer.push(arguments);}}gtag('js',new Date());gtag('config','{ga}');</script>")
    if a.get('clarity'):
        out.append('<script>(function(c,l,a,r,i,t,y){c[a]=c[a]||function(){(c[a].q=c[a].q||[]).push(arguments)};'
                   't=l.createElement(r);t.async=1;t.src="https://www.clarity.ms/tag/"+i;'
                   'y=l.getElementsByTagName(r)[0];y.parentNode.insertBefore(t,y);})'
                   f'(window,document,"clarity","script","{e(a["clarity"])}");</script>')
    if a.get('amplitude'):
        out.append(f'<script src="https://cdn.amplitude.com/script/{e(a["amplitude"])}.js"></script>'
                   "<script>window.amplitude&&window.amplitude.add(window.sessionReplay.plugin({sampleRate:1}));"
                   f"window.amplitude&&window.amplitude.init('{e(a['amplitude'])}',{{fetchRemoteConfig:true,autocapture:true}});</script>")
    if a.get('metaPixel'):
        mp = e(a['metaPixel'])
        out.append("<script>!function(f,b,e,v,n,t,s){if(f.fbq)return;n=f.fbq=function(){n.callMethod?n.callMethod.apply(n,arguments):n.queue.push(arguments)};"
                   "if(!f._fbq)f._fbq=n;n.push=n;n.loaded=!0;n.version='2.0';n.queue=[];t=b.createElement(e);t.async=!0;t.src=v;"
                   "s=b.getElementsByTagName(e)[0];s.parentNode.insertBefore(t,s)}(window,document,'script','https://connect.facebook.net/en_US/fbevents.js');"
                   f"fbq('init','{mp}');fbq('track','PageView');</script>")
    return '\n'.join(out)


def tracking_body(site):
    gtm = site.get('analytics', {}).get('googleTagManager')
    if not gtm:
        return ''
    return (f'<noscript><iframe src="https://www.googletagmanager.com/ns.html?id={e(gtm)}" height="0" width="0" '
            'style="display:none;visibility:hidden"></iframe></noscript>\n')


def head(site, title, desc, path, image, extra_ld):
    url = site['url'].rstrip('/') + path
    img = site['url'].rstrip('/') + '/' + image
    ld = ''.join(f'<script type="application/ld+json">{json.dumps(x, ensure_ascii=False)}</script>' for x in extra_ld)
    return f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
<link rel="canonical" href="{e(url)}">
<meta name="robots" content="index,follow,max-image-preview:large">
<meta name="author" content="Rick Mongia">
<meta name="theme-color" content="#000000">
<meta name="geo.region" content="US-NJ">
<meta name="geo.placename" content="New Brunswick">
<meta property="og:type" content="website">
<meta property="og:site_name" content="Mongia Media">
<meta property="og:title" content="{e(title)}">
<meta property="og:description" content="{e(desc)}">
<meta property="og:url" content="{e(url)}">
<meta property="og:image" content="{e(img)}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:locale" content="en_US">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{e(title)}">
<meta name="twitter:description" content="{e(desc)}">
<meta name="twitter:image" content="{e(img)}">
<link rel="icon" href="/assets/favicon.svg" type="image/svg+xml">
<link rel="icon" href="/assets/favicon-32.png" sizes="32x32" type="image/png">
<link rel="apple-touch-icon" href="/assets/apple-touch-icon.png">
<link rel="manifest" href="/site.webmanifest">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Geist:wght@400;500;600&display=swap">
<link rel="stylesheet" href="/assets/site.css?v={VERSION}">
{ld}
{promo_head(site)}
{tracking_head(site)}
</head>
<body>
{tracking_body(site)}'''


def topbar(site, home):
    p = '' if home else '/'
    return promo_bar(site) + f'''<header class="top"><div class="wrap">
  <a class="logo" href="/" aria-label="Mongia Media home"><img src="/assets/logo-white.svg" alt="Mongia Media" width="88" height="35"></a>
  <nav aria-label="Main">
    <a class="hide-sm" href="{p}#work">Work</a>
    <a class="hide-sm" href="{p}#services">Services</a>
    <a class="hide-sm" href="{p}#about">About</a>
    <a class="hide-sm" href="/blog/">Blog</a>
    <a href="/pricing/">Pricing</a>
    {social_html(site['contact'])}
    <a class="btn light" href="{p}#book">Book a call</a>
  </nav>
</div></header>
'''


def footer(site, home):
    p = '' if home else '/'
    return f'''<footer><div class="wrap">
  <img src="/assets/logo-white.svg" alt="Mongia Media" width="70" height="28" loading="lazy">
  <nav aria-label="Footer"><a href="{p}#work">Work</a><a href="/pricing/">Pricing</a><a href="{p}#about">About</a><a href="{p}#book">Book</a></nav>
  <nav aria-label="Areas"><a href="/new-jersey-photographer/">New Jersey</a><a href="/new-york-city-photographer/">New York City</a><a href="/seattle-photographer/">Seattle</a><a href="/areas/">All areas</a><a href="/real-estate-photography/">Real estate</a><a href="/blog/">Blog</a><a href="/contact/">Contact</a><a href="/privacy/">Privacy</a></nav>
  {social_html(site['contact'])}
  <span>{e(site['footer'])}</span>
</div></footer>
{promo_modal(site)}
<script src="/assets/site.js?v={VERSION}" defer></script>
{chat_tags(site)}
</body>
</html>
'''


def business_ld(site, galleries):
    c, url, seo = site['contact'], site['url'].rstrip('/'), site['seo']
    return {
        '@context': 'https://schema.org',
        '@type': ['LocalBusiness', 'ProfessionalService'],
        '@id': url + '/#business',
        'name': 'Mongia Media',
        'alternateName': 'Rixx Flixx',
        'description': seo['description'],
        'url': url + '/',
        'logo': url + '/assets/apple-touch-icon.png',
        'image': url + '/assets/og-home.jpg',
        'email': c['email'],
        'telephone': re.sub(r'[^\d+]', '', c['whatsapp']),
        'priceRange': '$149 - $2,950',
        'address': {'@type': 'PostalAddress', 'addressLocality': seo['city'], 'addressRegion': seo['region'], 'addressCountry': seo['country']},
        'areaServed': [{'@type': 'State', 'name': 'New Jersey'}, {'@type': 'City', 'name': 'New York City'},
                       {'@type': 'State', 'name': 'Washington'}]
                      + [{'@type': 'City', 'name': t} for t in AREA_CITIES],
        'founder': {'@type': 'Person', '@id': url + '/#rick', 'name': 'Rick Mongia', 'jobTitle': 'Photographer and Videographer',
                    'alumniOf': {'@type': 'CollegeOrUniversity', 'name': 'Rutgers University'},
                    'sameAs': ['https://www.linkedin.com/in/' + c['linkedin']]},
        'sameAs': [h for n, h in social_links(c) if h and n != 'WhatsApp'],
        'knowsAbout': ['Photography', 'Videography'] + [s['title'] for s in site['services']],
        'hasOfferCatalog': offer_catalog(site),
        'potentialAction': {'@type': 'ReserveAction', 'target': c['booking'], 'name': 'Book a free planning call'},
    }


# ---------- pages ----------

def cycle(g):
    """Photos a home-page tile fades through: the cover first, then the rest in gallery order."""
    mids = ['/' + p['mid'] for p in g['photos']]
    k = mids.index('/' + g['coverMid'])
    return mids[k:] + mids[:k]


def home_page(site, galleries, strip):
    s, c, seo = site, site['contact'], site['seo']
    url = s['url'].rstrip('/')
    total = sum(len(g['photos']) for g in galleries)
    cards = ''.join(f'<div class="card"><img src="/{e(p["thumb"])}" srcset="{srcset(p)}" sizes="(max-width: 700px) 100vw, 50vw" alt="{e(p["alt"])}" width="{p["tw"]}" height="{p["th"]}" loading="{"eager" if i < 6 else "lazy"}" decoding="async"></div>' for i, p in enumerate(strip))
    tiles = ''.join(
        f'<a class="tile" href="/{g["id"]}/" data-gallery="{g["id"]}" data-cycle="{e(json.dumps(cycle(g)))}" aria-label="{e(g["title"])}, {len(g["photos"])} photos">'
        f'<img src="/{e(g["coverMid"])}" alt="{e(g["coverAlt"])}" style="object-position:{e(g["coverPosition"])}" loading="{"eager" if i < 3 else "lazy"}" decoding="async">'
        f'<div class="lbl"><h3>{e(g["title"])}</h3><span class="count">{len(g["photos"])} photos</span></div></a>'
        for i, g in enumerate(galleries))
    cats = {c['id']: c for c in s.get('pricing', {}).get('categories', [])}
    svc = ''.join(f'<div class="sv"><h3>{e(v["title"])}</h3><div><p>{e(v["text"])}</p>'
                  + (f'<a class="from" href="/pricing/#{v["pricing"]}">{from_html(s, cats[v["pricing"]])}</a>' if v.get('pricing') in cats else '')
                  + '</div></div>' for v in s['services'])
    about = ''.join(f'<p>{e(p)}</p>' for p in s['about']['paragraphs'])
    rows = [('Email', c['email'], 'mailto:' + c['email'], c['email']), ('WhatsApp', c['whatsapp'], c['whatsappLink'], c['whatsapp']),
            ('Instagram', '@' + c['instagram'], 'https://www.instagram.com/' + c['instagram'], None),
            ('LinkedIn', 'in/' + c['linkedin'], 'https://www.linkedin.com/in/' + c['linkedin'], None), ('Facebook', 'Mongia Media', c['facebook'], None)]
    clist = ''.join(
        f'<div class="crow"><span class="k">{k}</span><span class="v"><a href="{e(h)}"{"" if h.startswith("mailto") else NEWTAB}>{e(v)}</a></span>'
        + (f'<button class="copy-btn" data-copy="{e(cp)}">Copy</button>' if cp else '<span></span>') + '</div>'
        for k, v, h, cp in rows)
    faq = s.get('faq', [])
    faq_html = ''.join(f'<details><summary>{e(f["q"])}</summary><p>{e(f["a"])}</p></details>' for f in faq)
    ld = [business_ld(s, galleries),
          {'@context': 'https://schema.org', '@type': 'WebSite', '@id': url + '/#website', 'url': url + '/', 'name': 'Mongia Media',
           'publisher': {'@id': url + '/#business'}}]
    if faq:
        ld.append({'@context': 'https://schema.org', '@type': 'FAQPage',
                   'mainEntity': [{'@type': 'Question', 'name': f['q'], 'acceptedAnswer': {'@type': 'Answer', 'text': f['a']}} for f in faq]})
    return head(s, seo['title'], seo['description'], '/', 'assets/og-home.jpg', ld) + topbar(s, True) + f'''
<main id="home">
  <section class="hero" id="top">
    <div class="wrap">
      <h1><span class="eyebrow">{e(seo['eyebrow'])}</span>{e(s['hero']['headline'])}</h1>
      <div class="row">
        <div><p class="intro">{e(s['hero']['intro'])}</p><p class="note">{e(s['hero']['note'])}</p></div>
        <div class="acts"><a class="btn light" href="#book">Book a free planning call</a><a class="btn line" href="#work">See the work</a></div>
      </div>
    </div>
    <div class="strip" id="strip" aria-label="Recent photos"><div class="track" id="track">{cards}</div></div>
  </section>

  <section class="block" id="work">
    <div class="wrap">
      <div class="sh"><h2>Work</h2></div>
      <div class="bento">{tiles}</div>
    </div>
  </section>

  <section class="block" id="services" style="padding-top:0">
    <div class="wrap">
      <div class="sh"><h2>Services</h2><p>Photo and video for people, events and businesses. Every project starts with a free 30-minute planning call.</p></div>
      <div class="sheet">{svc}</div>
      <p class="more"><a class="btn line" href="/pricing/">See all packages and pricing</a></p>
    </div>
  </section>

  <section class="block" id="about" style="padding-top:0">
    <div class="wrap about">
      <figure><img src="/assets/about.jpg" alt="Rick Mongia, photographer and videographer behind Mongia Media, in a black suit and tie" loading="lazy"></figure>
      <div><h2>{e(s['about']['heading'])}</h2><div class="copy">{about}</div><p class="areas">{e(s['about']['areas'])}</p></div>
    </div>
  </section>

  {f"""<section class="block" id="faq" style="padding-top:0">
    <div class="wrap">
      <div class="sh"><h2>Questions</h2><p>Quick answers before we talk.</p></div>
      <div class="faq">{faq_html}</div>
    </div>
  </section>""" if faq else ''}

  <section id="book">
    <div class="wrap book">
      <div>
        <h2>Let's plan your shoot.</h2>
        <p class="sub">Pick a time for a free 30-minute call. We'll go over the vision, locations and timing, and I'll send a quote after.</p>
        <div class="acts"><a class="btn light" href="{e(c['booking'])}" target="_blank" rel="noopener">Choose a time</a><a class="btn line" href="https://www.instagram.com/{e(c['instagram'])}" target="_blank" rel="noopener">Message on Instagram</a></div>
      </div>
      <div class="clist" aria-label="Contact details">{clist}</div>
    </div>
    <div class="wrap">{contact_form(s)}</div>
  </section>
</main>
''' + footer(s, True)


def gallery_page(site, galleries, k):
    s, g = site, galleries[k]
    url = s['url'].rstrip('/')
    n = len(galleries)
    prev, nxt = galleries[(k - 1) % n], galleries[(k + 1) % n]
    items = ''.join(
        f'<a href="/{e(p["full"])}" data-full="/{e(p["full"])}" aria-label="Open photo {i + 1} of {len(g["photos"])}">'
        f'<img src="/{e(p["thumb"])}" srcset="{srcset(p)}" sizes="(max-width: 700px) 100vw, 50vw" alt="{e(p["alt"])}" width="{p["tw"]}" height="{p["th"]}" loading="{"eager" if i < 6 else "lazy"}" decoding="async"></a>'
        for i, p in enumerate(g['photos']))
    title = f'{g["seoTitle"]} in NJ, NYC and Seattle | Mongia Media' if g['seoTitle'] not in ('More Work', 'Shot on iPhone') else f'{g["seoTitle"]} | Mongia Media'
    desc = g['intro'] or f'{g["title"]} by Mongia Media.'
    ld = [{'@context': 'https://schema.org', '@type': 'ImageGallery', 'name': f'{g["seoTitle"]} by Mongia Media', 'description': desc,
           'url': f'{url}/{g["id"]}/', 'author': {'@id': url + '/#business'},
           'image': [{'@type': 'ImageObject', 'contentUrl': f'{url}/{p["full"]}', 'thumbnailUrl': f'{url}/{p["thumb"]}', 'caption': p['alt'],
                      'width': p['w'], 'height': p['h'], 'creditText': 'Mongia Media', 'creator': {'@type': 'Person', 'name': 'Rick Mongia'},
                      'copyrightNotice': '© Mongia Media'} for p in g['photos']]},
          {'@context': 'https://schema.org', '@type': 'BreadcrumbList', 'itemListElement': [
              {'@type': 'ListItem', 'position': 1, 'name': 'Home', 'item': url + '/'},
              {'@type': 'ListItem', 'position': 2, 'name': 'Work', 'item': url + '/#work'},
              {'@type': 'ListItem', 'position': 3, 'name': g['title'], 'item': f'{url}/{g["id"]}/'}]}]
    return head(s, title, desc, f'/{g["id"]}/', f'assets/og/{g["id"]}.jpg', ld) + topbar(s, False) + f'''
<main id="gallery">
  <div class="wrap">
    <nav class="crumbs" aria-label="Breadcrumb"><a href="/">Home</a><span aria-hidden="true">/</span><a href="/#work">Work</a><span aria-hidden="true">/</span><span aria-current="page">{e(g['title'])}</span></nav>
    <div class="g-top"><h1>{e(g['seoTitle'])}</h1><span class="meta">{len(g['photos'])} photos</span></div>
    <p class="g-intro">{e(g['intro'])}</p>
    <div class="masonry" id="gGrid" data-title="{e(g['title'])}">{items}</div>
    {gallery_packages(s, g)}
    <div class="g-next"><a href="/{prev['id']}/"><span>Previous gallery</span><b>{e(prev['title'])}</b></a><a href="/{nxt['id']}/"><span>Next gallery</span><b>{e(nxt['title'])}</b></a></div>
  </div>
</main>

<div class="viewer" id="viewer" hidden role="dialog" aria-modal="true" aria-label="Photo viewer">
  <div class="bar"><span id="vCount"></span><button class="vbtn" id="vClose">Close</button></div>
  <div class="stage" id="vStage"><img id="vImg" alt=""></div>
  <button class="vbtn nv prev" id="vPrev" aria-label="Previous photo">&lsaquo;</button>
  <button class="vbtn nv next" id="vNext" aria-label="Next photo">&rsaquo;</button>
  <div class="foot">Swipe or use the arrow keys to move between photos. Press Esc to close.</div>
</div>
''' + footer(s, False)


def not_found(site):
    return head(site, 'Page not found | Mongia Media', 'This page does not exist. Head back to Mongia Media.', '/404.html', 'assets/og-home.jpg', []).replace(
        '<meta name="robots" content="index,follow,max-image-preview:large">', '<meta name="robots" content="noindex">') + topbar(site, False) + '''
<main><div class="wrap nf"><h1>Page not found.</h1><p style="color:var(--fg-2)">That page moved or never existed.</p><div><a class="btn light" href="/">Back to the home page</a></div></div></main>
''' + footer(site, False)


# ---------- pricing and area pages ----------

AREA_CITIES = ['New Brunswick', 'Edison', 'Piscataway', 'Princeton', 'Jersey City', 'Hoboken', 'Newark',
               'Mukilteo', 'Everett', 'Lynnwood', 'Bellevue', 'Seattle']


def money(n):
    return f'${n:,}'


def starting(cat):
    return min(k['price'] for k in cat['packages'] if not k.get('per'))


def offer_catalog(site):
    url = site['url'].rstrip('/')
    cats = site.get('pricing', {}).get('categories', [])
    return {'@type': 'OfferCatalog', 'name': 'Photography and videography packages', 'url': url + '/pricing/',
            'itemListElement': [
                {'@type': 'OfferCatalog', 'name': c['title'], 'itemListElement': [
                    {'@type': 'Offer', 'name': f'{c["title"]}: {k["name"]}', 'price': str(k['price']), 'priceCurrency': 'USD',
                     'url': f'{url}/pricing/#{c["id"]}', 'description': '; '.join(k['features']),
                     'itemOffered': {'@type': 'Service', 'name': c['service'], 'provider': {'@id': url + '/#business'}},
                     **({'priceSpecification': {'@type': 'UnitPriceSpecification', 'price': str(k['price']), 'priceCurrency': 'USD',
                                                'unitText': k['per']}} if k.get('per') else {})}
                    for k in c['packages']]}
                for c in cats]}


def pkg_cards(cat):
    out = ''
    for k in cat['packages']:
        feats = ''.join(f'<li>{e(f)}</li>' for f in k['features'])
        per = f'<span class="per">{e(k["per"])}</span>' if k.get('per') else ''
        tag = '<span class="tag">Recommended</span>' if k.get('popular') else ''
        out += (f'<div class="pkg{" pop" if k.get("popular") else ""}"><div class="ph"><h3>{e(k["name"])}</h3>{tag}</div>'
                f'<p class="pr">{price_html(SITE, k["price"])}{per}</p>{save_html(k)}<ul>{feats}</ul></div>')
    return f'<div class="pkgs">{out}</div>'


def save_html(k):
    p = promo(SITE)
    if not p:
        return ''
    return f'<p class="save">Holiday price. You save {money(k["price"] - sale(SITE, k["price"]))}{" " + e(k["per"]) if k.get("per") else ""}.</p>'


def addons_html(cat):
    rows = ''.join(f'<div class="ad"><span>{e(n)}</span><b>{e(v)}</b></div>' for n, v in cat['addons'])
    return f'<div class="adds"><h3>Add-ons</h3><div class="adg">{rows}</div></div>'


def gallery_packages(site, g):
    cats = {c['id']: c for c in site.get('pricing', {}).get('categories', [])}
    cat = cats.get(g.get('pricing'))
    if not cat:
        return ''
    return (f'<section class="gp" aria-labelledby="gp-h">'
            f'<div class="sh"><h2 id="gp-h">{e(cat["title"])} packages</h2><p>{e(cat["pitch"])}</p></div>{pkg_cards(cat)}'
            f'<div class="gp-acts"><a class="btn light" href="/#book">Book a free planning call</a>'
            f'<a class="btn line" href="/pricing/#{cat["id"]}">Add-ons and all pricing</a></div></section>')


def faq_block(faq, sub='Quick answers before we talk.'):
    if not faq:
        return ''
    items = ''.join(f'<details><summary>{e(f["q"])}</summary><p>{e(f["a"])}</p></details>' for f in faq)
    return (f'<section class="block" id="faq" style="padding-top:0"><div class="wrap">'
            f'<div class="sh"><h2>Questions</h2><p>{e(sub)}</p></div><div class="faq">{items}</div></div></section>')


def faq_ld(faq):
    return {'@context': 'https://schema.org', '@type': 'FAQPage',
            'mainEntity': [{'@type': 'Question', 'name': f['q'], 'acceptedAnswer': {'@type': 'Answer', 'text': f['a']}} for f in faq]}


def crumbs_ld(url, name, path):
    return {'@context': 'https://schema.org', '@type': 'BreadcrumbList', 'itemListElement': [
        {'@type': 'ListItem', 'position': 1, 'name': 'Home', 'item': url + '/'},
        {'@type': 'ListItem', 'position': 2, 'name': name, 'item': url + path}]}


def book_cta(site, heading="Let's plan your shoot."):
    c = site['contact']
    tel = re.sub(r'[^0-9+]', '', c['whatsapp'])
    return f'''<section id="book"><div class="wrap book">
      <div><h2>{e(heading)}</h2>
        <p class="sub">Pick a time for a free 30-minute call. We'll go over the vision, locations and timing, and you'll get a quote the same day.</p>
        <div class="acts"><a class="btn light" href="{e(c['booking'])}" target="_blank" rel="noopener">Choose a time</a><a class="btn line" href="{e(c['whatsappLink'])}" target="_blank" rel="noopener">Message on WhatsApp</a></div></div>
      <div class="clist" aria-label="Contact details">
        <div class="crow"><span class="k">Email</span><span class="v"><a href="mailto:{e(c['email'])}">{e(c['email'])}</a></span><span></span></div>
        <div class="crow"><span class="k">Phone</span><span class="v"><a href="tel:{e(tel)}">{e(c['whatsapp'])}</a></span><span></span></div>
        <div class="crow"><span class="k">Instagram</span><span class="v"><a href="https://www.instagram.com/{e(c['instagram'])}"{NEWTAB}>@{e(c['instagram'])}</a></span><span></span></div>
      </div></div>
      <div class="wrap">{contact_form(site)}</div></section>'''


def pricing_page(site):
    pr, url = site['pricing'], site['url'].rstrip('/')
    cats = pr['categories']
    chips = ''.join(f'<a href="#{c["id"]}">{e(c["title"])} <span>from {price_html(site, starting(c))}</span></a>' for c in cats)
    secs = ''
    for c in cats:
        link = c.get('link') or (f'/{c["gallery"]}/' if c.get('gallery') else '')
        see = f'<a class="see" href="{e(link)}">See the work</a>' if link else ''
        note = f'<p class="pnote">{e(c["note"])}</p>' if c.get('note') else ''
        secs += (f'<section class="pcat" id="{c["id"]}"><div class="sh"><div><h2>{e(c["title"])}</h2><p class="pitch">{e(c["pitch"])}</p></div>{see}</div>'
                 f'{pkg_cards(c)}{addons_html(c)}{note}</section>')
    notes = ''.join(f'<li>{e(n)}</li>' for n in pr['notes'])
    ld = [{'@context': 'https://schema.org', '@type': 'WebPage', '@id': url + '/pricing/#page', 'url': url + '/pricing/', 'name': pr['title'],
           'description': pr['description'], 'about': {'@id': url + '/#business'}, 'mainEntity': offer_catalog(site)},
          crumbs_ld(url, 'Pricing', '/pricing/'), faq_ld(pr['faq'])]
    return head(site, pr['title'], pr['description'], '/pricing/', 'assets/og-home.jpg', ld) + topbar(site, False) + f'''
<main id="pricing">
  <div class="wrap">
    <nav class="crumbs" aria-label="Breadcrumb"><a href="/">Home</a><span aria-hidden="true">/</span><span aria-current="page">Pricing</span></nav>
    <div class="p-top"><h1>Pricing and packages</h1><p class="g-intro">{e(pr['intro'])}</p></div>
    {promo_section(site)}
    <nav class="chips" aria-label="Jump to a service">{chips}</nav>
    {secs}
    <section class="pcat" id="good-to-know"><div class="sh"><h2>Good to know</h2></div><ul class="notes">{notes}</ul></section>
  </div>
  {faq_block(pr['faq'], 'About pricing and booking.')}
  {book_cta(site, 'Ready to book?')}
</main>
''' + footer(site, False)


def landing_page(site, pg, by_src):
    url = site['url'].rstrip('/')
    path = f'/{pg["slug"]}/'
    cats = {c['id']: c for c in site.get('pricing', {}).get('categories', [])}
    photos = [by_src[f] for f in pg.get('photos', []) if f in by_src]
    grid = ''
    if photos:
        grid = '<div class="lp-grid">' + ''.join(
            f'<img src="/{e(p["mid"])}" alt="{e(p["alt"])}" width="{p["mw"]}" height="{round(p["mw"] * p["th"] / p["tw"])}" loading="{"eager" if i < 3 else "lazy"}" decoding="async">'
            for i, p in enumerate(photos)) + '</div>'
    if pg.get('showPackages') in cats:
        c = cats[pg['showPackages']]
        note = f'<p class="pnote">{e(c["note"])}</p>' if c.get('note') else ''
        svc = f'<section class="lp-pk"><div class="sh"><h2>Packages</h2><p>Flat pricing by square footage.</p></div>{pkg_cards(c)}{addons_html(c)}{note}</section>'
    else:
        rows = ''.join(
            f'<a class="lp-svc" href="/pricing/#{c["id"]}"><h3>{e(c["title"])}</h3><p>{e(c["pitch"])}</p><span>{from_html(site, c)}</span></a>'
            for c in (cats[i] for i in pg.get('services', []) if i in cats))
        svc = (f'<section class="lp-pk"><div class="sh"><h2>What I shoot here</h2><p>Flat-rate packages, same pricing everywhere I work.</p></div>'
               f'<div class="lp-svcs">{rows}</div><p class="more"><a class="btn line" href="/pricing/">See every package and add-on</a></p></section>')
    secs = ''.join(f'<section class="lp-sec"><h2>{e(x["h"])}</h2>' + ''.join(f'<p>{e(t)}</p>' for t in x['p']) + '</section>' for x in pg.get('sections', []))
    towns = ''
    if pg.get('towns'):
        towns = '<section class="lp-sec"><h2>Areas covered</h2><ul class="towns">' + ''.join(f'<li>{e(t)}</li>' for t in pg['towns']) + '</ul></section>'
    svc_ids = [i for i in pg.get('services', []) if i in cats]
    service_ld = {'@context': 'https://schema.org', '@type': 'Service', 'name': pg['h1'], 'description': pg['description'], 'url': url + path,
                  'provider': {'@id': url + '/#business'}, 'serviceType': pg['h1'],
                  'areaServed': [{'@type': 'Place', 'name': t} for t in pg.get('towns', [])] or
                                [{'@type': 'State', 'name': 'New Jersey'}, {'@type': 'State', 'name': 'Washington'}],
                  'offers': {'@type': 'AggregateOffer', 'priceCurrency': 'USD',
                             'lowPrice': str(min(starting(cats[i]) for i in svc_ids)),
                             'highPrice': str(max(k['price'] for i in svc_ids for k in cats[i]['packages'])),
                             'url': url + '/pricing/'}}
    ld = [service_ld, crumbs_ld(url, pg['h1'], path)] + ([faq_ld(pg['faq'])] if pg.get('faq') else [])
    og = f'assets/og/{photos[0]["full"].split("/")[1]}.jpg' if photos else 'assets/og-home.jpg'
    return head(site, pg['title'], pg['description'], path, og, ld) + topbar(site, False) + f'''
<main id="landing">
  <div class="wrap">
    <nav class="crumbs" aria-label="Breadcrumb"><a href="/">Home</a><span aria-hidden="true">/</span><span aria-current="page">{e(pg['h1'])}</span></nav>
    <div class="p-top"><h1><span class="eyebrow">{e(pg['eyebrow'])}</span>{e(pg['h1'])}</h1><p class="g-intro">{e(pg['intro'])}</p>
      <div class="acts"><a class="btn light" href="#book">Book a free planning call</a><a class="btn line" href="/pricing/">See pricing</a></div></div>
    {grid}
    {svc}
    <div class="lp-body">{secs}{towns}</div>
  </div>
  {faq_block(pg.get('faq', []))}
  {book_cta(site)}
</main>
''' + footer(site, False)



def privacy_page(site):
    c = site['contact']
    body = [
        ('What this site collects', 'This site uses analytics tools to understand how visitors use it, such as which pages get viewed, how people scroll and click, which device and browser they use, and roughly where they are visiting from. Depending on what is turned on, these tools may include Google Analytics, Google Tag Manager, Microsoft Clarity, Amplitude and the Meta Pixel. They use cookies and similar technology.'),
        ('Session recordings', 'Microsoft Clarity and Amplitude may record anonymized sessions, meaning mouse movement, scrolling and clicks, to show how the site is used. Text you type into forms is masked.'),
        ('How the data is used', 'The data is used only to improve this website and the services it describes. It is not sold. Microsoft, Google, Amplitude and Meta process it under their own privacy policies.'),
        ('Your choices', 'You can block or delete cookies in your browser settings, use a content blocker, or opt out of Google Analytics with the Google Analytics Opt-out Browser Add-on.'),
        ('Contact', f'Questions about privacy can go to {c["email"]}.'),
    ]
    secs = ''.join(f'<section class="lp-sec"><h2>{e(h)}</h2><p>{e(p)}</p></section>' for h, p in body)
    return head(site, 'Privacy Policy | Mongia Media', 'How mongiamedia.com uses analytics and cookies.', '/privacy/', 'assets/og-home.jpg', []) + topbar(site, False) + f"""
<main id="landing"><div class="wrap">
  <nav class="crumbs" aria-label="Breadcrumb"><a href="/">Home</a><span aria-hidden="true">/</span><span aria-current="page">Privacy</span></nav>
  <div class="p-top"><h1>Privacy policy</h1><p class="g-intro">Last updated {datetime.date.today().strftime('%B %Y')}.</p></div>
  <div class="privacy">{secs}</div>
</div></main>
""" + footer(site, False)



def chat_tags(site):
    ch = site.get('chat')
    if not ch:
        return ''
    c, cats = site['contact'], site.get('pricing', {}).get('categories', [])
    p = promo(site)
    data = {'promo': {'id': p['id'], 'percent': p['percent'], 'ends': p['ends'], 'endsLabel': p['endsLabel']} if p else None,
            'experience': ch['experience'], 'areas': ch['areas'], 'promotions': ([f"Holiday sale: {p['percent']}% off every package when you book by {p['endsLabel']}. Your shoot can be any date, with a non-refundable 25% deposit."] if p else []) + ch.get('promotions', []), 'lead': ch.get('lead'),
            'booking': c['booking'], 'email': c['email'], 'phone': c['whatsapp'], 'whatsappLink': c['whatsappLink'],
            'categories': [{'id': k['id'], 'title': k['title'], 'from': starting(k), 'packages': k['packages'], 'addons': k['addons'], 'note': k.get('note', '')} for k in cats]}
    js = json.dumps(data, ensure_ascii=False).replace('</', '<\\/')
    return f'<script>window.MM_CHAT={js};</script>\n<script src="/assets/chat.js?v={VERSION}" defer></script>'

def contact_form(site):
    cf = site.get('contactForm')
    if not cf:
        return ''
    cats = [c['title'] for c in site.get('pricing', {}).get('categories', [])] + cf.get('extraServices', [])
    opt = lambda xs: ''.join(f'<option>{e(x)}</option>' for x in xs)
    f = cf['fields']
    return f'''<form class="cform" id="contact-form" action="{e(cf['action'])}" method="post" novalidate
      data-f='{e(json.dumps(f))}'>
      <div class="cf-head"><h3>{e(cf['heading'])}</h3><p>{e(cf['intro'])}</p></div>
      {cf_promo(site)}
      <div class="cf-grid">
        <label><span class="lb">Name <b>*</b></span><input name="name" type="text" autocomplete="name" required></label>
        <label><span class="lb">Email <b>*</b></span><input name="email" type="email" autocomplete="email" required></label>
        <label><span class="lb">Phone number <b>*</b></span><input name="phone" type="tel" autocomplete="tel" inputmode="tel" required></label>
        <label><span class="lb">Service <b>*</b></span><span class="sel"><select name="service" required><option value="" selected disabled>Choose a service</option>{opt(cats)}</select></span></label>
        <label><span class="lb">Budget <b>*</b></span><span class="sel"><select name="budget" required><option value="" selected disabled>Choose a range</option>{opt(cf['budgets'])}</select></span></label>
        <label><span class="lb">Location <b>*</b></span><input name="location" type="text" placeholder="City, town or venue" required></label>
        <label><span class="lb">Shoot date</span><input name="date" type="date"></label>
        <label><span class="lb">Best way to reach you</span><span class="sel"><select name="contactMethod">{opt(cf['contactMethods'])}</select></span></label>
        <label class="full"><span class="lb">How did you hear about Mongia Media?</span><span class="sel"><select name="heardFrom"><option value="" selected>Choose one</option>{opt(cf['sources'])}</select></span></label>
        <label class="full"><span class="lb">Message <b>*</b></span><textarea name="message" rows="5" placeholder="Tell me about the shoot: occasion, number of people, ideas, anything that helps." required></textarea></label>
        <label class="hp" aria-hidden="true">Leave this empty<input name="website" type="text" tabindex="-1" autocomplete="off"></label>
      </div>
      <div class="cf-foot"><button class="btn light" type="submit">Send inquiry</button><p class="cf-note">I reply within a few hours. Your info is only used to get back to you.</p></div>
      <p class="cf-status" role="status" aria-live="polite"></p>
    </form>'''


def cf_promo(site):
    p = promo(site)
    if not p:
        return ''
    return (f'<p class="cf-promo" data-promo="{e(p["id"])}"><b>{e(p["name"])}:</b> {p["percent"]}% off is applied automatically to inquiries sent by {e(p["endsLabel"])}. '
            f'Lock it in with a non-refundable 25% deposit, then shoot on any date.</p>')


def contact_page(site):
    url = site['url'].rstrip('/')
    ld = [crumbs_ld(url, 'Contact', '/contact/'), {'@context': 'https://schema.org', '@type': 'ContactPage', 'url': url + '/contact/', 'about': {'@id': url + '/#business'}}]
    return head(site, 'Contact Mongia Media | Book a Photographer in NJ, NYC and Seattle', 'Send an inquiry for event, headshot, graduation, real estate, wedding or concert photography. Replies within a few hours.', '/contact/', 'assets/og-home.jpg', ld) + topbar(site, False) + f"""
<main id="landing"><div class="wrap">
  <nav class="crumbs" aria-label="Breadcrumb"><a href="/">Home</a><span aria-hidden="true">/</span><span aria-current="page">Contact</span></nav>
  <div class="p-top"><h1>Contact</h1><p class="g-intro">Questions, quotes or bookings. Fill out the form and you'll hear back within a few hours, or call or text {e(site['contact']['whatsapp'])}.</p></div>
  {contact_form(site)}
</div></main>
""" + footer(site, False)

# ---------- holiday promo ----------

def promo(site):
    """The active promotion from site.json, or None once its end time has passed."""
    p = site.get('promo')
    if not p or not p.get('active'):
        return None
    ends = datetime.datetime.fromisoformat(p['ends'])
    return p if datetime.datetime.now(datetime.timezone.utc) < ends else None


def sale(site, n):
    p = promo(site)
    return round(n * (100 - p['percent']) / 100) if p else n


def price_html(site, n):
    """Regular price, or the struck-out price plus the sale price while a promo runs.
    If the promo ends before the next rebuild, a class on <html> hides the sale price again."""
    if not promo(site):
        return money(n)
    return f'<s class="was">{money(n)}</s><span class="now">{money(sale(site, n))}</span>'


def from_html(site, c):
    return 'From ' + price_html(site, starting(c))


def promo_head(site):
    p = promo(site)
    if not p:
        return ''
    ends = int(datetime.datetime.fromisoformat(p['ends']).timestamp() * 1000)
    return f'<script>if(Date.now()>{ends})document.documentElement.classList.add("promo-over")</script>'


def promo_bar(site):
    p = promo(site)
    if not p:
        return ''
    return (f'<div class="promo-bar" role="region" aria-label="{e(p["name"])}"><div class="wrap">'
            f'<span class="pb-tag">{e(p["name"])}</span><span class="pb-txt"><b>{p["percent"]}% off every shoot</b> when you book by {e(p["endsLabel"])}.'
            f' <span class="hide-xs">Shoot any date you want.</span></span>'
            f'<span class="pb-cd" data-ends="{e(p["ends"])}"></span><a class="pb-go" href="/pricing/#holiday">See sale prices</a></div></div>')


def promo_terms(p):
    return ''.join(f'<li>{e(t)}</li>' for t in p['terms'])


def promo_modal(site):
    p = promo(site)
    if not p:
        return ''
    return f'''<div class="promo-modal" id="promo-modal" hidden data-id="{e(p['id'])}" data-ends="{e(p['ends'])}">
  <div class="pm-card" tabindex="-1" role="dialog" aria-modal="true" aria-labelledby="pm-h">
    <button class="pm-x" type="button" aria-label="Close">&times;</button>
    <p class="pm-kicker">{e(p['name'])}</p>
    <h2 id="pm-h"><span class="pm-big">{p['percent']}% off</span> every shoot</h2>
    <p class="pm-sub">{e(p['sub'])}</p>
    <ul class="pm-steps">
      <li><b>1</b><span>Pick any package, any shoot type</span></li>
      <li><b>2</b><span>Book by {e(p['endsLabel'])} with a 25% deposit</span></li>
      <li><b>3</b><span>Shoot on any date you want</span></li>
    </ul>
    <p class="pm-cd" data-ends="{e(p['ends'])}"></p>
    <div class="pm-acts"><a class="btn light pm-claim" href="/contact/?promo={e(p['id'])}#contact-form">Claim {p['percent']}% off</a><a class="btn line" href="/pricing/#holiday">See sale prices</a></div>
    <p class="pm-fine">The 25% deposit is non-refundable. <a href="/pricing/#holiday">Full details</a></p>
  </div>
</div>'''


def promo_section(site):
    p = promo(site)
    if not p:
        return ''
    return f'''<section class="promo-sec" id="holiday" aria-labelledby="ph-h">
  <div class="ps-main"><p class="pm-kicker">{e(p['name'])}</p>
    <h2 id="ph-h"><span class="pm-big">{p['percent']}% off</span> every package</h2>
    <p class="pm-sub">{e(p['sub'])} Sale prices are already shown below.</p>
    <p class="pm-cd" data-ends="{e(p['ends'])}"></p>
    <div class="pm-acts"><a class="btn light" href="/contact/?promo={e(p['id'])}#contact-form">Claim {p['percent']}% off</a><a class="btn line" href="{e(site['contact']['booking'])}" target="_blank" rel="noopener">Book a free call</a></div></div>
  <div class="ps-terms"><h3>How it works</h3><ul>{promo_terms(p)}</ul></div>
</section>'''


# ---------- blog ----------

def md_inline(t):
    t = e(t)
    t = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', t)
    return re.sub(r'\[([^\]]+)\]\(([^)\s]+)\)', lambda m: f'<a href="{m.group(2)}"{NEWTAB if m.group(2).startswith("http") else ""}>{m.group(1)}</a>', t)


def md(text):
    out, para, items = [], [], []
    def flush():
        if para:
            out.append(f'<p>{md_inline(" ".join(para))}</p>'); para.clear()
        if items:
            out.append('<ul>' + ''.join(f'<li>{md_inline(i)}</li>' for i in items) + '</ul>'); items.clear()
    for line in text.splitlines():
        s = line.strip()
        if not s:
            flush()
        elif s.startswith('## '):
            flush(); out.append(f'<h2>{md_inline(s[3:])}</h2>')
        elif s.startswith('- '):
            if para:
                flush()
            items.append(s[2:])
        else:
            para.append(s)
    flush()
    return '\n'.join(out)


def load_posts():
    posts = []
    folder = os.path.join(ROOT, 'blog')
    for f in sorted(os.listdir(folder)) if os.path.isdir(folder) else []:
        if not f.endswith('.md'):
            continue
        raw = open(os.path.join(folder, f), encoding='utf-8').read()
        meta_txt, body = raw.split('\n---\n', 1)
        meta = dict(l.split(': ', 1) for l in meta_txt.strip().splitlines())
        meta['slug'] = f[:-3]
        meta['tags'] = [t.strip() for t in meta.get('tags', '').split(',') if t.strip()]
        meta['html'] = md(body)
        meta['words'] = len(re.findall(r'\w+', body))
        posts.append(meta)
    return sorted(posts, key=lambda p: (p['date'], p['title']), reverse=True)


def nice_date(d):
    return datetime.date.fromisoformat(d).strftime('%B %-d, %Y')


def post_card(p, by_src):
    img = by_src.get(p.get('cover', ''))
    pic = (f'<img src="/{e(img["mid"])}" alt="" width="{img["mw"]}" height="{round(img["mw"] * img["th"] / img["tw"])}" loading="lazy" decoding="async">' if img else '')
    return (f'<a class="post-card" href="/blog/{p["slug"]}/"><div class="pc-img">{pic}</div><div class="pc-body">'
            f'<span class="pc-meta">{e(" · ".join(p["tags"][:2]))}</span><h3>{e(p["title"])}</h3><p>{e(p["description"])}</p>'
            f'<span class="pc-more">Read the post</span></div></a>')


def blog_index(site, posts, by_src):
    url = site['url'].rstrip('/')
    ld = [crumbs_ld(url, 'Blog', '/blog/'),
          {'@context': 'https://schema.org', '@type': 'Blog', 'name': 'The Mongia Media Blog', 'url': url + '/blog/', 'publisher': {'@id': url + '/#business'},
           'blogPost': [{'@type': 'BlogPosting', 'headline': p['title'], 'url': f'{url}/blog/{p["slug"]}/', 'datePublished': p['date']} for p in posts]}]
    cards = ''.join(post_card(p, by_src) for p in posts)
    return head(site, 'Blog | Photography, Video and Content Tips | Mongia Media',
                'Stories and tips from photographer Rick Mongia on concerts, events, graduation photos, social media content and shooting on your phone.',
                '/blog/', 'assets/og-home.jpg', ld) + topbar(site, False) + f'''
<main id="landing"><div class="wrap">
  <nav class="crumbs" aria-label="Breadcrumb"><a href="/">Home</a><span aria-hidden="true">/</span><span aria-current="page">Blog</span></nav>
  <div class="p-top"><h1><span class="eyebrow">The Mongia Media blog</span>Stories, tips and behind the scenes</h1>
    <p class="g-intro">What I've learned shooting concerts, events, graduations and content for brands, plus practical tips you can use whether you hire me or not.</p></div>
  <div class="posts">{cards}</div>
</div>
{book_cta(site, 'Have a shoot in mind?')}
</main>
''' + footer(site, False)


def blog_post(site, p, posts, by_src):
    url = site['url'].rstrip('/')
    path = f'/blog/{p["slug"]}/'
    img = by_src.get(p.get('cover', ''))
    og = f'assets/og/blog-{p["slug"]}.jpg' if img else 'assets/og-home.jpg'
    if img:
        share_image(img['src'], os.path.join(OUT, og), '50% 40%')
    cover = (f'<figure class="post-cover"><img src="/{e(img["full"])}" alt="{e(img["alt"])}" width="{img["w"]}" height="{img["h"]}" decoding="async"></figure>' if img else '')
    more = [x for x in posts if x is not p][:3]
    ld = [{'@context': 'https://schema.org', '@type': 'BlogPosting', 'headline': p['title'], 'description': p['description'],
           'datePublished': p['date'], 'dateModified': p['date'], 'url': url + path, 'mainEntityOfPage': url + path,
           'image': url + '/' + og, 'wordCount': p['words'], 'keywords': ', '.join(p['tags']),
           'author': {'@type': 'Person', '@id': url + '/#rick', 'name': 'Rick Mongia', 'url': url + '/#about'},
           'publisher': {'@id': url + '/#business'}},
          {'@context': 'https://schema.org', '@type': 'BreadcrumbList', 'itemListElement': [
              {'@type': 'ListItem', 'position': 1, 'name': 'Home', 'item': url + '/'},
              {'@type': 'ListItem', 'position': 2, 'name': 'Blog', 'item': url + '/blog/'},
              {'@type': 'ListItem', 'position': 3, 'name': p['title'], 'item': url + path}]}]
    mins = max(2, round(p['words'] / 230))
    return head(site, f'{p["title"]} | Mongia Media', p['description'], path, og, ld).replace(
        '<meta property="og:type" content="website">', '<meta property="og:type" content="article">') + topbar(site, False) + f'''
<main id="landing"><div class="wrap">
  <nav class="crumbs" aria-label="Breadcrumb"><a href="/">Home</a><span aria-hidden="true">/</span><a href="/blog/">Blog</a><span aria-hidden="true">/</span><span aria-current="page">{e(p['title'])}</span></nav>
  <article class="post">
    <header class="post-head"><p class="post-meta">{e(" · ".join(p["tags"]))}</p><h1>{e(p['title'])}</h1>
      <p class="post-by">By Rick Mongia · <time datetime="{e(p['date'])}">{nice_date(p['date'])}</time> · {mins} min read</p></header>
    {cover}
    <div class="post-body">{p['html']}</div>
    <aside class="post-author"><img src="/assets/apple-touch-icon.png" alt="" width="56" height="56" loading="lazy"><div><b>Rick Mongia</b>
      <p>Photographer and videographer behind Mongia Media, shooting events, concerts, portraits, graduations and real estate across New Jersey, New York City and the Seattle area.</p></div></aside>
  </article>
  <section class="post-more"><div class="sh"><h2>Keep reading</h2><a class="see" href="/blog/">All posts</a></div><div class="posts">{''.join(post_card(x, by_src) for x in more)}</div></section>
</div>
{book_cta(site)}
</main>
''' + footer(site, False)


# ---------- city pages ----------

STATE_NAMES = {'NJ': 'New Jersey', 'NY': 'New York', 'WA': 'Washington', 'CT': 'Connecticut', 'PA': 'Pennsylvania'}
CAT_GALLERY = {'events': ['events', 'mukilteo-diwali'], 'concerts': ['concerts'], 'portraits': ['portraits'], 'graduation': ['graduation'],
               'social': ['street', 'shot-on-iphone'], 'family': ['portraits', 'more-work'], 'weddings': ['portraits', 'events'],
               'real-estate': ['more-work', 'street'], 'product': ['more-work', 'street']}


def city_url(c):
    return c.get('existing') or f'/photographer/{c["slug"]}/'


def hpick(seed, items, k):
    """Deterministic pick that differs from page to page, so neighbouring towns don't read the same."""
    h = int(hashlib.md5(seed.encode()).hexdigest(), 16)
    items = list(items)
    out = []
    while items and len(out) < k:
        out.append(items.pop(h % len(items)))
        h //= 7
    return out


def city_page(site, c, reg, near, cats, galleries_by_id, by_src):
    url = site['url'].rstrip('/')
    path = city_url(c)
    name, st = c['name'], c['st']
    place = f'{name}, {st}'
    seed = c['slug']
    focus = [cats[i] for i in reg['focus'] if i in cats]
    others = [k for k in cats.values() if k not in focus and k['id'] != 'product']
    shown = focus + others[:2]
    lows = ', '.join(f'{k["title"].lower()} from {money(sale(site, starting(k)))}' for k in focus[:3])
    home = c['base'] in ('New Brunswick', 'Mukilteo')
    if c['miles'] <= 3:
        how_far = 'right in my backyard' if home else f'just {max(1, c["miles"])} miles from {c["base"]}'
    else:
        how_far = f'about {c["miles"]} miles {c["dir"]} of {"my home base in " if home else ""}{c["base"]}'
    svc_words = {'events': 'events', 'concerts': 'concerts', 'portraits': 'headshots', 'graduation': 'graduation photos', 'real-estate': 'real estate listings',
                 'social': 'social media content', 'family': 'family sessions', 'weddings': 'weddings and engagements'}
    fw = [svc_words[k['id']] for k in focus if k['id'] in svc_words]
    intros = [
        f"Looking for a photographer in {name}? I'm Rick, and I shoot {fw[0]}, {fw[1]}, {fw[2]} and more around {reg['name']}. {name} is {how_far}, so getting to you is easy.",
        f"I'm Rick, the photographer and videographer behind Mongia Media. I cover {name} and the rest of {reg['name']} for {fw[0]}, {fw[1]} and {fw[2]}, with flat pricing and fast turnaround.",
        f"Mongia Media photographs {fw[0]}, {fw[1]} and {fw[2]} in {name}, {STATE_NAMES[st]}. {name} is {how_far}, and booking starts with a free planning call.",
    ]
    intro = hpick(seed + 'i', intros, 1)[0]
    pool = [p for gid in sum((CAT_GALLERY.get(k['id'], []) for k in focus), []) for p in galleries_by_id.get(gid, {}).get('photos', [])]
    seen, photos = set(), []
    for p in hpick(seed + 'p', pool, 8):
        if p['full'] not in seen:
            seen.add(p['full']); photos.append(p)
    photos = photos[:3]
    grid = '<div class="lp-grid">' + ''.join(
        f'<img src="/{e(p["mid"])}" alt="{e(p["alt"])}" width="{p["mw"]}" height="{round(p["mw"] * p["th"] / p["tw"])}" loading="{"eager" if i < 2 else "lazy"}" decoding="async">'
        for i, p in enumerate(photos)) + '</div>'
    rows = ''.join(f'<a class="lp-svc" href="/pricing/#{k["id"]}"><h3>{e(k["title"])} in {e(name)}</h3><p>{e(k["pitch"])}</p><span>{from_html(site, k)}</span></a>' for k in shown)
    svc = (f'<section class="lp-pk"><div class="sh"><h2>What I shoot in {e(name)}</h2><p>Same flat-rate packages everywhere I work. No surprise fees.</p></div>'
           f'<div class="lp-svcs">{rows}</div><p class="more"><a class="btn line" href="/pricing/">See every package and add-on</a></p></section>')
    spots = hpick(seed + 's', reg['spots'], min(4, len(reg['spots'])))
    sec_area = (f'<section class="lp-sec"><h2>Shooting around {e(reg["name"])}</h2><p>{e(reg["blurb"])}</p>'
                f'<p>A few spots I love for sessions near {e(name)}:</p><ul class="spots">' + ''.join(f'<li>{e(s)}</li>' for s in spots) + '</ul>'
                f'<p>Prefer your home, office, venue or a place that means something to you? That works too.</p></section>')
    if c.get('hoods'):
        sec_near = (f'<section class="lp-sec"><h2>{e(name)} neighborhoods</h2><p>I shoot all over {e(name)}, including:</p><ul class="towns">'
                    + ''.join(f'<li>{e(h)}</li>' for h in c['hoods']) + '</ul></section>')
    else:
        sec_near = (f'<section class="lp-sec"><h2>Nearby areas I cover</h2><p>Also booking shoots near {e(name)} in:</p><ul class="towns links">'
                    + ''.join(f'<li><a href="{city_url(n)}">{e(n["name"])}, {n["st"]}</a></li>' for n in near) + '</ul>'
                    f'<p><a href="/areas/">See every area I serve</a></p></section>')
    p = promo(site)
    faq = [
        {'q': f'Do you photograph events and portraits in {place}?',
         'a': f'Yes. {name} is part of my regular service area in {reg["name"]}. I shoot {", ".join(fw[:3])} and more here, on location at your home, office, venue or a favorite spot.'},
        {'q': f'How much does a photographer cost in {name}?',
         'a': f'My packages are flat-rate and the same everywhere I work: {lows}{" with the current holiday discount" if p else ""}. Every package is listed on the pricing page.'},
        {'q': 'How fast will I get my photos?',
         'a': 'Real estate photos are delivered the next day, headshots in about 3 days, and most portrait, event and graduation galleries in about 5 days. Event packages include sneak peeks within 24 hours.'},
        {'q': f'How do I book a shoot in {name}?',
         'a': 'Send an inquiry through the contact form or book a free 30-minute planning call. A 25% deposit holds your date and the balance is due on the day of the shoot.'},
    ]
    if p:
        faq.insert(2, {'q': 'Is there a holiday discount right now?',
                       'a': f'Yes. Every package is {p["percent"]}% off when you book by {p["endsLabel"]}. Your shoot can be on any date, and the 25% deposit for this offer is non-refundable.'})
    title = f'Photographer in {place} | Mongia Media'
    desc = f'Photographer and videographer serving {place}: {", ".join(fw[:3])} and more. Flat pricing, fast turnaround and a free planning call.'
    region_name = reg['name'][0].upper() + reg['name'][1:]
    ld = [{'@context': 'https://schema.org', '@type': 'Service', 'name': f'Photography and videography in {place}', 'serviceType': 'Photography',
           'url': url + path, 'description': desc, 'provider': {'@id': url + '/#business'},
           'areaServed': {'@type': 'City', 'name': name, 'containedInPlace': {'@type': 'State', 'name': STATE_NAMES[st]},
                          'geo': {'@type': 'GeoCoordinates', 'latitude': c['lat'], 'longitude': c['lon']}},
           'offers': {'@type': 'AggregateOffer', 'priceCurrency': 'USD', 'lowPrice': str(min(starting(k) for k in shown)),
                      'highPrice': str(max(x['price'] for k in shown for x in k['packages'])), 'url': url + '/pricing/'}},
          {'@context': 'https://schema.org', '@type': 'BreadcrumbList', 'itemListElement': [
              {'@type': 'ListItem', 'position': 1, 'name': 'Home', 'item': url + '/'},
              {'@type': 'ListItem', 'position': 2, 'name': 'Areas', 'item': url + '/areas/'},
              {'@type': 'ListItem', 'position': 3, 'name': place, 'item': url + path}]},
          faq_ld(faq)]
    og = f'assets/og/{photos[0]["full"].split("/")[1]}.jpg' if photos else 'assets/og-home.jpg'
    return head(site, title, desc, path, og, ld) + topbar(site, False) + f'''
<main id="landing">
  <div class="wrap">
    <nav class="crumbs" aria-label="Breadcrumb"><a href="/">Home</a><span aria-hidden="true">/</span><a href="/areas/">Areas</a><span aria-hidden="true">/</span><span aria-current="page">{e(place)}</span></nav>
    <div class="p-top"><h1><span class="eyebrow">{e(region_name)} photographer and videographer</span>Photographer in {e(place)}</h1><p class="g-intro">{e(intro)}</p>
      <div class="acts"><a class="btn light" href="#book">Book a free planning call</a><a class="btn line" href="/pricing/">See pricing</a></div></div>
    {grid}
    {svc}
    <div class="lp-body">{sec_area}{sec_near}</div>
  </div>
  {faq_block(faq)}
  {book_cta(site, f"Let's plan your {name} shoot.")}
</main>
''' + footer(site, False)


def areas_page(site, cities, regions):
    url = site['url'].rstrip('/')
    by_reg = {}
    for c in cities:
        by_reg.setdefault(c['region'], []).append(c)
    blocks = ''
    for st in ['NJ', 'NY', 'CT', 'PA', 'WA']:
        regs = [r for r in regions if r['state'] == st and by_reg.get(r['id'])]
        if not regs:
            continue
        blocks += f'<h2 class="ar-state">{STATE_NAMES[st]}</h2>'
        for r in regs:
            links = ''.join(f'<li><a href="{city_url(c)}">{e(c["name"])}</a></li>' for c in sorted(by_reg[r['id']], key=lambda c: c['name']))
            rn = r['name'][0].upper() + r['name'][1:]
            blocks += f'<section class="ar-reg" id="{r["id"]}"><h3>{e(rn)}</h3><ul class="towns links">{links}</ul></section>'
    ld = [crumbs_ld(url, 'Areas', '/areas/'),
          {'@context': 'https://schema.org', '@type': 'CollectionPage', 'name': 'Areas served by Mongia Media', 'url': url + '/areas/',
           'about': {'@id': url + '/#business'}}]
    return head(site, 'Areas Served | Photographer in NJ, NYC, Long Island and Seattle | Mongia Media',
                f'Mongia Media photographs events, headshots, graduations, real estate and more in {len(cities)} cities and towns across New Jersey, New York, Connecticut, Pennsylvania and Washington.',
                '/areas/', 'assets/og-home.jpg', ld) + topbar(site, False) + f'''
<main id="landing"><div class="wrap">
  <nav class="crumbs" aria-label="Breadcrumb"><a href="/">Home</a><span aria-hidden="true">/</span><span aria-current="page">Areas</span></nav>
  <div class="p-top"><h1><span class="eyebrow">{len(cities)} cities and towns on two coasts</span>Areas I serve</h1>
    <p class="g-intro">I'm based in New Brunswick, New Jersey and Mukilteo, Washington, and I shoot everywhere within about 40 miles of New Brunswick, Lower Manhattan, Mukilteo and Kirkland. Find your town below, or see the <a href="/new-jersey-photographer/">New Jersey</a>, <a href="/new-york-city-photographer/">New York City</a> and <a href="/seattle-photographer/">Seattle</a> pages.</p></div>
  <div class="areas">{blocks}</div>
</div>
{book_cta(site)}
</main>
''' + footer(site, False)


# ---------- build ----------

def main():
    global VERSION, SITE
    site = json.load(open(os.path.join(ROOT, 'site.json'), encoding='utf-8'))
    SITE = site
    url = site['url'].rstrip('/')
    VERSION = datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%d%H%M')
    os.makedirs(OUT, exist_ok=True)
    if os.path.exists(os.path.join(ROOT, 'CNAME')):
        shutil.copy(os.path.join(ROOT, 'CNAME'), os.path.join(OUT, 'CNAME'))
    shutil.copytree(os.path.join(ROOT, 'assets'), os.path.join(OUT, 'assets'), dirs_exist_ok=True)
    open(os.path.join(OUT, '.nojekyll'), 'w').close()
    if os.path.isdir(os.path.join(ROOT, 'static')):  # files served as-is from the site root (e.g. the IndexNow key)
        shutil.copytree(os.path.join(ROOT, 'static'), OUT, dirs_exist_ok=True)

    galleries, by_src = [], {}
    for folder in sorted(d for d in os.listdir(PHOTOS) if os.path.isdir(os.path.join(PHOTOS, d)) and not d.startswith('.')):
        files = sorted(f for f in os.listdir(os.path.join(PHOTOS, folder)) if f.lower().endswith(EXT) and not f.startswith('.'))
        if not files:
            continue
        meta = site.get('galleries', {}).get(folder, {})
        gid = slug(folder)
        title = meta.get('title') or nice_title(folder)
        seo_title = meta.get('seoTitle') or title
        photos = []
        for i, f in enumerate(files):
            src = os.path.join(PHOTOS, folder, f)
            name = f'mongia-media-{gid}-{re.sub(r'[^a-z0-9]+', '-', os.path.splitext(f)[0].lower()).strip('-') or i + 1}.jpg'
            w, h = resize(src, os.path.join(OUT, 'img', gid, name), FULL, 88)
            mw, mh = resize(src, os.path.join(OUT, 'img', gid, 'md', name), MID, 85)
            tw, th = resize(src, os.path.join(OUT, 'img', gid, 'sm', name), THUMB, 84)
            alt = (meta.get('alts') or {}).get(f) or f'{seo_title} by Mongia Media, photo {i + 1} of {len(files)}'
            p = {'full': f'img/{gid}/{name}', 'thumb': f'img/{gid}/sm/{name}', 'mid': f'img/{gid}/md/{name}', 'mw': mw, 'w': w, 'h': h, 'tw': tw, 'th': th, 'alt': alt, 'src': src}
            photos.append(p)
            by_src[f'{folder}/{f}'] = p
        cover = meta.get('cover') if meta.get('cover') in files else files[0]
        cp = photos[files.index(cover)]
        pos = meta.get('coverPosition', '50% 50%')
        share_image(cp['src'], os.path.join(OUT, 'assets', 'og', f'{gid}.jpg'), pos)
        galleries.append({'id': gid, 'title': title, 'seoTitle': seo_title, 'intro': meta.get('intro', ''),
                          'cover': cp['full'], 'coverMid': cp['mid'], 'coverAlt': f'{seo_title} by Mongia Media', 'coverPosition': pos, 'photos': photos, 'pricing': meta.get('pricing')})

    strip = [by_src[p] for p in site.get('hero', {}).get('strip', []) if p in by_src] or [p for g in galleries for p in g['photos'][:3]]
    first = galleries[0]
    share_image(by_src.get(site['hero'].get('ogImage', ''), first['photos'][0])['src'] if site['hero'].get('ogImage') else
                next(p for p in first['photos'] if p['full'] == first['cover'])['src'],
                os.path.join(OUT, 'assets', 'og-home.jpg'), first['coverPosition'])

    open(os.path.join(OUT, 'index.html'), 'w', encoding='utf-8').write(home_page(site, galleries, strip))
    for k, g in enumerate(galleries):
        os.makedirs(os.path.join(OUT, g['id']), exist_ok=True)
        open(os.path.join(OUT, g['id'], 'index.html'), 'w', encoding='utf-8').write(gallery_page(site, galleries, k))
    open(os.path.join(OUT, '404.html'), 'w', encoding='utf-8').write(not_found(site))
    extra = []
    os.makedirs(os.path.join(OUT, 'contact'), exist_ok=True)
    open(os.path.join(OUT, 'contact', 'index.html'), 'w', encoding='utf-8').write(contact_page(site))
    os.makedirs(os.path.join(OUT, 'privacy'), exist_ok=True)
    open(os.path.join(OUT, 'privacy', 'index.html'), 'w', encoding='utf-8').write(privacy_page(site))
    if site.get('pricing'):
        os.makedirs(os.path.join(OUT, 'pricing'), exist_ok=True)
        open(os.path.join(OUT, 'pricing', 'index.html'), 'w', encoding='utf-8').write(pricing_page(site))
        extra.append(('/pricing/', [], '0.9'))
        extra.append(('/contact/', [], '0.7'))
    for pg in site.get('pages', []):
        os.makedirs(os.path.join(OUT, pg['slug']), exist_ok=True)
        open(os.path.join(OUT, pg['slug'], 'index.html'), 'w', encoding='utf-8').write(landing_page(site, pg, by_src))
        extra.append((f'/{pg["slug"]}/', [by_src[f] for f in pg.get('photos', []) if f in by_src], '0.9'))

    # blog
    posts = load_posts()
    if posts:
        os.makedirs(os.path.join(OUT, 'blog'), exist_ok=True)
        open(os.path.join(OUT, 'blog', 'index.html'), 'w', encoding='utf-8').write(blog_index(site, posts, by_src))
        extra.append(('/blog/', [], '0.7'))
        for p in posts:
            os.makedirs(os.path.join(OUT, 'blog', p['slug']), exist_ok=True)
            open(os.path.join(OUT, 'blog', p['slug'], 'index.html'), 'w', encoding='utf-8').write(blog_post(site, p, posts, by_src))
            extra.append((f'/blog/{p["slug"]}/', [by_src[p['cover']]] if p.get('cover') in by_src else [], '0.7'))

    # one page per city and town in the service area
    cpath = os.path.join(ROOT, 'data', 'cities.json')
    if os.path.exists(cpath):
        cities = json.load(open(cpath, encoding='utf-8'))
        regions = json.load(open(os.path.join(ROOT, 'data', 'regions.json'), encoding='utf-8'))
        reg_by = {r['id']: r for r in regions}
        cats = {c['id']: c for c in site.get('pricing', {}).get('categories', [])}
        gal_by = {g['id']: g for g in galleries}
        def dist(a, b):
            return ((a['lat'] - b['lat']) ** 2 + ((a['lon'] - b['lon']) * 0.75) ** 2) ** 0.5
        for c in cities:
            if c.get('existing'):
                continue
            near = sorted((n for n in cities if n is not c and n['st'] in (c['st'], 'NJ', 'NY') and (n['st'] == 'WA') == (c['st'] == 'WA')), key=lambda n: dist(c, n))[:10]
            out_dir = os.path.join(OUT, city_url(c).strip('/'))
            os.makedirs(out_dir, exist_ok=True)
            open(os.path.join(out_dir, 'index.html'), 'w', encoding='utf-8').write(city_page(site, c, reg_by[c['region']], near, cats, gal_by, by_src))
            extra.append((city_url(c), [], '0.6'))
        os.makedirs(os.path.join(OUT, 'areas'), exist_ok=True)
        open(os.path.join(OUT, 'areas', 'index.html'), 'w', encoding='utf-8').write(areas_page(site, cities, regions))
        extra.append(('/areas/', [], '0.7'))

    today = datetime.date.today().isoformat()
    def entry(loc, imgs, pri):
        im = ''.join(f'<image:image><image:loc>{e(url + "/" + p["full"])}</image:loc></image:image>' for p in imgs)
        return f'<url><loc>{e(loc)}</loc><lastmod>{today}</lastmod><priority>{pri}</priority>{im}</url>'
    urls = [entry(url + '/', [{'full': g['cover']} for g in galleries], '1.0')] + [entry(f'{url}/{g["id"]}/', g['photos'], '0.8') for g in galleries] + [entry(url + pth, im, pri) for pth, im, pri in extra]
    open(os.path.join(OUT, 'sitemap.xml'), 'w', encoding='utf-8').write(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
        'xmlns:image="http://www.google.com/schemas/sitemap-image/1.1">\n' + '\n'.join(urls) + '\n</urlset>\n')
    open(os.path.join(OUT, 'robots.txt'), 'w').write(f'User-agent: *\nAllow: /\n\nSitemap: {url}/sitemap.xml\n')
    json.dump({'name': 'Mongia Media', 'short_name': 'Mongia Media', 'start_url': '/', 'display': 'browser', 'background_color': '#000000',
               'theme_color': '#000000', 'icons': [{'src': '/assets/apple-touch-icon.png', 'sizes': '180x180', 'type': 'image/png'},
                                                   {'src': '/assets/icon-512.png', 'sizes': '512x512', 'type': 'image/png'}]},
              open(os.path.join(OUT, 'site.webmanifest'), 'w'))
    print(f'Built {len(galleries)} galleries, {sum(len(g["photos"]) for g in galleries)} photos into {OUT}')


VERSION = ''
SITE = {}
if __name__ == '__main__':
    main()
