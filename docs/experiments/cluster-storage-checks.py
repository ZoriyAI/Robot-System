"""Exercise placement, local sync and the custom image through their normal CLIs."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
GIB = 1024**3
TIME = "2026-12-12T02:44:00+00:00"
ENGINE = "b13171-9dfd06783e12"


def launch(module, *args, expected=0):
    proc = subprocess.run([sys.executable,"-B","-m","model_server."+module,*map(str,args)],
                          cwd=ROOT, text=True, capture_output=True, timeout=30)
    if proc.returncode != expected:
        raise RuntimeError(f"{module} exited {proc.returncode}. {proc.stderr}")
    return json.loads(proc.stdout) if expected == 0 else proc.stderr


def placement(work):
    evidence = json.loads((ROOT/"docs/LARGE-CPU-MODEL-RESULTS.json").read_text())
    def node(name, gib, cached=None, disk=80, seen=TIME):
        return {"id":name,"state":"idle","engine_build":ENGINE,"observed_at":seen,
                "ram_available_bytes":(gib-1)*GIB,"engine_limit_bytes":gib*GIB*85//100,
                "disk_available_bytes":disk*GIB,"cached_sha256":cached or []}
    rows=[]
    for model in evidence["models"]:
        ident=model["id"]
        sha=model["sha256"]
        deployment={"id":ident,"context":8192,"kv_cache":"f16","engine_build":ENGINE,"replicas":2,
                    "blobs":[{"sha256":sha,"bytes":model["bytes"]}]}
        inventory={"deployment":deployment,"nodes":[node("lab-32",32),node("lab-48",48),
                   node("lab-64-a",64,[sha]),node("lab-64-b",64),
                   node("lab-stale",64,seen="2026-12-12T02:42:00+00:00"),node("lab-disk-low",64,disk=12)]}
        fixture=work/(ident+".json")
        fixture.write_text(json.dumps(inventory,indent=2)+"\n")
        recorded=launch("cluster_plan",fixture,"--as-of",TIME)
        targets=recorded["selected_nodes"]
        assert targets==["lab-64-a","lab-64-b"]
        alt=next(row for row in recorded["candidates"] if row["node"]=="lab-48")
        assert alt["eligible"] is (ident=="qwen38")
        rows.append({"identity":model["name"],"inventory":inventory,"report":recorded})
    return rows


def local_sync(work):
    sources=work/"sources"
    sources.mkdir()
    server,worker,replacement=(work/name for name in ("server","node","replacement"))
    parts=[]
    for number,size in [(1,4194304),(2,2097152)]:
        name=f"artifact-{number:05d}-of-00002.gguf"
        data=bytes([number])*size
        (sources/name).write_bytes(data)
        parts.append({"name":name,"sha256":sha256(data).hexdigest(),"bytes":size})
    contents={"id":"robot-fixture","blobs":parts}
    manifest=work/"manifest.json"
    manifest.write_text(json.dumps(contents))
    indexed=launch("cluster_store","ingest",manifest,sources,server)
    worker_blobs=worker/"blobs"
    worker_blobs.mkdir(parents=True)
    partial=worker_blobs/(parts[0]["sha256"]+".part")
    partial.write_bytes((sources/parts[0]["name"]).read_bytes()[:65536])
    pulled=launch("cluster_store","sync",manifest,server,worker)
    moved=launch("cluster_store","sync",manifest,server,replacement)
    reused=launch("cluster_store","sync",manifest,replacement,worker)
    assert indexed["manifest_sha256"]==pulled["manifest_sha256"]==moved["manifest_sha256"]==reused["manifest_sha256"]
    assert pulled["artifacts"][0]["resumed_bytes"]==65536
    assert sum(row["copied_bytes"] for row in reused["artifacts"])==0
    image=work/"datastore.img"
    launch("cluster_volume","create",image,manifest,worker)
    verification=launch("cluster_volume","verify",image)
    assert verification["package"]["blobs"]==parts
    damaged=work/"bad.img"
    payload=image.read_bytes()
    damaged.write_bytes(payload[:-1]+bytes([payload[-1]^0xff]))
    bad=launch("cluster_volume","verify",damaged,expected=2)
    truncated=work/"short.img"
    truncated.write_bytes(payload[:-9])
    short=launch("cluster_volume","verify",truncated,expected=2)
    assert "checksum" in bad and "ended early" in short
    return {"fixture_bytes":sum(part["bytes"] for part in parts),"manifest_sha256":indexed["manifest_sha256"],
            "synced_bytes":sum(row["copied_bytes"] for row in pulled["artifacts"]),
            "resumed_bytes":sum(row["resumed_bytes"] for row in pulled["artifacts"]),
            "reused_bytes_after_reassignment":sum(part["bytes"] for part in parts),
            "bytes_copied_after_reassignment":sum(row["copied_bytes"] for row in reused["artifacts"]),
            "image_bytes":image.stat().st_size,"image_sha256":sha256(payload).hexdigest(),
            "image_verified_after_reopen":True,"payload_corruption_refused":True,"truncation_refused":True}


def local_registry(work):
    registry=work/"center.sqlite3"
    result=launch("cluster_center","reserve",registry,work/"flint11.json","demo-placement","--as-of",TIME)
    destination=work/"snapshot.sqlite3"
    response=launch("cluster_center","snapshot",registry,destination)
    assert response=={"state":"snapshot_verified","activated":False}
    with sqlite3.connect(destination) as backup:
        assert backup.execute("PRAGMA integrity_check").fetchone()==("ok",)
        placed=[row[0] for row in backup.execute("SELECT node_id FROM reservation WHERE state='held' ORDER BY rowid")]
    assert placed==[item["node"] for item in result["reservations"]]
    return {"held_nodes":placed,"snapshot_opened":True,"snapshot_activated":False,
            "concurrent_writers_test":"One provisional reservation per node",
            "scope":"transactional local registry, no network control plane"}


def main():
    args=argparse.ArgumentParser()
    args.add_argument("work",type=Path)
    args.add_argument("report",type=Path)
    parsed=args.parse_args()
    parsed.work.mkdir()
    result={"schema":1,"placement_scope":"Verified model identities and simulated inventory of node reports.",
            "sync_scope":"Separate local datastores with deterministic synthetic files, via normal command lines.",
            "placement":placement(parsed.work),"local_sync":local_sync(parsed.work),
            "local_registry":local_registry(parsed.work)}
    with parsed.report.open("x") as output:
        json.dump(result,output,ensure_ascii=False,indent=2)
        output.write("\n")


if __name__=="__main__":
    main()
