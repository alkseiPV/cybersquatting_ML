import json
import re
from pathlib import Path

# порог «похож на бренд» — дальше сверяем ИНН
BRAND_SIMILARITY_THRESHOLD = 0.85
##########################################################################################################################
def levenshtein(a:str, b:str)->int:
    """Сколько правок, чтобы из a получить b. (левенштейн расстояние)"""
    if a == b:
        return 0
    if not a:
        return len(b)
    if not b:
        return len(a)
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a,1):
        curr = [i]
        for j, cb in enumerate(b,1):
            cost = 0 if ca == cb else 1
            curr.append(min(prev[j] + 1, curr[j - 1] + 1, prev[j-1] + cost))
        prev = curr
    return prev[-1]

def similarity_ratio(a:str, b:str)->float:
    """процентная оценка сходства двух строк по левенштейну"""
    dist = levenshtein(a, b)
    return  1 - dist/max(len(a), len(b),1)

##########################################################################################################################

def compact(s:str)->str:
    """ для сравнения слов без пробелов и дефисов - сплошняком"""
    return s.lower().replace(' ','').replace("-","").replace("_","")

def _login_similarity(login: str, ref: str) -> float:
    """Проверяем сходство логинов"""
    ratio = similarity_ratio(login, ref)
    """Доп условия, тк как если логины сходятся на большое количество символов в начале, то даже если в конце много лишних символов, схожесть с исходной компанией скорее всего будет мимикрией"""
    if len(ref) >= 5 and login.startswith(ref):
        return max(ratio, 0.95)
    if len(ref) >= 4 and ref in login:
        return max(ratio, 0.9)
    return ratio


def _login_references(c: dict) -> list[str]:
    """Все эталоны логина кампании: latin, slugs, ручные logins[]."""
    refs = [compact(c["latin"])]
    for slug in c.get("slugs") or []:
        s = compact(str(slug))
        if s:
            refs.append(s)
    for raw in c.get("logins") or []:
        s = compact(strip_at(str(raw)))
        if s:
            refs.append(s)
    return list(dict.fromkeys(refs))


def _metrics_for_campaign(c: dict, login: str, name: str) -> dict:
    """считаем метрики сходства для вводимых логина и никнейма"""
    camp_name_latin = c["latin"].lower()
    camp_name_orig = c["original"].lower()
    login_refs = _login_references(c)
    dist_login = min(levenshtein(login, ref) for ref in login_refs)
    dist_name = min(
        levenshtein(name, camp_name_orig),
        levenshtein(name, camp_name_latin),
    )
    ratio_login = max(_login_similarity(login, ref) for ref in login_refs)
    ratio_name = max(
        similarity_ratio(name, camp_name_orig),
        similarity_ratio(name, camp_name_latin),
    )
    return {
        "dist_login": dist_login,
        "dist_name": dist_name,
        "ratio_login": ratio_login,
        "ratio_name": ratio_name,
        "combined": 0.5 * ratio_login + 0.5 * ratio_name,
    }


def _campaign_label(c: dict) -> str:
    return f"{c['original']} | {c['latin']}"


def find_closest_campaign(username_norm: str, display_name_norm: str, campaigns: list) -> dict:
    """
    Три независимых выбора кампании:
      - best_by_login — только по @;
      - best_by_name — только по display name;
      - best_combined — 0.5*ratio_login + 0.5*ratio_name (для campaign_closest).

    Нужно для отдельной проверки скама по нику и логину. считаются часть метрик для модельки
    """
    login = compact(username_norm)
    name = display_name_norm.lower().strip()

    best_login_c = best_name_c = best_combined_c = campaigns[0]
    best_login_m = best_name_m = best_combined_m = _metrics_for_campaign(
        campaigns[0], login, name
    )

    for c in campaigns[1:]:
        m = _metrics_for_campaign(c, login, name)
        if m["ratio_login"] > best_login_m["ratio_login"]:
            best_login_c, best_login_m = c, m
        if m["ratio_name"] > best_name_m["ratio_name"]:
            best_name_c, best_name_m = c, m
        if m["combined"] > best_combined_m["combined"]:
            best_combined_c, best_combined_m = c, m

    ratio_max = max(best_login_m["ratio_login"], best_name_m["ratio_name"])
    return {
        "campaign_closest": _campaign_label(best_combined_c),
        "campaign_closest_by_login": _campaign_label(best_login_c),
        "campaign_closest_by_name": _campaign_label(best_name_c),
        "best_combined": best_combined_c,
        "best_by_login": best_login_c,
        "best_by_name": best_name_c,
        "dist_u": best_login_m["dist_login"],
        "dist_n": best_name_m["dist_name"],
        "ratio_u": best_login_m["ratio_login"],
        "ratio_n": best_name_m["ratio_name"],
        "ratio_max": ratio_max,
        "combined_m": best_combined_m,
    }


