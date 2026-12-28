#!/usr/bin/env python3
"""
qe_master_v3.py
================

Generate Quantum ESPRESSO pw.x input files, or a thermo_pw-oriented input
using the same structure/material configuration.

The script is intentionally validation-first:
  * supports scf, nscf, bands, relax, md, vc-relax, vc-md
  * detects a positive QE ibrav where the standardized cell is compatible
  * never silently falls back to ibrav=0
  * emits only sections relevant to the selected calculation
  * supports spin, SOC/noncollinear, smearing, DFT+U, vdW, electric field,
    ionic dynamics, variable-cell controls, automatic/explicit k-points
  * discovers UPF pseudopotentials
  * can write QE or thermo_pw-oriented input

Important:
The supplied specification lists many QE parameters but does not provide a
complete thermo_pw namelist specification. Therefore thermo_pw-specific
options are exposed as explicit raw namelist assignments rather than invented
defaults. Common QE physics/input is kept QE-compatible.
"""

from __future__ import annotations

import argparse
import glob
import math
import os
import shlex
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

try:
    from pymatgen.core import Element, Structure
    from pymatgen.symmetry.analyzer import SpacegroupAnalyzer
except ImportError:
    print("ERROR: pymatgen is required. Install with: pip install pymatgen", file=sys.stderr)
    raise SystemExit(2)


BOHR = 0.529177210903
RY_TO_EV = 13.605693122994
CALCULATIONS = ("scf", "nscf", "bands", "relax", "md", "vc-relax", "vc-md")


DEFAULT_HUBBARD_U = {
    "Sc": 3.0, "Ti": 4.2, "V": 3.1, "Cr": 3.5, "Mn": 4.0,
    "Fe": 4.6, "Co": 5.0, "Ni": 6.0, "Cu": 4.0, "Mo": 3.0, "W": 2.0,
    "Ce": 5.0, "Pr": 5.0, "Nd": 6.0, "Sm": 6.0, "Eu": 6.0,
    "Gd": 6.0, "Tb": 6.0, "Dy": 6.0, "Ho": 6.0, "Er": 6.0,
    "Tm": 6.0, "Yb": 6.0,
}

MAGNETIC_ELEMENTS = set(DEFAULT_HUBBARD_U)
HEAVY_SOC_ELEMENTS = {
    "Sb", "Te", "I", "W", "Re", "Os", "Ir", "Pt", "Au",
    "Hg", "Tl", "Pb", "Bi",
}


def bool_fortran(value: bool) -> str:
    return ".true." if value else ".false."


def qquote(value: str) -> str:
    return "'" + str(value).replace("'", "''") + "'"


def positive_float(value: str) -> float:
    x = float(value)
    if x <= 0:
        raise argparse.ArgumentTypeError("value must be > 0")
    return x


def nonnegative_float(value: str) -> float:
    x = float(value)
    if x < 0:
        raise argparse.ArgumentTypeError("value must be >= 0")
    return x


def positive_int(value: str) -> int:
    x = int(value)
    if x <= 0:
        raise argparse.ArgumentTypeError("value must be > 0")
    return x


def nearly_equal(a: float, b: float, rel=1e-5, abs_=1e-6) -> bool:
    return math.isclose(a, b, rel_tol=rel, abs_tol=abs_)


def parse_assignments(items: list[str], option_name: str) -> dict[str, str]:
    result: dict[str, str] = {}
    for item in items:
        if "=" not in item:
            raise ValueError(f"{option_name}: expected NAME=VALUE, got {item!r}")
        key, value = item.split("=", 1)
        key = key.strip()
        value = value.strip()
        if not key or not value:
            raise ValueError(f"{option_name}: invalid assignment {item!r}")
        result[key] = value
    return result


def parse_hubbard(items: list[str]) -> dict[str, float]:
    raw = parse_assignments(items, "--U")
    result = {}
    for key, value in raw.items():
        try:
            u = float(value)
        except ValueError as exc:
            raise ValueError(f"Invalid Hubbard U: {key}={value}") from exc
        if u < 0:
            raise ValueError(f"Hubbard U cannot be negative: {key}={u}")
        result[key] = u
    return result


@dataclass
class InputModel:
    args: argparse.Namespace
    structure: Structure
    conventional: Structure
    primitive: Structure
    spacegroup: str
    spacegroup_number: int
    crystal_system: str
    species: list[str]
    ibrav: int
    celldm: dict[int, float]
    bravais_description: str


