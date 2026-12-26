import math,csv,json
from pathlib import Path
from statistics import NormalDist
from scipy.optimize import brentq
P=Path(__file__).parent
N=NormalDist().cdf
D=lambda t,s=0:math.exp(-(.068-.015*math.exp(-t/1.8)+s)*t)
def forward(a,b,s=0,basis=0):return (D(a,s)/D(b,s)-1)/(b-a)+basis
def option(f,k,v,t,model,sign):
 if t<0 or v<0 or (model=='Black' and min(f,k)<=0):raise ValueError('invalid option inputs')
 x=v*math.sqrt(t)
 if not x:return max(sign*(f-k),0)
 if model=='Black':
  d=math.log(f/k)/x+x/2;return sign*(f*N(sign*d)-k*N(sign*(d-x)))
 d=(f-k)/x;return sign*(f-k)*N(sign*d)+x*math.exp(-d*d/2)/math.sqrt(2*math.pi)
def write(name,rows):
 with (P/(name+'.csv')).open('w',newline='') as f:
  w=csv.writer(f);w.writerows(rows)
curve=[['years','discount_factor','continuous_zero_rate','source']]+[[i/2,D(i/2),.068-.015*math.exp(-i/2/1.8),'synthetic reconstruction'] for i in range(61)]
write('discount_curve',curve);write('projection_curve',curve)
S=[['id','notional_inr','start_year','maturity_year','frequency','fixed_rate','direction','amortising']]; C=[['id','start','end','notional','accrual','forward','discount','fixed_pv','floating_pv']]; R=[['id','fixed_pv','floating_pv','par_rate','value_inr','dv01_loss_inr']]; V=[['test_id','inputs','formula','expected','absolute_tolerance','expected_error','application_actual','application_pass']]
def test(inp,formula,val,tol=1e-6):V.append([f'T{len(V):04}',json.dumps(inp),formula,val,tol,'','','pending'])
def swap(n,a,b,m,k,sign,am,s=0,basis=0):
 periods=round((b-a)*m); rows=[]
 for j in range(periods):
  u=a+j/m;t=u+1/m;nn=n*(1-j/periods) if am else n;f=forward(u,t,s,basis);df=D(t,s);rows.append([u,t,nn,1/m,f,df,nn*k/m*df,nn*f/m*df])
 fixed=sum(x[6] for x in rows);floating=sum(x[7] for x in rows);ann=sum(x[2]*x[3]*x[5] for x in rows);return fixed,floating,floating/ann,sign*(floating-fixed),rows
for i in range(1,61):
 id=f'S{i:03}';n=1e6+i*50000;a=(i%3)*.5;b=a+1+i%10;m=[1,2,4][i%3];k=.055+i%9*.004;sign=1 if i%2 else -1;am=i%4==0;args=(n,a,b,m,k,sign,am);S.append([id,*args]);x,y,p,z,rows=swap(*args);dv=(swap(*args,s=-.0001)[3]-swap(*args,s=.0001)[3])/2;R.append([id,x,y,p,z,dv]);C.extend([[id,*r] for r in rows]);
 for label,val in [('fixed PV',x),('floating PV',y),('par rate',p),('signed PV',z),('DV01',dv)]:test(args,label,val)
write('swap_contracts',S);write('swap_cashflow_schedules',C);write('expected_swap_prices',R)
F=[['id','notional','start','end','strike','forward','start_settlement','end_settlement','pv']]; O=[['id','notional','start','end','strike','forward','volatility','model','caplet_pv','floorlet_pv']]; W=[['id','notional','expiry','end','strike','forward_swap','annuity','volatility','model','payer_pv','receiver_pv']]
for i in range(1,21):
 n=2e6;a=i/4;b=a+.5;k=.065;f=forward(a,b);end=n*.5*(f-k);F.append([f'F{i:03}',n,a,b,k,f,end/(1+.5*f),end,end*D(b)]);model='Black' if i%2 else 'Normal';v=.2 if model=='Black' else .01;scale=n*.5*D(b);c=scale*option(f,k,v,a,model,1);p=scale*option(f,k,v,a,model,-1);O.append([f'O{i:03}',n,a,b,k,f,v,model,c,p]);ann=sum(.5*D(a+j*.5) for j in range(1,11));fs=(D(a)-D(a+5))/ann;w=n*ann;W.append([f'W{i:03}',n,a,a+5,k,fs,ann,v,model,w*option(fs,k,v,a,model,1),w*option(fs,k,v,a,model,-1)]);test([f,k,v,a,model],'cap-floor parity',scale*(f-k));test([fs,k,v,a,model],'swaption parity',w*(fs-k));test([f,k,v,a,model],'implied volatility',brentq(lambda q:option(f,k,q,a,model,1)-c/scale,1e-8,2))
for name,rows in [('fra',F),('cap_floor',O),('swaption',W)]:write(name+'_contracts',rows);write('expected_'+name+'_prices',rows)
write('validation_cases',V)
