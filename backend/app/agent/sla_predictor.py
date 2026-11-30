import math

from app.services.csv_loader import P90_TABLE

SLA_HIGH_THRESHOLD = 0.75
SLA_MEDIUM_THRESHOLD = 0.50


def compute_sla_risk(
    department_id: str,
    category_name: str,
    sla_hours: int,
    queue_depth: int = 0,
    avg_queue_depth: float = 5.0,
    elapsed_hours: float = 0.0,
) -> tuple[float, str, float]:
    """
    Empirical P90 SLA breach predictor.
    Returns (sla_risk_score, sla_risk_level, estimated_hours).
    """
    safe_sla = max(1, sla_hours)
    p90_hours = P90_TABLE.get((department_id, category_name.lower()))
    if p90_hours is None:
        p90_hours = safe_sla * 0.6

    backlog_multiplier = 1.0 + 0.05 * max(0.0, float(queue_depth) - float(avg_queue_depth))
    t_est = p90_hours * backlog_multiplier
    risk_score = max(0.0, min(1.0, (elapsed_hours + t_est) / float(safe_sla)))
    risk_score = round(risk_score, 4)

    if risk_score >= SLA_HIGH_THRESHOLD:
        level = "HIGH"
    elif risk_score >= SLA_MEDIUM_THRESHOLD:
        level = "MEDIUM"
    else:
        level = "LOW"

    return risk_score, level, round(t_est, 2)


def compute_anti_brigading_urgency(
    severity_base: int,
    unique_reporters: int,
    sla_risk_score: float,
    w_s: float = 0.50,
    w_c: float = 0.20,
    w_r: float = 0.30,
) -> float:
    """
    Anti-Brigading Priority Score:
    U = w_s * S_base + w_c * ln(1 + N_unique) + w_r * R_SLA
    """
    n_unique = max(1, unique_reporters)
    score = (
        w_s * float(severity_base)
        + w_c * math.log(1.0 + float(n_unique))
        + w_r * float(sla_risk_score)
    )
    return round(score, 4)
