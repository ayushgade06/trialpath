# TrialPath. Every target is also a plain command (see README) for machines without make.
PY  ?= uv run
RELATE_VERSION = v1.5.0

.PHONY: demo test verify web web-test e2e data store web-data golden gold relate-cli clean

demo:            ## Meera's persona end to end on the committed store (no key, no network)
	$(PY) trialpath demo

test:            ## Python: extraction, verdicts, store, goldens, MCP
	$(PY) pytest -q

web:             ## Build the browser app into web/dist
	cd web && npm ci && npm run build

web-test:        ## Verdict vectors + WASM parity against the Python goldens
	cd web && npx vitest run

e2e: web         ## Real-browser run: funnel, drawer, axe AA, no network after load
	cd web && npx playwright install chromium && npx playwright test

verify: test web web-test e2e

# ---- rebuild everything from source (network needed only for `data`) ----
relate-cli:      ## Relate CLI used by `relate import` (pinned)
	mkdir -p bin && gh release download $(RELATE_VERSION) -R relatedb/relate -p 'relate-$(shell uname -s | tr A-Z a-z)-amd64*' -D bin --clobber
	chmod +x bin/relate-* && ln -sf "$$(ls bin/relate-* | head -1 | xargs basename)" bin/relate

data:            ## Re-fetch ClinicalTrials.gov + MeSH (cached under data/raw)
	$(PY) python -m pipeline.fetch

store:           ## data/raw -> build/normalized.json -> rules -> data/trialpath.rl
	$(PY) python -m pipeline.normalize
	$(PY) python -m pipeline.build

web-data:        ## Store -> web/public/data (graph, eligibility text, meta)
	$(PY) python -m pipeline.export_web

golden:          ## Regenerate the golden matcher outputs the web parity test checks
	$(PY) python tests/make_golden.py

gold:            ## Extraction gold set: sample candidates, score labels, write EXTRACTION.md
	$(PY) python -m eval.gold_score

clean:
	rm -rf build web/dist web/test-results
