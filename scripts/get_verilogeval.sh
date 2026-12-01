#!/usr/bin/env bash
# Fetch NVIDIA's VerilogEval v2 (MIT license) into third_party/.
set -e
cd "$(dirname "$0")/.."
if [ ! -d third_party/verilog-eval ]; then
  git clone --depth 1 -q https://github.com/NVlabs/verilog-eval third_party/verilog-eval
fi
echo "VerilogEval spec-to-rtl problems: $(ls third_party/verilog-eval/dataset_spec-to-rtl/*_prompt.txt | wc -l)"
