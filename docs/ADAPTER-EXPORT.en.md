# Use a Training VM adapter in Model Server

[Русский](ADAPTER-EXPORT.md) · [Training VM](CPU-TRAINING.en.md) · [Model Server](MODEL-SERVER.md)

Export a verified Training VM LoRA adapter as one GGUF file, then add that file to Model Server. The supported pilot is **Qwen2.5-0.5B-Instruct** at revision `7ae557604adf67be50417f59c2c2f167def9a775`, trained with the standard rank-8 adapter for Q and V projections. Use the exact four-file `staging/model` folder from the training payload.

## Check the pair

Copy the trainer output and the matching staging directory to the machine doing the conversion. Use the output folder that contains both `result.json` and `adapter/`.

~~~bash
python3 -B training/export_adapter.py \
  --training-output /path/to/training-output \
  --base /path/to/payload/staging/model
~~~

A compatible pair prints `"status": "compatible"`, the pinned revision, and SHA‑256 values for the base and the adapter. A mismatch exits with status 1 before writing a converted artifact. The check runs locally and makes no request to Model Server.

## Export the checked adapter

Use a clean llama.cpp b13171 source checkout and build its exporter. Run the converter with Python dependencies in a separate environment. The pilot used CPU PyTorch, the training dependencies, and SentencePiece 0.2.1. The pinned converters document their dependency files in the upstream checkout.

~~~bash
git clone --branch b13171 --depth 1 https://github.com/ggml-org/llama.cpp.git ../llama-b13171
cmake -S ../llama-b13171 -B ../llama-export-build \
  -DCMAKE_BUILD_TYPE=Release -DGGML_NATIVE=OFF \
  -DLLAMA_BUILD_SERVER=OFF -DLLAMA_BUILD_TESTS=OFF
cmake --build ../llama-export-build --target llama-export-lora --parallel 4

python3 -m venv ../robot-export-venv
../robot-export-venv/bin/python -m pip install \
  -r ../llama-b13171/requirements/requirements-convert_hf_to_gguf.txt \
  -r ../llama-b13171/requirements/requirements-convert_lora_to_gguf.txt sentencepiece==0.2.1

../robot-export-venv/bin/python -B training/export_adapter.py \
  --training-output /path/to/training-output \
  --base /path/to/payload/staging/model \
  --llama-source ../llama-b13171 \
  --llama-export-lora ../llama-export-build/bin/llama-export-lora \
  --export-to ./qwen25-export
~~~

Use a new output directory with at least 3 GiB free. The exporter writes the F16 base, converted adapter, merged `model-with-lora-f16.gguf`, log and receipt. The final GGUF was 994,156,352 bytes in the pilot. Retain `result.json` and `receipt.json` with it.

In the dashboard, select **Add a model → Local GGUF file**, choose `model-with-lora-f16.gguf`, enter a new name, then activate it. The base can remain in the library for comparison. [Model Server guide](MODEL-SERVER.md) · [Pinned llama.cpp source](https://github.com/ggml-org/llama.cpp/tree/b13171)

## What the check reproduced

On 12 held-out routing requests, the same Model Server guest correctly answered **3/12** with the base and **10/12** with the merged model. A separate direct llama.cpp run produced identical answers across all 12 examples when attaching the LoRA and when loading the merged file. A mismatched base tokenizer was rejected by the compatibility check, and the active Model Server model remained the same. These results cover the routing corpus and the pinned model above. [Measured receipt](ADAPTER-EXPORT-RESULTS.json)
