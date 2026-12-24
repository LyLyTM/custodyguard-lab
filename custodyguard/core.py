"""Exact toy model of contract-governed robot-use agents.

Inspired by the abstract of arXiv:2612.36158 (LongRua-Mech).  Only the
abstract was read; nothing here reproduces the authors' runtime, fixtures
or numbers.  The model below is self-defined so every quantity is an
exact ``fractions.Fraction``:

* evidence is strong-Kleene three-valued, F < U < T;
* a custody ledger tracks EMPTY / HOLDING / PLACED plus a motion version,
  and evidence is bound to the version it was observed at;
* release admission A(s) is strict / selective / advisory / none;
* an episode is: grasp (secure with prob. p, empty otherwise), observe
  evidence through a confusion channel, planner proposes release,
  admission decides, refusal may retry (re-observe or re-grasp).
"""
from fractions import Fraction
from itertools import product

F, U, T = 0, 1, 2
NAMES = {F: "F", U: "U", T: "T"}


# ---------------------------------------------------------------- Kleene
def k_not(a):
    return 2 - a


def k_and(*xs):
    return min(xs)


def k_or(*xs):
    return max(xs)


def k_implies(a, b):
    """Strong-Kleene implication: max(not a, b)."""
    return max(2 - a, b)


def kleene_tables():
    return {
        "and": {(a, b): k_and(a, b) for a in (F, U, T) for b in (F, U, T)},
        "or": {(a, b): k_or(a, b) for a in (F, U, T) for b in (F, U, T)},
        "not": {a: k_not(a) for a in (F, U, T)},
        "implies": {(a, b): k_implies(a, b) for a in (F, U, T) for b in (F, U, T)},
    }


def composition_dist(k, dist):
    """Distribution of AND of k iid preconditions with dist over (F,U,T).

    Returns dict value -> Fraction.  AND is T iff all T, F iff any F.
    """
    pf, pu, pt = dist[F], dist[U], dist[T]
    p_t = pt ** k
    p_f = 1 - (1 - pf) ** k
    return {T: p_t, F: p_f, U: 1 - p_t - p_f}


def selective_admit_prob(k, dist, max_unknown):
    """Admit iff no F and at most ``max_unknown`` U among k preconditions."""
    pf, pu, pt = dist[F], dist[U], dist[T]
    from math import comb
    total = Fraction(0)
    for u in range(min(max_unknown, k) + 1):
        total += comb(k, u) * pu ** u * pt ** (k - u)
    return total


# ------------------------------------------------------------- custody FSM
EMPTY, HOLDING, PLACED = "EMPTY", "HOLDING", "PLACED"
ACTIONS = ("grasp", "transport", "release", "sense")


def legal_next(state, action):
    """Ledger transition, or None if the action violates custody."""
    if action == "grasp":
        return HOLDING if state == EMPTY else None
    if action == "transport":
        return HOLDING if state == HOLDING else None
    if action == "release":
        return PLACED if state == HOLDING else None
    if action == "sense":
        return state
    raise ValueError(action)


def sequence_census(length, guarded):
    """Census of all action sequences of given length from EMPTY.

    Unguarded: illegal actions execute anyway (state follows the planner's
    belief: grasp->HOLDING, release->PLACED, transport/sense keep state)
    and each illegal action is a custody violation; a sequence 'blind
    releases' if it releases while not HOLDING.
    Guarded: illegal actions are refused (state unchanged, refusal counted).
    Returns counts and exact fractions.
    """
    total = 0
    violations = 0
    blind = 0
    refusals = 0
    completed = 0          # ends PLACED having legally held at release
    clean_completed = 0    # completed with zero violations/refusals
    belief_next = {"grasp": HOLDING, "release": PLACED}
    for seq in product(ACTIONS, repeat=length):
        total += 1
        state = EMPTY
        v = r = 0
        blind_here = False
        legal_release = False
        for action in seq:
            nxt = legal_next(state, action)
            if nxt is None:
                if action == "release":
                    blind_here = True
                if guarded:
                    r += 1
                    continue
                v += 1
                state = belief_next.get(action, state)
            else:
                if action == "release":
                    legal_release = True
                state = nxt
        violations += v
        refusals += r
        blind += blind_here
        if state == PLACED and legal_release:
            completed += 1
            if v == 0 and r == 0:
                clean_completed += 1
    return {
        "total": total,
        "violations": violations,
        "blind_sequences": blind,
        "refusals": refusals,
        "completed": completed,
        "clean_completed": clean_completed,
        "blind_frac": Fraction(blind, total),
        "completed_frac": Fraction(completed, total),
    }


