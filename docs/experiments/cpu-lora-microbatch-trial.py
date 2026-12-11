"""Compare CPU LoRA microbatches with the same four-example optimizer step."""
from datetime import datetime, timezone
from functools import partial
from hashlib import file_digest, sha256
from importlib.metadata import version
import json
import os
from pathlib import Path
import random
import resource
import sys
import time

import torch
from peft import LoraConfig, PeftModel, get_peft_model
from transformers import AutoModelForCausalLM, AutoTokenizer
import intent_audit
import lora_benchmark as lora

target=Path(sys.argv[1])
seed,microbatch=map(int,sys.argv[2:4])
output=Path(sys.argv[4])
began=datetime.now(timezone.utc).isoformat()
started=time.monotonic()
torch.set_num_threads(4)
torch.set_num_interop_threads(1)
torch.manual_seed(seed)
rng=random.Random(seed)
here=Path(__file__).resolve().parent
paths=[here/"intent_evaluation.jsonl",here/"intents.json"]
examples=intent_audit.load_examples(*paths)
workload=lora.load_corpus(paths[1])[0]
source=target/"model"
tokenizer=AutoTokenizer.from_pretrained(source,local_files_only=True,padding_side="left")
if tokenizer.pad_token is None:
    tokenizer.pad_token=tokenizer.eos_token
choices=torch.tensor([tokenizer.encode(name,add_special_tokens=False)[0] for name in lora.CLASSES.values()])
def base():
    return AutoModelForCausalLM.from_pretrained(source,dtype=torch.float32,local_files_only=True,use_safetensors=True)
model=get_peft_model(base(),LoraConfig(r=8,lora_alpha=16,lora_dropout=0,target_modules=["q_proj","v_proj"],task_type="CAUSAL_LM"))
before=intent_audit.score(model,tokenizer,examples)
model.train()
optimizer=torch.optim.AdamW((p for p in model.parameters() if p.requires_grad),lr=lora.LEARNING_RATE)
total=steps=0
optimizer_started=time.monotonic()
order=list(range(len(workload)))
for _ in range(lora.EPOCHS):
    rng.shuffle(order)
    rows=[workload[index] for index in order]
    for inputs, targets in lora.batches(rows,tokenizer):
        optimizer.zero_grad(set_to_none=True)
        for offset in range(0,len(targets),microbatch):
            section=slice(offset,offset+microbatch)
            logits=lora.choice_logits(model,{key:val[section] for key,val in inputs.items()},choices)
            loss=torch.nn.functional.cross_entropy(logits,targets[section],reduction="sum") / len(targets)
            loss.backward()
        optimizer.step()
        total+=int(inputs["attention_mask"].sum())
        steps+=1
elapsed=round((time.monotonic()-optimizer_started)*1000)
output.mkdir()
model.save_pretrained(output,safe_serialization=True)
del model
restored=PeftModel.from_pretrained(base(),output,local_files_only=True)
after=intent_audit.score(restored,tokenizer,examples)
artifact=output/"adapter_model.safetensors"
with artifact.open("rb") as adapter:
    digest=file_digest(adapter,"sha256").hexdigest()
meta=json.loads((target/"manifest.json").read_text())
fields=["MemTotal","MemAvailable","SwapTotal","SwapFree"]
memory={key: value.strip() for line in Path("/proc/meminfo").read_text().splitlines()
        for key,_,value in (line.partition(":"),) if key in fields}
report={"started_at":began,"result":"pass","seed":seed,"microbatch":microbatch,"input_tokens":total,
        "steps":steps,"elapsed_ms":elapsed,"whole_trial_ms":round((time.monotonic()-started)*1000),
        "peak_rss_kib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "adapter_reloaded":True,"adapter_sha256":digest,
        "heldout_after":{**after,"examples":after["total"]},"heldout_before":before,
        "model_revision":meta["model_revision"],"model_sha256":meta["sha256"]["model/model.safetensors"],
        "versions":{item:version(item) for item in ("torch","transformers","peft","safetensors")},
        "threads":4,"batch":lora.BATCH,"epochs":lora.EPOCHS,"train_examples":len(workload),
        "guest_load_end":os.getloadavg(),"guest_memory_end":memory}
(output/"raw.json").write_text(json.dumps(report,indent=2)+"\n")
print(json.dumps({key:report[key] for key in ("seed","microbatch","elapsed_ms","peak_rss_kib")}),flush=True)
