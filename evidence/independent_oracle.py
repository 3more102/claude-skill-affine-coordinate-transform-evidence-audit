"""Independent Decimal-based reference, exact evidence on synthetic 2D coordinates."""
import json, random, subprocess, sys, tempfile
from pathlib import Path
from decimal import Decimal as D, localcontext, ROUND_HALF_EVEN, ROUND_HALF_UP, ROUND_DOWN
from collections import Counter
script=Path(sys.argv[1]).resolve();rng=random.Random(384402)
summary=Counter(); rows=0
modes={"half_even":ROUND_HALF_EVEN,"half_up":ROUND_HALF_UP,"truncate":ROUND_DOWN}
def text(x):
    return format(x.copy_abs() if x==0 else x,"f")
def exact(x):
    n,d=x.as_integer_ratio()
    return {"numerator":n,"denominator":d}
with localcontext() as ctx:
    ctx.prec=80
    for i in range(240):
        kind=i%6; digits=(i//6)%9; mode=list(modes)[(i//6)%3]
        q=D(10)**(-digits)
        def rnd(x):
            return text(x.quantize(q,rounding=modes[mode]))
        def entry(x,c):
            want=rnd(x)
            return {"expected":want,"claimed":c,"present":c is not None,"exact":exact(x),"status":"REVIEW" if c is None else "PASS" if c==want else "FAIL"}
        def number():
            return D(rng.randrange(-999,1000))/D(10**rng.randrange(4))
        m=[[number(),number()],[number(),number()]]
        t=[number(),number()]
        if i%7==0:m[1]=[v*2 for v in m[0]]
        if i%11==0:
            m=[[D(1),D(0)],[D(0),D(1)]]
            t=[D("-0.5"),D("0.5")]
        det=m[0][0]*m[1][1]-m[1][0]*m[0][1]
        dc=rnd(det)
        if kind in (1,5):dc=None
        if kind in (3,4):dc=text(D(rnd(det))+q)
        d={"matrix":[[text(x) for x in row] for row in m],"translation":[text(x) for x in t],"precision":digits,"rounding":mode,"points":[]}
        if dc is not None:d["determinant_claim"]=dc
        de=entry(det,dc); counts=Counter({de["status"]:1}); exp=[]
        for j in range(5):
            src=[number(),number()]
            if j==0 and i%11==0:src=[D(0),D(1)]
            y=[sum((m[k][n]*src[n] for n in range(2)),t[k]) for k in range(2)]
            c=[rnd(v) for v in y]
            if j==1 and kind==3:c=None
            if j==2 and kind in (2,5):c[1]=text(D(rnd(y[1]))+q)
            item={"id":f"P{j}","source":[text(v) for v in src]}
            if c is not None:item["claimed"]=c
            d["points"].append(item)
            entries=[entry(v,None if c is None else c[k]) for k,v in enumerate(y)]
            counts.update(e["status"] for e in entries)
            status="FAIL" if any(e["status"]=="FAIL" for e in entries) else "REVIEW" if c is None else "PASS"
            exp.append({"id":item["id"],"source":[exact(v) for v in src],"coordinates":entries,"status":status})
        status="FAIL" if counts["FAIL"] else "REVIEW" if counts["REVIEW"] else "PASS"
        expected={"status":status,"point_count":5,"precision":digits,"rounding":mode,"matrix":[[exact(v) for v in row] for row in m],"translation":[exact(v) for v in t],"determinant":de,"singular":det==0,"orientation":"singular" if det==0 else "preserving" if det>0 else "reversing","points":exp,"findings":{k:counts[k] for k in ("PASS","FAIL","REVIEW")}}
        with tempfile.TemporaryDirectory() as tmp:
            f=Path(tmp)/"input.json";f.write_text(json.dumps(d))
            a,b=[subprocess.run([sys.executable,str(script),str(f)],capture_output=True,check=False) for _ in range(2)]
            assert (a.returncode,a.stdout,a.stderr)==(b.returncode,b.stdout,b.stderr),(i,a.stderr)
            # Change-one unit may round back under truncate around zero, but expected
            # classification above is based on the actual declared claim.
            assert a.returncode=={"PASS":0,"FAIL":1,"REVIEW":2}[status],(i,a.stdout,a.stderr,status)
            got=json.loads(a.stdout)
            assert got==expected,(i,got,expected)
        summary[status]+=1;rows+=5
print(json.dumps({"cases":240,"repeat_identical":240,"points":rows,"counts":dict(summary),"oracle":"Decimal exact arithmetic + Decimal quantize, full report including determinant and every coordinate"},sort_keys=True,indent=2))
