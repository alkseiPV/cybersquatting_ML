"""
Синтетический скам под кампании (is_scam=1).

Правило :
  high_brand_similarity + account_inn != campaign_inn → скам.

Что генерируется:
  — мутации логина/имени по latin ;
  — кросс-бренд (чужой логин + имя бренда);
  — «Ромашка»: имя бренда + чужой ИНН;
  — если в JSON есть logins[]: тот же @ + имя бренда + чужой ИНН (украденный официальный логин).

account_inn: чужой ИНН из справочника (pick_wrong_inn).

"""
import csv
import random
import re
from pathlib import Path

from features import load_campaigns, compute_features, normalize_inn, pick_wrong_inn
from max_table import columns

SEED = 42
OUTPUT_CSV = Path(__file__).parent / "data" / "scam_synthetic.csv"

_LEET = {"a": "4", "e": "3", "i": "1", "o": "0", "s": "5", "t": "7"}
_HOMO = str.maketrans("aecopxy", "аесорху")

_FULL_SUFFIXES = (
    "", "_bot", "_official", "_support", "_help", "_verify", "_verified",
    "bot", "official", "_ru", "01", "24",
)
_TRUNCATED_SUFFIXES = (
    "_officia", "_offic", "_oficia", "_oficial",
    "_suppor", "_suppo", "_supprt", "_supp",
    "_verif", "_verifi", "_ver",
    "_hel", "_hp", "_adm", "_mod",
    "_bo", "_bt", "_chn",
)
_TRUNCATED_PREFIXES = (
    "officia_", "offic_", "oficia_", "oficial_",
    "suppor_", "suppo_", "verif_", "verifi_", "hel_", "adm_",
)

_CLEAN_DISPLAY = (
    "{brand}",
    "«{brand}»",
    "{brand} ·",
    "{brand} |",
    "{brand} —",
    "{brand} ✓",
    "{brand} • онлайн",
)

_LOUD_DISPLAY = (
    "Официальный {brand}",
    "{brand} Official",
    "Бот {brand}",
    "{brand} Support",
    "Поддержка {brand}",
    "{brand} — верифицирован",
    "Служба поддержки {brand}",
    "⚠ {brand} Official",
)

# функция, сколько раз на 1 кампанию
_STRATEGIES = [
    ("quiet", 4),
    ("truncated", 3),
    ("delete_login", 3),
    ("delete_display", 2),
    ("loud", 2),
    ("both_delete", 2),
]


def latin_base(campaign: dict) -> str:
    return re.sub(r"[^a-z0-9]", "", campaign["latin"].lower())


def delete_one_char(text: str, rng: random.Random) -> str:
    if len(text) < 4:
        return text
    i = rng.randint(0, len(text) - 1)
    return text[:i] + text[i + 1:]


def mutate_typo(s: str, rng: random.Random) -> str:
    if len(s) < 4:
        return s
    i = rng.randint(0, len(s) - 1)
    if rng.random() < 0.45:
        return s[:i] + s[i + 1:]
    return s[: i + 1] + s[i] + s[i + 1:]


def mutate_leet(s: str, rng: random.Random, rate: float = 0.35) -> str:
    chars = list(s)
    for i, ch in enumerate(chars):
        if ch in _LEET and rng.random() < rate:
            chars[i] = _LEET[ch]
    return "".join(chars)


def mutate_homoglyph(s: str, rng: random.Random) -> str:
    if rng.random() < 0.35:
        return s.translate(_HOMO)
    return s


def mutate_separator(s: str, rng: random.Random) -> str:
    if len(s) < 5:
        return s
    i = rng.randint(1, len(s) - 2)
    return s[:i] + rng.choice(("_", ".")) + s[i:]


def crooked_latin(base: str, rng: random.Random) -> str:
    s = base
    for fn in (mutate_typo, mutate_leet, mutate_homoglyph, mutate_separator):
        if rng.random() < 0.7:
            s = fn(s, rng)
    return s


def attach_affix(base: str, rng: random.Random, *, truncated_bias: float) -> str:
    if rng.random() < truncated_bias:
        if rng.random() < 0.4:
            return rng.choice(_TRUNCATED_PREFIXES) + base
        return base + rng.choice(_TRUNCATED_SUFFIXES)
    return base + rng.choice(_FULL_SUFFIXES + _TRUNCATED_SUFFIXES)


def build_login(campaign: dict, rng: random.Random, *, truncated: bool = False) -> str:
    base = latin_base(campaign) or "brand"
    s = crooked_latin(base, rng)
    s = attach_affix(s, rng, truncated_bias=0.75 if truncated else 0.3)
    s = re.sub(r"[^a-zA-Z0-9._-]", "", s)[:32]
    return f"@{s}"


def display_clean(campaign: dict, rng: random.Random) -> str:
    return rng.choice(_CLEAN_DISPLAY).format(brand=campaign["original"])


