"""
Веб-интерфейс проверки squatting.

Запуск:
    streamlit run app.py
"""
from __future__ import annotations

import json
from pathlib import Path

import joblib
import pandas as pd
import streamlit as st

from features import (
    BRAND_SIMILARITY_THRESHOLD,
    apply_product_inn_rule,
    compute_features,
    load_campaigns,
)

ROOT = Path(__file__).parent
MODEL_PATH = ROOT / "models" / "rf_scam.joblib"
META_PATH = ROOT / "models" / "model_meta.json"


@st.cache_resource
def _load_model():
    if not MODEL_PATH.exists():
        return None, None, None
    model = joblib.load(MODEL_PATH)
    meta = json.loads(META_PATH.read_text(encoding="utf-8"))
    campaigns = load_campaigns()
    return model, meta["feature_columns"], campaigns


def _predict(username: str, display_name: str, account_inn: str | None) -> dict:
    model, feature_columns, campaigns = _load_model()
    row = compute_features(
        username, display_name, campaigns, is_scam=None, account_inn=account_inn
    )
    X = pd.DataFrame([row])[feature_columns].fillna(0)
    proba = model.predict_proba(X)[0]
    classes = list(model.classes_)
    p_scam = float(proba[classes.index(1)] if 1 in classes else proba[-1])
    pred = int(p_scam >= 0.5)
    override, inn_note = apply_product_inn_rule(row, account_inn)
    if override is not None:
        pred = override
    return {
        "pred": pred,
        "p_scam": p_scam,
        "inn_note": inn_note,
        "row": row,
        "feature_columns": feature_columns,
    }


def main() -> None:
    st.set_page_config(page_title="Squatting — проверка", layout="centered")
    st.title("Проверка аккаунта")
    st.caption("Логин, display name и ИНН владельца бота")

    model, _, _ = _load_model()
    if model is None:
        st.error("Модель не найдена. Сначала запусти: `python train_model.py`")
        st.stop()

    username = st.text_input("Логин (@username)", value="@")
    display_name = st.text_input("Отображаемое имя")
    account_inn = st.text_input("ИНН владельца бота (10 цифр)", placeholder="необязательно")

    if st.button("Проверить", type="primary"):
        if not username.strip() or not display_name.strip():
            st.warning("Заполни логин и имя.")
            st.stop()

        inn_val = account_inn.strip() or None
        out = _predict(username.strip(), display_name.strip(), inn_val)
        pred = out["pred"]
        p_scam = out["p_scam"]
        inn_note = out["inn_note"]
        row = out["row"]

        if pred == 1:
            st.error(f"**СКАМ** ({p_scam:.0%}){inn_note}")
        else:
            st.success(f"**Похоже на легит** ({1 - p_scam:.0%}){inn_note}")

        with st.expander("Детали", expanded=True):
            st.markdown(
                f"""
| | |
|---|---|
| **campaign_closest** | {row['campaign_closest']} |
| по логину | {row.get('campaign_closest_by_login', '')} |
| по имени | {row.get('campaign_closest_by_name', '')} |
| campaign_inn (имя) | {row.get('campaign_inn_by_name', '')} |
| campaign_inn (логин) | {row.get('campaign_inn_by_login', '')} |
| account_inn | {row.get('account_inn', '')} |
| inn_matches (имя) | {row.get('inn_matches_campaign_name', '')} |
| inn_matches (логин) | {row.get('inn_matches_campaign_login', '')} |
| high_brand (имя, ≥{BRAND_SIMILARITY_THRESHOLD}) | {row.get('high_brand_similarity_name', '')} |
| high_brand (логин) | {row.get('high_brand_similarity_login', '')} |
| levenshtein_ratio_max | {row['levenshtein_ratio_max']} |
| brand_ratio_gap | {row.get('brand_ratio_gap', '')} |
"""
            )
            st.subheader("Фичи модели")
            feat_rows = [
                {"feature": col, "value": row[col]} for col in out["feature_columns"]
            ]
            st.dataframe(feat_rows, use_container_width=True, hide_index=True)


if __name__ == "__main__":
    main()
