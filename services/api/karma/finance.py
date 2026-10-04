"""Deterministic period-based metrics. Same currency/unit and period per series."""
import math

def finite(values):
    if not all(isinstance(x,(int,float)) and math.isfinite(x) for x in values):raise ValueError('Inputs must be finite numbers')
def npv(rate,cashflows):
    finite([rate,*cashflows])
    if rate<=-1 or len(cashflows)<2:raise ValueError('Rate must exceed -100%; at least two cash flows required')
    return {'result':sum(c/(1+rate)**t for t,c in enumerate(cashflows)),'formula':'sum(CF[t] / (1+r)^t), t=0..n','inputs':{'period_discount_rate':rate,'cashflows':cashflows},'assumptions':['Regular equally spaced periods','First cash flow occurs at t=0','Consistent currency and units']}
def dscr(cash_available,debt_service):
    finite([cash_available,debt_service])
    if debt_service<=0:raise ValueError('Positive debt service required')
    return {'result':cash_available/debt_service,'formula':'CFADS / debt service','inputs':{'cfads':cash_available,'debt_service':debt_service},'assumptions':['Inputs cover the same period','Debt service includes interest and principal']}
def irr(cashflows):
    finite(cashflows)
    signs=[1 if x>0 else -1 for x in cashflows if x!=0]
    if len(signs)<2 or signs[0]!=-1 or sum(a!=b for a,b in zip(signs,signs[1:]))!=1:raise ValueError('IRR requires conventional cash flows with one sign change; multiple-root cases need specialist review')
    lo,hi=-.9999,1.
    while npv(hi,cashflows)['result']>0 and hi<1e6:hi*=2
    if npv(lo,cashflows)['result']*npv(hi,cashflows)['result']>0:raise ValueError('No root in the supported interval')
    for _ in range(200):
        mid=(lo+hi)/2
        if npv(mid,cashflows)['result']>0:lo=mid
        else:hi=mid
    return {'result':(lo+hi)/2,'formula':'r such that NPV(r)=0','inputs':{'cashflows':cashflows},'assumptions':['Regular equally spaced periods','Conventional cash flows only','Result is per period, not necessarily annual']}
