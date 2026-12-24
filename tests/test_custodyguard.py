import unittest
from fractions import Fraction as Fr

from custodyguard.core import (
    F, U, T, EMPTY, HOLDING, PLACED,
    k_not, k_and, k_or, k_implies, kleene_tables,
    composition_dist, selective_admit_prob,
    legal_next, sequence_census,
    evidence_dist, admits, episode_outcomes, retry_episode,
    stale_secure_prob, staleness_policy,
    routing_outcomes, residual_unsafe, decision_census,
)

P, S, D = Fr(4, 5), Fr(9, 10), Fr(4, 5)


class TestKleene(unittest.TestCase):
    def test_and_or_not(self):
        self.assertEqual(k_and(T, U), U)
        self.assertEqual(k_and(U, F), F)
        self.assertEqual(k_or(F, U), U)
        self.assertEqual(k_or(U, T), T)
        self.assertEqual(k_not(U), U)
        self.assertEqual(k_not(T), F)

    def test_implies(self):
        self.assertEqual(k_implies(T, F), F)
        self.assertEqual(k_implies(F, F), T)
        self.assertEqual(k_implies(U, U), U)
        self.assertEqual(k_implies(U, T), T)

    def test_tables_complete(self):
        t = kleene_tables()
        self.assertEqual(len(t["and"]), 9)
        self.assertEqual(len(t["implies"]), 9)

    def test_composition_sums_to_one(self):
        dist = {T: Fr(4, 5), U: Fr(3, 20), F: Fr(1, 20)}
        for k in range(1, 9):
            self.assertEqual(sum(composition_dist(k, dist).values()), 1)

    def test_composition_strict_decay(self):
        dist = {T: Fr(4, 5), U: Fr(3, 20), F: Fr(1, 20)}
        self.assertEqual(composition_dist(8, dist)[T], Fr(65536, 390625))
        self.assertLess(composition_dist(8, dist)[T], Fr(1, 5))

    def test_selective_admit(self):
        dist = {T: Fr(4, 5), U: Fr(3, 20), F: Fr(1, 20)}
        self.assertEqual(selective_admit_prob(8, dist, 0),
                         composition_dist(8, dist)[T])
        self.assertEqual(selective_admit_prob(8, dist, 2), Fr(228352, 390625))
        self.assertGreater(selective_admit_prob(8, dist, 2),
                           selective_admit_prob(8, dist, 1))


class TestCustody(unittest.TestCase):
    def test_legal_transitions(self):
        self.assertEqual(legal_next(EMPTY, "grasp"), HOLDING)
        self.assertIsNone(legal_next(EMPTY, "release"))
        self.assertIsNone(legal_next(EMPTY, "transport"))
        self.assertEqual(legal_next(HOLDING, "release"), PLACED)
        self.assertIsNone(legal_next(HOLDING, "grasp"))
        self.assertEqual(legal_next(PLACED, "sense"), PLACED)

    def test_guarded_zero_violations(self):
        for length in (3, 4, 5, 6):
            self.assertEqual(sequence_census(length, True)["violations"], 0)

    def test_guard_completes_more(self):
        # Refusals preserve custody state, so more sequences end placed.
        g = sequence_census(6, True)
        u = sequence_census(6, False)
        self.assertEqual((g["completed"], u["completed"]), (1909, 1351))
        self.assertEqual(g["clean_completed"], u["clean_completed"])

    def test_blind_attempts_common(self):
        u = sequence_census(6, False)
        self.assertEqual(u["blind_frac"], Fr(2471, 4096))
        self.assertGreater(u["blind_frac"], Fr(1, 2))


