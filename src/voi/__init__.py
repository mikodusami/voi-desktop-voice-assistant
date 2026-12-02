"""Voi: a voice-native macOS intelligence layer for concurrent human-AI work.

Voi lets a developer delegate, monitor and steer AI work by voice while keeping
their own workspace and focus intact. It is built as a local asynchronous
modular monolith on Python 3.12, :mod:`asyncio` and Pydantic. Long-running
work runs in external supervised worker processes, and every external service
(realtime voice, coding agents, wake word) is reached through a provider
adapter.

.. note::

   Subpackages such as ``voi.core``, ``voi.runtime`` and ``voi.cli`` are
   introduced only when a task requires them. The package contains no empty
   scaffolding, so this docstring deliberately does not list subpackages that
   do not yet exist.

.. important::

   **Dependency rule.** ``voi.core`` must not import provider, platform or
   persistence implementations. Core code depends only on explicit interfaces
   and typed payloads; concrete adapters depend on core, never the reverse.

   **Security rule.** Secrets and credentials never appear in code, prompts or
   logs. Untrusted model output, tool output and external content are treated
   as data and never grant execution authority.

.. note::

   The package version is read from installed package metadata with
   ``importlib.metadata.version("voi")``. ``pyproject.toml`` is the single
   source of truth for the version, which is therefore deliberately not
   exposed as ``voi.__version__``.

.. seealso::

   ``docs/ARCHITECTURE.md``
      System architecture and module boundaries.
   ``docs/LLD.md``
      Low-level component design.
   ``docs/SECURITY.md``
      Security model, trust boundaries and protected operations.
   ``.kiro/steering/structure.md``
      Repository structure and module layout rules.
"""
