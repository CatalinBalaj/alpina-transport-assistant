"""123cargo TMS API v0.82 — simulation only, no network requests."""
from datetime import date
import re
import math

LIVE_URL = 'https://www.bursatransport.com/api'
TEST_URL = 'https://test.bursatransport.com/api'

def place(value):
    # Existing app uses e.g. PL 90-001 Łódź. Require explicit country.
    m = re.fullmatch(r'([A-Za-z]{2})\s+(.+)', value.strip())
    if not m:
        raise ValueError('Folosește formatul PL 90-001 Łódź sau RO Baia Mare.')
    country, name = m.groups()
    postal = re.match(r'^(\d[\d-]*)\s+(.+)$', name)
    result = {'country': country.upper(), 'name': postal.group(2) if postal else name}
    if postal: result['postalCode'] = postal.group(1)
    return result

def payload(ad, *, availability_days, truck_type=None, groupage=False, truck_price_per_km=None):
    if ad['kind'] not in ('Marfă', 'Camion'): raise ValueError('Tip anunț invalid.')
    if not isinstance(availability_days, int) or availability_days < 1: raise ValueError('Disponibilitate invalidă.')
    vehicle = ad['vehicle']
    if truck_type is None:
        truck_type = {'MEGA': 2, 'Prelată standard': 2, 'Frigo': 1}.get(vehicle)
    if truck_type not in (1,2,3,5,6,7,8,9,10,11): raise ValueError('Selectează explicit tipul caroseriei.')
    weight, length, price = (float(ad[k]) for k in ('weight','ldm','price'))
    if not all(math.isfinite(x) and x >= 0 for x in (weight,length,price)) or weight == 0: raise ValueError('Greutate sau valori numerice invalide.')
    start = date.fromisoformat(ad['start']).strftime('%d-%m-%Y')
    data = dict(source=place(ad['origin']), weight=weight*1000, mega=vehicle=='MEGA', temperatureControlled=vehicle=='Frigo', description=ad.get('notes') or '', groupage=bool(groupage))
    if length: data['length']=length
    if ad['kind']=='Marfă':
        data.update(destination=place(ad['destination']), loadingDate=start, loadingInterval=availability_days, requiredTruck=[truck_type])
        if price: data['offeredPrice']={'price':price,'currency':'EUR','vat':False}
    else:
        data.update(destinations=[place(ad['destination'])], availableDate=start, availableInterval=availability_days, truckType=truck_type)
        if truck_price_per_km is not None:
            p=float(truck_price_per_km)
            if not math.isfinite(p) or p<=0: raise ValueError('Tarif/km invalid.')
            data['requestedPrice']={'price':p,'currency':'EUR','vat':False}
    return data

def simulate(ad, action='publish', remote_id=None, **options):
    resource = '/loads' if ad['kind']=='Marfă' else '/trucks'
    methods={'publish':'POST','update':'PUT','delete':'DELETE','uplift':'POST','list':'GET'}
    if action not in methods: raise ValueError('Operațiune invalidă.')
    if action=='uplift' and resource!='/loads': raise ValueError('Reactualizarea camioanelor nu este documentată.')
    if action in ('update','delete','uplift'):
        prefix='BM-' if resource=='/loads' else 'BC-'
        if not remote_id or not re.fullmatch(prefix+r'[A-Za-z0-9]+',remote_id): raise ValueError('ID bursă invalid.')
        resource += '/'+remote_id
    return {'simulation':True,'method':methods[action],'url':TEST_URL+resource,'body':payload(ad,**options) if action in ('publish','update') else None}
