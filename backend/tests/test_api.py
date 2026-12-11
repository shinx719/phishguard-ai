import json

import pytest

from .conftest import write_metrics

PHISH = "Dear customer, your account is suspended. Verify your password at http://bit.ly/x1 now!"
LEGIT = "Hi team, the meeting is moved to Thursday, agenda attached"


def analyze(client, text, **kwargs):
    return client.post("/api/v1/analyze", json={"text": text, **kwargs})


def assert_error(response, status, code):
    assert response.status_code == status, response.text
    body = response.json()
    assert body["error"]["code"] == code
    assert body["error"]["message"]


def test_health(client):
    body = client.get("/api/v1/health").json()
    assert body == {**body, "status": "ok", "model_loaded": True, "database": True}


def test_analyze_phishing_and_legitimate(client):
    phish = analyze(client, PHISH).json()
    legit = analyze(client, LEGIT).json()
    assert phish["verdict"] == "phishing" and phish["risk_level"] in {"medium", "high"}
    assert legit["verdict"] == "legitimate" and legit["risk_level"] == "low"
    assert 0 <= phish["phishing_probability"] <= 1
    assert phish["phishing_probability"] > legit["phishing_probability"]
    assert phish["explanation"]["summary"].startswith("Модель классифицирует")
    assert phish["explanation"]["model_factors_phishing"]
    assert phish["recommendations"]
    assert {"url_present", "url_shortener", "credential_request"} <= {
        i["id"] for i in phish["indicators"]
    }
    assert phish["model_version"] == "test" and phish["processing_time_ms"] >= 0
    text = phish["analyzed_text"]
    for indicator in phish["indicators"]:
        for match in indicator["matches"]:
            assert text[match["start"] : match["end"]] == match["text"]
    for factor in phish["explanation"]["model_factors_phishing"]:
        for span in factor["spans"]:
            assert 0 <= span["start"] < span["end"] <= len(text)


def test_history_saved_without_text_by_default(client):
    result = analyze(client, PHISH).json()
    assert result["id"] is not None and result["text_stored"] is False
    stored = client.get(f"/api/v1/history/{result['id']}").json()
    assert stored["analyzed_text"] is None
    assert all(not i["matches"] for i in stored["indicators"])
    item = client.get("/api/v1/history").json()["items"][0]
    assert item["preview"] is None and item["text_stored"] is False


def test_history_with_text_and_search(client):
    analyze(client, PHISH, store_text=True)
    analyze(client, LEGIT, store_text=True)
    found = client.get("/api/v1/history", params={"search": "agenda"}).json()
    assert found["total"] == 1 and "agenda" in found["items"][0]["preview"]
    by_indicator = client.get("/api/v1/history", params={"search": "url_shortener"}).json()
    assert by_indicator["total"] == 1
    stored = client.get(f"/api/v1/history/{found['items'][0]['id']}").json()
    assert stored["analyzed_text"] == LEGIT


def test_history_filters_delete_and_clear(client):
    for text in (PHISH, LEGIT, LEGIT):
        analyze(client, text)
    assert client.get("/api/v1/history", params={"verdict": "phishing"}).json()["total"] == 1
    assert client.get("/api/v1/history", params={"risk_level": "low"}).json()["total"] == 2
    page = client.get("/api/v1/history", params={"page_size": 2}).json()
    assert page["total"] == 3 and len(page["items"]) == 2
    item_id = page["items"][0]["id"]
    assert client.delete(f"/api/v1/history/{item_id}").status_code == 204
    assert_error(client.get(f"/api/v1/history/{item_id}"), 404, "not_found")
    assert_error(client.delete(f"/api/v1/history/{item_id}"), 404, "not_found")
    assert client.delete("/api/v1/history").json() == {"deleted": 2}
    assert client.get("/api/v1/history").json()["total"] == 0


def test_save_to_history_false_and_settings(client):
    assert analyze(client, LEGIT, save_to_history=False).json()["id"] is None
    assert (
        client.put(
            "/api/v1/settings", json={"history_enabled": False, "store_text_by_default": False}
        ).json()["history_enabled"]
        is False
    )
    assert analyze(client, LEGIT).json()["id"] is None
    assert client.get("/api/v1/history").json()["total"] == 0
    assert client.get("/api/v1/settings").json()["history_enabled"] is False


def test_statistics(client):
    for text in (PHISH, LEGIT, LEGIT):
        analyze(client, text)
    stats = client.get("/api/v1/statistics", params={"days": 7}).json()
    assert stats["total"] == 3 and stats["phishing"] == 1 and stats["legitimate"] == 2
    assert sum(stats["by_risk_level"].values()) == 3
    assert len(stats["daily"]) == 7 and stats["daily"][-1]["total"] == 3
    assert any(i["id"] == "url_shortener" for i in stats["indicator_frequency"])
    assert "Не является оценкой качества модели" in stats["note"]


@pytest.mark.parametrize(
    ("payload", "status", "code"),
    [
        ({"text": ""}, 422, "validation_error"),
        ({"text": "    \n "}, 422, "validation_error"),
        ({}, 422, "validation_error"),
        ({"text": 123}, 422, "validation_error"),
        ({"text": "a" * 2001}, 413, "message_too_long"),
    ],
)
def test_invalid_requests(client, payload, status, code):
    assert_error(client.post("/api/v1/analyze", json=payload), status, code)


