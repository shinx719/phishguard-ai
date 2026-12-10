import pandas as pd

from ml.training.dataset import clean, leakage_report, split


def frame(rows):
    return pd.DataFrame(rows, columns=["text", "label", "source", "channel"])


def test_clean_removes_duplicates_conflicts_and_empty():
    data = frame(
        [
            ("Verify your account at http://a.com", 1, "s", "email"),
            ("verify   your ACCOUNT at http://b.com", 1, "s", "email"),  # duplicate after normalize
            ("Lunch at 12?", 0, "s", "sms"),
            ("Lunch at 1?", 1, "s", "sms"),  # conflicts with previous after number masking
            ("", 0, "s", "sms"),
            ("Meeting notes attached", 0, "s", "email"),
        ]
    )
    cleaned, report = clean(data)
    assert report["dropped_empty"] == 1
    assert report["dropped_label_conflicts"] == 2
    assert report["dropped_duplicates"] == 1
    assert cleaned["text"].tolist() == [
        "Verify your account at http://a.com",
        "Meeting notes attached",
    ]


def test_split_proportions_and_no_leakage():
    def word(i):  # unique letters-only token (numbers are masked by normalization)
        return "".join("abcdefghijklmnopqrstuvwxyz"[int(d)] for d in str(i))

    rows = [
        (f"{word(i)} message about {word(i * 7 + 3)}", int(i % 5 == 0), "s", "email")
        for i in range(400)
    ]
    cleaned, _ = clean(frame(rows))
    data = split(cleaned)
    shares = data["split"].value_counts(normalize=True)
    assert abs(shares["train"] - 0.70) < 0.05
    assert abs(shares["val"] - 0.15) < 0.05
    assert abs(shares["test"] - 0.15) < 0.05
    for pair in leakage_report(data).values():
        assert pair["shared_exact_texts"] == 0
        assert pair["shared_groups"] == 0
