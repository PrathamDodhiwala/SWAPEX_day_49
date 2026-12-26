import reference as r
import math,csv,json
from pathlib import Path
from artifact_tool import Workbook,SpreadsheetFile
from docx import Document
P=Path(__file__).parent
D=r.D; F=r.forward
# Preserve reference engine, add treasury portfolio and scenario calculations.
debt=[['id','principal_inr','type','margin_or_fixed_rate','maturity_year','annual_amortisation_inr']]
for i in range(1,31):
 n=2e6+i*100000; typ=['fixed','floating','amortising'][i%3]; debt.append([f'D{i:03}',n,typ,.075 if typ=='fixed' else .012,2+i%8,n/(2+i%8) if typ=='amortising' else 0])
r.write('treasury_debt_master',debt)
sc=[['scenario','short_shift','long_shift','vol_multiplier','basis'] ,['base',0,0,1,0],['up100',.01,.01,1,0],['down100',-.01,-.01,1,0],['steepen',-.005,.01,1,0],['flatten',.01,-.005,1,0],['short',.02,0,1,0],['long',0,.02,1,0],['vol_up',0,0,1.5,0],['vol_down',0,0,.5,0],['basis',0,0,1,.005],['negative',-.09,-.09,1,0],['combined',.02,.01,1.5,.005]]
r.write('interest_rate_scenarios',sc)
# Actual portfolio: all debt and derivatives, long FRA/caplet/payer swaption; swaps signed as specified.
port=[['id','type','quantity']]+[[x[0],'debt',1] for x in debt[1:]]+[[x[0],typ,1] for typ,table in [('swap',r.S),('fra',r.F),('caplet',r.O),('payer_swaption',r.W)] for x in table[1:]];r.write('treasury_portfolio',port)
r.write('volatility_assumptions',[['id','model','volatility']]+[[x[0],x[7],x[6]] for x in r.O[1:]]+[[x[0],x[8],x[7]] for x in r.W[1:]])
def calc(sh,lo,vm,bs):
 def df(t):return D(t)*math.exp(-t*(sh+(lo-sh)*min(t/10,1)))
 def fw(a,b):return (df(a)/df(b)-1)/(b-a)+bs
 vals={}
 for id,n,a,b,m,k,sg,am in r.S[1:]:
  periods=round((b-a)*m);vals[id]=sum(sg*n*(1-j/periods if am else 1)*(fw(a+j/m,a+(j+1)/m)-k)/m*df(a+(j+1)/m) for j in range(periods))
 for id,n,a,b,k,*_ in r.F[1:]:vals[id]=n*(b-a)*(fw(a,b)-k)*df(b)
 for id,n,a,b,k,f,v,model,*_ in r.O[1:]:
  f=fw(a,b); model2=model if model!='Black' or f>0 else 'Normal';vol=v*vm if model2==model else .01*vm;vals[id]=n*(b-a)*df(b)*r.option(f,k,vol,a,model2,1)
 for id,n,a,b,k,f,ann,v,model,*_ in r.W[1:]:
  ann=sum(.5*df(a+j*.5) for j in range(1,11));f=sum(.5*df(a+j*.5)*fw(a+(j-1)*.5,a+j*.5) for j in range(1,11))/ann;model2=model if model!='Black' or f>0 else 'Normal';vol=v*vm if model2==model else .01*vm;vals[id]=n*ann*r.option(f,k,vol,a,model2,1)
 cost=sum(n*(k if typ=='fixed' else fw(0,1)+k) for _,n,typ,k,_,_ in debt[1:]);return vals,cost,fw(0,1)
base,cost,rate=calc(0,0,1,0);total=sum(x[1] for x in debt[1:]);floating=sum(x[1] for x in debt[1:] if x[2]!='fixed')
stress=[['scenario','derivative_pv_inr','change_pv_inr','annualised_debt_interest_inr','change_interest_inr','benchmark_rate']];hedge=[['scenario','unhedged_interest','swap_hedged','cap_hedged','collar_hedged','half_swap_hedged']];fund=[['id','principal','annualised_interest','funding_rate']]+[[id,n,n*(k if typ=='fixed' else rate+k),k if typ=='fixed' else rate+k] for id,n,typ,k,_,_ in debt[1:]]
for name,sh,lo,vm,bs in sc[1:]:
 v,c,f=calc(sh,lo,vm,bs);stress.append([name,sum(v.values()),sum(v.values())-sum(base.values()),c,c-cost,f]);hedge.append([name,c,c-floating*(f-.065),c-floating*max(f-.07,0),c-floating*(max(f-.07,0)-max(.045-f,0)),c-.5*floating*(f-.065)])
