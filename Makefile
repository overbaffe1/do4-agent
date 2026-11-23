# Короткие команды для тех, кто хочет единообразия.
PYTHON ?= python3
VENV   ?= .venv
BIN    := $(VENV)/bin

.PHONY: help venv install test style fix assets clean

help:
	@printf 'make install  — окружение и зависимости\n'
	@printf 'make test     — тесты без сети\n'
	@printf 'make style    — black --check и ruff\n'
	@printf 'make fix      — black и ruff --fix\n'
	@printf 'make assets   — пересобрать SVG витрины\n'
	@printf 'make clean    — убрать кэши\n'

venv:
	$(PYTHON) -m venv $(VENV)

install: venv
	$(BIN)/python -m pip install -r requirements.txt
	$(BIN)/python -m pip install black ruff

test:
	$(BIN)/python -m unittest discover -s tests -v

style:
	$(BIN)/black --check -l 100 do4_agent tests tools
	$(BIN)/ruff check do4_agent tests tools

fix:
	$(BIN)/black -l 100 do4_agent tests tools
	$(BIN)/ruff check --fix do4_agent tests tools

assets:
	$(PYTHON) tools/build-assets.py

clean:
	rm -rf $(VENV) .pytest_cache .ruff_cache
	find . -name __pycache__ -type d -prune -exec rm -rf {} +
