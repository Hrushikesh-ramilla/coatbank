PYTHON ?= python3.12
.PHONY: up seed reset test verify package deploy teardown cloud-seed
up seed reset test verify package deploy teardown cloud-seed:
	$(PYTHON) manage.py $@
