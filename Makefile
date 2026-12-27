# Run each maintained implementation's test suite from the repository root.

.PHONY: test test-go test-moonbit test-tools test-workers todo-gc help

## test: run all Go, MoonBit, tools and production worker checks
test: test-go test-moonbit test-tools test-workers

## test-go: run the Go suite with embedded content refreshed
test-go:
	$(MAKE) -C go test

## test-moonbit: run MoonBit tests, JS parser tests, and Node integration tests
test-moonbit:
	$(MAKE) -C moonbit test

## test-tools: run the tools' own checks (slops-fmt, slops-nav and todo-gc tests, kome-speech tests, svg-gen lint)
test-tools:
	cd tools/slops-fmt && go test ./...
	cd tools/slops-nav && go test ./...
	cd tools/todo-gc && go test ./...
	cd tools/kome-speech && npm test
	python3 -m py_compile .agents/skills/url-daily-digest/scripts/url_daily_digest.py
	$(MAKE) -C tools/svg-gen check

## test-workers: typecheck and build the production workers
test-workers:
	cd workers/url-input && npm ci && npm run typecheck && npm run build

## todo-gc: move [x] entries from TODO.md to TODO-archive.md, one line per item
todo-gc:
	cd tools/todo-gc && go run . -w ../..

help:
	@sed -n 's/^## //p' $(MAKEFILE_LIST)