def test_malformed_json_and_unknown_route(client):
    response = client.post(
        "/api/v1/analyze", content=b"{not json", headers={"content-type": "application/json"}
    )
    assert_error(response, 422, "validation_error")
    assert_error(client.get("/api/v1/nope"), 404, "not_found")


def test_validation_error_does_not_echo_input(client):
    secret = "my-secret-password-123"
    response = client.post("/api/v1/analyze", json={"text": 5, "secret": secret})
    assert secret not in response.text


def test_request_body_limit(client):
    assert_error(
        client.post("/api/v1/analyze", json={"text": "x" * 60_000}), 413, "payload_too_large"
    )


@pytest.mark.parametrize(
    "text",
    [
        "a",
        "http://bit.ly/abc",
        "1234567890",
        "Ваша карта заблокирована, срочно перейдите по ссылке",
        "Please verify ваш аккаунт today",
        "<div><b>Hello</b> <a href='http://x.top'>click here</a></div>",
        "🎉🎉 You won a prize 💰💰",
        "Ｆｕｌｌｗｉｄｔｈ ​ zero​width ‮ rtl text",
        "x" * 2000,
    ],
)
def test_edge_case_inputs(client, text):
    response = analyze(client, text)
    assert response.status_code == 200, response.text
    assert response.json()["risk_level"] in {"low", "medium", "high"}


def test_html_and_script_are_not_returned_as_markup(client):
    body = analyze(client, "<script>alert(1)</script><p>Verify your password</p>").json()
    assert "<script" not in body["analyzed_text"] and "alert" not in body["analyzed_text"]


def test_sql_injection_like_search_is_harmless(client):
    analyze(client, LEGIT, store_text=True)
    response = client.get("/api/v1/history", params={"search": "'; DROP TABLE analyses; --"})
    assert response.status_code == 200 and response.json()["total"] == 0
    assert client.get("/api/v1/history").json()["total"] == 1


def test_model_info_and_metrics(client, metrics_dir):
    info = client.get("/api/v1/model/info").json()
    assert info["algorithm"] == "Logistic Regression" and info["limitations"]
    assert_error(client.get("/api/v1/model/metrics"), 404, "metrics_not_found")
    write_metrics(metrics_dir)
    metrics = client.get("/api/v1/model/metrics").json()
    assert metrics["final_model"]["model_key"] == "logistic_regression"
    assert metrics["bilingual"] is None
    assert "английских" not in info["limitations"][0]  # EN-only model: EN-only wording
    assert "только на англоязычных" in info["limitations"][0]


def test_bilingual_metrics_summary(client, metrics_dir):
    write_metrics(metrics_dir)
    result = {"f1": 0.9, "precision": 0.8, "recall": 1.0, "confusion_matrix": {}}
    report = {
        "generated_at": "2026-12-11T00:00:00+00:00",
        "data": {"ru_live": 10},
        "EXP-02_ru_svm": {
            "results": {"ru_test": result, "ru_live": {"n": 10, "flagged_as_phishing": 0.1}}
        },
        "final_joint_model": {"model_key": "linear_svm", "ru_test": {**result, "risk_levels": {}}},
    }
    (metrics_dir / "ru_experiments.json").write_text(json.dumps(report), encoding="utf-8")
    bilingual = client.get("/api/v1/model/metrics").json()["bilingual"]
    assert bilingual["experiments"][0]["key"] == "EXP-02_ru_svm"
    assert bilingual["experiments"][0]["results"]["ru_test"] == {
        "precision": 0.8,
        "recall": 1.0,
        "f1": 0.9,
    }
    assert bilingual["experiments"][0]["results"]["ru_live"]["flagged_as_phishing"] == 0.1
    assert bilingual["final"]["model_key"] == "linear_svm"


def test_missing_model_degrades_gracefully(make_client, tmp_path):
    empty = tmp_path / "empty"
    empty.mkdir()
    with make_client(model_dir=empty) as client:
        health = client.get("/api/v1/health").json()
        assert health["status"] == "degraded" and not health["model_loaded"]
        assert "scripts/train.py" in health["model_error"]
        assert_error(analyze(client, LEGIT), 503, "model_unavailable")


def upload(client, content: bytes):
    return client.post(
        "/api/v1/analyze/batch", files={"file": ("messages.csv", content, "text/csv")}
    )


def test_batch_analysis(client):
    csv_bytes = f'text\n"{PHISH}"\n{LEGIT}\n\n'.encode()
    body = upload(client, csv_bytes).json()
    assert body["total"] == 3 and body["analyzed"] == 2 and body["failed"] == 1
    assert body["items"][0]["verdict"] == "phishing"
    assert body["items"][2]["error"] == "Пустой текст"
    assert client.get("/api/v1/history").json()["total"] == 0  # batch is not stored


def test_batch_without_header_uses_first_column(client):
    body = upload(client, f"{LEGIT},extra\n".encode()).json()
    assert body["total"] == 1 and body["items"][0]["verdict"] == "legitimate"


def test_batch_limits(client):
    assert_error(upload(client, ("text\n" + "hello\n" * 6).encode()), 413, "too_many_rows")
    assert_error(upload(client, b"x" * 6000), 413, "file_too_large")
    assert_error(upload(client, "text\nпривет".encode("cp1251")), 422, "invalid_encoding")
    assert_error(upload(client, b""), 422, "empty_csv")


def test_openapi_and_swagger(client):
    schema = client.get("/api/v1/openapi.json").json()
    assert "/api/v1/analyze" in schema["paths"]
    assert client.get("/docs").status_code == 200
