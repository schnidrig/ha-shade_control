"""Constants for the shade_control integration."""

from __future__ import annotations

from typing import Final

DOMAIN: Final = "shade_control"
SUBENTRY_BLIND: Final = "blind"

DOCS_URL: Final = "https://github.com/schnidrig/ha-shade_control/blob/main/docs"

# Modes of a blind (select entity)
MODE_MANUAL: Final = "manual"
MODE_OPEN: Final = "open"
MODE_CLOSED: Final = "closed"
MODE_SHADE: Final = "shade"
MODE_AUTO: Final = "auto"
MODES: Final = [MODE_MANUAL, MODE_OPEN, MODE_CLOSED, MODE_SHADE, MODE_AUTO]

# Targets (what a rule asks for)
TARGET_OPEN: Final = "open"
TARGET_CLOSED: Final = "closed"
TARGET_SHADE: Final = "shade"
TARGET_PROTECTED: Final = "protected"
TARGET_HOLD: Final = "hold"
# The blind's mode as the target (when it's open, closed or shade)
TARGET_MODE: Final = "mode"
TARGETS: Final = [
    TARGET_OPEN,
    TARGET_CLOSED,
    TARGET_SHADE,
    TARGET_PROTECTED,
    TARGET_HOLD,
]
# A row that doesn't win: the rows below it decide, but nothing they ask
# for is sent (simulated)
TARGET_SIMULATION: Final = "simulation"
# What a rule row can ask for
RULE_TARGETS: Final = [*TARGETS, TARGET_MODE, TARGET_SIMULATION]
# The target sensor's states: a target, or a simulated one
SIMULATED: Final = "_simulation"
TARGET_STATES: Final = [*TARGETS, *(t + SIMULATED for t in TARGETS)]

# Kinds of cover
KIND_BLIND: Final = "blind"
KIND_AWNING: Final = "awning"

# Controller options
CONF_SEASON_SENSOR: Final = "season_sensor"
CONF_SEASON_THRESHOLD: Final = "season_threshold"
CONF_SEASON_HYSTERESIS: Final = "season_hysteresis"
CONF_HOT_SENSOR: Final = "hot_sensor"
CONF_HOT_THRESHOLD: Final = "hot_threshold"
CONF_HOT_HYSTERESIS: Final = "hot_hysteresis"
CONF_WIND_SENSORS: Final = "wind_sensors"
CONF_WIND_HOLD: Final = "wind_hold"
CONF_RAIN_SENSORS: Final = "rain_sensors"
CONF_RAIN_HOLD: Final = "rain_hold"
CONF_SHADE_DELAY: Final = "shade_delay"
CONF_OPEN_DELAY: Final = "open_delay"
CONF_COMMAND_GAP: Final = "command_gap"
CONF_RULES: Final = "rules"

# Shade action (controller default, blind override, rule override)
CONF_SHADE_ACTION: Final = "shade_action"
CONF_SHADE_POSITION: Final = "shade_position"
CONF_SHADE_TILT: Final = "shade_tilt"
CONF_TILT_MODE: Final = "tilt_mode"
CONF_LIFT_MODE: Final = "lift_mode"
CONF_AWNING_ACTION: Final = "awning_action"
CONF_AWNING_POSITION: Final = "awning_position"

ACTION_FAVOURITE: Final = "favourite"
ACTION_CLOSE: Final = "close"
ACTION_OPEN: Final = "open"
ACTION_POSITION: Final = "position"
ACTION_TILT: Final = "tilt"
BLIND_ACTIONS: Final = [ACTION_FAVOURITE, ACTION_CLOSE, ACTION_POSITION, ACTION_TILT]
# Awnings: follow sun_exposure's clear-sky extension (or any sensor in %)
ACTION_FOLLOW_EXTENSION: Final = "follow_extension"
AWNING_ACTIONS: Final = [
    ACTION_OPEN,
    ACTION_FAVOURITE,
    ACTION_POSITION,
    ACTION_FOLLOW_EXTENSION,
]

