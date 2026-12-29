# Run implementation, tool, experiment and worker checks from the repository root.

.PHONY: test test-go test-moonbit test-tools test-ts-experiments test-workers todo-gc help

## test: run all Go, MoonBit, tool, ts experiment and production worker checks
test: test-go test-moonbit test-tools test-ts-experiments test-workers

## test-go: run the Go suite with embedded content refreshed
test-go:
	$(MAKE) -C go test

## test-moonbit: run MoonBit tests, JS parser tests, and Node integration tests
test-moonbit:
	$(MAKE) -C moonbit test

## test-tools: run the tools' own checks (slops-fmt, slops-nav and todo-gc tests, svg-gen lint)
test-tools:
	cd tools/slops-fmt && go test ./...
	cd tools/slops-nav && go test ./...
	cd tools/todo-gc && go test ./...
	python3 -m py_compile .agents/skills/url-daily-digest/scripts/url_daily_digest.py
	python3 -m unittest discover -s .agents/skills/url-daily-digest/scripts -p "test_*.py"
	$(MAKE) -C tools/svg-gen check

## test-ts-experiments: run checks for experiments under ts/experiments
test-ts-experiments:
	cd ts/experiments/kome-speech && npm test

## test-workers: typecheck and build the production workers
test-workers:
	cd workers/url-input && npm ci && npm run typecheck && npm run build

## todo-gc: move [x] entries from TODO.md to TODO-archive.md, one line per item
todo-gc:
	cd tools/todo-gc && go run . -w ../..

help:
	@sed -n 's/^## //p' $(MAKEFILE_LIST)
