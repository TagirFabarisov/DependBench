"""Thin front ends for external research methods. Adapters depend on RiskCPS; RiskCPS never imports them.

``riskcps.adapters.dse``   plain-data evaluation of an architecture (no extra dependency).
``riskcps.adapters.gym``   a Gymnasium environment in which one step evaluates one architecture
                           (needs ``pip install riskcps[gym]``).

Neither defines a reward, a preference or a verdict: the receiving method decides what it values.
"""
