"""Controlled history, batch and false-promotion regressions. No live models."""
import json
import datetime
import sqlite3
import tempfile
import unittest
from pathlib import Path
import check
import history
import optimize
import plan
import reads


class Optimization(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.addCleanup(setattr,check,"ROOT",check.ROOT)
        check.ROOT = Path(tmp.name)/"state"
        folder = Path(tmp.name)/"demo"
        folder.mkdir()
        (folder/"SKILL.md").write_text("---\nname: demo\ndescription: Do something useful\n---\n# Demo")
        self.prompt = "Can we practise the next lesson?"
        self.at = "2024-05-01T12:00:00Z"
        raw = dict(id="one", at=self.at, prompt=self.prompt, mode="historical", kind="blind",
                   steps=["loaded","applied","verified"], rubric="review")
        self.cfg = plan.build(str(folder),["test/model"],[raw],"quick",0,0)
        self.c = self.cfg["cases"][0]
        self.db = check.open_db("history",True)
        self.addCleanup(self.db.close)
        with self.db:
            self.db.execute("INSERT INTO plan VALUES (?)",(json.dumps(self.cfg),))
        self.m = dict(session="chat",at=self.at,target="demo",config=self.c["config"],status="visible",
                      source="request-inventory",ref="archived-event",entry=self.c["entry"],promptHash=self.c["promptHash"])
        self.obs = dict(session="chat",actual="test/model",clean=True,complete=True,
                        events=[[1,"verified","review","answer"]])

    def item(self, records=None, **updates):
        return history.join(self.cfg, dict(inventories=[self.m] if records is None else records,
            chats=[dict(id=self.c["id"],at=self.at,prompt=self.prompt,observation=dict(self.obs,**updates))]))[0]

    def test_request_snapshot(self):
        folder = check.ROOT.parent/"demo"
        request = dict(self.m, prompt=self.prompt, visible={"demo":str(folder/"SKILL.md")})
        with self.assertRaises(ValueError): history.snapshot(str(folder),request)
        request["at"]=datetime.datetime.now(datetime.timezone.utc).isoformat().replace("+00:00","Z")
        record = history.snapshot(str(folder),request)
        self.assertEqual(record["entry"],self.c["entry"])
        self.assertNotIn("prompt",record)
        self.assertNotIn("visible",record)
        with self.assertRaises(ValueError): history.snapshot(str(folder),dict(request,visible={}))

    def test_absent_unavailable_ambiguous(self):
        for records in ([],[self.m,self.m],*[ [dict(self.m,**change)] for change in
                (dict(status="absent"),dict(status="disabled"),dict(status="hidden"),dict(status="unknown"),
                 dict(session="other"),dict(at="2025-02-02T00:00:00Z"),dict(entry=None),dict(entry="0"*64),
                 dict(target="other"),dict(promptHash="1"*64),dict(config="another"))]):
            o = self.item(records)["observation"]
            self.assertEqual(check.score(self.c,o)[0],"unverified")
            self.assertEqual(reads.classify(self.c,o),"unknown")
            negative = dict(self.c,kind="negative",steps=["skipped","verified"])
            self.assertEqual(check.score(negative,dict(o,events=[[1,"skipped","trace","one"],[2,"verified","review","two"]]))[0],"unverified")

    def test_reject_untrusted_proofs(self):
        for edit in (dict(source="current-install"),dict(entry="oops"),dict(ref="")):
            with self.assertRaises(ValueError):
                check.score(self.c,self.item([dict(self.m,**edit)])["observation"])
        self.assertEqual(check.score(self.c,self.item([],fault="private-data")["observation"]),("failed","private-data"))
        self.assertEqual(check.score(self.c,self.item(events=[[1,"verified","fixture","f"]])["observation"])[0],"unverified")

    def test_genuine_miss_and_draft(self):
        with self.db:
            check.import_history(self.db,[self.item()])
        evidence = history.analyse(self.db)
        self.assertEqual(evidence["counts"],dict(miss=1))
        self.assertIn("|0/1|1|",check.summary(self.db))
        self.assertNotIn(self.prompt,check.rows(self.db)[0]["evidence"])
        args = ("demo","Tutor.",evidence,{"p1-one":"practise a lesson"},"one-off questions")
        self.assertEqual(len(optimize.draft(self.c["entry"],*args)),2)
        with self.assertRaises(ValueError): optimize.draft("b"*64,*args)
        with self.assertRaises(ValueError): optimize.draft(self.c["entry"],"demo","Manual-only",*args[2:])
        with self.assertRaises(ValueError): optimize.draft(self.c["entry"],"demo","Tutor.",evidence,{"x":"y"},"z")

    def test_archive_verified_read_survives_replay(self):
        item = self.item(events=[[1,"loaded","trace","read"],[2,"applied","artifact","work"],[3,"verified","review","answer"]])
        with self.db:
            check.reserve(self.db,self.c["id"])
        with self.db:
            check.record(self.db,self.c["id"],item["observation"])
        self.assertEqual(history.analyse(self.db)["counts"],{"read":1})
        self.assertEqual(check.review(self.db)["downgraded"],[])
        with self.db:
            self.db.execute("UPDATE attempts SET session='unrelated'")
        self.assertEqual(check.review(self.db)["downgraded"][0]["reason"],"unmatched-inventory")

    def test_legacy_miss_excluded(self):
        with self.db:
            self.db.execute("INSERT INTO attempts(id,session,finished,verdict,reason,evidence,reserved) VALUES(?,?,?,?,?,?,0)",
                (self.c["id"],"old","yes","failed","missing-loaded",json.dumps(self.obs)))
        self.assertEqual(history.analyse(self.db)["misses"],{})
        self.assertIn("unknown-inventory",check.summary(self.db))
        self.assertEqual(check.rows(self.db)[0]["verdict"],"failed")

    def test_import_atomic(self):
        for items in ([self.item(cost=1)],[self.item(),self.item()],[self.item(fault="unapproved-action")]):
            with self.assertRaises(ValueError), self.db:
                check.import_history(self.db,items)
            self.assertFalse(check.rows(self.db))

    def spec(self):
        return dict(model="unit",variants=["New description","Other description"],others={"unrelated":"Other"},
            cases=[dict(prompt="question "+str(i),family="topic "+str(i),use=i%2==0,
                        set="tune" if i<4 else "test") for i in range(18)])

    def exercise(self, *, gain=7, regression=False, false=False, grouped=False):
        spec = self.spec()
        if grouped:
            for c in spec["cases"][4:]: c["family"]="same"
        pack,key=optimize.prepare(spec,"demo","Original","a"*64)
        self.assertNotIn("use", pack)
        self.assertNotIn("cases",pack)
        answers={}
        for code,cat in key["catalogs"].items():
            chars=[]
            for prompt in pack["requests"]:
                i=int(prompt.split()[-1])
                chosen = i%2==0 and (i==0 or i>=4+2*gain)
                if cat["index"]==1:
                    chosen = (i%2==0 and not (regression and i==16)) or (false and i==5)
                chars.append(cat["correct"] if chosen else "-")
            answers[code]="".join(chars)
        return key,dict(trial=pack["trial"],answers=answers)

    def test_significance(self):
        self.assertEqual(optimize.evaluate(*self.exercise(gain=5))["selected"],1)
        for kw in [dict(gain=4),dict(grouped=True),dict(false=True),dict(gain=6,regression=True)]:
            self.assertEqual(optimize.evaluate(*self.exercise(**kw))["selected"],0)

    def test_malformed_batch(self):
        key,response=self.exercise()
        with self.assertRaises(ValueError): optimize.evaluate(key,dict(response,trial="wrong"))
        code=next(iter(response["answers"]))
        for bad in ("-","Z"*18):
            response["answers"][code]=bad
            with self.assertRaises(ValueError): optimize.evaluate(key,response)
        del response["answers"][code]
        with self.assertRaises(ValueError): optimize.evaluate(key,response)

    def test_disjoint_prompts(self):
        for edit in (dict(family="topic 0"),dict(prompt=" QUESTION 0!"),dict(prompt="use demo now")):
            spec=self.spec()
            spec["cases"][-1].update(edit)
            with self.assertRaises(ValueError): optimize.prepare(spec,"demo","Old","a"*64)
        with self.assertRaises(ValueError):
            optimize.prepare(self.spec(),"demo","Old","a"*64,{check.digest("question 1")})

    def test_description_parsing(self):
        self.assertEqual(optimize.description("---\ndescription: >-\n  first\n  second\nother: value\n---\n"),"first second")
        with self.assertRaises(ValueError): optimize.description("---\nname: demo\n---\n")


if __name__=="__main__":
    unittest.main()
