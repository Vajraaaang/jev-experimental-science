"""Build offline choice variants from a public decision_request. No transport."""

from copy import deepcopy

REVISED = (
    "Choose one legal action to minimize expected total loss. Targets describe what is "
    "wanted. They give no evidence about which way a variable will move. "
    "At zero offset the untreated mean is exactly 0.500 at every time in every system. "
    "An unchanged test only resamples noise. For each purchased test compare the panel "
    "means with 0.500 (standard error 0.0071). Use the graph to infer which inputs can "
    "move BOTH outputs toward their targets. A chance of beating a noisy baseline says "
    "little about the size or usefulness of a change. "
    "Compare stopping now with an affordable active test. Ask which result would change "
    "your final choice. A time-6 output test directly measures a candidate's effect. "
    "Buy information when the expected reduction in final loss exceeds 0.01 times its "
    "cost. Ignore costs already paid. "
    "When stopping, compare unchanged (loss 0.640) with BOTH doses for each input, "
    "including a stronger dose if the tested dose fell short. For each possible system "
    "score 50*((X6-target6)^2+(X7-target7)^2) at time 6 plus 0.05 times final dose, "
    "then average losses using the evidence. Choose unchanged if it has the lowest "
    "expected loss. Return one menu choice."
)


def variant(public_request, *, revised=True, show_forecasts=True):
    """Change wording and forecast visibility independently, retaining wire key order."""
    request = deepcopy(public_request)
    if revised:
        request["questions"]["next_action"]["instructions"] = REVISED
    if not show_forecasts:
        del request["state"]["forecasts"]
    return request
