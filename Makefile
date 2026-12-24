.PHONY: check test desktop
PYTHON ?= python3

check: test
	$(PYTHON) -m compileall -q NexOS/src NexOS/scripts NexOS/tests
	node --check NexOS/src/web/app.js

test desktop:
	$(MAKE) -C NexOS $@
