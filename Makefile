.PHONY: setup contracts check api web bench lambda

setup:
	uv sync
	cd web && pnpm install
	uv run python brain/scripts/get_ocr_languages.py

contracts:
	uv run python -m beta_contracts.export
	cd web && pnpm types

check:
	uv run ruff check . && uv run ruff format --check .
	uv run pytest -q
	uv run cfn-lint family/infra/template.yaml
	cd web && pnpm check && pnpm test

api:
	uv run --env-file $(if $(wildcard .env),.env,.env.example) uvicorn beta_family.app:app --reload --port 4128

web:
	cd web && pnpm dev

bench:
	uv run python brain/eval/benchmark.py

# The alert function as a zip for Lambda. Builds locally, uploads nothing.
lambda:
	rm -rf build/alerts build/alerts.zip
	uv export --no-dev --no-hashes --no-emit-workspace --package beta-family -o build/requirements.txt -q
	uv pip install -q --target build/alerts --python-version 3.13 --python-platform aarch64-manylinux2014 --only-binary :all: -r build/requirements.txt
	cp -r contracts/src/* ears/src/* brain/src/* family/src/* build/alerts/
	rm -rf build/alerts/beta_ears/sample_calls/*.wav build/alerts/beta_brain/data/voices
	cd build/alerts && zip -qr ../alerts.zip . -x '*/__pycache__/*'
	du -h build/alerts.zip