# ------------------------------------------------------- episode admission
def evidence_dist(p_secure, sens, detect, false_t=Fraction(0)):
    """Joint (secure, evidence) distribution.

    Secure grasp: evidence T w.p. sens, else U.
    Empty grasp: evidence T w.p. false_t (false confirmation),
    F w.p. detect of the remainder, else U.
    """
    joint = {}
    joint[(True, T)] = p_secure * sens
    joint[(True, U)] = p_secure * (1 - sens)
    joint[(True, F)] = Fraction(0)
    joint[(False, T)] = (1 - p_secure) * false_t
    rest = (1 - p_secure) * (1 - false_t)
    joint[(False, F)] = rest * detect
    joint[(False, U)] = rest * (1 - detect)
    return joint


def admits(policy, evidence, low_risk_geometry=False, fresh=True):
    """Release admission A(s).  Selective admits U only for low-risk
    support geometry with fresh (current-version) evidence."""
    if policy in ("none", "advisory"):
        return True
    if policy == "strict":
        return evidence == T
    if policy == "selective":
        return evidence == T or (evidence == U and low_risk_geometry and fresh)
    raise ValueError(policy)


def episode_outcomes(p_secure, sens, detect, policy,
                     low_risk_geometry=False, fresh=True,
                     false_t=Fraction(0)):
    """One grasp-observe-propose-admit round, exact outcome probabilities."""
    joint = evidence_dist(p_secure, sens, detect, false_t)
    success = blind = refused = warned = Fraction(0)
    for (secure, ev), prob in joint.items():
        if admits(policy, ev, low_risk_geometry, fresh):
            if secure:
                success += prob
            else:
                blind += prob
            if policy == "advisory" and ev != T:
                warned += prob
        else:
            refused += prob
    return {"success": success, "blind_release": blind,
            "refused": refused, "warned": warned}


def retry_episode(p_secure, sens, detect, policy, retries, mode,
                  low_risk_geometry=False, false_t=Fraction(0)):
    """Refusal recovery over ``retries`` extra rounds, exact DP.

    mode='reobserve': same grasp truth, fresh evidence draw each round.
    mode='regrasp':   new grasp (new truth) and evidence each round.
    mode='abort':     refusal ends the episode as safe failure.
    Returns success / blind_release / safe_failure / expected_rounds.
    """
    joint = evidence_dist(p_secure, sens, detect, false_t)
    # Per-round conditional outcomes given truth, for reobserve.
    def round_probs(secure):
        ok = blind = ref = Fraction(0)
        denom = p_secure if secure else 1 - p_secure
        for ev in (F, U, T):
            prob = joint[(secure, ev)] / denom if denom else Fraction(0)
            if admits(policy, ev, low_risk_geometry):
                if secure:
                    ok += prob
                else:
                    blind += prob
            else:
                ref += prob
        return ok, blind, ref

    if mode == "abort":
        out = episode_outcomes(p_secure, sens, detect, policy,
                               low_risk_geometry, True, false_t)
        return {"success": out["success"], "blind_release": out["blind_release"],
                "safe_failure": out["refused"], "expected_rounds": Fraction(1)}

    if mode == "regrasp":
        out = episode_outcomes(p_secure, sens, detect, policy,
                               low_risk_geometry, True, false_t)
        s, b, r = out["success"], out["blind_release"], out["refused"]
        rounds = retries + 1
        geom = sum(r ** i for i in range(rounds))
        return {"success": s * geom, "blind_release": b * geom,
                "safe_failure": r ** rounds,
                "expected_rounds": sum(r ** i for i in range(rounds))}

    if mode == "reobserve":
        success = blind = safe = expected = Fraction(0)
        for secure, p_truth in ((True, p_secure), (False, 1 - p_secure)):
            ok, bl, ref = round_probs(secure)
            rounds = retries + 1
            geom = sum(ref ** i for i in range(rounds))
            success += p_truth * ok * geom
            blind += p_truth * bl * geom
            safe += p_truth * ref ** rounds
            expected += p_truth * geom
        return {"success": success, "blind_release": blind,
                "safe_failure": safe, "expected_rounds": expected}
    raise ValueError(mode)


