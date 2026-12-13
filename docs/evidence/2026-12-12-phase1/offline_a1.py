
exec(open(__import__('pathlib').Path(__file__).with_name('offline_trace_lib.py')).read())
# lost TPs: gold-present keys that main found (in a pass) and v23 missed
res=[]
for i in IDS:
  for k in TRUTH[i]:
    m=[k in found(n,i) for n in ('main1','main2')]
    v=[k in found(n,i) for n in ('v1','v2')]
    res.append((i,k,sum(m),sum(v)))
tp_m=sum(a for *_,a,b in res); tp_v=sum(b for *_,a,b in res)
print('gold total',sum(len(TRUTH[i]) for i in IDS),'TP instances main',tp_m,'v23',tp_v)
lost=Counter(); detail=[]
for i,k,m,v in res:
  for n in ('v1','v2'):
    pass
# per-instance: key lost in v pass n if main found in >=1 of main passes? use pairwise: (main_j,v_j) both
for i in IDS:
  for k in TRUTH[i]:
    mf=sum(k in found(n,i) for n in ('main1','main2'))
    for n in ('v1','v2'):
      if k not in found(n,i) and mf>0:
        st=TR[n][i][k]['stage']
        lost[(st,k[0])]+=mf/2
        detail.append((i,k,n,st,mf,TR[n][i][k]))
bystage=Counter()
for (st,r),c in lost.items(): bystage[st]+=c
print('lost (weighted by main-found prob) per two v23 passes ->divide by 2 for per pass')
for st,c in bystage.most_common(): print(st,round(c/2,2))
print()
for (st,r),c in sorted(lost.items(),key=lambda x:(-x[1])): print(st,r,round(c/2,2))
gain=Counter()
for i in IDS:
  for k in TRUTH[i]:
    mf=sum(k in found(n,i) for n in ('main1','main2'))
    for n in ('v1','v2'):
      if k in found(n,i) and mf<2: gain[k[0]]+=(1-mf/2)/2
print('gained per pass',round(sum(gain.values()),2))
json.dump([ (i,list(k),n,st,mf,t) for i,k,n,st,mf,t in detail],open(__import__('pathlib').Path(__file__).with_name('offline_lost.json'),'w'),default=str,indent=1)
for d in detail:
  if d[3]=='reason_unsubstantiated': print(d[0],d[1],d[2],d[4],{x:(round(y,2) if isinstance(y,float) else y) for x,y in d[5].items() if x!='gate_probs'})
