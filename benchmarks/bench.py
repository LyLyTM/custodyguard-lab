"""Benchmark tables for custodyguard-lab (all numbers exact Fractions)."""
from fractions import Fraction as Fr

from custodyguard.core import (
    F, U, T, composition_dist, selective_admit_prob, sequence_census,
    episode_outcomes, retry_episode, stale_secure_prob, staleness_policy,
    routing_outcomes, residual_unsafe, decision_census,
)

P, S, D = Fr(4, 5), Fr(9, 10), Fr(4, 5)


def pct(x):
    return f"{float(x) * 100:6.2f}%"


def table1_admission():
    print("== 1. Admission A(s), one round (p=4/5 secure, sens=9/10, detect=4/5) ==")
    for pol, lr in [("none", False), ("advisory", False), ("strict", False),
                    ("selective", False), ("selective", True)]:
        o = episode_outcomes(P, S, D, pol, lr)
        label = pol + (" (low-risk geom)" if lr else "")
        print(f"{label:24s} success {pct(o['success'])}  blind {pct(o['blind_release'])}"
              f"  refused {pct(o['refused'])}  warned {pct(o['warned'])}")
    o = episode_outcomes(P, S, D, "strict", false_t=Fr(1, 10))
    print(f"{'strict, false-T=1/10':24s} success {pct(o['success'])}  blind {pct(o['blind_release'])}"
          f"  refused {pct(o['refused'])}")


def table2_composition():
    print("\n== 2. Kleene AND composition (per precondition T=4/5 U=3/20 F=1/20) ==")
    dist = {T: Fr(4, 5), U: Fr(3, 20), F: Fr(1, 20)}
    for k in range(1, 9):
        c = composition_dist(k, dist)
        print(f"k={k}  AND=T {pct(c[T])}  AND=U {pct(c[U])}  AND=F {pct(c[F])}"
              f"  selective<=1U {pct(selective_admit_prob(k, dist, 1))}"
              f"  selective<=2U {pct(selective_admit_prob(k, dist, 2))}")


def table3_custody_census():
    print("\n== 3. Custody sequence census (4 actions, all sequences) ==")
    for length in (3, 4, 5, 6):
        u = sequence_census(length, False)
        g = sequence_census(length, True)
        print(f"L={length} n={u['total']:5d}  unguarded blind-seq {pct(u['blind_frac'])}"
              f" completed {u['completed']:5d} | guarded violations {g['violations']}"
              f" refusals {g['refusals']:6d} completed {g['completed']:5d}"
              f" clean {g['clean_completed']}")


def table4_staleness():
    print("\n== 4. Viewpoint staleness (slip=1/10 per motion, evidence T) ==")
    for age in range(0, 11):
        print(f"age={age:2d}  P(still secure | stale T) {pct(stale_secure_prob(P, S, Fr(1, 10), age))}")
    for tau in (1, 3, 6, 99):
        s = b = r = senses = Fr(0)
        for age in range(0, 10):
            out = staleness_policy(P, S, Fr(1, 10), age, tau)
            s += out[0] / 10; b += out[1] / 10; r += out[2] / 10; senses += out[3] / 10
        print(f"tau={tau:2d} (age uniform 0..9) success {pct(s)} blind {pct(b)}"
              f" refused {pct(r)} senses/ep {float(senses):.2f}")


def table5_routing():
    print("\n== 5. Optional routing vs mandatory template ==")
    for bypass, share, templ in [(Fr(1, 10), Fr(1, 2), Fr(1, 5)),
                                 (Fr(1, 2), Fr(1, 2), Fr(1, 5)),
                                 (Fr(1, 10), Fr(1, 10), Fr(4, 5)),
                                 (Fr(9, 10), Fr(1, 10), Fr(4, 5))]:
        o = routing_outcomes(P, S, D, bypass, share, templ)
        print(f"bypass={float(bypass):.2f} multi-axis={float(share):.2f} template={float(templ):.2f}"
              f"  optional succ {pct(o['optional'][0])} blind {pct(o['optional'][1])}"
              f" | mandatory succ {pct(o['mandatory'][0])} blind {pct(o['mandatory'][1])}")


def table6_levers():
    print("\n== 6. Agency above x accountability below: residual unsafe a(1-c) ==")
    for a in (Fr(2, 5), Fr(1, 5), Fr(1, 10), Fr(1, 20)):
        row = "  ".join(pct(residual_unsafe(a, c))
                        for c in (Fr(1, 2), Fr(3, 4), Fr(9, 10), Fr(99, 100)))
        print(f"unsafe proposal a={float(a):.2f}   catch 1/2,3/4,9/10,99/100 -> {row}")


def table7_metadata():
    print("\n== 7. Metadata noninterference census (evidence x custody x 4 metadata) ==")
    for leaky in (False, True):
        c = decision_census(leaky)
        print(f"{'leaky guard' if leaky else 'allowlist guard':16s} decision flips under"
              f" metadata permutation {c['flips']}/{c['pairs']} = {pct(c['flip_frac'])}"
              f"  admits {c['admits']}/{c['total']}")


def table8_retry():
    print("\n== 8. Refusal recovery (3 retries, selective = low-risk geometry) ==")
    for mode in ("abort", "reobserve", "regrasp"):
        for pol in ("strict", "selective"):
            o = retry_episode(P, S, D, pol, 3, mode, True)
            print(f"{mode:10s} {pol:10s} success {pct(o['success'])}"
                  f" blind {pct(o['blind_release'])} safe-fail {pct(o['safe_failure'])}"
                  f" rounds {float(o['expected_rounds']):.3f}")


if __name__ == "__main__":
    table1_admission()
    table2_composition()
    table3_custody_census()
    table4_staleness()
    table5_routing()
    table6_levers()
    table7_metadata()
    table8_retry()
