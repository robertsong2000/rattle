.PHONY: check native llvm suite verify orin
PYTHON ?= python3

check:
	$(PYTHON) -m compileall -q .
	$(PYTHON) llvm/test_mir.py --unit
	$(PYTHON) bench/report.py --historical
	$(PYTHON) bench/report.py --synthetic
	@for f in *.sh bin/compiler bin/cross-build llvm/cc bench/*.sh; do bash -n "$$f" || exit 1; done

native:
	./build.sh native

llvm:
	./build.sh llvm

suite:
	$(PYTHON) bench/build.py

verify:
	$(PYTHON) bench/prepare.py
	$(PYTHON) llvm/test_mir.py

orin:
	./bench/orin.sh "$(SEED)"
