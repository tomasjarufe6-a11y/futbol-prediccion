"""Listas de features permitidas por instante de decisión."""

# Modelo "puro" T−24/48 h: sin variables de mercado
PURE_FEATURES = ["elo_diff", "elo_home", "elo_away", "pi_home_h", "pi_home_a", "pi_away_h",
                 "pi_away_a", "pi_exp_gd", "rest_home", "rest_away", "rest_diff", "no_crowd"]
PI_FEATURES = ["pi_home_h", "pi_home_a", "pi_away_h", "pi_away_a", "pi_exp_gd"]

# Mercado disponible en el instante de decisión (cuotas pre del viernes/martes)
MARKET_PRE_FEATURES = ["p_ref_pre_h", "p_ref_pre_d", "p_ref_pre_a"]

PRE_FEATURES = PURE_FEATURES + MARKET_PRE_FEATURES