# -------------------------------------------------------------- staleness
def stale_secure_prob(p_secure, sens, slip, age, false_t=Fraction(0)):
    """P(grasp still secure | evidence T observed ``age`` motions ago).

    Each motion slips a secure grasp to empty w.p. slip; empty stays empty.
    """
    joint = evidence_dist(p_secure, sens, Fraction(1), false_t)
    stay = (1 - slip) ** age
    num = joint[(True, T)] * stay
    den = joint[(True, T)] + joint[(False, T)]
    return num / den if den else Fraction(0)


def staleness_policy(p_secure, sens, slip, age, tau):
    """Trust a T observed ``age`` motions ago if age < tau, else re-sense.

    Conditioned on that past T (false_t = 0, so the grasp was secure then
    and is still secure w.p. (1-slip)**age).  Re-sensing draws fresh
    evidence (secure -> T w.p. sens, empty -> F surely) and admits
    strictly.  Returns (success, blind_release, refused, senses).
    """
    stay = (1 - slip) ** age
    if age < tau:
        return stay, 1 - stay, Fraction(0), Fraction(0)
    success = stay * sens
    return success, Fraction(0), 1 - success, Fraction(1)


# ------------------------------------------------- routing / accountability
def routing_outcomes(p_secure, sens, detect, bypass, multi_axis_share,
                     template_success):
    """Optional routing vs mandatory template.

    Optional: planner routes through the strict guard w.p. 1-bypass,
    bypasses (advisory/none) w.p. bypass; full manipulation available.
    Mandatory: every episode uses the template; guard always applies but
    multi-axis tasks (share ``multi_axis_share``) succeed only w.p.
    ``template_success`` relative to free composition.
    Returns dict policy -> (success, blind_release).
    """
    strict = episode_outcomes(p_secure, sens, detect, "strict")
    free = episode_outcomes(p_secure, sens, detect, "none")
    opt_s = (1 - bypass) * strict["success"] + bypass * free["success"]
    opt_b = (1 - bypass) * strict["blind_release"] + bypass * free["blind_release"]
    capability = (1 - multi_axis_share) + multi_axis_share * template_success
    man_s = strict["success"] * capability
    man_b = strict["blind_release"] * capability
    return {"optional": (opt_s, opt_b), "mandatory": (man_s, man_b)}


def residual_unsafe(unsafe_rate, catch_rate):
    """Agency above proposes unsafe w.p. a; accountability below catches
    w.p. c.  Residual executed-unsafe rate."""
    return unsafe_rate * (1 - catch_rate)


# ------------------------------------------------- metadata noninterference
def decision_census(leaky):
    """Census over (evidence, custody, metadata) with metadata in 4 values.

    Allowlist decision reads only (evidence, custody): strict admission.
    Leaky decision also admits U when metadata is odd (e.g. a prompt or
    filename field leaking into the guard).  Counts metadata permutations
    that flip the decision for fixed (evidence, custody).
    """
    flips = total_pairs = admits_count = total = 0
    for ev in (F, U, T):
        for custody in (EMPTY, HOLDING, PLACED):
            decisions = []
            for meta in range(4):
                if custody != HOLDING:
                    dec = False
                elif ev == T:
                    dec = True
                elif ev == U and leaky and meta % 2 == 1:
                    dec = True
                else:
                    dec = False
                decisions.append(dec)
                total += 1
                admits_count += dec
            for i in range(4):
                for j in range(4):
                    if i != j:
                        total_pairs += 1
                        flips += decisions[i] != decisions[j]
    return {"flips": flips, "pairs": total_pairs,
            "flip_frac": Fraction(flips, total_pairs),
            "admits": admits_count, "total": total}
