"""Setup for the ride events Dataflow pipeline package.

Used by Dataflow to stage the pipeline code + dependencies on workers
(`--setup_file=./setup.py`). Keeps the worker environment reproducible.
"""
from setuptools import find_packages, setup

setup(
    name="ride_pipeline",
    version="1.0.0",
    description="Streaming ingestion pipeline for ride lifecycle events.",
    author="Data Engineering",
    packages=find_packages(exclude=("tests", "tests.*")),
    install_requires=[
        "jsonschema==4.22.0",
    ],
    python_requires=">=3.10",
)
