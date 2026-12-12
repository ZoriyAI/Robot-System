"""Run three identical, automatically scored coding and operations tasks against a local llama.cpp server."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import sqlite3
from time import monotonic
from urllib.request import Request, urlopen


SYSTEM = "Solve the task carefully. Return only the requested JSON object, without a Markdown fence or explanation."

PROMPTS = {
    "queue_sql": """Write a robust SQLite query for an internal deployment report. The only table is events(seq INTEGER PRIMARY KEY, request TEXT, attempt INTEGER, project TEXT, workflow TEXT, state TEXT, elapsed_ms INTEGER). A request's authoritative event is the one with greatest attempt, then greatest seq within that attempt. A previous attempt can log a higher seq after the newest attempt's events. Use project, workflow, state, and elapsed_ms from the authoritative event only. Include only authoritative state 'succeeded' and workflow 'model' or 'training', and only projects with at least two such requests. Return exactly three columns named project, ok, ms, where ok is request count and ms is total elapsed_ms. Sort by ms descending and project ascending. Return {"sql":"one read-only SQLite SELECT or WITH query"}. The query will run against withheld databases containing overlapping sequence orders, exclusions and ties.""",
    "memory_schedule": """Schedule these product jobs using two workers and 16 GiB of RAM. A job occupies one worker and its RAM from start (inclusive) to finish (exclusive). At an event time apply all completions and arrivals first. Repeatedly start the highest-priority eligible job that fits, ties by ascending ID. A job is eligible when it has arrived and all dependencies have finished. If a higher-priority eligible job cannot fit, a lower-priority eligible job that fits may start. Jobs are nonpreemptive. Each row is [id, arrival, runtime, GiB, priority, dependencies].
[["A",0,4,8,50,[]],["B",0,3,6,60,[]],["C",1,3,11,90,[]],["D",2,2,4,70,[]],["E",0,2,5,80,["B"]],["F",1,2,8,75,["A","E"]],["G",0,1,6,95,["C"]],["H",6,2,3,100,["D","F"]]]
Return {"schedule":[[id,start,end],...],"peak_gib":integer,"completed_at":integer,"started_while_higher_priority_eligible_job_did_not_fit":[id,...]}. Keep actual start order for jobs beginning at the same time.""",
    "incident_readback": """An operator sent four redacted Robot-System records. Assess the four failures without confusing an earlier stage with the final outcome.
