"""Constants fixed by the contract (docs/contract.md appendix A.5).

They are definitions and game rules, not calibration values. Calibration values
live in the calibration table.
"""

G_MPS2 = 9.80665
REF_SPEED_MPS = 50.0
V_300KPH_MPS = 83.333
RACE_DISTANCE_M = 300_000.0
FINAL_LAP_DISTANCE_M = 6_250.0
NEUTRAL_GRADIENT_DEG_PER_G = 0.05

FUEL_DISTANCES_M = {"race": RACE_DISTANCE_M, "final_lap": FINAL_LAP_DISTANCE_M}

# Upper bound of the speed searches; far above any car the contract allows.
V_CAP_MPS = 200.0

# Part of model_version. Raise it whenever a code change alters any number.
MODEL_SEMVER = "0.2.0"
