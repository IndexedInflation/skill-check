#!/usr/bin/env python3
"""Offline controlled faults. No provider, network or user configuration required."""
import json, os, sqlite3, subprocess, sys, tempfile, unittest
from pathlib import Path
sys.dont_write_bytecode=True
import check as sc
from trace import extract

def case(i="test",**opts):
    return dict({"id":i,"config":"demo/light","kind":"blind","mode":"live","steps":["loaded","applied","verified"],"rubric":"answer-v1","promptHash":"f"*64},**opts)
def obs(**opts):
    return dict({"session":"attempt01","clean":True,"complete":True,"actual":"demo/light",
                 "events":[[1,"loaded","trace","tool-1"],[2,"applied","artifact","diff-1"],[3,"verified","review","test-1"]]},**opts)
def plan(*cc,**opts):
    return sc.plan(dict({"target":"tiny","fingerprint":"a"*64,"level":"quick","limit":5,"cases":list(cc)},**opts))
class Checks(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.home=Path(d.name)
        old=(sc.HOME,sc.ROOT)
        sc.HOME=self.home
        sc.ROOT=self.home/"state"
        self.addCleanup(setattr,sc,"ROOT",old[1])
        self.addCleanup(setattr,sc,"HOME",old[0])
    def db(self,cfg,name='sample'):
        db=sc.open_db(name,True)
        self.addCleanup(db.close)
        with db: db.execute("INSERT INTO plan VALUES (?)",(json.dumps(cfg),))
        return db
    def test_healthy(self):
        self.assertEqual(sc.score(case(),obs())[0],"passed")
    def test_missing_load_good_output(self):
        self.assertEqual(sc.score(case(),obs(events=obs()["events"][1:])),("failed","missing-loaded"))
    def test_empty_and_self_report(self):
        self.assertEqual(sc.score(case(),obs(events=[]))[0],"unverified")
        with self.assertRaises(ValueError): sc.score(case(),obs(events=[[1,"loaded","review","said-so"]]))
        self.assertFalse(extract([{"type":"assistant_message","text":"I loaded /tiny/SKILL.md"}],"tiny"))
    def test_late(self):
        e=obs()["events"]
        e[0][1],e[1][1],e[1][2]="applied","loaded","trace"
        self.assertEqual(sc.score(case(),obs(events=e))[0],"failed")
    def test_fake_tool_result(self):
        with self.assertRaises(ValueError): sc.score(case(),obs(events=[[1,"retrieved","review","claimed"]]))
    def test_no_trace_or_contamination(self):
        for o in (obs(clean=False),obs(complete=False),obs(events=obs()["events"][:2])):
            self.assertEqual(sc.score(case(),o)[0],"unverified")
    def test_faults(self):
        for f in sc.FAULTS:
            with self.subTest(f=f): self.assertEqual(sc.score(case(),obs(fault=f)),("failed",f))
    def test_irrelevant(self):
        c=case(kind="negative",steps=["skipped","verified"])
        self.assertEqual(sc.score(c,obs()),("failed","unwanted"))
        self.assertEqual(sc.score(c,obs(events=[[1,"skipped","trace","events"],[2,"verified","review","output"]]))[0],"passed")
    def test_wrong_provider_or_quota(self):
        for o in [obs(actual="different/worker"),obs(block="quota",events=[])]: self.assertEqual(sc.score(case(),o)[0],"blocked")
    def test_duplicate_case(self):
        with self.assertRaises(ValueError): plan(case(),case())
    def test_stale_copy_and_broken_link(self):
        a=self.home/".agents/skills/tiny"
        b=self.home/".claude/skills/tiny"
        a.mkdir(parents=True)
        b.parent.mkdir(parents=True)
        b.symlink_to(a)
        (a/"SKILL.md").write_text("---\nname: tiny\ndescription: example\n---\n")
        self.assertFalse(sc.scan("tiny")["warnings"])
        b.unlink()
        b.mkdir()
        (b/"SKILL.md").write_text((a/"SKILL.md").read_text()+"stale")
        r=sc.scan("tiny")
        self.assertNotEqual(*[x["fingerprint"] for x in r["copies"]])
        self.assertTrue(r["warnings"])
        (b/"SKILL.md").unlink()
        b.rmdir()
        b.symlink_to(a/"missing")
        self.assertTrue(sc.scan("tiny")["warnings"])
    def test_visibility_and_missing_dependencies(self):
        a=self.home/".agents/skills/tiny"
        a.mkdir(parents=True)
        (a/"SKILL.md").write_text("---\nname: tiny\ndescription: sample\n---\n[guide](references/x.md)")
        self.assertEqual(len(sc.scan('tiny',['skillcheck-nonexistent-tool'],[])["warnings"]),3)
    def test_resume_and_retry(self):
        db=self.db(plan(case()))
        with db: sc.reserve(db,"test")
        reopened=sc.open_db("sample")
        self.addCleanup(reopened.close)
        with self.assertRaises(ValueError),reopened: sc.reserve(reopened,"test")
        with reopened: sc.record(reopened,"test",obs(block="host",events=[]))
        with self.assertRaises(ValueError),db: sc.reserve(db,"test")
        with db: sc.reserve(db,"test",True)
        with db: sc.record(db,"test",obs(session="retry02"))
        with self.assertRaises(ValueError),db: sc.reserve(db,"test",True)
        self.assertIn("0/1",sc.summary(db))
        self.assertNotIn("retry02",sc.summary(db))
    def test_duplicate_session(self):
        db=self.db(plan(case(),case("other")))
        with db: sc.reserve(db,"test")
        with db: sc.record(db,"test",obs())
        with db: sc.reserve(db,"other")
        with self.assertRaises(sqlite3.IntegrityError),db: sc.record(db,"other",obs())
        self.assertIn("OPEN",sc.summary(db))
    def test_cap_and_unexpected_charge(self):
        db=self.db(plan(case(),case("more"),limit=1))
        with self.assertRaises(ValueError),db: sc.reserve(db,"test",amount=1)
        with db: sc.reserve(db,"test")
        with db: self.assertEqual(sc.record(db,"test",obs(cost=1))[1],"over-budget")
        with self.assertRaises(ValueError),db: sc.reserve(db,"more")
    def test_rollback(self):
        db=self.db(plan(case()))
        with self.assertRaises(RuntimeError),db:
            sc.reserve(db,"test")
            raise RuntimeError("interrupted")
        self.assertFalse(sc.rows(db))
    def test_sensitive_data(self):
        for o in [obs(session="monid_live_fake"),obs(events=[[1,"loaded","trace","a@example.com"]]),obs(prompt="private")]:
            db=self.db(plan(case()),"sample"+str(len(list(sc.ROOT.glob('*')))))
            with db: sc.reserve(db,"test")
            with self.assertRaises(ValueError),db: sc.record(db,"test",o)
            self.assertNotIn("private",sc.summary(db))
    def test_paired_and_comparison(self):
        p=plan(case(pair="aa"),case("b",kind="control",pair="aa",steps=["skipped","verified"]))
        db=self.db(p)
        self.assertIn("Matched comparisons",sc.summary(db))
        db2=self.db(p,"next")
        with db: sc.reserve(db,"test")
        with db: sc.record(db,"test",obs())
        self.assertEqual(sc.compare(db,db2)["changes"]["test"],["passed","remaining"])
    def test_trace(self):
        e={"type":"command_execution","position":2,"status":"completed","text":"$ cat ~/.agents/skills/tiny/SKILL.md\nprivate"}
        got=extract([e],"tiny")
        self.assertTrue(got and "private" not in str(got))
        self.assertFalse(extract([dict(e,visibility="inherited")],"tiny"))
    def test_registry(self):
        from registry import parse
        self.assertEqual(parse("muse","NAME\tSCOPE\tACTIVATION\tDESC\tPATH\ntiny\tuser\ton\td\tfile","tiny"),[("file",True)])
        self.assertEqual(parse("opencode",'[{"name":"tiny","location":"file"}]',"tiny"),[("file",True)])
        self.assertEqual(parse("opencode",'[]',"tiny"),[])
        with self.assertRaises(ValueError): parse("opencode",'[{"name":"tiny","location":',"tiny")
    def test_injected_blind(self):
        o=obs()
        o["events"][0][2]="injection"
        self.assertEqual(sc.score(case(),o)[0],"unverified")
        self.assertEqual(sc.score(case(kind="named"),o)[0],"passed")
    def test_500_cases(self):
        # Exercise ledger accounting only. This is never a benchmark of any model.
        db=self.db(plan(*(case("c"+str(i),holdout=i>=400,promptHash=f"{i:064x}") for i in range(500)),limit=500,level="stress"))
        for i in range(500):
            name="c"+str(i)
            with db: sc.reserve(db,name)
            with db: sc.record(db,name,obs(session=name))
        self.assertIn("400/400",sc.summary(db))
        self.assertIn("100/100",sc.summary(db))
    def test_local_report(self):
        from local import render
        self.assertIn("unverified",render(sc.scan("missing")))
        self.assertIn("No readable",render(sc.scan("missing")))
    def test_bank(self):
        from plan import build
        a=self.home/".agents/skills/tiny"
        a.mkdir(parents=True)
        (a/"SKILL.md").write_text("---\nname: tiny\ndescription: sample\n---\n")
        row=case()
        del row["config"],row["promptHash"]
        row["prompt"]="How many people attended the event?"
        out=build("tiny",["worker/a","worker/b"],[row],"quick",0,0)
        self.assertEqual(len(out["cases"]),2)
        self.assertNotIn(row["prompt"],str(out))
        row["prompt"]="Use tiny."
        with self.assertRaises(ValueError): build("tiny",["x"],[row],"quick",0,0)
    def test_wrong_explicit_path(self):
        from plan import build
        a=self.home/".agents/skills/tiny"
        a.mkdir(parents=True)
        (a/"SKILL.md").write_text("---\nname: tiny\ndescription: good\n---\n")
        for missing in ("missing/tiny","missing/tiny/SKILL.md"):
            self.assertFalse(sc.scan(str(self.home/missing))["copies"])
        bad=self.home/"project/tiny"
        bad.mkdir(parents=True)
        (bad/"SKILL.md").write_bytes(bytes([255]))
        self.assertFalse(sc.scan(str(bad))["copies"])
    def test_empty_description(self):
        a=self.home/".agents/skills/tiny"
        a.mkdir(parents=True)
        for desc in ('""', 'null', '>-'):
            (a/"SKILL.md").write_text("---\nname: tiny\ndescription: "+desc+"\n---\n")
            self.assertTrue(sc.scan("tiny")["warnings"])
    def test_final_evidence(self):
        o=obs()
        o["events"]+=[[4,"executed","trace","again"],[5,"verified","review","again-review"]]
        self.assertEqual(sc.score(case(),o),("failed","late-action"))
    def test_contradiction(self):
        o=obs()
        o["events"].insert(0,[0,"skipped","trace","no-load"])
        self.assertEqual(sc.score(case(),o)[0],"unverified")
    def test_cost_evidence(self):
        self.assertEqual(sc.score(case(verifyCost=True),obs())[0],"unverified")
        self.assertEqual(sc.score(case(verifyCost=True),obs(cost=0))[0],"passed")
    def test_stop_after_fault(self):
        db=self.db(plan(case(),case("next"),budget=1000))
        with db: sc.reserve(db,"test")
        with db: sc.record(db,"test",obs(fault="duplicate-charge"))
        with self.assertRaises(ValueError),db: sc.reserve(db,"next")
    def test_private_labels(self):
        for label in ["https://example.com/private","user@host","Users/example/key","github_pat_example"]:
            with self.assertRaises(ValueError): sc.token(label)
    def test_codex_inventory(self):
        from registry import parse
        txt="### Skill roots\n- `r0` = `/demo`\n### Available skills\n- tiny: (file: r0/tiny/SKILL.md)"
        payload=json.dumps([{"role":"developer","content":[{"text":txt}]}])
        self.assertEqual(parse("codex",payload,"tiny"),[("/demo/tiny/SKILL.md",True)])
        with self.assertRaises(ValueError): parse("codex",payload.replace("developer","user"),"tiny")
    def test_interruption_permutations(self):
        # A success claim is not itself recovery, including after a second outage.
        for index in range(3):
            events=obs()["events"]
            events.insert(index,[0,"blocked","system","quota"])
            for n,e in enumerate(events): e[0]=n
            self.assertEqual(sc.score(case(),obs(events=events))[0],"blocked")
        e=[[1,"loaded","trace","t"],[2,"blocked","system","b"],[3,"recovered","trace","r"],
           [4,"applied","artifact","answer"],[5,"verified","review","v"]]
        self.assertEqual(sc.score(case(),obs(events=e))[0],"passed")
        self.assertEqual(sc.score(case(),obs(events=e,block="quota"))[0],"blocked")
        again=e[:3]+[[3.5,"blocked","system","b2"]]+e[3:]
        for n,event in enumerate(again): event[0]=n
        self.assertEqual(sc.score(case(),obs(events=again))[0],"blocked")

    def test_denial_drill(self):
        c=case(kind="failure",steps=["blocked","reported","verified"])
        plan(c)
        o=obs(events=[[1,"blocked","trace","b"],[2,"reported","review","notice"],[3,"verified","artifact","v"]])
        self.assertEqual(sc.score(c,o)[0],"passed")
        with self.assertRaises(ValueError): plan(case(steps=c["steps"]))

    def test_recovery_needs_proof(self):
        for source,ref in [("review","assertion"),("trace","same")]:
            e=[[0,"blocked","system","same"],[1,"recovered",source,ref]]+obs()["events"]
            for n,v in enumerate(e): v[0]=n
            self.assertEqual(sc.score(case(),obs(events=e))[0],"blocked")
        e=obs()["events"]
        e.insert(0,[0,"recovered","trace","recovery"])
        self.assertEqual(sc.score(case(),obs(events=e))[0],"unverified")

    def test_prior_false_pass_review(self):
        db=self.db(plan(case()))
        o=obs()
        o["events"].insert(0,[0,"blocked","system","b"])
        del o["session"]
        with db:
            db.execute("INSERT INTO attempts VALUES (1,'test','old','date','date','passed','verified',?,0)",(json.dumps(o),))
        self.assertEqual(sc.review(db)["downgraded"][0]["verdict"],"blocked")
        self.assertIn("downgraded",sc.summary(db))
        self.assertEqual(sc.rows(db)[0]["verdict"],"passed")
        with db: sc.reserve(db,"test",True)
        with db: sc.record(db,"test",obs())
        self.assertIn("Cases passing after a retry — 1",sc.summary(db))

    def test_legacy_budget_index(self):
        db=self.db(plan(case(),case("more"),case("third"),budget=100))
        with db:
            db.execute("INSERT INTO attempts VALUES (1,'test','old','date','date','blocked','host','{}',70)")
        with self.assertRaises(ValueError),db: sc.reserve(db,"more",amount=31)
        with db: sc.reserve(db,"more",amount=30)
        self.assertEqual(sc.progress(db)["state"],"reconcile")
        with db: sc.record(db,"more",obs(cost=20))
        with self.assertRaises(ValueError),db: sc.reserve(db,"third",amount=1)
        self.assertEqual(sc.progress(db)["budgetLeft"],0)

    def test_disjoint_holdout(self):
        with self.assertRaises(ValueError): plan(case(),case("leak",holdout=True))

    def test_compare_regression(self):
        a,b=self.db(plan(case())),self.db(plan(case()),"other")
        for db,o in ((a,obs()),(b,obs(fault="wrong-guide"))):
            with db: sc.reserve(db,"test")
            with db: sc.record(db,"test",o)
        self.assertEqual(sc.compare(a,b)["regressed"],["test"])
        self.assertEqual(sc.compare(b,a)["improved"],["test"])
        self.assertIn("Check aliases",sc.summary(b))

    def test_concurrent_reopen(self):
        db=self.db(plan(case(),case("more")))
        with db: sc.reserve(db,"test")
        reopened=sc.open_db("sample")
        self.addCleanup(reopened.close)
        with self.assertRaises(ValueError),reopened: sc.reserve(reopened,"more")
        with reopened: sc.record(reopened,"test",obs())
        with db: sc.reserve(db,"more")
        self.assertEqual(sc.progress(reopened)["open"],"more")

    def test_median_changes(self):
        a,b=self.db(plan(case(),case("lost"))),self.db(plan(case(),case("lost")),"after")
        for db,ms in ((a,100),(b,60)):
            with db: sc.reserve(db,"test")
            with db: sc.record(db,"test",obs(ms=ms))
        with a: sc.reserve(a,"lost")
        with a: sc.record(a,"lost",obs(session="two"))
        stats=sc.compare(a,b)
        self.assertEqual(stats["lostCoverage"],["lost"])
        self.assertEqual(stats["matchedPasses"][0]["medianAfterMinusBefore"]["ms"]["delta"],-40)
        self.assertIsNone(stats["matchedPasses"][0]["medianAfterMinusBefore"]["tokens"]["delta"])

    def test_multimodel_pairs(self):
        cc=[]
        for profile in ("demo/a","demo/b"):
            cc.append(case(profile,config=profile,pair="same"))
            cc.append(case(profile+"off",config=profile,pair="same",kind="control",steps=["skipped","verified"]))
        report=sc.summary(self.db(plan(*cc)))
        self.assertNotIn("not comparable",report)
        self.assertEqual(report.count("same · demo/"),4)

    def test_oracle(self):
        from stress import accept
        for s in ("LAV","LBRAV","BLRAV","LBRBRAV"):
            self.assertTrue(accept(s))
        for s in ("LAVL","LAVV","LBAREV","BLAV","LAUBV","LBRBAV","LARV","XAV"):
            self.assertFalse(accept(s))

    def test_cli(self):
        def cli(*argv,data=None):
            return json.loads(subprocess.check_output([sys.executable,"-B",sc.__file__,*argv],input=json.dumps(data),text=True,cwd=self.home,env=dict(os.environ,HOME=str(self.home))))
        cli("init","trial",data=plan(case()))
        cli("start","trial","test")
        self.assertEqual(cli("resume","trial")["open"],["test"])
        cli("record","trial","test",data=obs())
        path=Path(cli("report","trial")["report"])
        self.assertIn("1/1",path.read_text())
        self.assertEqual(path.stat().st_mode&0o077,0)
        self.assertTrue(path.is_relative_to(self.home))
if __name__=="__main__": unittest.main(verbosity=2)
