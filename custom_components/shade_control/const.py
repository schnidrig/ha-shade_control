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
# What a rule row can ask for
RULE_TARGETS: Final = [*TARGETS, TARGET_MODE]

# Kinds of cover
KIND_BLIND: Final = "blind"
KIND_AWNING: Final = "awning"

# Controller options
CONF_SEASON_SENSOR: Final = "season_sensor"
CONF_SEASON_THRESHOLD: Final = "season_threshold"
CONF_SEASON_HYSTERESIS: Final = "season_hysteresis"
CONF_WIND_SENSORS: Final = "wind_sensors"
CONF_WIND_HOLD: Final = "wind_hold"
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
AWNING_ACTIONS: Final = [ACTION_OPEN, ACTION_FAVOURITE, ACTION_POSITION]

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
END_TARGET_CHANGE: Final = "target_change"
END_MINUTES: Final = "minutes"
END_TIME: Final = "time"

# Blind subentry
CONF_COVER: Final = "cover"
CONF_KIND: Final = "kind"
CONF_SHADE_SENSOR: Final = "shade_sensor"
CONF_SHADE_DELAY_ENABLE: Final = "shade_delay_enable"
CONF_OPEN_DELAY_ENABLE: Final = "open_delay_enable"
CONF_IGNORE_SEASON: Final = "ignore_season"
CONF_EXTRA_WIND_SENSORS: Final = "extra_wind_sensors"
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

# Follow open limit (per blind)
CONF_OPEN_LIMIT_SENSOR: Final = "open_limit_sensor"
CONF_POSITION_GLASS_TOP: Final = "position_glass_top"
CONF_POSITION_GLASS_BOTTOM: Final = "position_glass_bottom"
CONF_LIFT_CHANGE: Final = "lift_change"
CONF_LIFT_INTERVAL: Final = "lift_interval"

# Rule fields
RULE_ID: Final = "id"
RULE_NAME: Final = "name"
RULE_BLIND_DELAYS: Final = "blind_delays"  # wait/keep = the blind's delays
RULE_CONDITIONS: Final = "conditions"
RULE_BLIND_CONDITIONS: Final = "blind_conditions"
RULE_TARGET: Final = "target"
RULE_WAIT: Final = "wait"
RULE_WAIT_WHILE: Final = "wait_while"
RULE_KEEP: Final = "keep"
RULE_KEEP_WHILE: Final = "keep_while"
RULE_AFTER: Final = "after"  # per-blind added rows: insert after this rule id

# Blind conditions: checked on each blind's own sensors and state, so one
# row works for every blind
BC_WIND: Final = "wind"
BC_MASTER_OFF: Final = "master_off"
BC_OVERRIDE: Final = "override"
BC_MODE_MANUAL: Final = "mode_manual"
BC_MODE_SET: Final = "mode_set"
BC_SHADE: Final = "shade"
BC_NOT_SHADE: Final = "not_shade"
BC_SEASON: Final = "season"
BC_NOT_SEASON: Final = "not_season"
BLIND_CONDITIONS: Final = [
    BC_SHADE,
    BC_NOT_SHADE,
    BC_SEASON,
    BC_NOT_SEASON,
    BC_WIND,
    BC_OVERRIDE,
    BC_MODE_MANUAL,
    BC_MODE_SET,
    BC_MASTER_OFF,
]

# The default list's rows (their ids)
RULE_WIND: Final = "wind"
RULE_MASTER: Final = "master_off"
RULE_OVERRIDE: Final = "override"
RULE_MODE_MANUAL: Final = "mode_manual"
RULE_MODE_SET: Final = "mode_set"
RULE_SUN: Final = "sun"
RULE_DEFAULT: Final = "default"

# Timing
TILT_SEQUENCE_TIMEOUT: Final = 180  # seconds, until the cover stops moving
TICK_INTERVAL: Final = 60  # seconds, re-evaluation for time and sun conditions
SERVICE_TIMEOUT: Final = 15  # seconds, for one cover action

SERVICE_SET_MODE: Final = "set_mode"
SERVICE_RESEND: Final = "resend"
ATTR_MODE: Final = "mode"
