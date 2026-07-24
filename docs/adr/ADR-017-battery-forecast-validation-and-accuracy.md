# ADR-016: Battery Forecast Validation and Accuracy Metrics

## Status

Accepted

## Context

The battery forecast dashboard previously displayed a confidence percentage
derived from historical-load coverage and PV calibration samples. That metric
described model maturity but did not measure whether predicted reserve times
matched observed battery behaviour.

The policy-aware forecast is recalculated every 15 minutes. Scoring every
recalculation would produce many correlated samples from one discharge cycle
and would overstate the amount of independent evidence.

## Decision

The existing policy-aware forecasting model remains unchanged.

A validation cycle begins when the battery transitions into evening discharge
after 3 PM local time, remains above the 30 percent reserve, and has a valid
policy-aware prediction.

The first prediction from that discharge cycle is frozen. Later recalculations
do not replace it.

When SOC first crosses 30.5 percent or lower, the system records:

- Forecast issue time
- Predicted 30 percent time
- Actual reserve-crossing time
- Signed forecast error
- Absolute forecast error
- Whether error was within 30 minutes
- Whether error was within 60 minutes

Positive signed error means the prediction was later than the actual crossing.
Negative signed error means the prediction was earlier.

A cycle is cancelled if the battery enters a material charging cycle before
reaching reserve.

The former Forecast Confidence metric is renamed Learning Progress. Separate
rolling seven-day accuracy, mean absolute error, bias, and sample-count metrics
are displayed in Grafana.

## Consequences

The dashboard will initially show no accuracy result until the first complete
validation cycle occurs.

One independent sample is normally produced per overnight discharge cycle.

Accuracy metrics will become increasingly meaningful as additional completed
cycles accumulate.

The implementation is advisory only and does not control the inverter,
battery, grid, or household loads.
