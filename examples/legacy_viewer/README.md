# Viewer material of the first runnable slice (legacy physics)

`first_slice.py`, `desktop_screenshots.py` and `viewer.ipynb` use the deprecated `StationConfig` / `run_station`
entry points and the notebook / desktop viewers. Since 10 November 2026 these run through `riskcps.simulate` with
the **`legacy_2026` physics** (the model before the consolidation), not the default illustrative model. They are
kept because the viewers are a convenient way to look at an execution; they are not part of the benchmark's
public interface. Use the numbered examples in `examples/` for the current model.

They need the optional viewer packages: `pip install "riskcps[viewer]"` or `"riskcps[desktop]"`.
