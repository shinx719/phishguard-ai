import json

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


@pytest.fixture
def metrics_dir(tmp_path):
    directory = tmp_path / "metrics"
    directory.mkdir()
    return directory


@pytest.fixture
def make_client(tmp_path, toy_model_dir, metrics_dir):
    def factory(model_dir=None):
        settings = Settings(
            model_dir=model_dir or toy_model_dir,
            metrics_dir=metrics_dir,
            database_url=f"sqlite:///{(tmp_path / 'test.db').as_posix()}",
            max_message_chars=2000,
            batch_max_rows=5,
            batch_max_bytes=5000,
            max_request_bytes=50_000,
        )
        return TestClient(create_app(settings))

    return factory


@pytest.fixture
def client(make_client):
    with make_client() as test_client:
        yield test_client


def write_metrics(directory):
    model = {"title": "Logistic Regression", "params": {}, "val": {"f1": 0.9},
             "test": {"f1": 0.9}}
    (directory / "model_comparison.json").write_text(
        json.dumps({"models": {"logistic_regression": model}, "feature_config": {}}),
        encoding="utf-8")
    (directory / "final_model.json").write_text(
        json.dumps({"model_key": "logistic_regression", "generated_at": "2026-12-10"}),
        encoding="utf-8")
