import streamlit as st
from datetime import date, datetime
from uuid import uuid4
import csv, io, json, hmac
from urllib.request import Request, urlopen
from urllib.parse import urlencode

st.set_page_config(page_title='Alpina Transport Assistant', page_icon='🚛', layout='wide')
# Set APP_PASSWORD in Streamlit Secrets, never in GitHub.
try:
    password = st.secrets.get('APP_PASSWORD', '')
except Exception:
    password = ''
if not password:
    st.error('Acces blocat. Configurează APP_PASSWORD în Streamlit Secrets.')
    st.stop()
if not st.session_state.get('authenticated'):
    with st.form('login'):
        entered = st.text_input('Parolă aplicație', type='password')
        if st.form_submit_button('Conectare'):
            if hmac.compare_digest(entered.encode(), str(password).encode()):
                st.session_state.authenticated = True
                st.rerun()
            else:
                st.error('Parolă incorectă.')
    st.stop()

st.title('🚛 Alpina Transport Assistant')
st.caption('Management burse de transport • Salvare în baza de date — fără publicare reală')
S = st.session_state
FIELDS = dict(kind='tip', origin='incarcare', destination='descarcare', start='data_incarcare', end='data_descarcare', vehicle='tip_camion', weight='greutate', ldm='metri_liniari', price='pret', notes='observatii', exchanges='burse', status='status', id='id', created='created_at')

def db(method='GET', params=None, data=None):
    url = str(st.secrets['SUPABASE_URL']).rstrip('/') + '/rest/v1/anunturi'
    key = str(st.secrets['SUPABASE_KEY'])
    if params: url += '?' + urlencode(params)
    headers = {'apikey': key, 'Content-Type': 'application/json', 'Prefer': 'return=minimal'}
    if not key.startswith('sb_secret_'): headers['Authorization'] = 'Bearer ' + key
    req = Request(url, data=None if data is None else json.dumps(data).encode(), headers=headers, method=method)
    with urlopen(req, timeout=20) as response:
        raw = response.read()
        return json.loads(raw) if raw else None

def encode(ad):
    return {v: ad[k] for k,v in FIELDS.items() if k in ad}

def load_ads():
    result=[]
    offset=0
    while True:
        rows=db(params={'select':'*','order':'created_at.desc,id.asc','limit':100,'offset':offset})
        for row in rows:
            ad={k:row.get(v) for k,v in FIELDS.items()}
            ad['status']='Arhivat' if str(ad['status']).lower()=='arhivat' else 'Ciornă'
            result.append(ad)
        if len(rows)<100: return result
        offset+=len(rows)

try:
    S.ads=load_ads()
except Exception:
    st.error('Conexiunea cu baza de date a eșuat. Verifică setările Supabase din Secrets și permisiunile tabelului.')
    st.stop()
if 'draft' not in S: S.draft = {}
if 'form_version' not in S: S.form_version = 0
pages = ['Publicare mărfuri', 'Publicare camioane', 'Anunțuri active', 'Import din Excel', 'Istoric anunțuri', 'Configurare API']
if 'page' not in S: S.page = pages[0]
page = st.sidebar.radio('Meniu', pages, key='page')
st.sidebar.caption('Trans.eu: neconectat\n\n123cargo: neconectat')
if st.sidebar.button('Deconectare'):
    S.clear(); st.rerun()
st.success('Baza de date conectată. Niciun anunț nu este transmis burselor.')

def save_ad(data):
    data = dict(data)
    data.update(id=uuid4().hex, status='Ciornă', created=datetime.now().isoformat(timespec='seconds'))
    db('POST', data=encode(data))

def go_form(ad, edit=False):
    S.draft = dict(ad)
    if not edit: S.draft.pop('id', None)
    S.form_version += 1
    S.page = pages[0] if ad['kind']=='Marfă' else pages[1]

