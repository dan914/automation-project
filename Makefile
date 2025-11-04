.PHONY: install dev lint fmt test sample

install:
	pip install -r requirements.txt

dev:
	pip install -e .[dev]

lint:
	ruff check aivtuber
	black --check aivtuber

fmt:
	black aivtuber

test:
	pytest -q

sample:
	python -m aivtuber.cli sample-demo