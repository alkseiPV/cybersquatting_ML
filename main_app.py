"""Склейка CSV в data/train_all.csv (колонки из max_table.columns)."""
from pathlib import Path

import pandas as pd

from max_table import columns

DATA = Path(__file__).parent / "data"
PARTS = [
    "scam_synthetic.csv",
    "scam_personal.csv",
    "legit_personal.csv",
    "legit_campaign_bots.csv",
]

dfs = []
for name in PARTS:
    path = DATA / name
    if not path.exists():
        print(f"нет файла: {name}")
        continue
    dfs.append(pd.read_csv(path, encoding="utf-8-sig"))
    print(f"{name}: {len(dfs[-1])}")

if not dfs:
    raise SystemExit("Нет CSV — сначала генераторы.")

out = pd.concat(dfs, ignore_index=True)[columns]
out = out.drop_duplicates(
    subset=["username_raw", "display_name_raw", "account_inn"],
    keep="first",
)
out.to_csv(DATA / "train_all.csv", index=False, encoding="utf-8-sig")
print(f"train_all.csv: {len(out)}")
print(out["is_scam"].value_counts())
