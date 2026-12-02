"""Version identifiers. The package version (software) and the physical-model version (the model profile's
``version``, see :mod:`dependbench.profiles`) are independent."""
__version__ = "0.5.0"

# The exemplar was called RiskCPS until December 2026. Two things keep that name on purpose:
#   * the keys from which identifiers and random streams are derived (see ``IDENTITY_PREFIX``), so that an
#     architecture, an environment and an execution keep the identifiers and the values they had before the renaming;
#   * files written before the renaming, whose format names start with it and are still read.
FORMER_NAME = "riskcps"
IDENTITY_PREFIX = FORMER_NAME


def same_format(found, expected: str) -> bool:
    """Whether ``found`` names the file format ``expected``, under the present name or the former one."""
    return isinstance(found, str) and found in (expected, expected.replace("dependbench", FORMER_NAME, 1))
