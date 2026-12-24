.PHONY: test kernel rootfs release vm desktop browser-test native iso
PYTHON ?= python3
RELEASE ?= 0.3.0-preview
test:
	$(PYTHON) -m unittest discover -s tests -v
	for file in scripts/*.sh; do bash -n "$$file" || exit; done
kernel:
	./scripts/build-kernel.sh
rootfs:
	sudo ./scripts/build-rootfs.sh
release:
	$(PYTHON) scripts/releases.py stage "$(RELEASE)" $(if $(SIGN_KEY),--sign-key "$(SIGN_KEY)",)
	$(PYTHON) scripts/releases.py activate "$(RELEASE)"
vm:
	./scripts/run-vm.sh

desktop:
	./scripts/start-desktop.sh
browser-test:
	$(PYTHON) tests/browser_smoke.py

native:
	./scripts/start-desktop.sh --native
iso:
	sudo ./scripts/build-iso.sh
