# UNFINISHED throwaway code, not reviewed. Paths are hard-coded to /tmp/w.
import csv,io,gzip,os,time,urllib.request,datetime as D
from concurrent.futures import ThreadPoolExecutor
K='game_pk game_date home_team away_team inning inning_topbot at_bat_number pitch_number batter pitcher fielder_2 stand p_throws balls strikes outs_when_up on_1b on_2b on_3b description events type plate_x plate_z sz_top sz_bot delta_run_exp home_score away_score post_home_score post_away_score woba_value woba_denom'.split()
O='/tmp/w/full/'
def get(d):
    p=O+d+'.csv.gz'
    if os.path.exists(p):return
    u=f"https://baseballsavant.mlb.com/statcast-search-minors/csv?all=true&type=details&minors=true&hfLevel=AAA%7C&hfGT=R%7C&hfSea={d[:4]}%7C&player_type=pitcher&game_date_gt={d}&game_date_lt={d}"
    for k in range(4):
        try:
            t=urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0'}),timeout=120).read().decode('utf-8-sig');break
        except Exception as e:
            err=e;time.sleep(5*(k+1))
    else: print('FAIL',d,err,flush=True);return
    R=list(csv.DictReader(io.StringIO(t)))
    with gzip.open(p+'.t','wt') as f:
        w=csv.DictWriter(f,K,extrasaction='ignore');w.writeheader();w.writerows(R)
    os.rename(p+'.t',p); print(d,len(R),flush=True); time.sleep(.5)
ds=[]
for a,b in(('2023-03-31','2023-09-24'),('2024-03-29','2024-09-22'),('2025-03-28','2025-09-21')):
    x=D.date.fromisoformat(a)
    while x<=D.date.fromisoformat(b): ds.append(x.isoformat());x+=D.timedelta(1)
with ThreadPoolExecutor(3) as p:list(p.map(get,ds))
print('DONE')