A Studio: POST write returned 202. Robot X logged "save uncertain; restart to check disk". Console later reopened the same disk and found ticket 8, the attempted note. UI screenshot: draft stayed editable. Select "unknown_at_submit" or "confirmed_at_submit" for a_initial, and "present" or "absent" for a_reopen.
B Ubuntu startup: firmware ok, guest ready in 118.4 seconds, HTTP and MCP reached the camera. The camera result was 640x480. Reference expected 800x600. Guest shut down cleanly. Select the result "boot_timeout", "contract_mismatch", or "pass" for b_final.
C OpenCode: provider status HTTP 200, a read tool opened calc.py, no edit result, no test command, 510-second wall deadline. Select "completed", "provider_unreachable", or "read_only_incomplete" for c_final.
D Model Server: engine budget 23 GiB. At 32768 tokens F16 estimated 24.15, Q8 estimated 22.74. With F16 19456 estimated 22.93 and 20480 estimated 23.02. Select the largest reported F16 context that fits and whether 32768 with Q8 fits the estimate. Treat estimates as estimates and disk readback as observed.
Return exactly {"a_initial":string,"a_reopen":string,"b_final":string,"c_final":string,"d_max_f16":integer,"d_q8_fits":boolean}.""",
}

SCHEDULE = {
    "schedule": [["B",0,3],["A",0,4],["E",3,5],["C",4,7],["D",5,7],["G",7,8],["F",7,9],["H",9,11]],
    "peak_gib":16,
    "completed_at":11,
    "started_while_higher_priority_eligible_job_did_not_fit":["E","D"],
}
INCIDENTS = {"a_initial":"unknown_at_submit","a_reopen":"present","b_final":"contract_mismatch",
             "c_final":"read_only_incomplete","d_max_f16":19456,"d_q8_fits":True}


def sql_fixtures():
    first = [
        (1,"a",1,"alpha","model","running",10),(2,"a",2,"alpha","model","succeeded",120),
        (13,"a",1,"alpha","model","succeeded",880),(3,"b",1,"alpha","training","succeeded",180),
        (11,"b",1,"alpha","training","succeeded",195),(5,"c",1,"alpha","model","succeeded",300),
        (10,"c",2,"alpha","model","failed",3),(8,"d",1,"bravo","model","succeeded",210),
        (9,"e",1,"bravo","training","succeeded",105),(14,"f",1,"bravo","sim","succeeded",600),
        (15,"g",1,"charlie","training","succeeded",1),
    ]
    second = [
        (12,"a",3,"alpha","model","succeeded",12),(24,"a",2,"alpha","model","failed",7),
        (1,"b",1,"alpha","training","succeeded",88),(20,"c",2,"bravo","training","succeeded",50),
        (4,"d",1,"bravo","model","succeeded",50),(5,"e",2,"charlie","model","succeeded",570),
        (22,"e",3,"charlie","model","running",0),(25,"f",1,"delta","sim","succeeded",111),
        (30,"g",2,"charlie","model","succeeded",403),(3,"h",2,"delta","training","succeeded",120),
        (32,"g",3,"charlie","training","cancelled",0),(14,"i",1,"bravo","training","failed",1000),
    ]
    third = [
        (1,"a",1,"third","training","succeeded",80),(2,"a",2,"first","model","succeeded",80),
        (4,"c",1,"second","training","succeeded",100),(3,"b",1,"first","model","succeeded",20),
        (5,"d",1,"second","model","succeeded",41),(6,"c",1,"second","training","succeeded",81),
        (7,"e",1,"third","training","succeeded",19),(8,"e",1,"third","training","failed",41),
        (10,"f",1,"third","training","succeeded",80),(11,"g",1,"second","model","succeeded",1),
    ]
    return [first,second,third]


def expected_rows(events):
    latest = {}
    for event in events:
        seq, request, attempt, *_ = event
        if request not in latest or (attempt,seq) > (latest[request][2],latest[request][0]):
            latest[request] = event
    totals = {}
    for _, _, _, project, workflow, state, elapsed in latest.values():
        if state == "succeeded" and workflow in {"model", "training"}:
            values = totals.setdefault(project,[])
            values.append(elapsed)
    summary = [(project,len(values),sum(values)) for project,values in totals.items() if len(values)>=2]
    return sorted(summary,key=lambda result:(-result[2],result[0]))


def execute_sql(query, data):
    if not isinstance(query,str) or len(query)>6000:
        raise ValueError("Expected one compact read-only query.")
    with sqlite3.connect(":memory:") as conn:
        conn.execute("CREATE TABLE events(seq INTEGER PRIMARY KEY, request TEXT, attempt INTEGER, project TEXT, workflow TEXT, state TEXT, elapsed_ms INTEGER)")
        conn.executemany("INSERT INTO events VALUES (?,?,?,?,?,?,?)",data)
        conn.commit()
        conn.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 32000)
        conn.setlimit(sqlite3.SQLITE_LIMIT_SQL_LENGTH, 6000)
        allowed_functions = {"row_number","dense_rank","rank","sum","count","max","min","coalesce","ifnull","nullif","total","iif","lower","upper","cast","group_concat","abs"}
        def authorize(action, first, second, *_):
            if action == sqlite3.SQLITE_SELECT or (action == sqlite3.SQLITE_READ and first == "events"):
                return sqlite3.SQLITE_OK
            if action == sqlite3.SQLITE_FUNCTION and second in allowed_functions:
                return sqlite3.SQLITE_OK
            return sqlite3.SQLITE_DENY
        start = monotonic()
        conn.set_authorizer(authorize)
        conn.set_progress_handler(lambda: monotonic()-start>0.15,200)
        result=conn.execute(query)
        if [item[0] for item in result.description or ()] != ["project","ok","ms"]:
            raise ValueError("The projected column names differ.")
        return result.fetchmany(32)


def grade(task, answer):
    if task=="queue_sql":
        rows = []
        for index,data in enumerate(sql_fixtures()):
            expected=expected_rows(data)
            try:
                actual=execute_sql(answer.get("sql"),data)
            except (ValueError,sqlite3.Error):
                actual=None
            rows.append({"name":f"database_{index+1}","pass":actual==expected,"expected":expected,"actual":actual})
        return rows
    expected = SCHEDULE if task=="memory_schedule" else INCIDENTS
    return [{"name":key,"pass":type(answer.get(key)) is type(value) and answer.get(key)==value,
             "expected":value,"actual":answer.get(key)} for key,value in expected.items()]


def request(base, model, prompt, max_tokens, thinking):
    body={"model":model,"messages":[{"role":"system","content":SYSTEM},{"role":"user","content":prompt}],
          "temperature":0,"seed":42,"max_tokens":max_tokens,"stream":True,"stream_options":{"include_usage":True},
          "chat_template_kwargs":{"enable_thinking":thinking},"cache_prompt":False}
    endpoint=Request(base+"/v1/chat/completions",data=json.dumps(body).encode(),headers={"Content-Type":"application/json"})
    chunks=[]
    reasoning_chars=0
    started=monotonic()
    first=None
    clocks={}; usage={}; finish=None; done=False
    with urlopen(endpoint,timeout=125) as response:
        for line in response:
            if not line.startswith(b"data: "):
                continue
            part=line[6:].strip()
            if part==b"[DONE]":
                done=True
                break
            message=json.loads(part)
            if message.get("timings"): clocks=message["timings"]
            if message.get("usage"): usage=message["usage"]
            for choice in message.get("choices",[]):
                delta=choice.get("delta",{})
                if text:=delta.get("content"):
                    if first is None: first=monotonic()-started
                    chunks.append(text)
                reasoning_chars+=len(delta.get("reasoning_content") or delta.get("reasoning") or "")
                finish=choice.get("finish_reason") or finish
    text="".join(chunks).strip()
    fenced=re.fullmatch(r"```(?:json)?\s*(.*?)\s*```",text,re.S)
    strict_json=True
    try:
        parsed=json.loads(text)
    except json.JSONDecodeError:
        strict_json=False
        try:
            parsed=json.loads(fenced[1]) if fenced else {}
        except json.JSONDecodeError:
            parsed={}
    return {"ttft_s":round(first,3) if first is not None else None,
            "wall_s":round(monotonic()-started,3),"finish":finish,"stream_done":done,
            "timings":clocks,"usage":usage,"answer":text,
            "object":parsed if isinstance(parsed,dict) else {},"plain_json":strict_json and isinstance(parsed,dict),
            "reasoning_chars":reasoning_chars}


def self_check():
    query = """WITH ranked AS (SELECT *, ROW_NUMBER() OVER(PARTITION BY request ORDER BY attempt DESC, seq DESC) r FROM events)