def apply_product_inn_rule(row: dict, account_inn) -> tuple[int | None, str]:
    """
    Правило ВНЕ модели. если вводимый логин-никнейм сильно похожи на одну из кампаний, то решение принимаем по вводимому ИНН, сходится ли он с источником истины.
    pred: 0 легит, 1 скам, None — оставить модель.
    """
    acc = normalize_inn(account_inn) if account_inn is not None else ""
    if not acc:
        return None, ""

    thr = BRAND_SIMILARITY_THRESHOLD
    force_scam = False
    force_legit = False
    notes: list[str] = []

    if row.get("high_brand_similarity_name"):
        camp_inn = row.get("campaign_inn_by_name") or ""
        if row.get("inn_matches_campaign_name"):
            force_legit = True
            notes.append("имя бренда, ИНН совпал")
        elif camp_inn:
            force_scam = True
            notes.append("имя бренда, ИНН чужой")

    if row.get("high_brand_similarity_login"):
        camp_inn = row.get("campaign_inn_by_login") or ""
        if row.get("inn_matches_campaign_login"):
            force_legit = True
            notes.append("логин бренда, ИНН совпал")
        elif camp_inn:
            force_scam = True
            notes.append("логин бренда, ИНН чужой")

    if force_scam:
        return 1, " (" + "; ".join(notes) + ")"
    if force_legit and not force_scam:
        return 0, " (" + "; ".join(notes) + ")"
    return None, ""


def normalize_inn(inn) -> str:
    """Только цифры ИНН."""
    if inn is None:
        return ""
    s = str(inn).strip()
    if not s or s.lower() == "nan":
        return ""
    return re.sub(r"\D", "", s.split(".")[0])


def pick_wrong_inn(campaigns: list, target: dict) -> str:
    """взять случайный инн другой кампании, для обучения в модели правила "чужой инн, но совпадающее имя" """
    target_inn = normalize_inn(target.get("inn"))
    pool = [
        normalize_inn(c.get("inn"))
        for c in campaigns
        if normalize_inn(c.get("inn")) and normalize_inn(c.get("inn")) != target_inn
    ]
    if not pool:
        return ""
    import random

    return random.choice(pool)


##########################################################################################################################

def load_campaigns():
    path = Path(__file__).parent/ "legit_campaigns.json"
    with path.open(encoding='utf-8') as f:
        return json.load(f)

##########################################################################################################################

def strip_at(username:str) -> str:
    return username.strip().lstrip("@")

_CYR_TO_LAT = str.maketrans({    "а": "a", "в": "b", "с": "c", "е": "e", "ё": "e",
    "н": "h", "і": "i", "ї": "i", "к": "k", "м": "m",
    "о": "o", "р": "p", "т": "t", "у": "y", "х": "x",
    "ь": "",  "ъ": "",  "ы": "y", })
_LEET = str.maketrans({
    "0": "o", "1": "i", "3": "e", "4": "a", "5": "s",
    "6": "g", "7": "t", "8": "b", "9": "g",
    "@": "a", "$": "s", "!": "i", "|": "l",
})

def normalize_username(username:str) -> str:
    s = strip_at(username).lower()
    s = s.translate(_CYR_TO_LAT) # сначала меж языковые символы
    s = s.translate(_LEET) # потом цифры-буквы.
    return s

def normalize_display_name(name: str) -> str:
    return " ".join(name.strip().lower().split())