def form(kind):
    d = S.draft if S.draft.get('kind')==kind else {}
    def day(key):
        try: return date.fromisoformat(d.get(key,''))
        except ValueError: return date.today()
    with st.form('ad_'+kind+str(S.form_version)):
        a,b=st.columns(2)
        origin=a.text_input('Încărcare / poziție (țară, cod poștal, localitate)',d.get('origin',''))
        destination=b.text_input('Descărcare / destinație',d.get('destination',''))
        start=a.date_input('Disponibil de la',day('start'))
        end=b.date_input('Livrare / disponibil până la',day('end'))
        vehicle=a.selectbox('Tip camion',['MEGA','Prelată standard','3,5 t','7,5 t','Frigo','Altul'],index=['MEGA','Prelată standard','3,5 t','7,5 t','Frigo','Altul'].index(d.get('vehicle','MEGA')))
        weight=b.number_input('Greutate / capacitate (t)',0.0,40.0,float(d.get('weight',0)),0.1)
        ldm=a.number_input('Metri liniari',0.0,20.0,float(d.get('ldm',0)),0.1)
        price=b.number_input('Preț EUR (0 = negociabil)',0.0,value=float(d.get('price',0)),step=50.0)
        notes=st.text_area('Observații',d.get('notes',''))
        exchanges=st.multiselect('Burse vizate',['Trans.eu','123cargo'],default=d.get('exchanges',['Trans.eu','123cargo']))
        if st.form_submit_button('Salvează ciorna',type='primary'):
            if not origin.strip() or not destination.strip() or end<start or not exchanges:
                st.error('Completează ruta, datele corecte și cel puțin o bursă.')
            else:
                data=dict(kind=kind,origin=origin.strip(),destination=destination.strip(),start=str(start),end=str(end),vehicle=vehicle,weight=weight,ldm=ldm,price=price,notes=notes,exchanges=exchanges)
                try:
                    if d.get('id'):
                        db('PATCH', {'id':'eq.'+d['id']}, dict(encode(data), updated_at=datetime.now().astimezone().isoformat()))
                    else: save_ad(data)
                except Exception:
                    st.error('Salvarea a eșuat. Verifică lista înainte de a reîncerca.')
                else:
                    S.draft={}; st.success('Ciornă salvată în baza de date. Nu a fost publicată.')

if page in pages[:2]:
    form('Marfă' if page==pages[0] else 'Camion')
elif page in [pages[2],pages[4]]:
    st.subheader('Ciorne și anunțuri în pregătire' if page==pages[2] else 'Istoric local — anunțuri arhivate')
    rows=[a for a in S.ads if (a['status']=='Arhivat')==(page==pages[4])]
    if not rows: st.info('Nu există înregistrări.')
    for ad in rows:
        with st.expander(f"{ad['kind']} | {ad['origin']} → {ad['destination']} | {ad['start']}"):
            st.write(f"{ad['vehicle']} | {ad['weight']} t | {ad['ldm']} LDM | {ad['price']} EUR")
            st.write('Burse vizate: '+', '.join(ad['exchanges']))
            st.caption('Status: '+ad['status']+' — nepublicat')
            c1,c2,c3=st.columns(3)
            c1.button('Duplică',key='dup'+ad['id'],on_click=go_form,args=(ad,))
            if ad['status']!='Arhivat':
                c2.button('Modifică',key='edit'+ad['id'],on_click=go_form,args=(ad,True))
                if c3.button('Arhivează local',key='archive'+ad['id']):
                    try:
                        db('PATCH', {'id':'eq.'+ad['id']}, {'status':'Arhivat','updated_at':datetime.now().astimezone().isoformat()})
                    except Exception:
                        st.error('Arhivarea a eșuat.')
                    else: st.rerun()
    st.download_button('Export copie JSON',json.dumps(S.ads,ensure_ascii=False,indent=2),'anunturi.json','application/json')
elif page==pages[3]:
    st.info('În Excel salvează tabelul ca CSV UTF-8. Importul creează doar ciorne de marfă.')
    st.download_button('Model CSV','origin;destination;start;end;vehicle;weight;ldm;price;notes\nPL 90-001 Łódź;RO 430001 Baia Mare;2026-12-02;2026-12-04;MEGA;15;13.6;1800;\n','model.csv','text/csv')
    f=st.file_uploader('Fișier CSV',type=['csv'])
    if f and st.button('Importă ciorne'):
        try:
            rows=list(csv.DictReader(io.StringIO(f.getvalue().decode('utf-8-sig')),delimiter=';'))
            prepared=[]
            for i,r in enumerate(rows,2):
                a,b=date.fromisoformat(r['start']),date.fromisoformat(r['end'])
                if not r['origin'].strip() or not r['destination'].strip() or b<a or r['vehicle'] not in ['MEGA','Prelată standard','3,5 t','7,5 t','Frigo','Altul']: raise ValueError(f'Rând invalid: {i}')
                nums={k:float(r[k].replace(',','.')) for k in ['weight','ldm','price']}
                if not (0<=nums['weight']<=40 and 0<=nums['ldm']<=20 and 0<=nums['price']<float('inf')): raise ValueError(f'Valori invalide: {i}')
                prepared.append(dict(kind='Marfă',origin=r['origin'],destination=r['destination'],start=str(a),end=str(b),vehicle=r['vehicle'],notes=r.get('notes',''),exchanges=['Trans.eu','123cargo'],**nums))
            if prepared:
                db('POST', data=[dict(encode(ad), status='Ciornă') for ad in prepared])
            st.success(f'{len(prepared)} ciorne importate.')
        except Exception: st.error('Import nereușit. Verifică formatul CSV și lista înainte de a reîncerca.')
else:
    st.subheader('Configurare API')
    st.write('Trans.eu — în așteptarea accesului și documentației aplicabile.')
    st.write('123cargo — în așteptarea accesului și documentației aplicabile.')
    st.info('Conectorii reali nu sunt implementați. Cheile vor fi configurate exclusiv în Streamlit Secrets, după confirmarea procedurilor de autentificare.')
