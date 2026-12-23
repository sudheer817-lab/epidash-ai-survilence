"""What-if scenario simulator: deterministic SEIR with vaccination and contact-reduction interventions.

For directly transmitted diseases (influenza, COVID-19) the SEIR structure is a
reasonable first approximation. For vector- or water-borne diseases it is only
illustrative (no vector or environmental compartment), and the API says so.
"""
import numpy as np

from ..diseases import DISEASES

NOTE = {
    "Respiratory": "SEIR is a reasonable approximation for directly transmitted diseases.",
}
DEFAULT_NOTE = ("Illustrative only: this disease is not directly person-to-person transmitted, "
                "so SEIR has no vector/environment compartment. Use for relative comparison of scenarios.")


def run_seir(pop, R0, incubation, infectious, days=180, i0=10.0, vaccinated=0.0,
             efficacy=0.8, start_day=0, reduction=0.0, dt=0.25):
    sigma, gamma = 1.0 / incubation, 1.0 / infectious
    beta0 = R0 * gamma
    immune = pop * vaccinated * efficacy
    S, E, I, R = pop - immune - i0, 0.0, i0, immune
    steps_per_day = int(round(1 / dt))
    days_out, Ss, Es, Is, Rs, new_inf = [], [], [], [], [], []
    daily_new = 0.0
    for step in range(int(days * steps_per_day) + 1):
        day = step * dt
        if step % steps_per_day == 0:
            days_out.append(int(day)); Ss.append(S); Es.append(E); Is.append(I); Rs.append(R)
            new_inf.append(daily_new); daily_new = 0.0
        beta = beta0 * (1 - reduction) if day >= start_day else beta0
        n_e = beta * S * I / pop * dt
        n_i = sigma * E * dt
        n_r = gamma * I * dt
        S, E, I, R = S - n_e, E + n_e - n_i, I + n_i - n_r, R + n_r
        daily_new += n_e
    return {"day": days_out, "S": Ss, "E": Es, "I": Is, "R": Rs, "new_infections": new_inf}


def _metrics(res, pop):
    I = np.asarray(res["I"])
    total = float(np.sum(res["new_infections"]))
    return {"peak_infectious": float(I.max()), "peak_day": int(np.argmax(I)),
            "total_infections": total, "attack_rate_pct": 100 * total / pop}


def scenario(disease, pop_k, days=180, vaccinated=0.0, efficacy=0.8, start_day=14, reduction=0.0,
             R0=None, incubation=None, infectious=None, i0=10.0):
    cfg = DISEASES[disease]
    R0 = R0 or cfg["R0"]
    inc = incubation or cfg["incubation"]
    inf = infectious or cfg["infectious"]
    pop = pop_k * 1000.0
    base = run_seir(pop, R0, inc, inf, days, i0)
    scen = run_seir(pop, R0, inc, inf, days, i0, vaccinated, efficacy, start_day, reduction)
    mb, ms = _metrics(base, pop), _metrics(scen, pop)
    averted = mb["total_infections"] - ms["total_infections"]
    return {
        "disease": disease, "population": pop, "params": {"R0": R0, "incubation_days": inc, "infectious_days": inf,
                                                         "vaccinated": vaccinated, "efficacy": efficacy,
                                                         "contact_reduction": reduction, "intervention_start_day": start_day},
        "baseline": {**base, "metrics": mb}, "scenario": {**scen, "metrics": ms},
        "comparison": {
            "infections_averted": averted,
            "infections_averted_pct": 100 * averted / max(mb["total_infections"], 1.0),
            "peak_reduction_pct": 100 * (1 - ms["peak_infectious"] / max(mb["peak_infectious"], 1.0)),
            "scenario_epidemic": bool(ms["peak_infectious"] > 1.5 * i0),
            "peak_delay_days": (ms["peak_day"] - mb["peak_day"]) if ms["peak_infectious"] > 1.5 * i0 else None,
            "herd_immunity_threshold_pct": 100 * (1 - 1 / R0) if R0 > 1 else 0.0,
        },
        "note": NOTE.get(cfg["mode"], DEFAULT_NOTE),
    }
