"""Building blocks for simulations an AI assistant writes against KiCad designs.

A circuit class with a standard suite (a buck) is verified by that suite, never by an
ad-hoc script; for other questions the assistant writes a short script, and this package
supplies the parts that must not be re-invented in every script:

- ``spice``   : run ngspice through PySpice using KiCad's bundled ngspice.dll
- ``netlist`` : read a KiCad schematic's components, values and nets
- ``units``   : parse KiCad value strings such as ``"22uF 16V"`` or ``"470pF DNP"``
- ``report``  : spec checks with explicit status, method and assumptions
- ``buck``    : buck-converter design equations, a switched SPICE testbench,
                and extraction of a buck layout's parasitics
- ``parasitics``: the board's copper as a lumped R/L/C network (input path, hot
                loop, SW path and node, output path, ground return, capacitor
                mounting) inserted into ``converter`` and ``buck``
- ``layout``  : read a saved board (read-only) and estimate copper resistance,
                loop and via inductance, and IPC-2221 track width
- ``cycle``   : iteration log and stop rules for the simulate -> change cycle
- ``stackup`` : the board's or the fabricator's stackup, with its source
- ``copper``  : DC flow in the real filled copper of a net (connectivity,
                resistance, current density, via currents, I^2R maps)
- ``parts``   : inductor and capacitor suitability from manufacturer data
- ``losses``  : buck loss budget, efficiency and junction temperature
- ``thermal`` : steady-state board temperature (heat spreading)
- ``converter``: closed-loop switched buck with controller models; loop gain
                by injection
- ``scenarios``: closed-loop checks (regulation, stability, load and line
                steps, start-up, light load, faults)
- ``stress``  : switch-node and pin voltage stress against limits with durations
- ``inputfilter``: source/cable/filter interaction and hot-plug
- ``emi``     : conducted-emission and coupling estimates
- ``corners`` : tolerance vertices and Monte Carlo
- ``budget``  : output-voltage window at the load
- ``figures`` : report charts: every checked quantity against its limit
                (ripple summary and waveform grids, spectrum, Bode)
- ``document``: render a Markdown report as PDF or Word, text and figures together
- ``project`` : the standard folders of a project's scripts, inputs, results,
                figures, reports and design records
- ``design``  : the specification, part selection and schematic review (the gate
                before layout), each a draft until the user approves it; the stage status
- ``partdata``: manufacturer data per MPN in the user's parts cache: datasheet fetched,
                values recorded only with a verbatim quote from their page
- ``suites``  : the standard verification per circuit class (``suites.buck``): the
                same checks, operating points, solver settings and charts for every
                design of the class

Every result that a report presents as evidence carries the method that
produced it and the assumptions it rests on. A check whose inputs are assumed
rather than sourced is reported as INCOMPLETE, never PASS.
"""

__all__ = ["spice", "netlist", "units", "report", "buck", "parasitics", "layout", "cycle", "stackup", "copper",
           "parts", "losses", "thermal", "converter", "scenarios", "stress", "inputfilter", "emi",
           "corners", "budget", "figures", "document", "project", "design", "partdata", "suites"]
__version__ = "0.3.0"