def display_loud(campaign: dict, rng: random.Random) -> str:
    return rng.choice(_LOUD_DISPLAY).format(brand=campaign["original"])


def pair_quiet(c: dict, rng: random.Random) -> tuple[str, str]:
    return build_login(c, rng), display_clean(c, rng)


def pair_truncated(c: dict, rng: random.Random) -> tuple[str, str]:
    login = build_login(c, rng, truncated=True)
    disp = display_clean(c, rng) if rng.random() < 0.7 else display_loud(c, rng)
    return login, disp


def pair_delete_login(c: dict, rng: random.Random) -> tuple[str, str]:
    body = build_login(c, rng, truncated=rng.random() < 0.4).lstrip("@")
    body = delete_one_char(body, rng)
    login = f"@{body[:32]}"
    disp = display_clean(c, rng) if rng.random() < 0.65 else display_loud(c, rng)
    return login, disp


def pair_delete_display(c: dict, rng: random.Random) -> tuple[str, str]:
    return build_login(c, rng), delete_one_char(c["original"], rng)


def pair_loud(c: dict, rng: random.Random) -> tuple[str, str]:
    return build_login(c, rng), display_loud(c, rng)


def pair_both_delete(c: dict, rng: random.Random) -> tuple[str, str]:
    body = delete_one_char(build_login(c, rng, truncated=True).lstrip("@"), rng)
    return f"@{body[:32]}", delete_one_char(c["original"], rng)


_GENERATORS = {
    "quiet": pair_quiet,
    "truncated": pair_truncated,
    "delete_login": pair_delete_login,
    "delete_display": pair_delete_display,
    "loud": pair_loud,
    "both_delete": pair_both_delete,
}

def pick_other(campaigns: list, target: dict, rng: random.Random) -> dict:
    others = [c for c in campaigns if c["latin"] != target["latin"]]
    return rng.choice(others) if others else target


def scam_account_inn(target: dict, campaigns: list) -> str:
    """Чужой ИНН для обучения правила сверки (если в пуле есть inn)."""
    return pick_wrong_inn(campaigns, target)


def login_from_json(campaign: dict, rng: random.Random) -> str | None:
    logins = campaign.get("logins") or []
    if not logins:
        return None
    raw = rng.choice(logins)
    return raw if str(raw).startswith("@") else f"@{raw}"


def pair_wrong_login_brand_display(
    target: dict, decoy: dict, rng: random.Random
) -> tuple[str, str]:
    """
    Логин от чужой кампании (Ростелеком), ник — целевой бренд (Альфа-Банк).
    Как @rostelekom_ + Альфа-Банк.
    """
    login = build_login(decoy, rng, truncated=rng.random() < 0.5)
    if rng.random() < 0.4:
        # homoglyph в конце: rostelecom_а
        body = login.lstrip("@")
        body = body + rng.choice(["а", "е", "о", "р"])
        login = f"@{body[:32]}"
    display = display_clean(target, rng)
    if rng.random() < 0.35:
        display = target["original"].lower()  # «альфа банк», «ростелеком»
    return login, display


def pair_brand_login_wrong_display(
    target: dict, decoy: dict, rng: random.Random
) -> tuple[str, str]:
    """Логин целевого бренда (из JSON или latin), имя — чужое."""
    json_login = login_from_json(target, rng)
    login = json_login or build_login(target, rng)
    if json_login is None and rng.random() < 0.5:
        login = f"@{latin_base(target)}"
    display = rng.choice([
        decoy["original"],
        decoy["original"].lower(),
        display_clean(decoy, rng),
    ])
    return login, display


def pair_random_login_brand_display(target: dict, rng: random.Random) -> tuple[str, str]:
    """Совсем левый логин + имя бренда."""
    login = rng.choice([
        f"@user{rng.randint(1000, 999999)}",
        f"@admin{rng.randint(10, 999)}",
        f"@support{rng.randint(10, 999)}",
        f"@{rng.choice(['info', 'help', 'service'])}{rng.randint(1, 99)}",
    ])
    return login, display_clean(target, rng)


_STOLEN_LEET = {"a": "4", "e": "3", "i": "1", "o": "0", "s": "5"}


def mutate_stolen_login(login: str, rng: random.Random) -> str:
    body = login.lstrip("@")
    if rng.random() < 0.5:
        chars = list(body)
        for i, ch in enumerate(chars):
            if ch in _STOLEN_LEET and rng.random() < 0.3:
                chars[i] = _STOLEN_LEET[ch]
        body = "".join(chars)
    if rng.random() < 0.25 and len(body) > 4:
        i = rng.randint(0, len(body) - 1)
        body = body[:i] + body[i + 1 :]
    return f"@{body[:32]}"


