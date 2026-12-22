# UNFINISHED throwaway code, not reviewed. Paths are hard-coded to /tmp/w.
# outcome-blind: called pitch vs zone agreement by game only
import pandas as pd,glob,numpy as np
A=[]
for f in sorted(glob.glob('/tmp/w/full/*.csv.gz')):
    d=pd.read_csv(f,usecols=['game_pk','game_date','home_team','away_team','description','plate_x','plate_z','sz_top','sz_bot'])
    if len(d):A.append(d[d.description.isin(['called_strike','ball','blocked_ball'])])
d=pd.concat(A).dropna(subset=['plate_x','sz_top'])
m=np.minimum(np.minimum(.83-d.plate_x.abs(),d.sz_top+.12-d.plate_z),d.plate_z-d.sz_bot+.12)
d['ok']=((m>0)==(d.description=='called_strike'));d['edge']=m.abs()<.17
g=d.groupby('game_pk').agg(date=('game_date','first'),home=('home_team','first'),away=('away_team','first'),n=('ok','size'),agree=('ok','mean')).join(d[d.edge].groupby('game_pk').ok.agg(edge='mean',ne='size')).reset_index()
g['date']=pd.to_datetime(g.date);g['yr']=g.date.dt.year
g.to_pickle('/tmp/w/games.pkl')
print(g.groupby('yr').size())
print(pd.crosstab([g.yr,g.date.dt.month],pd.cut(g.edge,[0,.6,.7,.8,.85,.9,.94,.97,1])))
g['robot']=g.edge>.92
print(pd.crosstab([g.yr,g.date.dt.dayofweek],g.robot))
print(pd.crosstab([g.yr,g.date.dt.month],g.robot))