r.write('expected_stress_results',stress);r.write('expected_hedging_results',hedge);r.write('expected_funding_costs',fund)
r.write('hedging_strategies',[['strategy','notional','fixed_or_cap','floor','premium_included'],['swap',floating,.065,0,False],['cap',floating,.07,0,False],['collar',floating,.07,.045,False],['half_swap',floating/2,.065,0,False]])
up=calc(.0001,.0001,1,0)[0];dn=calc(-.0001,-.0001,1,0)[0];su=calc(.0001,0,1,0)[0];sd=calc(-.0001,0,1,0)[0];lu=calc(0,.0001,1,0)[0];ld=calc(0,-.0001,1,0)[0];vu=calc(0,0,1.01,0)[0];vd=calc(0,0,.99,0)[0]
g=[['id','dv01_loss_inr','short_key_dv01','long_key_dv01','vega_per_1pct_relative_vol']]+[[id,(dn[id]-up[id])/2,(sd[id]-su[id])/2,(ld[id]-lu[id])/2,(vu[id]-vd[id])/2] for id in base];r.write('expected_derivative_greeks',g);r.write('expected_portfolio_dv01',[['scope','dv01_loss_inr','short_key_dv01','long_key_dv01'],['derivatives',*[sum(x[j] for x in g[1:]) for j in (1,2,3)]]])
# Add exact input context to parity fixtures; leave app fields empty.
for x in r.V[1:]:x[-1]=''
for x in stress[1:]:r.test({'scenario':x[0]},'derivative portfolio PV',x[1],.01);r.V[-1][-1]=''
r.write('validation_cases',r.V)
assert abs(sum(x[2] for x in fund[1:])-cost)<1e-6
assert abs(stress[1][2])<1e-8
for x in r.R[1:]:assert abs(x[3]-(x[2]/(x[1]/next(s[5] for s in r.S[1:] if s[0]==x[0]))))<1e-10
# workbook tables
files={p.stem:list(csv.reader(p.open())) for p in P.glob('*.csv')}
def typed(x):
 if x=='':return None
 try:return float(x) if '.' in x or 'e' in x.lower() else int(x)
 except:return x
def table(name):return [[typed(x) for x in row] for row in files[name]]
def sheet(w,name,rows):
 s=w.worksheets.add(name);n=len(rows);m=len(rows[0]);s.get_range_by_indexes(0,0,n,m).values=rows;s.get_range_by_indexes(0,0,1,m).format={'fill':'#183A4A','font':{'bold':True,'color':'#FFFFFF'},'row_height':28};s.get_range_by_indexes(0,0,n,m).format.column_width=23;s.freeze_panes.freeze_rows(1);return s
w=Workbook.create();sheet(w,'Executive Summary',[['Metric','Value'],['Debt principal',total],['Annualised interest',cost],['Weighted funding rate',cost/total],['Derivative PV',sum(base.values())],['Status','Synthetic reference; app pending']]);sheet(w,'Financial Assumptions',[['Parameter','Value'],['Valuation date','2026-12-17'],['Currency','INR'],['Curve','Synthetic reconstruction'],['Accrual','Regular year fractions'],['Sign','Positive derivative asset']]);mapping=[('Treasury Debt Master','treasury_debt_master'),('Discount Curve','discount_curve'),('Projection Curve','projection_curve'),('Swap Contract Master','swap_contracts'),('Fixed Leg Cashflows','swap_cashflow_schedules'),('Floating Leg Cashflows','swap_cashflow_schedules'),('Par Swap Rates','expected_swap_prices'),('Swap Valuation','expected_swap_prices'),('Forward-Starting Swaps','expected_swap_prices'),('Amortising Swaps','expected_swap_prices'),('FRA Valuation','expected_fra_prices'),('Caplet Pricing','expected_cap_floor_prices'),('Floorlet Pricing','expected_cap_floor_prices'),('Interest Rate Caps','expected_cap_floor_prices'),('Interest Rate Floors','expected_cap_floor_prices'),('Interest Rate Collars','expected_cap_floor_prices'),('Black-76 Model','expected_cap_floor_prices'),('Bachelier Model','expected_cap_floor_prices'),('Payer Swaptions','expected_swaption_prices'),('Receiver Swaptions','expected_swaption_prices'),('Implied Volatility','volatility_assumptions'),('Derivative Greeks','expected_derivative_greeks'),('Portfolio DV01','expected_portfolio_dv01'),('Key Rate Exposure','expected_derivative_greeks'),('Funding Cost Analysis','expected_funding_costs'),('Hedge Sizing','hedging_strategies'),('Hedging Effectiveness','expected_hedging_results'),('Treasury Stress Testing','expected_stress_results')]
for name,key in mapping:
 rows=table(key);s=sheet(w,name,rows)
 if name in ['Fixed Leg Cashflows','Floating Leg Cashflows']:
  # live floating PV from notional, accrual, forward, DF
  s.get_range(f'I2:I{len(rows)}').formulas=[[f'=D{i}*E{i}*F{i}*G{i}'] for i in range(2,len(rows)+1)]
 if name=='FRA Valuation':s.get_range(f'H2:H{len(rows)}').formulas=[[f'=B{i}*(D{i}-C{i})*(F{i}-E{i})'] for i in range(2,len(rows)+1)]
 if name=='Funding Cost Analysis':s.get_range(f'C2:C{len(rows)}').formulas=[[f'=B{i}*D{i}'] for i in range(2,len(rows)+1)]
sheet(w,'Hedge Accounting Examples',[['Illustration','Debit','Credit','INR'],['Effective cash flow hedge gain','Derivative asset','OCI',90],['Ineffective gain','Derivative asset','P&L',10],['Reclassification when interest affects P&L','OCI','Interest expense',90]])
sheet(w,'Validation and Reconciliation',[['Check','Result'],['Funding sum','Reconciled'],['Base stress','Zero change'],['Application tests','Pending'],['Static snapshots','All other sheets unless formula cells']]);SpreadsheetFile.export_xlsx(w).save(str(P/'financial_model.xlsx'))
w=Workbook.create();sheet(w,'Validation Cases',table('validation_cases'));SpreadsheetFile.export_xlsx(w).save(str(P/'financial_validation.xlsx'))
w=Workbook.create();sheet(w,'Dictionary',[['File','Field','Type','Convention']]+[[k,h,'numeric or text','INR for monetary values; decimal for rates; years for times; blank means pending/null'] for k,rows in files.items() for h in rows[0]]);SpreadsheetFile.export_xlsx(w).save(str(P/'data_dictionary.xlsx'))
print(total,cost,len(files),len(r.V)-1)
