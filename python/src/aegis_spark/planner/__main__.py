"""Entrypoint module for ``python -m aegis_spark.planner`` and ``aegis-planner-demo``."""

from aegis_spark.planner.runner import main


if __name__ == "__main__":
    raise SystemExit(main())
