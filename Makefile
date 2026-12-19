PY ?= python3

.PHONY: gate run site demo report test export-demo usage

gate:
	$(PY) -m src.cli gate --n 5

run:
	$(PY) -m src.cli run --suite full

report:
	$(PY) -m src.cli report

site:
	@echo "open web/index.html"

demo: report site

test:
	$(PY) -m pytest -q

export-demo:
	$(PY) -m src.cli export --family multihop --k 4 --length 512k --n 200 > eval/export-multihop-k4-512k.jsonl

usage:
	$(PY) -m src.cli usage
