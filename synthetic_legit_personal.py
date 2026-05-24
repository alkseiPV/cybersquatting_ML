"""
Легитимные личные аккаунты (не бренды): is_scam=0.

account_inn пустой — не похожи на squatting кампании, ИНН не проверяем.

Запуск: python synthetic_legit_personal.py
"""
import csv
import random
from pathlib import Path

from features import load_campaigns, compute_features
from max_table import columns

SEED = 42
COUNT = 2000   # сколько людей нагенерить
OUTPUT = Path(__file__).parent / "data" / "legit_personal.csv"

FIRST_NAMES = (
    "Иван", "Анна", "Дмитрий", "Мария", "Алексей", "Елена", "Сергей", "Ольга",
    "Андрей", "Наталья", "Михаил", "Татьяна", "Павел", "Екатерина", "Никита",
    "Юлия", "Артём", "Дарья", "Максим", "Полина", "Кирилл", "Алина", "Роман",
    "Виктория", "Игорь", "София", "Владимир", "Ксения", "Олег", "Валерия",
)

LAST_NAMES = (
    "Иванов", "Петров", "Сидоров", "Смирнов", "Кузнецов", "Попов", "Васильев",
    "Новиков", "Морозов", "Волков", "Соколов", "Лебедев", "Козлов", "Новикова",
    "Егоров", "Павлов", "Семёнов", "Голубев", "Виноградов", "Богданов", "Воробьёв",
    "Фёдоров", "Михайлов", "Беляев", "Тарасов", "Белов", "Комаров", "Орлов", "Киселёв",
)

# транслит для логина (только a-z и _)
_TRANSLIT = {
    "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ё": "e",
    "ж": "zh", "з": "z", "и": "i", "й": "y", "к": "k", "л": "l", "м": "m",
    "н": "n", "о": "o", "п": "p", "р": "r", "с": "s", "т": "t", "у": "u",
    "ф": "f", "х": "h", "ц": "ts", "ч": "ch", "ш": "sh", "щ": "sch",
    "ъ": "", "ы": "y", "ь": "", "э": "e", "ю": "yu", "я": "ya",
}


def translit_login(text: str) -> str:
    out = []
    for ch in text.lower():
        out.append(_TRANSLIT.get(ch, ch))
    s = "".join(out)
    s = "".join(c if c.isalnum() or c == "_" else "_" for c in s)
    while "__" in s:
        s = s.replace("__", "_")
    return s.strip("_")


def random_person_pair(rng: random.Random) -> tuple[str, str]:
    first = rng.choice(FIRST_NAMES)
    last = rng.choice(LAST_NAMES)

    # варианты display name
    display = rng.choice([
        f"{first} {last}",
        f"{first} {last[0]}.",
        f"{first}",
    ])

    # варианты логина
    fi = translit_login(first)
    la = translit_login(last)
    login_style = rng.choice([
        f"{fi}_{la}",
        f"{fi}{la}",
        f"{fi}_{la[0]}",
        f"{fi}{rng.randint(1, 999)}",
        f"{fi}_{rng.randint(1, 99)}",
    ])
    username = f"@{login_style[:24]}"

    return username, display


def main():
    campaigns = load_campaigns()  # нужен только для find_closest_campaign внутри features
    rng = random.Random(SEED)

    rows = []
    seen = set()
    while len(rows) < COUNT:
        u, d = random_person_pair(rng)
        key = (u.lower(), d.lower())
        if key in seen:
            continue
        seen.add(key)
        # личный аккаунт — без ИНН кампании
        rows.append(compute_features(u, d, campaigns, is_scam=0, account_inn=""))

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with OUTPUT.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=columns, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)

    print(f"Готово: {len(rows)} -> {OUTPUT}")


if __name__ == "__main__":
    main()