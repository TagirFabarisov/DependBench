"""Optional, generic front ends for external research methods. Adapters depend on RiskCPS; RiskCPS never imports them.

``riskcps.adapters.dse``   plain-data evaluation of an architecture (no extra dependency).
``riskcps.adapters.gym``   a Gymnasium environment in which one step evaluates one architecture
                           (needs ``pip install riskcps[gym]``).

Both call the public simulation functions and return what was observed. Neither defines an objective, a
requirement or a verdict: the method that uses them brings its own.
"""
