"""Regenerates data/cities.json: every US place (population 5,000+) within 40 miles of the
four home ZIPs. Only needed when changing the area list:  pip install geonamescache && python scripts/make_cities.py"""
import json, math, os, re
import geonamescache

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASES = [('New Brunswick', 'NJ', 40.4862, -74.4518), ('Lower Manhattan', 'NY', 40.7209, -74.0047),
         ('Mukilteo', 'WA', 47.9445, -122.3046), ('Kirkland', 'WA', 47.6815, -122.2087)]
RADIUS = 40
BORO = {
 'Manhattan': "Battery Park City,Tribeca,West Village,Financial District,Chinatown,Hell's Kitchen,East Village,Times Square,Gramercy Park,Upper West Side,Manhattan Valley,Morningside Heights,Harlem,East Harlem,Washington Heights",
 'Brooklyn': 'Fort Hamilton,Sunset Park,Dyker Heights,Bath Beach,Borough Park,Bensonhurst,Coney Island,Brooklyn Heights,Park Slope,Downtown Brooklyn,Kensington,Gravesend,Brighton Beach,Flatbush,Williamsburg,Greenpoint,Sheepshead Bay,Flatlands,East Flatbush,Brownsville,Bushwick,Bergen Beach,Canarsie,Cypress Hills,East New York',
 'Queens': 'Long Island City,Sunnyside,Astoria,Maspeth,Ridgewood,Woodside,Glendale,Jackson Heights,Middle Village,Elmhurst,East Elmhurst,Corona,Woodhaven,Rego Park,Forest Hills,Belle Harbor,College Point,Ozone Park,Howard Beach,Richmond Hill,Kew Gardens,Seaside,Kew Gardens Hills,South Ozone Park,Whitestone,Briarwood,Jamaica,Arverne,Fresh Meadows,Hillside,Bayside,Terrace Heights,Edgemere,Hollis,Springfield Gardens,Far Rockaway,Bellaire,Douglaston,Laurelton,Queens Village,Cambria Heights,Rosedale,Little Neck,Glen Oaks',
 'The Bronx': 'Mott Haven,Morris Heights,Spuyten Duyvil,Melrose,University Heights,Morrisania,Riverdale,Tremont,Kings Bridge,Fordham,East Tremont,Hunts Point,Woodlawn,Van Nest,Parkchester,Morris Park,Wakefield,Unionport,Baychester,Throgs Neck',
 'Staten Island': 'Rossville,Huguenot,Woodrow,Eltingville,New Springville,Mariners Harbor,Great Kills,Graniteville,Port Richmond,Westerleigh,New Dorp,Oakwood,New Dorp Beach,Dongan Hills,Emerson Hill,Midland Beach,Concord,Tompkinsville,Stapleton,Clifton,South Beach,Arrochar',
}
BORO = {b: v.split(',') for b, v in BORO.items()}
SEATTLE_HOODS = {'Columbia City', 'Greenwood'}
EXISTING = {('New York City', 'NY'): '/new-york-city-photographer/', ('Seattle', 'WA'): '/seattle-photographer/'}
RENAME = {'City of Sammamish': 'Sammamish', 'Kings Bridge': 'Kingsbridge'}
OVERRIDE = {('Cortlandt Manor', 'NY'): 'westchester', ('Croton-on-Hudson', 'NY'): 'westchester', ('Ossining', 'NY'): 'westchester',
            ('Peekskill', 'NY'): 'westchester', ('Camano', 'WA'): 'north-sound', ('Port Townsend', 'WA'): 'olympic'}
SKIP = re.compile(r'(Base|Bothell East|Bothell West)$')


def miles(a, b):
    la1, lo1, la2, lo2 = map(math.radians, (*a, *b))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * 3958.8 * math.asin(math.sqrt(h))


def direction(frm, to):
    dy, dx = to[0] - frm[0], (to[1] - frm[1]) * math.cos(math.radians(frm[0]))
    return ['east', 'northeast', 'north', 'northwest', 'west', 'southwest', 'south', 'southeast'][round(math.degrees(math.atan2(dy, dx)) / 45) % 8]


def slugify(s):
    return re.sub(r'[^a-z0-9]+', '-', s.lower().replace("'", '')).strip('-')


regions = json.load(open(os.path.join(ROOT, 'data', 'regions.json')))
hood_of = {n: b for b, ns in BORO.items() for n in ns}
gc = geonamescache.GeonamesCache(min_city_population=5000)
seen, out = {}, []
for x in gc.get_cities().values():
    if x['countrycode'] != 'US':
        continue
    pt = (x['latitude'], x['longitude'])
    near = min(BASES, key=lambda b: miles(pt, b[2:]))
    dist = miles(pt, near[2:])
    if dist > RADIUS or SKIP.search(x['name']):
        continue
    name, st = RENAME.get(x['name'], x['name']), x['admin1code']
    if st == 'NY' and name in hood_of and not (name == 'Inwood' and x['latitude'] < 40.7):
        continue  # NYC neighborhood: listed on its borough page instead
    if st == 'WA' and name in SEATTLE_HOODS:
        continue
    cands = [r for r in regions if r['state'] == st]
    boro = {'Manhattan': 'Manhattan', 'Brooklyn': 'Brooklyn', 'Queens': 'Queens', 'The Bronx': 'The Bronx', 'Staten Island': 'Staten Island'}.get(name)
    if st == 'NY':
        cands = [r for r in cands if (r.get('borough') == boro) if boro] or [r for r in cands if not r.get('borough')]
    reg = min(cands, key=lambda r: miles(pt, r['c']))
    if (name, st) in OVERRIDE:
        reg = next(r for r in regions if r['id'] == OVERRIDE[(name, st)])
    s = slugify(f'{name}-{st}')
    item = {'name': name, 'st': st, 'slug': s, 'lat': round(pt[0], 4), 'lon': round(pt[1], 4), 'pop': x['population'],
            'region': reg['id'], 'base': near[0], 'miles': round(dist), 'dir': direction(near[2:], pt)}
    if (name, st) in EXISTING:
        item['existing'] = EXISTING[(name, st)]
    if boro:
        item['hoods'] = BORO[boro]
    if s in seen and seen[s]['pop'] >= item['pop']:
        continue
    seen[s] = item
out = sorted(seen.values(), key=lambda c: (c['st'], c['name']))
json.dump(out, open(os.path.join(ROOT, 'data', 'cities.json'), 'w'), indent=1, ensure_ascii=False)
from collections import Counter
print(len(out), Counter(c['st'] for c in out), Counter(c['region'] for c in out))
