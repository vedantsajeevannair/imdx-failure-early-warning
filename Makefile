# Usage:
#   make install                          create .venv and install libraries
#   make run                              retrain everything from data/train.csv (fixed seeds)
#   make predict INPUT=future.csv OUTPUT=pred.csv
#   make serve                            start the API on http://localhost:8000
#   make test                             run the tests
#   make drift BATCH=new_jobs.csv         drift report for a new batch
#   make docker-build / make docker-run

PYTHON ?= .venv/bin/python
INPUT ?= future.csv
OUTPUT ?= pred.csv
PORT ?= 8000

.PHONY: install run predict serve test drift drift-validation docker-build docker-run clean

$(PYTHON):
	python3 -m venv .venv
	$(PYTHON) -m pip install --upgrade pip
	$(PYTHON) -m pip install -r requirements-dev.txt

install: $(PYTHON)

run: $(PYTHON)
	$(PYTHON) -m imdx.train
	$(PYTHON) drift_report.py --weekly-validation

artifacts/model.joblib: $(PYTHON)
	$(PYTHON) -m imdx.train

predict: artifacts/model.joblib
	$(PYTHON) -m imdx.predict --input $(INPUT) --output $(OUTPUT)

serve: artifacts/model.joblib
	$(PYTHON) -m uvicorn api.main:app --host 0.0.0.0 --port $(PORT)

test: artifacts/model.joblib
	$(PYTHON) -m pytest -q

drift: $(PYTHON)
	$(PYTHON) drift_report.py --batch $(BATCH)

drift-validation: $(PYTHON)
	$(PYTHON) drift_report.py --weekly-validation

docker-build:
	docker build -t imdx-failure-warning .

docker-run:
	docker run --rm -p $(PORT):8000 imdx-failure-warning

clean:
	rm -rf artifacts .pytest_cache