TILT_FIXED: Final = "fixed"
TILT_BLOCK_SUN: Final = "block_sun"
LIFT_FIXED: Final = "fixed"
LIFT_OPEN_LIMIT: Final = "open_limit"

# Manual override
CONF_OVERRIDE_ENABLED: Final = "override_enabled"
CONF_OVERRIDE_END: Final = "override_end"
CONF_OVERRIDE_MINUTES: Final = "override_minutes"
CONF_OVERRIDE_TIME: Final = "override_time"
CONF_TRAVEL_TIME: Final = "travel_time"
CONF_OVERRIDE_MIN_MOVE: Final = "override_min_move"
CONF_OVERRIDE_MIN_TILT: Final = "override_min_tilt"
END_TARGET_CHANGE: Final = "target_change"
END_MINUTES: Final = "minutes"
END_TIME: Final = "time"

# Blind subentry
CONF_COVER: Final = "cover"
CONF_KIND: Final = "kind"
CONF_SUN_SENSOR: Final = "sun_sensor"
CONF_SHADE_DELAY_ENABLE: Final = "shade_delay_enable"
CONF_OPEN_DELAY_ENABLE: Final = "open_delay_enable"
CONF_IGNORE_SEASON: Final = "ignore_season"
CONF_EXTRA_WIND_SENSORS: Final = "extra_wind_sensors"
CONF_RAIN_PROTECT: Final = "rain_protect"  # absent: on for awnings only
CONF_WINDOW_SENSORS: Final = "window_sensors"
CONF_OCCUPANCY_SENSORS: Final = "occupancy_sensors"
CONF_LOWEST_POSITION: Final = "lowest_position"  # blinds only; absent: no limit
CONF_LOWEST_WHILE: Final = "lowest_position_while"  # absent: always
CONF_HIGHEST_POSITION: Final = "highest_position"  # blinds only; absent: no limit
CONF_HIGHEST_WHILE: Final = "highest_position_while"  # absent: always
CONF_HIGHEST_PROTECT: Final = "highest_position_protect"  # also when protected
CONF_HIDE_ORIGINAL: Final = "hide_original"  # absent: not hidden

# Paced covers (wrapper.py): the controller entry's data keeps a record of
# each original cover shade_control renamed and hid, by blind
DATA_HIDDEN: Final = "hidden_covers"
RAW_SUFFIX: Final = "_raw"  # a hidden original: cover.x -> cover.x_raw
WRAPPER_SUFFIX: Final = "_wrapper"  # the paced cover of a shown original
CONF_RULES_ADDED: Final = "rules_added"
CONF_RULES_REMOVED: Final = "rules_removed"
CONF_RULES_CHANGED: Final = "rules_changed"

# Block the sun (per blind)
CONF_PROFILE_SENSOR: Final = "profile_sensor"
CONF_SLAT_WIDTH: Final = "slat_width"
CONF_SLAT_SPACING: Final = "slat_spacing"
CONF_TILT_CALIBRATION: Final = "tilt_calibration"
CONF_TILT_MARGIN: Final = "tilt_margin"
CONF_MIN_ANGLE: Final = "min_angle"
CONF_RETILT_CHANGE: Final = "retilt_change"
CONF_RETILT_INTERVAL: Final = "retilt_interval"

# Slats that turn in whole motor steps (per blind; absent: continuous)
CONF_TILT_STEPS: Final = "tilt_steps"
CONF_TILT_REHOME: Final = "tilt_rehome"  # absent: DEFAULT_TILT_REHOME
DEFAULT_TILT_REHOME: Final = 6  # re-tilts by steps until the slats are re-homed

# Follow open limit (per blind)
CONF_OPEN_LIMIT_SENSOR: Final = "open_limit_sensor"
CONF_POSITION_GLASS_TOP: Final = "position_glass_top"
CONF_POSITION_GLASS_BOTTOM: Final = "position_glass_bottom"
CONF_LIFT_CHANGE: Final = "lift_change"
CONF_LIFT_INTERVAL: Final = "lift_interval"

