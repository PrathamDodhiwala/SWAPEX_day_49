import math,json
from pathlib import Path
from statistics import NormalDist
import pandas as pd
from scipy.optimize import brentq
P=Path(__file__).parent/'finance'
def read(n):return pd.read_csv(P/(n+'.csv'))
N=NormalDist().cdf
def option(f,k,v,t,model,sign):
 if t<0 or v<0 or (model=='Black' and min(f,k)<=0):raise ValueError('Invalid option domain')
 x=v*math.sqrt(t)
 if x==0:return max(sign*(f-k),0)
 if model=='Black':
  d=math.log(f/k)/x+x/2;return sign*(f*N(sign*d)-k*N(sign*(d-x)))
 d=(f-k)/x;return sign*(f-k)*N(sign*d)+x*math.exp(-d*d/2)/math.sqrt(2*math.pi)
class Curve:
 def __init__(self,short=0,long=0,basis=0):self.short,self.long,self.basis=short,long,basis
 def df(self,t):return math.exp(-t*(.068-.015*math.exp(-t/1.8)+self.short+(self.long-self.short)*min(t/10,1)))
 def forward(self,a,b):return (self.df(a)/self.df(b)-1)/(b-a)+self.basis
 def swap(self,n,a,b,m,k,sign,am):
  if n<=0 or b<=a or m not in (1,2,4):raise ValueError('Invalid swap')
  count=round((b-a)*m);rows=[]
  for j in range(count):
   u=a+j/m;t=u+1/m;nn=n*(1-j/count) if am else n;f=self.forward(u,t);d=self.df(t);rows.append(dict(start=u,end=t,notional=nn,forward=f,discount=d,fixed=nn*k/m*d,floating=nn*f/m*d,annuity=nn/m*d))
  fixed=sum(r['fixed'] for r in rows);floating=sum(r['floating'] for r in rows);return dict(fixed=fixed,floating=floating,par=floating/sum(r['annuity'] for r in rows),pv=sign*(floating-fixed),rows=rows)
 def opt(self,f,k,v,t,model,sign,vm):
  fallback=model=='Black' and f<=0
  return option(f,k,(.01 if fallback else v)*vm,t,'Normal' if fallback else model,sign)
def swapargs(r):return [r.notional_inr,r.start_year,r.maturity_year,int(r.frequency),r.fixed_rate,int(r.direction),bool(r.amortising)]
def book(short=0,long=0,vm=1,basis=0):
 c=Curve(short,long,basis);out=[]
 for r in read('swap_contracts').itertuples():out.append(dict(id=r.id,type='Swap',pv=c.swap(*swapargs(r))['pv']))
 for r in read('fra_contracts').itertuples():out.append(dict(id=r.id,type='FRA',pv=r.notional*(r.end-r.start)*(c.forward(r.start,r.end)-r.strike)*c.df(r.end)))
 for r in read('cap_floor_contracts').itertuples():out.append(dict(id=r.id,type='Caplet',pv=r.notional*(r.end-r.start)*c.df(r.end)*c.opt(c.forward(r.start,r.end),r.strike,r.volatility,r.start,r.model,1,vm)))
 for r in read('swaption_contracts').itertuples():
  ts=[r.expiry+j*.5 for j in range(1,11)];ann=sum(.5*c.df(t) for t in ts);f=sum(.5*c.df(t)*c.forward(t-.5,t) for t in ts)/ann;out.append(dict(id=r.id,type='Payer swaption',pv=r.notional*ann*c.opt(f,r.strike,r.volatility,r.expiry,r.model,1,vm)))
 debt=read('treasury_debt_master');f=c.forward(0,1);debt['interest']=debt.principal_inr*(debt.margin_or_fixed_rate+(debt.type!='fixed')*f);cost=debt.interest.sum();floating=debt.loc[debt.type!='fixed','principal_inr'].sum();return pd.DataFrame(out),float(cost),float(f),float(floating)
def validate():
 rows=[];c=Curve();sc=read('interest_rate_scenarios').set_index('scenario');o=read('cap_floor_contracts');w=read('swaption_contracts');idx={}
 for r in read('validation_cases').itertuples():
  x=json.loads(r.inputs);label=r.formula
  if label in ['fixed PV','floating PV','par rate','signed PV','DV01']:
   a=c.swap(*x);actual=(Curve(-.0001,-.0001).swap(*x)['pv']-Curve(.0001,.0001).swap(*x)['pv'])/2 if label=='DV01' else a[{'fixed PV':'fixed','floating PV':'floating','par rate':'par','signed PV':'pv'}[label]]
  elif label=='derivative portfolio PV':
   s=sc.loc[x['scenario']];actual=book(s.short_shift,s.long_shift,s.vol_multiplier,s.basis)[0].pv.sum()
  else:
   f,k,v,t,model=x
   if label=='implied volatility':actual=brentq(lambda z:option(f,k,z,t,model,1)-option(f,k,v,t,model,1),1e-8,2)
   elif label=='cap-floor parity':
    q=o.iloc[round(t*4)-1];actual=q.notional*(q.end-q.start)*c.df(q.end)*(option(f,k,v,t,model,1)-option(f,k,v,t,model,-1))
   else:
    q=w.iloc[round(t*4)-1];ann=sum(.5*c.df(t+j*.5) for j in range(1,11));actual=q.notional*ann*(option(f,k,v,t,model,1)-option(f,k,v,t,model,-1))
  rows.append(dict(test=r.test_id,formula=label,expected=r.expected,actual=actual,tolerance=r.absolute_tolerance,status='PASS' if abs(actual-r.expected)<=r.absolute_tolerance else 'FAIL'))
 return pd.DataFrame(rows)
if __name__=='__main__':
 v=validate();v.to_csv('validation_results.csv',index=False);print(v.status.value_counts())
