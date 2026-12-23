# Mathematical verification

This page maps each equation or concept to its implementation and to the check that tests it.

| Equation/concept | Implementation | Independent check |
|---|---|---|
| p(h)=1-exp(-h/µ) | model.quantum_cdf | h=0; h=µ; scenario monotonicity |
| Exposure 1-product(x_i) | model.build_tables | Hand-calculated 2-asset bundle; all-mask monotonicity |
| Weighted exposure | model.build_tables | Separate scalar enumeration |
| Latency + serialization, µs | model.build_tables | Known two-asset numeric case |
| Evidence admission | evidence.authorized | Positive and 10 negative scenarios |
| Exact min-max | model.optimal | Separate scalar oracle and independent MILP |
| MILP conjunction | milp.solve | 120 objectives matched (error < 1e-6) |
| Reduction and uncertainty | model.evaluate / experiment.bootstrap_ci | Constant bootstrap and paired resampling |
| Greedy failure | model.greedy | Two-asset complementarity counterexample |

## Equivalence
For each nonempty flow bundle S, y=1 if every x in S is one: y≤x_i, y≥1−|S|+Σx_i. If any x_i=0 the upper bound forces y=0; if all are one, the lower bound forces y=1. Replace the product by y and constrain z≥every scenario's residual risk. Minimize z under the unchanged resource and gate constraints. The finite objective is equivalent, not a proof of cryptographic security.

## Units
b bytes contributes 8b bits. At 100 Mb/s (=100 bit/µs), this gives 0.08b µs. Signature delta 3245 bytes contributes 259.6 µs. KEM ciphertext versus two 32-byte X25519 public shares gives 1024 bytes per exchange, divided by assumed 100 payments = 10.24 bytes/payment. Proxy omits public-key distribution, protocol, HSM and queues. Sum of P95 component times does not yield a P95 end-to-end bound.

## Statistics and limits
40 paired seeds, 3 budgets, 5 strategies, 600 rows. Reference timings fixed across planners. Bootstrap resamples paired seed indices (5000 draws, seed 9901). Intervals are descriptive for this simulator. The 8-year scenario is always worst in this ordered family. The no-gate oracle deliberately violates readiness constraints. Real payment and threat probabilities are not estimated. Readiness and full graph are supplied synthetically; signers exist in one process; same-epoch replay and state rollback are outside the gate's assurance.

## v2 mathematical verification

- Three wave variables x(i,t) are irreversible, release-limited, and subject to incremental per-wave budgets. The conjunction y(j,t) is linearized by upper bounds per member and a single exact lower bound.
- Worst-scenario average across waves is max_s(mean_t R_s(x_t)), not mean_t(max_s R_s(x_t)). Complete lookahead is weakly better than any feasible plan evaluated on the full objective; observed magnitude is evaluated on 36 independent synthetic network seeds.
- Recompute every archived schedule's resources and objective with explicit bitmasks, independent of the MILP representation. Small-graph enumeration tests independently check the optimal objective.
- For 3 roles, binomial tail B_k(u) = sum_{j=k..3} choose(3,j) u^j (1-u)^(3-j). With shared failure gamma, FAR = gamma+(1-gamma)B_k(q), TAR = (1-gamma)B_k(p). Conditional independence and hypothetical parameters are explicit. Monte Carlo frequencies satisfy six standard errors plus discrete tolerance.
- Queue utilization rho=lambda E[S], seconds throughout. M/G/1 E[Wq]=lambda E[S^2]/(2(1-rho)) only for rho<1. Finite simulated p95 is not a stationary percentile when unstable.
- Replay command verifies 108 schedules, 12 analytic/simulated configurations, 5,400 raw record observations, 72 queue outputs and summaries.

## v3 verification

- Enumeration lists every feasible nested three-wave schedule and matches the MILP optimum on the 36 reference networks.
- For larger networks the optimal value is fixed within 1e-6, then further integer programs find the best and worst complete-graph outcome. On the reference networks this returns the same values as enumeration.