##########################################################################################################################

LOGIN_MARKERS = (
    # EN suffix / glued
    "bot", "robot", "helper",
    "bot", "robot", "helper",
    "official", "oficial", "officia", "offic", "oficia",
    "verify", "verified", "verification", "verif", "verifi",
    "support", "supprt", "suppor", "suppo", "supp",
    "help", "helper", "hel", "assistance",
    "official", "oficial", "verify", "verified", "verification",
    "support", "supprt", "help", "helper", "assistance",
    "admin", "administrator", "moderator", "mod",
    "service", "services", "channel", "news", "info", "contact",
    "security", "secure", "team", "care", "client", "cs",
    "promo", "giveaway", "bonus", "reward", "airdrop",
    "online", "247", "24x7",
    # RU (в norm после CYR_TO_LAT часть уже латиницей, часть — кириллица в raw)
    "бот", "официал", "официальный", "поддержк", "помощ", "служб",
    "вериф", "админ", "модер", "канал", "сервис", "безопас",
    "раздач", "акци", "бонус", "подар",
)
# префиксы с разделителем
SCAM_PREFIXES = (
    "official_", "oficial_", "verify_", "verified_",
    "support_", "supprt_", "help_", "helper_",
    "admin_", "mod_", "service_", "bot_", "telegram_", "tg_",
    "real_", "legit_", "original_", "true_",
    "официал_", "поддержк_", "бот_", "служб_", "вериф_",
    "безопас_", "админ_",
    "official_", "oficial_", "officia_", "offic_", "oficia_",
    "verify_", "verified_", "verif_", "verifi_",
    "support_", "supprt_", "suppor_", "suppo_", "help_", "helper_", "hel_",
    "admin_", "mod_", "service_", "bot_", "telegram_", "tg_",
)
# в имени (подстрока, lower)
NAME_OFFICIAL = ("official", "oficial", "официал", "легитим", "настоящ")
NAME_BOT = ("bot", "бот", "робот")
NAME_SUPPORT = (
    "support", "supprt", "help", "helper", "assistance", "care",
    "поддержк", "помощ", "служб", "консультац", "оператор",
)
NAME_VERIFIED = (
    "verified", "verify", "verification", "вериф", "подтвержд",
    "check", "галоч",  # «с галочкой» в тексте
)
LEET_CHARS = set("013456789@$!|")

def _contains_marker(s: str, markers: tuple[str, ...]) -> bool:
    return  any(m in s for m in markers)

def login_flags(username:str, username_norm:str, campaign_latin: str):
    """делаем метрики логина"""
    body = strip_at(username)
    low = body.lower()
    c_login = compact(username_norm)
    c_camp = compact(campaign_latin)

    return {
        "has_underscore": int("_" in body),
        "has_dot": int("." in body),
        "has_hyphen": int("-" in body),
        "num_special": sum(ch in "._-" for ch in body),
        # суффикс ИЛИ маркер внутри (sberbank_official, sberbankbot)
        "has_bot_suffix": int(
            any(low.endswith(m) or low.endswith(f"_{m}") for m in LOGIN_MARKERS)
            or _contains_marker(c_login, LOGIN_MARKERS)
        ),
        # префикс в norm/raw ИЛИ маркер с подчёркиванием
        "has_scam_prefix": int(
            any(p in username_norm for p in SCAM_PREFIXES)
            or any(p in low for p in SCAM_PREFIXES)
            or _contains_marker(c_login, tuple(m + "_" for m in LOGIN_MARKERS if not m.endswith("_")))
        ),
        "ends_with_digit": int(bool(body) and body[-1].isdigit()),
        "length_after_at": len(body),
        "length_difference": abs(len(c_login) - len(c_camp)),
    }

def name_flags(display_name_norm: str, display_name_raw: str):
    """делаем метрики имени"""
    n = display_name_norm
    raw = display_name_raw.lower()
    blob = f"{n} {raw}"
    return {
        "name_has_official": int(_contains_marker(blob, NAME_OFFICIAL)),
        "name_has_bot": int(_contains_marker(blob, NAME_BOT)),
        "name_has_support": int(_contains_marker(blob, NAME_SUPPORT)),
        "name_has_verified": int(_contains_marker(blob, NAME_VERIFIED)),
        "name_word_count": len(n.split()) if n else 0,
        "name_length": len(display_name_raw),
    }

