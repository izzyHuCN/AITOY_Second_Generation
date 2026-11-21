#!/bin/bash
set -euo pipefail
cd /root/aitoy/export
export CITRINET_CKPT="$(ls -1d /root/aitoy/data/train/runs/*/model.pt | tail -1)"
echo "[export] ckpt=$CITRINET_CKPT"
test -f "$CITRINET_CKPT"
/root/.local/bin/uv sync --python 3.12
echo "[export] uv sync done"
if ! command -v gcc >/dev/null 2>&1; then apt-get update && apt-get install -y gcc; fi
/root/.local/bin/uv run export_onnx.py --win 1600 --cle
echo "[export] onnx done"
/root/.local/bin/uv run mmrt_quant.py
echo "[export] quant done"
/root/.local/bin/uv run mmrt_check_model.py
echo "[export] check done"
/root/.local/bin/uv run mmrt_export.py
echo "[export] mmrt int8 done"
/root/.local/bin/uv run int4_gptq.py --calib 128 --every 4
echo "[export] int4 done"
mkdir -p /root/aitoy/models
cp /root/aitoy/export/mmrt/citrinet256_int8.mmrt /root/aitoy/models/citrinet256_int8.mmrt
cp /root/aitoy/export/mmrt/citrinet256_cb4_gptq.mmrt /root/aitoy/models/citrinet256_int4.mmrt
ls -l /root/aitoy/models
echo "[export] ALL_DONE $(date -u)"
