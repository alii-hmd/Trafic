"""Shared helpers for the Streamlit evidence dashboard.

The modules here are deliberately separate from the simulation code. They read
artifacts produced by ``src/evaluation/runner.py`` and build command lines for
the existing experiment scripts; they never change controller logic.
"""