# Awnings (docs/awnings.md), per awning
CONF_EXTENSION_SENSOR: Final = "extension_sensor"
CONF_FURTHEST_OUT: Final = "furthest_out"  # absent: no limit
CONF_LEAST_OUT: Final = "least_out"  # while shading; absent: no limit
CONF_VALANCE_COVER: Final = "valance_cover"
CONF_VALANCE_SENSOR: Final = "valance_sensor"  # % down
CONF_STRATEGY_ROWS: Final = "strategy_rows"  # controller; per awning replaces
CONF_DRY_AFTER_RAIN: Final = "dry_after_rain"  # minutes out; absent: off
# Blinds behind an awning, per blind
CONF_OPEN_LIMIT_AWNING_SENSOR: Final = "open_limit_awning_sensor"
CONF_SHADED_BY: Final = "shaded_by"  # the awnings' covers

# Awning strategies: how awnings and the blinds behind them work together
STRATEGY_AUTO: Final = "auto"
STRATEGY_AWNINGS_FIRST: Final = "awnings_first"
STRATEGY_BLINDS_ONLY: Final = "blinds_only"
STRATEGY_BOTH: Final = "both"
STRATEGY_BY_HAND: Final = "by_hand"
STRATEGIES: Final = [
    STRATEGY_AWNINGS_FIRST,
    STRATEGY_BLINDS_ONLY,
    STRATEGY_BOTH,
    STRATEGY_BY_HAND,
]
STRATEGY_CHOICES: Final = [STRATEGY_AUTO, *STRATEGIES]
# Blinds behind awnings of different strategies: the one that shades more
STRATEGY_RANK: Final = [STRATEGY_BOTH, STRATEGY_BLINDS_ONLY, STRATEGY_AWNINGS_FIRST]

# Rule fields
RULE_ID: Final = "id"
RULE_NAME: Final = "name"
RULE_BLIND_DELAYS: Final = "blind_delays"  # wait/keep = the blind's delays
RULE_CONDITIONS: Final = "conditions"
RULE_BLIND_CONDITIONS: Final = "blind_conditions"
RULE_MODES: Final = "modes"  # the blind's mode is one of these (none: any)
RULE_TARGET: Final = "target"
RULE_WAIT: Final = "wait"
RULE_WAIT_WHILE: Final = "wait_while"
RULE_KEEP: Final = "keep"
RULE_KEEP_WHILE: Final = "keep_while"
RULE_KEEP_UNTIL_RAISED: Final = "keep_until_raised"  # the latch
RULE_AFTER: Final = "after"  # per-blind added rows: insert after this rule id

