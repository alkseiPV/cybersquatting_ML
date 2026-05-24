"""
Обучение Random Forest на train_all.csv.
"""
import json
from pathlib import Path

import joblib
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import classification_report, confusion_matrix
from sklearn.model_selection import train_test_split

DATA_PATH = Path(__file__).parent / "data" / "train_all.csv"
MODEL_PATH = Path(__file__).parent / "models" / "rf_scam.joblib"
META_PATH = Path(__file__).parent / "models" / "model_meta.json"

# только числовые фичи (без текста и campaign_closest)
FEATURE_COLUMNS = [
    "min_levenshtein_username",
    "min_levenshtein_display_name",
    "levenshtein_ratio_username",
    "levenshtein_ratio_display_name",
    "levenshtein_ratio_max",
    "leet_score",
    "leet_ratio",
    "has_underscore",
    "has_dot",
    "has_hyphen",
    "num_special",
    "has_bot_suffix",
    "has_scam_prefix",
    "ends_with_digit",
    "length_after_at",
    "length_difference",
    "name_has_official",
    "name_has_bot",
    "name_has_support",
    "name_has_verified",
    "name_word_count",
    "name_length",
    "brand_ratio_gap",
    "inn_matches_campaign",
    "inn_matches_campaign_login",
    "inn_matches_campaign_name",
    "high_brand_similarity",
    "high_brand_similarity_login",
    "high_brand_similarity_name",
]
TARGET = "is_scam"


def main():
    df = pd.read_csv(DATA_PATH, encoding="utf-8-sig")
    print(f"Строк в датасете: {len(df)}")
    print(df[TARGET].value_counts())

    missing = [c for c in FEATURE_COLUMNS + [TARGET] if c not in df.columns]
    if missing:
        raise ValueError(f"В CSV нет колонок: {missing}")

    X = df[FEATURE_COLUMNS].fillna(0)
    y = df[TARGET].astype(int)

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )

    model = RandomForestClassifier(
        n_estimators=200,
        max_depth=16,
        class_weight="balanced",
        random_state=42,
        n_jobs=-1,
    )
    model.fit(X_train, y_train)

    y_pred = model.predict(X_test)
    print("\n=== Classification report ===")
    print(classification_report(y_test, y_pred, digits=4))
    print("=== Confusion matrix ===")
    print(confusion_matrix(y_test, y_pred))

    MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, MODEL_PATH)

    meta = {
        "feature_columns": FEATURE_COLUMNS,
        "target": TARGET,
        "model": "RandomForestClassifier",
    }
    META_PATH.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nМодель: {MODEL_PATH}")


if __name__ == "__main__":
    main()