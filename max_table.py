import pandas as pd

# Финальный список всех столбцов (логин + имя)
columns = [
    'username_raw',                    # логин как есть
    'username_norm',                   # нормализованный логин
    'display_name_raw',                # имя аккаунта как есть
    'display_name_norm',               # нормализованное имя
    'campaign_closest',                # ближайшая кампания (0.5*логин + 0.5*имя)
    'campaign_closest_by_login',       # ближайшая кампания только по @
    'campaign_closest_by_name',        # ближайшая кампания только по display name
    'min_levenshtein_username',        # расстояние Левенштейна по логину (к best_by_login)
    'min_levenshtein_display_name',    # расстояние Левенштейна по имени (к best_by_name)
    'levenshtein_ratio_username',      # похожесть 0-1 ТОЛЬКО по логину
    'levenshtein_ratio_display_name',  # похожесть 0-1 ТОЛЬКО по имени
    'levenshtein_ratio_max',           # max(ratio логина, ratio имени)
    'leet_score',                      # leet-замены в логине
    'leet_ratio',                      # доля leet-замен
    'has_underscore',                  # есть _ в логине
    'has_dot',                         # есть . в логине
    'has_hyphen',                      # есть - в логине
    'num_special',                     # кол-во спецсимволов в логине
    'has_bot_suffix',                  # логин заканчивается на bot/official и т.п.
    'has_scam_prefix',                 # логин содержит scam-префиксы
    'ends_with_digit',                 # логин заканчивается цифрой
    'length_after_at',                 # длина логина без @
    'length_difference',               # разница длины логина с latin кампании (combined)
    'name_has_official',               # имя содержит "официальный"/official
    'name_has_bot',                    # имя содержит "бот"/bot
    'name_has_support',                # имя содержит "поддержка"/support/help
    'name_has_verified',               # имя содержит "верифицированный"/verified
    'name_word_count',                 # количество слов в имени
    'name_length',                     # длина имени
    'brand_ratio_gap',                 # ratio имени − ratio логина
    'campaign_inn',                    # ИНН кампании (combined)
    'campaign_inn_by_login',           # ИНН бренда, к которому тянет @
    'campaign_inn_by_name',            # ИНН бренда, к которому тянет display name
    'account_inn',                     # Вводимый ИНН
    'inn_matches_campaign',            # 1 = account_inn совпал с login- или name-брендом
    'inn_matches_campaign_login',      # 1 = ИНН совпал с campaign_inn_by_login
    'inn_matches_campaign_name',       # 1 = ИНН совпал с campaign_inn_by_name
    'high_brand_similarity',           # 1 = ratio логина или имени >= порога (0.85)
    'high_brand_similarity_login',     # 1 = @ похож на бренд >= порога
    'high_brand_similarity_name',      # 1 = display name похож на бренд >= порога
    'is_scam',                         # 1 = скам, 0 = не скам
]

if __name__ == "__main__":
    df_template = pd.DataFrame(columns=columns)
    df_template.to_csv(
        "empty_squatting_dataset_template_FULL.csv",
        index=False,
        encoding="utf-8-sig",
    )
    print("Пустая таблица: empty_squatting_dataset_template_FULL.csv")
    print(f"Столбцов: {len(columns)}")
