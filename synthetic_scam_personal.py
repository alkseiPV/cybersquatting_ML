"""
Generic-скам без привязки к бренду (support, verify, giveaway…): is_scam=1.
account_inn пустой — high_brand_similarity обычно 0, правило ИНН не срабатывает.
"""
import csv
import random
import re
from pathlib import Path

from features import load_campaigns, compute_features
from max_table import columns


SEED = 42
COUNT = 1500
OUTPUT = Path(__file__).parent / "data" / "scam_personal.csv"

# --- логины «пахнут» скамом (не кампании) ---
LOGIN_PARTS = (
    "support", "help", "official", "admin", "security", "verify", "verified",
    "giveaway", "bonus", "promo", "airdrop", "helpdesk", "service", "team",
    "customer", "care", "mod", "moderator", "info", "notify", "alert",
)
LOGIN_SUFFIX = ("", "1", "01", "24", "247", "2026", "2025", "bot", "_bot", "_ru")

# leet для логина
_LEET = {"a": "4", "e": "3", "i": "1", "o": "0", "s": "5", "t": "7"}

# --- display names ---
SCAM_DISPLAY = (
    "Служба поддержки",
    "Техподдержка",
    "Официальная поддержка",
    "Служба безопасности",
    "Администратор",
    "Модератор",
    "Официальная раздача",
    "Раздача призов",
    "Подтвердите аккаунт",
    "Верификация аккаунта",
    "⚠ Важное уведомление",
    "Срочное сообщение",
    "Customer Support",
    "Account Verification",
    "Security Service",
)

# --- «человек», но имя/логин скам ---
FIRST_NAMES = ("Иван", "Алексей", "Мария", "Анна", "Дмитрий", "Ольга", "Сергей")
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
    return re.sub(r"[^a-z0-9_]", "", s)


def apply_leet(s: str, rng: random.Random) -> str:
    chars = list(s)
    for i, ch in enumerate(chars):
        if ch in _LEET and rng.random() < 0.35:
            chars[i] = _LEET[ch]
    return "".join(chars)


def random_service_login(rng: random.Random) -> str:
    """@support_official_247"""
    n_parts = rng.randint(2, 3)
    parts = [rng.choice(LOGIN_PARTS) for _ in range(n_parts)]
    login = "_".join(parts) + rng.choice(LOGIN_SUFFIX)
    if rng.random() < 0.4:
        login = apply_leet(login, rng)
    if rng.random() < 0.3:
        login = rng.choice(("official_", "support_", "help_", "admin_")) + login
    login = re.sub(r"[^a-zA-Z0-9._-]", "", login)[:28]
    return f"@{login}"


def random_person_looks_scam(rng: random.Random) -> tuple[str, str]:
    """
    Обычный/случайный логин + имя от которого «пахнет».
    или скам-логин + нейтральное имя.
    """
    kind = rng.choice(("random_user", "scam_login_neutral_name", "name_scam"))

    if kind == "random_user":
        u = f"@user{rng.randint(1000, 999999)}"
        d = rng.choice(SCAM_DISPLAY)
        return u, d

    if kind == "scam_login_neutral_name":
        u = random_service_login(rng)
        first = rng.choice(FIRST_NAMES)
        d = rng.choice([first, f"{first} {rng.randint(1, 99)}"])
        return u, d

    # name_scam: похоже на человека, но display — support/official
    first = rng.choice(FIRST_NAMES)
    fi = translit_login(first)
    u = rng.choice([
        f"@{fi}",
        f"@{fi}_{rng.randint(1, 999)}",
        f"@{fi}_official",
        f"@admin_{fi}",
    ])
    d = rng.choice(SCAM_DISPLAY)
    return u, d


def random_scam_personal_pair(rng: random.Random) -> tuple[str, str]:
    """~70% сервисный логин, ~30% «человек»."""
    if rng.random() < 0.7:
        return random_service_login(rng), rng.choice(SCAM_DISPLAY)
    return random_person_looks_scam(rng)


def main():
    campaigns = load_campaigns()
    rng = random.Random(SEED)

    rows = []
    seen = set()
    while len(rows) < COUNT:
        u, d = random_scam_personal_pair(rng)
        key = (u.lower(), d.lower())
        if key in seen:
            continue
        seen.add(key)
        rows.append(compute_features(u, d, campaigns, is_scam=1, account_inn=""))

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with OUTPUT.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=columns, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)

    print(f"Готово: {len(rows)} -> {OUTPUT}")


if __name__ == "__main__":
    main()