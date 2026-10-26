import os, sys
for k in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS"): os.environ[k]="1"
from pathlib import Path
ROOT=Path("/Users/vinayakmangal/Everything related to my projects/Dheston"); sys.path.insert(0,str(ROOT)); os.chdir(ROOT)
import numpy as np, pandas as pd, torch
torch.set_num_threads(1)
from dh2.pinn import train as TR, validate as V, data as D
from dh2.pinn2 import evalfull as EF
from dh2.pinn2.model2 import load_surrogate
OUT=ROOT/"results/pinn2/analysis"; OUT.mkdir(exist_ok=True); CK=ROOT/"results/pinn2/checkpoints"
cfg=TR.load_cfg(); dom=TR.get_domain(cfg); EF.set_domain(dom); sets=V.eval_sets(cfg,dom); real=sets["real"]
print({k:(v.shape if hasattr(v,'shape') else v) for k,v in real.items()})
m=V._mask(real); print("scored",m.sum())
names=["m1_hybrid_r3","m1_dann_r3","m1_ann_r3","m1_pinn_new_r3","m1long_hybrid_r3","m1long_dann_r3"]
errs={}
idx,ex,g_bs,v_bs,_=EF._greek_points(sets)
for n in names:
    sur=load_surrogate(CK/f"{n}_s0.pt","cpu")
    u=V.predict_set(sur,real)
    iv=D.implied_vol_unit(np.maximum(D.exact_otm(u,real["x"]),1e-14),real["x"],real["tau"])
    e=100*(iv-real["iv"]); errs[n]=e; print(n,V.summarize(e,m),flush=True)
    x,tau,v1,v2,th=[real[k][idx] for k in("x","tau","v1","v2","theta")]
    g=sur.greeks(np.ones(len(idx)),np.exp(-x),tau,np.ones(len(idx)),th,v1,v2,S=1.0)
    errs[n+"__delta"]=np.abs(g["delta_S"]-ex[:,0])
th=real["theta"]
df=pd.DataFrame({"x":real["x"],"tau":real["tau"],"v1":real["v1"],"v2":real["v2"],"u_otm":real["u_otm"],"day":real["day"],
 "sig1":th[:,2],"sig2":th[:,6],"rho1":th[:,3],"rho2":th[:,7],"kappa1":th[:,0]})[m].reset_index(drop=True)
for n in names: df["e_"+n]=np.abs(errs[n][m])
def q(s,b): return pd.qcut(s,b,duplicates="drop")
buckets={"tau":pd.cut(df.tau*365,[0,7,14,30,60,120,200,1e9]),"x":pd.cut(df.x,[-1,-0.15,-0.08,-0.03,0,0.03,0.08,0.15,1]),
 "v1":q(df.v1,5),"v2":q(df.v2,5),"sigma1":q(df.sig1,4),"sigma2":q(df.sig2,4),"rho1":q(df.rho1,4),"rho2":q(df.rho2,4),"price_otm":q(df.u_otm,6)}
rows=[]
for bn,b in buckets.items():
    for lab,g in df.groupby(b,observed=True):
        r={"dim":bn,"bucket":str(lab),"n":len(g)}
        for n in names:
            r[n+"_mean"]=g["e_"+n].mean(); r[n+"_p95"]=g["e_"+n].quantile(.95); r[n+"_share"]=g["e_"+n].sum()/df["e_"+n].sum()
        r["hyb_minus_dann"]=r["m1_hybrid_r3_mean"]-r["m1_dann_r3_mean"]
        rows.append(r)
T=pd.DataFrame(rows); T.to_csv(OUT/"breakdown.csv",index=False)
pd.set_option("display.width",250); pd.set_option("display.max_rows",200)
print(T[["dim","bucket","n"]+[c for c in T if c.endswith("_mean") and c.startswith(("m1_h","m1_d","m1_a","m1_p"))]+["m1_hybrid_r3_share","m1_dann_r3_share"]].round(3).to_string())
for n in ("m1_hybrid_r3","m1_dann_r3"):
    thr=df["e_"+n].quantile(.99); w=df[df["e_"+n]>=thr]
    print("\nWORST1%",n,"thr",thr,"share of err",w["e_"+n].sum()/df["e_"+n].sum(),"ndays",w.day.nunique())
    c=["tau","x","v1","v2","u_otm","sig1","sig2","rho1","rho2","kappa1"]
    print(pd.DataFrame({"worst":w[c].median(),"all":df[c].median()}).round(4))
    w.to_csv(OUT/f"worst1pct_{n}.csv",index=False)
