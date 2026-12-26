import streamlit as st
import plotly.express as px
import plotly.graph_objects as go
from engine import *
st.set_page_config(page_title='SWAPEX | Treasury intelligence',layout='wide',page_icon='◈')
st.markdown('''<style>.stApp{background:#111418;color:#E5E9EF} [data-testid=stMetric]{background:#1C2229;border:1px solid #35404c;border-top:3px solid #FFB547;padding:18px;border-radius:6px} h1,h2,h3{letter-spacing:-.04em} .block-container{padding-top:5rem !important;padding-left:2rem;padding-right:2rem;max-width:1500px} [data-testid="stHeader"]{background:#111418} .brand{line-height:1.35;display:flex;align-items:center;gap:14px;margin-bottom:8px} .brand-mark{display:inline-flex;align-items:center;justify-content:center;width:46px;height:46px;border:1px solid #FFB547;border-radius:9px;font-size:29px;letter-spacing:0;flex-shrink:0} .brand-name{font-size:30px;letter-spacing:5px;line-height:1.3} .brand-day{font-size:11px;letter-spacing:2px;color:#84909E} @media(max-width:700px){.block-container{padding-left:1rem;padding-right:1rem}.brand-name{font-size:24px}} .brand{font-size:13px;letter-spacing:5px;color:#FFB547;font-weight:700} .strap{color:#84909E;font-size:13px;letter-spacing:2px} </style>''',unsafe_allow_html=True)
st.markdown('<div class="brand"><span class="brand-mark" aria-hidden="true">⇄</span><span class="brand-name">SWAPEX</span><span class="brand-day">/ DAY 49</span></div><div class="strap">INSTITUTIONAL TREASURY RESEARCH · SYNTHETIC INR · 17 DEC 2026</div>',unsafe_allow_html=True)
view=st.radio('Research workspace',['Command centre','Swap studio','FRA lab','Cap & floor','Swaption lab','Hedge simulator','Risk intelligence','Stress lab','Validation'],horizontal=True,label_visibility='collapsed')
@st.cache_data
def base():return book()
@st.cache_data
def scenario(s,l,v,b):return book(s,l,v,b)
def money(x):return f'₹{x:,.0f}'
def metrics(items):
 for col,(k,v) in zip(st.columns(len(items)),items):col.metric(k,v)
def plot(fig):
 fig.update_layout(template='plotly_dark',paper_bgcolor='#1C2229',plot_bgcolor='#1C2229',font_color='#E5E9EF',colorway=['#FFB547','#72C7E7','#84909E'],margin=dict(l=35,r=25,t=45,b=35));st.plotly_chart(fig,use_container_width=True)
def table(df,name):
 st.dataframe(df,use_container_width=True,hide_index=True);st.download_button('Export '+name,df.to_csv(index=False),name+'.csv','text/csv',key=name)
b,cost,rate,floating=base();debt=read('treasury_debt_master');total=debt.principal_inr.sum()
if view=='Command centre':
 st.title('Treasury command centre');metrics([('Outstanding debt',money(total)),('Annualised interest',money(cost)),('Floating exposure',f'{floating/total:.1%}'),('Derivative PV',money(b.pv.sum()))]);a,z=st.columns([2,1]);
 with a:
  st.subheader('Term structure');ts=[i/4 for i in range(1,121)];curve=Curve();plot(px.line(x=ts,y=[-math.log(curve.df(t))/t*100 for t in ts],labels={'x':'Tenor / years','y':'Zero rate / %'}))
 with z:
  st.subheader('Debt composition');plot(px.pie(debt,values='principal_inr',names='type',hole=.65))
 st.subheader('Derivative exposure');plot(px.bar(b.groupby('type',as_index=False).pv.sum(),x='type',y='pv'));table(debt,'debt_book')
elif view=='Swap studio':
 st.title('Swap pricing studio');d=read('swap_contracts');r=d[d.id==st.selectbox('Load contract',d.id)].iloc[0];a,z=st.columns([1,2]);
 with a:
  n=st.number_input('Notional INR',min_value=1.,value=float(r.notional_inr));start=st.number_input('Start / years',0.,20.,float(r.start_year),.25);end=st.number_input('Maturity / years',.25,30.,float(r.maturity_year),.25);m=st.selectbox('Payments per year',[1,2,4],index=[1,2,4].index(r.frequency));k=st.number_input('Fixed rate %',value=r.fixed_rate*100)/100;sg=1 if st.radio('Direction',['Pay fixed','Receive fixed'],index=0 if r.direction==1 else 1)=='Pay fixed' else -1;am=st.checkbox('Amortising',bool(r.amortising));shock=st.slider('Parallel shock / bp',-300,300,0)
 with z:
  try:
   if abs((end-start)*m-round((end-start)*m))>1e-8 or end<=start:raise ValueError('Select a positive whole number of coupon periods.')
   args=[n,start,end,m,k,sg,am];q=Curve(shock/1e4,shock/1e4).swap(*args);metrics([('Fair value',money(q['pv'])),('Par rate',f"{q['par']:.3%}")]);df=pd.DataFrame(q['rows']);plot(px.bar(df,x='end',y=['fixed','floating'],barmode='group',labels={'value':'Discounted cashflow INR','end':'Payment year'}));table(df,'swap_cashflows')
  except ValueError as e:st.error(str(e))
