# Project Roadmap

## Project Goal

Build a Windows-first Telegram-to-MT5 trading robot that:

- listens to one approved Telegram source channel
- parses supported signal formats into structured trade data
- blocks duplicates and invalid trade geometry
- places safe MT5 demo orders automatically
- later graduates to VPS and carefully controlled live trading

## Current Status

The project is already past the environment stage.

Working now:

- Python environment on Windows PC
- Telegram user-session login
- source-channel listening
- captured-message logging
- signal parsing for supported formats
- duplicate protection
- symbol whitelist checks
- invalid stop-loss / take-profit geometry checks
- MT5 demo execution for supported accepted signals

Still to improve:

- broader parser coverage
- better execution logs and reporting
- reconnect and crash-recovery behavior
- VPS deployment workflow
- live-trading readiness rules

## Roadmap Summary

1. Stabilize demo trading
2. Expand parser coverage
3. Harden execution safety rules
4. Improve logging and auditability
5. Add reliability and auto-recovery
6. Prepare Windows VPS deployment
7. Run extended demo on VPS
8. Start very small live trading

## Phase 1: Stabilize Demo Trading

### Goal

Prove that the robot can run on the local PC and place demo trades correctly for multiple real signals.

### Tasks

- run the router on demo for several days
- collect accepted, rejected, and skipped messages
- verify that no duplicate trades are placed
- verify that entry, stop loss, and take profit are always on the correct side of price
- confirm broker symbol names match every tradable signal
- confirm only approved symbols are executed

### Success Criteria

- at least 20 to 30 real signals processed cleanly
- no duplicate MT5 orders for the same signal body
- no MT5 invalid-stop errors for accepted signals
- all skipped signals have understandable reasons in logs

## Phase 2: Expand Parser Coverage

### Goal

Teach the robot more of the channel's language so fewer valid signals are skipped.

### Tasks

- review new real-world Telegram message patterns
- support more narrative signal layouts
- support edited-message handling rules
- support stronger normalization for emojis, separators, and formatting noise
- add broker symbol alias mapping where needed
- define exact behavior for unsupported message families

### Success Criteria

- parser handles the common channel formats reliably
- unsupported formats are skipped safely rather than misread
- each new format has tests before it is trusted

## Phase 3: Harden Execution Safety Rules

### Goal

Reduce the chance of bad automated decisions before moving beyond demo.

### Tasks

- set max lot size
- set max open trades at once
- set max trades per day
- require stop loss for live-capable execution
- reject trades with invalid risk geometry
- reject symbols outside the whitelist
- add spread checks before order placement
- add MT5 readiness checks before execution
- add an emergency kill switch

### Success Criteria

- robot refuses dangerous or incomplete trades consistently
- all safety rejections are logged clearly
- one configuration file can control the core execution boundaries

## Phase 4: Improve Logging And Auditability

### Goal

Make every important robot decision easy to inspect after the fact.

### Tasks

- improve database records for parse result, preview, and MT5 execution result
- store MT5 retcodes, order ticket numbers, and error text clearly
- make the runtime logs easier to review by date and event type
- document how to review a failed trade decision quickly

### Success Criteria

- any processed message can be traced from Telegram text to MT5 result
- trade failures can be diagnosed without guessing
- logs are clear enough for daily review

## Phase 5: Add Reliability And Auto-Recovery

### Goal

Keep the robot running safely on a normal Windows PC for long periods.

### Tasks

- reconnect automatically after Telegram disconnects
- reconnect automatically after MT5 disconnects
- resume cleanly after script restart
- avoid reprocessing old messages after restart
- prepare safe startup and shutdown behavior
- test what happens after internet drops and returns

### Success Criteria

- the robot can recover from ordinary interruptions
- restarts do not cause duplicate execution
- long-running operation becomes boring and predictable

## Phase 6: Prepare Windows VPS Deployment

### Goal

Move the stable robot from the local PC to a 24/7 Windows VPS.

### Tasks

- choose a Windows VPS
- install MT5 on the VPS
- copy the Python project safely
- move the Telegram session securely
- copy `.env` and broker settings securely
- verify MT5 demo login on the VPS
- verify Telegram listening on the VPS
- configure startup after reboot

### Success Criteria

- the VPS can do everything the PC version can do
- the robot starts reliably after reboot
- demo trading works on VPS before any live attempt

## Phase 7: Extended Demo On VPS

### Goal

Prove that the VPS deployment is stable before risking live capital.

### Tasks

- run the full robot on demo from the VPS for multiple days
- review logs daily
- compare Telegram signals against MT5 executions
- fix any broker, timing, or connection edge cases

### Success Criteria

- stable unattended operation on VPS
- no duplicate trades after restart or reconnection
- no unexplained missed trades for supported formats

## Phase 8: Small Live Trading Rollout

### Goal

Introduce real trading slowly and safely.

### Tasks

- start with tiny lot sizes
- limit the symbol list at first
- monitor every live trade manually in the early stage
- keep the emergency stop process ready
- review performance and failures before scaling

### Success Criteria

- first live trades behave exactly like the demo logic
- no risk-boundary violations occur
- the rollout remains small until the system earns trust

## Immediate Next Steps

These are the best next actions right now.

1. Run the system on demo for a batch of real signals.
2. Review which messages were accepted, skipped, or rejected.
3. Improve parser coverage for any good signals that were skipped.
4. Add stronger safety settings before thinking about VPS or live trading.

## Ready-For-VPS Checklist

Do not move to VPS until these are true.

- demo execution is stable on the PC
- duplicate protection is proven
- parser handles the common channel formats
- logs are easy to review
- reconnect behavior has been tested
- emergency stop procedure is documented

## Ready-For-Live Checklist

Do not go live until these are true.

- extended demo trading is stable
- VPS deployment is stable
- risk rules are enabled
- lot size is intentionally small
- symbol whitelist is intentionally narrow
- failed trades are understandable from logs
- you are comfortable stopping the robot immediately if needed