def leet_stats(username:str):
    """считает количество цифр и спец символов в строке"""
    body = strip_at(username).lower()
    score = sum(1 for ch in body if ch in LEET_CHARS)
    ratio = score / len(body) if body else 0
    return score, round(ratio,4)

##########################################################################################################################

def compute_features(
    username,
    display_name,
    campaigns,
    is_scam=None,
    account_inn=None,
):
    """Финальная функция вычисления большинства метрик и их записи."""
    username_raw = username if username.startswith("@") else f"@{strip_at(username)}"
    display_name_raw = display_name.strip()
    username_norm = normalize_username(username)
    display_name_norm = normalize_display_name(display_name_raw)
    match = find_closest_campaign(username_norm, display_name_norm, campaigns)

    ratio_u = match["ratio_u"]
    ratio_n = match["ratio_n"]
    ratio_max = match["ratio_max"]

    inn_by_login = normalize_inn(match["best_by_login"].get("inn"))
    inn_by_name = normalize_inn(match["best_by_name"].get("inn"))
    inn_combined = normalize_inn(match["best_combined"].get("inn"))
    acc_inn = normalize_inn(account_inn) if account_inn is not None else ""

    high_name = int(ratio_n >= BRAND_SIMILARITY_THRESHOLD)
    high_login = int(ratio_u >= BRAND_SIMILARITY_THRESHOLD)
    inn_match_name = int(bool(acc_inn) and bool(inn_by_name) and acc_inn == inn_by_name)
    inn_match_login = int(bool(acc_inn) and bool(inn_by_login) and acc_inn == inn_by_login)

    campaign_latin = match["best_combined"]["latin"]
    leet_score, leet_ratio = leet_stats(username)
    flags_login = login_flags(username, username_norm, campaign_latin)
    flags_name = name_flags(display_name_norm, display_name_raw)
    brand_ratio_gap = round(ratio_n - ratio_u, 4)

    row = {
        "username_raw": username_raw,
        "username_norm": username_norm,
        "display_name_raw": display_name_raw,
        "display_name_norm": display_name_norm,
        "campaign_closest": match["campaign_closest"],
        "campaign_closest_by_login": match["campaign_closest_by_login"],
        "campaign_closest_by_name": match["campaign_closest_by_name"],
        "campaign_inn": inn_combined,
        "campaign_inn_by_login": inn_by_login,
        "campaign_inn_by_name": inn_by_name,
        "account_inn": acc_inn,
        "inn_matches_campaign": int(inn_match_name or inn_match_login),
        "inn_matches_campaign_name": inn_match_name,
        "inn_matches_campaign_login": inn_match_login,
        "high_brand_similarity": int(high_name or high_login),
        "high_brand_similarity_name": high_name,
        "high_brand_similarity_login": high_login,
        "min_levenshtein_username": match["dist_u"],
        "min_levenshtein_display_name": match["dist_n"],
        "levenshtein_ratio_username": round(ratio_u, 4),
        "levenshtein_ratio_display_name": round(ratio_n, 4),
        "levenshtein_ratio_max": round(ratio_max, 4),
        "brand_ratio_gap": brand_ratio_gap,
        "leet_score": leet_score,
        "leet_ratio": leet_ratio,
        **flags_login,
        **flags_name,
        "is_scam": is_scam,
    }
    return row

if __name__ == "__main__":
    camps = load_campaigns()
    row = compute_features(
        "@romaska123", "Сбербанк", camps, account_inn="123213213213"
    )
    pred, note = apply_product_inn_rule(row, "123213213213")
    print("romaska+Сбер:", pred, note)
    print("by_name:", row["campaign_closest_by_name"], row["high_brand_similarity_name"])
    row2 = compute_features(
        "@sberbank_official", "Иван Петров", camps, account_inn="7707083893"
    )
    pred2, note2 = apply_product_inn_rule(row2, "7707083893")
    print("sber login+Иван:", pred2, note2)
