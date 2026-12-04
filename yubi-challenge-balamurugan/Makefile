.PHONY: run test docker ui
run:
	python3 -m src.main
test:
	python3 -m pytest -q
docker:
	docker build -t yubi-p5 . && docker run --rm yubi-p5

ui:
	python3 -m src.dashboard