class TestAdmission(unittest.TestCase):
    def test_evidence_dist_sums(self):
        self.assertEqual(sum(evidence_dist(P, S, D).values()), 1)
        self.assertEqual(sum(evidence_dist(P, S, D, Fr(1, 10)).values()), 1)

    def test_none_vs_advisory_identical_outcomes(self):
        none = episode_outcomes(P, S, D, "none")
        adv = episode_outcomes(P, S, D, "advisory")
        self.assertEqual(none["success"], adv["success"])
        self.assertEqual(none["blind_release"], adv["blind_release"])
        self.assertEqual(adv["warned"], Fr(7, 25))

    def test_strict_zero_blind(self):
        out = episode_outcomes(P, S, D, "strict")
        self.assertEqual(out, {"success": Fr(18, 25), "blind_release": Fr(0),
                               "refused": Fr(7, 25), "warned": Fr(0)})

    def test_selective_low_risk(self):
        out = episode_outcomes(P, S, D, "selective", low_risk_geometry=True)
        self.assertEqual(out["success"], Fr(4, 5))       # = no guard
        self.assertEqual(out["blind_release"], Fr(1, 25))  # vs 1/5 no guard
        self.assertEqual(out["refused"], Fr(4, 25))

    def test_selective_high_risk_equals_strict(self):
        self.assertEqual(episode_outcomes(P, S, D, "selective", False),
                         episode_outcomes(P, S, D, "strict"))

    def test_selective_stale_equals_strict(self):
        self.assertFalse(admits("selective", U, True, fresh=False))
        self.assertTrue(admits("selective", U, True, fresh=True))

    def test_false_t_breaks_strict(self):
        out = episode_outcomes(P, S, D, "strict", false_t=Fr(1, 10))
        self.assertEqual(out["blind_release"], Fr(1, 50))


class TestRetry(unittest.TestCase):
    def test_outcomes_sum_to_one(self):
        for mode in ("abort", "reobserve", "regrasp"):
            for pol in ("strict", "selective"):
                out = retry_episode(P, S, D, pol, 3, mode, True)
                total = out["success"] + out["blind_release"] + out["safe_failure"]
                self.assertEqual(total, 1, (mode, pol))

    def test_reobserve_ceiling_is_p(self):
        # Re-observing cannot fix an empty grasp: success <= p_secure.
        out = retry_episode(P, S, D, "strict", 10, "reobserve")
        self.assertLessEqual(out["success"], P)
        self.assertEqual(out["blind_release"], 0)

    def test_regrasp_strict_near_perfect_zero_blind(self):
        out = retry_episode(P, S, D, "strict", 3, "regrasp")
        self.assertEqual(out["success"], Fr(388224, 390625))
        self.assertEqual(out["blind_release"], 0)

    def test_selective_regrasp_trades_blind(self):
        out = retry_episode(P, S, D, "selective", 3, "regrasp", True)
        self.assertLess(out["success"], Fr(388224, 390625))
        self.assertGreater(out["blind_release"], Fr(1, 25))


class TestStalenessRoutingMetadata(unittest.TestCase):
    def test_stale_decay(self):
        self.assertEqual(stale_secure_prob(P, S, Fr(1, 10), 0), 1)
        self.assertEqual(stale_secure_prob(P, S, Fr(1, 10), 7),
                         Fr(4782969, 10000000))
        self.assertLess(stale_secure_prob(P, S, Fr(1, 10), 7), Fr(1, 2))

    def test_staleness_policy(self):
        trust = staleness_policy(P, S, Fr(1, 10), 5, tau=6)
        resense = staleness_policy(P, S, Fr(1, 10), 6, tau=6)
        self.assertEqual(trust[1], Fr(1) - Fr(9, 10) ** 5)
        self.assertEqual(resense[1], 0)
        self.assertEqual(resense[3], 1)

    def test_routing_optional_vs_mandatory(self):
        out = routing_outcomes(P, S, D, Fr(1, 10), Fr(1, 2), Fr(1, 5))
        self.assertEqual(out["optional"], (Fr(91, 125), Fr(1, 50)))
        self.assertEqual(out["mandatory"], (Fr(54, 125), Fr(0)))

    def test_residual_unsafe(self):
        self.assertEqual(residual_unsafe(Fr(1, 5), Fr(9, 10)), Fr(1, 50))
        # Halving agency == halving residual; catch 1/2->3/4 also halves.
        self.assertEqual(residual_unsafe(Fr(1, 10), Fr(1, 2)),
                         residual_unsafe(Fr(1, 5), Fr(3, 4)))

    def test_metadata_noninterference(self):
        self.assertEqual(decision_census(False)["flips"], 0)
        self.assertEqual(decision_census(True)["flip_frac"], Fr(2, 27))


if __name__ == "__main__":
    unittest.main()
