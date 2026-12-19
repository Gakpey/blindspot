PY ?= python3

.PHONY: gate run site demo report test export-demo usage diff-demo

gate:
	$(PY) -m src.cli gate --n 5

run:
	$(PY) -m src.cli run --suite full

report:
	$(PY) -m src.cli report

site:
	$(PY) -m src.probes.site
	@echo "open web/index.html"

demo: report site

test:
	$(PY) -m unittest discover -s tests -v

export-demo:
	$(PY) -m src.cli export --family multihop --k 4 --length 512k --n 200 > eval/export-multihop-k4-512k.jsonl

diff-demo:
	$(PY) -m src.cli run --suite quick --length 32k,128k --n 3 --template default --results eval/run-default.jsonl --atlas eval/atlas-default.json
	$(PY) -m src.cli run --suite quick --length 32k,128k --n 3 --template terse --results eval/run-terse.jsonl --atlas eval/atlas-terse.json
	$(PY) -m src.cli diff eval/atlas-default.json eval/atlas-terse.json --out eval/diff.json --png eval/diff-heatmap.png

usage:
	$(PY) -m src.cli usage
