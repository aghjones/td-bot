image_name         := td-bot
image_tag          := latest

.PHONY: test
test:
	python -m pytest --junitxml results.xml test/

.PHONY: coverage
coverage:
	python -m coverage run -m pytest --junitxml results.xml test/
	python -m coverage report

.PHONY: lint
lint:
	python -m pylint main.py scripts/ src/ test/

.PHONY: analyze
analyze:
	python -m mypy main.py scripts/ src/ test/

.PHONY: docker-test
docker-test:
	bash scripts/test_docker.sh

.PHONY: build
build:
	docker build . -t $(image_name)

.PHONY: run
run: build
	docker run --env-file config/.env -p 5000:5000 $(image_name)

.PHONY: dry-run
dry-run:
	python main.py --dry-run

.PHONY: clean
clean:
	python -m pyclean .
	rm -rf .mypy_cache
	rm -rf .pytest_cache
	rm -f data.json
	rm -f results.xml
	rm -f bot.log*
	rm -f highlight*.mp4
