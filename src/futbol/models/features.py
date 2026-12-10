"""Listas de features permitidas por instante de decisión."""

# Modelo "puro" T−24/48 h: sin variables de mercado
PURE_FEATURES = ["elo_diff", "elo_home", "elo_away", "pi_home_h", "pi_home_a", "pi_away_h",
                 "pi_away_a", "pi_exp_gd", "rest_home", "rest_away", "rest_diff", "no_crowd"]
PI_FEATURES = ["pi_home_h", "pi_home_a", "pi_away_h", "pi_away_a", "pi_exp_gd"]

# Mercado pre (viernes/martes en la tarde). Disponible desde `pre_odds_disponible_desde`,
# DESPUÉS de decision_utc: un modelo que las use decide en `decision_mkt_utc` y solo predice
# partidos con `pre_odds_usable`. Nunca mezclarlas con el modelo puro de las 12:00 UTC.
MARKET_PRE_FEATURES = ["p_ref_pre_h", "p_ref_pre_d", "p_ref_pre_a"]

PRE_FEATURES = PURE_FEATURES + MARKET_PRE_FEATURES
