"""Voi's administrative terminal interface.

The terminal is used only for administration: checking the installation
(``voi doctor``) and reporting the installed version (``voi version``). It is
not a conversational interface. Voice is Voi's primary interface, and no
command here starts a conversation or grants execution authority.

:requirements: R14.3 (controlled startup and diagnostics).

.. seealso::

   ``docs/product-and-systemdesign-docs/LLD/comp12-processsupervisorapplicatonlifecycle.md``
      Section 17 (repository structure, which places the CLI in
      ``src/voi/cli/``).
"""
