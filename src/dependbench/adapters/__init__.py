"""Optional, generic front ends for external research methods. Adapters depend on DependBench; DependBench never imports them.

``dependbench.adapters.dse``   plain-data evaluation of an architecture (no extra dependency).
``dependbench.adapters.gym``   a Gymnasium environment in which one step evaluates one architecture
                           (needs ``pip install dependbench[gym]``).

Both call the public simulation functions and return what was observed. Neither defines an objective, a
requirement or a verdict: the method that uses them brings its own.
"""