class QEMaster:
    def __init__(self, args: argparse.Namespace):
        self.args = args

        if not os.path.isfile(args.structure):
            raise FileNotFoundError(f"Structure file not found: {args.structure}")

        self.structure = Structure.from_file(args.structure)
        if not self.structure:
            raise ValueError("The structure contains no atoms.")

        self.sga = SpacegroupAnalyzer(
            self.structure,
            symprec=args.symprec,
            angle_tolerance=args.angle_tolerance,
        )

        self.sg_symbol = self.sga.get_space_group_symbol()
        self.sg_number = self.sga.get_space_group_number()
        self.crystal_system = self.sga.get_crystal_system()

        self.conventional = self.sga.get_conventional_standard_structure()
        self.primitive = self.sga.get_primitive_standard_structure()

        if self.conventional is None or self.primitive is None:
            raise RuntimeError("pymatgen could not construct standardized cells.")

        self.species = []
        for site in self.primitive:
            symbol = site.specie.symbol
            if symbol not in self.species:
                self.species.append(symbol)

        self.nat = len(self.primitive)
        self.ntyp = len(self.species)

        self.ibrav, self.celldm, self.bravais_description = self.determine_ibrav()
        self.validate()

    # ------------------------------------------------------------------
    # Crystal / QE lattice handling
    # ------------------------------------------------------------------

    def determine_ibrav(self):
        symbol = self.sg_symbol.strip()
        if not symbol:
            raise RuntimeError("Empty space-group symbol.")

        centering = symbol[0].upper()
        a = self.conventional.lattice.a
        b = self.conventional.lattice.b
        c = self.conventional.lattice.c
        alpha = self.conventional.lattice.alpha
        beta = self.conventional.lattice.beta
        gamma = self.conventional.lattice.gamma

        if self.crystal_system == "cubic":
            if not (nearly_equal(a, b) and nearly_equal(b, c)):
                raise RuntimeError("Cubic symmetry reported, but a, b, c differ.")
            if centering == "P":
                return 1, {1: a / BOHR}, "primitive cubic"
            if centering == "F":
                return 2, {1: a / BOHR}, "face-centered cubic"
            if centering == "I":
                return 3, {1: a / BOHR}, "body-centered cubic"
            raise RuntimeError(f"Unsupported cubic centering: {centering}")

        if self.crystal_system == "hexagonal":
            if centering != "P":
                raise RuntimeError("QE positive hexagonal ibrav=4 requires P centering.")
            return 4, {1: a / BOHR, 3: c / a}, "primitive hexagonal"

        if self.crystal_system == "trigonal":
            if centering != "R":
                raise RuntimeError(
                    f"Primitive trigonal group {self.sg_symbol} cannot be safely "
                    "mapped automatically to positive QE ibrav without additional "
                    "cell-convention information."
                )
            x = self._rhomb_cos_alpha(a, c)
            ar = a / math.sqrt(2.0 * (1.0 - x))
            return 5, {1: ar / BOHR, 4: x}, "rhombohedral/trigonal R"

        if self.crystal_system == "tetragonal":
            if not nearly_equal(a, b):
                raise RuntimeError("Tetragonal symmetry reported, but a != b.")
            if centering == "P":
                return 6, {1: a / BOHR, 3: c / a}, "primitive tetragonal"
            if centering == "I":
                return 7, {1: a / BOHR, 3: c / a}, "body-centered tetragonal"
            raise RuntimeError(f"Unsupported tetragonal centering: {centering}")

        if self.crystal_system == "orthorhombic":
            cd = {1: a / BOHR, 2: b / a, 3: c / a}
            if centering == "P":
                return 8, cd, "primitive orthorhombic"
            if centering == "C":
                return 9, cd, "C-centered orthorhombic"
            if centering == "F":
                return 10, cd, "face-centered orthorhombic"
            if centering == "I":
                return 11, cd, "body-centered orthorhombic"
            raise RuntimeError(f"Unsupported orthorhombic centering: {centering}")

        if self.crystal_system == "monoclinic":
            # QE ibrav=12/13 uses beta as the non-90 degree angle in the
            # standardized conventional setting used here.
            non90 = [
                ("alpha", alpha), ("beta", beta), ("gamma", gamma)
            ]
            non90 = [(n, v) for n, v in non90 if not nearly_equal(v, 90.0, abs_=1e-3)]
            if len(non90) != 1 or non90[0][0] != "beta":
                raise RuntimeError(
                    "Monoclinic cell is not in the beta-unique standardized "
                    "orientation required for the automatic QE mapping."
                )
            cd = {
                1: a / BOHR,
                2: b / a,
                3: c / a,
                5: math.cos(math.radians(beta)),
            }
            if centering == "P":
                return 12, cd, "primitive monoclinic"
            if centering == "C":
                return 13, cd, "C-centered monoclinic"
            raise RuntimeError(f"Unsupported monoclinic centering: {centering}")

        if self.crystal_system == "triclinic":
            return 14, {
                1: a / BOHR,
                2: b / a,
                3: c / a,
                4: math.cos(math.radians(alpha)),
                5: math.cos(math.radians(beta)),
                6: math.cos(math.radians(gamma)),
            }, "primitive triclinic"

        raise RuntimeError(f"Unsupported crystal system: {self.crystal_system}")

    @staticmethod
    def _rhomb_cos_alpha(a_h: float, c_h: float) -> float:
        ratio = c_h * c_h / (3.0 * a_h * a_h)
        x = (2.0 * ratio - 1.0) / (2.0 * ratio + 2.0)
        return max(-1.0, min(1.0, x))

    # ------------------------------------------------------------------
    # Validation
    # ------------------------------------------------------------------

    def validate(self):
        a = self.args

        if a.calc not in CALCULATIONS:
            raise ValueError(f"Unsupported calculation: {a.calc}")

        if a.soc and a.spin:
            print("NOTE: --soc implies noncollinear mode; --spin is ignored.")

        if a.calc in ("relax", "vc-relax", "md", "vc-md"):
            if a.ions is None:
                a.ions = "bfgs" if "relax" in a.calc else "verlet"

        if a.calc in ("vc-relax", "vc-md") and a.cell_dynamics is None:
            a.cell_dynamics = "bfgs" if a.calc == "vc-relax" else "pr"

        if a.ecutrho < a.ecutwfc:
            print("WARNING: ecutrho < ecutwfc. This is unusual for most PAW/USPP setups.")

        if a.occupations == "smearing" and a.degauss <= 0:
            raise ValueError("--degauss must be > 0 for smearing.")

        if a.calc == "bands" and a.band_kpoints is None and a.explicit_kpoints is None:
            print("WARNING: bands calculation requested without a band path; "
                  "an automatic mesh will be emitted.")

        if a.soc and a.calc in ("vc-relax", "vc-md"):
            print("NOTE: variable-cell + SOC calculations can be expensive.")

    # ------------------------------------------------------------------
    # Formatting helpers
    # ------------------------------------------------------------------

    def add(self, lines: list[str], key: str, value: Any):
        if value is None:
            return
        lines.append(f"  {key}={value}")

    def write_namelist(self, f, name: str, lines: list[str]):
        f.write(f"&{name}\n")
        for line in lines:
            f.write(line + "\n")
        f.write("/\n\n")

    # ------------------------------------------------------------------
    # CONTROL
    # ------------------------------------------------------------------

    def control_lines(self):
        """Emit only CONTROL keywords meaningful for the selected calculation."""
        a = self.args
        lines = []
        self.add(lines, "calculation", qquote(a.calc))
        self.add(lines, "title", qquote(a.title) if a.title else None)
        self.add(lines, "restart_mode", qquote(a.restart_mode) if a.restart_mode != "from_scratch" else None)
        self.add(lines, "prefix", qquote(a.prefix))
        self.add(lines, "outdir", qquote(a.outdir))
        self.add(lines, "pseudo_dir", qquote(a.pseudo_dir))
        self.add(lines, "wfcdir", qquote(a.wfcdir) if a.wfcdir else None)
        if a.verbosity != "default":
            self.add(lines, "verbosity", qquote(a.verbosity))

        # Printing/stress controls are useful for SCF and structural work.
        # For bands/nscf they are not emitted unless explicitly requested.
        if a.calc in ("scf", "relax", "vc-relax", "md", "vc-md"):
            self.add(lines, "tstress", bool_fortran(a.tstress))
            self.add(lines, "tprnfor", bool_fortran(a.tprnfor))

        if a.calc in ("md", "vc-md"):
            self.add(lines, "dt", f"{a.dt:.12g}")
            self.add(lines, "nstep", a.nstep)

        if a.iprint is not None and a.iprint != 100:
            self.add(lines, "iprint", a.iprint)
        if a.max_seconds is not None:
            self.add(lines, "max_seconds", f"{a.max_seconds:.8g}")
        if a.etot_conv_thr is not None and a.calc in ("relax", "vc-relax"):
            self.add(lines, "etot_conv_thr", f"{a.etot_conv_thr:.8e}")
        if a.calc in ("relax", "vc-relax"):
            self.add(lines, "forc_conv_thr", f"{a.forc_conv_thr:.8e}")

        if a.disk_io != "low":
            self.add(lines, "disk_io", qquote(a.disk_io))
        if a.wf_collect:
            self.add(lines, "wf_collect", ".true.")
        if a.lkpoint_dir:
            self.add(lines, "lkpoint_dir", ".true.")
        return lines

    # ------------------------------------------------------------------
    # SYSTEM
    # ------------------------------------------------------------------

    def system_lines(self):
        a = self.args
        lines = []
        self.add(lines, "ibrav", self.ibrav)
        for i in range(1, 7):
            if i in self.celldm:
                self.add(lines, f"celldm({i})", f"{self.celldm[i]:.12f}")
        self.add(lines, "nat", self.nat)
        self.add(lines, "ntyp", self.ntyp)
        if a.nbnd is not None:
            self.add(lines, "nbnd", a.nbnd)
        self.add(lines, "ecutwfc", f"{a.ecutwfc:.10g}")
        self.add(lines, "ecutrho", f"{a.ecutrho:.10g}")
        if a.ecutfock is not None:
            self.add(lines, "ecutfock", f"{a.ecutfock:.10g}")
        for key in ("nr1", "nr2", "nr3", "nr1s", "nr2s", "nr3s"):
            value = getattr(a, key)
            if value is not None:
                self.add(lines, key, value)

        # Occupation settings belong in SCF/NSCF/relax/MD inputs. For bands,
        # the preceding SCF/NSCF determines the electronic occupation setup.
        if a.calc != "bands":
            if a.occupations != "fixed" or a.calc in ("scf", "nscf", "relax", "md", "vc-relax", "vc-md"):
                self.add(lines, "occupations", qquote(a.occupations))
            if a.occupations == "smearing":
                self.add(lines, "smearing", qquote(a.smearing))
                self.add(lines, "degauss", f"{a.degauss:.10g}")

        if a.soc:
            self.add(lines, "noncolin", ".true.")
            self.add(lines, "lspinorb", ".true.")
        elif a.noncolin:
            self.add(lines, "noncolin", ".true.")
        elif a.spin:
            self.add(lines, "nspin", 2)
            for i, sp in enumerate(self.species, 1):
                if sp in MAGNETIC_ELEMENTS:
                    self.add(lines, f"starting_magnetization({i})", f"{a.starting_magnetization:.8g}")

        if a.tot_magnetization is not None:
            self.add(lines, "tot_magnetization", a.tot_magnetization)
        if a.starting_spin_angle is not None:
            self.add(lines, "starting_spin_angle", a.starting_spin_angle)
        if a.constrained_magnetization:
            self.add(lines, "constrained_magnetization", qquote(a.constrained_magnetization))
        for key in ("ecfixed", "qcutz", "q2sigma"):
            value = getattr(a, key)
            if value is not None:
                self.add(lines, key, value)
        if a.input_dft:
            self.add(lines, "input_dft", qquote(a.input_dft))
        if a.assume_isolated:
            self.add(lines, "assume_isolated", qquote(a.assume_isolated))
        if a.vdw_corr != "none":
            self.add(lines, "vdw_corr", qquote(a.vdw_corr))
        if a.london:
            self.add(lines, "london", ".true.")
        for key in ("london_s6", "london_rcut"):
            value = getattr(a, key)
            if value is not None:
                self.add(lines, key, value)

        if a.dftu:
            self.add(lines, "lda_plus_u", ".true.")
            uvals = parse_hubbard(a.U)
            for i, sp in enumerate(self.species, 1):
                if sp in uvals:
                    self.add(lines, f"Hubbard_U({i})", f"{uvals[sp]:.8g}")
                elif a.auto_dftu and sp in DEFAULT_HUBBARD_U:
                    self.add(lines, f"Hubbard_U({i})", f"{DEFAULT_HUBBARD_U[sp]:.8g}")
        return lines

    # ------------------------------------------------------------------
    # ELECTRONS
    # ------------------------------------------------------------------

    def electrons_lines(self):
        a = self.args
        # QE does not require an ELECTRONS namelist for bands, and it is best
        # practice not to add an unnecessary block.
        if a.calc == "bands":
            return []

        lines = []
        # For scf/nscf/relax/md/vc-* these are the useful electronic controls.
        if a.conv_thr != 1e-8:
            self.add(lines, "conv_thr", f"{a.conv_thr:.8e}")
        else:
            self.add(lines, "conv_thr", f"{a.conv_thr:.8e}")
        if a.electron_maxstep != 100:
            self.add(lines, "electron_maxstep", a.electron_maxstep)
        if a.adaptive_thr:
            self.add(lines, "adaptive_thr", ".true.")
        if a.conv_thr_init is not None:
            self.add(lines, "conv_thr_init", a.conv_thr_init)
        if a.conv_thr_multi is not None:
            self.add(lines, "conv_thr_multi", a.conv_thr_multi)
        if a.mixing_mode != "plain":
            self.add(lines, "mixing_mode", qquote(a.mixing_mode))
        if a.mixing_beta != 0.7:
            self.add(lines, "mixing_beta", f"{a.mixing_beta:.8g}")
        if a.mixing_ndim != 8:
            self.add(lines, "mixing_ndim", a.mixing_ndim)
        if a.mixing_fixed_ns is not None:
            self.add(lines, "mixing_fixed_ns", a.mixing_fixed_ns)
        if a.diagonalization != "david":
            self.add(lines, "diagonalization", qquote(a.diagonalization))
        for key in ("diago_thr_init", "diago_cg_maxiter", "diago_david_ndim"):
            value = getattr(a, key)
            if value is not None:
                self.add(lines, key, value)
        if a.diago_full_acc:
            self.add(lines, "diago_full_acc", ".true.")
        if a.ortho_para:
            self.add(lines, "ortho_para", ".true.")

        # Electric-field/dipole controls only appear when actually requested.
        for key, flag in (("efield", a.efield), ("efield_cart", a.efield_cart),
                          ("efield_phase", a.efield_phase), ("tqr", a.tqr),
                          ("real_space", a.real_space), ("tefield", a.tefield),
                          ("dipfield", a.dipfield)):
            if flag:
                self.add(lines, key, ".true.")
        if a.startingpot != "atomic":
            self.add(lines, "startingpot", qquote(a.startingpot))
        if a.startingwfc != "atomic":
            self.add(lines, "startingwfc", qquote(a.startingwfc))
        for key in ("edir", "emaxpos", "eopreg", "eamp"):
            value = getattr(a, key)
            if value is not None:
                self.add(lines, key, value)
        return lines

    # ------------------------------------------------------------------
    # IONS
    # ------------------------------------------------------------------

    def ions_lines(self):
        a = self.args
        if a.calc not in ("relax", "md", "vc-relax", "vc-md"):
            return []
        lines = []
        self.add(lines, "ion_dynamics", qquote(a.ions))

        if a.calc in ("relax", "vc-relax"):
            for key in (
                "pot_extrapolation", "wfc_extrapolation",
                "remove_rigid_rotation", "trust_radius_max",
                "trust_radius_min", "trust_radius_ini", "upscale",
                "bfgs_ndim", "fire_alpha_init", "fire_falpha",
                "fire_nmin", "fire_dtmax",
            ):
                self.add(lines, key, getattr(a, key))

        if a.calc in ("md", "vc-md"):
            self.add(lines, "ion_temperature", qquote(a.ion_temperature))
            for key in ("tempw", "tolp", "grease", "delta_t"):
                self.add(lines, key, getattr(a, key))
        return lines

    # ------------------------------------------------------------------
    # CELL
    # ------------------------------------------------------------------

    def cell_lines(self):
        a = self.args
        if a.calc not in ("vc-relax", "vc-md"):
            return []
        lines = []
        self.add(lines, "cell_dynamics", qquote(a.cell_dynamics))
        self.add(lines, "cell_factor", a.cell_factor)
        self.add(lines, "press", a.press)
        self.add(lines, "press_conv_thr", f"{a.press_conv_thr:.8g}")
        self.add(lines, "cell_dofree", qquote(a.cell_dofree))
        self.add(lines, "wmass", a.wmass)
        self.add(lines, "cell_temperature", qquote(a.cell_temperature))
        self.add(lines, "cell_velocities", bool_fortran(a.cell_velocities))
        self.add(lines, "cell_damping", a.cell_damping)
        return lines

    # ------------------------------------------------------------------
    # Pseudopotentials
    # ------------------------------------------------------------------

    def find_pseudopotential(self, symbol: str) -> str:
        directory = os.path.abspath(os.path.expanduser(self.args.pseudo_dir))
        if not os.path.isdir(directory):
            raise FileNotFoundError(f"Pseudopotential directory does not exist: {directory}")

        exact = [
            os.path.join(directory, f"{symbol}.UPF"),
            os.path.join(directory, f"{symbol}.upf"),
        ]
        for p in exact:
            if os.path.isfile(p):
                return os.path.basename(p)

        patterns = [
            os.path.join(directory, f"{symbol}*.UPF"),
            os.path.join(directory, f"{symbol}*.upf"),
        ]
        matches = sorted(set(x for pat in patterns for x in glob.glob(pat)))
        if not matches:
            raise FileNotFoundError(
                f"No UPF pseudopotential found for {symbol} in {directory}"
            )
        if len(matches) > 1:
            print(f"WARNING: multiple UPFs found for {symbol}; using {os.path.basename(matches[0])}")
        return os.path.basename(matches[0])

    def species_block(self):
        lines = ["ATOMIC_SPECIES"]
        for sp in self.species:
            mass = float(Element(sp).atomic_mass)
            pseudo = self.find_pseudopotential(sp)
            lines.append(f"{sp:<4s} {mass:12.6f} {pseudo}")
        lines.append("")
        return lines

    # ------------------------------------------------------------------
    # Atomic positions
    # ------------------------------------------------------------------

    def positions_block(self):
        a = self.args
        mode = a.atomic_positions
        lines = [f"ATOMIC_POSITIONS {mode}"]

        if mode == "crystal":
            for site in self.primitive:
                x, y, z = site.frac_coords
                lines.append(f"{site.specie.symbol:<4s} {x % 1:16.10f} {y % 1:16.10f} {z % 1:16.10f}")
        elif mode == "angstrom":
            for site in self.primitive:
                x, y, z = site.coords
                lines.append(f"{site.specie.symbol:<4s} {x:16.10f} {y:16.10f} {z:16.10f}")
        else:
            # QE alat coordinates: convert Cartesian Angstrom coordinates to
            # units of celldm(1), which is in bohr.
            alat_ang = self.celldm[1] * BOHR
            for site in self.primitive:
                x, y, z = site.coords / alat_ang
                lines.append(f"{site.specie.symbol:<4s} {x:16.10f} {y:16.10f} {z:16.10f}")

        lines.append("")
        return lines

    # ------------------------------------------------------------------
    # K points
    # ------------------------------------------------------------------

    def kpoints_block(self):
        a = self.args

        if a.explicit_kpoints:
            lines = ["K_POINTS crystal", str(len(a.explicit_kpoints))]
            for row in a.explicit_kpoints:
                parts = row.split()
                if len(parts) != 4:
                    raise ValueError("--explicit-kpoint entries must be: kx ky kz weight")
                lines.append("  " + " ".join(parts))
            lines.append("")
            return lines

        if a.band_kpoints:
            lines = ["K_POINTS crystal_b"]
            lines.append(str(len(a.band_kpoints)))
            for row in a.band_kpoints:
                parts = row.split()
                if len(parts) not in (4, 5):
                    raise ValueError("--band-kpoint entries must contain 4 or 5 values")
                lines.append("  " + " ".join(parts))
            lines.append("")
            return lines

        kx, ky, kz = a.kmesh
        lines = ["K_POINTS automatic", f"  {kx} {ky} {kz} {a.sk1} {a.sk2} {a.sk3}", ""]
        return lines

    # ------------------------------------------------------------------
    # thermo_pw
    # ------------------------------------------------------------------

    def thermo_block(self):
        """
        The supplied specification does not define a complete thermo_pw
        namelist schema. We therefore preserve user-provided thermo_pw
        assignments verbatim instead of guessing undocumented tags.

        Example:
          --thermo "what='scf'" "ltherm_dos=.true."
        """
        if not self.args.thermo:
            return []
        lines = ["! thermo_pw-specific assignments supplied by user"]
        lines.extend("! " + item for item in self.args.thermo)
        lines.append("")
        return lines

    # ------------------------------------------------------------------
    # Build
    # ------------------------------------------------------------------

    def build(self) -> str:
        out = self.args.output or f"{self.args.calc}.in"
        out = os.path.abspath(out)
        os.makedirs(os.path.dirname(out), exist_ok=True)

        scratch = os.path.abspath(os.path.expanduser(self.args.outdir))
        os.makedirs(scratch, exist_ok=True)

        heavy = [sp for sp in self.species if sp in HEAVY_SOC_ELEMENTS]
        if heavy and not self.args.soc:
            print("WARNING: heavy elements detected:", ", ".join(heavy))
            print("         Consider --soc if spin-orbit coupling is physically required.")

        with open(out, "w", encoding="utf-8") as f:
            f.write("! ================================================================\n")
            f.write("! QE MASTER v3 generated input\n")
            f.write(f"! engine = {self.args.engine}\n")
            f.write(f"! calculation = {self.args.calc}\n")
            f.write(f"! space group = {self.sg_symbol} ({self.sg_number})\n")
            f.write(f"! positive ibrav = {self.ibrav} ({self.bravais_description})\n")
            f.write("! ================================================================\n\n")

            self.write_namelist(f, "CONTROL", self.control_lines())
            self.write_namelist(f, "SYSTEM", self.system_lines())
            self.write_namelist(f, "ELECTRONS", self.electrons_lines())

            if self.ions_lines():
                self.write_namelist(f, "IONS", self.ions_lines())
            if self.cell_lines():
                self.write_namelist(f, "CELL", self.cell_lines())

            for line in self.species_block():
                f.write(line + "\n")
            for line in self.positions_block():
                f.write(line + "\n")
            for line in self.kpoints_block():
                f.write(line + "\n")
            for line in self.thermo_block():
                f.write(line + "\n")

        self.print_summary(out)
        return out

    def print_summary(self, out):
        print("=" * 72)
        print("QE MASTER v3")
        print("=" * 72)
        print(f"Input structure : {self.args.structure}")
        print(f"Space group     : {self.sg_symbol} ({self.sg_number})")
        print(f"Crystal system  : {self.crystal_system}")
        print(f"Bravais lattice : {self.bravais_description}")
        print(f"ibrav           : {self.ibrav}")
        print(f"nat / ntyp      : {self.nat} / {self.ntyp}")
        print(f"Calculation     : {self.args.calc}")
        print(f"Engine          : {self.args.engine}")
        print(f"Spin            : {self.args.spin}")
        print(f"SOC             : {self.args.soc}")
        print(f"DFT+U           : {self.args.dftu}")
        print(f"vdW             : {self.args.vdw_corr}")
        print(f"K mesh          : {' '.join(map(str, self.args.kmesh))}")
        print(f"Output          : {out}")
        print("=" * 72)


