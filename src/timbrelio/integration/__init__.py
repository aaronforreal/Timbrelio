"""System integration and end-to-end validation for Timbrelio (Hanif's objectives).

Modules
-------
contract    Shared artifact schemas and validators used at every hand-off.
nick_adapter
            Converts Nick's ``tracks.json`` export into the shared feature table
            and audio manifest (all ten feature groups, padded string IDs,
            relative POSIX audio paths).
smoke       Integration smoke run: builds a browser-loadable bundle from the
            shared feature table so the hand-offs can be exercised end to end
            before the final evaluation artifacts exist. It is NOT the
            evaluation of record; Meet's ``evaluate``/``handoff`` modules are.
validate    End-to-end validation of a bundle against the data contract, the
            browser loaders and the seven project requirements.
"""
