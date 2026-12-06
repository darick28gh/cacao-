import math, json, statistics as st
import numpy as np
D = [("TD1",.95,19.78,12.68,7.42,"VN"),("TD2",1.00,18.73,11.03,7.85,"VN"),("TD3",1.13,21.02,12.79,7.54,"VN"),("TD5",1.05,20.13,12.48,6.77,"VN"),
     ("TD6",.98,21.98,12.90,7.10,"VN"),("TD10",1.33,25.05,13.53,7.60,"VN"),("TD12",1.13,24.05,13.83,7.44,"VN"),("TD13",.96,20.31,13.88,8.00,"VN"),
     ("TD14",1.16,25.76,13.12,7.18,"VN"),("Trinitario",1.44,23.8,13.5,9.6,"VE"),("Mexico",1.1296,21.54,12.65,7.34,"MX")]
def vol(L,W,T): return math.pi/6*L*W*T/1000          # mm3 -> cm3 (dividir entre 1000)
rows=[]
for n,m,L,W,T,s in D:
    rows.append(dict(n=n,m=m,L=L,W=W,T=T,s=s,r=T/W,k=m/vol(L,W,T)))
print("fuente  id  m  L  W  T  T/W  k=m/V")
for x in rows: print(f"{x['s']} {x['n']:10s} {x['m']:.4f} {x['L']:.2f} {x['W']:.2f} {x['T']:.2f}  {x['r']:.3f}  {x['k']:.3f}")
r=np.array([x["r"] for x in rows]); k=np.array([x["k"] for x in rows])
print("T/W media %.3f sd %.3f CV %.1f%% | k media %.3f sd %.3f CV %.1f%%"%(r.mean(),r.std(ddof=1),100*r.std(ddof=1)/r.mean(),k.mean(),k.std(ddof=1),100*k.std(ddof=1)/k.mean()))
rho=np.corrcoef(r,k)[0,1]; print("corr(T/W, k) = %.3f ; cov = %.5f"%(rho,np.cov(r,k)[0,1]))
# combinación: error relativo del peso ~ dk/k + dr/r  (peso ∝ k·r·L·W²)
cvk=k.std(ddof=1)/k.mean(); cvr=r.std(ddof=1)/r.mean()
print("combinado indep: %.3f ; con corr observada: %.3f"%(math.hypot(cvk,cvr), math.sqrt(cvk**2+cvr**2+2*rho*cvk*cvr)))
# LOO por iteración
def estima(sub, x):
    rr=np.mean([y["r"] for y in sub]); kk=np.mean([y["k"] for y in sub])
    return kk*vol(x["L"],x["W"],rr*x["W"])
loo=[]
for i,x in enumerate(rows):
    sub=[y for j,y in enumerate(rows) if j!=i]
    e=estima(sub,x); loo.append(dict(id=x["n"],real=x["m"],est=e,err=100*(e/x["m"]-1),r=np.mean([y["r"] for y in sub]),k=np.mean([y["k"] for y in sub])))
print("\nLOO por iteración:")
for q in loo: print(f"{q['id']:10s} T/W={q['r']:.3f} k={q['k']:.3f} est={q['est']:.3f} real={q['real']:.3f} err={q['err']:+.1f} %")
E=np.array([q["err"] for q in loo]); mape=np.mean(np.abs(E)); rmse=math.sqrt(np.mean(E**2)); bias=E.mean()
print("sesgo %+.1f %% | MAPE %.1f %% | RMSE %.1f %% | sd %.1f | min %+.1f max %+.1f"%(bias,mape,rmse,E.std(ddof=1),E.min(),E.max()))
# error en gramos
Eg=np.array([q["est"]-q["real"] for q in loo]); print("RMSE g %.3f ; MAE g %.3f"%(math.sqrt(np.mean(Eg**2)),np.mean(np.abs(Eg))))
# dejar una FUENTE fuera
print("\nLeave-one-source-out:")
res_src={}
for s in ("VN","VE","MX"):
    sub=[y for y in rows if y["s"]!=s]; ee=[100*(estima(sub,x)/x["m"]-1) for x in rows if x["s"]==s]
    res_src[s]=ee; print(s,"n=%d"%len(ee),"errores %",[round(e,1) for e in ee],"MAPE %.1f"%np.mean(np.abs(ee)))
allsrc=np.concatenate([res_src[s] for s in res_src]); print("todas: MAPE %.1f RMSE %.1f sesgo %+.1f"%(np.mean(np.abs(allsrc)),math.sqrt(np.mean(allsrc**2)),allsrc.mean()))
# solo Vietnam LOO (9)
ev=[q["err"] for q,x in zip(loo,rows) if x["s"]=="VN"]; print("LOO solo Vietnam: MAPE %.1f RMSE %.1f"%(np.mean(np.abs(ev)),math.sqrt(np.mean(np.square(ev)))))
# bootstrap por fuente (3 conglomerados) no es viable; IC de MAPE por bootstrap simple de las 11 iteraciones
rng=np.random.default_rng(2026); bs=[np.mean(np.abs(rng.choice(E,len(E)))) for _ in range(5000)]
print("IC95 bootstrap MAPE (11 iteraciones, 5000 remuestras, semilla 2026): %.1f - %.1f"%(np.percentile(bs,2.5),np.percentile(bs,97.5)))
# granos por 100 g: propagacion (Monte Carlo) con error relativo de masa N(0, 16%)
sdm=rmse/100; xs=100/(1.0*np.exp(rng.normal(0,sdm,200000)))
print("granos/100 g: para peso medio 1.39 g -> %.0f ; percentiles 2.5-97.5 de 100/(m(1+e)) con e~N(0,%.2f): %.0f-%.0f ; aproximacion lineal 100/(m(1±%.2f)): %.0f-%.0f"%(100/1.39,sdm,np.percentile(100/1.39*1/np.exp(rng.normal(0,sdm,200000)),2.5),np.percentile(100/1.39*1/np.exp(rng.normal(0,sdm,200000)),97.5),sdm,100/(1.39*(1+sdm)),100/(1.39*(1-sdm))))
json.dump(dict(rows=rows,loo=loo,bias=bias,mape=mape,rmse=rmse,sd=float(E.std(ddof=1)),rho=float(rho),cvk=float(cvk),cvr=float(cvr),src={s:[float(e) for e in v] for s,v in res_src.items()}),open("peso_11.json","w"),indent=1,default=float)