def add_common_arguments(p: argparse.ArgumentParser):
    p.add_argument("structure", help="CIF/POSCAR/CONTCAR or another pymatgen-readable structure.")
    p.add_argument("--engine", choices=("qe", "thermo_pw"), default="qe",
                   help="Target input style. thermo_pw keeps the QE core and accepts explicit thermo assignments.")
    p.add_argument("--calc", choices=CALCULATIONS, default="scf")
    p.add_argument("--output")
    p.add_argument("--title", default="QE Master calculation")
    p.add_argument("--prefix", default="qe_calc")
    p.add_argument("--pseudo-dir", default="./pseudo")
    p.add_argument("--outdir", default="./tmp")
    p.add_argument("--wfcdir", default=None)
    p.add_argument("--verbosity", choices=("high", "default", "low"), default="default")
    p.add_argument("--restart-mode", choices=("from_scratch", "restart"), default="from_scratch")
    p.add_argument("--disk-io", choices=("high", "medium", "low", "none"), default="low")
    p.add_argument("--wf-collect", action="store_true")
    p.add_argument("--lkpoint-dir", action="store_true")
    p.add_argument("--tstress", action=argparse.BooleanOptionalAction, default=True)
    p.add_argument("--tprnfor", action=argparse.BooleanOptionalAction, default=True)
    p.add_argument("--dt", type=positive_float, default=20.0)
    p.add_argument("--nstep", type=positive_int, default=100)
    p.add_argument("--iprint", type=int, default=100)
    p.add_argument("--max-seconds", type=positive_float, default=None)
    p.add_argument("--etot-conv-thr", type=positive_float, default=None)
    p.add_argument("--forc-conv-thr", type=positive_float, default=1e-4)
    p.add_argument("--ecutwfc", type=positive_float, default=60.0)
    p.add_argument("--ecutrho", type=positive_float, default=480.0)
    p.add_argument("--ecutfock", type=positive_float, default=None)
    p.add_argument("--nbnd", type=positive_int, default=None)

    p.add_argument("--nr1", type=positive_int)
    p.add_argument("--nr2", type=positive_int)
    p.add_argument("--nr3", type=positive_int)
    p.add_argument("--nr1s", type=positive_int)
    p.add_argument("--nr2s", type=positive_int)
    p.add_argument("--nr3s", type=positive_int)

    p.add_argument("--occupations", choices=("fixed", "smearing", "tetrahedra", "tetrahedra_opt"), default="fixed")
    p.add_argument("--smearing", choices=("gauss", "mp", "mv", "fd", "cold"), default="mv")
    p.add_argument("--degauss", type=positive_float, default=0.02)

    p.add_argument("--spin", action="store_true")
    p.add_argument("--noncolin", action="store_true")
    p.add_argument("--soc", action="store_true")
    p.add_argument("--starting-magnetization", type=float, default=0.5)
    p.add_argument("--tot-magnetization", type=float)
    p.add_argument("--starting-spin-angle", type=float)
    p.add_argument("--constrained-magnetization")
    p.add_argument("--input-dft")
    p.add_argument("--assume-isolated")
    p.add_argument("--ecfixed", type=positive_float)
    p.add_argument("--qcutz", type=positive_float)
    p.add_argument("--q2sigma", type=positive_float)

    p.add_argument("--vdw-corr", choices=("none", "grimme-d2", "grimme-d3", "ts", "xdm"), default="none")
    p.add_argument("--london", action="store_true")
    p.add_argument("--london-s6", type=positive_float)
    p.add_argument("--london-rcut", type=positive_float)

    p.add_argument("--dftu", action="store_true")
    p.add_argument("--auto-dftu", action="store_true")
    p.add_argument("--U", nargs="*", default=[], metavar="ELEMENT=VALUE")

    p.add_argument("--electron-maxstep", type=positive_int, default=100)
    p.add_argument("--conv-thr", type=positive_float, default=1e-8)
    p.add_argument("--adaptive-thr", action="store_true")
    p.add_argument("--conv-thr-init", type=positive_float)
    p.add_argument("--conv-thr-multi", type=positive_float)
    p.add_argument("--mixing-mode", choices=("plain", "TF", "local-TF"), default="plain")
    p.add_argument("--mixing-beta", type=positive_float, default=0.7)
    p.add_argument("--mixing-ndim", type=positive_int, default=8)
    p.add_argument("--mixing-fixed-ns", type=int)
    p.add_argument("--diagonalization", choices=("david", "cg", "paro", "rmm-davidson"), default="david")
    p.add_argument("--diago-thr-init", type=positive_float)
    p.add_argument("--diago-cg-maxiter", type=positive_int)
    p.add_argument("--diago-david-ndim", type=positive_int)
    p.add_argument("--diago-full-acc", action="store_true")
    p.add_argument("--ortho-para", action="store_true")
    p.add_argument("--efield", action="store_true")
    p.add_argument("--efield-cart", action="store_true")
    p.add_argument("--efield-phase", action="store_true")
    p.add_argument("--startingpot", choices=("atomic", "file", "file"), default="atomic")
    p.add_argument("--startingwfc", choices=("atomic", "random", "file", "atomic+random"), default="atomic")
    p.add_argument("--tqr", action="store_true")
    p.add_argument("--real-space", action="store_true")
    p.add_argument("--tefield", action="store_true")
    p.add_argument("--dipfield", action="store_true")
    p.add_argument("--edir", type=int)
    p.add_argument("--emaxpos", type=float)
    p.add_argument("--eopreg", type=float)
    p.add_argument("--eamp", type=float)

    p.add_argument("--ions", choices=("bfgs", "damp", "verlet", "langevin", "beeman", "fire", "quick-min"), default=None)
    p.add_argument("--pot-extrapolation", choices=("atomic", "first-order", "second-order", "none"), default=None)
    p.add_argument("--wfc-extrapolation", choices=("none", "first-order", "second-order"), default=None)
    p.add_argument("--remove-rigid-rotation", action="store_true")
    p.add_argument("--trust-radius-max", type=positive_float)
    p.add_argument("--trust-radius-min", type=positive_float)
    p.add_argument("--trust-radius-ini", type=positive_float)
    p.add_argument("--upscale", type=positive_float)
    p.add_argument("--bfgs-ndim", type=positive_int)
    p.add_argument("--fire-alpha-init", type=positive_float)
    p.add_argument("--fire-falpha", type=positive_float)
    p.add_argument("--fire-nmin", type=positive_int)
    p.add_argument("--fire-dtmax", type=positive_float)
    p.add_argument("--ion-temperature", choices=("not_controlled", "rescaling", "rescale-v", "rescale-T", "reduce-T", "berendsen", "andersen", "langevin"), default="not_controlled")
    p.add_argument("--tempw", type=nonnegative_float)
    p.add_argument("--tolp", type=nonnegative_float)
    p.add_argument("--grease", type=nonnegative_float)
    p.add_argument("--delta-t", type=positive_float)

    p.add_argument("--cell-dynamics", choices=("none", "bfgs", "damp-pr", "damp-w", "beeman", "pr", "sd"), default=None)
    p.add_argument("--cell-factor", type=positive_float)
    p.add_argument("--press", type=float, default=0.0)
    p.add_argument("--press-conv-thr", type=positive_float, default=0.5)
    p.add_argument("--cell-dofree", default="all")
    p.add_argument("--wmass", type=positive_float)
    p.add_argument("--cell-temperature", default=None)
    p.add_argument("--cell-velocities", action="store_true")
    p.add_argument("--cell-damping", type=positive_float)

    p.add_argument("--kmesh", nargs=3, type=positive_int, default=[6, 6, 6], metavar=("NX", "NY", "NZ"))
    p.add_argument("--sk1", type=int, default=0)
    p.add_argument("--sk2", type=int, default=0)
    p.add_argument("--sk3", type=int, default=0)
    p.add_argument("--explicit-kpoint", dest="explicit_kpoints", action="append", default=None,
                   help="Repeat: --explicit-kpoint 'kx ky kz weight'")
    p.add_argument("--band-kpoint", dest="band_kpoints", action="append", default=None,
                   help="Repeat: --band-kpoint 'kx ky kz weight [label]'")
    p.add_argument("--atomic-positions", choices=("crystal", "angstrom", "alat"), default="crystal")

    p.add_argument("--symprec", type=positive_float, default=1e-3)
    p.add_argument("--angle-tolerance", type=float, default=5.0)

    p.add_argument("--thermo", nargs="*", default=[],
                   help="Explicit thermo_pw assignments, e.g. \"what='scf'\".")

    return p


def main():
    parser = argparse.ArgumentParser(
        description="Generate validated Quantum ESPRESSO / thermo_pw-oriented input files.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    add_common_arguments(parser)
    args = parser.parse_args()

    # nspin is retained as a computed property for compatibility with the
    # requested parameter hierarchy.
    args.nspin = 2 if args.spin and not args.soc else None

    if args.auto_dftu:
        args.dftu = True

    try:
        master = QEMaster(args)
        master.build()
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)


if __name__ == "__main__":
    main()