def pairs_stolen_official_logins(
    campaign: dict, campaigns: list, rng: random.Random
) -> list[tuple[str, str, str]]:
    """
    Украденный @ из logins[] + display как у бренда + account_inn чужой.
    Плюс «громкие» имена (Официальный X) — модель учится: без своего ИНН это скам.
    """
    wrong_inn = scam_account_inn(campaign, campaigns)
    if not wrong_inn or not campaign.get("logins"):
        return []
    brand = campaign["original"]
    out: list[tuple[str, str, str]] = []
    displays = [brand, brand.lower()] + [
        t.format(brand=brand) for t in _LOUD_DISPLAY[:4]
    ]
    for raw in campaign["logins"]:
        login = raw if str(raw).startswith("@") else f"@{raw}"
        for disp in displays:
            out.append((login, disp, wrong_inn))
        out.append((mutate_stolen_login(login, rng), brand, wrong_inn))
    return out


def pairs_json_login_loud_scam(
    campaign: dict, campaigns: list, rng: random.Random
) -> list[tuple[str, str, str]]:
    """Официальный @ из JSON + «Официальный {бренд}» + чужой ИНН."""
    wrong_inn = scam_account_inn(campaign, campaigns)
    login = login_from_json(campaign, rng)
    if not wrong_inn or not login:
        return []
    brand = campaign["original"]
    return [
        (login, display_loud(campaign, rng), wrong_inn),
        (login, brand, wrong_inn),
    ]


def pair_inn_mismatch_brand(
    target: dict, campaigns: list, rng: random.Random
) -> tuple[str, str, str]:
    """ООО «Ромашка»: чистое имя бренда + левый/кривой логин + чужой ИНН."""
    wrong_inn = scam_account_inn(target, campaigns)
    login = build_login(target, rng, truncated=rng.random() < 0.4)
    display = rng.choice([target["original"], target["original"].lower()])
    return login, display, wrong_inn


def generate_pairs_for_campaign(
    campaign: dict, campaigns: list, rng: random.Random
) -> list[tuple[str, str]]:
    pairs = []
    for name, count in _STRATEGIES:
        fn = _GENERATORS[name]
        for _ in range(count):
            pairs.append(fn(campaign, rng))
    return pairs


def generate_cross_pairs(
    campaigns: list, rng: random.Random
) -> list[tuple[str, str, str | None]]:
    """Кросс-бренд + неверный ИНН при похожем имени."""
    triples: list[tuple[str, str, str | None]] = []
    for target in campaigns:
        decoy = pick_other(campaigns, target, rng)
        acc = normalize_inn(decoy.get("inn")) or scam_account_inn(target, campaigns)
        triples.append((*pair_wrong_login_brand_display(target, decoy, rng), acc))
        triples.append(
            (*pair_brand_login_wrong_display(target, decoy, rng), scam_account_inn(target, campaigns))
        )
        triples.append(
            (*pair_random_login_brand_display(target, rng), scam_account_inn(target, campaigns))
        )
        u, d, wrong_inn = pair_inn_mismatch_brand(target, campaigns, rng)
        triples.append((u, d, wrong_inn))
    return triples


def generate_all_pairs(campaigns: list, seed: int) -> list[tuple[str, str, str | None]]:
    rng = random.Random(seed)
    out = []
    seen = set()

    for c in campaigns:
        wrong_inn = scam_account_inn(c, campaigns)
        for u, d in generate_pairs_for_campaign(c, campaigns, rng):
            key = (u.lower(), d.lower())
            if key not in seen:
                seen.add(key)
                out.append((u, d, wrong_inn))
        for u, d, acc_inn in pairs_stolen_official_logins(c, campaigns, rng):
            key = (u.lower(), d.lower())
            if key not in seen:
                seen.add(key)
                out.append((u, d, acc_inn))
        for u, d, acc_inn in pairs_json_login_loud_scam(c, campaigns, rng):
            key = (u.lower(), d.lower())
            if key not in seen:
                seen.add(key)
                out.append((u, d, acc_inn))

    for u, d, acc_inn in generate_cross_pairs(campaigns, rng):
        key = (u.lower(), d.lower())
        if key not in seen:
            seen.add(key)
            out.append((u, d, acc_inn))

    rng.shuffle(out)
    return out

def main():
    campaigns = load_campaigns()
    print(f"Кампаний: {len(campaigns)}")
    print(f"Вариантов на кампанию: {sum(n for _, n in _STRATEGIES)}")

    pairs = generate_all_pairs(campaigns, SEED)
    print(f"Уникальных пар: {len(pairs)}")
    print("Считаем фичи...")

    rows = []
    for i, (u, d, acc_inn) in enumerate(pairs):
        if i and i % 500 == 0:
            print(f"  {i}/{len(pairs)}")
        rows.append(
            compute_features(u, d, campaigns, is_scam=1, account_inn=acc_inn or None)
        )

    OUTPUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    with OUTPUT_CSV.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=columns, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    print(f"Сохранено: {OUTPUT_CSV}")


if __name__ == "__main__":
    main()