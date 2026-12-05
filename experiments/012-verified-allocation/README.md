# 012: Formally verified financial allocation

Question: can a verifier reject an algorithm that passes every bounded example but loses minor units outside that bound?

Split a nonnegative integer total among a positive integer count. A compressed allocation (base share, number of extra units) must conserve total and satisfy 0 <= extras < count. Each index below extras gets base+1, the rest get base. Dafny verifies the implementation's pre/postconditions over mathematical integers. A faulty version zeroes the remainder only when total > 1000; a second faulty share uses <= instead of <. Require actual postcondition failure, not syntax or installation failure.

    python3 experiments/012-verified-allocation/run.py
    python3 experiments/012-verified-allocation/verify.py /path/to/dafny

The Python comparison covers a finite domain, and both the good and range-dependent faulty splitter pass it. Dafny checks the compressed allocation and per-index share contracts, not a production implementation, overflow in fixed-width integers, or all accounting requirements. Lean is not tested in this experiment.