elif view in ['FRA lab','Cap & floor','Swaption lab']:
 st.title(view);kind={'FRA lab':'fra','Cap & floor':'cap_floor','Swaption lab':'swaption'}[view];d=read(kind+'_contracts');r=d[d.id==st.selectbox('Reference contract',d.id)].iloc[0];a,z=st.columns([1,2]);
 with a:
  n=st.number_input('Notional INR',min_value=1.,value=float(r.notional));t=st.number_input('Expiry / start years',.01,20.,float(r.expiry if kind=='swaption' else r.start));tenor=st.number_input('Underlying tenor years',.25,10.,float(r.end-(r.expiry if kind=='swaption' else r.start)),.25);k=st.number_input('Strike %',value=float(r.strike*100))/100;shock=st.slider('Parallel rate shock / bp',-1000,500,0);model=st.selectbox('Pricing model',['Black','Normal'],index=0 if kind=='fra' or r.model=='Black' else 1) if kind!='fra' else None;v=st.number_input('Volatility (decimal; Normal = absolute rate)',min_value=0.,value=float(r.volatility),format='%.4f') if kind!='fra' else 0
 with z:
  try:
   c=Curve(shock/1e4,shock/1e4);end=t+tenor
   if kind=='swaption':
    if abs(tenor*2-round(tenor*2))>1e-8:raise ValueError('Swaption tenor must be in half-year increments.')
    ann=sum(.5*c.df(t+j*.5) for j in range(1,round(tenor*2)+1));f=(c.df(t)-c.df(end))/ann;scale=n*ann
   else:f=c.forward(t,end);scale=n*tenor*c.df(end)
   if kind=='fra':
    settlement=n*tenor*(f-k);metrics([('Forward',f'{f:.3%}'),('PV',money(scale*(f-k))),('Start settlement',money(settlement/(1+tenor*f)))]);plot(px.line(x=[i/1000 for i in range(-20,151)],y=[scale*(i/1000-k) for i in range(-20,151)],labels={'x':'Forward rate','y':'PV INR'}))
   else:
    call=scale*option(f,k,v,t,model,1);put=scale*option(f,k,v,t,model,-1);metrics([('Forward',f'{f:.3%}'),('Payer / caplet',money(call)),('Receiver / floorlet',money(put))]);xs=[max(.0001,f) * i/20 for i in range(1,61)] if model=='Black' else [f+i*.002 for i in range(-30,31)];plot(px.line(pd.DataFrame({'Forward':xs,'Payer / caplet':[scale*option(x,k,v,t,model,1) for x in xs],'Receiver / floorlet':[scale*option(x,k,v,t,model,-1) for x in xs]}),x='Forward',y=['Payer / caplet','Receiver / floorlet']))
  except ValueError as e:st.error(str(e))
elif view in ['Stress lab','Hedge simulator']:
 st.title('Treasury scenario laboratory' if view=='Stress lab' else 'Hedge effectiveness studio');sc=read('interest_rate_scenarios');r=sc[sc.scenario==st.selectbox('Scenario preset',sc.scenario)].iloc[0];a,z=st.columns([1,2]);
 with a:
  short=st.number_input('Short-end shock bp',value=float(r.short_shift*1e4))/1e4;long=st.number_input('Long-end shock bp',value=float(r.long_shift*1e4))/1e4;vm=st.number_input('Volatility multiplier',min_value=0.,value=float(r.vol_multiplier));basis=st.number_input('Projection basis bp',value=float(r.basis*1e4))/1e4
 with z:
  q,expense,f,fl=scenario(short,long,vm,basis);metrics([('Derivative PV change',money(q.pv.sum()-b.pv.sum())),('Interest change',money(expense-cost))]);st.caption('Negative Black forwards use the source scenario convention: Normal volatility 1% × multiplier.')
  if view=='Stress lab':
   df=q.merge(b,on=['id','type'],suffixes=('_stress','_base'));df['change']=df.pv_stress-df.pv_base;plot(px.bar(df.groupby('type',as_index=False).change.sum(),x='type',y='change'));table(df,'stress_results')
  else:
   ratio=st.slider('Hedge ratio',0.,1.,1.);fixed=st.number_input('Swap fixed rate %',value=6.5)/100;cap=st.number_input('Cap strike %',value=7.)/100;floor=st.number_input('Floor strike %',value=4.5)/100;premium=st.number_input('Annualised hedge premium INR',min_value=0.,value=0.);h=fl*ratio;df=pd.DataFrame({'Strategy':['Unhedged','Swap','Cap','Collar'],'Interest INR':[expense,expense-h*(f-fixed),expense-h*max(f-cap,0)+premium,expense-h*(max(f-cap,0)-max(floor-f,0))+premium]});plot(px.bar(df,x='Strategy',y='Interest INR'));table(df,'hedge_comparison');st.caption('Illustrative one-year funding cost; premium is user-specified, not a calibrated hedge quote.')
elif view=='Risk intelligence':
 st.title('Rate sensitivity');up=scenario(.0001,.0001,1,0)[0];dn=scenario(-.0001,-.0001,1,0)[0];df=b.copy();df['DV01 loss INR']=(dn.pv-up.pv)/2;metrics([('Signed derivative DV01',money(df['DV01 loss INR'].sum())),('Gross absolute DV01',money(df['DV01 loss INR'].abs().sum()))]);plot(px.bar(df.groupby('type',as_index=False)['DV01 loss INR'].sum(),x='type',y='DV01 loss INR'));table(df,'risk_register')
else:
 st.title('Model assurance');df=pd.read_csv(Path(__file__).parent/'validation_results.csv');metrics([('Fixtures',len(df)),('Passed',int((df.status=='PASS').sum())),('Failed',int((df.status=='FAIL').sum()))]);st.caption('Base-model fixtures; not validation of arbitrary user scenarios. Parity and IV fixtures use supplied inputs.');table(df,'validation')
st.divider();st.caption('SWAPEX • Synthetic research only • Reconstructed curve, not TENOR’s exact curve • No live market data or accounting compliance certification.')
