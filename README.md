# Mongia Media website

The site rebuilds itself every time you change something in this repo. You never have to touch the code.

## Add photos

1. On GitHub, open the `photos` folder, then the gallery you want (for example `05-street`).
2. Click **Add file > Upload files**, drag your photos in, and click **Commit changes**.
3. Wait about 2 minutes. The site updates on its own.

Notes:
- Upload full-size JPGs straight from Lightroom or your phone (iPhone .HEIC works too). The site makes web-sized copies automatically.
- Photos show in filename order. Name them `01.jpg`, `02.jpg`, and so on to control the order.
- To delete a photo, open it on GitHub, click the **...** menu, then **Delete file**.

## Add a new gallery

Create a new folder inside `photos`, for example `08-real-estate`, and upload photos into it.
- The number at the front sets where it appears on the page. The rest becomes the title ("Real Estate").
- To pick a different title or cover photo, add a line under `"galleries"` in `site.json`:
  `"08-real-estate": { "title": "Real Estate", "cover": "04.jpg" },`

## Change text

All the wording (headline, intro, services, about, contact links, footer) is in `site.json`.
Open it on GitHub, click the pencil icon, edit the text between the quotes, and click **Commit changes**.
Keep the quotes and commas where they are.

## SEO text

- `seo` in `site.json` holds the Google title, the description under it, and the small line above the headline.
- Each gallery has `seoTitle` (its page heading, like "Concert Photography") and `intro` (one or two sentences Google reads). Keep a city name in there.
- `faq` is the Questions section. Add or edit questions and answers there.
- To describe a specific photo for Google, add `"alts": { "03.jpg": "Satinder Sartaaj on stage in NJ" }` to that gallery.
- Each gallery gets its own page, for example mongiamedia.com/concerts/. The sitemap and share images are made automatically.

## Change the cover photo of a gallery

In `site.json`, change `"cover"` for that gallery to the photo's filename.
If the important part gets cropped, add `"coverPosition": "50% 100%"` (keeps the bottom) or `"50% 0%"` (keeps the top).

## Hosting and your domain

The site is hosted for free on GitHub Pages. `CNAME` holds the domain, `mongiamedia.com`.

DNS records to add at your domain registrar (GoDaddy):

| Type  | Name | Value                 |
|-------|------|-----------------------|
| A     | @    | 185.199.108.153       |
| A     | @    | 185.199.109.153       |
| A     | @    | 185.199.110.153       |
| A     | @    | 185.199.111.153       |
| CNAME | www  | rickymong.github.io   |

Remove any other A records on `@` and any old `www` record that points to Adobe Portfolio.
Keep the MX records, because those run your rick@mongiamedia.com email.
Then on GitHub go to **Settings > Pages**, confirm the custom domain, and tick **Enforce HTTPS** once it's available.

## Preview on your computer (optional)

```
pip install pillow pillow-heif
python scripts/build.py
python -m http.server --directory _site 8000
```
Then open http://localhost:8000.

## Pricing and area pages

- `pricing` in `site.json` holds every package, price and add-on. Change a number there and the pricing page, the "From $X" links, the gallery package blocks and the Google price data all update.
- Mark one package per category with `"popular": true` to show the Recommended tag.
- `pages` in `site.json` holds the New Jersey, NYC, Seattle and real estate pages (mongiamedia.com/new-jersey-photographer/ and so on). Each has its own title, intro, photos, towns and FAQ. Copy an entry to add another area.

## Analytics and tracking

Paste IDs into `"analytics"` in `site.json`. Each tool only loads once its ID is filled in.
- `googleAnalytics`: GA4 Measurement ID (G-XXXXXXX)
- `googleTagManager`: GTM container ID (GTM-XXXXXXX). If you also set up GA4 inside GTM, clear `googleAnalytics` so visits aren't counted twice.
- `clarity`: Microsoft Clarity project ID
- `amplitude`: Amplitude API key (turns on autocapture and session replay)
- `metaPixel`: Meta (Facebook/Instagram) Pixel ID, for retargeting ads later
- `googleSiteVerification` / `bingSiteVerification`: verification codes, if a tool asks for a meta tag

Clicks on Book, WhatsApp, email, phone, Instagram and pricing links are sent as events to every tool that's loaded.

## Chat assistant and leads

The chat bubble on every page answers questions using the pricing, areas and promotions in `site.json`, so it updates whenever you change them.
- `chat.experience`, `chat.areas`, `chat.promotions` hold the wording it uses. Add or remove deals in `promotions` anytime.
- Every quote request goes to the "Mongia Media Website Leads" Google Form (mongiamediaco@gmail.com), lands in the "Mongia Media Leads" Google Sheet, and sends an email alert. The full chat transcript is included.
- Questions the bot can't answer are logged as `chat_unanswered` events in Google Analytics and Clarity, so you can see what people ask and add answers.

## Contact form

The contact form is on the home page, at the bottom of every pricing and area page, and at mongiamedia.com/contact/.
Required: name, email, phone, service, budget, location, message. Optional: shoot date, best way to reach you, how they heard about you.
Submissions go to the same "Mongia Media Leads" Google Sheet as the chat (Source column says "Contact form") and trigger the same email alert.
Edit the dropdown choices under `contactForm` in `site.json` (`budgets`, `contactMethods`, `sources`). Services come from the pricing categories automatically.

## Blog, city pages and search engines

- **Blog posts** live in `blog/` as plain text files. Copy one, change the lines at the top (title, description, date, cover photo, tags) and write below the `---`. Use `## ` for headings and `- ` for bullet points.
- **City pages** come from `data/cities.json` and `data/regions.json` (every town of 5,000+ people within 40 miles of 08901, 10013, 98275 and 98033). Edit the region text in `regions.json`. To regenerate the town list: `pip install geonamescache && python scripts/make_cities.py`.
- **Holiday sale** settings are under `promo` in `site.json`. Set `"active": false` to turn it off early. It also switches itself off after the end time.
- **IndexNow:** every deploy sends the full sitemap to Bing and the other IndexNow search engines automatically. The key file is in `static/`.