# Blind conditions: checked on each blind's own sensors and state, so one
# row works for every blind. Every fact has both forms, except the override
# (rows below an override row only win when there is none).
BC_SUN: Final = "sun"
BC_NOT_SUN: Final = "not_sun"
BC_SEASON: Final = "season"
BC_NOT_SEASON: Final = "not_season"
BC_HOT: Final = "hot"
BC_NOT_HOT: Final = "not_hot"
BC_WIND: Final = "wind"
BC_NOT_WIND: Final = "not_wind"
BC_RAIN: Final = "rain"
BC_NOT_RAIN: Final = "not_rain"
BC_WINDOW_OPEN: Final = "window_open"
BC_WINDOW_CLOSED: Final = "window_closed"
BC_OCCUPIED: Final = "occupied"
BC_NOT_OCCUPIED: Final = "not_occupied"
BC_OVERRIDE: Final = "override"
BC_MASTER_ON: Final = "master_on"
BC_MASTER_OFF: Final = "master_off"
BC_COVER_OPEN: Final = "cover_open"  # fully open
BC_COVER_NOT_OPEN: Final = "cover_not_open"
# Awnings with "dry after rain": taken in wet by rain protection, now dry
# and calm, out to dry for a while
BC_DRYING: Final = "drying"
BC_NOT_DRYING: Final = "not_drying"
# The kind of cover
BC_AWNING: Final = "is_awning"
BC_BLIND: Final = "is_blind"
# An awning's strategy is ... (never true for a blind)
BC_STRATEGY_AWNINGS_FIRST: Final = "strategy_awnings_first"
BC_STRATEGY_BLINDS_ONLY: Final = "strategy_blinds_only"
BC_STRATEGY_BOTH: Final = "strategy_both"
BC_STRATEGY_BY_HAND: Final = "strategy_by_hand"
STRATEGY_CONDITIONS: Final = {
    BC_STRATEGY_AWNINGS_FIRST: STRATEGY_AWNINGS_FIRST,
    BC_STRATEGY_BLINDS_ONLY: STRATEGY_BLINDS_ONLY,
    BC_STRATEGY_BOTH: STRATEGY_BOTH,
    BC_STRATEGY_BY_HAND: STRATEGY_BY_HAND,
}
BLIND_CONDITIONS: Final = [
    BC_SUN,
    BC_NOT_SUN,
    BC_SEASON,
    BC_NOT_SEASON,
    BC_HOT,
    BC_NOT_HOT,
    BC_WIND,
    BC_NOT_WIND,
    BC_RAIN,
    BC_NOT_RAIN,
    BC_WINDOW_OPEN,
    BC_WINDOW_CLOSED,
    BC_OCCUPIED,
    BC_NOT_OCCUPIED,
    BC_OVERRIDE,
    BC_MASTER_ON,
    BC_MASTER_OFF,
    BC_COVER_OPEN,
    BC_COVER_NOT_OPEN,
    BC_DRYING,
    BC_NOT_DRYING,
    BC_AWNING,
    BC_BLIND,
    *STRATEGY_CONDITIONS,
]
# The two forms of a fact: a row with both never applies
BLIND_CONDITION_PAIRS: Final = [
    (BC_SUN, BC_NOT_SUN),
    (BC_SEASON, BC_NOT_SEASON),
    (BC_HOT, BC_NOT_HOT),
    (BC_WIND, BC_NOT_WIND),
    (BC_RAIN, BC_NOT_RAIN),
    (BC_WINDOW_OPEN, BC_WINDOW_CLOSED),
    (BC_OCCUPIED, BC_NOT_OCCUPIED),
    (BC_MASTER_ON, BC_MASTER_OFF),
    (BC_COVER_OPEN, BC_COVER_NOT_OPEN),
    (BC_DRYING, BC_NOT_DRYING),
    (BC_AWNING, BC_BLIND),
]
# Older blind conditions, now the row's modes (converted when read)
LEGACY_MODE_CONDITIONS: Final = {
    "mode_manual": [MODE_MANUAL],
    "mode_set": [MODE_OPEN, MODE_CLOSED, MODE_SHADE],
}

# The default list's rows (their ids)
RULE_WIND: Final = "wind"
RULE_RAIN: Final = "rain"
RULE_MASTER: Final = "master_off"
RULE_OVERRIDE: Final = "override"
RULE_MODE_MANUAL: Final = "mode_manual"
RULE_MODE_SET: Final = "mode_set"
RULE_DRY: Final = "dry_after_rain"
RULE_AWNINGS_IN: Final = "awnings_blinds_only"
RULE_AWNINGS_BY_HAND: Final = "awnings_by_hand"
RULE_HEAT: Final = "heat"
RULE_SUN: Final = "sun"
RULE_DEFAULT: Final = "default"

# Timing
TILT_SEQUENCE_TIMEOUT: Final = 180  # seconds, until the cover stops moving
TICK_INTERVAL: Final = 60  # seconds, re-evaluation for time and sun conditions
SERVICE_TIMEOUT: Final = 15  # seconds, for one cover action

SERVICE_SET_MODE: Final = "set_mode"
SERVICE_RESEND: Final = "resend"
SERVICE_SET_AWNING_STRATEGY: Final = "set_awning_strategy"
ATTR_STRATEGY: Final = "strategy"
ATTR_MODE: Final = "mode"
ATTR_SEND: Final = "send"
