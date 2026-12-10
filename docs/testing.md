# Test mode

Test mode shows what a blind would do with other inputs. You set inputs by
hand and see the target, the row that set it and the command. Inputs you
don't set keep their real values.

**Shade Control > Configure > Test a blind**, then pick the blind.

## Simulate or execute

- **Simulate** (default): nothing is sent.
- **Execute on the blind**: the blind really moves, following the test
  inputs.

An executed test ends when you tick *End the test*, close the dialog, or
after 30 minutes without changes. The blind then goes back to its real
inputs. Real wind and rain protection still act during a test.

## Inputs

You can set the sun sensor, window, seasons, wind and rain protection,
master switch, manual override, presence, mode, the delays' "only while"
sensors, the position limits' "only while" entities, profile angle and
open limit. They work even for a blind that doesn't have that sensor yet.

## Forcing rows

A test can't change what time, presence, calendar or sun conditions see.
Instead, force a row: *Rows forced true* count as met, *rows forced false*
as not met.

## Waits and keeps

Waits and keeps count as usual: switch the sun off and the *Sun: shade*
row keeps applying until the open delay ends. Tick *Skip waits and keeps*
to see the result at once.

The test uses the saved settings: save changes before testing them.