rows=[]
for n in names:
    s=df.groupby("day")["e_"+n].agg(["sum","mean","size"]).sort_values("sum",ascending=False)
    cs=s["sum"].cumsum()/s["sum"].sum(); nd=len(s)
    print(n,"ndays",nd,"top5% days share",cs.iloc[int(.05*nd)-1],"top10 days",cs.iloc[9],"max daymean",s["mean"].max())
    rows.append({"model":n,"ndays":nd,"top5pct_days_share":cs.iloc[int(.05*nd)-1],"top10_days_share":cs.iloc[9],"daymean_p50":s["mean"].median(),"daymean_p95":s["mean"].quantile(.95),"daymean_max":s["mean"].max()})
pd.DataFrame(rows).to_csv(OUT/"by_day_concentration.csv",index=False)
s=df.groupby("day").agg(n=("x","size"),hyb=("e_m1_hybrid_r3","mean"),dann=("e_m1_dann_r3","mean"),sig1=("sig1","first"),sig2=("sig2","first"),rho1=("rho1","first"),rho2=("rho2","first"),v1=("v1","first"),v2=("v2","first")).sort_values("hyb",ascending=False)
s.to_csv(OUT/"by_day.csv"); print(s.head(8).round(3)); print("corr day-mean hyb err:\n",s.corr()["hyb"].round(2))
d=df["e_m1_hybrid_r3"]-df["e_m1_dann_r3"]
print("hybrid better share",(d<0).mean(),"mean diff",d.mean())
x=real["x"][idx]; tau=real["tau"][idx]
G=pd.DataFrame({"x":x,"tau_d":tau*365})
for n in names: G["d_"+n]=errs[n+"__delta"]
G["mon"]=pd.cut(G.x,[-1,-0.08,-0.02,0.02,0.08,1]); G["mat"]=pd.cut(G.tau_d,[0,14,45,120,1e9])
G.to_csv(OUT/"delta_points.csv",index=False)
gm=[]
for a in("mon","mat"):
    t=G.groupby(a,observed=True)[[c for c in G if c.startswith("d_")]].mean(); t.insert(0,"n",G.groupby(a,observed=True).size()); t.insert(0,"dim",a); gm.append(t.reset_index().rename(columns={a:"bucket"}))
GM=pd.concat(gm); GM["bucket"]=GM["bucket"].astype(str); GM.to_csv(OUT/"delta_breakdown.csv",index=False); print(GM.round(4).to_string())
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
fig,ax=plt.subplots(1,3,figsize=(16,4.5))
cols={"m1_hybrid_r3":"tab:blue","m1_dann_r3":"tab:orange","m1_ann_r3":"tab:gray","m1_pinn_new_r3":"tab:green"}
for a,dim in zip(ax,("tau","x","price_otm")):
    t=T[T.dim==dim]
    for n,c in cols.items(): a.plot(range(len(t)),t[n+"_mean"],"o-",c=c,label=n)
    a.set_xticks(range(len(t))); a.set_xticklabels(t.bucket,rotation=40,ha="right",fontsize=7); a.set_title("mean IV error (vol pts) by "+dim); a.set_yscale("log")
ax[0].legend(fontsize=7); plt.tight_layout(); plt.savefig(OUT/"fig1_error_by_bucket.png",dpi=130); plt.close()
fig,ax=plt.subplots(1,2,figsize=(12,4.5))
h=ax[0].hexbin(df.x,df.tau*365,C=df.e_m1_hybrid_r3,reduce_C_function=np.mean,gridsize=30,cmap="viridis",norm=matplotlib.colors.LogNorm()); plt.colorbar(h,ax=ax[0]); ax[0].set_xlabel("x=log(F/K)"); ax[0].set_ylabel("days"); ax[0].set_title("hybrid mean |IV err|")
h=ax[1].hexbin(df.x,df.tau*365,C=df.e_m1_hybrid_r3-df.e_m1_dann_r3,reduce_C_function=np.mean,gridsize=30,cmap="coolwarm",vmin=-.05,vmax=.05); plt.colorbar(h,ax=ax[1]); ax[1].set_title("hybrid minus dann (blue=hybrid better)"); ax[1].set_xlabel("x")
plt.tight_layout(); plt.savefig(OUT/"fig2_heatmap.png",dpi=130); plt.close()
fig,ax=plt.subplots(1,2,figsize=(12,4.5))
s2=df.groupby("day")["e_m1_hybrid_r3"].sum().sort_values(ascending=False); ax[0].plot(np.arange(len(s2))/len(s2),s2.cumsum()/s2.sum()); ax[0].plot([0,1],[0,1],"k:"); ax[0].set_title("cumulative error share by day (hybrid)"); ax[0].set_xlabel("fraction of days")
gg=GM[GM.dim=="mon"]
for n,c in cols.items(): ax[1].plot(gg.bucket,gg["d_"+n],"o-",c=c,label=n)
ax[1].set_title("mean |delta error| by moneyness (336 pts)"); ax[1].legend(fontsize=7); ax[1].set_yscale("log")
plt.tight_layout(); plt.savefig(OUT/"fig3_days_delta.png",dpi=130)
