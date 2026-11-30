.PHONY: setup seed warehouse sync demo run eval test lint types up
setup:
	python -m pip install -c requirements.lock -e ".[dev]"
seed:
	parcel seed
warehouse:
	parcel warehouse
sync:
	parcel sync
demo: seed warehouse
	parcel demo
run:
	parcel serve
eval:
	python -m evals.run_evals --gate
test:
	python -m pytest -q
lint:
	ruff check src tests scripts evals
types:
	mypy src
up:
	docker compose up --build
