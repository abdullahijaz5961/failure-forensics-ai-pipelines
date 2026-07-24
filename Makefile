install:
	python -m pip install -e ".[dev,dashboard]"

run:
	forensics serve

seed:
	forensics seed-demo --count 50

test:
	pytest -q

docker:
	docker compose up --build