SELECT project, COUNT(*) AS ok, SUM(elapsed_ms) AS ms FROM ranked WHERE r=1 AND state='succeeded'
AND workflow IN ('model','training') GROUP BY project HAVING COUNT(*)>=2 ORDER BY ms DESC, project"""
    assert all(check["pass"] for check in grade("queue_sql",{"sql":query}))
    assert not any(check["pass"] for check in grade("queue_sql",{"sql":"DELETE FROM events"}))
    assert all(check["pass"] for check in grade("memory_schedule",SCHEDULE))
    assert all(check["pass"] for check in grade("incident_readback",INCIDENTS))
    print(json.dumps({key:sha256(value.encode()).hexdigest() for key,value in PROMPTS.items()}))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base",default="http://127.0.0.1:8188")
    parser.add_argument("--model")
    parser.add_argument("--output",type=Path)
    parser.add_argument("--max-tokens",type=int,default=480)
    parser.add_argument("--enable-thinking",action="store_true")
    parser.add_argument("--self-check",action="store_true")
    args=parser.parse_args()
    if args.self_check:
        return self_check()
    if args.model is None or args.output is None:
        parser.error("--model and --output are required for a live check")
    report={"model":args.model,"temperature":0,"seed":42,"max_tokens":args.max_tokens,
            "thinking_requested":args.enable_thinking,"cases":[]}
    for task,prompt in PROMPTS.items():
        start=monotonic()
        try:
            observation=request(args.base,args.model,prompt,args.max_tokens,args.enable_thinking)
            parsed=observation.pop("object")
        except (OSError,ValueError) as e:
            observation={"error":type(e).__name__,"wall_s":round(monotonic()-start,3),"plain_json":False}
            parsed={}
        checks=grade(task,parsed)
        report["cases"].append({"id":task,"prompt_sha256":sha256(prompt.encode()).hexdigest(),
                                **observation,"checks":checks,
                                "score":[sum(check["pass"] for check in checks),len(checks)]})
        args.output.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n")
        print(task,report["cases"][-1]["score"],observation.get("wall_s"),flush=True)


if __name__=="__main__":
    main()
