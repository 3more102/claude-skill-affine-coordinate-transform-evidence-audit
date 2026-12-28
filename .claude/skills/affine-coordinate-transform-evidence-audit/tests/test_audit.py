"""Synthetic independent Decimal/rational oracle, CLI and file guards."""
import copy
import importlib.util
import json
import os
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest
from decimal import Decimal, ROUND_HALF_EVEN, ROUND_HALF_UP, ROUND_DOWN, localcontext
from fractions import Fraction
from unittest.mock import patch

SKILL=Path(__file__).resolve().parents[1]
CLI=SKILL/"scripts/audit.py"
spec=importlib.util.spec_from_file_location("audit_affine",CLI)
audit=importlib.util.module_from_spec(spec);spec.loader.exec_module(audit)
BASE=json.loads((SKILL/"examples/complete.json").read_text())
ROUND={"half_even":ROUND_HALF_EVEN,"half_up":ROUND_HALF_UP,"truncate":ROUND_DOWN}


def reference(d):
    """Independent base-10 exact products at precision far exceeding input bound."""
    with localcontext() as ctx:
        ctx.prec=100
        M=[[Decimal(x) for x in row] for row in d["matrix"]]
        t=list(map(Decimal,d["translation"]))
        vals=[]
        for p in d["points"]:
            x,y=map(Decimal,p["source"])
            vals.append([sum([M[i][0]*x,M[i][1]*y,t[i]]) for i in range(2)])
        determinant=M[0][0]*M[1][1]-M[0][1]*M[1][0]
    return M,t,vals,determinant


def rational(v):
    f=Fraction(v)
    return {"numerator":f.numerator,"denominator":f.denominator}


def formatted(v,precision,mode):
    with localcontext() as ctx:
        ctx.prec=100
        q=Decimal(v).quantize(Decimal(1).scaleb(-precision),rounding=ROUND[mode])
    return format(abs(q) if q==0 else q,"f")


class AuditTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.file=Path(self.temp.name)/"input.json"

    def invoke(self,value=None,raw=None,path=None):
        p=path or self.file
        if raw is not None:self.file.write_bytes(raw)
        elif value is not None:self.file.write_text(json.dumps(value),encoding="utf-8")
        r=subprocess.run([sys.executable,str(CLI),str(p)],capture_output=True,timeout=5)
        self.assertEqual(r.stderr,b"")
        return r.returncode,json.loads(r.stdout),r.stdout

    def invalid(self,**args):
        code,res,_=self.invoke(**args)
        self.assertEqual(code,3)
        self.assertEqual(res,{"status":"INVALID","error":"invalid, unreadable, or changed input"})

    def test_examples(self):
        for name,code in [("complete",0),("contradicted",1),("incomplete",2)]:
            rc,res,raw=self.invoke(path=SKILL/"examples"/(name+".json"))
            self.assertEqual(rc,code)
            self.assertEqual(raw,(SKILL/"examples"/(name+".report.json")).read_bytes())

    def test_seeded_oracle(self):
        rng=random.Random(381703)
        def dec():
            n=rng.randint(-999999999999,999999999999)
            scale=rng.randrange(3,10)
            return format(Decimal(n).scaleb(-scale),"f")
        for i in range(108):
            m=[[dec(),dec()],[dec(),dec()]]
            if i%9==0:m[1]=m[0][:]
            if i%9==1:m=[["-0.000000001","0"],["0","1"]]
            d={"matrix":m,"translation":[dec(),dec()],
               "precision":i%9,"rounding":("half_even","half_up","truncate")[(i//9)%3],
               "points":[{"id":"点 "+str(j),"source":[dec(),dec()]} for j in range(1+i%8)]}
            M,t,vals,det=reference(d)
            digits,mode=d["precision"],d["rounding"]
            fmt=lambda v:formatted(v,digits,mode)
            for p,v in zip(d["points"],vals):p["claimed"]=[fmt(x) for x in v]
            d["determinant_claim"]=fmt(det)
            if i%3==1:
                d["points"][-1].pop("claimed");d.pop("determinant_claim")
            elif i%3==2:
                expected=fmt(vals[0][0])
                new=Decimal(expected)+Decimal(1).scaleb(-digits)
                d["points"][0]["claimed"][0]=fmt(new)
                d.pop("determinant_claim")
            code,r,raw=self.invoke(d)
            self.assertEqual(self.invoke(d)[2],raw)
            self.assertEqual(code,(0,2,1)[i%3])
            self.assertEqual(r["matrix"],[[rational(x) for x in row] for row in M])
            self.assertEqual(r["translation"],[rational(x) for x in t])
            self.assertEqual(r["singular"],det==0)
            self.assertEqual(r["orientation"],"singular" if det==0 else "preserving" if det>0 else "reversing")
            findings={"PASS":0,"FAIL":0,"REVIEW":0}
            def entry(v,claim):
                expected=fmt(v)
                status="REVIEW" if claim is None else "PASS" if expected==claim else "FAIL"
                findings[status]+=1
                return {"expected":expected,"claimed":claim,"present":claim is not None,"status":status,"exact":rational(v)}
            self.assertEqual(r["determinant"],entry(det,d.get("determinant_claim")))
            for p,v,row in zip(d["points"],vals,r["points"]):
                self.assertEqual(row["id"],p["id"])
                self.assertEqual(row["source"],[rational(Decimal(s)) for s in p["source"]])
                want=[entry(x,y) for x,y in zip(v,p.get("claimed",[None,None]))]
                self.assertEqual(row["coordinates"],want)
                self.assertEqual(row["status"],"FAIL" if any(x["status"]=="FAIL" for x in want) else "REVIEW" if "claimed" not in p else "PASS")
            self.assertEqual(r["findings"],findings)

    def test_signed_rounding_lattice(self):
        for n in range(-31,32):
            for d in (1,2,4,5,8,10,16,20,25,40,100):
                for digits in range(9):
                    for mode in ROUND:
                        f=Fraction(n,d)
                        self.assertEqual(audit.rounded(f,digits,mode),formatted(Decimal(n)/Decimal(d),digits,mode))

    def test_scale_cancellation_and_bounds(self):
        d={"matrix":[["999999999.999999999","-999999999.999999998"],["999999999.999999998","-999999999.999999997"]],
           "translation":["-999999999.999999999","999999999.999999999"],
           "precision":8,"rounding":"half_even",
           "points":[{"id":"same","source":["999999999.999999999","999999999.999999999"]},
                     {"id":"opposite","source":["999999999.999999999","-999999999.999999999"]}]}
        M,t,v,det=reference(d)
        code,r,_=self.invoke(d)
        self.assertEqual(code,2)
        self.assertEqual(r["determinant"]["exact"],rational(det))
        self.assertEqual(r["determinant"]["expected"],"0.00000000")
        self.assertEqual(r["orientation"],"preserving")
        for row,expected in zip(r["points"],v):
            self.assertEqual([x["exact"] for x in row["coordinates"]],[rational(x) for x in expected])
        d["determinant_claim"]="0.00000000"
        for p,val in zip(d["points"],v):p["claimed"]=[formatted(x,8,"half_even") for x in val]
        self.assertEqual(self.invoke(d)[0],0)

    def test_singular_not_invalid(self):
        d=copy.deepcopy(BASE);d["matrix"]=[["0","0"],["0","0"]]
        for p in d["points"]:p["claimed"]=["3.00","-1.00"]
        d["determinant_claim"]="0.00"
        code,r,_=self.invoke(d)
        self.assertEqual(code,0);self.assertTrue(r["singular"])

    def test_point_limit_and_complete_finding_counts(self):
        d={"matrix":[["1","0"],["0","1"]],"translation":["0","0"],"precision":0,
           "rounding":"truncate","determinant_claim":"1",
           "points":[{"id":str(i),"source":[str(i),str(-i)],
                      "claimed":[str(i),str(-i)]} for i in range(2000)]}
        code,r,_=self.invoke(d)
        self.assertEqual(code,0)
        self.assertEqual(r["point_count"],2000)
        self.assertEqual(r["findings"],{"PASS":4001,"FAIL":0,"REVIEW":0})
        d["points"].append({"id":"extra","source":["0","0"]})
        self.invalid(value=d)

    def test_invalid_raw(self):
        for raw in (b"[]",b"{",b"{}",b"\xff",b'{"matrix":[],"matrix":[]}',b'{"x":NaN}',b'{"x":Infinity}',b'{"x":0.1}',b'{"x":9999999999999999999}',b"["*2000+b"]"*2000,b" "*(512*1024+1)):
            with self.subTest(raw=raw[:20]):self.invalid(raw=raw)

    def test_bad_schema(self):
        cases=[("matrix",[]),("matrix",[[1,0],[0,1]]),("matrix",[["1","2"],["3"]]),
               ("translation",["1","2","3"]),("precision",True),("precision",9),("precision",2.0),
               ("rounding","floor"),("determinant_claim",None),("determinant_claim","2.8"),
               ("determinant_claim","+2.88"),("determinant_claim","02.88"),("determinant_claim","-0.00"),
               ("determinant_claim","1"*21+".00"),("points",[]),("points",None),("extra",False)]
        for key,val in cases:
            d=copy.deepcopy(BASE);d[key]=val;self.invalid(value=d)
        for bad in ("+1","-0","-0.000000000","01","1e2"," 1","1.","١","1"*10,"1."+"1"*10,None,False):
            d=copy.deepcopy(BASE);d["points"][0]["source"][0]=bad;self.invalid(value=d)
        for bad in ("","\ud800","a\n","a"*81,True):
            d=copy.deepcopy(BASE);d["points"][0]["id"]=bad;self.invalid(value=d)
        d=copy.deepcopy(BASE);d["points"][1]["id"]=d["points"][0]["id"];self.invalid(value=d)
        for bad in ([None,"1.00"],["1"],"1.00",None):
            d=copy.deepcopy(BASE);d["points"][1]["claimed"]=bad;self.invalid(value=d)

    def test_missing_required(self):
        for field in ("matrix","translation","precision","rounding","points"):
            d=copy.deepcopy(BASE);d.pop(field);self.invalid(value=d)

    def test_file_types(self):
        self.file.write_text(json.dumps(BASE))
        link=self.file.with_name("link");link.symlink_to(self.file)
        fifo=self.file.with_name("fifo");os.mkfifo(fifo)
        for path in (link,fifo,self.file.parent,self.file.with_name("absent")):
            self.invalid(path=path)

    def test_change_after_open(self):
        self.file.write_text(json.dumps(BASE))
        original=os.open
        def changed(path,*args,**kwargs):
            fd=original(path,*args,**kwargs);self.file.write_text("{}");return fd
        with patch.object(audit.os,"open",side_effect=changed):
            with self.assertRaises(audit.Invalid):audit.read_stable(self.file)

    def test_change_during_read(self):
        self.file.write_text(json.dumps(BASE))
        original=os.read
        def changed(fd,n):
            data=original(fd,n);self.file.write_text(json.dumps(BASE)+" ");return data
        with patch.object(audit.os,"read",side_effect=changed):
            with self.assertRaises(audit.Invalid):audit.read_stable(self.file)

    def test_replacement(self):
        self.file.write_text(json.dumps(BASE))
        other=self.file.with_name("replacement");other.write_text(json.dumps(BASE))
        original=os.read;done=False
        def changed(fd,n):
            nonlocal done
            data=original(fd,n)
            if not done:
                done=True;os.replace(other,self.file)
            return data
        with patch.object(audit.os,"read",side_effect=changed):
            with self.assertRaises(audit.Invalid):audit.read_stable(self.file)

    def test_length_guard(self):
        self.file.write_text(json.dumps(BASE))
        with patch.object(audit.os,"read",return_value=b""):
            with self.assertRaises(audit.Invalid):audit.read_stable(self.file)


if __name__=="__main__":
    unittest.main()
