# pytester forgets every module an inner session imported, and the next inner session
# then imports VCR.py afresh around a C extension (PyYAML's) that cannot be loaded
# twice. Importing them here keeps one copy loaded for the whole run.
import httpx2  # noqa: F401
import vcr  # type: ignore[import-untyped]  # noqa: F401

pytest_plugins = ["pytester"]
