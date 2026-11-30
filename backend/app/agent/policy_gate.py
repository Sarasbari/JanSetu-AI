from dataclasses import dataclass

from app.db.models import Category


CONFIDENCE_THRESHOLD = 0.85


@dataclass(frozen=True)
class PolicyGateResult:
    status: str
    policy_locked: bool
    reason: str
    action: str


def evaluate_policy_gate(
    category: Category,
    llm_confidence: float,
    dispute_count: int = 0,
) -> PolicyGateResult:
    """
    Deterministic Policy-as-Code gate.
    Never relies on LLM prompts; enforces hard-locks in Python.
    Zero auto-rejection: unclear/low-confidence cases route to HUMAN_REVIEW.
    """
    if dispute_count > 0:
        return PolicyGateResult(
            status="REOPENED_DISPUTED",
            policy_locked=True,
            reason=f"Citizen dispute history (dispute_count={dispute_count}). Permanently locked for human review.",
            action="POLICY_GATE_DISPUTE_LOCK",
        )

    if category.is_sensitive or category.identity_hiding:
        return PolicyGateResult(
            status="HUMAN_REVIEW",
            policy_locked=True,
            reason=(
                f"Category '{category.name}' ({category.id}) has "
                f"is_sensitive={category.is_sensitive}, identity_hiding={category.identity_hiding}. "
                "Auto-resolution blocked by deterministic Policy-as-Code gate."
            ),
            action="POLICY_GATE_HARD_LOCK",
        )

    if not category.auto_resolve_allowed:
        return PolicyGateResult(
            status="HUMAN_REVIEW",
            policy_locked=True,
            reason=(
                f"Category '{category.name}' ({category.id}) has auto_resolve_allowed=False. "
                "Routed to human officer review."
            ),
            action="POLICY_GATE_HARD_LOCK",
        )

    if llm_confidence < CONFIDENCE_THRESHOLD:
        return PolicyGateResult(
            status="HUMAN_REVIEW",
            policy_locked=True,
            reason=(
                f"LLM confidence {llm_confidence:.2f} is below threshold {CONFIDENCE_THRESHOLD:.2f}. "
                "Routed to human review for clarification."
            ),
            action="POLICY_GATE_LOW_CONFIDENCE",
        )

    return PolicyGateResult(
        status="AUTO_RESOLVED",
        policy_locked=False,
        reason=(
            f"Category '{category.name}' ({category.id}) permits auto-resolution "
            f"(is_sensitive=False, confidence={llm_confidence:.2f} >= {CONFIDENCE_THRESHOLD:.2f})."
        ),
        action="POLICY_GATE_AUTO_RESOLVE_ALLOWED",
    )
